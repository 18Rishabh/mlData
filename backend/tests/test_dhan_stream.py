import asyncio
import json
import struct
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
from app.services.dhan_stream import decode,DhanShadowStream,FeedError
from app.services.market_data import utcnow


def packet(code=8,source=None):
    size={2:16,4:50,8:162}[code]
    p=bytearray(size);struct.pack_into('<BHBI',p,0,code,size,2,123)
    struct.pack_into('<f',p,8,100.5)
    struct.pack_into('<I',p,12 if code==2 else 14,int(source if source is not None else utcnow().timestamp()+19800))
    if code in (4,8):struct.pack_into('<i',p,22,1234)
    if code==8:
        struct.pack_into('<i',p,34,400)
        for offset in range(62,162,20):struct.pack_into('<iihhff',p,offset,10,20,1,2,100,101)
    return bytes(p)


class DecoderTests(unittest.TestCase):
    def test_concatenated_packets_fields_and_depth(self):
        rows=decode(packet(2)+packet(4)+packet(8))
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[-1]['oi'],400)
        self.assertEqual(rows[-1]['volume'],1234)
        self.assertEqual(rows[-1]['depth'][0],dict(bid=100,ask=101,bid_quantity=10,ask_quantity=20))

    def test_bad_packet_cannot_partially_update(self):
        for p in [b'bad',packet()[:-1],packet()+b'x','text',packet()[:8]]:
            with self.assertRaises(FeedError):decode(p)
        p=bytearray(packet());struct.pack_into('<f',p,8,float('nan'))
        with self.assertRaises(FeedError):decode(bytes(p))

    def test_oi_only_does_not_make_quote_fresh(self):
        self.assertEqual(decode(struct.pack('<BHBIi',5,12,2,123,400)),[])
        with self.assertRaisesRegex(FeedError,'broker_disconnect_805'):
            decode(struct.pack('<BHBIH',50,10,0,0,805))

    def test_unrecognized_variant_is_metadata_not_a_quote(self):
        row=decode(struct.pack('<BHBI',2,12,0,13)+b'1234')[0]
        self.assertTrue(row['unsupported'])
        self.assertEqual(row['length'],12)
        self.assertNotIn('price',row)

    def test_feed_wall_clock_is_explicit_and_raw_preserved(self):
        now=int(utcnow().timestamp())
        row=decode(packet(source=now+19800))[0]
        self.assertEqual(row['trade_epoch'],now)
        self.assertEqual(row['raw_trade_epoch'],now+19800)
        # Never choose an offset dynamically to turn a stale/future time fresh.
        self.assertEqual(decode(packet(source=now+19800+60))[0]['trade_epoch'],now+60)
        self.assertEqual(decode(packet(source=now))[0]['trade_epoch'],now-19800)

    def test_unsigned_depth_counts_do_not_look_negative(self):
        p=bytearray(packet());struct.pack_into('<IIHHff',p,62,3000000000,20,40000,2,100,101)
        self.assertEqual(decode(bytes(p))[0]['depth'][0]['bid_quantity'],3000000000)


class StreamTests(unittest.IsolatedAsyncioTestCase):
    def stream(self):return DhanShadowStream(SimpleNamespace(token='private-test-token'),'private-client',['13'])

    async def test_freshness_generation_and_disconnect(self):
        s=self.stream();s.connected=True;s.generation=2
        r=decode(packet())[0];r.update(generation=2,receipt=time.monotonic())
        s.rows[(2,'123')]=r
        self.assertTrue(s.fresh(r))
        r['generation']=1;self.assertFalse(s.fresh(r));r['generation']=2
        r['trade_epoch']-=16;self.assertFalse(s.fresh(r))
        await s.close();self.assertFalse(s.rows)
        self.assertNotIn('private-test-token',json.dumps(s.stats()))

    async def test_subscription_codes(self):
        s=self.stream();socket=SimpleNamespace(send=AsyncMock())
        await s.subscribe(socket,{(0,'13'),(2,'123')})
        await s.subscribe(socket,{(2,'123')},True)
        self.assertEqual([json.loads(c.args[0])['RequestCode'] for c in socket.send.call_args_list],[15,21,22])

    async def test_network_error_redacted_and_state_cleared(self):
        s=self.stream()
        with patch('app.services.dhan_stream.websockets.connect',side_effect=RuntimeError('wss://private-token')),patch('app.services.dhan_stream.asyncio.sleep',side_effect=asyncio.CancelledError):
            with self.assertRaises(asyncio.CancelledError):await s.run()
        self.assertEqual(s.error,'connection_error')
        self.assertFalse(s.connected)
        self.assertNotIn('private-token',json.dumps(s.stats()))

    async def test_token_rotation_exits_connection_and_clears_old_rows(self):
        s=self.stream();s.options={'NIFTY':{(2,'123')}}
        class Socket:
            async def send(self,payload):pass
            async def recv(self):
                s.auth.token='replacement';return packet()
        class Connection:
            async def __aenter__(self):return Socket()
            async def __aexit__(self,*args):return False
        with patch('app.services.dhan_stream.websockets.connect',return_value=Connection()),patch('app.services.dhan_stream.asyncio.sleep',side_effect=asyncio.CancelledError):
            with self.assertRaises(asyncio.CancelledError):await s.run()
        self.assertEqual(s.messages,1)
        self.assertFalse(s.rows)
        self.assertFalse(s.connected)

    async def test_invalid_frame_does_not_reconnect_and_next_frame_recovers(self):
        s=self.stream();s.options={'NIFTY':{(2,'123')}}
        class Socket:
            calls=0
            async def send(self,p):pass
            async def recv(self):
                self.calls+=1
                if self.calls==1:return b'broken'
                if self.calls==2:return packet()
                raise asyncio.CancelledError
        class Connection:
            async def __aenter__(self):return Socket()
            async def __aexit__(self,*args):return False
        with patch('app.services.dhan_stream.websockets.connect',return_value=Connection()) as connect:
            with self.assertRaises(asyncio.CancelledError):await s.run()
        self.assertEqual(connect.call_count,1)
        self.assertEqual(s.invalid_packets,1)
        self.assertEqual(s.messages,1)
        self.assertEqual(s.packet_errors,{'short_header':1})

"""Cloud-owned diagnostic stream; never supplies alerts or candles."""
import asyncio
import json
import logging
import math
import random
import struct
import time
from urllib.parse import urlencode
import websockets
from app.services.market_data import utcnow

# Observed on all subscribed NSE/BSE/index packets: epoch encodes IST wall time.
# Apply one explicit feed-specific convention; never shift arbitrary future
# timestamps until they look fresh. Keep raw values for reconciliation.
FEED_CLOCK_OFFSET_SECONDS=19800


class FeedError(Exception):
    pass


def decode(message):
    if not isinstance(message,bytes):raise FeedError('non_binary_packet')
    result=[];offset=0
    while offset<len(message):
        if len(message)-offset<8:raise FeedError('short_header')
        code,length,segment,security=struct.unpack_from('<BHBI',message,offset)
        if length<8 or offset+length>len(message):raise FeedError('bad_length')
        packet=message[offset:offset+length];offset+=length
        if code==50:
            raise FeedError('broker_disconnect_'+str(struct.unpack_from('<H',packet,8)[0]) if length==10 else 'broker_disconnect')
        expected={2:16,4:50,8:162}
        if code not in expected:continue
        if length!=expected[code]:
            result.append(dict(unsupported=True,code=code,length=length,segment=segment,security_id=str(security)))
            continue
        price=struct.unpack_from('<f',packet,8)[0]
        raw_source=struct.unpack_from('<I',packet,12 if code==2 else 14)[0]
        source=raw_source-FEED_CLOCK_OFFSET_SECONDS
        if not math.isfinite(price) or price<=0 or source<=0:raise FeedError('invalid_price_time')
        row=dict(segment=segment,security_id=str(security),price=price,trade_epoch=source,raw_trade_epoch=raw_source,mode=code)
        if code in (4,8):
            volume=struct.unpack_from('<I',packet,22)[0]
            if volume<0:raise FeedError('invalid_volume')
            row['volume']=volume
        if code==8:
            oi=struct.unpack_from('<I',packet,34)[0]
            if oi<0:raise FeedError('invalid_oi')
            row['oi']=oi;row['depth']=[]
            for pos in range(62,162,20):
                bq,aq,bn,an,bid,ask=struct.unpack_from('<IIHHff',packet,pos)
                if min(bq,aq,bn,an,bid,ask)<0 or not all(math.isfinite(x) for x in (bid,ask)):
                    raise FeedError('invalid_depth')
                row['depth'].append(dict(bid=bid,ask=ask,bid_quantity=bq,ask_quantity=aq))
        result.append(row)
    return result


class DhanShadowStream:
    def __init__(self,auth,client_id,indices):
        self.auth=auth;self.client_id=client_id
        self.indices={(0,str(i)) for i in indices}
        self.options={};self.rows={};self.task=None
        self.futures=set();self.listener=None
        self.connected=False;self.error=None;self.connections=0
        self.messages=0;self.invalid_packets=0;self.generation=0
        self.last_message=None;self.rest_comparisons={}
        self.unsupported_formats={}
        self.packet_errors={};self.last_bad_packet=None
        self.logger=logging.Logger('dhan-shadow-private',level=logging.CRITICAL+1)
        self.logger.addHandler(logging.NullHandler());self.logger.propagate=False

    def targets(self):
        return self.indices | self.futures | {key for group in self.options.values() for key in group}

    def observe_chain(self,chain):
        if not chain.rows:return
        row=min(chain.rows,key=lambda r:abs(r.strike-chain.spot))
        segment=8 if chain.symbol=='SENSEX' else 2
        group=set()
        for side in ('ce','pe'):
            identity=getattr(row,side+'_security_id')
            if not identity:continue
            key=(segment,identity);group.add(key)
            sample=self.rows.get(key);ltp=getattr(row,side+'_ltp')
            label=chain.symbol+' '+side.upper()
            self.rest_comparisons.pop(label,None)
            if sample and self.fresh(sample) and ltp is not None:
                self.rest_comparisons[label]=dict(absolute_price_difference=round(abs(sample['price']-ltp),4),
                    as_of=utcnow().isoformat(),note='Different receive times; not an accuracy score.')
        self.options[chain.symbol]=group
        active=self.targets();self.rows={k:v for k,v in self.rows.items() if k in active}

    def fresh(self,row):
        age=utcnow().timestamp()-row['trade_epoch']
        return self.connected and row['generation']==self.generation and 0<=age<=15 and time.monotonic()-row['receipt']<=15

    def start(self):
        if self.task is None:self.task=asyncio.create_task(self.run())

    async def subscribe(self,socket,keys,remove=False):
        for mode in (15,21):
            selected=[k for k in keys if (k in self.indices)==(mode==15)]
            if selected:
                await socket.send(json.dumps(dict(RequestCode=mode+1 if remove else mode,
                    InstrumentCount=len(selected),InstrumentList=[dict(ExchangeSegment={0:'IDX_I',2:'NSE_FNO',8:'BSE_FNO'}[s],SecurityId=i) for s,i in sorted(selected)])))

    async def run(self):
        delay=2
        while True:
            try:
                token=self.auth.token
                if not token:raise FeedError('credential_unavailable')
                url='wss://api-feed.dhan.co?'+urlencode(dict(version=2,token=token,clientId=self.client_id,authType=2))
                async with websockets.connect(url,open_timeout=15,close_timeout=3,ping_interval=20,ping_timeout=20,
                                              max_size=1024*1024,max_queue=16,logger=self.logger) as socket:
                    self.connected=True;self.connections+=1;self.generation+=1
                    self.rows.clear();self.rest_comparisons.clear();self.error=None
                    active=self.targets();await self.subscribe(socket,active)
                    connected_at=time.monotonic()
                    last_sync=time.monotonic()
                    while token==self.auth.token:
                        if time.monotonic()-last_sync>=5:
                            wanted=self.targets()
                            await self.subscribe(socket,active-wanted,True)
                            await self.subscribe(socket,wanted-active)
                            active=wanted;last_sync=time.monotonic()
                        try:message=await asyncio.wait_for(socket.recv(),timeout=2)
                        except asyncio.TimeoutError:continue
                        try:rows=decode(message)
                        except FeedError as exc:
                            if str(exc).startswith('broker_disconnect_'):raise
                            self.invalid_packets+=1
                            reason=str(exc)
                            self.packet_errors[reason]=self.packet_errors.get(reason,0)+1
                            self.last_bad_packet=dict(reason=reason,bytes=len(message))
                            if isinstance(message,bytes) and len(message)>=8:
                                c,n,s,i=struct.unpack_from('<BHBI',message)
                                self.last_bad_packet.update(code=c,declared=n,segment=s)
                            # A malformed frame invalidates cached quotes, not the socket.
                            # Reconnecting on the same frame pattern causes a retry storm.
                            self.rows.clear();self.rest_comparisons.clear()
                            continue
                        self.messages+=1;self.last_message=utcnow().isoformat()
                        for row in rows:
                            key=(row['segment'],row['security_id'])
                            if row.get('unsupported'):
                                self.rows.pop(key,None)
                                label=str(row['code'])+':'+str(row['length'])
                                if len(self.unsupported_formats)<16 or label in self.unsupported_formats:
                                    self.unsupported_formats[label]=self.unsupported_formats.get(label,0)+1
                                continue
                            if key not in active or key not in self.targets():continue
                            old=self.rows.get(key)
                            if old and row['trade_epoch']<old['trade_epoch']:continue
                            row.update(receipt=time.monotonic(),generation=self.generation)
                            self.rows[key]=row
                            if self.listener and key in self.futures:
                                # A recorder fault must never break the diagnostic stream.
                                try:self.listener(key,row)
                                except Exception:self.packet_errors['listener']=self.packet_errors.get('listener',0)+1
                        if time.monotonic()-connected_at>=60:delay=2
            except asyncio.CancelledError:raise
            except FeedError as exc:
                self.error=str(exc)
                if self.error.startswith('broker_disconnect_'):delay=120
            except Exception as exc:
                status=getattr(getattr(exc,'response',None),'status_code',None)
                self.error='connection_error'+('_http_'+str(status) if type(status) is int and 100<=status<=599 else '')
                if status in (401,403,429):delay=120
            finally:
                self.connected=False;self.rows.clear();self.rest_comparisons.clear()
            await asyncio.sleep(delay+random.random());delay=min(120,delay*2)

    def stats(self):
        return dict(mode='shadow_only',used_for_alerts=False,connected=self.connected,
            subscriptions=len(self.targets()),fresh_instruments=sum(self.fresh(r) for r in self.rows.values()),
            received_instruments=len(self.rows),connections=self.connections,messages=self.messages,
            invalid_packets=self.invalid_packets,last_message=self.last_message,error=self.error,
            unsupported_formats=dict(self.unsupported_formats),
            trade_clock='observed IST-wall epoch normalized to UTC; raw retained',
            packet_errors=dict(self.packet_errors),last_bad_packet=self.last_bad_packet,
            trade_ages_seconds={str(s)+':'+i:round(utcnow().timestamp()-r['trade_epoch'],1) for (s,i),r in self.rows.items()},
            rest_comparisons=dict(self.rest_comparisons),note='Trade time does not verify OI/depth update time; REST remains authoritative.')

    async def close(self):
        if self.task:
            self.task.cancel();await asyncio.gather(self.task,return_exceptions=True);self.task=None
        self.connected=False;self.rows.clear();self.rest_comparisons.clear()

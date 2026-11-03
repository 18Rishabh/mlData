"""Bounded, opt-in research capture. No orders, token renewal or .env loading."""
import argparse
import asyncio
import csv
import hashlib
import io
import json
import logging
import os
import sqlite3
import struct
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from fills import number

MASTER_URL = 'https://images.dhan.co/api-data/api-scrip-master-detailed.csv'
MAX_MASTER = 128*1024*1024


def utcnow():
    return datetime.now(timezone.utc)


def audit(path):
    """Read-only integrity checks; intact data is not replay-ready evidence."""
    issues = {}
    def issue(code):
        issues[code] = issues.get(code, 0) + 1
    def aware(value):
        stamp = datetime.fromisoformat(value)
        if stamp.utcoffset() is None:
            raise ValueError('Aware archive timestamps required')
        return stamp
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        masters=db.execute('SELECT COUNT(*),MIN(captured_at),MAX(captured_at) FROM masters').fetchone()
        packets=db.execute('SELECT COUNT(*),MIN(received_at),MAX(received_at) FROM packets').fetchone()
        captures = {}
        for mid, captured, digest, raw in db.execute('SELECT id,captured_at,sha256,csv FROM masters'):
            if hashlib.sha256(raw).hexdigest() != digest:
                issue('MASTER_HASH_MISMATCH')
            try:
                captures[mid] = aware(captured)
            except (ValueError, TypeError):
                issue('INVALID_MASTER_TIME')
        previous = None
        usable_depth = 0
        for mid, received, metadata, raw in db.execute('SELECT master_id,received_at,metadata,raw FROM packets ORDER BY id'):
            try:
                at = aware(received)
                if previous is not None and at < previous:
                    issue('RECEIPT_TIME_REGRESSION')
                previous = at
                if mid not in captures:
                    issue('MISSING_VALID_MASTER')
                elif captures[mid] > at:
                    issue('MASTER_CAPTURE_AFTER_PACKET')
                decoded = decode_full(raw, at)
                if decoded is None:
                    issue('NON_FULL_PACKET')
                    continue
                if json.loads(metadata) != decoded:
                    issue('PARSED_RAW_MISMATCH')
                if (number(decoded['bid']) > 0 and number(decoded['ask']) >= number(decoded['bid'])
                        and decoded['bid_quantity'] > 0 and decoded['ask_quantity'] > 0):
                    usable_depth += 1
            except (ValueError, TypeError, OverflowError, OSError, struct.error):
                issue('INVALID_PACKET_OR_TIME')
    blockers = ['UNDOCUMENTED_BOOK_TIMESTAMP', 'UNVERIFIED_TICK_UNITS',
                'NO_RECORDED_BAR_AVAILABILITY', 'CONTRACT_COVERAGE_NOT_VALIDATED']
    if not masters[0]: blockers.append('NO_DATED_MASTER')
    if not packets[0]: blockers.append('NO_MARKET_PACKETS')
    if issues: blockers.append('ARCHIVE_INTEGRITY_ERRORS')
    return {'masters':masters[0],'master_capture_from':masters[1],'master_capture_to':masters[2],
            'packets':packets[0],'received_from':packets[1],'received_to':packets[2],
            'integrity_ok':not issues,'integrity_issues':issues,
            'positive_two_sided_depth_packets':usable_depth,'replay_blockers':blockers,
            'strict_replay_ready':False,'reason':'Captured Dhan full packets lack a documented book timestamp'}


class Recorder:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS masters (id TEXT PRIMARY KEY, captured_at TEXT NOT NULL, sha256 TEXT NOT NULL, csv BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS packets (id INTEGER PRIMARY KEY, master_id TEXT NOT NULL, received_at TEXT NOT NULL, metadata TEXT NOT NULL, raw BLOB NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS packets_master ON packets(master_id,id)')

    def save_master(self, data):
        if not data or len(data)>MAX_MASTER:
            raise ValueError('Master size invalid')
        reader=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
        required={'EXCH_ID','SEGMENT','SECURITY_ID','INSTRUMENT','UNDERLYING_SYMBOL','LOT_SIZE','SM_EXPIRY_DATE','STRIKE_PRICE','OPTION_TYPE','TICK_SIZE'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('Master schema invalid')
        if not any(r.get('INSTRUMENT')=='OPTIDX' for r in reader):
            raise ValueError('Master contains no index options')
        captured=utcnow().isoformat(); digest=hashlib.sha256(data).hexdigest()
        identity=hashlib.sha256((captured+digest).encode()).hexdigest()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO masters VALUES (?,?,?,?)',(identity,captured,digest,data))
        return identity

    def instruments(self, master_id, wanted):
        if not isinstance(wanted,list) or not 1<=len(wanted)<=50:
            raise ValueError('Choose 1 to 50 exact option contracts')
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute('SELECT captured_at,sha256,csv FROM masters WHERE id=?',(master_id,)).fetchone()
        if not row or hashlib.sha256(row[2]).hexdigest()!=row[1]:
            raise ValueError('Master missing or hash mismatch')
        if datetime.fromisoformat(row[0]).date()!=utcnow().date():
            raise ValueError('Capture a current dated master before subscribing')
        keys=[(x['ExchangeSegment'],x['SecurityId']) for x in wanted]
        if len(set(keys))!=len(keys) or any(e not in ('NSE_FNO','BSE_FNO') or not isinstance(s,str) or not s.isdigit() for e,s in keys):
            raise ValueError('Invalid or duplicate option subscriptions')
        selected={(e[:3],s):[] for e,s in keys}
        for r in csv.DictReader(io.StringIO(row[2].decode('utf-8-sig'))):
            identity=(r['EXCH_ID'],r['SECURITY_ID'])
            if identity in selected and r['SEGMENT']=='D': selected[identity].append(r)
        for segment,sid in keys:
            matches=selected[(segment[:3],sid)]
            if len(matches)!=1 or matches[0]['INSTRUMENT']!='OPTIDX' or matches[0]['UNDERLYING_SYMBOL'] not in ('NIFTY','BANKNIFTY','SENSEX'):
                raise ValueError('Subscription does not exactly match index-option master')
            if matches[0]['SM_EXPIRY_DATE']<utcnow().date().isoformat():
                raise ValueError('Cannot subscribe an expired contract')
        return keys

    def append(self, master_id, packet, received_at):
        decoded=decode_full(packet,received_at)
        if decoded is None:
            return False
        with closing(sqlite3.connect(self.path)) as db, db:
            row=db.execute('SELECT captured_at FROM masters WHERE id=?',(master_id,)).fetchone()
            if not row or datetime.fromisoformat(row[0])>received_at:
                raise ValueError('Point-in-time master unavailable')
            db.execute('INSERT INTO packets(master_id,received_at,metadata,raw) VALUES (?,?,?,?)',
                       (master_id,received_at.isoformat(),json.dumps(decoded),packet))
        return True


def decode_full(packet, received_at):
    if received_at.utcoffset() is None or len(packet)<8:
        raise ValueError('Invalid packet/time')
    code,length,segment,sid=struct.unpack_from('<BHB I',packet)
    if length!=len(packet):
        raise ValueError('Packet length mismatch')
    if code==50:
        raise ValueError('Provider disconnected research feed')
    if code!=8:
        return None
    if len(packet)!=162 or segment not in (2,8) or sid<=0:
        raise ValueError('Unsupported full option packet')
    ltt=struct.unpack_from('<I',packet,14)[0]
    bq,aq,_,_,bid,ask=struct.unpack_from('<iiHHff',packet,62)
    if bq<0 or aq<0: raise ValueError('Invalid depth quantities')
    # Preserve float32 precision as received; tick-grid normalization is separate.
    bid,ask=number(bid),number(ask)
    last_trade=datetime.fromtimestamp(ltt,timezone.utc) if ltt else None
    return dict(security_id=str(sid),exchange_segment='NSE_FNO' if segment==2 else 'BSE_FNO',
                bid=str(bid),ask=str(ask),bid_quantity=bq,ask_quantity=aq,
                last_trade_at=last_trade.isoformat() if last_trade else None,
                received_at=received_at.isoformat(),source_at=None,
                source_time_kind='LAST_TRADE_ONLY',strict_replay_ready=False,
                reason='Dhan full packet has no separately documented book timestamp')


async def capture(recorder, master_id, instruments, seconds):
    from websockets.asyncio.client import connect
    if type(seconds) is not int or not 1<=seconds<=900:
        raise ValueError('Capture duration must be 1 to 900 seconds')
    keys=recorder.instruments(master_id,instruments)
    token,client=os.environ.get('DHAN_ACCESS_TOKEN'),os.environ.get('DHAN_CLIENT_ID')
    if not token or not client:
        raise ValueError('Existing process credentials required; recorder never renews')
    # Suppress library URL diagnostics: the provider requires credentials in URL.
    logger=logging.getLogger('paper.capture.transport'); logger.disabled=True
    url='wss://api-feed.dhan.co?'+urlencode(dict(version='2',token=token,clientId=client,authType='2'))
    count=0; total=0
    async with connect(url,logger=logger,max_size=1024*1024,open_timeout=10) as ws:
        await ws.send(json.dumps({'RequestCode':21,'InstrumentCount':len(keys),
                                 'InstrumentList':[dict(ExchangeSegment=e,SecurityId=s) for e,s in keys]}))
        end=time.monotonic()+seconds
        while time.monotonic()<end and count<100000 and total<64*1024*1024:
            try: raw=await asyncio.wait_for(ws.recv(),end-time.monotonic())
            except asyncio.TimeoutError: break
            if not isinstance(raw,bytes): raise ValueError('Unexpected feed response')
            received=utcnow(); total+=len(raw); offset=0
            while offset<len(raw):
                if len(raw)-offset<8: raise ValueError('Truncated feed header')
                length=struct.unpack_from('<H',raw,offset+1)[0]
                if length<8 or offset+length>len(raw): raise ValueError('Truncated feed packet')
                packet=raw[offset:offset+length]; decoded=decode_full(packet,received)
                if decoded and (decoded['exchange_segment'],decoded['security_id']) not in keys:
                    raise ValueError('Unrequested instrument')
                count+=int(recorder.append(master_id,packet,received)); offset+=length
    return count


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['master','feed','audit'])
    parser.add_argument('database',type=Path)
    parser.add_argument('--master-id')
    parser.add_argument('--instruments',type=Path)
    parser.add_argument('--seconds',type=int,default=60)
    args=parser.parse_args()
    try:
        if args.command=='audit':
            print(json.dumps(audit(args.database)));return
        recorder=Recorder(args.database)
        if args.command=='master':
            with urlopen(MASTER_URL,timeout=45) as response: data=response.read(MAX_MASTER+1)
            print(json.dumps({'master_id':recorder.save_master(data),'bytes':len(data)}))
        else:
            if not args.instruments or not args.master_id: raise ValueError('Master and subscription file required')
            n=asyncio.run(capture(recorder,args.master_id,json.loads(args.instruments.read_text()),args.seconds))
            print(json.dumps({'packets':n,'strict_replay_ready':False}))
    except Exception:
        # Never stringify network exceptions containing a credential-bearing URL.
        raise SystemExit('Research capture failed; check inputs, entitlement and connectivity. No renewal attempted.') from None


if __name__=='__main__': main()

import json
import sqlite3
import struct
import tempfile
import unittest
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from recording import Recorder, decode_full, utcnow, audit
from master_snapshot import resolve_archived

EXPIRY=(utcnow()+timedelta(days=7)).date().isoformat()
CSV=b'EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,UNDERLYING_SYMBOL,LOT_SIZE,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE,TICK_SIZE\nNSE,D,123,OPTIDX,NIFTY,10,2026-09-29,25000,CE,5\n'.replace(b'2026-09-29',EXPIRY.encode())


def packet():
    p=bytearray(162)
    struct.pack_into('<BHBI',p,0,8,162,2,123)
    struct.pack_into('<I',p,14,int(utcnow().timestamp()))
    struct.pack_into('<IIHHff',p,62,20,30,2,3,100,101)
    return bytes(p)


class RecordingTests(unittest.TestCase):
    def test_audit_empty_and_valid_archive_is_not_replay_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.db'; recorder=Recorder(path)
            self.assertIn('NO_DATED_MASTER',audit(path)['replay_blockers'])
            mid=recorder.save_master(CSV)
            self.assertIn('NO_MARKET_PACKETS',audit(path)['replay_blockers'])
            recorder.append(mid,packet(),utcnow())
            before=path.read_bytes(); result=audit(path)
            self.assertEqual(before,path.read_bytes())
            self.assertTrue(result['integrity_ok'])
            self.assertEqual(result['positive_two_sided_depth_packets'],1)
            self.assertFalse(result['strict_replay_ready'])
            self.assertIn('NO_RECORDED_BAR_AVAILABILITY',result['replay_blockers'])

    def test_audit_detects_modified_metadata_master_and_orphan(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.db'; recorder=Recorder(path);mid=recorder.save_master(CSV)
            recorder.append(mid,packet(),utcnow())
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("UPDATE masters SET sha256='modified'")
                db.execute("UPDATE packets SET master_id='missing', metadata='{}'")
            result=audit(path)
            self.assertFalse(result['integrity_ok'])
            for code in ('MASTER_HASH_MISMATCH','MISSING_VALID_MASTER','PARSED_RAW_MISMATCH'):
                self.assertEqual(result['integrity_issues'][code],1)

    def test_audit_rejects_naive_times_and_malformed_raw(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.db'; recorder=Recorder(path);mid=recorder.save_master(CSV)
            recorder.append(mid,packet(),utcnow())
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("UPDATE masters SET captured_at='2026-09-22T00:00:00'")
                db.execute("UPDATE packets SET raw=?",(b'bad',))
            result=audit(path)
            self.assertIn('INVALID_MASTER_TIME',result['integrity_issues'])
            self.assertIn('INVALID_PACKET_OR_TIME',result['integrity_issues'])

    def test_last_trade_is_not_book_time(self):
        q=decode_full(packet(),utcnow())
        self.assertEqual(q['bid'],'100.0');self.assertEqual(q['ask_quantity'],30)
        self.assertIsNone(q['source_at']); self.assertFalse(q['strict_replay_ready'])
        self.assertIsNotNone(q['last_trade_at'])
        with self.assertRaises(ValueError):decode_full(packet()[:-1],utcnow())

    def test_persistence_and_point_in_time_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.db'; recorder=Recorder(path);mid=recorder.save_master(CSV)
            self.assertEqual(recorder.instruments(mid,[dict(ExchangeSegment='NSE_FNO',SecurityId='123')]),[('NSE_FNO','123')])
            recorder.append(mid,packet(),utcnow())
            criteria=dict(valid_until=utcnow()+timedelta(days=1),event_at=utcnow(),exchange='NSE',security_id='123',symbol='NIFTY',expiry=EXPIRY,strike='25000',side='CE',tick_divisor='100')
            self.assertEqual(resolve_archived(path,mid,**criteria).tick_size,'0.05')
            with self.assertRaises(ValueError):recorder.append(mid,packet(),utcnow()-timedelta(days=1))
            with closing(sqlite3.connect(path)) as db:
                stored=json.loads(db.execute('SELECT metadata FROM packets').fetchone()[0])
                self.assertFalse(stored['strict_replay_ready'])
            with self.assertRaises(ValueError):recorder.instruments(mid,[dict(ExchangeSegment='NSE_FNO',SecurityId='999')])
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("UPDATE masters SET sha256='modified'")
            with self.assertRaises(ValueError):resolve_archived(path,mid,**criteria)

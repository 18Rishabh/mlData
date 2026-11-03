import json,sqlite3,tempfile,unittest,zlib
from pathlib import Path
from archive_audit import audit

class AuditTests(unittest.TestCase):
    def test_missing_source_is_not_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.db'
            with sqlite3.connect(path) as db:
                db.execute('CREATE TABLE chain_snapshots(provider,symbol,received_at,payload)')
                db.execute('INSERT INTO chain_snapshots VALUES(?,?,?,?)',('dhan','NIFTY','2026-09-22T04:00:00Z',zlib.compress(json.dumps({'received_at':'2026-09-22T04:00:00Z','source_at':None,'rows':[]}).encode())))
            db.close()
            before=path.read_bytes();result=audit(path,'NIFTY')
            self.assertEqual(result['snapshots'],1)
            self.assertEqual(result['with_source_time'],0)
            self.assertEqual(path.read_bytes(),before)

    def test_leg_coverage_requires_same_leg_identity_depth_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'archive.db'
            row={'strike':73000,'ce_bid':100,'ce_ask':101,'ce_bid_quantity':20,'ce_ask_quantity':20,'ce_security_id':'123','ce_lot_size':20,
                 'pe_bid':102,'pe_ask':100,'pe_bid_quantity':20,'pe_ask_quantity':20,'pe_security_id':'124','pe_lot_size':20}
            with sqlite3.connect(path) as db:
                db.execute('CREATE TABLE chain_snapshots(provider,symbol,received_at,payload)')
                for stamp,item in [('2026-10-05T20:00:00Z',row),('bad',{**row,'ce_security_id':None})]:
                    db.execute('INSERT INTO chain_snapshots VALUES(?,?,?,?)',('dhan','SENSEX',stamp,zlib.compress(json.dumps({'rows':[item]}).encode())))
            db.close()
            result=audit(path,'SENSEX')
            self.assertEqual(result['legs'],4)
            self.assertEqual(result['valid_book_legs'],2)
            self.assertEqual(result['identified_book_legs'],1)
            self.assertEqual(result['sized_book_legs'],1)
            self.assertEqual(result['invalid_received_times'],1)
            self.assertEqual(result['session_counts'],{'2026-10-06':1})

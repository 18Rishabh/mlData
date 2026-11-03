import tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from master_snapshot import resolve

class MasterTests(unittest.TestCase):
    def test_exact_match_and_no_backdating(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'master.csv'
            path.write_text('EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,UNDERLYING_SYMBOL,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE,LOT_SIZE,TICK_SIZE\nNSE,D,123,OPTIDX,NIFTY,2026-09-29,23000,CE,10,5\n')
            now=datetime(2026,9,22,tzinfo=timezone.utc)
            args=dict(captured_at=now,valid_until=now+timedelta(days=1),event_at=now,exchange='NSE',security_id='123',symbol='NIFTY',expiry='2026-09-29',strike='23000',side='CE',tick_divisor='100')
            self.assertEqual(resolve(path,**args).tick_size,'0.05')
            with self.assertRaises(ValueError):resolve(path,**{**args,'event_at':now-timedelta(seconds=1)})
            with self.assertRaises(ValueError):resolve(path,**{**args,'strike':'23100'})

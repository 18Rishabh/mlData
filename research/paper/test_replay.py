import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fills import Quote
from journal import Intent
from replay import Replay
from contracts import Contract


SESSIONS={'2026-09-22':['2026-09-22T03:45:00+00:00','2026-09-22T10:00:00+00:00']}

class ReplayTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'replay.db'
        self.engine=Replay(self.path,capital='10000',max_entry_spend='2000',daily_loss_limit='100',sessions=SESSIONS)
        self.time=datetime(2026,9,22,4,tzinfo=timezone.utc)
        self.intent=Intent('entry','fixture','fake','NIFTY','2026-09-29','CE','BUY',10,10,'100')

    def run_event(self,intent,second=1,bid='99',ask='100',size=10):
        stamp=self.time+timedelta(seconds=second)
        quote=Quote('fake','NIFTY','2026-09-29','CE',stamp,stamp,bid,ask,size,size)
        contract=Contract(intent.security_id,intent.symbol,intent.expiry,intent.option_side,10,'0.05',self.time-timedelta(days=1),self.time+timedelta(days=1))
        return self.engine.process(intent,quote,contract=contract,submitted_at=self.time,now=stamp,latency_ms=0,max_age_ms=1000,adverse_slippage='0',fee_per_unit='0.1')

    def test_restart_duplicate_pause_and_exit_accounting(self):
        first=self.run_event(self.intent)
        self.engine=Replay(self.path,capital='10000',max_entry_spend='2000',daily_loss_limit='100',sessions=SESSIONS)
        self.assertEqual(self.run_event(self.intent),first)
        self.assertEqual(self.engine.state()['cash'],'8999.0')
        self.engine.pause_entries(True)
        self.run_event(replace(self.intent,event_id='exit',action='SELL',limit_price='109'),2,'110','111')
        state=self.engine.state()
        self.assertIsNone(state['position'])
        self.assertEqual(state['realized'],'98.0')
        self.assertEqual(state['cash'],'10098.0')
        self.assertEqual(self.run_event(replace(self.intent,event_id='next'),3)['reason'],'ENTRIES_PAUSED')

    def test_budget_conflict_shorting_and_liquidity_reuse(self):
        self.assertEqual(self.run_event(replace(self.intent,event_id='large',quantity=30))['reason'],'ENTRY_SPEND_LIMIT')
        self.assertEqual(self.run_event(replace(self.intent,event_id='short',action='SELL'))['reason'],'NO_MATCHING_LONG_POSITION')
        self.run_event(self.intent)
        with self.assertRaises(ValueError):self.run_event(replace(self.intent,limit_price='101'))
        self.assertEqual(self.run_event(replace(self.intent,event_id='exit',action='SELL',limit_price='99'))['reason'],'QUOTE_ALREADY_CONSUMED')

    def test_configuration_and_time_rejected(self):
        with self.assertRaises(ValueError):Replay(self.path,capital='20000',max_entry_spend='2000',daily_loss_limit='100',sessions=SESSIONS)
        self.run_event(self.intent,2)
        with self.assertRaises(ValueError):self.run_event(replace(self.intent,event_id='old'),1)


    def test_loss_limit_persists_and_blocks_entries(self):
        self.run_event(self.intent)
        self.run_event(replace(self.intent,event_id='loss',action='SELL',limit_price='80'),2,'80','81')
        self.engine=Replay(self.path,capital='10000',max_entry_spend='2000',daily_loss_limit='100',sessions=SESSIONS)
        self.assertEqual(self.run_event(replace(self.intent,event_id='retry'),3)['reason'],'DAILY_LOSS_LIMIT')
        self.assertEqual(self.engine.state()['daily_realized']['2026-09-22'],'-202.0')

    def test_session_and_expiry(self):
        self.assertEqual(self.run_event(replace(self.intent,expiry='2026-09-21'))['reason'],'CONTRACT_EXPIRED')
        self.assertEqual(self.run_event(replace(self.intent,event_id='late'),30000)['reason'],'OUTSIDE_SUPPLIED_SESSION')
        self.assertIsNone(self.engine.state()['position'])

    def test_pause_and_loss_do_not_block_partial_exit(self):
        self.run_event(replace(self.intent,quantity=20,limit_price='99'),1,ask='99',size=20)
        self.engine.pause_entries(True)
        result=self.run_event(replace(self.intent,event_id='exit',action='SELL',limit_price='80'),2,'80','81')
        self.assertEqual(result['status'],'FILLED')
        self.assertEqual(self.engine.state()['position']['quantity'],10)
        final=self.run_event(replace(self.intent,event_id='exit-rest',action='SELL',limit_price='80'),3,'80','81')
        self.assertEqual(final['status'],'FILLED')
        self.assertIsNone(self.engine.state()['position'])


    def test_unrealized_halt_and_exit_after_recovery(self):
        self.run_event(self.intent)
        stamp=self.time+timedelta(seconds=2)
        quote=Quote('fake','NIFTY','2026-09-29','CE',stamp,stamp,'80','81',10,10)
        result=self.engine.mark(quote,now=stamp,max_age_ms=1000,exit_fee_per_unit='0.1')
        self.assertEqual(result['unrealized_net'],'-202.0')
        self.assertEqual(result['equity'],'9798.0')
        self.assertIn('2026-09-22',self.engine.state()['halted_days'])
        self.run_event(replace(self.intent,event_id='exit',action='SELL',limit_price='110'),3,'110','111')
        self.assertEqual(self.run_event(replace(self.intent,event_id='new'),4)['reason'],'DAILY_LOSS_LIMIT')

    def test_stale_mark_unknown_not_zero(self):
        self.run_event(self.intent)
        stamp=self.time+timedelta(seconds=2)
        quote=Quote('fake','NIFTY','2026-09-29','CE',stamp,stamp,'80','81',10,10)
        result=self.engine.mark(quote,now=stamp+timedelta(seconds=2),max_age_ms=1000,exit_fee_per_unit='0.1')
        self.assertEqual(result['status'],'UNAVAILABLE')
        self.assertIsNone(result['equity'])

    def test_contract_grid_and_lot_validation(self):
        with self.assertRaises(ValueError):self.run_event(replace(self.intent,limit_price='100.01'))
        with self.assertRaises(ValueError):self.run_event(replace(self.intent,lot_size=5))
        self.assertIsNone(self.engine.state()['position'])


    def test_contract_time_and_identity(self):
        contract=Contract('fake','NIFTY','2026-09-29','CE',10,'0.05',self.time,self.time+timedelta(seconds=10))
        with self.assertRaises(ValueError):contract.validate(self.intent,self.time,self.time+timedelta(seconds=10))
        with self.assertRaises(ValueError):contract.validate(replace(self.intent,security_id='other'),self.time,self.time)
        with self.assertRaises(ValueError):contract.validate(self.intent,self.time-timedelta(seconds=1),self.time)

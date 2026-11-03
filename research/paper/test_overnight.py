import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from dataclasses import replace
from replay import Replay
from fills import Quote
from contracts import Contract
from journal import Intent


class OvernightTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'ledger.db'
        self.config=dict(capital='10000',max_entry_spend='2000',daily_loss_limit='100',sessions={
            day:[day+'T03:45:00+00:00',day+'T10:00:00+00:00'] for day in ['2026-09-22','2026-09-23']})
        self.r=Replay(self.path,**self.config)
        self.i=Intent('buy','test','1','NIFTY','2026-09-29','CE','BUY',10,10,'100')
        self.c=Contract('1','NIFTY','2026-09-29','CE',10,'0.05',datetime.fromisoformat('2026-09-22T00:00:00+00:00'),datetime.fromisoformat('2026-09-24T00:00:00+00:00'))

    def quote(self,stamp,bid):
        at=datetime.fromisoformat(stamp)
        return Quote('1','NIFTY','2026-09-29','CE',at,at,str(bid),str(bid+1),10,10)

    def order(self,intent,q):
        return self.r.process(intent,q,contract=self.c,submitted_at=q.source_at,now=q.source_at,latency_ms=0,max_age_ms=2000,adverse_slippage='0',fee_per_unit='0.1')

    def test_gap_loss_against_close_not_lifetime_profit_and_restart(self):
        self.order(self.i,self.quote('2026-09-22T04:00:00+00:00',99))
        q=self.quote('2026-09-22T09:59:59+00:00',120)
        self.r.mark(q,now=q.source_at,max_age_ms=2000,exit_fee_per_unit='0.1')
        self.r.settle(at=q.source_at+timedelta(seconds=1),max_age_ms=2000)
        self.r=Replay(self.path,**self.config)
        q=self.quote('2026-09-23T03:45:01+00:00',105)
        v=self.r.mark(q,now=q.source_at,max_age_ms=2000,exit_fee_per_unit='0.1')
        self.assertEqual(v['combined_risk_pnl'],'-150.0')
        self.assertEqual(v['unrealized_net'],'48.0')
        self.assertIn('2026-09-23',self.r.state()['halted_days'])
        q=self.quote('2026-09-23T03:45:02+00:00',106)
        self.order(replace(self.i,event_id='sell',action='SELL',limit_price='100'),q)
        self.assertEqual(self.r.state()['daily_pnl']['net'],'-140.0')

    def test_missing_close_never_invents_baseline_and_exit_allowed(self):
        self.order(self.i,self.quote('2026-09-22T04:00:00+00:00',99))
        with self.assertRaises(ValueError):self.r.settle(at=datetime.fromisoformat('2026-09-22T10:00:00+00:00'),max_age_ms=2000)
        q=self.quote('2026-09-23T03:45:01+00:00',105)
        v=self.r.mark(q,now=q.source_at,max_age_ms=2000,exit_fee_per_unit='0.1')
        self.assertIsNone(v['combined_risk_pnl'])
        self.assertEqual(self.order(replace(self.i,event_id='sell',action='SELL',limit_price='100'),q)['status'],'FILLED')
        q=self.quote('2026-09-23T03:45:02+00:00',99)
        self.assertEqual(self.order(replace(self.i,event_id='again'),q)['reason'],'DAILY_BASELINE_UNAVAILABLE')

    def test_stale_close_and_wrong_close_rejected(self):
        self.order(self.i,self.quote('2026-09-22T04:00:00+00:00',99))
        q=self.quote('2026-09-22T09:00:00+00:00',105)
        self.r.mark(q,now=q.source_at,max_age_ms=2000,exit_fee_per_unit='0.1')
        for stamp in ['2026-09-22T10:00:00+00:00','2026-09-22T09:59:59+00:00']:
            with self.assertRaises(ValueError):self.r.settle(at=datetime.fromisoformat(stamp),max_age_ms=2000)

import unittest,tempfile,sqlite3
from pathlib import Path
from contextlib import closing
from datetime import datetime,timedelta
from types import SimpleNamespace as NS
from app.services import paper_plans as p
from app.services.market_data import IST

NOW=datetime(2026,10,6,10,0,tzinfo=IST)
def snapshot(now,held=False,symbol='NIFTY'):
    row=NS(strike=25000,ce_security_id='123',ce_bid=100,ce_ask=101,ce_bid_quantity=100,ce_ask_quantity=100,ce_lot_size=None)
    setup={'id':'Previous-day high','state':'CONFIRMED','direction':'UP','trigger':25010,'invalidation':25000,'next_level':25100,
           'retest':{'status':'HELD' if held else 'AWAITING_RETEST','as_of':now if held else None}}
    return NS(provider='dhan',snapshot_id='fixture',market=NS(symbol=symbol),quality=NS(usable_for_analysis=True),
              options=NS(expiry='2026-10-13',spot=25020,rows=[row],received_at=now,source_at=None),
              research=NS(frames=[NS(minutes=m,as_of=now,history_complete=True,direction='UPTREND') for m in (5,15)],
              chart_bars={'5':[NS(time=now-timedelta(minutes=5),close=25020)]},setups=[setup],
              market_view={'status':'READY','phase':'SUPPORTED','as_of':now.isoformat(),'direction':'UP','option_watch':{'signal':'CE WATCH','received_at':now.isoformat()}}))

class PlanTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'plans.db'
        with closing(sqlite3.connect(self.path)) as db,db:p.initialize(db)
    def tearDown(self):self.temp.cleanup()
    def items(self,now=NOW):return p.report(self.path,'2026-10-06',now)['items']
    def create(self,symbol='NIFTY'):
        p.record(self.path,snapshot(NOW,symbol=symbol),NOW)
        at=NOW+timedelta(seconds=30);s=snapshot(at,True,symbol);p.record(self.path,s,at)
        return s,at
    def test_cold_start_does_not_replay_held_retest(self):
        p.record(self.path,snapshot(NOW,True),NOW)
        self.assertEqual(self.items(),[])
    def test_immutable_contract_and_levels_then_invalidation(self):
        s,at=self.create();original=self.items()[0]['plan']
        later=at+timedelta(seconds=30);s.options.received_at=later
        s.research.setups[0]['invalidation']=24000
        s.options.rows[0].ce_bid=103;s.options.rows[0].ce_ask=104
        p.record(self.path,s,later)
        self.assertEqual(self.items()[0]['plan'],original)
        self.assertEqual(self.items()[0]['observed_change_per_unit'],2)
        later+=timedelta(seconds=30);s.options.received_at=later
        s.research.chart_bars['5']=[NS(time=later-timedelta(minutes=5),close=24990)]
        p.record(self.path,s,later)
        self.assertEqual(self.items()[0]['status'],'INVALIDATED')
    def test_stale_and_recovery_baseline(self):
        s,at=self.create();s.quality.usable_for_analysis=False;p.record(self.path,s,at)
        self.assertEqual(self.items()[0]['status'],'DATA_GAP')
        later=at+timedelta(seconds=30);p.record(self.path,snapshot(later,True),later)
        self.assertEqual(len(self.items()),1)
    def test_restart_gap_and_contract_change_never_substitute(self):
        s,at=self.create();later=at+timedelta(seconds=30)
        s.options.received_at=later;s.options.rows[0].ce_security_id='456';p.record(self.path,s,later)
        self.assertEqual(self.items()[0]['status'],'QUOTE_UNAVAILABLE')
        self.assertEqual(self.items()[0]['plan']['contract']['security_id'],'123')
    def test_expiry_without_snapshot_does_not_invent_exit(self):
        s,at=self.create();p.expire(self.path,at+timedelta(minutes=31))
        row=self.items()[0];self.assertEqual(row['status'],'TIME_ENDED')
        self.assertEqual(row['latest_quote']['received_at'],at.isoformat())
    def test_two_symbols_separate_observations_no_positions(self):
        self.create();self.create('SENSEX')
        self.assertEqual(len(self.items()),2)
        self.assertTrue(all('Not sized' in r['plan']['profile']['sizing_status'] for r in self.items()))
    def test_short_restart_dedup_and_long_gap(self):
        s,at=self.create();p.record(self.path,s,at)
        self.assertEqual(len(self.items()),1)
        later=at+timedelta(seconds=121);s.options.received_at=later;p.record(self.path,s,later)
        self.assertEqual(self.items()[0]['status'],'DATA_GAP')
    def test_same_day_expiry_and_invalid_books_rejected(self):
        s=snapshot(NOW,True);s.options.expiry='2026-10-06';self.assertEqual(p.candidate(s,NOW),[])
        s.options.expiry='2026-10-13';s.options.rows[0].ce_ask_quantity=0;self.assertEqual(p.candidate(s,NOW),[])

class PlanApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_and_date_validation(self):
        import httpx
        from fastapi import FastAPI
        from app.api.routes import router
        app=FastAPI();app.include_router(router);app.state.notifications=None
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
            self.assertFalse((await client.get('/api/v1/paper-plans')).json()['enabled'])
            self.assertEqual((await client.get('/api/v1/paper-plans?day=bad')).status_code,422)

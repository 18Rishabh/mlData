from copy import deepcopy
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import tempfile
import unittest
import httpx
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.equity_backtest import backtest
from app.services.equity_paper import EquityPaper
from app.services.market_data import timestamp
from tests.equity_study_fixture import NOW,config,dataset
from tests.test_equity_research import config as paper_config,item,packet,NOW as PAPER_NOW


class BarStudyTests(unittest.TestCase):
    def test_continuous_prefix_accepts_72_cash_bars_without_inventing_auction_bars(self):
        data=dataset()
        data['intraday']=[b for b in data['intraday'] if timestamp(b['time']).astimezone(NOW.tzinfo).strftime('%H:%M')<'15:15']
        report=backtest(data,config(),NOW)
        self.assertEqual(report['model'],'nse-cash-orb-bars-v2')
        self.assertEqual(report['all']['complete_sessions'],len(data['sessions']))
        self.assertTrue(all(r['expected_bars']==72 and r['missing_bars']==0 for r in report['sessions']))
        with self.assertRaises(ValueError):backtest(data,{k:v for k,v in config().items() if k!='session_policy'},NOW)

    def test_independent_next_open_and_fixed_chronological_holdout(self):
        report=backtest(dataset(),config(),NOW)
        self.assertEqual(report['classification'],'SYNTHETIC_TEST')
        self.assertFalse(report['live_execution_qualified'])
        self.assertEqual(len(report['split']['holdout']),3)
        self.assertLess(report['split']['development'][-1],report['split']['holdout'][0])
        trade=report['sessions'][0]['trade']
        self.assertEqual(timestamp(trade['entry_at']).astimezone(NOW.tzinfo).strftime('%H:%M'),'09:40')
        self.assertEqual(timestamp(trade['known_at']),timestamp(trade['entry_at']))
        self.assertEqual(trade['exit_timing'],'WITHIN_BAR_TIME_UNKNOWN')
        self.assertEqual(timestamp(trade['exit_at']).astimezone(NOW.tzinfo).strftime('%H:%M'),'09:50')
        self.assertEqual(report['all']['complete_sessions'],len(dataset()['sessions']))
        self.assertLess(report['double_cost_holdout']['net_pnl'],report['holdout']['net_pnl'])

    def test_later_prices_and_same_day_daily_close_cannot_change_earlier_entry(self):
        original=dataset();base=backtest(original,config(),NOW)
        other=deepcopy(original);first=other['sessions'][0]
        for b in other['daily']:
            if timestamp(b['time']).date().isoformat()>=first:b.update(open=1,high=2,low=.5,close=1)
        for b in other['intraday']:
            if timestamp(b['time']).astimezone(NOW.tzinfo).date().isoformat()>first:b.update(open=10,high=11,low=9,close=10)
        changed=backtest(other,config(),NOW)
        self.assertEqual(changed['sessions'][0]['trade'],base['sessions'][0]['trade'])

    def test_stop_first_on_ambiguous_ohlc_and_worse_gap_stop(self):
        for gap in (False,True):
            data=dataset();bar=data['intraday'][6]
            bar.update(open=90 if gap else 104,high=121,low=89 if gap else 97,close=104)
            row=backtest(data,config(),NOW)['sessions'][0]
            self.assertLess(row['trade']['pnl'],0)
            if gap:
                self.assertLess(row['trade']['exit'],90)
                self.assertEqual(row['trade']['exit_timing'],'BAR_OPEN')
            else:self.assertEqual(row['ambiguous_bars'],1)

    def test_missing_day_or_mid_position_bar_is_unavailable_not_zero(self):
        for missing_day in (False,True):
            data=dataset();day=data['sessions'][0]
            if missing_day:data['intraday']=data['intraday'][75:]
            else:data['intraday'].pop(6)
            report=backtest(data,config(),NOW);row=report['sessions'][0]
            self.assertEqual(row['date'],day);self.assertIsNone(row['net_pnl'])
            self.assertIsNone(report['all']['net_pnl'])
            if not missing_day:self.assertIsNone(row['trade']['pnl'])

    def test_warmup_and_missing_daily_volume_are_unknown_but_zero_is_observed(self):
        for mode in ('warmup','missing','zero'):
            data=dataset()
            if mode=='warmup':data['daily']=data['daily'][-10:]
            else:
                for bar in data['daily']:bar['volume']=None if mode=='missing' else 0
            row=backtest(data,config(),NOW)['sessions'][0]
            self.assertIsNone(row['trade'])
            if mode=='zero':self.assertEqual(row['net_pnl'],0);self.assertFalse(row['daily_filter'])
            else:self.assertIsNone(row['net_pnl']);self.assertIsNone(row['daily_filter'])

    def test_missing_bar_before_confirmation_blocks_later_chasing(self):
        data=dataset();data['intraday'].pop(1)
        row=backtest(data,config(),NOW)['sessions'][0]
        self.assertFalse(row['attempted']);self.assertIsNone(row['trade'])

    def test_position_costed_cash_and_planned_risk_are_bounded(self):
        report=backtest(dataset(),config(),NOW)
        for row in report['sessions']:
            t=row['trade'];self.assertLessEqual(t['entry_total'],10000)
        data=dataset();data['intraday'][6].update(high=105,low=97,close=104)
        loss=backtest(data,config(),NOW)['sessions'][0]['trade']['pnl']
        self.assertGreaterEqual(loss,-250)

    def test_rejects_bad_schema_grid_duplicates_current_day_and_nonfinite(self):
        variants=[]
        p=dataset();p['schema']='decision-log';variants.append(p)
        p=dataset();p['intraday'][1]['time']=p['intraday'][0]['time'];variants.append(p)
        p=dataset();p['sessions'][-1]=NOW.date().isoformat();variants.append(p)
        p=dataset();p['intraday'][0]['close']=float('nan');variants.append(p)
        p=dataset();p['intraday'][0].update(open=1e300,high=1e300,low=1e300,close=1e300);variants.append(p)
        p=dataset();p['intraday'][0]['time']=(timestamp(p['intraday'][0]['time'])+timedelta(minutes=1)).isoformat();variants.append(p)
        for p in variants:
            with self.assertRaises(ValueError):backtest(p,config(),NOW)
        with self.assertRaises(ValueError):backtest(dataset(),dict(config(),holdout_sessions=20),NOW)
        with self.assertRaises(ValueError):backtest(dataset(),dict(config(),assumptions_accepted=False),NOW)

    def test_session_exit_without_fabricated_intrabar_time(self):
        data=dataset()
        for bar in data['intraday'][5:75]:bar.update(open=104,high=105,low=103,close=104)
        trade=backtest(data,config(),NOW)['sessions'][0]['trade']
        self.assertEqual(trade['exit_timing'],'BAR_OPEN')
        self.assertEqual(timestamp(trade['exit_at']).astimezone(NOW.tzinfo).strftime('%H:%M'),'15:05')

    def test_bounded_origin_checked_api_and_no_execution_route(self):
        app=FastAPI();app.include_router(router)
        headers={'Origin':'http://testserver','X-Desk-Paper':'1'}
        with TestClient(app) as client,patch('app.services.market_data.utcnow',return_value=NOW):
            url='/api/v1/equities/backtest';body={'dataset':dataset(),'config':config()}
            self.assertEqual(client.post(url,json=body).status_code,403)
            response=client.post(url,json=body,headers=headers)
            self.assertEqual(response.status_code,200);self.assertFalse(response.json()['live_execution_qualified'])
            self.assertEqual(client.post(url,content=b' '*(4*1024*1024+1),headers=headers).status_code,413)
            app.state.equity_study_busy=True
            self.assertEqual(client.post(url,json=body,headers=headers).status_code,409)


class QualificationTests(unittest.TestCase):
    def test_legacy_summary_is_not_reinterpreted_under_new_session_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=EquityPaper(Path(directory)/'paper.sqlite3',None)
            with closing(engine.connect()) as db,db:
                db.execute('INSERT INTO equity_session_evidence VALUES(?,?,?)',('legacy','2026-11-04',json.dumps({'date':'2026-11-04'})))
            report=engine.qualification()
            self.assertEqual(report['legacy_sessions_excluded'],1)
            self.assertEqual(report['complete_dates'],0)

    def test_fresh_auction_quotes_cannot_liquidate_paper_positions(self):
        from app.services.equity_paper import simulate
        from tests.test_equity_research import armed
        state=simulate(armed(),packet(item()),PAPER_NOW)
        later=PAPER_NOW+timedelta(seconds=15)
        state=simulate(state,packet(item(later)),later)
        self.assertEqual(len(state['positions']),1)
        auction=PAPER_NOW.replace(hour=15,minute=20)
        row=item(auction);row['quote'].update(bid=120,ask=120.1)
        result=simulate(state,packet(row),auction)
        self.assertEqual(len(result['positions']),1)
        self.assertIsNone(result['equity']);self.assertEqual(result['closed'],[])

    def test_legacy_paper_strategy_pauses_entries_and_requires_review(self):
        from app.services.equity_paper import simulate
        from tests.test_equity_research import armed
        state=armed();state['strategy']='nse-cash-orb-paper-v1'
        result=simulate(state,packet(item()),PAPER_NOW)
        self.assertEqual(result['mode'],'REVIEW_REQUIRED')
        self.assertEqual(result['pending'],[])

    def test_daily_summaries_persist_past_raw_journal_pruning_without_live_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            engine=EquityPaper(Path(directory)/'paper.sqlite3',None)
            engine.configure(paper_config(),PAPER_NOW);aid=engine.status()['account']['account_id']
            engine.apply(aid,packet(item()),PAPER_NOW)
            with closing(engine.connect()) as db, db:db.execute('DELETE FROM equity_decisions')
            report=engine.qualification()
            self.assertEqual(report['complete_dates'],0);self.assertEqual(report['target_sessions'],20)
            self.assertEqual(report['retention_days'],90);self.assertFalse(report['live_execution_qualified'])
            self.assertEqual(report['sessions'][0]['observations'],1)
            self.assertEqual(report['sessions'][0]['fresh_quote_observations'],1)
            self.assertEqual(report['sessions'][0]['rows_without_book_time'],1)

    def test_gap_stale_and_missing_rows_do_not_count_as_full_window(self):
        from contextlib import closing
        with tempfile.TemporaryDirectory() as directory:
            engine=EquityPaper(Path(directory)/'paper.sqlite3',None)
            engine.configure(paper_config(),PAPER_NOW);aid=engine.status()['account']['account_id']
            engine.apply(aid,packet(item()),PAPER_NOW)
            engine.apply(aid,{'available':False,'items':[]},PAPER_NOW+timedelta(seconds=60))
            report=engine.qualification();row=report['sessions'][0]
            self.assertEqual(row['gaps_over_45_seconds'],1);self.assertEqual(row['unavailable_observations'],1)
            self.assertFalse(row['complete_observation_window'])
            self.assertEqual(row['fresh_pct'],50)

    def test_full_quote_window_is_operations_evidence_and_still_not_live_approval(self):
        from app.services.equity_qualification import record_evidence
        with tempfile.TemporaryDirectory() as directory:
            engine=EquityPaper(Path(directory)/'paper.sqlite3',None)
            engine.configure(paper_config(),PAPER_NOW)
            state=engine.status()['account'];start=PAPER_NOW.replace(hour=9,minute=15)
            with closing(engine.connect()) as db,db:
                for index in range(1461):
                    now=start+timedelta(seconds=index*15)
                    row={'symbol':'TCS','quote':{'bid':100,'ask':101,'received_at':now.isoformat(),'last_trade_at':now.isoformat()}}
                    record_evidence(db,state,{'snapshot':packet(row),'recovery':False},now)
            result=engine.qualification()
            self.assertEqual(result['complete_dates'],1)
            self.assertFalse(result['live_execution_qualified'])


class HistoricalAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_historical_adapter_uses_only_bounded_read_data_requests(self):
        from app.services.equity_data import EquityData
        from app.services.dhan_provider import DhanProvider
        data=dataset();calls=[]
        class Provider:
            parse_candles=staticmethod(DhanProvider.parse_candles)
            async def _post(self,path,body):
                calls.append((path,body));rows=data['daily'] if path=='charts/historical' else data['intraday']
                return {**{k:[b[k] for b in rows] for k in ('open','high','low','close','volume')},'timestamp':[int(timestamp(b['time']).timestamp()) for b in rows]}
        def reject(request):raise AssertionError('Public network not expected in this fixture')
        source=EquityData(Provider(),'dhan',httpx.AsyncClient(transport=httpx.MockTransport(reject)))
        async def identities(symbols):return {'TCS':data['identity']}
        source.identities=identities
        try:
            with patch('app.services.equity_data.utcnow',return_value=NOW):
                result=await source.historical('TCS',data['sessions'][0],NOW.date().isoformat())
                self.assertEqual(len(calls),2);self.assertEqual([c[0] for c in calls],['charts/historical','charts/intraday'])
                self.assertEqual(calls[1][1]['fromDate'],data['sessions'][0]+' 00:00:00')
                self.assertEqual(result['source']['identity_history'],'CURRENT_MASTER_ONLY')
                self.assertEqual(len(result['intraday']),600)
                source.scheduled_refreshes=1
                with self.assertRaises(ValueError):await source.historical('TCS',data['sessions'][0],NOW.date().isoformat())
                self.assertEqual(len(calls),2)
        finally:await source.close()


if __name__=='__main__':unittest.main()

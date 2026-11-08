import asyncio
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.equity_data import EquityData, master_record
from app.services.equity_paper import EquityPaper, initial_state, simulate, validate_config
from app.services.equity_research import analyze, opening_signal, valid_bars, watchlist
from app.services.market_data import IST, timestamp

NOW = datetime(2026, 11, 5, 9, 40, tzinfo=IST)


def config():
    return dict(capital=100000, risk_pct=.25, daily_loss=1000, position_pct=10,
                fee_bps=10, slippage_bps=5, max_spread_pct=.3, min_turnover=100000000,
                max_positions=2, symbols=['TCS'], session_date='2026-11-05',
                assumptions_accepted=True, session_confirmed=True,session_policy='cash-continuous-prefix-v1')


def bars():
    daily = []
    for i in range(100, 0, -1):
        day = (NOW-timedelta(days=i)).replace(hour=9, minute=15)
        if day.weekday() < 5:
            price = 100+len(daily)
            daily.append(dict(time=day.isoformat(), open=price, high=price+1, low=price-1, close=price, volume=10000000))
    intraday = [dict(time=(NOW.replace(hour=9, minute=15)+timedelta(minutes=i*5)).isoformat(), open=99 if i<3 else 101,
                     high=100 if i<3 else 105, low=98, close=99 if i<3 else 103+i/10, volume=10000) for i in range(5)]
    return daily, intraday


def item(now=NOW, signal=True):
    daily, intraday = bars()
    if not signal:
        intraday = intraday[:4]
    identity = {'symbol':'TCS', 'security_id':'11536', 'exchange':'NSE_EQ', 'series':'EQ', 'isin':'INE467B01029', 'verified_date':'2026-11-05'}
    quote = dict(bid=103.9, ask=104, last=104, bid_quantity=1000, ask_quantity=1000,
                 received_at=now.isoformat(), last_trade_at=now.isoformat(), book_source_at=None)
    return analyze('TCS', identity, daily, intraday, quote, now)


def packet(row):
    return dict(available=True, data_kind='BROKER_OBSERVATIONS', items=[row], note='Synthetic test observations, not market evidence.')


def armed():
    state = initial_state(config(), NOW-timedelta(minutes=5))
    return simulate(state, packet(item(NOW-timedelta(minutes=5), False)), NOW-timedelta(minutes=5))


class EquityResearchTests(unittest.TestCase):
    def test_real_detailed_master_uses_underlying_symbol_not_company_name(self):
        row=dict(EXCH_ID='NSE',SEGMENT='E',SECURITY_ID='11536',INSTRUMENT='EQUITY',SERIES='EQ',
                 ISIN='INE467B01029',SYMBOL_NAME='TATA CONSULTANCY SERV LT',
                 DISPLAY_NAME='Tata Consultancy Services',UNDERLYING_SYMBOL='TCS')
        self.assertEqual(master_record(row)['symbol'],'TCS')
        records={};fields=list(row)
        EquityData._line(','.join(row.values()).encode(),fields,records)
        self.assertIn('TCS',records);self.assertNotIn(row['SYMBOL_NAME'],records)
        self.assertEqual(records['TCS']['security_id'],'11536')
        self.assertIsNone(master_record(dict(row,UNDERLYING_SYMBOL='')))

    def test_watchlist_bounds_and_symbols(self):
        self.assertEqual(watchlist(' tcs,RELIANCE '), ['RELIANCE','TCS'])
        for value in ('TCS,TCS','../../env','',','.join('A'+str(i) for i in range(11))):
            with self.subTest(value=value), self.assertRaises(ValueError): watchlist(value)

    def test_closed_bar_confirmation_and_forming_exclusion(self):
        row = item(); self.assertEqual(row['score'], 100); self.assertEqual(row['status'],'RESEARCH_CANDIDATE')
        self.assertEqual(timestamp(row['signal']['known_at']), NOW)
        daily, minute = bars()
        before = analyze('TCS', row['identity'], daily, minute, row['quote'], NOW-timedelta(seconds=1))
        self.assertIsNone(before['signal'])
        self.assertEqual(timestamp(before['last_closed_at']), NOW-timedelta(minutes=5))

    def test_gap_and_strict_cross(self):
        _, minute = bars()
        minute[2]['time'] = (NOW-timedelta(minutes=9)).isoformat()
        self.assertIsNone(opening_signal(minute, NOW.date()))
        _, minute = bars(); minute[3]['close'] = 100
        self.assertIsNone(opening_signal(minute, NOW.date()))

    def test_reject_bad_order_ohlc_and_nonfinite(self):
        daily, _ = bars()
        for bad in ([daily[1],daily[0]], [dict(daily[0],high=1)], [dict(daily[0],volume=float('nan'))]):
            with self.assertRaises(ValueError): valid_bars(bad)

    def test_missing_and_zero_volume_not_conflated(self):
        row=item(); daily, minute=bars(); daily[-1]['volume']=None
        missing=analyze('TCS',row['identity'],daily,minute,row['quote'],NOW)
        self.assertIsNone(missing['average_turnover_20']); self.assertIsNone(missing['score'])
        for b in daily: b['volume']=0
        zero=analyze('TCS',row['identity'],daily,minute,row['quote'],NOW)
        self.assertEqual(zero['average_turnover_20'],0)

    def test_stale_future_quote_and_metadata_block(self):
        row=item(); daily,minute=bars()
        for delta in (-16,1):
            q=dict(row['quote'],received_at=(NOW+timedelta(seconds=delta)).isoformat())
            self.assertIsNone(analyze('TCS',row['identity'],daily,minute,q,NOW)['score'])
        self.assertIsNone(analyze('TCS',dict(row['identity'],verified_date='2026-11-04'),daily,minute,row['quote'],NOW)['score'])

    def test_master_requires_unambiguous_nse_cash_identity(self):
        row=dict(EXCH_ID='NSE',SEGMENT='E',INSTRUMENT='EQUITY',SERIES='EQ',SECURITY_ID='11536',SYMBOL_NAME='TCS',ISIN='INE467B01029')
        self.assertEqual(master_record(row)['security_id'],'11536')
        self.assertIsNone(master_record(dict(row,SERIES='BE')))
        fields=list(row); records={}
        line=','.join(row.values()).encode(); EquityData._line(line,fields,records,{'TCS'})
        row['SECURITY_ID']='999'; EquityData._line(','.join(row.values()).encode(),fields,records,{'TCS'})
        self.assertIsNone(records['TCS'])


class EquityPaperTests(unittest.TestCase):
    def test_config_no_implicit_limits_or_unconfirmed_sessions(self):
        self.assertEqual(validate_config(config(),NOW)['symbols'],['TCS'])
        for changes in ({'capital':True},{'fee_bps':float('nan')},{'capital':None},{'session_date':'2026-11-04'}, {'session_confirmed':False},{'max_positions':2.5},{'daily_loss':1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError): validate_config(dict(config(),**changes),NOW)

    def test_startup_never_replays_existing_signal(self):
        state=simulate(initial_state(config(),NOW),packet(item()),NOW)
        self.assertEqual(state['pending'],[])
        state=simulate(state,packet(item(NOW+timedelta(seconds=15))),NOW+timedelta(seconds=15))
        self.assertEqual(state['pending'],[])

    def test_intent_reserves_and_only_later_quote_fills_once(self):
        state=simulate(armed(),packet(item()),NOW)
        self.assertEqual(len(state['pending']),1); self.assertEqual(len(state['positions']),0)
        self.assertGreater(state['pending'][0]['quantity'],0)
        cached=simulate(state,packet(item()),NOW+timedelta(seconds=5))
        self.assertEqual(cached['positions'],[])
        later=NOW+timedelta(seconds=15)
        filled=simulate(state,packet(item(later)),later)
        self.assertEqual(len(filled['positions']),1); self.assertEqual(filled['pending'],[])
        self.assertLess(filled['cash'],config()['capital']); self.assertLess(filled['daily_pnl'],0)
        repeated=simulate(filled,packet(item(later)),later)
        self.assertEqual(len(repeated['positions']),1)

    def test_paper_limit_depth_and_evidence_block_fill(self):
        state=simulate(armed(),packet(item()),NOW); later=NOW+timedelta(seconds=15)
        for kind in ('wide','size','price','stale'):
            row=item(later)
            if kind=='wide': row['spread_pct']=1
            if kind=='size': row['quote']['ask_quantity']=0
            if kind=='price': row['quote']['ask']=110
            if kind=='stale': row['quote']['last_trade_at']=NOW.isoformat()
            result=simulate(state,packet(row),later+timedelta(seconds=1))
            self.assertEqual(result['positions'],[],kind)

    def test_exit_requires_liquidity_and_missing_marks_block_new_risk(self):
        state=simulate(armed(),packet(item()),NOW); later=NOW+timedelta(seconds=15)
        state=simulate(state,packet(item(later)),later); state['exit_requested']=True; state['mode']='PAUSED'
        q=item(later+timedelta(seconds=15)); q['quote']['bid_quantity']=0
        unresolved=simulate(state,packet(q),later+timedelta(seconds=15))
        self.assertEqual(len(unresolved['positions']),1); self.assertIsNone(unresolved['equity'])
        exited=simulate(unresolved,packet(item(later+timedelta(seconds=30))),later+timedelta(seconds=30))
        self.assertEqual(exited['positions'],[]); self.assertEqual(len(exited['closed']),1)

    def test_loss_halt_persists_and_no_mock_fills(self):
        state=simulate(armed(),packet(item()),NOW); later=NOW+timedelta(seconds=15)
        state=simulate(state,packet(item(later)),later)
        bad=item(later+timedelta(seconds=15));bad['quote'].update(bid=70,ask=71)
        state=simulate(state,packet(bad),later+timedelta(seconds=15))
        self.assertTrue(state['halt_latched']);self.assertEqual(state['mode'],'HALTED')
        self.assertLess(state['daily_pnl'],-config()['daily_loss'])
        pending=simulate(armed(),packet(item()),NOW)
        synthetic=dict(packet(item(later)),data_kind='SYNTHETIC')
        self.assertEqual(simulate(pending,synthetic,later)['positions'],[])

    def test_pending_capacity_reservations_and_timeout(self):
        state=armed();state['config']['max_positions']=1
        state=simulate(state,packet(item()),NOW);self.assertEqual(len(state['pending']),1)
        self.assertLessEqual(state['pending'][0]['risk_reserved'],config()['daily_loss'])
        result=simulate(state,packet(item(NOW+timedelta(seconds=91))),NOW+timedelta(seconds=91))
        self.assertEqual(result['pending'],[]);self.assertEqual(result['positions'],[])

    def test_cross_symbol_reservations_do_not_overbook_daily_risk(self):
        cfg=config();cfg.update(symbols=['TCS','INFY'],daily_loss=250)
        baseline=initial_state(cfg,NOW-timedelta(minutes=5))
        first=item(NOW-timedelta(minutes=5),False);second=dict(first,symbol='INFY')
        baseline=simulate(baseline,dict(packet(first),items=[first,second]),NOW-timedelta(minutes=5))
        first=item();second=dict(first,symbol='INFY')
        state=simulate(baseline,dict(packet(first),items=[first,second]),NOW)
        self.assertLessEqual(sum(p['risk_reserved'] for p in state['pending']),250)
        self.assertLessEqual(sum(p['cash_reserved'] for p in state['pending']),state['cash'])

    def test_cached_entry_quote_cannot_also_close_the_position(self):
        state=simulate(armed(),packet(item()),NOW);later=NOW+timedelta(seconds=15)
        row=item(later);state=simulate(state,packet(row),later)
        state['mode']='PAUSED';state['exit_requested']=True
        state=simulate(state,packet(row),later+timedelta(seconds=1))
        self.assertEqual(len(state['positions']),1);self.assertEqual(state['closed'],[])

    def test_store_recovers_preserves_history_and_isolates_generation(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'paper.sqlite3'; engine=EquityPaper(path,None)
            baseline=NOW-timedelta(seconds=15)
            engine.configure(config(),baseline); account=engine.status()['account']
            engine.apply(account['account_id'],packet(item(baseline,False)),baseline)
            engine.apply(account['account_id'],packet(item()),NOW)
            self.assertEqual(len(engine.status()['account']['pending']),1)
            restart=EquityPaper(path,None)
            restart.apply(account['account_id'],packet(item(NOW+timedelta(seconds=15))),NOW+timedelta(seconds=15),recovery=True)
            self.assertEqual(restart.status()['account']['positions'],[])
            self.assertEqual(restart.status()['account']['pending'],[])
            restart.pause();restart.configure(config(),NOW)
            self.assertEqual(len(restart.status()['previous_runs']),1)
            restart.apply(account['account_id'],packet(item()),NOW)
            self.assertEqual(restart.status()['account']['baseline'],{})

    def test_controls_require_same_origin_and_never_offer_live_routes(self):
        with tempfile.TemporaryDirectory() as folder:
            app=FastAPI();app.include_router(router)
            app.state.equity_paper=EquityPaper(Path(folder)/'paper.sqlite3',None)
            app.state.equities=type('Source',(),{'available':True})()
            with TestClient(app) as client, patch('app.services.equity_paper.utcnow',return_value=NOW):
                url='/api/v1/equities/paper/start'
                self.assertEqual(client.post(url,json={'config':config()}).status_code,403)
                headers={'Origin':'https://evil.example','X-Desk-Paper':'1'}
                self.assertEqual(client.post(url,json={'config':config()},headers=headers).status_code,403)
                headers['Origin']='http://testserver'
                result=client.post(url,json={'config':config()},headers=headers)
                self.assertEqual(result.status_code,200);self.assertFalse(result.json()['live_order_execution'])
                self.assertEqual(client.post('/api/v1/equities/paper/pause',headers=headers).status_code,200)
                self.assertEqual(client.post('/api/v1/equities/paper/exit',headers=headers).status_code,200)
                self.assertNotIn('live', {r.path.rsplit('/',1)[-1] for r in app.routes})


class EquityDataTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_adapter_is_data_only_and_coalesces_requests(self):
        from app.services.dhan_provider import DhanProvider
        daily, minute=bars(); calls=[]; master_calls=[]
        def response_rows(rows):
            return {**{key:[b[key] for b in rows] for key in ('open','high','low','close','volume')},'timestamp':[int(timestamp(b['time']).timestamp()) for b in rows]}
        class Provider:
            parse_candles=staticmethod(DhanProvider.parse_candles)
            async def _post(self,path,body):
                calls.append((path,body))
                if path=='charts/historical':return response_rows(daily)
                if path=='charts/intraday':return response_rows(minute)
                if path=='marketfeed/quote':return {'data':{'NSE_EQ':{'11536':{'last_price':104,'last_trade_time':NOW.isoformat(),'depth':{'buy':[{'price':103.9,'quantity':1000}],'sell':[{'price':104,'quantity':1000}]}}}}}
                raise AssertionError('Only read-only data paths are allowed')
        def transport(request):
            master_calls.append(str(request.url));self.assertNotIn('access-token',request.headers)
            return httpx.Response(200,text='EXCH_ID,SEGMENT,SECURITY_ID,INSTRUMENT,SERIES,ISIN,SYMBOL_NAME\nNSE,E,11536,EQUITY,EQ,INE467B01029,TCS\n')
        source=EquityData(Provider(),'dhan',httpx.AsyncClient(transport=httpx.MockTransport(transport)))
        with patch('app.services.equity_data.utcnow',return_value=NOW):
            a,b=await asyncio.gather(source.snapshot(['TCS']),source.snapshot(['TCS']))
        self.assertTrue(a['available']);self.assertEqual(a,b);self.assertEqual(a['items'][0]['score'],100)
        self.assertEqual(len(calls),3);self.assertEqual(len(master_calls),1)
        self.assertEqual(calls[-1][1],{'NSE_EQ':[11536]})
        self.assertIsNone(a['items'][0]['quote']['book_source_at']);await source.close()

    async def test_worker_runs_without_a_browser_and_closes_cleanly(self):
        event=asyncio.Event()
        class Source:
            async def snapshot(self,symbols,**kwargs):event.set();return packet(item())
        with tempfile.TemporaryDirectory() as folder:
            engine=EquityPaper(Path(folder)/'paper.sqlite3',Source())
            engine.configure(config(),NOW)
            with patch('app.services.equity_paper.utcnow',return_value=NOW):
                engine.start();await asyncio.wait_for(event.wait(),2)
                for _ in range(50):
                    if (await asyncio.to_thread(engine.status))['account']['checked_at']:break
                    await asyncio.sleep(.01)
                self.assertTrue(engine.status()['worker_running']);self.assertIsNotNone(engine.status()['account']['checked_at'])
                await engine.close()
            self.assertFalse(engine.status()['worker_running'])

    async def test_worker_does_not_poll_broker_outside_session(self):
        class Source:
            async def snapshot(self,symbols,**kwargs): raise AssertionError('No broker poll outside window')
        for hour in (8,16):
            with tempfile.TemporaryDirectory() as folder:
                now=NOW.replace(hour=hour)
                engine=EquityPaper(Path(folder)/'paper.sqlite3',Source());engine.configure(config(),now)
                with patch('app.services.equity_paper.utcnow',return_value=now), patch('app.services.equity_paper.asyncio.sleep',side_effect=asyncio.CancelledError):
                    with self.assertRaises(asyncio.CancelledError): await engine.run()
                self.assertIsNone(engine.error)
                self.assertEqual(engine.status()['account']['mode'],'RUNNING' if hour==8 else 'SESSION_ENDED')

    async def test_non_dhan_has_no_simulated_fallback_or_network(self):
        def reject(request): raise AssertionError('Network must not be called')
        source=EquityData(object(),'mock',httpx.AsyncClient(transport=httpx.MockTransport(reject)))
        self.assertFalse((await source.snapshot(['TCS']))['available']);await source.close()

    async def test_errors_do_not_expose_provider_exception_or_secrets(self):
        source=EquityData(type('Provider',(),{'_post':None})(),'dhan')
        async def failed(symbols): raise RuntimeError('token=private-secret')
        source.identities=failed
        result=await source.snapshot(['TCS'])
        self.assertFalse(result['available']);self.assertNotIn('private-secret',json.dumps(result));await source.close()


if __name__=='__main__': unittest.main()

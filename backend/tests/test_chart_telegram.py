from copy import deepcopy
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.core.config import Settings
from app.services.chart_image import chart_data, render_chart
from app.services.chart_telegram import ChartTelegram, market_window
from app.services.level_watch import dema_series
from app.services.market_data import IST

NOW=datetime(2026,11,6,12,30,tzinfo=IST)


def fixture():
    import math
    bars=[]
    for day,count in ((5,72),(6,39)):
        start=NOW.replace(day=day,hour=9,minute=15)
        for i in range(count):
            p=25000+30*math.sin(len(bars)/7)+len(bars)*.1
            bars.append({'time':(start+timedelta(minutes=5*i)).isoformat(),'open':p-2,'high':p+5,'low':p-6,'close':p,'volume':None})
    lines={name:[{'time':b['time'],'value':value} for b,value in zip(bars,dema_series([b['close'] for b in bars],period)) if value is not None] for name,period in (('DEMA10',10),('DEMA20',20),('DEMA50',50))}
    levels={'support':[{'price':24980,'name':'Prior support','available_at':NOW.replace(day=5).isoformat()}],
            'resistance':[{'price':25040,'name':'Prior resistance','available_at':NOW.replace(day=5).isoformat()}]}
    watch={'status':'READY','as_of':NOW.isoformat(),'lines':lines,**levels,'events':[{'name':'DEMA20','reference_kind':'moving_average','observed_at':NOW.isoformat()}]}
    rows=[{'strike':24750+i*50,'ce_oi':(i+1)*100000,'pe_oi':(11-i)*90000,'ce_volume':i*10000,'pe_volume':None if i==3 else (11-i)*8000} for i in range(11)]
    return {'provider':'dhan','market':{'symbol':'NIFTY'},'quality':{'usable_for_analysis':True},
            'research':{'live_usable':True,'frames':[{'minutes':5,'history_complete':True}],'level_watch':{'5':watch},'chart_bars':{'5':bars},
                        'zones':[{'kind':'DEMAND CANDIDATE','low':24974,'high':24981,'confirmed_at':NOW.replace(hour=11).isoformat()},
                                 {'kind':'SUPPLY CANDIDATE','low':25036,'high':25042,'confirmed_at':NOW.replace(hour=11).isoformat()}]},
            'options':{'symbol':'NIFTY','expiry':'2026-11-10','received_at':NOW.isoformat(),'source_at':None,'rows':rows}}


class ChartImageTests(unittest.TestCase):
    def test_offline_session_review_never_upgrades_stale_data_to_live(self):
        data=fixture();data['quality']['usable_for_analysis']=False;data['quality']['status']='stale'
        data['research']['live_usable']=False;data['research']['level_watch']['5']['status']='UNAVAILABLE'
        before=deepcopy(data);after=NOW.replace(hour=22)
        with self.assertRaises(ValueError):chart_data(data,5,after)
        payload=chart_data(data,5,after,historical_day=NOW.date())
        self.assertTrue(payload['historical']);self.assertEqual(len(payload['bars']),39)
        self.assertIn('not a live alert',payload['caption']);self.assertEqual(payload['options'],[])
        self.assertEqual(data,before)
        with self.assertRaises(ValueError):chart_data(data,5,NOW,historical_day=NOW.date())
        with self.assertRaises(ValueError):chart_data(data,5,after,historical_day=NOW.date()-timedelta(days=1))
        data['research']['frames'][0]['history_complete']=False
        with self.assertRaises(ValueError):chart_data(data,5,after,historical_day=NOW.date())

    def test_15m_contract_and_missing_dema_are_explicit(self):
        data=fixture();bars=data['research']['chart_bars'].pop('5')
        # A bounded, already-aggregated 15m fixture, with independent monotonic timestamps.
        start=NOW-timedelta(minutes=15*len(bars))
        for i,b in enumerate(bars):b['time']=(start+timedelta(minutes=15*i)).isoformat()
        watch=data['research']['level_watch'].pop('5');watch['lines']={}
        data['research']['level_watch']['15']=watch;data['research']['chart_bars']['15']=bars
        data['research']['frames'][0]['minutes']=15
        payload=chart_data(data,15,NOW)
        self.assertEqual(payload['minutes'],15);self.assertIn('DEMA50: warming up',payload['caption'])
        self.assertTrue(all(v is None for v in payload['lines']['DEMA50']))

    def test_fresh_complete_data_identity_and_closed_bar_gate(self):
        variants=[]
        for key,value in [('provider','mock')]:
            d=fixture();d[key]=value;variants.append(d)
        d=fixture();d['quality']['usable_for_analysis']=False;variants.append(d)
        d=fixture();d['research']['frames'][0]['history_complete']=False;variants.append(d)
        d=fixture();d['research']['level_watch']['5']['as_of']=(NOW+timedelta(minutes=1)).isoformat();variants.append(d)
        d=fixture();d['research']['chart_bars']['5'][-1]['high']=0;variants.append(d)
        d=fixture();d['research']['chart_bars']['5'].pop();variants.append(d)
        for data in variants:
            with self.assertRaises(ValueError):chart_data(data,5,NOW)
        with self.assertRaises(ValueError):chart_data(fixture(),5,NOW+timedelta(minutes=10))
        with self.assertRaises(ValueError):chart_data(fixture(),1,NOW)

    def test_future_zones_levels_and_forming_bar_excluded(self):
        data=fixture();future=(NOW+timedelta(minutes=5)).isoformat()
        data['research']['zones'][0]['confirmed_at']=future
        data['research']['level_watch']['5']['support'][0]['available_at']=future
        bar=dict(data['research']['chart_bars']['5'][-1],time=NOW.isoformat())
        data['research']['chart_bars']['5'].append(bar)
        payload=chart_data(data,5,NOW)
        self.assertEqual(len(payload['zones']),1);self.assertEqual(len(payload['levels']),1)
        self.assertLess(payload['bars'][-1]['at'],NOW)
        self.assertIsNotNone(payload['lines']['DEMA50'][-1])

    def test_option_data_stale_expired_mismatched_and_missing_are_not_index_volume(self):
        data=fixture();base=chart_data(data,5,NOW)
        self.assertIsNone(base['options'][3]['pe_volume']);self.assertEqual(base['options'][0]['ce_volume'],0)
        self.assertIn('Receipt time only',base['option_timing'])
        self.assertIn('not index volume',base['caption'])
        for key,value in [('received_at',(NOW-timedelta(minutes=2)).isoformat()),('source_at',(NOW+timedelta(seconds=1)).isoformat()),('symbol','SENSEX'),('expiry','2026-11-05')]:
            data=fixture();data['options'][key]=value
            self.assertEqual(chart_data(data,5,NOW)['options'],[])
        data=fixture();data['options']['rows'][0]['ce_oi']=-1
        with self.assertRaises(ValueError):chart_data(data,5,NOW)

    def test_real_renderer_produces_bounded_png(self):
        from PIL import Image
        payload=chart_data(fixture(),5,NOW);payload['synthetic_test']=True
        content=render_chart(payload)
        self.assertTrue(content.startswith(b'\x89PNG\r\n\x1a\n'));self.assertLess(len(content),8*1024*1024)
        image=Image.open(BytesIO(content));self.assertEqual(image.size,(1560,1560));image.verify()

    def test_preview_does_not_send_and_validation_busy_failures_are_safe(self):
        app=FastAPI();app.include_router(router);app.state.dashboard=NS(get=AsyncMock(return_value=fixture()))
        with TestClient(app) as client,patch('app.services.market_data.utcnow',return_value=NOW):
            self.assertEqual(client.get('/api/v1/chart-bot/preview/OTHER.png').status_code,422)
            self.assertEqual(client.get('/api/v1/chart-bot/preview/NIFTY.png?minutes=1').status_code,422)
            response=client.get('/api/v1/chart-bot/preview/NIFTY.png')
            self.assertEqual(response.status_code,200);self.assertEqual(response.headers['cache-control'],'no-store')
            self.assertEqual(response.headers['content-type'],'image/png')
            app.state.chart_preview_busy=True
            self.assertEqual(client.get('/api/v1/chart-bot/preview/NIFTY.png').status_code,409)
            app.state.chart_preview_busy=False;app.state.dashboard.get.side_effect=ValueError('private diagnostic')
            response=client.get('/api/v1/chart-bot/preview/NIFTY.png');self.assertEqual(response.status_code,503)
            self.assertNotIn('private diagnostic',response.text);self.assertFalse(app.state.chart_preview_busy)


class ChartBotTests(unittest.IsolatedAsyncioTestCase):
    async def test_service_environment_strings_are_validated_without_exposing_secrets(self):
        with patch.dict('os.environ',{'CHART_TELEGRAM_ENABLED':'true','CHART_TELEGRAM_MODE':'hybrid','CHART_TELEGRAM_MINUTES':'5','CHART_TELEGRAM_SYMBOLS':'NIFTY'}):
            cfg=Settings(_env_file=None)
            self.assertTrue(cfg.chart_telegram_enabled);self.assertEqual(cfg.chart_telegram_minutes,5);self.assertEqual(cfg.chart_telegram_mode,'hybrid')
        with patch.dict('os.environ',{'CHART_TELEGRAM_MINUTES':'15'}):self.assertEqual(Settings(_env_file=None).chart_telegram_minutes,15)
        with patch.dict('os.environ',{'CHART_TELEGRAM_MINUTES':'10'}):
            with self.assertRaises(ValueError):Settings(_env_file=None)

    def config(self,path,**kwargs):
        return Settings(_env_file=None,chart_telegram_db_path=str(path),chart_telegram_enabled=True,
                        chart_telegram_bot_token='987654:'+('a'*30),chart_telegram_chat_id='12345',frontend_origin='https://desk.test',**kwargs)

    def dashboard(self):
        return NS(provider_name='dhan',provider=NS(supported_symbols=lambda:['NIFTY']),get=AsyncMock(return_value=fixture()))

    async def test_disabled_has_no_network_database_or_task_and_rejects_existing_bot(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'disabled.db';cfg=Settings(_env_file=None,chart_telegram_db_path=str(path))
            bot=ChartTelegram(self.dashboard(),cfg);await bot.start();await bot.tick(NOW)
            self.assertIsNone(bot.http);self.assertIsNone(bot.task);self.assertFalse(path.exists())
            cfg=self.config(path,telegram_bot_token='987654:'+('b'*30));bot=ChartTelegram(self.dashboard(),cfg)
            await bot.start();self.assertIsNone(bot.task);self.assertFalse(bot.configured());self.assertFalse(path.exists())
            self.assertNotIn('a'*30,repr(cfg));self.assertNotIn('a'*30,str(bot.status()))

    async def test_persistent_at_most_once_send_photo_across_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=self.config(Path(folder)/'charts.db');calls=[]
            def handler(request):
                calls.append(request);return httpx.Response(200,json={'ok':True,'result':{'message_id':42}})
            for _ in range(2):
                bot=ChartTelegram(self.dashboard(),cfg);bot.initialize();bot.http=httpx.AsyncClient(transport=httpx.MockTransport(handler))
                with patch('app.services.chart_telegram.utcnow',return_value=NOW),patch('app.services.chart_telegram.render_chart',return_value=b'PNG'):
                    await bot.tick(NOW);await bot.tick(NOW)
                self.assertEqual(bot.status()['counts'],{'api_accepted':1});await bot.close()
            self.assertEqual(len(calls),1);self.assertTrue(calls[0].url.path.endswith('/sendPhoto'))
            self.assertIn(b'filename="chart.png"',calls[0].content)

    async def test_unknown_delivery_not_retried_and_invalid_data_never_sent(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=self.config(Path(folder)/'charts.db');calls=[]
            def handler(request):calls.append(request);raise httpx.ReadTimeout('private token-bearing failure')
            bot=ChartTelegram(self.dashboard(),cfg);bot.initialize();bot.http=httpx.AsyncClient(transport=httpx.MockTransport(handler))
            with patch('app.services.chart_telegram.utcnow',return_value=NOW),patch('app.services.chart_telegram.render_chart',return_value=b'PNG'):
                await bot.tick(NOW);await bot.tick(NOW)
                bot.dashboard.get.return_value['quality']['usable_for_analysis']=False;await bot.tick(NOW+timedelta(minutes=15))
            self.assertEqual(len(calls),1);self.assertEqual(bot.status()['counts'],{'unknown':1})
            self.assertNotIn('private token',str(bot.status()));await bot.close()

    async def test_schedule_freshness_session_and_change_baseline(self):
        with tempfile.TemporaryDirectory() as folder:
            bot=ChartTelegram(self.dashboard(),self.config(Path(folder)/'a.db'))
            payload=chart_data(fixture(),5,NOW)
            self.assertIsNotNone(bot.event_key(payload,NOW));self.assertIsNone(bot.event_key(payload,NOW+timedelta(seconds=91)))
            payload['as_of']=NOW-timedelta(minutes=5);self.assertIsNone(bot.event_key(payload,NOW-timedelta(minutes=5)))
            self.assertTrue(market_window(NOW.replace(hour=15,minute=15)))
            for at in (NOW.replace(hour=8),NOW.replace(hour=15,minute=32),NOW+timedelta(days=1),NOW.replace(day=10)):
                self.assertFalse(market_window(at))
            cfg=self.config(Path(folder)/'b.db',chart_telegram_mode='changes');bot=ChartTelegram(self.dashboard(),cfg)
            payload=chart_data(fixture(),5,NOW)
            self.assertIsNone(bot.event_key(payload,NOW))
            payload['as_of']+=timedelta(minutes=5)
            self.assertIsNotNone(bot.event_key(payload,NOW+timedelta(minutes=5)))
            self.assertIsNone(bot.event_key(payload,NOW+timedelta(minutes=5)))
            payload['as_of']+=timedelta(minutes=15)
            self.assertIsNone(bot.event_key(payload,NOW+timedelta(minutes=20)))

    async def test_hybrid_schedule_crosses_coalesce_filter_and_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=self.config(Path(folder)/'hybrid.db',chart_telegram_mode='hybrid')
            bot=ChartTelegram(self.dashboard(),cfg)
            payload=chart_data(fixture(),5,NOW)
            routine=bot.event_key(payload,NOW);self.assertIsNotNone(routine)
            self.assertIn('15-minute',payload['delivery_reason'])
            payload['as_of']+=timedelta(minutes=5)
            # DEMA events and wick touches do not create extra S/R-cross alerts.
            self.assertIsNone(bot.event_key(payload,NOW+timedelta(minutes=5)))
            payload['events']=[{'name':'Prior high','reference_kind':'resistance','state':'REJECTED TEST ABOVE','price':25000}]
            payload['as_of']+=timedelta(minutes=5)
            self.assertIsNone(bot.event_key(payload,NOW+timedelta(minutes=10)))
            payload['events'][0]['state']='CLOSED ABOVE';payload['as_of']+=timedelta(minutes=5)
            key=bot.event_key(payload,NOW+timedelta(minutes=15));self.assertIsNotNone(key)
            self.assertIn(' + support/resistance cross',payload['delivery_reason'])
            self.assertEqual(len(payload['delivery_crossings']),1)
            interval=ChartTelegram(self.dashboard(),self.config(Path(folder)/'interval.db'))
            self.assertEqual(key,interval.event_key(payload,NOW+timedelta(minutes=15)))
            payload['as_of']+=timedelta(minutes=5)
            self.assertIsNotNone(bot.event_key(payload,NOW+timedelta(minutes=20)))
            self.assertIsNone(bot.event_key(payload,NOW+timedelta(minutes=20)))
            payload['as_of']+=timedelta(minutes=15)
            self.assertIsNone(bot.event_key(payload,NOW+timedelta(minutes=35)))
            restarted=ChartTelegram(self.dashboard(),cfg)
            self.assertIsNone(restarted.event_key(payload,NOW+timedelta(minutes=35)))
            payload['as_of']=NOW.replace(hour=15,minute=30)
            self.assertIsNotNone(restarted.event_key(payload,payload['as_of']+timedelta(seconds=60)))
            payload['as_of']+=timedelta(minutes=5)
            self.assertIsNone(restarted.event_key(payload,payload['as_of']))

    async def test_symbol_scope_and_hybrid_polling_admission(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=self.config(Path(folder)/'hybrid.db',chart_telegram_mode='hybrid',chart_telegram_symbols='NIFTY')
            bot=ChartTelegram(self.dashboard(),cfg);bot.initialize()
            bot.http=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,json={'ok':True,'result':{'message_id':5}})))
            await bot.tick(NOW+timedelta(minutes=3));bot.dashboard.get.assert_not_awaited()
            with patch('app.services.chart_telegram.utcnow',return_value=NOW),patch('app.services.chart_telegram.render_chart',return_value=b'PNG'):
                await bot.tick(NOW);await bot.tick(NOW)
            self.assertEqual(bot.status()['counts'],{'api_accepted':1})
            self.assertTrue(all(c.args==('NIFTY',) for c in bot.dashboard.get.await_args_list))
            self.assertTrue(bot.status()['extra_cross_alerts']);await bot.close()
            for value in ('','NIFTY,NIFTY','OTHER','NIFTY,OTHER'):
                bad=ChartTelegram(self.dashboard(),self.config(Path(folder)/'bad.db',chart_telegram_symbols=value))
                self.assertFalse(bad.configured())

    async def test_interval_skips_upstream_between_slots_and_interrupted_intent_survives(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=self.config(Path(folder)/'charts.db');dashboard=self.dashboard();bot=ChartTelegram(dashboard,cfg)
            bot.initialize();bot.http=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,json={})))
            await bot.tick(NOW+timedelta(minutes=3));dashboard.get.assert_not_awaited()
            self.assertTrue(bot.reserve('interrupted','NIFTY',NOW,b'PNG'))
            restarted=ChartTelegram(dashboard,cfg);restarted.initialize()
            self.assertEqual(restarted.status()['counts'],{'unknown':1});self.assertFalse(restarted.reserve('interrupted','NIFTY',NOW,b'PNG'))
            await bot.close()

    async def test_rejected_and_storage_failure_never_duplicate_or_send_without_intent(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=self.config(Path(folder)/'charts.db');bot=ChartTelegram(self.dashboard(),cfg);bot.initialize();requests=[]
            def handler(r):requests.append(r);return httpx.Response(429,json={'ok':False,'parameters':{'retry_after':10}})
            bot.http=httpx.AsyncClient(transport=httpx.MockTransport(handler))
            with patch('app.services.chart_telegram.utcnow',return_value=NOW),patch('app.services.chart_telegram.render_chart',return_value=b'PNG'):
                await bot.tick(NOW);await bot.tick(NOW)
            self.assertEqual(len(requests),1);self.assertEqual(bot.status()['counts'],{'rejected':1})
            with patch('app.services.chart_telegram.utcnow',return_value=NOW+timedelta(minutes=15)),patch('app.services.chart_telegram.render_chart',return_value=b'PNG'),patch.object(bot,'reserve',side_effect=OSError('private storage error')):
                data=fixture();data['research']['level_watch']['5']['as_of']=(NOW+timedelta(minutes=15)).isoformat()
                # Storage-failure test injects an otherwise accepted prepared chart.
                with patch('app.services.chart_telegram.chart_data',return_value={'as_of':NOW+timedelta(minutes=15),'symbol':'NIFTY','events':[],'caption':'Synthetic'}):
                    await bot.tick(NOW+timedelta(minutes=15))
            self.assertEqual(len(requests),1);self.assertNotIn('private storage',str(bot.status()));await bot.close()

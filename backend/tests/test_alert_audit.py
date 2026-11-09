import json,sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace as NS
from datetime import datetime,timedelta
from unittest.mock import patch
import httpx
from app.core.config import Settings
from app.models.schemas import Candle
from app.services.market_data import IST
from app.services.notifications import NotificationMonitor
from app.services import alert_audit
from app.services.alert_performance import outcome,report

NOW=datetime(2026,10,1,10,0,12,tzinfo=IST)

def event(id='one'):
    return dict(id=id,symbol='NIFTY',kind='SETUP CONFIRMED',key='MACD',setup={'trigger':100,'invalidation':90,'direction':'UP','evidence':['Momentum crossed']},message='Momentum crossed',
                created_at=NOW.isoformat(),observed_at=NOW.replace(second=0).isoformat(),delivery='dashboard',
                provenance={'provider':'dhan'})

class AuditTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'alerts.db'
        config=Settings(_env_file=None,notification_db_path=str(self.path),telegram_enabled=True,
                        telegram_bot_token='secret-never-store',telegram_chat_id='private-chat')
        self.monitor=NotificationMonitor(NS(provider_name='dhan',provider=NS(supported_symbols=lambda:[])),config)
        await self.monitor.start();await self.monitor.http.aclose()
    async def asyncTearDown(self):
        await self.monitor.close();self.temp.cleanup()
    def rows(self,table):
        with closing(sqlite3.connect(self.path)) as db:return db.execute('SELECT * FROM '+table).fetchall()
    async def test_exact_payload_and_api_times_no_credentials(self):
        async def send(request):
            self.assertEqual(len(self.rows('alert_deliveries')),1) # written before sending
            return httpx.Response(200,json={'ok':True,'result':{'date':int(NOW.timestamp()),'message_id':42,'chat':{'id':'private-chat'}}})
        self.monitor.http=httpx.AsyncClient(transport=httpx.MockTransport(send))
        e=event();await self.monitor.save(e);await self.monitor.deliver(e)
        row=self.rows('alert_deliveries')[0];data=json.loads(row[-1])
        self.assertEqual(row[4],'api_accepted');self.assertEqual(data['telegram_message_id'],42)
        self.assertIn('Momentum crossed',data['request']['text'])
        self.assertIsNotNone(row[2]);self.assertIsNotNone(row[3])
        self.assertIn('telegram_sent_at',e['delivery_evidence'])
        self.assertIn('api_acknowledged_at',e['delivery_evidence'])
        self.assertNotIn('secret-never-store',str(row));self.assertNotIn('private-chat',str(row))
        self.assertEqual(json.loads(self.rows('alert_archive')[0][-1])['delivery'],'telegram_sent')
    async def test_timeout_is_unknown_and_no_automatic_retry(self):
        async def send(request):raise httpx.ReadTimeout('secret-never-store')
        self.monitor.http=httpx.AsyncClient(transport=httpx.MockTransport(send))
        e=event();await self.monitor.save(e);await self.monitor.deliver(e)
        row=self.rows('alert_deliveries')[0]
        self.assertEqual(row[4],'transport_outcome_unknown');self.assertNotIn('secret-never-store',str(row))
        self.assertEqual(e['delivery'],'dashboard')

    async def test_rich_index_transport_is_audited_before_send_and_timeout_not_retried(self):
        from test_telegram_index import event as index_event
        calls=[]
        async def send(request):
            calls.append(request)
            self.assertEqual(len(self.rows('alert_deliveries')),1)
            self.assertTrue(request.url.path.endswith('/sendRichMessage'))
            payload=json.loads(request.content)
            self.assertIn('rich_message',payload)
            self.assertNotIn('text',payload)
            raise httpx.ReadTimeout('private diagnostic',request=request)
        self.monitor.http=httpx.AsyncClient(transport=httpx.MockTransport(send))
        e=event();e.update(index_event());e['kind']='SETUP CONFIRMED'
        await self.monitor.save(e);await self.monitor.deliver(e)
        self.assertEqual(len(calls),1)
        row=self.rows('alert_deliveries')[0];data=json.loads(row[-1])
        self.assertIn('<table ',data['request']['rich_message']['html'])
        self.assertEqual(row[4],'transport_outcome_unknown')
        self.assertNotIn('private diagnostic',str(row))
        self.assertNotIn('private-chat',str(row))
    async def test_audit_start_failure_does_not_send(self):
        calls=[]
        self.monitor.http=httpx.AsyncClient(transport=httpx.MockTransport(lambda r:calls.append(r)))
        e=event();await self.monitor.save(e)
        with patch('app.services.alert_audit.delivery_start',side_effect=sqlite3.OperationalError('disk')):
            await self.monitor.deliver(e)
        self.assertEqual(calls,[]);self.assertIn('not sent',self.monitor.audit_error)
    async def test_api_date_validation_and_report_bounds(self):
        from fastapi import FastAPI
        from app.api.routes import router
        app=FastAPI();app.include_router(router);app.state.notifications=self.monitor
        with patch('app.services.notifications.utcnow',return_value=NOW):await self.monitor.save(event())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
            response=await client.get('/api/v1/alert-performance?days=7&group=week&end=2026-10-01')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['events'],1)
            self.assertEqual(response.json()['reliability'],'Not established')
            for query in ('days=0','days=32','group=bad','end=not-a-date'):
                self.assertEqual((await client.get('/api/v1/alert-performance?'+query)).status_code,422)
    async def test_archive_survives_feed_prune_and_records_suppression(self):
        with patch('app.services.notifications.utcnow',return_value=NOW):
            self.assertTrue(await self.monitor.save(event()))
            self.assertFalse(await self.monitor.save(event('two')))
        with patch('app.services.notifications.utcnow',return_value=NOW+timedelta(days=8)):
            self.assertTrue(await self.monitor.save(event('three')))
        self.assertEqual(len(self.rows('notifications')),1)
        self.assertEqual(len(self.rows('alert_archive')),3)
        self.assertEqual(self.rows('alert_archive')[1][2],'cooldown_suppressed')
    async def test_first_seen_closed_candles_immutable_and_stale_ignored(self):
        closed=Candle(time=NOW.replace(second=0)-timedelta(minutes=1),open=100,high=102,low=99,close=101)
        forming=closed.model_copy(update={'time':NOW.replace(second=0)})
        s=NS(provider='dhan',market=NS(symbol='NIFTY'),quality=NS(usable_for_analysis=True),research=NS(chart_bars={'1':[closed,forming]}))
        alert_audit.record_market(self.path,s,NOW)
        self.assertEqual(len(self.rows('alert_candles')),1)
        closed.close=102;alert_audit.record_market(self.path,s,NOW)
        self.assertEqual(json.loads(self.rows('alert_candles')[0][-1])['close'],101)
        s.quality.usable_for_analysis=False;alert_audit.record_market(self.path,s,NOW+timedelta(minutes=2))
        self.assertEqual(len(self.rows('alert_candles')),1)

class OutcomeTests(unittest.TestCase):
    def test_post_ack_start_gaps_direction_and_session(self):
        e=event();e['delivery_evidence']={'api_acknowledged_at':NOW.isoformat()}
        start=NOW.replace(second=0)+timedelta(minutes=1)
        bars={int((start+timedelta(minutes=i)).timestamp()):dict(open=100,high=103,low=99,close=102) for i in range(5)}
        value=outcome(e,bars,5,NOW+timedelta(hours=1))
        self.assertEqual(value['reference_at'],start.isoformat());self.assertAlmostEqual(value['directional_return_pct'],2)
        self.assertAlmostEqual(value['adverse_excursion_pct'],1)
        e['kind']='INDICATOR DOWN';self.assertAlmostEqual(outcome(e,bars,5,NOW+timedelta(hours=1))['directional_return_pct'],-2)
        self.assertEqual(outcome(e,{},5,NOW+timedelta(hours=1))['status'],'missing_candles')
        self.assertEqual(outcome(e,bars,5,NOW)['status'],'pending')
        e['delivery_evidence']['api_acknowledged_at']=NOW.replace(hour=15,minute=28).isoformat()
        self.assertEqual(outcome(e,bars,5,NOW+timedelta(days=1))['status'],'session_censored')
    def test_legacy_and_wait_are_not_fabricated_wins(self):
        e=event();self.assertEqual(outcome(e,{},15,NOW)['status'],'delivery_time_unknown')
        e['kind']='MARKET VIEW';e['market_view']={'direction':'UP','phase':'WAIT'}
        self.assertEqual(outcome(e,{},15,NOW)['status'],'non_directional_or_unclassified')
    def test_daily_weekly_legacy_migration_and_null_rates(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'a.db'
            with closing(sqlite3.connect(path)) as db,db:
                db.execute('CREATE TABLE notifications(id TEXT PRIMARY KEY,family TEXT,created REAL,payload TEXT)')
                e=event();e['delivery']='telegram_sent'
                db.execute('INSERT INTO notifications VALUES(?,?,?,?)',('one','x',NOW.timestamp(),json.dumps(e)))
                alert_audit.initialize(db,'v1',{},NOW)
            for group,expected in [('day','2026-10-01'),('week','2026-09-28')]:
                r=report(path,NOW.date(),NOW.date(),group,NOW)
                self.assertEqual(r['items'][0]['period'],expected)
                self.assertEqual(r['items'][0]['version'],'unknown')
                self.assertIsNone(r['items'][0]['horizons']['15']['positive_share'])
                self.assertEqual(r['reliability'],'Not established')

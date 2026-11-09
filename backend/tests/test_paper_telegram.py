from copy import deepcopy
from datetime import datetime,timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile,unittest,json
from unittest.mock import Mock,patch,AsyncMock
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core.config import Settings
from app.services.market_data import IST
from app.services.paper_telegram import PaperTelegram,summary_text,command_text,paper_image
from app.api.routes import router

NOW=datetime(2026,11,6,12,30,tzinfo=IST)
def status():
    return {'paper_only':True,'live_order_execution':False,'worker_running':True,'error':None,'account':{'account_id':'run1','config':{'session_date':'2026-11-06','capital':100000,'fee_bps':10,'slippage_bps':5},'mode':'RUNNING','checked_at':NOW.isoformat(),'cash':100000,'equity':100000,'daily_pnl':0,'realized_pnl':0,'positions':[],'pending':[],'closed':[],'events':[],'data_status':'Recorded broker observation'}}

class PaperBotTests(unittest.IsolatedAsyncioTestCase):
    def config(self,path,**kw):
        return Settings(_env_file=None,paper_telegram_enabled=True,paper_telegram_bot_token='765432:'+('a'*30),paper_telegram_chat_id='12345',paper_telegram_origin='https://desk.test',paper_telegram_db_path=str(path),**kw)

    def bot(self,folder,data=None):
        paper=NS(status=Mock(return_value=data if data is not None else status()),configure=Mock(side_effect=AssertionError('No controls')),pause=Mock(side_effect=AssertionError('No controls')))
        return PaperTelegram(paper,self.config(Path(folder)/'paper.db'))

    async def test_disabled_collision_invalid_destination_and_secret_repr(self):
        with tempfile.TemporaryDirectory() as f:
            disabled=PaperTelegram(None,Settings(_env_file=None,paper_telegram_db_path=str(Path(f)/'none.db')));await disabled.start()
            self.assertFalse(Path(f,'none.db').exists());self.assertEqual(disabled.tasks,[])
            bot=self.bot(f);self.assertTrue(bot.configured());self.assertNotIn('a'*30,repr(bot.config));self.assertNotIn('12345',str(bot.status()))
            bot.config.chart_telegram_bot_token='765432:'+('b'*30);self.assertFalse(bot.configured())
            bot.config.chart_telegram_bot_token='';bot.config.paper_telegram_chat_id='-12345';self.assertFalse(bot.configured())
            bot.config.paper_telegram_chat_id='12345';bot.config.paper_telegram_origin='https://user:secret@desk.test';self.assertFalse(bot.configured())

    async def test_commands_are_allowlisted_read_only_and_durable(self):
        with tempfile.TemporaryDirectory() as f:
            bot=self.bot(f,{'account':None});bot.initialize();bot.username='PaperTestBot';bot.ready=True;calls=[]
            def handler(r):
                calls.append(r);body=json.loads(r.content)
                if r.url.path.endswith('/getUpdates'):
                    return httpx.Response(200,json={'ok':True,'result':[
                        {'update_id':1,'message':{'chat':{'type':'private','id':999},'from':{'id':999},'text':'/summary'}},
                        {'update_id':2,'message':{'chat':{'type':'group','id':12345},'from':{'id':12345},'text':'/summary'}},
                        {'update_id':3,'message':{'chat':{'type':'private','id':12345},'from':{'id':999},'text':'/summary'}},
                        {'update_id':4,'message':{'chat':{'type':'private','id':12345},'from':{'id':12345},'text':'/start@OtherBot'}},
                        {'update_id':5,'message':{'chat':{'type':'private','id':12345},'from':{'id':12345},'text':'/start'}}]})
                self.assertIn('No real orders',body['text']);self.assertEqual(body['reply_markup']['inline_keyboard'][0][0]['web_app']['url'],'https://desk.test/?telegram=paper&tab=summary')
                return httpx.Response(200,json={'ok':True,'result':{'message_id':8}})
            bot.http=httpx.AsyncClient(transport=httpx.MockTransport(handler))
            bot.error='Paper bot connection unavailable; private diagnostics suppressed.'
            await bot.poll_once();await bot.poll_once();self.assertEqual(bot.meta('offset'),6)
            self.assertIsNone(bot.error)
            self.assertEqual(sum(r.url.path.endswith('/sendMessage') for r in calls),1)
            bot.paper.configure.assert_not_called();bot.paper.pause.assert_not_called();await bot.close()
            restarted=self.bot(f,{'account':None});restarted.initialize();self.assertEqual(restarted.meta('offset'),6)

    async def test_owner_only_start_pairing_without_assumed_destination(self):
        with tempfile.TemporaryDirectory() as f:
            bot=self.bot(f,{'account':None});bot.config.paper_telegram_owner_id='12345';bot.config.paper_telegram_chat_id='';bot.initialize();self.assertTrue(bot.configured())
            bot.username='PaperTestBot';bot.connected=True;methods=[]
            async def api(method,body,files=None):
                methods.append((method,body))
                if method=='getUpdates':return [{'update_id':1,'message':{'chat':{'type':'private','id':999},'from':{'id':999},'text':'/start'}},{'update_id':2,'message':{'chat':{'type':'private','id':12345},'from':{'id':12345},'text':'/start'}}]
                if method=='getChat':return {'type':'private'}
                if method=='sendMessage':return {'message_id':8}
                return True
            bot.api=api
            self.assertEqual(bot.destination(),'');self.assertTrue(bot.status()['waiting_for_start']);await bot.monitor_once(NOW)
            await bot.poll_once();self.assertTrue(bot.ready);self.assertEqual(bot.destination(),'12345')
            self.assertEqual(sum(m=='sendMessage' for m,b in methods),1);self.assertTrue(all(str(b['chat_id'])=='12345' for m,b in methods if 'chat_id' in b))
            await bot.poll_once();self.assertEqual(sum(m=='sendMessage' for m,b in methods),1)
            restarted=self.bot(f,{'account':None});restarted.config.paper_telegram_owner_id='12345';restarted.config.paper_telegram_chat_id='';restarted.initialize();self.assertEqual(restarted.destination(),'12345')

    async def test_monitor_baselines_then_entry_and_no_restart_replay(self):
        with tempfile.TemporaryDirectory() as f:
            data=status();data['account']['events']=[{'at':NOW.isoformat(),'kind':'PAPER_ENTRY','symbol':'TCS','message':'Old event'}]
            bot=self.bot(f,data);bot.initialize();bot.ready=True;bot.send=AsyncMock()
            with patch('app.services.paper_telegram.utcnow',return_value=NOW):await bot.monitor_once(NOW)
            # Routine slot only; old entry is baselined, not replayed.
            self.assertTrue(all(not c.args[0].startswith('event:') for c in bot.send.await_args_list));bot.send.reset_mock()
            at=NOW+timedelta(minutes=1);data['account']['checked_at']=at.isoformat();data['account']['events'].append({'at':at.isoformat(),'kind':'PAPER_EXIT','symbol':'TCS','message':'Target observation'})
            with patch('app.services.paper_telegram.utcnow',return_value=at):await bot.monitor_once(at);await bot.monitor_once(at)
            events=[c for c in bot.send.await_args_list if c.args[0].startswith('event:')];self.assertEqual(len(events),1);self.assertTrue(events[0].kwargs['photo'])
            restarted=self.bot(f,data);restarted.initialize();restarted.ready=True;restarted.send=AsyncMock()
            await restarted.monitor_once(at);self.assertTrue(all(not c.args[0].startswith('event:') for c in restarted.send.await_args_list))
            data['account']['events']=[{'at':at.isoformat(),'kind':'HALT','symbol':None,'message':'Loss halt'}];bot.send.reset_mock();await bot.monitor_once(at)
            self.assertTrue(any(c.args[0].startswith('gap:') for c in bot.send.await_args_list));self.assertFalse(any(c.args[0].startswith('event:') for c in bot.send.await_args_list))

    async def test_unknown_send_dedup_restart_and_storage_failure(self):
        with tempfile.TemporaryDirectory() as f:
            bot=self.bot(f);bot.initialize();calls=[]
            def handler(r):calls.append(r);raise httpx.ReadTimeout('private credential diagnostics')
            bot.http=httpx.AsyncClient(transport=httpx.MockTransport(handler))
            with patch('app.services.paper_telegram.paper_image',return_value=b'PNG') as render:
                await bot.send('once','PAPER',status(),NOW,photo=True);await bot.send('once','PAPER',status(),NOW,photo=True)
                self.assertEqual(render.call_count,1)
            self.assertEqual(len(calls),1);self.assertEqual(bot.status()['counts'],{'unknown':1});self.assertNotIn('private credential',str(bot.status()))
            with patch.object(bot,'reserve',side_effect=OSError('private')):
                with self.assertRaises(OSError):await bot.send('storage','PAPER',status(),NOW)
            self.assertEqual(len(calls),1)
            bot.http=await self.replace_client(bot.http,httpx.Response(429,json={'ok':False}))
            await bot.send('reject','PAPER',status(),NOW)
            self.assertEqual(bot.status()['counts'],{'rejected':1,'unknown':1})
            bot.reserve('interrupted',NOW);await bot.close();restarted=self.bot(f);restarted.initialize();self.assertEqual(restarted.status()['counts'],{'rejected':1,'unknown':2})

    async def replace_client(self,client,response):
        await client.aclose()
        return httpx.AsyncClient(transport=httpx.MockTransport(lambda r:response))

    async def test_series_nulls_and_daily_scope_and_event_freshness(self):
        with tempfile.TemporaryDirectory() as f:
            data=status();bot=self.bot(f,data);bot.initialize();bot.ready=True;bot.send=AsyncMock()
            data['account']['equity']=None;data['account']['daily_pnl']=None
            with patch('app.services.paper_telegram.utcnow',return_value=NOW):bot.record_point(data['account'])
            self.assertIsNone(bot.series('run1')[0]['equity']);self.assertEqual(bot.series('other'),[])
            data['account']['checked_at']=(NOW+timedelta(minutes=4)).isoformat();bot.record_point(data['account']);self.assertTrue(bot.series('run1')[1]['gap_before'])
            self.assertIn('Unavailable',summary_text(data,NOW));self.assertIn('STALE',summary_text(data,NOW+timedelta(minutes=7)))
            bot.baselined=True;bot.save('cursor',{'account_id':'run1','last':None})
            data['account']['events']=[{'at':(NOW-timedelta(minutes=5)).isoformat(),'kind':'PAPER_ENTRY'}]
            await bot.monitor_once(NOW+timedelta(minutes=1));self.assertFalse(any(c.args[0].startswith('event:') for c in bot.send.await_args_list))
            bot.send.reset_mock();await bot.monitor_once(NOW.replace(hour=15,minute=15));self.assertTrue(any(c.args[0]=='daily:run1' for c in bot.send.await_args_list))
            bot.send.reset_mock();await bot.monitor_once(NOW+timedelta(days=1));self.assertFalse(any(c.args[0].startswith('daily:') for c in bot.send.await_args_list))

    async def test_bootstrap_refuses_existing_webhook(self):
        with tempfile.TemporaryDirectory() as f:
            bot=self.bot(f);bot.initialize();methods=[]
            async def api(m,b):methods.append(m);return {'id':765432,'username':'PaperTestBot'} if m=='getMe' else {'url':'https://existing.test'}
            bot.api=api
            with self.assertRaises(AssertionError):await bot.bootstrap()
            self.assertFalse(bot.ready);self.assertNotIn('deleteWebhook',methods)

    async def test_real_png_and_read_only_series_api(self):
        from PIL import Image
        data=status();png=paper_image(data,[{'at':NOW.isoformat(),'equity':None,'pnl':None},{'at':(NOW+timedelta(seconds=15)).isoformat(),'equity':100000,'pnl':0}])
        self.assertEqual(Image.open(BytesIO(png)).size,(1200,840));self.assertLess(len(png),8*1024*1024)
        with tempfile.TemporaryDirectory() as f:
            bot=self.bot(f,data);bot.initialize()
            app=FastAPI();app.include_router(router);app.state.equity_paper=bot.paper;app.state.paper_telegram=bot
            with TestClient(app) as client:
                r=client.get('/api/v1/paper-bot/series');self.assertEqual(r.status_code,200);self.assertEqual(r.headers['cache-control'],'no-store')
                self.assertEqual(client.post('/api/v1/paper-bot/start').status_code,404)
                self.assertTrue(client.get('/api/v1/paper-bot').json()['read_only'])
            bot.paper.configure.assert_not_called();bot.paper.pause.assert_not_called()

import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import httpx
from app.models.schemas import Candle
from app.services.news import parse_feed, NewsService, polling_seconds
from app.services.news_relevance import market_relevance, same_story
from app.services.news_reaction import reaction
from app.services.news_notifications import NewsMonitor, format_news

NOW = datetime(2026,10,13,9,23,30,tzinfo=timezone.utc)
TAX = "FM Nirmala Sitharaman says open to hearing views on LTCG, says 'healthy' to have STT debate"


def bars(anchor=NOW, gap=None):
    start=anchor.replace(second=0,microsecond=0)-timedelta(minutes=10)
    return [Candle(time=start+timedelta(minutes=i),open=100+i,high=102+i,low=99+i,close=101+i)
            for i in range(35) if i!=gap]


class ImpactRules(unittest.TestCase):
    def test_actual_missed_headlines_are_comments_not_tax_cuts(self):
        for title in [TAX, 'RBI may take further measures to curb rupee volatility: FM Sitharaman',
                      "FM Sitharaman's LTCG tax remarks lift Sensex by 900 points. Can markets read hope of review?",
                      "'LTCG और STT पर निवेशकों की राय सुनेगी सरकार', वित्त मंत्री निर्मला सीतारमण के बयान से शेयर बाजार में तूफानी तेजी"]:
            with self.subTest(title=title):
                result=market_relevance({'title':title})
                self.assertTrue(result['eligible'])
                self.assertEqual(result['stage'],'Policy discussion')
                self.assertIn('do not establish',result['explanation'])

    def test_analyst_demands_rumours_and_tax_education_stay_filtered(self):
        for title in ['SBI Research calls for abolition of LTCG tax on equities',
                      'Kotak AMC urges government to review STT tax burden',
                      'FM may cut STT next week', 'Rumours: FM says STT cut coming',
                      'What is STT and how to save tax?', 'STT likely to be cut by government',
                      'Paytm subsidiary GST demand cut; no financial impact',
                      'Crude oil outlook: War premium keeps prices elevated, says analyst',
                      'Analyst urges government to cut STT']:
            self.assertFalse(market_relevance({'title':title})['eligible'],title)

    def test_action_denial_and_official_consultation_distinct(self):
        self.assertEqual(market_relevance({'title':'Government announces STT cut'})['stage'],'Reported policy action')
        self.assertEqual(market_relevance({'title':'FM says no plans to cut STT'})['stage'],'Clarification / no commitment')
        self.assertEqual(market_relevance({'title':'Consultation on derivatives position limits','source':'SEBI Releases'})['stage'],'Consultation')
        self.assertFalse(market_relevance({'title':'Notice of attachment against XYZ','source':'SEBI Releases'})['eligible'])

    def test_story_grouping_does_not_suppress_decisions_denials_or_figures(self):
        a={'title':TAX}
        self.assertTrue(same_story(a,{'title':'FM Sitharaman says government open to debate on STT and LTCG'}))
        for title in ['Government announces STT cut','FM says no plans to cut STT','FM says STT rate could be 0.1%']:
            self.assertFalse(same_story(a,{'title':title}))
        self.assertFalse(same_story({'title':'RBI cuts repo rate by 25 basis points'},{'title':'RBI cuts repo rate by 50 basis points'}))

    def test_closed_candles_and_future_bars(self):
        r=reaction(NOW,NOW,{'NIFTY':bars()})
        w=r['indices'][0]['windows']
        self.assertEqual([x['status'] for x in w],['measured','pending','pending'])
        r=reaction(NOW,NOW+timedelta(minutes=16),{'NIFTY':bars()})
        self.assertTrue(all(x['status']=='measured' for x in r['indices'][0]['windows']))
        self.assertEqual(r['indices'][0]['windows'][2]['points'],15)
        self.assertTrue(all(x['status']=='missing_data' for x in r['indices'][1]['windows']))

    def test_gaps_old_sessions_and_offhours_are_not_zero(self):
        r=reaction(NOW,NOW+timedelta(minutes=16),{'NIFTY':bars(gap=12)})
        self.assertEqual(r['indices'][0]['windows'][1]['status'],'missing_data')
        self.assertNotIn('percent',r['indices'][0]['windows'][1])
        old=[b.model_copy(update={'time':b.time-timedelta(days=1)}) for b in bars()]
        self.assertEqual(reaction(NOW,NOW+timedelta(minutes=16),{'NIFTY':old})['status'],'awaiting_data')
        late=NOW.replace(hour=17)
        self.assertEqual(reaction(late,late,{})['status'],'outside_session')

    def test_poll_schedule_and_date_only_feed(self):
        self.assertEqual(polling_seconds(NOW),60)
        self.assertEqual(polling_seconds(NOW.replace(hour=18)),180)
        xml=b'<rss><channel><item><title>Review of derivatives position limits</title><link>https://www.sebi.gov.in/notice</link><pubDate>13 Oct, 2026 +0530</pubDate></item></channel></rss>'
        row=parse_feed(xml,'SEBI Releases','Policy / regulation',NOW)[0]
        self.assertEqual(row['publication_precision'],'date_only')
        self.assertEqual(row['evidence'],'Official release')
        self.assertTrue(row['relevance']['eligible'])
        self.assertIn('time unavailable',format_news(row)['text'])

    def test_changed_headline_same_url_is_new_candidate(self):
        def xml(title):
            return f'<rss><channel><item><title>{title}</title><link>https://www.cnbctv18.com/live</link><pubDate>{format_datetime(NOW)}</pubDate></item></channel></rss>'.encode()
        a=parse_feed(xml(TAX),'CNBC TV18 Markets (English)','Markets',NOW)[0]
        b=parse_feed(xml('Government announces STT cut'),'CNBC TV18 Markets (English)','Markets',NOW)[0]
        self.assertNotEqual(a['id'],b['id'])


class ImpactDelivery(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.sent=[]
        self.config=SimpleNamespace(news_telegram_enabled=True,news_telegram_bot_token='1:test',news_telegram_chat_id='test',telegram_bot_token='2:test',news_notification_db_path=str(Path(self.tmp.name)/'news.db'))
        async def send(request):
            self.sent.append(json.loads(request.content))
            return httpx.Response(200,json={'ok':True,'result':{'message_id':len(self.sent),'date':int(NOW.timestamp())}})
        self.monitor=NewsMonitor(None,self.config,httpx.AsyncClient(transport=httpx.MockTransport(send)),bars=lambda:{'NIFTY':bars()})
        await self.monitor.start();self.monitor.task.cancel()
        try:await self.monitor.task
        except asyncio.CancelledError:pass
        self.batch=lambda rows:{'items':rows,'sources':[{'name':'ET Markets','status':'ok'}]}
        self.monitor.ingest(self.batch([]),NOW)

    async def asyncTearDown(self):
        await self.monitor.close();self.tmp.cleanup()

    def row(self,title=TAX,id='one'):
        return dict(id=id,title=title,source='ET Markets',published_at=(NOW-timedelta(minutes=3)).isoformat(),url='https://economictimes.indiatimes.com/story',topics=['Markets'])

    async def test_initial_alert_immediate_then_only_one_durable_followup(self):
        with patch('app.services.news_notifications.utcnow',return_value=NOW):
            self.monitor.ingest(self.batch([self.row()]),NOW)
            self.assertTrue(await self.monitor.deliver_one())
            self.assertEqual(len(self.sent),1)
            self.assertIn('Policy discussion',self.sent[0]['text'])
            self.assertIn('3.0 min',self.sent[0]['text'])
            await self.monitor.update_reactions()
            self.assertEqual(len(self.sent),1)
        with patch('app.services.news_notifications.utcnow',return_value=NOW+timedelta(minutes=16)):
            await self.monitor.update_reactions()
            await self.monitor.update_reactions()
            self.assertEqual(len(self.sent),2)
            self.assertIn('FOLLOW-UP',self.sent[1]['text'])
            self.assertEqual(self.monitor.status()['followup_counts'],{'api_accepted':1})
            self.assertLess(len(self.sent[1]['text']),4096)
        # Database marker also prevents repetition after worker recreation.
        other=NewsMonitor(None,self.config,self.monitor.client,bars=lambda:{'NIFTY':bars()})
        with patch('app.services.news_notifications.utcnow',return_value=NOW+timedelta(minutes=17)):
            await other.update_reactions()
        self.assertEqual(len(self.sent),2)

    async def test_related_story_suppressed_but_later_decision_queued(self):
        self.monitor.ingest(self.batch([self.row(),self.row('FM Sitharaman says government open to debate on STT and LTCG','two'),self.row('Government announces STT cut','three')]),NOW)
        self.assertEqual(self.monitor.status()['counts'],{'queued':2,'related_duplicate':1})

    async def test_date_only_current_notice_is_discovery_not_midnight_alert(self):
        row=self.row('SEBI announces derivatives margin changes')
        row.update(publication_precision='date_only',published_at=NOW.replace(hour=0,minute=0).isoformat())
        self.monitor.ingest(self.batch([row]),NOW)
        with patch('app.services.news_notifications.utcnow',return_value=NOW):
            await self.monitor.deliver_one()
        self.assertEqual(len(self.sent),1)
        self.assertIn('Exact publication delay unavailable',self.sent[0]['text'])

    async def test_missing_reaction_does_not_invent_followup(self):
        self.monitor.bars=lambda:{}
        with patch('app.services.news_notifications.utcnow',return_value=NOW):
            self.monitor.ingest(self.batch([self.row()]),NOW)
            await self.monitor.deliver_one()
        with patch('app.services.news_notifications.utcnow',return_value=NOW+timedelta(minutes=21)):
            await self.monitor.update_reactions()
        self.assertEqual(len(self.sent),1)
        self.assertEqual(self.monitor.status()['followup_counts'],{'unavailable':1})


class FeedReliability(unittest.IsolatedAsyncioTestCase):
    async def test_conditional_requests_and_healthy_copy_win(self):
        failed=False
        def handler(request):
            if failed and request.url.host=='hindi.moneycontrol.com':return httpx.Response(503)
            if request.headers.get('if-none-match'):return httpx.Response(304)
            body=f'<rss><channel><item><title>{TAX}</title><link>https://www.cnbctv18.com/story</link><pubDate>{format_datetime(NOW)}</pubDate></item></channel></rss>'.encode()
            return httpx.Response(200,content=body,headers={'etag':'"v1"'})
        service=NewsService(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            with patch('app.services.news.utcnow',return_value=NOW):
                await service.load();failed=True
                result=await service.load()
            self.assertEqual(len(result['items']),1)
            self.assertFalse(result['items'][0].get('feed_stale',False))
            self.assertEqual(result['refresh_seconds'],60)
        finally:await service.close()

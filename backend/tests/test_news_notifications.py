import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from datetime import timedelta
from types import SimpleNamespace
import httpx
from app.services.news_notifications import NewsMonitor, format_news, market_relevance
from app.services.market_data import utcnow

class NewsDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.sent = []
        self.config = SimpleNamespace(news_telegram_enabled=True, news_telegram_bot_token="123:news-secret",
            news_telegram_chat_id="private-id", telegram_bot_token="456:market-secret",
            news_notification_db_path=str(Path(self.temp.name)/"news.db"))
        async def transport(request):
            self.sent.append(json.loads(request.content))
            return httpx.Response(200,json={"ok":True,"result":{"message_id":7,"date":int(utcnow().timestamp()),"chat":{"id":"private-id"}}})
        self.monitor = NewsMonitor(None,self.config,httpx.AsyncClient(transport=httpx.MockTransport(transport)))
        await self.monitor.start()
        self.monitor.task.cancel()
        try: await self.monitor.task
        except asyncio.CancelledError: pass
        self.now = utcnow()

    async def asyncTearDown(self):
        await self.monitor.close()
        self.temp.cleanup()

    def row(self, id="one", **kwargs):
        return dict(id=id,title="RBI announces repo rate cut "+id,source="ET Markets",published_at=self.now.isoformat(),
                    url="https://economictimes.indiatimes.com/news/"+id,topics=["Markets"], **kwargs)

    def batch(self, rows):
        return {"items":rows,"sources":[{"name":"ET Markets","status":"ok"}]}

    async def test_baseline_then_send_and_restart_dedup(self):
        self.monitor.ingest(self.batch([self.row()]), self.now)
        self.assertFalse(await self.monitor.deliver_one())
        self.monitor.ingest(self.batch([self.row("two",symbols=["TCS"])]), self.now)
        self.assertTrue(await self.monitor.deliver_one())
        self.assertEqual(len(self.sent),1)
        status=self.monitor.status()
        self.assertEqual(status["counts"],{"baseline":1,"api_accepted":1})
        self.assertNotIn("private-id",json.dumps(status))
        self.assertIn("telegram_sent_at",status["items"][1]["delivery"] or status["items"][0]["delivery"])
        self.monitor.ingest(self.batch([self.row("two")]), self.now)
        self.assertFalse(await self.monitor.deliver_one())

    async def test_stale_future_expired_and_duplicate(self):
        self.monitor.ingest(self.batch([]), self.now)
        stale=self.row("stale",feed_stale=True)
        future=self.row("future");future["published_at"]=(self.now+timedelta(minutes=2)).isoformat()
        old=self.row("old");old["published_at"]=(self.now-timedelta(hours=2)).isoformat()
        one=self.row();two=self.row("two");two["title"]=one["title"]
        self.monitor.ingest(self.batch([stale,future,old,one,two]),self.now)
        self.assertEqual(self.monitor.status()["counts"],{"expired":1,"queued":1,"duplicate":1})

    async def test_timeout_is_not_retried_and_audited_without_secret(self):
        async def timeout(request): raise httpx.ReadTimeout("secret-url-do-not-store")
        await self.monitor.client.aclose()
        self.monitor.client=httpx.AsyncClient(transport=httpx.MockTransport(timeout))
        self.monitor.ingest(self.batch([]),self.now)
        self.monitor.ingest(self.batch([self.row()]),self.now)
        await self.monitor.deliver_one()
        self.assertFalse(await self.monitor.deliver_one())
        status=self.monitor.status()
        self.assertEqual(status["counts"],{"transport_outcome_unknown":1})
        self.assertNotIn("secret-url",json.dumps(status))

    async def test_formatter_escapes_and_does_not_invent_stock_forecast(self):
        row=self.row(symbols=["TCS"]);row["title"]="<b>Profit & growth</b>"
        payload=format_news(row)
        self.assertIn("&lt;b&gt;",payload["text"])
        self.assertIn("Uncertain",payload["text"])
        self.assertLess(len(payload["text"]),4096)

    async def test_same_bot_id_even_rotated_token_blocked(self):
        self.config.news_telegram_bot_token="456:different-token"
        monitor=NewsMonitor(None,self.config)
        await monitor.start()
        self.assertFalse(monitor.configured)
        self.assertIsNone(monitor.task)

    async def test_low_impact_filtered_and_old_queue_rechecked(self):
        self.monitor.ingest(self.batch([]), self.now)
        row=self.row();row['title']='Stocks to buy today: SBI target price raised'
        self.monitor.ingest(self.batch([row]),self.now)
        self.assertEqual(self.monitor.status()['counts'],{'filtered_low_impact':1})
        self.assertFalse(await self.monitor.deliver_one())
        with self.monitor.connect() as db:
            db.execute("UPDATE news_events SET status='queued'")
        self.assertTrue(await self.monitor.deliver_one())
        self.assertEqual(self.sent,[])
        self.assertEqual(self.monitor.status()['counts'],{'filtered_low_impact':1})

    def test_headline_catalysts_english_and_hindi(self):
        keep=[
            'RBI cuts repo rate by 25 basis points',
            'US inflation falls to 2.4% in September',
            'India GDP growth slows to 6%',
            'Brent oil prices jump after supply disruption',
            'Government announces import duty cut',
            'Iran launches missile attack on Israel',
            'आरबीआई ने रेपो दर में कटौती की घोषणा की',
            'भारत की महंगाई दर में गिरावट',
            'कच्चे तेल की कीमतों में उछाल',
            'रिलायंस के तिमाही मुनाफे में गिरावट',
        ]
        skip=[
            'RBI announces essay competition results',
            'RBI may cut repo rate next week',
            'रेपो दर में कटौती की संभावना',
            'Minister addresses political rally',
            'Best stocks to buy today',
            'How to trade crude oil prices',
            'Credit card rates rise: what consumers should know',
            'Nifty closes higher; five stocks in focus',
            'आज खरीदें ये मल्टीबैगर शेयर',
            'क्रेडिट कार्ड के नए नियम जारी',
            'आज बाजार में क्या हुआ',
            'Unknown company reports quarterly profit rise',
        ]
        for title in keep:
            with self.subTest(title=title):self.assertTrue(market_relevance({'title':title})['eligible'])
        for title in skip:
            with self.subTest(title=title):self.assertFalse(market_relevance({'title':title})['eligible'])
        self.assertTrue(market_relevance({'title':'TCS reports quarterly profit growth','symbols':['TCS']})['eligible'])

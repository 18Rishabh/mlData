import asyncio
from contextlib import closing
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import httpx

from app.services.news import NewsService, classify, enrich_row, parse_feed, nse_issuer_mentions
from app.services.news_assessment import assess_news
from app.services.news_relevance import market_relevance
from app.services.marketaux_news import MarketauxNews
from app.services.news_notifications import format_news

NOW = datetime(2026, 11, 3, 9, 0, tzinfo=timezone.utc)


def rss(title, date, description='', link='https://nsearchives.nseindia.com/corporate/file.pdf'):
    return f'<item><title>{title}</title><description>{description}</description><link>{link}</link><pubDate>{date}</pubDate></item>'


class OfficialFeedTests(unittest.TestCase):
    def test_shared_brand_is_not_mapped_to_a_different_issuer(self):
        for title in ('SBI Life Insurance Company Limited', 'ICICI Lombard General Insurance Company Limited', 'Reliance Power Limited', 'Bharti Hexacom Limited'):
            self.assertEqual(nse_issuer_mentions(title), [], title)
        self.assertEqual(nse_issuer_mentions('State Bank of India'), ['SBIN'])
        self.assertEqual(nse_issuer_mentions('Reliance Industries Limited'), ['RELIANCE'])

    def test_nse_announcements_keep_tracked_events_beyond_first_hundred(self):
        items = [rss('Untracked Company', '03-Nov-2026 14:30:00') for _ in range(120)]
        items.append(rss('Tata Consultancy Services Limited', '03-Nov-2026 14:30:00', 'Financial Results for the quarter'))
        content = ('<rss><channel>'+''.join(items)+'</channel></rss>').encode()
        rows = parse_feed(content, 'NSE Announcements', 'Markets', NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['published_at'], NOW.isoformat())
        self.assertIn('Financial Results', rows[0]['title'])
        self.assertEqual(rows[0]['symbols'], ['TCS'])
        self.assertTrue(rows[0]['relevance']['eligible'])
        self.assertEqual(rows[0]['evidence'], 'Official release')
        self.assertIn('IST', rows[0]['time_basis'])
        self.assertEqual(rows[0]['bias'], 'Mixed / unclear')

    def test_announcements_do_not_elevate_scheduled_board_meetings(self):
        row = {'title': 'TCS: Board meeting scheduled to consider financial results', 'source': 'NSE Announcements', 'symbols': ['TCS']}
        self.assertFalse(market_relevance(row)['eligible'])

    def test_nse_midnight_circular_is_date_only_with_no_numeric_urgency(self):
        content=('<rss><channel>'+rss('Revision of derivatives position limits', 'Tue, 3 Nov 2026 00:00:00 +0530')+'</channel></rss>').encode()
        row=parse_feed(content, 'NSE Circulars', 'Policy / regulation', NOW)[0]
        self.assertEqual(row['publication_precision'], 'date_only')
        self.assertTrue(row['relevance']['eligible'])
        self.assertIsNone(row['assessment']['urgency_score'])
        self.assertIsNone(NewsService.source_status('NSE Circulars', [row], NOW)['newest_age_seconds'])

    def test_nse_local_time_not_assigned_to_other_sources(self):
        content=('<rss><channel>'+rss('RBI announces repo rate cut', '03-Nov-2026 14:30:00')+'</channel></rss>').encode()
        self.assertEqual(parse_feed(content, 'ET Markets', 'Markets', NOW), [])

    def test_nse_link_allowlist_still_rejects_lookalike_domains(self):
        content=('<rss><channel>'+rss('TCS', '03-Nov-2026 14:30:00', 'Financial Results', 'https://nsearchives.nseindia.com.evil.example/file')+'</channel></rss>').encode()
        self.assertEqual(parse_feed(content, 'NSE Announcements', 'Markets', NOW), [])


class AttentionTests(unittest.TestCase):
    def row(self, title, **extra):
        return enrich_row(dict(title=title, source='ET Markets', published_at=NOW.isoformat(), **classify(title, 'Markets'), **extra), NOW)

    def test_comment_action_and_uncertain_direction_are_separate(self):
        comment=self.row('FM says open to debate on STT')
        action=self.row('Government announces STT cut')
        self.assertGreater(action['assessment']['urgency_score'], comment['assessment']['urgency_score'])
        self.assertEqual(comment['assessment']['stage'], 'Policy discussion')
        self.assertTrue(all(i['direction']=='Mixed / unclear' for i in action['assessment']['indices']))
        self.assertIn('not expected return', action['assessment']['limits'])

    def test_missing_naive_future_old_and_stale_news_are_unscored(self):
        row=self.row('Government announces STT cut')
        for changes in ({'published_at':''}, {'published_at':NOW.replace(tzinfo=None).isoformat()},
                        {'published_at':(NOW+timedelta(minutes=1)).isoformat()},
                        {'published_at':(NOW-timedelta(hours=2)).isoformat()}, {'feed_stale':True},
                        {'publication_precision':'date_only'}):
            with self.subTest(changes=changes):
                result=assess_news(dict(row, **changes), NOW)
                self.assertIsNone(result['urgency_score'])
                self.assertTrue(all(i['direction']=='Mixed / unclear' for i in result['indices']))

    def test_supported_crude_context_is_not_a_bank_direction_forecast(self):
        assessment=self.row('Crude oil prices surge')['assessment']
        self.assertEqual(assessment['indices'][0]['direction'], 'Bearish context')
        self.assertEqual(assessment['indices'][1]['direction'], 'Mixed / unclear')
        self.assertEqual(assessment['direction_confidence'], 'Low')

    def test_us_tech_yields_and_supply_chains_reach_relevance_gate(self):
        for title, category in [('US Treasury bond yields surge', 'Global yields / dollar'),
                                ('Nvidia reports quarterly revenue above estimates', 'US technology'),
                                ('Red Sea shipping disruption halts freight', 'Supply-chain disruption')]:
            with self.subTest(title=title):
                context=classify(title, 'Global')
                self.assertIsNotNone(context)
                result=market_relevance({'title':title})
                self.assertTrue(result['eligible'])
                self.assertEqual(result['category'], category)
        self.assertFalse(market_relevance({'title':'Nvidia may report record revenue'})['eligible'])

    def test_telegram_shows_priority_not_probability_and_escapes_text(self):
        row=self.row('Government announces STT cut <unsafe>')
        row.update(url='https://example.com', source='ET Markets')
        with patch('app.services.news_notifications.utcnow', return_value=NOW):
            text=format_news(row)['text']
        self.assertIn('75/100', text)
        self.assertIn('not a probability', text)
        self.assertIn('&lt;unsafe&gt;', text)
        self.assertNotIn('<unsafe>', text)
        self.assertLess(len(text), 4096)


class MarketauxTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=str(Path(self.tmp.name)/'quota.db')
        self.calls=[]
        self.mode='ok'
        self.extra=[]
        self.article_url='https://publisher.example/news?tracking=secret'
        async def handler(request):
            self.calls.append(request)
            if self.mode=='fail':
                return httpx.Response(429)
            if self.mode=='oversize':
                return httpx.Response(200, content=b'x'*250001)
            if self.mode=='malformed':
                return httpx.Response(200, json={'error':'failure'})
            return httpx.Response(200, json={'data':self.extra+[{'title':'Crude oil prices surge',
                'url':self.article_url, 'source':'Publisher',
                'published_at':NOW.isoformat()}]})
        self.client=httpx.AsyncClient(transport=httpx.MockTransport(handler))

    async def asyncTearDown(self):
        await self.client.aclose()
        self.tmp.cleanup()

    async def test_empty_key_is_disabled_without_network_or_database(self):
        rows,status=await MarketauxNews('',self.path).fetch(self.client, NOW)
        self.assertEqual(rows, [])
        self.assertEqual(status['status'], 'disabled')
        self.assertFalse(Path(self.path).exists())
        self.assertEqual(self.calls, [])

    async def test_budget_survives_restart_and_keeps_key_out_of_metadata(self):
        first=MarketauxNews('private-test-key', self.path)
        rows,status=await first.fetch(self.client, NOW)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(rows[0]['url'], 'https://publisher.example/news')
        again=MarketauxNews('private-test-key', self.path)
        await again.fetch(self.client, NOW+timedelta(seconds=30))
        self.assertEqual(len(self.calls), 1)
        self.assertNotIn('private-test-key', json.dumps(status))
        self.assertNotIn('countries', self.calls[0].url.params)
        self.assertNotIn('must_have_entities', self.calls[0].url.params)

    async def test_invalid_date_does_not_hide_good_articles_and_article_id_survives(self):
        self.extra=[{'title':'Invalid timestamp', 'url':'https://publisher.example/bad', 'published_at':'invalid'}]
        self.article_url='https://publisher.example/story?id=123&api_token=do-not-keep&utm_source=feed'
        rows,status=await MarketauxNews('key', self.path).fetch(self.client, NOW)
        self.assertEqual(status['status'], 'ok')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['url'], 'https://publisher.example/story?id=123')

    async def test_cross_midnight_does_not_bypass_minimum_interval(self):
        first=MarketauxNews('key', self.path)
        late=NOW.replace(hour=23, minute=59)
        self.assertTrue(first.reserve(late))
        self.assertFalse(MarketauxNews('key', self.path).reserve(late+timedelta(minutes=2)))

    async def test_daily_limit_never_issues_paid_overflow_request(self):
        provider=MarketauxNews('key', self.path)
        provider.reserve(NOW)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE marketaux_budget SET attempts=90,last_attempt=?', ((NOW-timedelta(hours=2)).isoformat(),))
        rows,status=await provider.fetch(self.client, NOW)
        self.assertEqual(status['status'], 'daily_limit')
        self.assertEqual(self.calls, [])

    async def test_http_failure_counts_attempt_and_does_not_retry(self):
        self.mode='fail'
        provider=MarketauxNews('private-test-key', self.path)
        await provider.fetch(self.client, NOW)
        rows,status=await provider.fetch(self.client, NOW+timedelta(seconds=31))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(status['requests_used'], 1)
        self.assertEqual(status['status'], 'unavailable')
        self.assertNotIn('private-test-key', json.dumps(status))

    async def test_budget_storage_failure_fails_closed(self):
        provider=MarketauxNews('key', str(Path(self.tmp.name)))
        rows,status=await provider.fetch(self.client, NOW)
        self.assertEqual(status['status'], 'unavailable')
        self.assertEqual(self.calls, [])

    async def test_malformed_and_oversize_provider_data_do_not_replace_good_cache(self):
        for mode in ('malformed', 'oversize'):
            with self.subTest(mode=mode):
                self.mode='ok'
                path=str(Path(self.tmp.name)/(mode+'.db'))
                provider=MarketauxNews('key',path)
                await provider.fetch(self.client,NOW)
                self.mode=mode
                rows,status=await provider.fetch(self.client,NOW+timedelta(seconds=1001))
                self.assertEqual(status['status'], 'unavailable')
                self.assertTrue(rows[0]['feed_stale'])

    async def test_service_unifies_provider_with_rss_without_secret_exposure(self):
        config=SimpleNamespace(marketaux_api_key='private-test-key', news_provider_db_path=self.path)
        service=NewsService(self.client,config)
        with patch('app.services.news.FEEDS', ()), patch('app.services.news.utcnow',return_value=NOW):
            result=await service.load()
        self.assertEqual(result['items'][0]['source'], 'Marketaux Free')
        self.assertIsNotNone(result['items'][0]['assessment']['urgency_score'])
        self.assertNotIn('private-test-key', json.dumps(result))

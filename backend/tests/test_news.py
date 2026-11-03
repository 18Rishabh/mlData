import unittest
from datetime import datetime,timezone
from email.utils import format_datetime
import httpx
from app.services.news import classify,parse_feed,NewsService,FEEDS,stock_mentions,market_focus

NOW=datetime(2026,9,20,6,tzinfo=timezone.utc)
def feed(title="Crude oil prices rise",link="https://www.bbc.com/news/test",date=None):
    return f'<rss><channel><item><title>{title}</title><link>{link}</link><pubDate>{date or format_datetime(NOW)}</pubDate></item></channel></rss>'.encode()

class NewsRules(unittest.TestCase):
    def test_free_publishers_accept_current_market_headlines(self):
        for source,host in [('Mint Markets','www.livemint.com'),('Mint Companies','www.livemint.com'),('Mint News','www.livemint.com'),('NDTV Profit','www.ndtvprofit.com')]:
            rows=parse_feed(feed(title='India cuts securities transaction tax',link=f'https://{host}/news/example'),source,'Global',NOW)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['scope'],'India')
            self.assertTrue(rows[0]['relevance']['eligible'])

    def test_general_feeds_exclude_sports_and_keep_tax_comments(self):
        for source,host in [('Mint News','www.livemint.com'),('NDTV Profit','www.ndtvprofit.com')]:
            self.assertEqual(parse_feed(feed(title='Cricket team wins final',link=f'https://{host}/sport'),source,'Global',NOW),[])
            rows=parse_feed(feed(title='Finance Minister open to reviewing STT',link=f'https://{host}/tax'),source,'Global',NOW)
            self.assertEqual(len(rows),1)
            self.assertTrue(rows[0]['relevance']['eligible'])

    def test_feed_coverage_distinguishes_empty_quiet_and_date_only(self):
        from datetime import timedelta
        status=NewsService.source_status('Test',[],NOW)
        self.assertEqual(status['coverage_status'],'empty')
        quiet=NewsService.source_status('Test',[{'published_at':(NOW-timedelta(hours=2)).isoformat()}],NOW)
        self.assertEqual(quiet['status'],'ok')
        self.assertEqual(quiet['coverage_status'],'quiet')
        dated=NewsService.source_status('SEBI',[{'published_at':NOW.isoformat(),'publication_precision':'date_only'}],NOW)
        self.assertEqual(dated['coverage_status'],'date_only')
        self.assertIsNone(dated['newest_age_seconds'])

    def test_new_publishers_are_india_context_and_hindi_is_not_direction_scored(self):
        for source,host in [('Moneycontrol Hindi Markets','hindi.moneycontrol.com'),('CNBC TV18 Markets (English)','www.cnbctv18.com')]:
            rows=parse_feed(feed(title='Market update',link=f'https://{host}/news/example'),source,'Markets',NOW)
            self.assertEqual(rows[0]['scope'],'India')
            self.assertEqual(rows[0]['evidence'],'Publisher report')
        self.assertEqual(classify('Crude oil rises नहीं, बाजार पर नजर','Markets')['bias'],'Mixed / unclear')

    def test_old_moneycontrol_and_lookalike_urls_are_not_recent_news(self):
        self.assertEqual(parse_feed(feed(link='https://hindi.moneycontrol.com/story',date='Tue, 23 Apr 2024 13:41:02 +0530'),'Moneycontrol Hindi Markets','Markets',NOW),[])
        self.assertEqual(parse_feed(feed(link='https://hindi.moneycontrol.com.evil.example/story'),'Moneycontrol Hindi Markets','Markets',NOW),[])
    def test_rbi_local_dates_are_disclosed_and_converted_only_for_rbi(self):
        content=feed(title='Reserve Bank policy update',link='https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=42',date='Sun, 20 Sep 2026 11:30:00')
        rows=parse_feed(content,'RBI Notifications','Policy / regulation',NOW)
        self.assertEqual(rows[0]['published_at'],NOW.isoformat())
        self.assertEqual(rows[0]['evidence'],'Official release')
        self.assertEqual(rows[0]['scope'],'India')
        self.assertIn('IST',rows[0]['time_basis'])
        self.assertIn('Policy / regulation',rows[0]['topics'])
        self.assertEqual(parse_feed(content,'ET Markets','Markets',NOW),[])

    def test_earnings_and_banking_are_relevance_not_bullish_claims(self):
        rows=parse_feed(feed(title='HDFC Bank profit rises ahead of earnings call'),'ET Markets','Markets',NOW)
        self.assertEqual(rows[0]['event_type'],'Earnings / calls')
        self.assertIn('Banking',rows[0]['topics'])
        self.assertEqual(rows[0]['bias'],'Mixed / unclear')

    def test_ambiguous_and_negated_headlines_are_not_directional(self):
        for title in ("Crude oil may rise", "Crude oil prices do not rise", "Will crude oil prices fall?", "Crude oil rises but oil falls", "Oil company shares rise"):
            self.assertEqual(classify(title,"Markets")["bias"],"Mixed / unclear")
        self.assertEqual(classify("Crude oil prices surge","Markets")["bias"],"Bearish context")
        self.assertEqual(classify("Brent falls","Markets")["bias"],"Bullish context")
        self.assertIsNone(classify("New film wins local award","Global"))

    def test_dates_links_and_entities_are_validated(self):
        self.assertEqual(len(parse_feed(feed(),"BBC","Global",NOW)),1)
        for link in ("javascript:alert(1)","https://evil.example/story","https://www.bbc.com.evil.example/story"):
            self.assertEqual(parse_feed(feed(link=link),"BBC","Global",NOW),[])
        for date in ("invalid","Sun, 20 Sep 2026 06:00:00", "Tue, 22 Sep 2026 06:00:00 +0000","Tue, 01 Sep 2026 06:00:00 +0000"):
            self.assertEqual(parse_feed(feed(date=date),"BBC","Global",NOW),[])
        with self.assertRaises(ValueError):parse_feed(b'<!DOCTYPE rss><rss/>',"BBC","Global",NOW)
        with self.assertRaises(ValueError):parse_feed(b'<html/>',"BBC","Global",NOW)

    def test_single_aliases_match_company_names_not_letters(self):
        self.assertEqual(stock_mentions("I expect a new policy"), [])
        self.assertEqual(stock_mentions("ITC Wipro NTPC"), ["ITC", "WIPRO", "NTPC"])

    def test_stock_mentions_extract_index_constituents_without_direction(self):
        mentions = stock_mentions("Reliance reports strong results and HDFC Bank board meeting details")
        self.assertIn("RELIANCE", mentions)
        self.assertIn("HDFCBANK", mentions)
        self.assertNotIn("STRONG", mentions)

    def test_focus_excludes_stale_old_future_and_undated_headlines(self):
        rows=[{"title":"Reliance results", "published_at":date, **extra} for date,extra in [
            ("2026-09-20T06:00:00+00:00", {"feed_stale":True}),
            ("2026-09-18T06:00:00+00:00", {}),
            ("2026-09-21T06:00:00+00:00", {}),
            ("invalid", {}),
            ("2026-09-20T06:00:00", {})]]
        self.assertEqual(market_focus(rows, NOW), [])
        parsed=parse_feed(feed(title="HDFC Bank earnings"),"ET Markets","Markets",NOW)
        self.assertEqual(parsed[0]["symbols"], ["HDFCBANK"])

    def test_market_focus_groups_relevant_stocks_by_headline_mentions(self):
        rows = [
            {"title": "Reliance results update", "published_at": "2026-09-20T06:00:00+00:00"},
            {"title": "HDFC Bank board meeting to consider fundraising", "published_at": "2026-09-20T05:45:00+00:00"},
            {"title": "Reliance results update", "published_at": "2026-09-20T05:30:00+00:00"},
        ]
        focus = market_focus(rows, NOW)
        self.assertEqual(focus[0]["symbol"], "RELIANCE")
        self.assertEqual(focus[0]["mentions"], 2)
        self.assertEqual(focus[0]["signal"], "High attention")
        self.assertEqual(focus[1]["symbol"], "HDFCBANK")
        self.assertEqual(focus[1]["mentions"], 1)
        self.assertIn("context", focus[1]["valuation_context"].lower())

class NewsFeeds(unittest.IsolatedAsyncioTestCase):
    async def test_official_releases_survive_busy_newer_headline_feeds(self):
        now=datetime.now(timezone.utc)
        from datetime import timedelta
        def handler(request):
            if request.url.host=='rbi.org.in':
                return httpx.Response(200,content=feed(title='RBI policy notice',link='https://www.rbi.org.in/notice',date=format_datetime(now-timedelta(hours=30))))
            content=b'<rss><channel>'+b''.join(feed(title=f'Markets headline {i}',link=f'https://www.bbc.com/news/{i}',date=format_datetime(now)).split(b'<channel>')[1].split(b'</channel>')[0] for i in range(100))+b'</channel></rss>'
            return httpx.Response(200,content=content)
        service=NewsService(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            result=await service.load()
            self.assertEqual(len(result['items']),81)
            self.assertTrue(any(i['evidence']=='Official release' for i in result['items']))
        finally: await service.close()

    async def test_partial_failure_retains_explicitly_stale_data_and_deduplicates(self):
        failed=False
        def handler(request):
            return httpx.Response(503) if failed else httpx.Response(200,content=feed(date=format_datetime(datetime.now(timezone.utc))))
        service=NewsService(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        try:
            first=await service.load()
            self.assertEqual(len(first['items']),1)
            self.assertTrue(all(s['status']=='ok' for s in first['sources'] if s['name']!='Marketaux Free'))
            self.assertTrue(all(s['newest_published_at'] for s in first['sources'] if s.get('item_count')))
            self.assertEqual(next(s for s in first['sources'] if s['name']=='NSE Announcements')['coverage_status'], 'empty')
            failed=True
            second=await service.load()
            self.assertTrue(second['items'][0]['feed_stale'])
            self.assertTrue(all(s['status']=='unavailable' for s in second['sources'] if s['name']!='Marketaux Free'))
        finally:await service.close()

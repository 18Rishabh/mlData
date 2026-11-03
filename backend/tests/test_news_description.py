from datetime import datetime, timezone
from email.utils import format_datetime
from html import unescape
import re
import unittest
from unittest.mock import patch

from app.services.news import parse_feed
from app.services.news_notifications import format_news
from app.services.news_text import publisher_summary

NOW = datetime(2026,11,3,9,tzinfo=timezone.utc)


class DetailedNewsTests(unittest.TestCase):
    def row(self, **updates):
        row={'title':'Government announces STT cut','source':'ET Markets','url':'https://economictimes.indiatimes.com/story?id=123',
             'published_at':NOW.isoformat(),'summary':'The Finance Ministry has released a statement. Read the official terms.',
             'topics':['India markets'],'bias':'Mixed / unclear'}
        row.update(updates)
        return row

    def format(self, row):
        with patch('app.services.news_notifications.utcnow',return_value=NOW):
            return format_news(row)

    def test_publisher_excerpt_removes_markup_scripts_and_styles(self):
        text=publisher_summary('<p>Finance &amp; markets</p><script>do not show</script><style>body{color:red}</style><p>Official statement</p>')
        self.assertEqual(text,'Finance & markets Official statement')
        self.assertLessEqual(len(publisher_summary('x'*10000)),420)
        self.assertEqual(publisher_summary(None),'')

    def test_rss_summary_survives_to_alert(self):
        xml=f'<rss><channel><item><title>Government announces STT cut</title><description><![CDATA[<p>Official scope &amp; dates are published.</p>]]></description><link>https://www.cnbctv18.com/story</link><pubDate>{format_datetime(NOW)}</pubDate></item></channel></rss>'.encode()
        row=parse_feed(xml,'CNBC TV18 Markets (English)','Markets',NOW)[0]
        self.assertEqual(row['summary'],'Official scope & dates are published.')
        self.assertIn('Official scope &amp; dates are published.',self.format(row)['text'])

    def test_alert_contains_description_sentiment_channel_checks_and_original_link(self):
        row=self.row()
        result=self.format(row)
        for text in ('Publisher description','Sentiment / expected index context','NIFTY: Mixed / unclear',
                     'Why it matters','What to check next','75/100','not a probability','Finance Ministry has released'):
            self.assertIn(text,result['text'])
        self.assertIn('href="'+row['url']+'"',result['text'])
        self.assertEqual(result['reply_markup']['inline_keyboard'][0][0]['url'],row['url'])
        self.assertNotIn('Bullish context',result['text'])

    def test_no_description_is_explicit_and_nse_link_identifies_filing(self):
        row=self.row(summary='',source='NSE Circulars',publication_precision='date_only',url='https://nsearchives.nseindia.com/file.pdf')
        result=self.format(row)
        self.assertIn('No additional publisher description',result['text'])
        self.assertIn('time unavailable',result['text'])
        self.assertIn('Open original NSE filing / circular',result['text'])
        self.assertNotIn('/100',result['text'])

    def test_source_and_html_escaping_cannot_inject_markup(self):
        row=self.row(title='Government announces STT cut <b>unsafe</b>',summary='Details <img src=x> & more',
                     publisher='Example <publisher>',url='https://example.com/story?id=123&lang=en')
        result=self.format(row)
        self.assertIn('&lt;b&gt;unsafe&lt;/b&gt;',result['text'])
        self.assertNotIn('<img',result['text'])
        self.assertIn('Example &lt;publisher&gt;',result['text'])
        self.assertIn('id=123&amp;lang=en',result['text'])

    def test_long_unicode_message_keeps_valid_markup_and_source_link(self):
        row=self.row(title='Government announces STT cut '+'😀&<>'*300,summary='😀&<>'*300)
        row['reaction']={'indices':[{'symbol':symbol,'windows':[{'minutes':m,'status':'missing_data'} for m in (-5,5,15)]}
                                    for symbol in ('NIFTY','BANKNIFTY','SENSEX')]}
        result=self.format(row)
        visible=unescape(re.sub(r'<[^>]+>','',result['text']))
        self.assertLessEqual(len(visible.encode('utf-16-le'))//2,4000)
        self.assertIn('Read original webpage</a>',result['text'])
        self.assertEqual(result['text'].count('<b>'),result['text'].count('</b>'))
        self.assertEqual(result['text'].count('<a '),result['text'].count('</a>'))

    def test_unsafe_link_is_rejected(self):
        for url in ('javascript:alert(1)','https://user:password@example.com/story'):
            with self.assertRaises(ValueError):
                self.format(self.row(url=url))

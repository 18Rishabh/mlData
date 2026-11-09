from copy import deepcopy
from html.parser import HTMLParser
import unittest
from test_telegram_index import event
from app.services.telegram_format import telegram_request
from app.services.telegram_index_tables import detail_html,rich_payload,table


class Structure(HTMLParser):
    def __init__(self):
        super().__init__();self.stack=[];self.tables=[];self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=='br':return
        self.stack.append(tag)
        if tag=='table':self.current=[]
        if tag=='tr':self.current.append(0)
        if tag in ('td','th'):self.current[-1]+=1
    def handle_endtag(self,tag):
        assert self.stack.pop()==tag,tag
        if tag=='table':self.tables.append(self.current);self.current=None


class RichIndexTests(unittest.TestCase):
    def test_correct_method_schema_tables_and_unchanged_inputs(self):
        row=event();before=deepcopy(row)
        method,payload=telegram_request(row,'https://desk.example')
        self.assertEqual(method,'sendRichMessage')
        self.assertEqual(set(payload),{'rich_message','reply_markup'})
        self.assertEqual(set(payload['rich_message']),{'html','skip_entity_detection'})
        html=payload['rich_message']['html']
        parser=Structure();parser.feed(html)
        self.assertFalse(parser.stack)
        self.assertGreaterEqual(len(parser.tables),6)
        self.assertTrue(all(len(set(widths))==1 and max(widths)<=3 for widths in parser.tables))
        self.assertIn('<details>',html)
        self.assertIn('Call (CE)',html);self.assertIn('Put (PE)',html)
        self.assertIn('What changed since',html)
        self.assertNotIn('<blockquote',html)
        self.assertLess(len(html.encode('utf-8')),30000)
        self.assertEqual(before,row)

    def test_zero_missing_sign_precision_and_contract_identity(self):
        row=event();contracts=row['buying_watch']['greek_review']['contracts']
        contracts[0]['iv_change_pp']=0;contracts[1]['delta']=None
        html=telegram_request(row,'')[1]['rich_message']['html']
        for value in ['+0.00','0.53072','0.000440','-31.71','-70,540','+143,400','1,408,440']:
            self.assertIn(value,html)
        self.assertIn('— means unavailable, not zero',html)
        self.assertNotIn('None',html)
        # Different calls are not silently picked and labelled as one contract.
        contracts.append(deepcopy(contracts[0]))
        html=telegram_request(row,'')[1]['rich_message']['html']
        self.assertNotIn('0.53072',html)

    def test_escape_cells_core_and_keep_safe_buttons(self):
        row=event();row['buying_watch']['options']['expiry']='<unsafe>&'
        row['level_watch']['support'][0]['name']='<script>'
        payload=telegram_request(row,'https://desk.example')[1]
        html=payload['rich_message']['html']
        self.assertIn('&lt;unsafe&gt;&amp;',html)
        self.assertNotIn('<script>',html)
        self.assertEqual(len(payload['reply_markup']['inline_keyboard']),2)
        for kind,signal in [('LEVEL WATCH','WAIT'),('SETUP INVALIDATED','CE WATCH')]:
            row['kind']=kind;row['buying_watch']['signal']=signal
            html=telegram_request(row,'')[1]['rich_message']['html']
            self.assertIn('WAIT' if kind=='LEVEL WATCH' else 'SETUP INVALIDATED',html.split('<details>')[0])

    def test_legacy_events_keep_standard_transport(self):
        method,payload=telegram_request({'symbol':'SYSTEM','kind':'AUTHENTICATION','message':'Renewal status','observed_at':'2026-11-03T10:00:00Z'},'')
        self.assertEqual(method,'sendMessage')
        self.assertIn('text',payload)
        self.assertNotIn('rich_message',payload)

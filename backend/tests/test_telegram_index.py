from copy import deepcopy
from html import unescape
from html.parser import HTMLParser
import re
import unittest
from app.services.telegram_format import telegram_payload
from app.services.telegram_index import units


def event(signal='WAIT'):
    return {'symbol':'SENSEX','kind':'LEVEL WATCH','observed_at':'2026-11-03T09:55:00+00:00',
            'buying_watch':{'signal':signal,'market_direction':'UPTREND',
                'checks':[{'name':'DEMA alignment','passed':False}],
                'metrics':{'adx14':16.15,'rsi14':60.32,'atr14':58.82},
                'greek_review':{'contracts':[
                    {'side':'CE','strike':76700,'iv':15.01,'iv_change_pp':1.30,'iv_state':'RAPID IV RISE',
                     'delta':.53072,'gamma':.00044,'theta':-91.13221,'vega':23.90198,
                     'iv_only_sensitivity':31.01,'received_at':'2026-11-03T09:55:14+00:00'},
                    {'side':'PE','strike':76700,'iv':20.29,'iv_change_pp':-1.33,'iv_state':'RAPID IV FALL',
                     'delta':-.47584,'gamma':.00033,'theta':-98.28936,'vega':23.92922,
                     'iv_only_sensitivity':-31.71,'received_at':'2026-11-03T09:55:14+00:00'}]},
                'oi_leaders':{'CE':[{'strike':78000,'oi':1408440},{'strike':79500,'oi':1355480}],
                              'PE':[{'strike':75000,'oi':1406140},{'strike':73000,'oi':1229760}]},
                'options':{'expiry':'2026-11-05','observations':{'status':'READY','from':'2026-11-03T09:49:16+00:00',
                    'to':'2026-11-03T09:55:14+00:00','seconds':358,'contracts':[
                    {'side':'CE','strike':76700,'oi_change':-70540,'ltp_change':30.65,'iv_change':1.30,
                     'volume':{'added':337900,'trend':'SIMILAR','rate_ratio':1.10}},
                    {'side':'PE','strike':76700,'oi_change':143400,'ltp_change':-32.15,'iv_change':-1.33,
                     'volume':{'added':356240,'trend':'INCREASING','rate_ratio':1.98}}]}}},
            'level_watch':{'close':76717.13,'values':{'DEMA10':76684.8,'DEMA20':76669.94,'DEMA50':76791.14},
                           'support':[{'price':76033.74,'name':'Opening-range low'},{'price':76421.48,'name':'Opening-range high'}],
                           'resistance':[]}}


class TelegramIndex(unittest.TestCase):
    def test_beginner_reading_order_single_expandable_panel_and_no_mutation(self):
        data=event(); original=deepcopy(data)
        payload=telegram_payload(data,'https://desk.example')
        message=payload['text'];lead=message.split('<blockquote')[0]
        self.assertTrue(lead.startswith('🟡'))
        self.assertLess(lead.index('New trade: WAIT'),lead.index('Why we are waiting'))
        self.assertLess(lead.index('Why we are waiting'),lead.index('Nearby price levels'))
        self.assertIn('↗ UPWARD',lead)
        self.assertNotIn('Delta',lead)
        self.assertNotIn('<pre>',message)
        self.assertEqual(message.count('<blockquote expandable>'),1)
        self.assertEqual(message.count('</blockquote>'),1)
        self.assertIn('Vega',message)
        self.assertIn('Theta',message)
        self.assertLessEqual(units(message),4000)
        self.assertEqual(data,original)

    def test_levels_use_nearest_actual_side_and_distances(self):
        data=event()
        data['level_watch']['support'].append({'price':78000,'name':'wrong side'})
        data['level_watch']['resistance']=[{'price':75000,'name':'also wrong'},{'price':float('nan'),'name':'missing'}]
        message=telegram_payload(data,'')['text'].split('<blockquote')[0]
        self.assertIn('295.65 points below',message)
        self.assertIn('683.39 points below',message)
        self.assertLess(message.index('76,421.48'),message.index('76,033.74'))
        self.assertIn('Resistance above:</b> Not available',message)
        self.assertNotIn('wrong',message)
        self.assertNotIn('unlimited upside',message)

    def test_watch_colours_and_cancelled_do_not_become_orders(self):
        for side,icon in [('CE','🟢'),('PE','🔴')]:
            data=event(side+' WATCH')
            message=telegram_payload(data,'')['text']
            self.assertTrue(message.startswith(icon))
            self.assertIn('review only',message.splitlines()[0])
            self.assertIn('not a BUY NOW instruction',message)
            data['kind']='SETUP INVALIDATED'
            data['setup']={'trigger':76700,'invalidation':76600}
            message=telegram_payload(data,'')['text']
            self.assertTrue(message.startswith('⚪'))
            self.assertNotIn(side+' WATCH',message)
            self.assertIn('previous one is cancelled',message)

    def test_watch_shows_track_record_line(self):
        data=event('CE WATCH')
        self.assertIn('first recorded CE watch',telegram_payload(data,'')['text'])
        data['buying_watch']['history']={'sides':{'CE':{'signals':3,'sample_status':'TOO_FEW','30m':{'measured':0}}}}
        self.assertIn('3 past CE watches, none measured yet',telegram_payload(data,'')['text'])
        data['buying_watch']['history']['sides']['CE']['30m']={'measured':4,'index_right_way_share':.75,'option_profit_share':.5}
        message=telegram_payload(data,'')['text']
        self.assertIn('index moved the right way 3 of 4; option bid-exit profitable 2 of 4. Too few to rely on.',message)
        self.assertLess(len(message),4096)
        self.assertNotIn('Track record',telegram_payload(event('WAIT'),'')['text'])

    def test_buttons_have_real_index_specific_destinations_and_safe_origins(self):
        payload=telegram_payload(event(),'https://desk.example')
        rows=payload['reply_markup']['inline_keyboard']
        self.assertEqual(rows[0][0]['url'],'https://desk.example/?symbol=SENSEX&view=overview')
        self.assertIn('view=options',rows[0][1]['url'])
        self.assertIn('view=learn#telegram-alert-guide',rows[1][0]['url'])
        self.assertEqual(rows[0][0]['style'],'primary')
        for origin in ['http://desk.example','https://user:private@desk.example','https://desk.example?token=private','https://desk.example#old']:
            self.assertNotIn('reply_markup',telegram_payload(event(),origin))

    def test_missing_zero_unicode_and_escaping_stay_valid_and_bounded(self):
        data=event()
        data['symbol']='<bad>&'
        data['level_watch']['support'][0]['name']='😀'*1000+'<bad>'
        data['buying_watch']['options']['observations']['contracts'][0].update(oi_change=0,ltp_change=0)
        data['buying_watch']['greek_review']['contracts'][0]['iv_change_pp']=0
        data['buying_watch']['metrics']['adx14']=None
        message=telegram_payload(data,'')['text']
        self.assertIn('&lt;bad&gt;&amp;',message)
        self.assertIn('change +0.00 percentage points',message)
        self.assertIn('ADX Unavailable',message)
        self.assertNotIn('NaN',message)
        self.assertLessEqual(units(message),4000)
        HTMLParser().feed(message)
        self.assertEqual(message.count('<blockquote'),message.count('</blockquote>'))

    def test_unknown_signal_and_naive_time_do_not_create_direction_or_local_time(self):
        data=event('BUY CE')
        data['observed_at']='2026-11-03T15:25:00'
        message=telegram_payload(data,'')['text']
        self.assertIn('WAIT · no new entry',message.splitlines()[0])
        self.assertIn('Time unavailable',message)
        self.assertNotIn('BUY CE',message)

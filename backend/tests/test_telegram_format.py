import unittest
from app.services.telegram_format import telegram_payload

class TelegramFormatTests(unittest.TestCase):
    def event(self,direction='UP',kind='SETUP CONFIRMED'):
        return {'symbol':'SENSEX','kind':kind,'observed_at':'2026-09-22T04:45:00+00:00','setup':{'direction':direction,'level_name':'Previous-day high','trigger':74994.26,'invalidation':74987.4,'evidence':['Two closes above trigger'],'concerns':['Volume unavailable'],'invalidation_rule':'A completed close below the reference level invalidates continuation.'}}
    def test_directions_and_invalidation(self):
        for direction,label in [('UP','🟢'),('DOWN','🔴')]:
            payload=telegram_payload(self.event(direction),'https://example.com')
            self.assertIn(label,payload['text']);self.assertIn('74,994.26',payload['text'])
            self.assertIn('10:15 AM IST',payload['text'])
            self.assertEqual(payload['parse_mode'],'HTML')
            self.assertIn('reply_markup',payload)
        value=telegram_payload(self.event(kind='SETUP INVALIDATED'),'')['text']
        self.assertIn('⚪',value);self.assertIn('does not confirm an opposite',value)
        self.assertNotIn('Why confirmed',value)
    def test_escaping_missing_and_old_events(self):
        e=self.event();e['setup']['evidence']=['<b>test & text</b>'];e['setup']['trigger']=None
        p=telegram_payload(e,'https://user:secret@example.com')
        self.assertIn('&lt;b&gt;test &amp; text&lt;/b&gt;',p['text'])
        self.assertIn('Unavailable',p['text']);self.assertNotIn('reply_markup',p)
        e.pop('setup');e['message']='Legacy <event>';e['observed_at']='bad'
        self.assertIn('Legacy &lt;event&gt;',telegram_payload(e,'')['text'])
    def test_preview_and_long_content(self):
        e=self.event();e['preview']=True;e['setup']['evidence']=['x'*10000]*20
        p=telegram_payload(e,'https://example.com')
        self.assertIn('NOT A LIVE SIGNAL',p['text']);self.assertLess(len(p['text']),4096)

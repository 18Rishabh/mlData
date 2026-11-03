import unittest
from html.parser import HTMLParser
from app.services.telegram_format import telegram_payload
from app.services.telegram_format import paired_sections, price_ladder


class BeginnerTests(unittest.TestCase):
    def test_market_direction_is_separate_from_entry(self):
        event=self.event()
        event['buying_watch']['market_direction']='DOWNTREND'
        msg=telegram_payload(event,'')['text']
        self.assertIn('Market direction (15m):</b> ↘ DOWNWARD',msg)
        self.assertIn('New trade: WAIT',msg)
        self.assertIn('Short-term price',msg)

    def event(self, signal='WAIT'):
        return dict(symbol='SENSEX', kind='LEVEL WATCH', observed_at='2026-10-09T12:15:00+05:30',
            level_watch=dict(close=72332.53, values=dict(DEMA10=72329.06, DEMA20=72405.74, DEMA50=72336.53),
                events=[dict(minutes=15,name='DEMA20',state='HELD TEST BELOW',price=72242.76)],
                support=[dict(name='Opening-range high',price=72036.03)],
                resistance=[dict(name='Previous-day high',price=72693.97)]),
            buying_watch=dict(signal=signal, checks=[dict(name='DEMA alignment',passed=False)],
                greek_review=dict(contracts=[])))

    def test_wait_explains_mixed_direction_missing_iv_and_position_limit(self):
        msg=telegram_payload(self.event(),'')['text']
        lead=msg.split('<blockquote')[0]
        self.assertTrue(lead.startswith('\U0001f7e1'))
        for phrase in ['Neither CE nor PE qualifies','direction is unclear','IV change unknown',
                       'HOLD/EXIT is not assessed','72,036.03','72,693.97']:
            self.assertIn(phrase,lead)
        self.assertIn('dipped to the line, closed above',msg)
        self.assertNotIn('HELD TEST BELOW',msg)
        self.assertIn('<blockquote expandable>',msg)
        HTMLParser().feed(msg)
        self.assertLess(len(msg),4096)

    def test_watch_never_becomes_buy_now_and_invalidated_never_invites_entry(self):
        for side,color in [('CE','\U0001f7e2'),('PE','\U0001f534')]:
            event=self.event(side+' WATCH')
            msg=telegram_payload(event,'')['text']
            self.assertTrue(msg.startswith(color))
            self.assertIn('not a BUY NOW instruction',msg)
            event.update(kind='SETUP INVALIDATED',setup={'trigger':72300,'invalidation':72200})
            msg=telegram_payload(event,'')['text']
            self.assertIn('SETUP INVALIDATED',msg.splitlines()[0])
            self.assertNotIn('before considering an entry',msg)
            self.assertNotIn(side+' WATCH',msg)

    def test_unknown_signal_is_not_a_buy_label(self):
        msg=telegram_payload(self.event('WAIT'),'')['text']
        self.assertNotIn('BUY CE',msg)
        self.assertNotIn('BUY PE',msg)

    def test_data_then_meaning_in_each_topic_and_price_above_mixed_lines(self):
        event=self.event()
        event['level_watch'].update(close=55235.10,values=dict(DEMA10=55205.48,DEMA20=55196.22,DEMA50=55199.83))
        sections=paired_sections(event['buying_watch'],event['level_watch'])
        for section in sections:
            self.assertIn('<b>Meaning:</b>',section)
            self.assertGreater(section.index('<b>Meaning:</b>'),section.index('</b>'))
        self.assertIn('above all three lines, but the lines are not ordered upward',sections[0])
        self.assertNotIn('Price sits among',sections[0])

    def test_ladder_sorted_missing_reference_and_not_live_tick(self):
        watch=dict(close=105,support=[dict(name='lower',price=90),dict(name='near',price=100)],resistance=[])
        ladder='\n'.join(price_ladder(watch))
        self.assertLess(ladder.index('105.00'),ladder.index('100.00'))
        self.assertLess(ladder.index('100.00'),ladder.index('90.00'))
        self.assertIn('R: Not available',ladder)
        self.assertIn('latest completed candle',ladder)
        self.assertIn('not drawn to scale',ladder)
        self.assertNotIn('0.00 | Resistance',ladder)

if __name__=='__main__':unittest.main()

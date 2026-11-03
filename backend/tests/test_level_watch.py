import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace as NS
from copy import deepcopy
from app.services.level_watch import dema_series, classify, watch_frame, alert_context
from app.services.structure_engine import frame_analysis
from app.services.market_data import IST
from app.services.notifications import ChangeDetector
from app.services.telegram_format import telegram_payload
from test_notifications import snapshot, NOW


def bars(values):
    start=datetime(2026,10,8,9,15,tzinfo=IST)
    return [NS(time=start+timedelta(minutes=5*i), open=v, high=v+1, low=v-1, close=v) for i,v in enumerate(values)]


class DemaTests(unittest.TestCase):
    def test_independent_numeric_seed_and_warmup(self):
        # Period 3: first EMA [2,3,4,5,6], second EMA seeded at 3 => DEMA 5,6,7.
        self.assertEqual(dema_series([1,2,3,4,5,6,7],3),[None,None,None,None,5,6,7])
        for period in (10,20,50):
            got=dema_series([123.456789]*(2*period+1),period)
            self.assertTrue(all(v is None for v in got[:2*period-2]))
            self.assertAlmostEqual(got[2*period-2],123.456789)
        self.assertEqual(dema_series([],20),[])
        self.assertTrue(all(v is None for v in dema_series([float('nan')]*50,10)))

    def test_cross_rejection_failed_break_and_buffer(self):
        for values, state in [([99,99,102],'CLOSED ABOVE'),([101,101,98],'CLOSED BELOW'),
                              ([99,102,98],'FAILED BREAK ABOVE'),([101,98,102],'FAILED BREAK BELOW')]:
            self.assertEqual(classify(bars(values),[100]*3,1)[0],state)
        test=bars([97,98,98]);test[-1].high=100
        self.assertEqual(classify(test,[100]*3,1)[0],'REJECTED TEST ABOVE')
        test=bars([103,102,102]);test[-1].low=100
        self.assertEqual(classify(test,[100]*3,1)[0],'HELD TEST BELOW')
        self.assertIsNone(classify(bars([99,99,100.1]),[100]*3,1))
        # Moving line's current-close value cannot retrospectively qualify a wick touch.
        test=bars([97,98,97]);test[-1].high=99
        self.assertIsNone(classify(test,[100,100,98],.2))

    def test_freshness_gap_and_level_availability(self):
        series=bars([99]*49+[102]);now=series[-1].time+timedelta(minutes=5)
        level=NS(name='Opening-range high',kind='resistance',price=100,available_at=series[-3].time)
        def watch(bs=series,at=now,ref=level):return watch_frame(bs,5,frame_analysis(bs,5,at),[ref],at)
        result=watch()
        self.assertEqual(result['status'],'READY')
        self.assertIn('Opening-range high',[e['name'] for e in result['events']])
        self.assertEqual(result['support'][0]['price'],100)
        self.assertEqual(result['resistance'],[])
        late=deepcopy(level);late.available_at=series[-2].time
        self.assertNotIn('Opening-range high',[e['name'] for e in watch(ref=late)['events']])
        self.assertEqual(watch(at=now+timedelta(minutes=8))['events'],[])
        self.assertEqual(watch(at=now-timedelta(seconds=1))['status'],'UNAVAILABLE')
        incomplete=series[:20]+series[21:]
        self.assertEqual(watch(bs=incomplete)['lines'],{})
        self.assertIsNone(result['values']['EMA200'])

    def test_batching_startup_same_poll_gap_and_setup_coalescing(self):
        engine=ChangeDetector();first=snapshot();self.assertEqual(engine.evaluate(first,NOW),[])
        nxt=deepcopy(first);at=NOW+timedelta(minutes=5);nxt.research.frames[0].as_of=at
        event=dict(name='DEMA10',price=100,state='CLOSED ABOVE',minutes=5,observed_at=at.isoformat())
        watch=dict(status='READY',as_of=at.isoformat(),events=[event],support=[],resistance=[],values={})
        nxt.research.level_watch={'5':watch,'15':{**watch,'events':[{**event,'minutes':15}]}}
        detected=engine.evaluate(nxt,at)
        self.assertEqual([e['kind'] for e in detected],['LEVEL WATCH'])
        self.assertEqual(len(detected[0]['level_watch']['events']),2)
        self.assertEqual(engine.evaluate(nxt,at),[])
        engine=ChangeDetector();self.assertEqual(engine.evaluate(nxt,at),[])
        engine=ChangeDetector();engine.evaluate(first,NOW)
        nxt.research.setups=[dict(id='a',state='CONFIRMED',direction='UP',title='Break',level_name='PDH',trigger=100,invalidation=90,invalidation_rule='Return',evidence=[],concerns=[])]
        result=engine.evaluate(nxt,at)
        self.assertEqual([e['kind'] for e in result],['SETUP CONFIRMED'])
        self.assertEqual(len(result[0]['level_watch']['events']),2)
        engine=ChangeDetector();engine.evaluate(first,NOW)
        nxt.research.frames[0].as_of=NOW+timedelta(minutes=10)
        self.assertFalse(any(e['kind']=='LEVEL WATCH' for e in engine.evaluate(nxt,NOW+timedelta(minutes=10))))

    def test_message_bounded_escaped_and_numeric_references(self):
        watch=dict(close=25100,values={'DEMA10':25090,'DEMA20':25080},support=[{'name':'PDL','price':25000}],resistance=[],
                   events=[dict(minutes=5,name='<unsafe>',state='CLOSED ABOVE',price=25090)]*30)
        message=telegram_payload(dict(kind='LEVEL WATCH',symbol='NIFTY',observed_at=NOW.isoformat(),level_watch=watch,preview=True),'')['text']
        self.assertIn('25,000.00',message)
        self.assertIn('<b>Resistance:</b> Unavailable',message)
        self.assertIn('&lt;unsafe&gt;',message)
        self.assertIn('SAMPLE DATA',message)
        self.assertLess(len(message),3500)

    def test_combination_transition_without_new_cross_and_no_intrabar_replay(self):
        engine=ChangeDetector();first=snapshot();engine.evaluate(first,NOW)
        nxt=deepcopy(first);at=NOW+timedelta(minutes=5);nxt.research.frames[0].as_of=at
        nxt.research.level_watch={'5':dict(status='READY',as_of=at.isoformat(),events=[])}
        nxt.research.buying_watch={'signal':'CE WATCH','setup':{'id':'a'}}
        result=engine.evaluate(nxt,at)
        self.assertEqual([e['kind'] for e in result],['LEVEL WATCH'])
        self.assertEqual(result[0]['buying_watch']['signal'],'CE WATCH')
        self.assertEqual(engine.evaluate(nxt,at),[])
        nxt.research.frames[0].as_of+=timedelta(minutes=5)
        nxt.research.level_watch['5']['as_of']=nxt.research.frames[0].as_of.isoformat()
        self.assertEqual(engine.evaluate(nxt,at+timedelta(minutes=5)),[])
        # Losing eligibility must also emit a change without a new line cross.
        nxt.research.frames[0].as_of+=timedelta(minutes=5)
        nxt.research.level_watch['5']['as_of']=nxt.research.frames[0].as_of.isoformat()
        nxt.research.buying_watch={'signal':'WAIT'}
        result=engine.evaluate(nxt,at+timedelta(minutes=10))
        self.assertEqual([e['kind'] for e in result],['LEVEL WATCH'])
        self.assertTrue(result[0]['level_watch']['combination_changed'])
        self.assertEqual(result[0]['buying_watch']['signal'],'WAIT')

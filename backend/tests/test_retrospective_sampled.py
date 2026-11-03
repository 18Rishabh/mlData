import unittest
from datetime import datetime,timedelta
from app.services.market_data import IST
from scripts.retrospective_sampled import run

class SampledPilotTests(unittest.TestCase):
    def data(self):
        start=datetime(2026,10,1,10,0,30,tzinfo=IST)
        event=dict(id='x',symbol='NIFTY',kind='INDICATOR UP',key='RSI50',observed_at=start.replace(second=0).isoformat(),
                   created_at=start.replace(second=12).isoformat(),market_view={'direction':'DOWN','phase':'WAIT','confidence':'LOW'})
        spots=[dict(symbol='NIFTY',time=(start+timedelta(minutes=i)).isoformat(),spot=100+i) for i in range(65)]
        return dict(events=[event],spots=spots)
    def test_first_after_creation_fixed_horizon_and_conflict(self):
        summary,rows=run(self.data());r=rows[0]
        self.assertTrue(r['conflict']);self.assertEqual(r['reference_price'],100)
        self.assertAlmostEqual(r['return_15'],15)
        self.assertEqual(summary['nonoverlap15']['measured'],1)
    def test_gap_and_missing_start_never_filled(self):
        data=self.data();data['spots']=data['spots'][2:]
        self.assertEqual(run(data)[1][0]['status_15'],'missing_start')
        data=self.data();del data['spots'][3:6]
        self.assertEqual(run(data)[1][0]['status_15'],'sampling_gap')
    def test_commentary_not_scored_as_direction(self):
        data=self.data();data['events'][0]['kind']='MARKET VIEW'
        self.assertEqual(run(data)[1][0]['status_15'],'non_directional_or_unclassified')

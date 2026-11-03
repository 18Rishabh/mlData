import json,unittest
from pathlib import Path
from run_experiment import run

class ExperimentTests(unittest.TestCase):
    def document(self):
        return json.loads(Path(__file__).with_name('replay.synthetic.json').read_text())

    def test_partial_exits_become_one_trade(self):
        result=run(self.document())
        self.assertEqual(result['closed_trades'],1)
        self.assertEqual(result['net_pnl'],'226.0')
        self.assertIsNone(result['replay']['open_position'])
        self.assertEqual(result['replay']['cash'],'10226.0')

    def test_open_position_not_reported_as_closed(self):
        doc=self.document();doc['events']=doc['events'][:2]
        result=run(doc)
        self.assertEqual(result['closed_trades'],0)
        self.assertEqual(result['replay']['open_position']['quantity'],10)

    def test_future_evidence_rejected(self):
        doc=self.document();doc['events'][0]['evidence_available_at']='2026-09-22T05:00:00+00:00'
        with self.assertRaises(ValueError):run(doc)

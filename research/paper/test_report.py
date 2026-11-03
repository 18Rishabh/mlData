import unittest
from copy import deepcopy
from report import summarize


class ReportTests(unittest.TestCase):
    def document(self):
        config=dict(mode='PAPER',data_kind='SYNTHETIC',capital='1000',strategy_version='fixture-v1',entry_rule='fixture only',exit_rule='fixture only',contract_rule='synthetic',cost_assumption='supplied round-trip costs')
        trades=[dict(id=str(i),entry_at=f'2026-09-22T0{i}:00:00+00:00',exit_at=f'2026-09-22T0{i}:30:00+00:00',quantity=10,side='LONG',entry_price='10',exit_price=str(price),total_costs='2') for i,price in enumerate([12,9,8])]
        return dict(experiment=config,closed_trades=trades)

    def test_net_costs_drawdown_and_order(self):
        doc=self.document();doc['closed_trades'].reverse()
        result=summarize(doc)
        self.assertEqual(result['net_pnl'],'-16')
        self.assertEqual(result['max_closed_trade_drawdown'],'34')
        self.assertEqual(result['max_consecutive_losses'],2)
        self.assertEqual(result['wins'],1)

    def test_empty_is_not_zero_win_rate(self):
        doc=self.document();doc['closed_trades']=[]
        self.assertIsNone(summarize(doc)['win_rate_pct'])

    def test_reject_invalid_or_ambiguous_input(self):
        original=self.document()
        for mutation in (lambda d:d['experiment'].update(mode='LIVE'),lambda d:d['experiment'].pop('entry_rule'),lambda d:d['closed_trades'].append(deepcopy(d['closed_trades'][0])),lambda d:d['closed_trades'][1].update(entry_at='2026-09-22T00:15:00+00:00'),lambda d:d['closed_trades'][0].update(total_costs='NaN')):
            doc=deepcopy(original);mutation(doc)
            with self.assertRaises(ValueError):summarize(doc)

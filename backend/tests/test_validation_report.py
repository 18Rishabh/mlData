import unittest
from datetime import date, timedelta

from app.services.validation_report import build_validation_report


def days(n=60, start=date(2025, 10, 1)):
    return [start + timedelta(days=i) for i in range(n)]


def trade(day, net):
    return {"status": "CLOSED", "net": net, "entry_time": f"{day.isoformat()}T09:25:00+05:30"}


class ValidationReportTests(unittest.TestCase):
    def test_holdout_is_separate_and_labelled_report_only(self):
        d = days(60)
        trades = [trade(d[i], 100.0) for i in range(0, 60, 3)]
        out = build_validation_report(trades, d)
        self.assertEqual(out["holdout"]["status"], "REPORT_ONLY")
        self.assertEqual(out["holdout"]["start"], d[-12].isoformat())   # last 20% = 12 days
        holdout_trades = [t for t in trades if t["entry_time"][:10] >= d[-12].isoformat()]
        self.assertEqual(out["holdout"]["trades"], len(holdout_trades))

    def test_fold_windows_exclude_holdout_trades(self):
        d = days(60)
        trades = [trade(d[i], 50.0) for i in range(60)]
        out = build_validation_report(trades, d)
        holdout_start = d[-12]
        for fold in out["folds"]:
            self.assertLess(date.fromisoformat(fold["test_end"]), holdout_start)

    def test_thin_windows_are_flagged_insufficient_not_zero(self):
        d = days(60)
        out = build_validation_report([trade(d[0], 10.0)], d, min_obs=20)
        for fold in out["folds"]:
            self.assertEqual(fold["test_window"]["status"], "INSUFFICIENT")

    def test_regimes_report_days_and_net(self):
        d = days(60, start=date(2026, 3, 15))  # spans the 1 Apr 2026 cut
        trades = [trade(d[i], 20.0) for i in range(60) if i % 2 == 0]
        out = build_validation_report(trades, d, min_obs=5)
        self.assertGreater(out["regimes"]["FROM_APR_2026"]["days"], 0)
        self.assertIsNotNone(out["regimes"]["FROM_APR_2026"]["net_pnl"])
        self.assertIsNone(out["regimes"]["NOV_2024_TO_AUG_2025"]["net_pnl"])  # no days in that regime

    def test_deflated_sharpe_needs_variance_of_trials(self):
        d = days(60)
        trades = [trade(d[i], 20.0 + (i % 5)) for i in range(60)]
        without = build_validation_report(trades, d, n_trials=10, trial_sr_variance=None)
        self.assertIsNone(without["deflated_sharpe"])
        self.assertIn("variance", without["deflated_sharpe_note"])
        withv = build_validation_report(trades, d, n_trials=10, trial_sr_variance=0.01)
        self.assertIsNotNone(withv["deflated_sharpe"]["dsr"])

    def test_invalid_inputs_return_none(self):
        self.assertIsNone(build_validation_report([], []))
        self.assertIsNone(build_validation_report([], days(3)))


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import date, timedelta

from app.services.validation_splits import holdout_split, regime_counts, regime_of, walk_forward_folds


def consecutive_days(n, start=date(2025, 1, 1)):
    return [start + timedelta(days=i) for i in range(n)]


class HoldoutTests(unittest.TestCase):
    def test_holdout_is_last_fraction_and_disjoint(self):
        days = consecutive_days(100)
        dev, holdout = holdout_split(days, 0.2)
        self.assertEqual(len(holdout), 20)
        self.assertEqual(len(dev), 80)
        self.assertLess(max(dev), min(holdout))

    def test_invalid_holdout_fraction_or_days_return_none(self):
        self.assertIsNone(holdout_split(consecutive_days(10), 0))
        self.assertIsNone(holdout_split(consecutive_days(10), 0.9))
        self.assertIsNone(holdout_split([], 0.2))
        self.assertIsNone(holdout_split(["2025-01-01"], 0.2))


class WalkForwardTests(unittest.TestCase):
    def test_first_fold_has_no_training_and_is_marked(self):
        out = walk_forward_folds(consecutive_days(100), n_folds=4, purge_days=5, embargo_days=5)
        self.assertEqual(out["folds"][0]["status"], "NO_TRAIN")
        self.assertIsNone(out["folds"][0]["train_end"])

    def test_training_stays_clear_of_purge_zone(self):
        out = walk_forward_folds(consecutive_days(100), n_folds=4, purge_days=5, embargo_days=5)
        for fold in out["folds"][1:]:
            self.assertEqual(fold["status"], "OK")
            test_start = date.fromisoformat(fold["test_start"])
            train_end = date.fromisoformat(fold["train_end"])
            self.assertLess(train_end, test_start - timedelta(days=5))

    def test_training_is_only_before_each_test_block(self):
        out = walk_forward_folds(consecutive_days(100), n_folds=4, purge_days=0, embargo_days=0)
        for fold in out["folds"]:
            if fold["status"] == "OK":
                self.assertLess(date.fromisoformat(fold["train_end"]), date.fromisoformat(fold["test_start"]))

    def test_holdout_is_excluded_from_every_fold(self):
        days = consecutive_days(100)
        out = walk_forward_folds(days, n_folds=4)
        holdout_start = date.fromisoformat(out["holdout_start"])
        for fold in out["folds"]:
            self.assertLess(date.fromisoformat(fold["test_end"]), holdout_start)

    def test_too_few_days_or_bad_settings_return_none(self):
        self.assertIsNone(walk_forward_folds(consecutive_days(5), n_folds=4))
        self.assertIsNone(walk_forward_folds(consecutive_days(100), n_folds=1))
        self.assertIsNone(walk_forward_folds(consecutive_days(100), purge_days=-1))


class RegimeTests(unittest.TestCase):
    def test_regime_boundaries(self):
        self.assertEqual(regime_of(date(2024, 11, 19)), "BEFORE_NOV_2024_CUT")
        self.assertEqual(regime_of(date(2024, 11, 20)), "NOV_2024_TO_AUG_2025")
        self.assertEqual(regime_of(date(2025, 8, 31)), "NOV_2024_TO_AUG_2025")
        self.assertEqual(regime_of(date(2025, 9, 1)), "SEP_2025_TO_MAR_2026")
        self.assertEqual(regime_of(date(2026, 3, 31)), "SEP_2025_TO_MAR_2026")
        self.assertEqual(regime_of(date(2026, 4, 1)), "FROM_APR_2026")

    def test_thin_regime_is_flagged_not_reported(self):
        days = consecutive_days(25, start=date(2026, 4, 1))
        out = regime_counts(days, min_obs=20)
        self.assertEqual(out["FROM_APR_2026"]["days"], 25)
        self.assertEqual(out["FROM_APR_2026"]["status"], "OK")
        self.assertEqual(out["SEP_2025_TO_MAR_2026"]["status"], "INSUFFICIENT")
        self.assertEqual(out["SEP_2025_TO_MAR_2026"]["days"], 0)

    def test_invalid_input_returns_none(self):
        self.assertIsNone(regime_of("2026-04-01"))
        self.assertIsNone(regime_counts(["2026-04-01"]))
        self.assertIsNone(regime_counts([], min_obs=5))


if __name__ == "__main__":
    unittest.main()

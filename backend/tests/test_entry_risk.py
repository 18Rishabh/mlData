import unittest
from datetime import datetime, timedelta, timezone

from app.services.entry_risk import HOLDING_MINUTES, entry_risk

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 11, 11, 11, 0, tzinfo=IST)
ATM = dict(side="CE", strike=25000.0, bid=119.5, ask=120.5, iv=13.0, delta=0.52)


class EntryRiskTests(unittest.TestCase):
    def test_realistic_nifty_atm_has_finite_inputs_and_verdict(self):
        r = entry_risk("NIFTY", "CE", ATM, 25010.0, 18.0, "2026-11-17", NOW)
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["inputs"]["lot_size"], 65)
        self.assertEqual(r["inputs"]["holding_minutes"], HOLDING_MINUTES)
        self.assertAlmostEqual(r["inputs"]["premium"], 120.0)
        # Black-76 theta for a 6-day ATM NIFTY option is tens of rupees per day; per session hour a few rupees.
        self.assertGreater(r["inputs"]["theta_per_hour"], 1)
        self.assertLess(r["inputs"]["theta_per_hour"], 20)
        self.assertGreater(r["typical_move_points"], r["required_move_points"])
        self.assertTrue(r["passed"])

    def test_wide_spread_is_caution_and_very_wide_blocks(self):
        # Typical 30-min move comes from IV (about 58 points here); ATR is the fallback only.
        r = entry_risk("NIFTY", "CE", dict(ATM, bid=100.0, ask=140.0), 25010.0, 2.0, "2026-11-17", NOW)
        self.assertTrue(r["verdict"].startswith("CAUTION"))
        self.assertTrue(r["passed"] and r["caution"])
        r = entry_risk("NIFTY", "CE", dict(ATM, bid=80.0, ask=160.0), 25010.0, 2.0, "2026-11-17", NOW)
        self.assertTrue(r["verdict"].startswith("NO TRADE"))
        self.assertFalse(r["passed"])

    def test_expiry_after_close_or_missing_quote_fails_closed(self):
        late = datetime(2026, 11, 17, 15, 45, tzinfo=IST)
        r = entry_risk("NIFTY", "CE", ATM, 25010.0, 18.0, "2026-11-17", late)
        self.assertEqual(r["status"], "INSUFFICIENT DATA")
        self.assertFalse(r["passed"])
        r = entry_risk("NIFTY", "PE", dict(ATM, side="PE", delta=-0.48, bid=None), 25010.0, 18.0, "2026-11-17", NOW)
        self.assertIn("option premium", r["missing"])
        self.assertFalse(r["passed"])
        self.assertFalse(entry_risk("NIFTY", "CE", None, 25010.0, 18.0, "2026-11-17", NOW)["passed"])

    def test_sensex_uses_bse_charges_and_its_lot(self):
        r = entry_risk("SENSEX", "CE", dict(ATM, strike=82000.0), 82010.0, 60.0, "2026-11-19", NOW)
        self.assertEqual(r["inputs"]["lot_size"], 20)
        self.assertIsNotNone(r["inputs"]["cost_per_unit"])


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import datetime
from types import SimpleNamespace

from app.services.black76 import price
from app.services.chain_gex import gex_profile
from app.services.chain_greeks import IST, chain_greeks, years_to_expiry


NOW = datetime(2026, 11, 9, 10, 0, tzinfo=IST)
EXPIRY = "2026-11-12"
SPOT = 22500.0
RATE = 0.065
STRIKES = [22000 + 100 * i for i in range(11)]


def chain(vol=0.15, ce_oi=1000, pe_oi=1000, spread=0.01):
    t = years_to_expiry(EXPIRY, NOW)
    rows = []
    for k in STRIKES:
        c = price(SPOT, k, t, RATE, vol, "CE")
        p = price(SPOT, k, t, RATE, vol, "PE")
        rows.append({"strike": float(k), "ce_bid": c - spread, "ce_ask": c + spread,
                     "pe_bid": p - spread, "pe_ask": p + spread,
                     "ce_oi": ce_oi, "pe_oi": pe_oi})
    return {"spot": SPOT, "expiry": EXPIRY, "rows": rows}


class GexTests(unittest.TestCase):
    def test_single_leg_matches_gamma_times_oi_formula(self):
        c = chain(ce_oi=500, pe_oi=300)
        out = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="calls_positive")
        base = chain_greeks(c, NOW, rate=RATE)
        row = base["rows"][5]
        expected_ce = row["ce"]["gamma"] * 500 * 75 * SPOT * SPOT * 0.01
        got = next(r for r in out["rows"] if r["strike"] == row["strike"])["ce_gex"]
        self.assertAlmostEqual(got, expected_ce, delta=0.05)

    def test_sign_models_are_exact_negations_with_equal_oi(self):
        c = chain(ce_oi=1000, pe_oi=1000)
        pos = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="calls_positive")
        neg = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="calls_negative")
        self.assertAlmostEqual(pos["total_gex"], -neg["total_gex"], delta=0.05)

    def test_writers_short_both_makes_every_leg_negative(self):
        c = chain(ce_oi=1000, pe_oi=1000)
        pos = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="calls_positive")
        both = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="writers_short_both")
        self.assertEqual(both["status"], pos["status"])
        self.assertEqual(both["legs_missing"], 0)
        for row in both["rows"]:
            self.assertLessEqual(row["ce_gex"], 0)
            self.assertLessEqual(row["pe_gex"], 0)
        # Same magnitudes as the calls-positive model, every leg flipped to negative.
        magnitude = sum(r["ce_gex"] for r in pos["rows"]) - sum(r["pe_gex"] for r in pos["rows"])
        self.assertAlmostEqual(both["total_gex"], -magnitude, delta=0.05)

    def test_default_sign_model_is_writers_short_both(self):
        c = chain(ce_oi=1000, pe_oi=1000)
        default = gex_profile(c, NOW, rate=RATE, multiplier=75)
        both = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="writers_short_both")
        self.assertAlmostEqual(default["total_gex"], both["total_gex"], delta=1e-9)

    def test_missing_multiplier_is_null_not_zero(self):
        out = gex_profile(chain(), NOW, rate=RATE, multiplier=None)
        self.assertEqual(out["reason"], "NO_MULTIPLIER")
        self.assertIsNone(out["total_gex"])
        self.assertEqual(out["status"], "UNAVAILABLE")

    def test_missing_oi_on_one_leg_is_partial_not_zero(self):
        c = chain()
        c["rows"][4]["ce_oi"] = None
        out = gex_profile(c, NOW, rate=RATE, multiplier=75)
        self.assertEqual(out["status"], "PARTIAL")
        self.assertEqual(out["legs_missing"], 1)
        row = next(r for r in out["rows"] if r["strike"] == c["rows"][4]["strike"])
        self.assertIsNone(row["ce_gex"])
        self.assertIsNone(row["net_gex"])
        self.assertIsNotNone(row["pe_gex"])
        self.assertIsNotNone(out["total_gex"])

    def test_all_oi_missing_reports_no_legs(self):
        c = chain()
        for r in c["rows"]:
            r["ce_oi"] = None
            r["pe_oi"] = None
        out = gex_profile(c, NOW, rate=RATE, multiplier=75)
        self.assertEqual(out["reason"], "NO_GEX_LEGS")
        self.assertIsNone(out["total_gex"])

    def test_zero_gamma_flip_found_when_oi_sign_changes_across_spot(self):
        c = chain()
        for r in c["rows"]:
            hi = r["strike"] >= SPOT
            r["ce_oi"] = 3000 if hi else 300
            r["pe_oi"] = 300 if hi else 3000
        out = gex_profile(c, NOW, rate=RATE, multiplier=75, sign_model="calls_positive")
        self.assertIsNotNone(out["zero_gamma_flip"])
        self.assertAlmostEqual(out["zero_gamma_flip"], 22430.31, delta=1.0)

    def test_equal_oi_has_zero_total_and_flip_at_spot(self):
        out = gex_profile(chain(ce_oi=1000, pe_oi=1000), NOW, rate=RATE, multiplier=75,
                          sign_model="calls_positive")
        self.assertAlmostEqual(out["total_gex"], 0.0, delta=0.01)
        self.assertAlmostEqual(out["zero_gamma_flip"], SPOT, delta=0.01)

    def test_one_sided_oi_has_no_flip_inside_sweep(self):
        out = gex_profile(chain(ce_oi=1000, pe_oi=3000), NOW, rate=RATE, multiplier=75)
        self.assertIsNone(out["zero_gamma_flip"])

    def test_unknown_sign_model_raises(self):
        with self.assertRaises(ValueError):
            gex_profile(chain(), NOW, rate=RATE, multiplier=75, sign_model="bogus")


class GexRouteTests(unittest.TestCase):
    def setUp(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.chain_greek_routes import router

        snapshot = chain()

        class FakeProvider:
            def supported_symbols(self):
                return ["NIFTY"]

            async def option_chain(self, symbol, expiry=None):
                return SimpleNamespace(
                    spot=snapshot["spot"], expiry=snapshot["expiry"],
                    rows=[SimpleNamespace(**r) for r in snapshot["rows"]],
                )

        app = FastAPI()
        app.include_router(router)
        app.state.dashboard = SimpleNamespace(provider=FakeProvider())
        self.client = TestClient(app)

    def test_writers_short_both_is_accepted_by_route(self):
        response = self.client.get("/api/v1/options/gex",
                                   params={"symbol": "NIFTY", "sign_model": "writers_short_both"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sign_model"], "writers_short_both")

    def test_no_multiplier_returns_200_with_reason(self):
        response = self.client.get("/api/v1/options/gex", params={"symbol": "NIFTY"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reason"], "NO_MULTIPLIER")

    def test_bad_sign_model_is_rejected(self):
        response = self.client.get("/api/v1/options/gex",
                                   params={"symbol": "NIFTY", "multiplier": 75, "sign_model": "x"})
        self.assertEqual(response.status_code, 422)

    def test_with_multiplier_returns_profile(self):
        from unittest import mock
        with mock.patch("app.api.chain_greek_routes.datetime") as dt:
            dt.now.return_value = NOW
            response = self.client.get("/api/v1/options/gex",
                                       params={"symbol": "NIFTY", "multiplier": 75,
                                               "sign_model": "calls_positive"})
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status"], "READY")
        self.assertIsNotNone(body["total_gex"])
        self.assertIsNotNone(body["zero_gamma_flip"])

    def test_default_sign_model_has_no_flip(self):
        from unittest import mock
        with mock.patch("app.api.chain_greek_routes.datetime") as dt:
            dt.now.return_value = NOW
            response = self.client.get("/api/v1/options/gex",
                                       params={"symbol": "NIFTY", "multiplier": 75})
        body = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["sign_model"], "writers_short_both")
        self.assertLess(body["total_gex"], 0)
        self.assertIsNone(body["zero_gamma_flip"])


if __name__ == "__main__":
    unittest.main()

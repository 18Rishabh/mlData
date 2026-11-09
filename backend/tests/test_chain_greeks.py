import unittest
from datetime import datetime, timedelta

from app.services.black76 import price
from app.services.chain_greeks import IST, chain_greeks, years_to_expiry


NOW = datetime(2026, 11, 9, 10, 0, tzinfo=IST)
EXPIRY = "2026-11-12"
SPOT = 22500.0
RATE = 0.065


def synthetic_chain(vol=0.15, spread=0.5, strikes=None, forward=SPOT):
    """Build a chain whose bid/ask mids are exact Black-76 prices at a known vol."""
    t = years_to_expiry(EXPIRY, NOW)
    rows = []
    for k in strikes or [22000 + 100 * i for i in range(11)]:
        c = price(forward, k, t, RATE, vol, "CE")
        p = price(forward, k, t, RATE, vol, "PE")
        rows.append({"strike": float(k), "ce_bid": c - spread, "ce_ask": c + spread,
                     "pe_bid": p - spread, "pe_ask": p + spread})
    return {"spot": SPOT, "expiry": EXPIRY, "rows": rows}


class ChainGreeksTests(unittest.TestCase):
    def test_recovers_known_vol_and_forward(self):
        out = chain_greeks(synthetic_chain(vol=0.15, spread=0.01), NOW, rate=RATE)
        self.assertEqual(out["status"], "READY")
        self.assertIsNotNone(out["forward"])
        self.assertAlmostEqual(out["forward"], SPOT, delta=1.0)
        atm = next(r for r in out["rows"] if r["strike"] == 22500.0)
        self.assertAlmostEqual(atm["ce"]["iv_pct"], 15.0, delta=0.05)
        self.assertAlmostEqual(atm["pe"]["iv_pct"], 15.0, delta=0.05)
        self.assertIsNone(atm["ce"]["reason"])

    def test_greek_units_are_per_vol_point_and_per_day(self):
        out = chain_greeks(synthetic_chain(vol=0.15, spread=0.01), NOW, rate=RATE)
        atm = next(r for r in out["rows"] if r["strike"] == 22500.0)
        self.assertGreater(atm["ce"]["delta"], 0.4)
        self.assertLess(atm["ce"]["delta"], 0.6)
        self.assertLess(atm["ce"]["theta_per_day"], 0)
        self.assertGreater(atm["ce"]["vega_per_vol_point"], 0)

    def test_missing_quote_is_null_not_zero(self):
        chain = synthetic_chain(spread=0.01)
        chain["rows"][5]["ce_bid"] = None
        out = chain_greeks(chain, NOW, rate=RATE)
        row = next(r for r in out["rows"] if r["strike"] == chain["rows"][5]["strike"])
        self.assertIsNone(row["ce"]["iv_pct"])
        self.assertIsNone(row["ce"]["delta"])
        self.assertEqual(row["ce"]["reason"], "NO_QUOTE")
        self.assertIsNotNone(row["pe"]["iv_pct"])

    def test_crossed_or_zero_quote_is_not_used(self):
        chain = synthetic_chain(spread=0.01)
        chain["rows"][5]["ce_bid"] = 100.0
        chain["rows"][5]["ce_ask"] = 90.0  # crossed
        out = chain_greeks(chain, NOW, rate=RATE)
        row = next(r for r in out["rows"] if r["strike"] == chain["rows"][5]["strike"])
        self.assertEqual(row["ce"]["reason"], "NO_QUOTE")

    def test_too_few_parity_strikes_gives_no_forward(self):
        chain = synthetic_chain(spread=0.01, strikes=[22500])
        out = chain_greeks(chain, NOW, rate=RATE)
        self.assertIsNone(out["forward"])
        self.assertEqual(out["reason"], "NO_FORWARD")
        self.assertEqual(out["status"], "UNAVAILABLE")
        self.assertTrue(all(r["ce"]["iv_pct"] is None for r in out["rows"]))

    def test_expired_or_after_close_is_unavailable(self):
        out = chain_greeks(synthetic_chain(), NOW + timedelta(days=5), rate=RATE)
        self.assertEqual(out["reason"], "EXPIRED")
        self.assertEqual(out["status"], "UNAVAILABLE")

    def test_bad_inputs_return_reasons(self):
        self.assertEqual(chain_greeks({"spot": None, "expiry": EXPIRY, "rows": []}, NOW)["reason"], "NO_SPOT")
        self.assertEqual(chain_greeks({"spot": SPOT, "expiry": "not-a-date", "rows": []}, NOW)["reason"], "BAD_EXPIRY")

    def test_rate_is_echoed_as_assumption(self):
        out = chain_greeks(synthetic_chain(spread=0.01), NOW, rate=0.07)
        self.assertEqual(out["rate_assumed"], 0.07)



class ChainGreekRouteTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.chain_greek_routes import router

        chain = synthetic_chain(spread=0.01)

        class FakeProvider:
            def supported_symbols(self):
                return ["NIFTY"]

            async def option_chain(self, symbol, expiry=None):
                return SimpleNamespace(
                    spot=chain["spot"], expiry=chain["expiry"],
                    rows=[SimpleNamespace(strike=r["strike"], ce_bid=r["ce_bid"], ce_ask=r["ce_ask"],
                                          pe_bid=r["pe_bid"], pe_ask=r["pe_ask"]) for r in chain["rows"]],
                )

        app = FastAPI()
        app.include_router(router)
        app.state.dashboard = SimpleNamespace(provider=FakeProvider())
        self.client = TestClient(app)

    def test_unknown_symbol_is_404(self):
        response = self.client.get("/api/v1/options/greeks", params={"symbol": "SENSEX"})
        self.assertEqual(response.status_code, 404)

    def test_known_symbol_returns_read_only_analytics(self):
        from unittest import mock
        with mock.patch("app.api.chain_greek_routes.datetime") as dt:
            dt.now.return_value = NOW
            response = self.client.get("/api/v1/options/greeks", params={"symbol": "nifty", "rate": 0.065})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "READY")
        self.assertEqual(body["rate_assumed"], 0.065)
        self.assertIsNotNone(body["forward"])
        self.assertGreater(len(body["rows"]), 0)

    def test_rate_out_of_range_is_rejected(self):
        response = self.client.get("/api/v1/options/greeks", params={"symbol": "NIFTY", "rate": 9})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()

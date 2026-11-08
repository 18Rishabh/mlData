import unittest
from math import exp, isnan, nan, inf

from app.services.black76 import price, greeks, implied_vol, intrinsic


class Black76Tests(unittest.TestCase):
    def test_atm_call_known_value_zero_rate(self):
        # F=K=100, T=1, sigma=0.2, r=0: C = 100*(N(0.1)-N(-0.1)) = 7.96554...
        self.assertAlmostEqual(price(100, 100, 1.0, 0.0, 0.2, 'CE'), 7.965567, places=5)

    def test_put_call_parity(self):
        F, K, T, r, s = 22500.0, 22300.0, 0.05, 0.065, 0.14
        c = price(F, K, T, r, s, 'CE')
        p = price(F, K, T, r, s, 'PE')
        self.assertAlmostEqual(c - p, exp(-r * T) * (F - K), places=6)

    def test_intrinsic_bounds_price(self):
        F, K, T, r = 22500.0, 22000.0, 0.02, 0.07
        c = price(F, K, T, r, 0.1, 'CE')
        self.assertGreaterEqual(c, intrinsic(F, K, 'CE', r, T))

    def test_greeks_match_finite_differences(self):
        F, K, T, r, s = 22500.0, 22600.0, 0.03, 0.068, 0.16
        for side in ('CE', 'PE'):
            g = greeks(F, K, T, r, s, side)
            h = 0.01
            dF = (price(F + h, K, T, r, s, side) - price(F - h, K, T, r, s, side)) / (2 * h)
            gF = (price(F + h, K, T, r, s, side) - 2 * g['price'] + price(F - h, K, T, r, s, side)) / (h * h)
            dS = (price(F, K, T, r, s + 1e-5, side) - price(F, K, T, r, s - 1e-5, side)) / (2e-5)
            # calendar theta: moving time forward by h shrinks T by h
            hT = 1e-5
            theta = (price(F, K, T - hT, r, s, side) - price(F, K, T + hT, r, s, side)) / (2 * hT)
            self.assertAlmostEqual(g['delta'], dF, places=3, msg=side)
            self.assertAlmostEqual(g['gamma'], gF, places=5, msg=side)
            self.assertAlmostEqual(g['vega'], dS, places=2, msg=side)
            self.assertAlmostEqual(g['theta'], theta, places=2, msg=side)

    def test_call_delta_bounds_and_put_delta_sign(self):
        g_call = greeks(100, 100, 0.5, 0.05, 0.2, 'CE')
        g_put = greeks(100, 100, 0.5, 0.05, 0.2, 'PE')
        self.assertTrue(0 < g_call['delta'] < exp(-0.05 * 0.5) + 1e-12)
        self.assertTrue(-exp(-0.05 * 0.5) - 1e-12 < g_put['delta'] < 0)
        self.assertGreater(g_call['gamma'], 0)
        self.assertGreater(g_call['vega'], 0)

    def test_implied_vol_round_trip(self):
        for side in ('CE', 'PE'):
            for K in (21800.0, 22500.0, 23200.0):
                true_vol = 0.18
                mkt = price(22500.0, K, 0.04, 0.065, true_vol, side)
                iv = implied_vol(mkt, 22500.0, K, 0.04, 0.065, side)
                self.assertIsNotNone(iv)
                self.assertAlmostEqual(iv, true_vol, places=5)

    def test_implied_vol_rejects_price_below_intrinsic(self):
        # deep ITM call priced below its discounted intrinsic has no valid IV
        self.assertIsNone(implied_vol(10.0, 22500.0, 21000.0, 0.02, 0.07, 'CE'))

    def test_implied_vol_rejects_price_above_upper_bound(self):
        self.assertIsNone(implied_vol(30000.0, 22500.0, 22500.0, 0.02, 0.07, 'CE'))

    def test_invalid_inputs_return_none_not_zero(self):
        bad_cases = [
            (0, 100, 1, 0.0, 0.2, 'CE'),
            (100, -1, 1, 0.0, 0.2, 'CE'),
            (100, 100, 0, 0.0, 0.2, 'CE'),
            (100, 100, 1, 0.0, 0, 'CE'),
            (nan, 100, 1, 0.0, 0.2, 'CE'),
            (inf, 100, 1, 0.0, 0.2, 'CE'),
            (100, 100, 1, nan, 0.2, 'CE'),
            (100, 100, 1, 0.0, 0.2, 'XX'),
            (True, 100, 1, 0.0, 0.2, 'CE'),
            ('100', 100, 1, 0.0, 0.2, 'CE'),
        ]
        for case in bad_cases:
            self.assertIsNone(price(*case), msg=str(case))
            self.assertIsNone(greeks(*case), msg=str(case))

    def test_implied_vol_invalid_market_price(self):
        self.assertIsNone(implied_vol(nan, 100, 100, 1, 0, 'CE'))
        self.assertIsNone(implied_vol(0, 100, 100, 1, 0, 'CE'))
        self.assertIsNone(implied_vol(-5, 100, 100, 1, 0, 'CE'))


if __name__ == '__main__':
    unittest.main()

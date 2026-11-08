import unittest
from datetime import date, datetime, timedelta

from app.services.backtest_engine import IST, max_drawdown, run_backtest

DAY = date(2026, 5, 4)          # NIFTY lot 65 in force (from 6 Jan 2026)
EXPIRY = "2026-05-07"
STRIKES = [22000 + 100 * i for i in range(11)]


def premium(spot, strike, side):
    intrinsic = max(spot - strike, 0.0) if side == "CE" else max(strike - spot, 0.0)
    return intrinsic + 10.0


def build(spots, start=datetime(2026, 5, 4, 9, 20, tzinfo=IST), missing=None):
    """One snapshot per 5 minutes. missing: set of (bar_index, strike, side) whose quote is None."""
    missing = missing or set()
    out = []
    for i, spot in enumerate(spots):
        rows = []
        for k in STRIKES:
            row = {"strike": float(k)}
            for side in ("ce", "pe"):
                p = premium(spot, k, side.upper())
                bid, ask = p - 0.5, p + 0.5
                if (i, k, side.upper()) in missing:
                    bid = ask = None
                row[side + "_bid"], row[side + "_ask"] = bid, ask
            rows.append(row)
        out.append({"time": start + timedelta(minutes=5 * i), "spot": float(spot),
                    "expiries": [EXPIRY], "rows": rows})
    return out


def always(decision):
    return lambda history: decision if len(history) == 1 else None


class EngineTests(unittest.TestCase):
    def test_entry_fills_next_bar_at_ask_and_exit_after_bars_at_bid(self):
        snaps = build([22500] * 8)
        out = run_backtest(snaps, always("CE"), "NIFTY", lots=1, exit_after_bars=2)
        self.assertEqual(out["status"], "OK")
        t = out["trades"][0]
        self.assertEqual(t["status"], "CLOSED")
        self.assertEqual(t["entry_time"], snaps[1]["time"].astimezone(IST).isoformat())
        self.assertEqual(t["exit_time"], snaps[3]["time"].astimezone(IST).isoformat())
        self.assertEqual(t["strike"], 22500.0)
        self.assertAlmostEqual(t["entry_fill"], 10.5, places=2)   # ask 10.0 + 0.5, tick-rounded up
        self.assertAlmostEqual(t["exit_fill"], 9.5, places=2)     # bid 10.0 - 0.5, tick-rounded down
        self.assertEqual(t["qty"], 65)
        self.assertAlmostEqual(t["gross"], (9.5 - 10.5) * 65, places=2)

    def test_net_is_gross_less_costs_and_costs_are_positive(self):
        out = run_backtest(build([22500] * 8), always("CE"), "NIFTY", exit_after_bars=2)
        t = out["trades"][0]
        self.assertGreater(t["costs"], 0)
        self.assertAlmostEqual(t["net"], round(t["gross"] - t["costs"], 2), places=2)

    def test_signal_sees_only_bars_up_to_current(self):
        snaps = build([22500] * 10)
        seen = []

        def signal(history):
            seen.append(history)
            return None

        run_backtest(snaps, signal, "NIFTY")
        self.assertEqual(len(seen), len(snaps))
        for n, history in enumerate(seen):
            self.assertEqual(len(history), n + 1)
            self.assertIs(history[-1], snaps[n])

    def test_forced_square_off_at_1520(self):
        spots = [22500] * 80            # 09:20 to ~15:55
        snaps = build(spots)
        out = run_backtest(snaps, always("CE"), "NIFTY", exit_after_bars=1000)
        exit_time = datetime.fromisoformat(out["trades"][0]["exit_time"])
        self.assertEqual((exit_time.hour, exit_time.minute), (15, 20))

    def test_missing_entry_quote_is_skipped_not_zero(self):
        snaps = build([22500] * 8, missing={(1, 22500.0, "CE")})
        out = run_backtest(snaps, always("CE"), "NIFTY", exit_after_bars=2)
        self.assertEqual(out["status"], "NO_TRADES")
        self.assertEqual(out["skipped"]["NO_QUOTE"], 1)

    def test_missing_exit_quote_at_square_off_is_unclosed_not_valued(self):
        spots = [22500] * 80
        missing = {(i, 22500.0, "CE") for i in range(len(spots)) if i >= 72}   # bar 72 = 15:20
        out = run_backtest(build(spots, missing=missing), always("CE"), "NIFTY", exit_after_bars=1000)
        self.assertEqual(out["unclosed"], 1)
        self.assertEqual(out["trades"], [])
        self.assertIsNone(out["summary"]["net_pnl"])

    def test_no_lot_size_before_documented_date_is_skipped(self):
        snaps = build([22500] * 8, start=datetime(2024, 11, 19, 9, 20, tzinfo=IST))
        out = run_backtest(snaps, always("CE"), "NIFTY", exit_after_bars=2)
        self.assertEqual(out["skipped"]["NO_LOT_SIZE"], 1)
        self.assertEqual(out["status"], "NO_TRADES")

    def test_summary_matches_closed_trades(self):
        spots = [22500, 22520, 22540, 22560, 22580, 22600, 22580, 22560, 22540, 22520] * 3
        snaps = build(spots)

        def every_other(history):
            return "CE" if len(history) % 2 == 1 else None

        out = run_backtest(snaps, every_other, "NIFTY", exit_after_bars=2)
        closed = [t for t in out["trades"] if t["status"] == "CLOSED"]
        self.assertEqual(out["summary"]["trades"], len(closed))
        self.assertAlmostEqual(out["summary"]["net_pnl"], round(sum(t["net"] for t in closed), 2), places=2)
        self.assertEqual(out["summary"]["wins"], sum(1 for t in closed if t["net"] > 0))

    def test_assumptions_are_reported(self):
        out = run_backtest(build([22500] * 8), always("CE"), "NIFTY", exit_after_bars=2)
        self.assertEqual(out["assumptions"]["entry_fill"], "ask (buy)")
        self.assertIn("not modelled", out["assumptions"]["exercise"])

    def test_invalid_inputs_return_none(self):
        snaps = build([22500] * 5)
        self.assertIsNone(run_backtest([], always("CE"), "NIFTY"))
        self.assertIsNone(run_backtest(list(reversed(snaps)), always("CE"), "NIFTY"))
        self.assertIsNone(run_backtest(snaps, "CE", "NIFTY"))
        self.assertIsNone(run_backtest(snaps, always("CE"), "NIFTY", lots=0))
        self.assertIsNone(run_backtest(snaps, always("CE"), "NIFTY", exit_after_bars=0))


def expiry_day_snaps(exit_spot):
    """Enter on 6 May (expiry 7 May), exit on the expiry day at exit_spot."""
    entry = build([22500] * 2, start=datetime(2026, 5, 6, 15, 0, tzinfo=IST))
    exit_ = build([exit_spot] * 3, start=datetime(2026, 5, 7, 9, 20, tzinfo=IST))
    return entry + exit_


class ExpiryCompareTests(unittest.TestCase):
    def test_default_off_reports_no_comparison(self):
        out = run_backtest(expiry_day_snaps(22800), always("CE"), "NIFTY", exit_after_bars=1)
        self.assertIsNone(out["summary"]["expiry_compare"])
        self.assertIsNone(out["trades"][0]["exercise_compare"])

    def test_comparison_on_expiry_day_is_annotation_only(self):
        snaps = expiry_day_snaps(22800)
        off = run_backtest(snaps, always("CE"), "NIFTY", exit_after_bars=1)
        on = run_backtest(snaps, always("CE"), "NIFTY", exit_after_bars=1, expiry_compare=True)
        self.assertEqual(off["trades"][0]["net"], on["trades"][0]["net"])   # P&L unchanged
        cmp = on["trades"][0]["exercise_compare"]
        self.assertIsNotNone(cmp)
        self.assertTrue(cmp["exercise_is_lower_bound"])
        self.assertEqual(on["summary"]["expiry_compare"]["compared"], 1)

    def test_square_off_beats_exercise_when_time_value_remains(self):
        # Premium is intrinsic + 10 in the fixture, so selling keeps time value that exercise loses.
        out = run_backtest(expiry_day_snaps(22800), always("CE"), "NIFTY", exit_after_bars=1,
                           expiry_compare=True)
        self.assertEqual(out["trades"][0]["exercise_compare"]["better"], "SQUARE_OFF")
        self.assertEqual(out["summary"]["expiry_compare"]["square_off_better"], 1)

    def test_trade_not_open_on_expiry_day_is_not_compared(self):
        out = run_backtest(build([22500] * 8), always("CE"), "NIFTY", exit_after_bars=2,
                           expiry_compare=True)
        self.assertIsNone(out["trades"][0]["exercise_compare"])
        self.assertEqual(out["summary"]["expiry_compare"]["compared"], 0)


class DrawdownTests(unittest.TestCase):
    def test_max_drawdown_is_largest_peak_to_trough_fall(self):
        # cumulative: 100, 50, -30, 0, -10 -> peak 100, trough -30 -> 130
        self.assertEqual(max_drawdown([100, -50, -80, 30, -10]), 130)

    def test_no_fall_means_zero_drawdown(self):
        self.assertEqual(max_drawdown([10, 20, 5]), 0)  # cumulative 10, 30, 35 never falls
        self.assertEqual(max_drawdown([10, 20]), 0)


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import datetime, timedelta

from app.services.order_flow_approx import IST, tick_rule_bars

T0 = datetime(2026, 11, 9, 9, 20, tzinfo=IST)


def tick(seconds, price, volume, bid=None, ask=None):
    return {"time": T0 + timedelta(seconds=seconds), "price": price, "volume": volume,
            "bid": bid, "ask": ask}


class TickRuleTests(unittest.TestCase):
    def test_trade_at_ask_is_buy_and_at_bid_is_sell(self):
        out = tick_rule_bars([tick(0, 100.5, 10, bid=100, ask=100.5),
                              tick(10, 100, 4, bid=100, ask=100.5)])
        bar = out["bars"][0]
        self.assertEqual(bar["buy_volume"], 10)
        self.assertEqual(bar["sell_volume"], 4)
        self.assertEqual(bar["delta"], 6)

    def test_inside_spread_uses_uptick_and_downtick(self):
        out = tick_rule_bars([tick(0, 100, 1), tick(5, 100.2, 3), tick(10, 100.1, 2)])
        bar = out["bars"][0]
        self.assertEqual(bar["buy_volume"], 3)    # 100.2 is an uptick from 100
        self.assertEqual(bar["sell_volume"], 2)   # 100.1 is a downtick from 100.2
        self.assertEqual(bar["unclassified_volume"], 1)  # first tick: nothing to compare with

    def test_unchanged_price_keeps_previous_side(self):
        out = tick_rule_bars([tick(0, 100, 1), tick(5, 100.2, 2), tick(10, 100.2, 5)])
        self.assertEqual(out["bars"][0]["buy_volume"], 2 + 5)

    def test_volume_is_conserved_between_buy_sell_and_unclassified(self):
        ticks = [tick(0, 100, 7), tick(5, 101, 3), tick(10, 100, 2)]
        out = tick_rule_bars(ticks)
        total = sum(t["volume"] for t in ticks)
        bars = out["bars"]
        self.assertEqual(sum(b["buy_volume"] + b["sell_volume"] + b["unclassified_volume"] for b in bars), total)

    def test_bars_split_by_minute(self):
        out = tick_rule_bars([tick(0, 100, 1, bid=99, ask=100), tick(65, 100, 1, bid=99, ask=100)],
                             bar_minutes=1)
        self.assertEqual(len(out["bars"]), 2)

    def test_missing_volume_is_excluded_not_zero(self):
        out = tick_rule_bars([tick(0, 100, None, bid=99, ask=100), tick(5, 100, 4, bid=99, ask=100)])
        self.assertEqual(out["excluded"]["NO_VOLUME"], 1)
        self.assertEqual(out["classified_volume"], 4)

    def test_label_is_always_approximate(self):
        out = tick_rule_bars([tick(0, 100, 1, bid=99, ask=100)])
        self.assertEqual(out["label"], "APPROXIMATE")

    def test_invalid_inputs_return_none(self):
        self.assertIsNone(tick_rule_bars([]))
        self.assertIsNone(tick_rule_bars([tick(0, 100, 1)], bar_minutes=0))
        self.assertIsNone(tick_rule_bars([{"time": T0.replace(tzinfo=None), "price": 100, "volume": 1}]))


if __name__ == "__main__":
    unittest.main()

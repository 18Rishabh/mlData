import unittest

from app.services.volume_profile import volume_profile


def candle(low, high, volume):
    return {"low": low, "high": high, "close": high, "volume": volume}


class VolumeProfileTests(unittest.TestCase):
    def test_poc_is_bin_with_most_volume(self):
        candles = [candle(100, 101, 10), candle(100.5, 100.6, 500), candle(101, 102, 10)]
        out = volume_profile(candles, bins=10)
        self.assertLess(abs(out["poc"] - 100.5), 0.2)

    def test_value_area_holds_about_70_percent(self):
        candles = [candle(100 + i, 101 + i, v) for i, v in enumerate([5, 10, 40, 90, 40, 10, 5])]
        out = volume_profile(candles, bins=14)
        self.assertGreaterEqual(out["value_area_share"], 0.70)
        self.assertLessEqual(out["value_area_low"], out["poc"])
        self.assertGreaterEqual(out["value_area_high"], out["poc"])

    def test_candles_without_volume_are_excluded_not_zero(self):
        candles = [candle(100, 101, 50), candle(100, 101, None), candle(100, 101, 0)]
        out = volume_profile(candles, bins=5)
        self.assertEqual(out["candles_used"], 1)
        self.assertEqual(out["excluded"]["NO_VOLUME"], 2)

    def test_no_usable_volume_is_none(self):
        self.assertIsNone(volume_profile([candle(100, 101, None)], bins=5))

    def test_bad_range_is_excluded_and_counted(self):
        candles = [candle(102, 101, 10), candle(100, 101, 10)]
        out = volume_profile(candles, bins=5)
        self.assertEqual(out["excluded"]["BAD_RANGE"], 1)
        self.assertEqual(out["candles_used"], 1)

    def test_total_volume_is_conserved(self):
        candles = [candle(100, 103, 30), candle(101, 102, 12)]
        out = volume_profile(candles, bins=6)
        self.assertAlmostEqual(out["total_volume"], 42.0, places=2)

    def test_invalid_inputs_return_none(self):
        self.assertIsNone(volume_profile([], bins=10))
        self.assertIsNone(volume_profile([candle(100, 101, 5)], bins=1))
        self.assertIsNone(volume_profile([candle(100, 100, 5)], bins=10))  # zero price range


if __name__ == "__main__":
    unittest.main()

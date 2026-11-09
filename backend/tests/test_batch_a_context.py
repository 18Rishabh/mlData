import unittest
from datetime import datetime, timedelta, timezone

from app.services.decision_workspace import expiry_caution, watch_plan
from app.services.entry_risk import entry_risk
from app.services.futures_recorder import option_lots
from app.services.market_session import market_session

IST = timezone(timedelta(hours=5, minutes=30))


def at(day, hh, mm=0):
    return datetime.fromisoformat(f"{day}T{hh:02d}:{mm:02d}:00").replace(tzinfo=IST)


class MarketSessionTests(unittest.TestCase):
    def test_holiday_weekend_and_clock_states(self):
        holiday = market_session(at("2026-11-10", 11))
        self.assertEqual(holiday["state"], "HOLIDAY")
        self.assertFalse(holiday["open"])
        self.assertIn("Diwali", holiday["label"])
        self.assertEqual(market_session(at("2026-11-14", 11))["state"], "WEEKEND")
        self.assertEqual(market_session(at("2026-11-11", 8, 30))["state"], "BEFORE_OPEN")
        self.assertEqual(market_session(at("2026-11-11", 9, 5))["state"], "PRE_OPEN")
        self.assertTrue(market_session(at("2026-11-11", 9, 15))["open"])
        self.assertEqual(market_session(at("2026-11-11", 15, 30))["state"], "AFTER_CLOSE")
        self.assertEqual(market_session(at("2026-11-08", 18))["state"], "SPECIAL")  # Muhurat date is listed as special

    def test_unreviewed_year_is_flagged(self):
        s = market_session(at("2027-01-05", 11))
        self.assertTrue(s["open"])
        self.assertFalse(s["calendar_verified"])
        self.assertIn("not reviewed", s["label"])


class WatchPlanTests(unittest.TestCase):
    def test_plan_only_for_active_watch_and_keeps_numbers(self):
        watch = {"setup": {"trigger": 25010, "invalidation": 24980.5, "next_level": float("nan")},
                 "entry_risk": {"status": "OK", "required_move_points": 12.3, "typical_move_points": 58.1,
                                "verdict": "NOT BLOCKED BY RISK", "inputs": {"holding_minutes": 30}},
                 "cautions": ["Thin margin"]}
        self.assertIsNone(watch_plan("WAIT", watch))
        plan = watch_plan("CE WATCH", watch)
        self.assertEqual((plan["side"], plan["trigger"], plan["invalidation"]), ("CE", 25010, 24980.5))
        self.assertIsNone(plan["next_level"])           # non-finite stays missing, not zero
        self.assertEqual(plan["break_even"]["holding_minutes"], 30)
        self.assertEqual(plan["cautions"], ["Thin margin"])

    def test_missing_risk_leaves_break_even_empty(self):
        plan = watch_plan("PE WATCH", {"setup": {}, "entry_risk": {"status": "INSUFFICIENT DATA"}})
        self.assertIsNone(plan["break_even"])
        self.assertIsNone(plan["trigger"])

    def test_expiry_caution_only_on_expiry_day(self):
        watch = {"options": {"expiry": "2026-11-17"}}
        self.assertIsNone(expiry_caution(watch, at("2026-11-16", 11)))
        self.assertIn("Expiry day", expiry_caution(watch, at("2026-11-17", 11))["text"])
        self.assertIsNone(expiry_caution({}, at("2026-11-17", 11)))


class ContractLotTests(unittest.TestCase):
    def test_option_lots_map_and_conflicts(self):
        records = {
            "1": {"symbol": "SENSEX", "instrument": "OPTIDX", "expiry": "2026-12-31", "lot_size": 20},
            "2": {"symbol": "SENSEX", "instrument": "OPTIDX", "expiry": "2027-01-28", "lot_size": 25},
            "3": {"symbol": "NIFTY", "instrument": "OPTIDX", "expiry": "2026-11-17", "lot_size": 65},
            "4": {"symbol": "NIFTY", "instrument": "OPTIDX", "expiry": "2026-11-17", "lot_size": 75},
            "5": {"symbol": "NIFTY", "instrument": "FUTIDX", "expiry": "2026-11-23", "lot_size": 65},
        }
        lots = option_lots(records)
        self.assertEqual(lots[("SENSEX", "2027-01-28")], 25)
        self.assertEqual(lots[("SENSEX", "2026-12-31")], 20)
        self.assertNotIn(("NIFTY", "2026-11-17"), lots)   # conflicting sizes are not guessed
        self.assertNotIn(("NIFTY", "2026-11-23"), lots)   # futures are not option lots

    def test_entry_risk_prefers_contract_lot(self):
        atm = dict(side="CE", strike=82000.0, bid=299.0, ask=301.0, iv=14.0, delta=0.5)
        now = at("2026-11-11", 11)
        from_master = entry_risk("SENSEX", "CE", atm, 82010.0, 60.0, "2027-01-28", now, contract_lot=25)
        self.assertEqual((from_master["inputs"]["lot_size"], from_master["inputs"]["lot_source"]), (25, "CONTRACT_MASTER"))
        fallback = entry_risk("SENSEX", "CE", atm, 82010.0, 60.0, "2026-11-12", now)
        self.assertEqual((fallback["inputs"]["lot_size"], fallback["inputs"]["lot_source"]), (20, "DATED_TABLE"))


if __name__ == "__main__":
    unittest.main()

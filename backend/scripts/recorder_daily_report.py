"""Read-only daily recorder health report for the Phase 0 acceptance log.

Prints per-index snapshot counts, distinct minutes, null bid/ask rates and feed
gaps for one IST day. It never writes to the database and prints no payloads.

Usage (from backend/):
    python -B -m scripts.recorder_daily_report
    python -B -m scripts.recorder_daily_report --day 2026-11-09 --json
"""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3

from app.core.config import settings
from app.services.market_data import IST, timestamp
from app.services.recorder_health import IST_DAY_SQL, recorder_health

GAP_SECONDS = 150  # a gap longer than ~2.5 minutes between snapshots of a 1/min cadence


def feed_gaps(db_path, day, symbol):
    """Return (gap_count, longest_gap_seconds) between consecutive snapshots for one index on one IST day."""
    with closing(sqlite3.connect(db_path, timeout=5)) as db:
        times = [timestamp(r[0]) for r in db.execute(
            f"SELECT DISTINCT received_at FROM chain_snapshots WHERE symbol = ? AND {IST_DAY_SQL} = ? ORDER BY received_at",
            (symbol, day))]
    gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
    long_gaps = [g for g in gaps if g > GAP_SECONDS]
    return len(long_gaps), round(max(gaps), 1) if gaps else None


def build_report(db_path, day=None, now=None):
    now = now or datetime.now(timezone.utc)
    health = recorder_health(db_path, now, day)
    for item in health.get("symbols", []):
        count, longest = feed_gaps(db_path, health["day"], item["symbol"])
        item["feed_gaps_over_150s"] = count
        item["longest_gap_seconds"] = longest
    return health


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=None, help="SQLite path (default: configured SNAPSHOT_DB_PATH)")
    parser.add_argument("--day", default=None, help="IST day YYYY-MM-DD (default: today IST)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = parser.parse_args()

    db_path = args.db or settings.snapshot_db_path
    report = build_report(db_path, args.day)
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(f"Recorder day {report['day']} IST: {report['status']}")
    if not report.get("symbols"):
        print("No recorded snapshots for this day.")
        return
    header = f"{'symbol':<10}{'snapshots':>10}{'minutes':>9}{'expiries':>9}{'gaps>150s':>11}{'longest_s':>11}{'null_bid_ask':>14}  status"
    print(header)
    for s in report["symbols"]:
        null = "-" if s["latest_bid_ask_null_rate"] is None else f"{s['latest_bid_ask_null_rate']:.2%}"
        print(f"{s['symbol']:<10}{s['snapshots_today']:>10}{s['distinct_minutes_today']:>9}"
              f"{s['expiries_today']:>9}{s['feed_gaps_over_150s']:>11}"
              f"{'-' if s['longest_gap_seconds'] is None else s['longest_gap_seconds']:>11}"
              f"{null:>14}  {s['status']}")
    print(report["note"])


if __name__ == "__main__":
    main()

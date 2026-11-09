"""Read-only health summary of the chain recorder (counts and freshness only, no payloads returned)."""
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import zlib

from app.services.market_data import IST, timestamp

IST_DAY_SQL = "date(received_at,'+5 hours','+30 minutes')"
FRESH_SECONDS = 180
PRICE_FIELDS = ("ce_bid", "ce_ask", "pe_bid", "pe_ask")


def _bid_ask_null_rate(payload):
    rows = payload.get("rows") or []
    total = len(rows) * len(PRICE_FIELDS)
    if total == 0:
        return None
    nulls = sum(1 for row in rows for field in PRICE_FIELDS if row.get(field) is None)
    return round(nulls / total, 4)


def _status(last_at, now_utc, has_rows_today):
    if not has_rows_today or last_at is None:
        return "no_rows_today"
    age = (now_utc - last_at).total_seconds()
    return "recording" if age <= FRESH_SECONDS else "stale"


def recorder_health(db_path, now_utc, day_ist=None):
    """Summarise recorded chains for one IST day (default: today in IST)."""
    path = Path(db_path)
    day = day_ist or now_utc.astimezone(IST).date().isoformat()
    if not path.exists():
        return {"status": "no_store", "day": day, "symbols": []}
    with closing(sqlite3.connect(path, timeout=5)) as db:
        symbols = [r[0] for r in db.execute(
            f"SELECT DISTINCT symbol FROM chain_snapshots WHERE {IST_DAY_SQL} = ? ORDER BY symbol", (day,))]
        items = []
        for symbol in symbols:
            count, first, last, minutes, expiries = db.execute(
                f"""SELECT COUNT(*), MIN(received_at), MAX(received_at),
                           COUNT(DISTINCT minute), COUNT(DISTINCT expiry)
                    FROM chain_snapshots WHERE symbol = ? AND {IST_DAY_SQL} = ?""", (symbol, day)).fetchone()
            latest = db.execute(
                "SELECT payload FROM chain_snapshots WHERE symbol = ? ORDER BY received_at DESC LIMIT 1",
                (symbol,)).fetchone()
            last_at = timestamp(last) if last else None
            items.append({
                "symbol": symbol,
                "snapshots_today": count,
                "distinct_minutes_today": minutes,
                "expiries_today": expiries,
                "first_recorded_ist": timestamp(first).astimezone(IST).isoformat() if first else None,
                "last_recorded_ist": last_at.astimezone(IST).isoformat() if last_at else None,
                "latest_age_seconds": round((now_utc - last_at).total_seconds(), 1) if last_at else None,
                "status": _status(last_at, now_utc, count > 0),
                "latest_bid_ask_null_rate": _bid_ask_null_rate(
                    json.loads(zlib.decompress(latest[0]))) if latest else None,
            })
    overall = "no_rows_today" if not items else (
        "recording" if all(i["status"] == "recording" for i in items) else "partial")
    return {"status": overall, "day": day, "fresh_within_seconds": FRESH_SECONDS, "symbols": items,
            "note": "Counts and freshness only. Null rates show missing bid/ask, not zero prices."}

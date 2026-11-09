"""Setup history: log each CE/PE WATCH and what happened 15 and 30 minutes later. Research only.

A watch is logged when the gate first shows CE WATCH or PE WATCH for an index; the same symbol and side are
not logged again within 30 minutes (covers restarts and flapping). Outcomes are taken from the first fresh
chain within 2 minutes after each horizon: index move in the signal's direction, and for the exact contract,
the per-unit result of buying at the logged ask and selling at the bid then. If no fresh observation arrives
in that window the outcome is MISSED (unknown), never zero. Not a backtest: one contract, no fills, no costs
beyond the spread, and the gate itself may change over time (rule_version is stored).
"""
import asyncio
import json
import sqlite3
import statistics
from contextlib import closing
from datetime import timedelta
from math import isfinite
from pathlib import Path

from app.services.market_data import IST, timestamp

HORIZONS = (15, 30)
WINDOW_SECONDS = 120
DEDUPE_MINUTES = 30
MIN_FOR_VERDICT = 30
RULE_VERSION = "buying-watch-11-checks"
SCHEMA = """CREATE TABLE IF NOT EXISTS watch_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, side TEXT NOT NULL, observed_at TEXT NOT NULL,
  day TEXT NOT NULL, rule_version TEXT NOT NULL, spot REAL NOT NULL, expiry TEXT, strike REAL, security_id TEXT,
  entry_ask REAL, entry_bid REAL, trigger REAL, invalidation REAL, risk_ratio REAL, risk_verdict TEXT,
  outcomes TEXT NOT NULL DEFAULT '{}')"""


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def _contract(chain, side, security_id=None, strike=None):
    """Return (row, bid, ask) for the side's contract by security id, else by strike."""
    prefix = side.lower()
    for row in chain.rows:
        sid = getattr(row, prefix + "_security_id", None)
        if (security_id and sid == security_id) or (not security_id and strike is not None and row.strike == strike):
            return row, getattr(row, prefix + "_bid", None), getattr(row, prefix + "_ask", None)
    return None, None, None


class WatchLog:
    def __init__(self, path):
        self.path = Path(path)
        self.summary_cache = {}
        self.last_observe = {}

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=3)
        db.execute(SCHEMA)
        return db

    # ---- writes -------------------------------------------------------------------------------
    def _log(self, symbol, watch, chain, now):
        side = {"CE WATCH": "CE", "PE WATCH": "PE"}.get(watch.get("signal"))
        if side is None or not _num(chain.spot):
            return False
        risk = watch.get("entry_risk") or {}
        strike = (risk.get("inputs") or {}).get("strike")
        row, bid, ask = _contract(chain, side, strike=strike) if strike is not None else (None, None, None)
        security_id = getattr(row, side.lower() + "_security_id", None) if row else None
        setup = watch.get("setup") or {}
        since = (now - timedelta(minutes=DEDUPE_MINUTES)).isoformat()
        with closing(self.connect()) as db, db:
            cur = db.execute(
                "INSERT INTO watch_events (symbol, side, observed_at, day, rule_version, spot, expiry, strike, security_id,"
                " entry_ask, entry_bid, trigger, invalidation, risk_ratio, risk_verdict)"
                " SELECT ?,?,?,?,?,?,?,?,?,?,?,?,?,?,? WHERE NOT EXISTS"
                " (SELECT 1 FROM watch_events WHERE symbol=? AND side=? AND observed_at>?)",
                (symbol, side, now.isoformat(), now.astimezone(IST).date().isoformat(), RULE_VERSION, chain.spot,
                 chain.expiry, strike, security_id, ask if _num(ask) else None, bid if _num(bid) else None,
                 setup.get("trigger"), setup.get("invalidation"), risk.get("ratio"), risk.get("verdict"),
                 symbol, side, since))
            return cur.rowcount == 1

    def _fill(self, symbol, chain, now):
        oldest = (now - timedelta(minutes=max(HORIZONS)) - timedelta(seconds=WINDOW_SECONDS + 60)).isoformat()
        filled = 0
        with closing(self.connect()) as db, db:
            rows = db.execute("SELECT id, side, observed_at, spot, security_id, strike, entry_ask, outcomes FROM watch_events"
                              " WHERE symbol=? AND observed_at>=?", (symbol, oldest)).fetchall()
            # Events older than the window that never got an outcome are closed as MISSED.
            stale = db.execute("SELECT id, observed_at, outcomes FROM watch_events WHERE symbol=? AND observed_at<?"
                               " AND NOT (outcomes LIKE '%\"15\"%' AND outcomes LIKE '%\"30\"%')",
                               (symbol, oldest)).fetchall()
            for event_id, observed_at, outcomes in stale:
                data = json.loads(outcomes)
                if all(str(h) in data for h in HORIZONS):
                    continue
                for h in HORIZONS:
                    data.setdefault(str(h), {"status": "MISSED"})
                db.execute("UPDATE watch_events SET outcomes=? WHERE id=?", (json.dumps(data), event_id))
            for event_id, side, observed_at, spot, security_id, strike, entry_ask, outcomes in rows:
                data = json.loads(outcomes)
                start = timestamp(observed_at)
                changed = False
                for h in HORIZONS:
                    if str(h) in data:
                        continue
                    late = (now - (start + timedelta(minutes=h))).total_seconds()
                    if late < 0:
                        continue
                    if late > WINDOW_SECONDS:
                        data[str(h)] = {"status": "MISSED"}
                    else:
                        sign = 1 if side == "CE" else -1
                        _, bid, ask = _contract(chain, side, security_id=security_id, strike=strike)
                        outcome = {"status": "OK", "at": now.isoformat(),
                                   "index_move_points": round(sign * (chain.spot - spot), 2) if _num(chain.spot) else None}
                        if _num(bid) and bid > 0 and _num(entry_ask) and entry_ask > 0:
                            outcome["option_bid_exit_per_unit"] = round(bid - entry_ask, 2)
                            outcome["option_bid_exit_pct"] = round(100 * (bid - entry_ask) / entry_ask, 2)
                        else:
                            outcome["option_bid_exit_per_unit"] = None
                        data[str(h)] = outcome
                    changed = True
                if changed:
                    db.execute("UPDATE watch_events SET outcomes=? WHERE id=?", (json.dumps(data), event_id))
                    filled += 1
        return filled

    async def observe(self, symbol, watch, chain, now):
        """Called on each live dashboard evaluation; throttled to once per 10 s per symbol. Never raises."""
        last = self.last_observe.get(symbol)
        if last is not None and 0 <= (now - last).total_seconds() < 10:
            return False
        self.last_observe[symbol] = now
        try:
            logged = await asyncio.to_thread(self._log, symbol, watch, chain, now)
            await asyncio.to_thread(self._fill, symbol, chain, now)
            if logged:
                self.summary_cache.pop(symbol, None)
            return logged
        except Exception:
            return False

    # ---- reads --------------------------------------------------------------------------------
    def _events(self, symbol=None, limit=None):
        query = "SELECT symbol, side, observed_at, spot, strike, entry_ask, risk_ratio, risk_verdict, rule_version, outcomes FROM watch_events"
        args = ()
        if symbol:
            query += " WHERE symbol=?"
            args = (symbol,)
        query += " ORDER BY observed_at DESC"
        if limit:
            query += f" LIMIT {int(limit)}"
        with closing(self.connect()) as db:
            rows = db.execute(query, args).fetchall()
        keys = ("symbol", "side", "observed_at", "spot", "strike", "entry_ask", "risk_ratio", "risk_verdict", "rule_version")
        return [dict(zip(keys, r[:-1]), outcomes=json.loads(r[-1])) for r in rows]

    def summarize(self, symbol=None):
        events = self._events(symbol)
        out = {"symbol": symbol or "ALL", "signals": len(events), "sides": {}}
        for side in ("CE", "PE"):
            mine = [e for e in events if e["side"] == side]
            side_out = {"signals": len(mine)}
            for h in HORIZONS:
                done = [e["outcomes"].get(str(h)) for e in mine]
                ok = [o for o in done if o and o.get("status") == "OK" and _num(o.get("index_move_points"))]
                opt = [o["option_bid_exit_per_unit"] for o in ok if _num(o.get("option_bid_exit_per_unit"))]
                pct = [o["option_bid_exit_pct"] for o in ok if _num(o.get("option_bid_exit_pct"))]
                side_out[f"{h}m"] = {
                    "measured": len(ok), "missed": sum(1 for o in done if o and o.get("status") == "MISSED"),
                    "pending": sum(1 for o in done if not o),
                    "index_right_way_share": round(sum(1 for o in ok if o["index_move_points"] > 0) / len(ok), 3) if ok else None,
                    "median_index_move_points": round(statistics.median(o["index_move_points"] for o in ok), 2) if ok else None,
                    "option_profit_share": round(sum(1 for v in opt if v > 0) / len(opt), 3) if opt else None,
                    "median_option_result_pct": round(statistics.median(pct), 2) if pct else None,
                }
            measured = side_out["30m"]["measured"]
            side_out["sample_status"] = "ENOUGH" if measured >= MIN_FOR_VERDICT else "TOO_FEW"
            out["sides"][side] = side_out
        out["note"] = ("Option result = sell at the bid after buying at the logged ask, per unit, before charges. "
                       "Missed outcomes are unknown, not zero. Too few signals: not reliable yet.")
        return out

    async def summary(self, symbol, now):
        cached = self.summary_cache.get(symbol)
        if cached and (now - cached[0]).total_seconds() < 300:
            return cached[1]
        try:
            data = await asyncio.to_thread(self.summarize, symbol)
        except Exception:
            return None
        self.summary_cache[symbol] = (now, data)
        return data

    async def recent(self, symbol=None, limit=20):
        return await asyncio.to_thread(self._events, symbol, limit)

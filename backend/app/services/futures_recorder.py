"""Per-minute index futures recorder from the existing Dhan WebSocket stream. Research data only.

Records NIFTY and BANKNIFTY futures (nearest two monthly expiries) during the regular session:
OHLC from observed last-trade prices, volume from changes in the stream's cumulative day volume,
a tick-rule buy/sell volume ESTIMATE (the feed has no trade aggressor side), last OI and a top-5 depth
summary at the minute's last packet. No REST calls. Missing data is never zero: a minute whose
volume baseline is unknown is stored with volume_complete=0.
"""
import asyncio
import math
import sqlite3
from contextlib import closing
from datetime import datetime, time as dtime
from pathlib import Path

from app.services.market_data import IST, utcnow

SYMBOLS = ("NIFTY", "BANKNIFTY")
SEGMENT = 2  # NSE_FNO in the stream's numeric segment codes
SESSION_START, SESSION_END = dtime(9, 15), dtime(15, 30)
SCHEMA = """CREATE TABLE IF NOT EXISTS futures_minutes (
  security_id TEXT NOT NULL, minute TEXT NOT NULL, day TEXT NOT NULL, symbol TEXT NOT NULL, expiry TEXT NOT NULL,
  rank INTEGER NOT NULL, open REAL, high REAL, low REAL, close REAL, volume INTEGER, volume_complete INTEGER NOT NULL,
  buy_volume_est INTEGER, sell_volume_est INTEGER, unclassified_volume INTEGER, oi INTEGER,
  best_bid REAL, best_ask REAL, bid_qty_5 INTEGER, ask_qty_5 INTEGER, packets INTEGER NOT NULL,
  PRIMARY KEY (security_id, minute))"""


def select_futures(records, today, symbols=SYMBOLS, count=2):
    """From catalog records pick the nearest `count` FUTIDX expiries on/after today per symbol.
    An expiry with more than one security ID is ambiguous and stops selection for that symbol."""
    chosen = {}
    for symbol in symbols:
        rows = [r for r in records.values() if r.get("symbol") == symbol and r.get("instrument") == "FUTIDX"
                and r.get("exchange") == "NSE" and r.get("expiry", "") >= today]
        by_expiry = {}
        for r in rows:
            by_expiry.setdefault(r["expiry"], []).append(r)
        picked = []
        for rank, expiry in enumerate(sorted(by_expiry)[:count]):
            if len(by_expiry[expiry]) != 1:
                break
            r = by_expiry[expiry][0]
            picked.append(dict(symbol=symbol, security_id=str(r["security_id"]), expiry=expiry, rank=rank,
                               lot_size=r.get("lot_size")))
        chosen[symbol] = picked
    return chosen


def option_lots(records):
    """{(symbol, expiry): lot_size} for index options; an expiry with conflicting lot sizes maps to None."""
    lots = {}
    for r in records.values():
        if r.get("instrument") != "OPTIDX" or not r.get("lot_size"):
            continue
        key = (r["symbol"], r["expiry"])
        lots[key] = r["lot_size"] if lots.get(key, r["lot_size"]) == r["lot_size"] else None
    return {k: v for k, v in lots.items() if v is not None}


def in_session(moment):
    local = moment.astimezone(IST)
    return local.weekday() < 5 and SESSION_START <= local.time().replace(tzinfo=None) < SESSION_END


class MinuteAggregator:
    """Folds stream packets into one bar per (security, minute). Not thread-safe; called from the event loop."""

    def __init__(self):
        self.contracts = {}   # security_id -> contract dict
        self.bars = {}        # (security_id, minute_epoch) -> bar
        self.last = {}        # security_id -> dict(price, cum_volume, direction)

    def set_contracts(self, contracts):
        self.contracts = {c["security_id"]: c for group in contracts.values() for c in group}
        self.last = {k: v for k, v in self.last.items() if k in self.contracts}

    def add(self, row):
        security = row.get("security_id")
        contract = self.contracts.get(security)
        if contract is None or row.get("segment") != SEGMENT:
            return False
        price, epoch = row.get("price"), row.get("trade_epoch")
        if not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 0 or not epoch:
            return False
        moment = datetime.fromtimestamp(epoch, tz=IST)
        if not in_session(moment):
            return False
        minute = int(epoch // 60 * 60)
        key = (security, minute)
        bar = self.bars.get(key)
        if bar is None:
            bar = self.bars[key] = dict(open=price, high=price, low=price, close=price, volume=0, complete=True,
                                        buy=0, sell=0, unclassified=0, oi=None, depth=None, packets=0)
        bar["high"], bar["low"], bar["close"] = max(bar["high"], price), min(bar["low"], price), price
        bar["packets"] += 1
        state = self.last.get(security)
        cumulative = row.get("volume")
        if cumulative is None:
            bar["complete"] = False
        elif state is None or state.get("cum") is None or cumulative < state["cum"]:
            bar["complete"] = False   # first packet or a reset: no baseline, so this minute's volume is partial
        else:
            delta = cumulative - state["cum"]
            if delta:
                bar["volume"] += delta
                direction = 1 if price > state["price"] else -1 if price < state["price"] else state.get("dir", 0)
                if direction > 0:
                    bar["buy"] += delta
                elif direction < 0:
                    bar["sell"] += delta
                else:
                    bar["unclassified"] += delta
        previous_dir = state.get("dir", 0) if state else 0
        new_dir = (1 if state and price > state["price"] else -1 if state and price < state["price"] else previous_dir)
        self.last[security] = dict(price=price, cum=cumulative, dir=new_dir)
        if row.get("oi") is not None:
            bar["oi"] = row["oi"]
        depth = row.get("depth")
        if depth:
            bar["depth"] = depth
        return True

    def drain(self, now_epoch):
        """Return completed bars (minute strictly before the current minute) as rows and remove them."""
        current = int(now_epoch // 60 * 60)
        done = sorted(k for k in self.bars if k[1] < current)
        out = []
        for security, minute in done:
            bar = self.bars.pop((security, minute))
            c = self.contracts.get(security)
            if c is None:
                continue
            depth = bar["depth"] or []
            best = depth[0] if depth else {}
            valid_depth = bool(depth) and best.get("bid", 0) > 0 and best.get("ask", 0) > 0
            stamp = datetime.fromtimestamp(minute, tz=IST)
            out.append(dict(
                security_id=security, minute=stamp.isoformat(), day=stamp.date().isoformat(), symbol=c["symbol"],
                expiry=c["expiry"], rank=c["rank"], open=bar["open"], high=bar["high"], low=bar["low"], close=bar["close"],
                volume=bar["volume"] if bar["complete"] else None, volume_complete=int(bar["complete"]),
                buy_volume_est=bar["buy"] if bar["complete"] else None,
                sell_volume_est=bar["sell"] if bar["complete"] else None,
                unclassified_volume=bar["unclassified"] if bar["complete"] else None, oi=bar["oi"],
                best_bid=best.get("bid") if valid_depth else None, best_ask=best.get("ask") if valid_depth else None,
                bid_qty_5=sum(d["bid_quantity"] for d in depth) if valid_depth else None,
                ask_qty_5=sum(d["ask_quantity"] for d in depth) if valid_depth else None,
                packets=bar["packets"]))
        return out


class FuturesStore:
    def __init__(self, path):
        self.path = Path(path)

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=3)
        db.execute(SCHEMA)
        return db

    def write(self, rows):
        if not rows:
            return 0
        cols = list(rows[0])
        with closing(self.connect()) as db, db:
            cur = db.executemany(f"INSERT OR IGNORE INTO futures_minutes ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                                 [tuple(r[c] for c in cols) for r in rows])
            return cur.rowcount

    def day_summary(self, day):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT symbol, expiry, rank, COUNT(*), SUM(volume_complete), MIN(minute), MAX(minute) "
                              "FROM futures_minutes WHERE day=? GROUP BY symbol, expiry, rank ORDER BY symbol, rank",
                              (day,)).fetchall()
        return [dict(symbol=s, expiry=e, rank=r, minutes=n, minutes_volume_complete=c, first=f, last=l)
                for s, e, r, n, c, f, l in rows]


async def download_index_records(client=None):
    """Stream Dhan's public instrument master once and return index derivative records (bounded parser)."""
    import httpx
    from app.services.contract_metadata import MASTER_URL
    from app.services.options_catalog import CatalogParser
    owned = client is None
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10), follow_redirects=False)
    try:
        parser = CatalogParser()
        async with client.stream("GET", MASTER_URL) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes(65536):
                parser.feed(chunk)
                await asyncio.sleep(0)
        return parser.finish()[0]
    finally:
        if owned:
            await client.aclose()


class FuturesRecorder:
    """Owns contract selection and flushing. Stream calls `on_row` for every accepted packet."""

    def __init__(self, path, stream, load_records, symbols=SYMBOLS):
        self.store = FuturesStore(path)
        self.stream, self.load_records, self.symbols = stream, load_records, symbols
        self.aggregator = MinuteAggregator()
        self.contracts, self.contracts_day = {}, None
        self.option_lots = {}
        self.task, self.error, self.last_flush, self.rows_written = None, None, None, 0

    def on_row(self, key, row):
        self.aggregator.add(row)

    async def refresh_contracts(self, today):
        records = await self.load_records()
        self.option_lots = option_lots(records)
        chosen = select_futures(records, today, self.symbols)
        if not any(chosen.values()):
            raise ValueError("No futures contracts selected")
        self.contracts, self.contracts_day = chosen, today
        self.aggregator.set_contracts(chosen)
        self.stream.futures = {(SEGMENT, c["security_id"]) for group in chosen.values() for c in group}

    async def flush(self, now=None):
        now = now or utcnow()
        rows = self.aggregator.drain(now.timestamp())
        if rows:
            self.rows_written += await asyncio.to_thread(self.store.write, rows)
            self.last_flush = now.isoformat()

    async def run(self):
        retry_at = 0.0
        while True:
            try:
                now = utcnow()
                today = now.astimezone(IST).date().isoformat()
                loop_time = asyncio.get_running_loop().time()
                if self.contracts_day != today and loop_time >= retry_at:
                    try:
                        await self.refresh_contracts(today)
                        self.error = None
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        self.error = "Futures contract list unavailable; recording paused until it loads."
                        retry_at = loop_time + 600
                await self.flush(now)
            except asyncio.CancelledError:
                raise
            except Exception:
                self.error = "Futures minutes could not be saved."
            await asyncio.sleep(5)

    def start(self):
        if self.task is None:
            self.task = asyncio.create_task(self.run())

    async def status(self, day=None):
        day = day or utcnow().astimezone(IST).date().isoformat()
        summary = await asyncio.to_thread(self.store.day_summary, day)
        return dict(day=day, running=self.task is not None and not self.task.done(), error=self.error,
                    contracts_day=self.contracts_day,
                    contracts=[{k: c[k] for k in ("symbol", "expiry", "rank", "security_id")}
                               for group in self.contracts.values() for c in group],
                    rows_written_this_process=self.rows_written, last_flush=self.last_flush, recorded=summary,
                    note="Buy/sell volume is a tick-rule estimate, not exchange aggressor data. "
                         "volume_complete=0 means the minute's volume baseline was unknown.")

    async def close(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
        try:
            await self.flush()  # completed minutes only; the in-progress minute is not stored
        except Exception:
            pass

"""Small durable full-chain archive for a single-process personal installation."""
import asyncio
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
import zlib
from app.services.market_data import utcnow


class SnapshotStore:
    def __init__(self, path, retention_days=None):
        """retention_days=None keeps every recorded chain (required for backtests).
        A positive value prunes older rows; the default never deletes archive data."""
        if retention_days is not None and retention_days <= 0:
            raise ValueError("retention_days must be positive or None")
        self.path = Path(path)
        self.retention_days = retention_days
        self.lock = asyncio.Lock()
        self.last_prune = None

    async def open(self):
        def initialize():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("""CREATE TABLE IF NOT EXISTS chain_snapshots (
                    id INTEGER PRIMARY KEY, provider TEXT NOT NULL, symbol TEXT NOT NULL,
                    expiry TEXT NOT NULL, minute TEXT NOT NULL, received_at TEXT NOT NULL,
                    payload BLOB NOT NULL, UNIQUE(provider,symbol,expiry,minute))""")
                db.execute("CREATE INDEX IF NOT EXISTS chain_lookup ON chain_snapshots(provider,symbol,received_at)")
                db.execute("PRAGMA user_version=1")
        await asyncio.to_thread(initialize)

    async def record(self, provider, chain):
        stamp=chain.received_at
        minute=stamp.replace(second=0,microsecond=0).isoformat()
        payload=zlib.compress(chain.model_dump_json().encode(),level=3)
        def write():
            with closing(sqlite3.connect(self.path,timeout=5)) as db, db:
                db.execute("INSERT OR IGNORE INTO chain_snapshots(provider,symbol,expiry,minute,received_at,payload) VALUES(?,?,?,?,?,?)",
                    (provider,chain.symbol,chain.expiry,minute,stamp.isoformat(),payload))
                if self.retention_days is not None and (self.last_prune is None or (utcnow()-self.last_prune).total_seconds()>3600):
                    db.execute("DELETE FROM chain_snapshots WHERE received_at < ?",((utcnow()-timedelta(days=self.retention_days)).isoformat(),))
                    self.last_prune=utcnow()
        async with self.lock:
            await asyncio.to_thread(write)

    async def observation_baseline(self, provider, chain):
        target = chain.received_at - timedelta(minutes=5)
        def read():
            with closing(sqlite3.connect(self.path, timeout=5)) as db:
                row = db.execute("SELECT payload FROM chain_snapshots WHERE provider=? AND symbol=? AND expiry=? AND received_at<=? AND received_at>=? ORDER BY received_at DESC LIMIT 1",
                    (provider, chain.symbol, chain.expiry, target.isoformat(), (target-timedelta(seconds=60)).isoformat())).fetchone()
                return json.loads(zlib.decompress(row[0])) if row else None
        async with self.lock:
            return await asyncio.to_thread(read)

    async def daily(self, provider, symbol, start, end):
        def read():
            with closing(sqlite3.connect(self.path,timeout=5)) as db, db:
                rows=db.execute("""SELECT received_at,expiry,payload FROM chain_snapshots WHERE id IN (
                    SELECT MAX(id) FROM chain_snapshots WHERE provider=? AND symbol=?
                    AND date(received_at,'+5 hours','+30 minutes') >= ?
                    AND date(received_at,'+5 hours','+30 minutes') <= ?
                    GROUP BY date(received_at,'+5 hours','+30 minutes')) ORDER BY received_at""",
                    (provider,symbol,start,end)).fetchall()
            return [json.loads(zlib.decompress(payload)) for _,_,payload in rows]
        async with self.lock:
            return await asyncio.to_thread(read)

    async def timeline(self, provider, symbol):
        from app.services.contract_timeline import compare_contracts
        from app.services.market_data import timestamp, IST
        def read():
            with closing(sqlite3.connect(self.path,timeout=5)) as db:
                latest=db.execute("SELECT received_at,expiry,payload FROM chain_snapshots WHERE provider=? AND symbol=? ORDER BY received_at DESC LIMIT 1",(provider,symbol)).fetchone()
                if latest is None:return {"symbol":symbol,"status":"no_history","comparisons":[]}
                current=json.loads(zlib.decompress(latest[2]));stamp=timestamp(latest[0]);items=[]
                for minutes in (5,15):
                    target=stamp-timedelta(minutes=minutes)
                    baseline=db.execute("SELECT received_at,payload FROM chain_snapshots WHERE provider=? AND symbol=? AND expiry=? AND received_at<=? AND received_at>=? ORDER BY received_at DESC LIMIT 1",(provider,symbol,latest[1],target.isoformat(),(target-timedelta(minutes=2)).isoformat())).fetchone()
                    valid=baseline is not None and timestamp(baseline[0]).astimezone(IST).date()==stamp.astimezone(IST).date()
                    rows=compare_contracts(current,json.loads(zlib.decompress(baseline[1]))) if valid else []
                    items.append({"minutes":minutes,"status":"recorded" if valid else "missing_baseline","from":baseline[0] if valid else None,"to":latest[0],"rows":rows})
                return {"symbol":symbol,"expiry":latest[1],"spot":current["spot"],"as_of":latest[0],"status":"recorded_snapshots","comparisons":items}
        async with self.lock:return await asyncio.to_thread(read)

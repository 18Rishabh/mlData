"""Cache completed sessions; always fetch the current session from the broker."""
import asyncio
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
from app.models.schemas import Candle
from app.services.market_data import IST, utcnow, normalize_candles


class CandleArchive:
    def __init__(self, path):
        self.path=Path(path)
        self.lock=asyncio.Lock()
        self.hits=0
        self.refills=0
        self.storage_errors=0

    def _read(self,key,now):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path,timeout=3)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS windows (key TEXT PRIMARY KEY, saved REAL NOT NULL, payload TEXT NOT NULL)')
            row=db.execute('SELECT saved,payload FROM windows WHERE key=?',(key,)).fetchone()
        if not row or not 0 <= now.timestamp()-row[0] < 3600:return None
        bars=[Candle.model_validate(c) for c in json.loads(row[1])]
        return normalize_candles([[b.time,b.open,b.high,b.low,b.close,b.volume] for b in bars])

    def _write(self,key,now,bars):
        with closing(sqlite3.connect(self.path,timeout=3)) as db,db:
            db.execute('INSERT OR REPLACE INTO windows VALUES(?,?,?)',
                       (key,now.timestamp(),json.dumps([b.model_dump(mode='json') for b in bars])))
            db.execute('DELETE FROM windows WHERE saved<?',((now-timedelta(days=2)).timestamp(),))

    async def fetch(self,instrument_key,today,load):
        """load(start_date) is authoritative; errors never return old current bars."""
        now=utcnow();start=today-timedelta(days=10)
        key=instrument_key+':'+today.isoformat()
        async with self.lock:
            try:
                past=await asyncio.to_thread(self._read,key,now)
                if past is not None and any(b.time.tzinfo is None or not start<=b.time.astimezone(IST).date()<today for b in past):
                    past=None
            except Exception:
                self.storage_errors+=1;past=None
        if past is None:
            bars=await load(start)
            past=[b for b in bars if start<=b.time.astimezone(IST).date()<today]
            self.refills+=1
            # Empty history is not a successful warm-up cache.
            if past:
                async with self.lock:
                    try:await asyncio.to_thread(self._write,key,now,past)
                    except Exception:self.storage_errors+=1
        else:
            self.hits+=1
            bars=await load(today)
        # Re-fetch today's entire session: broker corrections and gaps are retained,
        # rather than silently keeping a stale/missing candle from an older response.
        current=[b for b in bars if b.time.astimezone(IST).date()==today]
        return sorted(past+current,key=lambda b:b.time)

    def stats(self):
        return dict(hits=self.hits,refills=self.refills,storage_errors=self.storage_errors)

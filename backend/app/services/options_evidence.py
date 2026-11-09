"""Bounded normalized snapshot evidence. No broker calls, trade-print or book-time claims."""
import asyncio
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import threading
import time
from uuid import uuid4

from app.services.market_data import utcnow
from app.services.cache import AsyncTTLCache

SCHEMA = 'options-evidence-v1'
MAX_PAYLOAD = 1024 * 1024


class OptionsEvidence:
    def __init__(self, path, enabled=False, max_mb=128, queue_size=32, sample_seconds=60, pilot_until=None):
        self.path = Path(path)
        self.enabled = enabled
        self.pilot_until = pilot_until
        self.max_bytes = max_mb * 1024 * 1024
        self.queue = asyncio.Queue(maxsize=queue_size)
        self.lock = threading.Lock()
        self.task = None
        self.generation = uuid4().hex
        self.saved = 0
        self.dropped = 0
        self.pending_drops = 0
        self.rejected_simulated = 0
        self.last_saved = None
        self.error = None
        self.sample_seconds = sample_seconds
        self.last_submitted = None
        self.catalog = None
        self.quote_sampler = None
        self.quality_cache = AsyncTTLCache(max_keys=2)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=3)
        db.execute('PRAGMA busy_timeout=3000')
        return closing(db)

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock, self.connect() as db, db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables and ('metadata' not in tables or not tables <= {'metadata', 'events', 'sqlite_sequence'}):
                raise ValueError('Refusing unrelated database')
            if tables:
                row = db.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()
                if not row or row[0] != SCHEMA:
                    raise ValueError('Unsupported capture schema')
            db.execute(f'PRAGMA max_page_count={self.max_bytes // 4096}')
            db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            row = db.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()
            if row and row[0] != SCHEMA:
                raise ValueError('Unsupported capture schema')
            db.execute("INSERT OR IGNORE INTO metadata VALUES('schema',?)", (SCHEMA,))
            db.execute('''CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT, generation TEXT NOT NULL,
                known_at TEXT NOT NULL, kind TEXT NOT NULL, digest TEXT NOT NULL UNIQUE,
                payload TEXT NOT NULL)''')
            self.saved = db.execute('SELECT count(*) FROM events').fetchone()[0]
            row = db.execute('SELECT known_at FROM events ORDER BY sequence DESC LIMIT 1').fetchone()
            self.last_saved = row[0] if row else None

    async def start(self):
        if not self.enabled or self.task:
            return
        try:
            await asyncio.to_thread(self.initialize)
            self.task = asyncio.create_task(self.run())
            self.offer('CAPTURE_START', {'schema': SCHEMA, 'capability': 'NORMALIZED_CHAIN_SNAPSHOTS',
                'sample_min_seconds': self.sample_seconds,
                'trade_prints': False, 'futures_depth': False, 'book_source_time_verified': False})
        except Exception:
            self.error = 'Capture storage unavailable; no evidence guarantee.'

    def offer(self, kind, payload, known_at=None):
        if not self.enabled or self.task is None:
            return False
        try:
            text = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False)
            if len(text.encode('utf-8')) > MAX_PAYLOAD:
                raise ValueError('Capture payload too large')
            self.queue.put_nowait((kind, text, (known_at or utcnow()).isoformat()))
            return True
        except (ValueError, TypeError, asyncio.QueueFull):
            self.dropped += 1
            self.pending_drops += 1
            self.error = 'Capture gap: queue or payload limit reached.'
            return False

    def observe(self, inputs, provider, now=None):
        if not self.enabled or self.task is None:
            return False
        if inputs.simulated or provider == 'mock':
            self.rejected_simulated += 1
            return False
        if provider not in ('dhan', 'upstox'):
            return False
        from app.services.options_quotes import session_open
        if not self.pilot_active(now or utcnow()) or not session_open(now or utcnow()):
            return False
        if self.storage_status()['state'] != 'AVAILABLE':
            self.error = 'Capture paused: storage reserve or filesystem unavailable.'
            return False
        if (provider == 'dhan' and self.quote_sampler and
                inputs.chain.symbol in ('NIFTY', 'BANKNIFTY', 'SENSEX')):
            self.quote_sampler.offer(inputs, now or utcnow())
        if inputs.chain.symbol != 'NIFTY':
            return False
        clock = time.monotonic()
        if self.last_submitted is not None and clock-self.last_submitted < self.sample_seconds:
            return False
        if len(inputs.chain.rows) > 2000:
            self.dropped += 1
            self.pending_drops += 1
            self.error = 'Capture gap: chain row limit reached.'
            return False
        # Explicit model projections only; raw provider errors, URLs and credentials never enter storage.
        chain = inputs.chain.model_dump(mode='json')
        now = now or utcnow()
        matched, unmatched = [], 0
        if provider == 'dhan' and self.catalog:
            for row in inputs.chain.rows:
                for side in ('ce', 'pe'):
                    record = self.catalog.match(getattr(row, side+'_security_id'),
                        inputs.chain.expiry, row.strike, side, now)
                    if record:
                        matched.append(record)
                    else:
                        unmatched += 1
        accepted = self.offer('CHAIN_SNAPSHOT', {
            'schema': SCHEMA, 'source_kind': 'BROKER_NORMALIZED', 'provider': provider,
            'index_quote': inputs.quote.model_dump(mode='json'), 'chain': chain,
            'book_source_at': None, 'book_source_time_verified': False,
            'lot_metadata_verified': False, 'exchange_completeness_verified': False,
            'capabilities': {'futures': False, 'trade_prints': False, 'footprint': False},
            'observed_contract_metadata': matched, 'unmatched_contracts': unmatched if self.catalog and provider == 'dhan' else None,
            'metadata_historical_validity_verified': False, 'tick_units_verified': False,
        }, now)
        if accepted:
            self.last_submitted = clock
        return accepted

    def failure(self, now=None):
        from app.services.options_quotes import session_open
        now = now or utcnow()
        if not self.pilot_active(now) or not session_open(now):
            return
        self.dropped += 1
        self.pending_drops += 1
        self.error = 'Capture gap: source snapshot unavailable.'

    def write(self, kind, payload, known_at):
        digest = sha256((kind + ('' if kind == 'CHAIN_SNAPSHOT' else self.generation) + payload).encode()).hexdigest()
        with self.lock:
            with self.connect() as db, db:
                # Conservative reserve includes SQLite index/journal overhead. Stop; never prune silently.
                if self.path.stat().st_size + len(payload.encode()) * 3 + 65536 > self.max_bytes:
                    raise OSError('Capture quota reached')
                gaps = self.pending_drops
                if gaps:
                    gap = json.dumps({'count': gaps, 'meaning': 'Locally detected capture failures; not exchange packet loss.'})
                    db.execute('INSERT INTO events(generation,known_at,kind,digest,payload) VALUES(?,?,?,?,?)',
                        (self.generation, known_at, 'GAP', uuid4().hex, gap))
                changed = db.execute('INSERT OR IGNORE INTO events(generation,known_at,kind,digest,payload) VALUES(?,?,?,?,?)',
                    (self.generation, known_at, kind, digest, payload)).rowcount
            self.pending_drops = max(0, self.pending_drops - gaps)
            self.saved += changed + bool(gaps)
            if changed:
                self.last_saved = known_at

    async def run(self):
        while True:
            item = await self.queue.get()
            try:
                if item is None:
                    return
                await asyncio.to_thread(self.write, *item)
                if not self.pending_drops:
                    self.error = None
            except Exception:
                self.dropped += 1
                self.pending_drops += 1
                self.error = 'Capture storage/quota failure; evidence has a gap.'
            finally:
                self.queue.task_done()

    async def close(self):
        await self.quality_cache.close()
        if self.task:
            await self.queue.put(None)
            await self.task
            self.task = None

    def status(self):
        from app.services.options_quotes import session_open
        now = utcnow()
        return {'schema': SCHEMA, 'enabled': self.enabled, 'running': self.task is not None,
            'pilot_until': self.pilot_until.isoformat() if self.pilot_until else None,
            'session_state': 'DISABLED' if not self.enabled else 'PILOT_COMPLETE' if not self.pilot_active(now)
                else 'REGULAR_SESSION' if session_open(now) else 'OUTSIDE_REGULAR_SESSION',
            'saved_events': self.saved, 'queued': self.queue.qsize(), 'dropped': self.dropped,
            'pending_gap_count': self.pending_drops, 'last_saved_at': self.last_saved,
            'rejected_simulated': self.rejected_simulated,
            'error': self.error, 'quota_mb': self.max_bytes // (1024 * 1024),
            'capability': 'NORMALIZED_CHAIN_AND_OPTIONAL_SAMPLED_REST', 'synthetic_data_allowed': False,
            'futures_depth_available': False, 'trade_prints_available': False,
            'book_source_time_verified': False, 'lot_metadata_verified': False,
            'contract_catalog': self.catalog.status() if self.catalog else None,
            'exact_quotes': self.quote_sampler.status() if self.quote_sampler else None,
            'sampling': 'Existing refreshes trigger snapshots and optional paced exact-contract quote requests; no independent polling loop.',
            'sample_min_seconds': self.sample_seconds,
            'retention': 'Stops at quota; no automatic pruning.', 'live_order_execution': False}

    def pilot_active(self, now):
        from app.services.market_data import IST
        return self.enabled and (self.pilot_until is None or now.astimezone(IST).date() <= self.pilot_until)

    def storage_status(self):
        try:
            size = self.path.stat().st_size if self.path.exists() else 0
        except OSError:
            return dict(bytes=None, quota_bytes=self.max_bytes, used_pct=None, state='UNAVAILABLE')
        percent = round(size/self.max_bytes*100, 2)
        return dict(bytes=size, quota_bytes=self.max_bytes, used_pct=percent,
            state='NEAR_QUOTA' if percent >= 90 else 'AVAILABLE')

    async def quality_report(self, day, now):
        from app.services.options_quality import build_report
        return await self.quality_cache.get(day.isoformat(), 30,
            lambda: asyncio.to_thread(build_report, self, day, now))

    def read(self, after=0, limit=5):
        if not self.enabled or not self.path.exists():
            return []
        with self.lock, self.connect() as db:
            rows = db.execute('SELECT sequence,generation,known_at,kind,digest,payload FROM events WHERE sequence>? ORDER BY sequence LIMIT ?',
                (after, min(limit, 5))).fetchall()
        return [dict(sequence=r[0], generation=r[1], known_at=r[2], kind=r[3], sha256=r[4], payload=json.loads(r[5])) for r in rows]

    def latest(self, kind):
        if not self.enabled or not self.path.exists():
            return None
        with self.lock, self.connect() as db:
            row = db.execute('SELECT known_at,payload FROM events WHERE kind=? ORDER BY sequence DESC LIMIT 1', (kind,)).fetchone()
        return dict(known_at=row[0], payload=json.loads(row[1])) if row else None

"""Offline paper-order intentions. No broker transport or simulated fill claims."""
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Intent:
    event_id: str
    strategy_version: str
    security_id: str
    symbol: str
    expiry: str
    option_side: str
    action: str
    quantity: int
    lot_size: int
    limit_price: str

    def payload(self):
        if any(not isinstance(v, str) or not v.strip() or len(v) > 128 for v in
               (self.event_id, self.strategy_version, self.security_id)):
            raise ValueError('Event, strategy and contract identifiers are required')
        if self.symbol not in ('NIFTY', 'BANKNIFTY', 'SENSEX'):
            raise ValueError('Unsupported index')
        if self.option_side not in ('CE', 'PE') or self.action not in ('BUY', 'SELL'):
            raise ValueError('Invalid side or action')
        date.fromisoformat(self.expiry)
        if any(type(v) is not int or v <= 0 for v in (self.quantity, self.lot_size)):
            raise ValueError('Positive integer quantity and lot size required')
        if self.quantity % self.lot_size:
            raise ValueError('Quantity must be a whole number of supplied lots')
        try:
            price = Decimal(self.limit_price)
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError('Invalid limit price') from None
        if not price.is_finite() or price <= 0:
            raise ValueError('Positive finite limit price required')
        payload = asdict(self)
        payload['limit_price'] = format(price.normalize(), 'f')
        return json.dumps(payload, sort_keys=True, separators=(',', ':'))


class Journal:
    def __init__(self, path):
        self.path = str(path)
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS intents (event_id TEXT PRIMARY KEY, payload TEXT NOT NULL)')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def record(self, intent):
        """Persist an intention once. Conflicting retries fail; nothing is executed."""
        payload = intent.payload()
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT payload FROM intents WHERE event_id=?', (intent.event_id,)).fetchone()
            if previous:
                if previous[0] != payload:
                    raise ValueError('Event ID already belongs to a different intention')
                return {'mode': 'PAPER', 'status': 'RECORDED_ONLY', 'created': False}
            db.execute('INSERT INTO intents VALUES (?, ?)', (intent.event_id, payload))
        return {'mode': 'PAPER', 'status': 'RECORDED_ONLY', 'created': True}

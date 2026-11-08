"""Observed public index identities. Never infer historical lot rules or tick units."""
import asyncio
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256

import httpx

from app.services.contract_metadata import MASTER_URL, EXCHANGES
from app.services.market_data import IST, utcnow

FIELDS = {'EXCH_ID', 'SEGMENT', 'SECURITY_ID', 'INSTRUMENT', 'UNDERLYING_SYMBOL',
          'UNDERLYING_SECURITY_ID', 'LOT_SIZE', 'SM_EXPIRY_DATE', 'STRIKE_PRICE', 'OPTION_TYPE', 'TICK_SIZE'}


def catalog_key(exchange, security_id):
    # Keep existing NSE cohort keys stable; BSE IDs occupy a separate namespace.
    return str(security_id) if exchange == 'NSE' else 'BSE_FNO:'+str(security_id)


def decimal(value, positive=True):
    result = Decimal(str(value))
    if not result.is_finite() or (positive and result <= 0):
        raise ValueError('Invalid number')
    return result


class CatalogParser:
    """Streaming, bounded parser; conflicting or malformed duplicate IDs stay blocked."""
    def __init__(self):
        self.fields = None
        self.records = {}
        self.buffer = b''
        self.size = 0
        self.digest = sha256()

    def feed(self, chunk):
        self.size += len(chunk)
        if self.size > 128 * 1024 * 1024:
            raise ValueError('Catalog exceeds limit')
        self.digest.update(chunk)
        lines = (self.buffer + chunk).split(b'\n')
        self.buffer = lines.pop()
        if len(self.buffer) > 16384:
            raise ValueError('Catalog row exceeds limit')
        for line in lines:
            self.line(line)

    def line(self, line):
        if len(line) > 16384:
            raise ValueError('Catalog row exceeds limit')
        if not line.strip():
            return
        cells = next(csv.reader([line.decode('utf-8-sig')], strict=True))
        if self.fields is None:
            if not FIELDS <= set(cells) or len(set(cells)) != len(cells):
                raise ValueError('Catalog schema unavailable')
            self.fields = cells
            return
        if len(cells) != len(self.fields):
            raise ValueError('Malformed catalog row')
        row = dict(zip(self.fields, cells))
        if row['EXCH_ID'] not in ('NSE', 'BSE') or row['SEGMENT'] != 'D':
            return
        security_id = row['SECURITY_ID']
        key = catalog_key(row['EXCH_ID'], security_id)
        symbol = row['UNDERLYING_SYMBOL']
        relevant = EXCHANGES.get(symbol) == row['EXCH_ID'] and row['INSTRUMENT'] in ('OPTIDX', 'FUTIDX')
        # Track all derivative IDs within each exchange to detect conflicting rows.
        record = None
        try:
            if relevant:
                lot = decimal(row['LOT_SIZE'])
                tick = decimal(row['TICK_SIZE'])
                expiry = date.fromisoformat(row['SM_EXPIRY_DATE']).isoformat()
                if (not security_id.isascii() or not security_id.isdigit() or int(security_id) <= 0 or
                        not row['UNDERLYING_SECURITY_ID'].isascii() or
                        not row['UNDERLYING_SECURITY_ID'].isdigit() or int(row['UNDERLYING_SECURITY_ID']) <= 0 or
                        lot != lot.to_integral_value() or lot > 100000 or tick > 100000):
                    raise ValueError('Invalid identity')
                side = row['OPTION_TYPE']
                strike = None
                if row['INSTRUMENT'] == 'OPTIDX':
                    if side not in ('CE', 'PE'):
                        raise ValueError('Invalid option side')
                    strike = str(decimal(row['STRIKE_PRICE']))
                elif side not in ('XX', ''):
                    raise ValueError('Invalid future side')
                record = dict(exchange=row['EXCH_ID'], segment=row['EXCH_ID']+'_FNO', security_id=security_id, symbol=symbol,
                    underlying_security_id=row['UNDERLYING_SECURITY_ID'], instrument=row['INSTRUMENT'],
                    expiry=expiry, side=side if strike is not None else None, strike=strike,
                    lot_size=int(lot), tick_size_raw=str(tick), tick_size_inr=None)
        except (ValueError, InvalidOperation):
            pass
        previous = self.records.get(key, 'UNSEEN')
        self.records[key] = record if previous == 'UNSEEN' or previous == record else None
        if len(self.records) > 300000:
            raise ValueError('Catalog identity limit reached')

    def finish(self):
        if self.buffer:
            self.line(self.buffer)
            self.buffer = b''
        records = {k: v for k, v in self.records.items() if v is not None}
        if (not self.fields or not records or len(records) > 30000 or
                any(sum(r['symbol'] == symbol for r in records.values()) > 10000 for symbol in EXCHANGES)):
            raise ValueError('Index catalog unavailable or oversized')
        return records, self.digest.hexdigest()


class OptionsCatalog:
    def __init__(self, enabled=False, sink=None, client=None):
        self.enabled, self.sink, self.client = enabled, sink, client
        self.records, self.observed_at, self.file_hash = {}, None, None
        self.task, self.error = None, None

    def start(self):
        if self.enabled and self.task is None:
            self.task = asyncio.create_task(self.run())

    async def refresh(self):
        if not self.enabled:
            return False
        try:
            if self.client is None:
                self.client = httpx.AsyncClient(timeout=httpx.Timeout(30, connect=5),
                    limits=httpx.Limits(max_connections=1), follow_redirects=False)
            parser = CatalogParser()
            async with self.client.stream('GET', MASTER_URL) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes(65536):
                    parser.feed(chunk)
                    await asyncio.sleep(0)
            records, digest = parser.finish()
            observed = utcnow()
            self.records, self.file_hash, self.observed_at = records, digest, observed
            self.error = None
            if self.sink:
                self.sink.offer('CATALOG_OBSERVED', self.status(observed), observed)
            return True
        except asyncio.CancelledError:
            raise
        except Exception:
            # Retain old records for diagnosis, but fail closed until a successful refresh.
            self.error = 'Public contract catalog unavailable; contract matches withheld.'
            if self.sink:
                self.sink.offer('CATALOG_UNAVAILABLE', {'error': self.error}, utcnow())
            return False

    async def run(self):
        first = True
        while True:
            from app.services.options_quotes import session_open
            now = utcnow()
            if (not self.sink or self.sink.pilot_active(now)) and (first or session_open(now)) and not self.fresh(now):
                await self.refresh()
            first = False
            await asyncio.sleep(300)

    def fresh(self, now):
        return bool(self.enabled and not self.error and self.observed_at and
            self.observed_at.astimezone(IST).date() == now.astimezone(IST).date() and
            0 <= (now-self.observed_at).total_seconds() < 3600)

    def status(self, now=None):
        now = now or utcnow()
        return dict(enabled=self.enabled, fresh=self.fresh(now), observed_at=self.observed_at.isoformat() if self.observed_at else None,
            source_sha256=self.file_hash, contracts=sum(r['symbol']=='NIFTY' for r in self.records.values()), error=self.error,
            total_contracts=len(self.records),
            indexes=[dict(symbol=symbol, exchange=exchange,
                          contracts=sum(r['symbol']==symbol for r in self.records.values()),
                          fresh=self.fresh(now) and any(r['symbol']==symbol for r in self.records.values()), nearest_future=self.near_future(now, symbol=symbol),
                          exact_quote_sampling_supported=True) for symbol,exchange in EXCHANGES.items()],
            nearest_future=self.near_future(now),
            historical_validity_verified=False, tick_units_verified=False,
            meaning='Public metadata observed at this time; not historical exchange rules.')

    def match(self, security_id, expiry, strike, side, now, *, symbol='NIFTY'):
        if not self.fresh(now) or symbol not in EXCHANGES:
            return None
        record = self.records.get(catalog_key(EXCHANGES[symbol], security_id))
        try:
            if (record and record['symbol'] == symbol and record['instrument'] == 'OPTIDX' and record['expiry'] == expiry and
                    expiry >= now.astimezone(IST).date().isoformat() and record['side'] == side.upper() and
                    Decimal(record['strike']) == decimal(strike)):
                return dict(record, metadata_observed_at=self.observed_at.isoformat(), source_sha256=self.file_hash)
        except (ValueError, InvalidOperation):
            pass
        return None

    def near_future(self, now, *, symbol='NIFTY'):
        if not self.fresh(now) or symbol not in EXCHANGES:
            return None
        candidates = [r for r in self.records.values() if r['symbol'] == symbol and r['instrument'] == 'FUTIDX' and
                      r['expiry'] >= now.astimezone(IST).date().isoformat()]
        if not candidates:
            return None
        expiry = min(r['expiry'] for r in candidates)
        nearest = [r for r in candidates if r['expiry'] == expiry]
        return dict(nearest[0]) if len(nearest) == 1 else None

    async def close(self):
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
            self.task = None
        if self.client:
            await self.client.aclose()

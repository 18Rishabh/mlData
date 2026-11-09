"""On-demand NSE EQ observations using the existing cloud-owned Dhan data client."""
import asyncio
import csv
import hashlib
import re
from contextlib import asynccontextmanager
from datetime import timedelta
import httpx
from app.services.cache import AsyncTTLCache
from app.services.market_data import IST, utcnow, number, timestamp
from app.services.equity_research import DEFAULT_SYMBOLS, analyze, watchlist

MASTER = 'https://images.dhan.co/api-data/api-scrip-master-detailed.csv'


def cash_symbol(row):
    # Detailed master SYMBOL_NAME is a company name, not the NSE trading symbol.
    # Legacy compact fixtures/exports may lack UNDERLYING_SYMBOL altogether.
    value = row.get('UNDERLYING_SYMBOL') if 'UNDERLYING_SYMBOL' in row else row.get('SYMBOL_NAME', '')
    return value.strip().upper() if isinstance(value, str) else ''


def master_record(row):
    if (row.get('EXCH_ID') != 'NSE' or row.get('SEGMENT') != 'E' or
            row.get('INSTRUMENT') != 'EQUITY' or row.get('SERIES') != 'EQ'):
        return None
    security = row.get('SECURITY_ID', '')
    symbol = cash_symbol(row)
    isin = row.get('ISIN', '')
    if not security.isdigit() or int(security) <= 0 or len(isin) != 12 or not re.fullmatch(r'[A-Z0-9&.-]{1,20}', symbol):
        return None
    return {'symbol': symbol, 'security_id': security, 'isin': isin, 'exchange': 'NSE_EQ', 'series': 'EQ'}


class EquityData:
    def __init__(self, provider, provider_name, client=None):
        self.provider = provider
        self.available = provider_name == 'dhan' and hasattr(provider, '_post')
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(30, connect=5), limits=httpx.Limits(max_connections=1))
        self.cache = AsyncTTLCache(max_keys=48)
        # Caller-selected snapshot/bar keys must never evict the shared master.
        self.master_cache = AsyncTTLCache(max_keys=1)
        self.scheduled_cache = AsyncTTLCache(max_keys=2)
        self.lock = asyncio.Lock()
        self.research_busy = False
        self.scheduled_refreshes = 0
        self.history_lock = asyncio.Lock()

    @asynccontextmanager
    async def _snapshot_slot(self, scheduled):
        if scheduled:
            self.scheduled_refreshes += 1
        else:
            # Admit one browser refresh, never a queue of distinct watchlists.
            if self.research_busy or self.scheduled_refreshes:
                raise ValueError('Research refresh capacity reached.')
            self.research_busy = True
        try:
            async with self.lock:
                yield
        finally:
            if scheduled:
                self.scheduled_refreshes -= 1
            else:
                self.research_busy = False

    async def identities(self, symbols):
        async def load():
            records, fields, buffer, size, sha = {}, None, b'', 0, hashlib.sha256()
            async with self.client.stream('GET', MASTER) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes(65536):
                    sha.update(chunk); size += len(chunk)
                    if size > 128*1024*1024:
                        raise ValueError('Instrument file exceeds bound.')
                    buffer += chunk
                    lines = buffer.split(b'\n'); buffer = lines.pop()
                    if len(buffer) > 16384:
                        raise ValueError('Instrument row exceeds bound.')
                    for line in lines:
                        fields = self._line(line, fields, records)
                    await asyncio.sleep(0)
                if buffer:
                    fields = self._line(buffer, fields, records)
            if fields is None:
                raise ValueError('Instrument schema unavailable.')
            fetched = utcnow()
            return records, fetched, sha.hexdigest()
        day = utcnow().astimezone(IST).date().isoformat()
        records, fetched, digest = await self.master_cache.get(day, 3600, load, error_ttl=300)
        if fetched.astimezone(IST).date().isoformat() != utcnow().astimezone(IST).date().isoformat():
            raise ValueError('Instrument identities expired.')
        return {s: dict(records[s], verified_date=fetched.astimezone(IST).date().isoformat(),
                        fetched_at=fetched.isoformat(), master_sha256=digest)
                for s in symbols if records.get(s)}

    @staticmethod
    def _line(line, fields, records, wanted=None):
        if not line.strip():
            return fields
        if len(line) > 16384:
            raise ValueError('Instrument row exceeds bound.')
        cells = next(csv.reader([line.decode('utf-8-sig')], strict=True))
        if fields is None:
            required = {'EXCH_ID','SEGMENT','SECURITY_ID','INSTRUMENT','SERIES','ISIN','SYMBOL_NAME'}
            if not required.issubset(cells) or len(set(cells)) != len(cells):
                raise ValueError('Instrument schema unavailable.')
            return cells
        if len(cells) != len(fields):
            raise ValueError('Malformed instrument row.')
        row = dict(zip(fields, cells)); symbol = cash_symbol(row)
        if (re.fullmatch(r'[A-Z0-9&.-]{1,20}', symbol or '') and (wanted is None or symbol in wanted)
                and row.get('EXCH_ID') == 'NSE' and row.get('SEGMENT') == 'E' and row.get('SERIES') == 'EQ'):
            if symbol not in records and len(records) >= 20000:
                raise ValueError('Instrument identity count exceeds bound.')
            record = master_record(row)
            records[symbol] = record if symbol not in records or records[symbol] == record else None
        return fields

    async def bars(self, identity, daily):
        day = utcnow().astimezone(IST).date()
        async def load():
            data = await self.provider._post('charts/historical' if daily else 'charts/intraday', {
                'securityId': identity['security_id'], 'exchangeSegment': 'NSE_EQ', 'instrument': 'EQUITY',
                'oi': False, **({'expiryCode': 0} if daily else {'interval': '5'}),
                'fromDate': (day-timedelta(days=180)).isoformat() if daily else day.isoformat(),
                'toDate': day.isoformat() if daily else (day+timedelta(days=1)).isoformat()})
            # Shared parser validates column sizes/prices. Reject duplicate/order issues in analyze.
            raw = data.get('data', data)
            times = raw.get('timestamp', []) if isinstance(raw, dict) else []
            if len(times) > 20000 or any(timestamp(a) is None for a in times) or any(timestamp(a) >= timestamp(b) for a, b in zip(times, times[1:])):
                raise ValueError('Duplicate, unordered or excessive candle history.')
            return [b.model_dump(mode='json') for b in self.provider.parse_candles(data)]
        return await self.cache.get(f'bars:{identity["security_id"]}:{daily}:{day}', 3600 if daily else 60, load, error_ttl=30)

    async def historical(self, symbol, start, end):
        from datetime import date
        from app.services.equity_backtest import session_days
        chosen = watchlist([symbol])[0]
        start, end = date.fromisoformat(start), date.fromisoformat(end)
        today = utcnow().astimezone(IST).date()
        if not 1 <= (end-start).days <= 45 or end > today:
            raise ValueError('Choose 1–45 completed calendar days; end date is exclusive and no later than today.')
        if not self.available:
            raise ValueError('Dhan historical data unavailable. No substitute dataset.')
        if self.history_lock.locked() or self.scheduled_refreshes:
            raise ValueError('Data work is already running. Please wait before downloading history.')
        async with self.history_lock:
            identity = (await self.identities([chosen])).get(chosen)
            if not identity:
                raise ValueError('Unambiguous current NSE EQ identity unavailable.')
            async def fetch(daily):
                data = await self.provider._post('charts/historical' if daily else 'charts/intraday', {
                    'securityId': identity['security_id'], 'exchangeSegment': 'NSE_EQ', 'instrument': 'EQUITY', 'oi': False,
                    **({'expiryCode': 0} if daily else {'interval': '5'}),
                    'fromDate': (start-timedelta(days=180)).isoformat() if daily else start.isoformat()+' 00:00:00',
                    'toDate': end.isoformat() if daily else end.isoformat()+' 00:00:00'})
                raw = data.get('data', data)
                times = raw.get('timestamp', []) if isinstance(raw, dict) else []
                if not isinstance(times, list) or len(times) > 10000 or any(timestamp(t) is None for t in times) or any(timestamp(a) >= timestamp(b) for a,b in zip(times,times[1:])):
                    raise ValueError('Invalid bounded historical timestamps.')
                return [b.model_dump(mode='json') for b in self.provider.parse_candles(data) if daily or start <= b.time.astimezone(IST).date() < end]
            daily, intraday = await fetch(True), await fetch(False)
            return {'schema': 'equity-bar-study-v1', 'symbol': chosen, 'identity': identity,
                    'source': {'kind': 'DHAN_HISTORICAL_REST', 'captured_at': utcnow().isoformat(),
                               'adjustments': 'UNVERIFIED', 'identity_history': 'CURRENT_MASTER_ONLY',
                               'calendar': 'WEEKDAYS_UNVERIFIED'},
                    'sessions': session_days(start, end), 'daily': daily, 'intraday': intraday}

    async def snapshot(self, symbols=None, *, scheduled=False):
        symbols = watchlist(symbols or DEFAULT_SYMBOLS)
        if not self.available:
            return {'available': False, 'data_kind': 'UNAVAILABLE', 'items': [], 'symbols': symbols,
                    'checked_at': utcnow().isoformat(), 'note': 'Dhan cash-equity data is unavailable for this provider. No simulated fallback.'}
        # Bound cross-watchlist concurrency; every broker call also uses shared provider pacers.
        async def load():
            async with self._snapshot_slot(scheduled):
                identities = await self.identities(symbols)
                history = {}
                for symbol in symbols:
                    if symbol not in identities:
                        continue
                    try:
                        identity = identities[symbol]
                        history[symbol] = (await self.bars(identity, True), await self.bars(identity, False))
                    except Exception:
                        history[symbol] = None
                ids = [int(identities[s]['security_id']) for s in symbols if s in identities]
                payload = await self.provider._post('marketfeed/quote', {'NSE_EQ': ids}) if ids else {}
                received = utcnow(); quotes = payload.get('data', {}).get('NSE_EQ', {})
                if not isinstance(quotes, dict):
                    raise ValueError('Quote structure unavailable.')
                items = []
                for symbol in symbols:
                    identity = identities.get(symbol)
                    try:
                        if not identity or not history.get(symbol):
                            raise ValueError('History/identity unavailable.')
                        raw = quotes.get(identity['security_id'], {})
                        depth = raw.get('depth') or {}
                        buys, sells = depth.get('buy') or [], depth.get('sell') or []
                        first = lambda rows, key: number(rows[0].get(key)) if rows and isinstance(rows[0], dict) else None
                        trade_at = timestamp(raw.get('last_trade_time'))
                        quote = {'last': number(raw.get('last_price')), 'bid': first(buys, 'price'), 'ask': first(sells, 'price'),
                                 'bid_quantity': first(buys, 'quantity'), 'ask_quantity': first(sells, 'quantity'),
                                 'last_trade_at': trade_at.isoformat() if trade_at else None, 'received_at': received.isoformat(),
                                 'book_source_at': None, 'timing_model': 'REST_RECEIPT_AND_LAST_TRADE_ONLY'}
                        items.append(analyze(symbol, identity, *history[symbol], quote, received))
                    except Exception:
                        items.append({'symbol': symbol, 'identity': identity, 'status': 'BLOCKED', 'score': None, 'supports': [],
                                      'blockers': ['Verified identity, quote or history unavailable. No substitute data used.'], 'quote': {}, 'signal': None})
                items.sort(key=lambda r: (r['score'] is None, -(r['score'] or 0), r['symbol']))
                return {'available': True, 'data_kind': 'BROKER_OBSERVATIONS', 'items': items, 'symbols': symbols,
                        'checked_at': received.isoformat(), 'note': 'Technical research ranking, not a buy recommendation. Cash NSE EQ only; fundamentals and surveillance checks remain unverified.'}
        try:
            cache = self.scheduled_cache if scheduled else self.cache
            return await cache.get('snapshot:'+','.join(symbols), 10, load, error_ttl=30)
        except Exception:
            return {'available': False, 'data_kind': 'UNAVAILABLE', 'items': [], 'symbols': symbols,
                    'checked_at': utcnow().isoformat(), 'note': 'Cash-equity source unavailable. Private diagnostics suppressed; retry after cooldown.'}

    async def close(self):
        await self.cache.close()
        await self.scheduled_cache.close()
        await self.master_cache.close()
        await self.client.aclose()

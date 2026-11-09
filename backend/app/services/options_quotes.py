"""Sampled REST observations, never exchange prints or executable-book evidence."""
import asyncio
from datetime import time as day_time
import json
import math
import time

from app.services.equity_audit import calendar_day
from app.services.market_data import IST, timestamp, utcnow
from app.services.options_catalog import catalog_key


def numeric(value, integer=False):
    if value is None or isinstance(value, bool) or value == '':
        return None
    try:
        result = float(value)
        if (not math.isfinite(result) or result < 0 or
                (integer and (not result.is_integer() or result > 2**63-1))):
            return None
        return int(result) if integer else result
    except (ValueError, TypeError, OverflowError):
        return None


def project_quote(raw, security_id, received):
    """A strict allowlist; missing rows/levels stay unknown, including zero-price pads."""
    raw = raw if isinstance(raw, dict) else {}
    issues = [] if raw else ['QUOTE_MISSING']
    depth = raw.get('depth') if isinstance(raw.get('depth'), dict) else {}
    sides = {}
    for side in ('buy', 'sell'):
        levels = depth.get(side)
        if not isinstance(levels, list):
            levels = []
        projected = []
        for level in levels[:5]:
            level = level if isinstance(level, dict) else {}
            price = numeric(level.get('price'))
            projected.append(dict(price=price if price else None,
                quantity=numeric(level.get('quantity'), True), orders=numeric(level.get('orders'), True)))
        sides[side] = projected
    bid = sides['buy'][0]['price'] if sides['buy'] else None
    ask = sides['sell'][0]['price'] if sides['sell'] else None
    if bid is None or ask is None:
        issues.append('TWO_SIDED_BOOK_UNAVAILABLE')
    elif bid >= ask:
        issues.append('LOCKED_OR_CROSSED_BOOK')
    for side in ('buy', 'sell'):
        valid = [r['price'] for r in sides[side] if r['price'] is not None]
        if any((a <= b if side == 'buy' else a >= b) for a, b in zip(valid, valid[1:])):
            issues.append('DEPTH_ORDER_INVALID')
    trade_at = timestamp(raw.get('last_trade_time'))
    if trade_at is None:
        issues.append('TRADE_TIME_UNAVAILABLE')
    elif not 0 <= (received-trade_at).total_seconds() <= 15:
        issues.append('TRADE_TIME_STALE_OR_FUTURE')
    return dict(security_id=security_id, received_at=received.isoformat(),
        last_price=numeric(raw.get('last_price')) or None,
        volume=numeric(raw.get('volume'), True), oi=numeric(raw.get('oi'), True),
        last_quantity=numeric(raw.get('last_quantity'), True),
        last_trade_at=trade_at.isoformat() if trade_at else None,
        displayed_depth=sides, issues=issues, book_source_at=None,
        book_source_time_verified=False, trade_print=False, executable_book_verified=False)


def session_open(now):
    local = now.astimezone(IST)
    return (calendar_day(local.date())[0] == 'SCHEDULED_REGULAR' and
            day_time(9, 15) <= local.time().replace(tzinfo=None) < day_time(15, 30))


IDENTITY = ('exchange', 'segment', 'security_id', 'symbol', 'underlying_security_id',
            'instrument', 'expiry', 'side', 'strike', 'lot_size', 'tick_size_raw', 'tick_size_inr')
EXCHANGES = {'NIFTY': ('NSE', 'NSE_FNO'), 'BANKNIFTY': ('NSE', 'NSE_FNO'),
             'SENSEX': ('BSE', 'BSE_FNO')}


class ExactQuoteSampler:
    """Existing refreshes trigger bounded samples. Per-index daily cohorts survive restart.

    No autonomous dashboard fetch, stream subscription, trading action or token owner.
    """
    def __init__(self, evidence, catalog, provider, enabled=False):
        self.evidence, self.catalog, self.provider = evidence, catalog, provider
        self.enabled = enabled
        self.task = None
        self.last_attempt = None
        self.last_saved = None
        self.cohorts = {symbol: None for symbol in EXCHANGES}
        self.error = None
        self.samples = 0

    @property
    def cohort(self):
        return self.cohorts['NIFTY']

    def offer(self, inputs, now):
        symbol = getattr(inputs.chain, 'symbol', None)
        if (not self.enabled or not self.evidence.pilot_active(now) or inputs.simulated or
                symbol not in EXCHANGES):
            return False
        if self.evidence.storage_status()['state'] != 'AVAILABLE':
            self.error = 'Quote capture paused: storage reserve or filesystem unavailable.'
            return False
        if self.task is not None and not self.task.done():
            return False
        if self.last_attempt is not None and time.monotonic()-self.last_attempt < 15:
            return False
        if not session_open(now):
            return False
        quote_at, chain_at = inputs.quote.source_at, inputs.chain.received_at
        if (quote_at is None or chain_at is None or
                not 0 <= (now-quote_at).total_seconds() <= 15 or
                not 0 <= (now-chain_at).total_seconds() <= 15 or not self.catalog.fresh(now)):
            self.error = 'Fresh index quote, chain receipt and contract metadata required.'
            return False
        # Capture only selected primitive inputs; cached models are never mutated.
        seed = dict(expiry=inputs.chain.expiry, spot=inputs.quote.spot,
                    symbol=symbol,
                    context={'index_source_at': quote_at.isoformat(), 'chain_received_at': chain_at.isoformat(),
                        'chain_source_at': inputs.chain.source_at.isoformat() if getattr(inputs.chain, 'source_at', None) else None,
                        'selection_at': now.isoformat(), 'index_spot': inputs.quote.spot,
                        'chain_expiry': inputs.chain.expiry, 'symbol': symbol},
                    rows=[dict(strike=r.strike, CE=r.ce_security_id, PE=r.pe_security_id) for r in inputs.chain.rows])
        self.last_attempt = time.monotonic()
        self.task = asyncio.create_task(self.sample(seed, now))
        return True

    def select(self, seed, now):
        symbol = seed.get('symbol', 'NIFTY')
        if symbol not in EXCHANGES:
            raise ValueError('Unsupported index')
        rows = {r['strike']: r for r in seed['rows']}
        if len(rows) != len(seed['rows']):
            raise ValueError('Duplicate seed strikes')
        strikes = sorted(rows)
        if not strikes or not numeric(seed['spot']):
            raise ValueError('Invalid selection inputs')
        index = min(range(len(strikes)), key=lambda i: abs(strikes[i]-seed['spot']))
        chosen = strikes[max(0, index-1):index+2]
        if len(chosen) != 3:
            raise ValueError('Incomplete ATM neighbourhood')
        contracts = []
        # Resolve by full economic identity; ambiguous multiple IDs never pick a winner.
        for strike in chosen:
            for side in ('CE', 'PE'):
                matches = [r for r in self.catalog.records.values() if r['symbol'] == symbol and r['instrument'] == 'OPTIDX'
                    and r['expiry'] == seed['expiry'] and r['side'] == side
                    and float(r['strike']) == strike]
                if len(matches) != 1:
                    raise ValueError('Ambiguous contract identity')
                if rows[strike][side] != matches[0]['security_id']:
                    raise ValueError('Chain identity differs from catalog')
                match = self.catalog.match(matches[0]['security_id'], seed['expiry'], strike, side, now,
                    symbol=symbol)
                if match is None:
                    raise ValueError('Contract metadata unavailable')
                contracts.append({k: match[k] for k in IDENTITY})
        future = self.catalog.near_future(now, symbol=symbol)
        if future is None:
            raise ValueError('Future identity unavailable')
        contracts.append({k: future[k] for k in IDENTITY})
        return contracts

    async def save(self, kind, payload, now):
        # Await the actual transaction, not queue acceptance, before using a new cohort.
        text = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False)
        await asyncio.to_thread(self.evidence.write, kind, text, now.isoformat())

    async def sample(self, seed, now):
        if not self.enabled or self.evidence.task is None or not self.evidence.pilot_active(now):
            return
        try:
            if not session_open(utcnow()) or not 0 <= (utcnow()-now).total_seconds() <= 15:
                raise ValueError('Seed observation expired')
            today = now.astimezone(IST).date().isoformat()
            if not self.catalog.fresh(now):
                raise ValueError('Catalog stale')
            symbol = seed.get('symbol', 'NIFTY')
            if symbol not in EXCHANGES:
                raise ValueError('Unsupported index')
            selected = self.select(seed, now)
            if self.cohorts[symbol] is None or self.cohorts[symbol]['session_date'] != today:
                cohort_kind = 'QUOTE_COHORT' if symbol == 'NIFTY' else f'QUOTE_COHORT_{symbol}'
                prior = await asyncio.to_thread(self.evidence.latest, cohort_kind)
                if prior and (timestamp(prior['known_at']) is None or timestamp(prior['known_at']) > now):
                    raise ValueError('Cohort observation clock regressed')
                if prior and prior['payload'].get('session_date', '') > today:
                    raise ValueError('Cohort clock regressed')
                restored = prior['payload'] if prior and prior['payload'].get('session_date') == today else None
                if restored and restored.get('symbol', 'NIFTY') != symbol:
                    raise ValueError('Retained cohort index mismatch')
                if restored is not None:
                    self.cohorts[symbol] = restored
                else:
                    proposed = dict(session_date=today, symbol=symbol, contracts=selected,
                        selection_context=seed.get('context'),
                        metadata_observed_at=self.catalog.observed_at.isoformat(),
                        source_sha256=self.catalog.file_hash, scope='DAILY_RESEARCH_COHORT_NOT_PAPER_POSITIONS')
                    await self.save(cohort_kind, proposed, now)
                    self.cohorts[symbol] = proposed
            frozen = self.cohorts[symbol]['contracts']
            if (not isinstance(frozen, list) or len(frozen) != 7 or
                    len({r['security_id'] for r in frozen}) != 7 or
                    sum(r['instrument'] == 'FUTIDX' for r in frozen) != 1 or
                    any(r.get('symbol') != symbol for r in frozen) or
                    any((r.get('exchange'), r.get('segment')) != EXCHANGES[symbol] for r in frozen)):
                raise ValueError('Invalid retained cohort')
            for record in frozen:
                current = self.catalog.records.get(catalog_key(record['exchange'], record['security_id']))
                if current is None or any(record[k] != current[k] for k in IDENTITY):
                    raise ValueError('Retained contract identity changed')
            contracts = {r['security_id']: r for r in frozen+selected}
            if len(contracts) > 14:
                raise ValueError('Capture batch exceeds bound')
            # This helper shares the existing broker client, auth gate and global quote pacer.
            async with asyncio.timeout(20):
                exchange, segment = EXCHANGES[symbol]
                if segment == 'NSE_FNO':
                    batch = await self.provider.evidence_quotes(sorted(contracts))
                else:
                    batch = await self.provider.evidence_quotes(sorted(contracts), segment=segment)
            received = utcnow()
            if (not session_open(received) or not 0 <= (received-now).total_seconds() <= 15 or
                    not self.catalog.fresh(received)):
                raise ValueError('Quote response outside capture window')
            await self.save('EXACT_QUOTES', dict(source_kind='SAMPLED_REST', provider='dhan',
                symbol=symbol, exchange=exchange, segment=segment,
                cohort_date=today, contract_metadata=list(contracts.values()),
                selection_context=seed.get('context'),
                metadata_observed_at=self.catalog.observed_at.isoformat(), source_sha256=self.catalog.file_hash,
                quotes=batch, book_source_time_verified=False, trade_prints=False,
                historical_lot_validity_verified=False, tick_units_verified=False,
                calendar_scope='ANNUAL_SCHEDULE_ONLY', market_paper_qualified=False), received)
            self.samples += 1
            self.last_saved = received.isoformat()
            self.error = None
        except asyncio.CancelledError:
            raise
        except Exception:
            self.evidence.failure(now)
            self.error = 'Exact-contract capture blocked by data, identity, source or storage checks.'

    def status(self):
        return dict(enabled=self.enabled, busy=bool(self.task and not self.task.done()),
            samples_this_process=self.samples, last_saved_at=self.last_saved, error=self.error,
            cohort_date=self.cohort['session_date'] if self.cohort else None,
            cohort_dates={symbol: cohort['session_date'] if cohort else None
                          for symbol, cohort in self.cohorts.items()},
            minimum_seconds=15, autonomous_polling=False, book_source_time_verified=False,
            trade_prints=False, market_paper_qualified=False)

    async def close(self):
        if self.task:
            # A single bounded broker request/transaction may be in flight. Drain it so
            # cancellation cannot race a thread-backed durable cohort write on shutdown.
            await self.task
            self.task = None

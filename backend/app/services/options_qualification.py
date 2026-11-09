"""Per-index observation gaps, not permission to trade or certification of feeds."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import math
from app.services.market_data import IST

SYMBOLS = ('NIFTY', 'BANKNIFTY', 'SENSEX')


def positive(value):
    try:
        return type(value) in (int, float) and math.isfinite(value) and value > 0
    except OverflowError:
        return False


def source_time(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, TypeError, AttributeError):
        return None


def metadata_price(value):
    if type(value) not in (str, int, float):
        return False
    try:
        parsed = Decimal(str(value))
        return parsed.is_finite() and parsed > 0
    except (ValueError, InvalidOperation):
        return False


def new_qualification():
    return {symbol: dict(symbol=symbol, option_observations=0, future_context_observations=0,
                         unclassified_observations=0, incomplete_contract_identity=0,
                         missing_book_source_time=0, stale_or_future_book_source_time=0,
                         unverified_book_clock_semantics=0, missing_top_quantities=0,
                         invalid_top_prices=0, missing_lot_size=0, missing_tick_units=0)
            for symbol in SYMBOLS}


def observe_qualification(indexes, metadata, quotes, known):
    """Called only after whole-batch identity validation in the bounded audit."""
    unassigned = 0
    by_id = {row['security_id']: row for row in metadata}
    for quote in quotes:
        contract = by_id[quote['security_id']]
        symbol = contract.get('symbol')
        if not isinstance(symbol, str) or symbol not in indexes:
            unassigned += 1
            continue
        result = indexes[symbol]
        if contract.get('instrument') == 'FUTIDX':
            result['future_context_observations'] += 1
            continue
        if contract.get('instrument') != 'OPTIDX':
            result['unclassified_observations'] += 1
            continue
        result['option_observations'] += 1
        expected = ('BSE', 'BSE_FNO') if symbol == 'SENSEX' else ('NSE', 'NSE_FNO')
        try:
            expiry = date.fromisoformat(contract.get('expiry'))
            expiry_ok = expiry >= known.astimezone(IST).date()
        except (ValueError, TypeError):
            expiry_ok = False
        identity_ok = (contract.get('exchange'), contract.get('segment')) == expected
        identity_ok = identity_ok and contract.get('side') in ('CE', 'PE') and metadata_price(contract.get('strike')) and expiry_ok
        underlying = contract.get('underlying_security_id')
        identity_ok = identity_ok and isinstance(underlying, str) and 0 < len(underlying) <= 32 and underlying.isascii() and underlying.isdigit() and int(underlying) > 0
        result['incomplete_contract_identity'] += not identity_ok
        lot = contract.get('lot_size')
        result['missing_lot_size'] += type(lot) is not int or not 0 < lot <= 100000
        result['missing_tick_units'] += not metadata_price(contract.get('tick_size_inr'))
        book_at = source_time(quote.get('book_source_at'))
        result['missing_book_source_time'] += book_at is None
        result['stale_or_future_book_source_time'] += book_at is not None and not 0 <= (known-book_at).total_seconds() <= 5
        # A recorded declaration is inspected separately from presence/freshness.
        # It cannot independently establish provider clock semantics.
        result['unverified_book_clock_semantics'] += quote.get('book_source_time_verified') is not True
        depth = quote.get('displayed_depth')
        depth = depth if isinstance(depth, dict) else {}
        tops = []
        for side in ('buy', 'sell'):
            levels = depth.get(side)
            tops.append(levels[0] if isinstance(levels, list) and levels and isinstance(levels[0], dict) else {})
        result['missing_top_quantities'] += any(type(row.get('quantity')) is not int or row['quantity'] <= 0 for row in tops)
        bid, ask = (row.get('price') for row in tops)
        result['invalid_top_prices'] += not (positive(bid) and positive(ask) and bid < ask)
    return unassigned


def qualification_report(indexes, unassigned, partial):
    rows = []
    for symbol in SYMBOLS:
        counts = dict(indexes[symbol])
        observed = counts['option_observations'] > 0
        reasons = []
        if not observed:
            reasons.append('NO_OPTION_OBSERVATIONS')
        for field, reason in (
            ('incomplete_contract_identity', 'CONTRACT_IDENTITY_INCOMPLETE'),
            ('missing_book_source_time', 'BOOK_SOURCE_TIME_MISSING'),
            ('stale_or_future_book_source_time', 'BOOK_SOURCE_TIME_STALE_OR_FUTURE'),
            ('unverified_book_clock_semantics', 'BOOK_CLOCK_SEMANTICS_UNVERIFIED'),
            ('missing_top_quantities', 'DISPLAYED_QUANTITIES_UNAVAILABLE'),
            ('invalid_top_prices', 'DISPLAYED_PRICES_INVALID'),
            ('missing_lot_size', 'LOT_SIZE_UNAVAILABLE'),
            ('missing_tick_units', 'TICK_UNITS_UNAVAILABLE')):
            if counts[field]: reasons.append(reason)
        reasons += ['HISTORICAL_CONTRACT_RULES_UNVERIFIED', 'INDEPENDENT_FEED_VALIDATION_INCOMPLETE',
                    'MARKET_RISK_ENGINE_UNQUALIFIED', 'STRATEGY_VALIDATION_INCOMPLETE']
        if partial: reasons.insert(0, 'PARTIAL_AUDIT')
        rows.append(dict(**counts, state='DATA_BLOCKED', data_observed=observed,
                         reason_codes=reasons, market_entry_qualified=False))
    return dict(schema='options-observation-gaps-v1', indexes=rows, unassigned_observations=unassigned,
                partial=partial, live_order_execution=False,
                note='Counts describe recorded option samples, not current market readiness. Futures do not count as option evidence. Trade time and receipt time never substitute for book source time. Synthetic practice is excluded.')

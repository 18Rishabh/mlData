"""Pure, single-snapshot hypothetical fills; no persistence or broker operations."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation


def number(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError('Invalid numeric input') from None
    if not result.is_finite() or result < 0:
        raise ValueError('Finite nonnegative value required')
    return result


@dataclass(frozen=True)
class Quote:
    security_id: str
    symbol: str
    expiry: str
    option_side: str
    source_at: datetime
    received_at: datetime
    bid: str
    ask: str
    bid_quantity: int
    ask_quantity: int


def simulate(intent, quote, *, submitted_at, now, latency_ms, max_age_ms,
             adverse_slippage, fee_per_unit):
    """One order, one quote. All assumptions mandatory; not an execution engine.

    Only marketable limits fill. Round displayed size down to supplied whole lots.
    A replay engine must prevent consuming the same displayed liquidity repeatedly.
    """
    intent.payload()
    for value in (submitted_at, now, quote.source_at, quote.received_at):
        if not isinstance(value, datetime) or value.utcoffset() is None:
            raise ValueError('Timezone-aware timestamps required')
    if type(latency_ms) is not int or latency_ms < 0 or type(max_age_ms) is not int or max_age_ms <= 0:
        raise ValueError('Invalid timing assumptions')
    slippage, fee = number(adverse_slippage), number(fee_per_unit)
    result = {'mode': 'PAPER', 'status': 'UNFILLED', 'quantity': 0,
              'remaining': intent.quantity, 'price': None, 'fee': '0'}
    def unfilled(reason):
        return {**result, 'reason': reason}
    if any(getattr(intent, k) != getattr(quote, k) for k in ('security_id', 'symbol', 'expiry', 'option_side')):
        return unfilled('CONTRACT_MISMATCH')
    if not submitted_at <= quote.source_at <= quote.received_at <= now:
        return unfilled('INVALID_OR_PREORDER_QUOTE_TIME')
    if quote.source_at < submitted_at + timedelta(milliseconds=latency_ms):
        return unfilled('LATENCY_NOT_ELAPSED')
    if now-quote.source_at > timedelta(milliseconds=max_age_ms):
        return unfilled('STALE_QUOTE')
    try:
        bid, ask = number(quote.bid), number(quote.ask)
    except ValueError:
        return unfilled('INVALID_QUOTE')
    if bid <= 0 or ask <= 0 or bid > ask:
        return unfilled('INVALID_QUOTE')
    quantity = quote.ask_quantity if intent.action == 'BUY' else quote.bid_quantity
    if type(quantity) is not int or quantity < 0:
        return unfilled('SIZE_UNAVAILABLE')
    price = ask+slippage if intent.action == 'BUY' else bid-slippage
    limit = number(intent.limit_price)
    if price <= 0 or (price > limit if intent.action == 'BUY' else price < limit):
        return unfilled('LIMIT_NOT_MARKETABLE')
    filled = min(intent.quantity, quantity // intent.lot_size * intent.lot_size)
    if not filled:
        return unfilled('INSUFFICIENT_DISPLAYED_SIZE')
    return {**result, 'status': 'FILLED' if filled == intent.quantity else 'PARTIAL',
            'quantity': filled, 'remaining': intent.quantity-filled,
            'price': str(price), 'fee': str(fee*filled), 'reason': 'HYPOTHETICAL_TOP_OF_BOOK'}

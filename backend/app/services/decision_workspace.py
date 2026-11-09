"""Read-only projection of closed-bar evidence; never authorizes an order.

Identity covers evidence and eligibility, not delivery time. This is not a durable
position ledger or a calibrated prediction model.
"""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math

from app.services.options_decision import market_options_readiness

VERSION = 'index-decision-v1'
SYMBOLS = ('NIFTY', 'BANKNIFTY', 'SENSEX')


def stamp(value):
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, TypeError, AttributeError):
        return None


def score(value):
    return value if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100 else None


def build_decision(*, symbol, source_symbol, provider, snapshot_id, quality, view, watch, now):
    """No requests, persistence, news inference, or renormalization of missing inputs."""
    def fresh(value, seconds):
        parsed = stamp(value)
        return parsed is not None and -5 <= (now-parsed).total_seconds() <= seconds

    quote = stamp(getattr(quality, 'quote_source_at', None))
    receipt = stamp(getattr(quality, 'chain_received_at', None))
    closed = stamp(view.get('as_of'))
    reasons = []
    if symbol not in SYMBOLS:
        reasons.append('UNSUPPORTED_INDEX')
    if source_symbol != symbol:
        reasons.append('INDEX_IDENTITY_MISMATCH')
    if provider not in ('dhan', 'upstox'):
        reasons.append('LIVE_PROVIDER_REQUIRED')
    if getattr(quality, 'usable_for_analysis', False) is not True:
        reasons.append('INPUT_QUALITY_INCOMPLETE')
    if not fresh(quote, 15):
        reasons.append('QUOTE_SOURCE_STALE_OR_MISSING')
    if not fresh(receipt, 15):
        reasons.append('CHAIN_RECEIPT_STALE_OR_MISSING')
    if view.get('status') != 'READY' or not fresh(closed, 90) or (closed and closed > now):
        reasons.append('CLOSED_BAR_EVIDENCE_UNAVAILABLE')
    available = not reasons
    scores = {key: score(view.get(key)) if available else None
              for key in ('bullish_score', 'bearish_score', 'coverage')}
    # Inconsistent evidence budgets must not appear as valid directional scores.
    if any(v is None for v in scores.values()) or (
            scores['bullish_score'] + scores['bearish_score'] > scores['coverage']):
        scores = dict.fromkeys(scores)
    signal = watch.get('signal') if available and fresh(watch.get('as_of'), 15) else None
    signal = signal if signal in ('CE WATCH', 'PE WATCH') else 'WAIT'
    capability = market_options_readiness()
    deadlines = [value + timedelta(seconds=seconds) for value, seconds in
                 ((quote, 15), (receipt, 15), (closed, 90)) if value]
    decision = {
        'schema': VERSION, 'symbol': symbol, 'provider': provider,
        'snapshot_id': snapshot_id, 'state': capability['state'],
        'action': 'WAIT', 'eligible': False,
        'data_state': 'AVAILABLE' if available else 'UNAVAILABLE',
        'reason_codes': reasons + capability['reason_codes'],
        'quote_source_at': quote.isoformat() if quote else None,
        'chain_received_at': receipt.isoformat() if receipt else None,
        'closed_bar_at': closed.isoformat() if closed else None,
        'valid_until': min(deadlines).isoformat() if available and deadlines else None,
        'technical': {'rule_version': view.get('version'), **scores,
                      'watch': signal, 'watch_at': watch.get('as_of') if signal != 'WAIT' else None,
                      'note': 'Experimental technical evidence, not win probability. Missing inputs are not reweighted.'},
        'news': {'state': 'NOT_INTEGRATED', 'score': None,
                 'note': 'Headlines remain context; sentiment is not included in this decision score.'},
        'contract': None, 'entry': None, 'stop_loss': None, 'targets': None,
        'position': {'state': 'UNVERIFIED', 'hold_available': False, 'exit_available': False},
        'risk_plan': None, 'probability': None, 'live_order_execution': False,
    }
    # JSON projection is immutable by convention; caller receives a new object.
    encoded = json.dumps(decision, sort_keys=True, separators=(',', ':'), default=str, allow_nan=False)
    decision['decision_id'] = sha256(encoded.encode()).hexdigest()[:24]
    decision['evaluated_at'] = now.isoformat()
    return decision

"""Deterministic long-option demo. No broker, persistent market account or messaging dependency."""
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from hashlib import sha256
import json
import math

from app.services.market_data import IST

VERSION = 'synthetic-long-option-v1'
SCENARIOS = {
    'target': 'Target reached', 'stop_gap': 'Gap through premium stop',
    'iv_crush': 'Index rises, CE premium falls', 'wide_spread': 'Wide spread blocks entry',
    'stale': 'Stale book blocks entry', 'missing_bid': 'Bid disappears after entry',
    'risk_cap': 'One lot exceeds risk budget', 'restart_gap': 'Restart and monitoring gap',
    'expiry_day': 'Expiry-day contract blocked', 'cooldown': 'Loss cooldown blocks re-entry',
}
DEFAULTS = dict(capital=100000, per_trade_risk=600, daily_loss_limit=1000,
    max_debit_pct=20, max_entries=3, cooldown_seconds=300,
    fee_bps=10, flat_fee_per_order=20, slippage_bps=5, max_spread_pct=3)


def dec(value):
    return Decimal(str(value))


def money(value):
    return float(value.quantize(Decimal('.01')))


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULTS):
        raise ValueError('Explicit complete simulation assumptions required.')
    bounds = {'capital': (100, 10000000), 'per_trade_risk': (1, 100000),
        'daily_loss_limit': (1, 1000000), 'max_debit_pct': (1, 100),
        'max_entries': (1, 20), 'cooldown_seconds': (0, 3600),
        'fee_bps': (0, 100), 'flat_fee_per_order': (0, 500),
        'slippage_bps': (0, 100), 'max_spread_pct': (.01, 10)}
    for key, (low, high) in bounds.items():
        v = value[key]
        if type(v) not in (int, float) or not math.isfinite(v) or not low <= v <= high:
            raise ValueError('Invalid simulation assumption: ' + key)
    if any(type(value[k]) is not int for k in ('max_entries', 'cooldown_seconds')):
        raise ValueError('Entry cap and cooldown must be integers.')
    if not value['per_trade_risk'] <= value['daily_loss_limit'] <= value['capital']:
        raise ValueError('Risk must fit the daily limit and virtual capital.')
    return deepcopy(value)


def fee(notional, config):
    return notional * dec(config['fee_bps']) / 10000 + dec(config['flat_fee_per_order'])


def tick_price(price, slip_bps, tick, buying):
    value = dec(price) * (1 + dec(slip_bps) / 10000 * (1 if buying else -1))
    return (value / dec(tick)).to_integral_value(rounding=ROUND_CEILING if buying else ROUND_FLOOR) * dec(tick)


def new_account(config):
    return {'version': VERSION, 'config': validate(config), 'cash': config['capital'],
        'realized_pnl': 0, 'losses_consumed': 0, 'entries': 0, 'cooldown_until': None,
        'position': None, 'pending': None, 'closed': [], 'events': [], 'last_at': None,
        'data_block': None, 'classification': 'SYNTHETIC_TEST', 'live_order_execution': False}


def event(state, at, kind, text, **values):
    state['events'].append(dict(at=at.isoformat(), kind=kind, text=text, **values))


def book_issues(quote, now):
    reasons = []
    for key in ('book_source_at', 'received_at'):
        try:
            at = datetime.fromisoformat(quote[key])
            if at.utcoffset() is None or not 0 <= (now-at).total_seconds() <= 5:
                reasons.append('Book timestamp is stale or future.')
        except (ValueError, TypeError, KeyError):
            reasons.append('Book timestamp unavailable.')
    for key in ('bid', 'ask', 'bid_quantity', 'ask_quantity'):
        v = quote.get(key)
        if type(v) not in (int, float) or not math.isfinite(v) or v <= 0:
            reasons.append('Two-sided book or quantity unavailable.')
    for key in ('bid_quantity', 'ask_quantity'):
        if type(quote.get(key)) is not int:
            reasons.append('Whole-unit displayed quantity required.')
    if not reasons and quote['ask'] < quote['bid']:
        reasons.append('Crossed book.')
    return reasons


def entry_plan(state, contract, quote, at, stop=102, target=156):
    c = state['config']
    issues = book_issues(quote, at)
    if state['last_at'] and at < datetime.fromisoformat(state['last_at']):
        issues.append('Decision processing time moved backwards.')
    if quote.get('security_id') != contract.get('security_id'):
        issues.append('Exact contract book required.')
    if contract.get('source') != 'SYNTHETIC' or not contract.get('security_id', '').startswith('SYN-'):
        issues.append('Only fabricated contracts are accepted in this demo.')
    if contract.get('side') not in ('CE', 'PE') or contract.get('expiry', '') <= at.date().isoformat():
        issues.append('Expiry day or expired contract blocked.')
    lot, tick = contract.get('lot_size'), contract.get('tick_size')
    if type(lot) is not int or not 0 < lot <= 100000 or type(tick) not in (int, float) or not math.isfinite(tick) or tick <= 0:
        issues.append('Contract lot/tick unavailable.')
    if state['entries'] >= c['max_entries']:
        issues.append('Daily entry cap reached.')
    if state['position'] or state['pending']:
        issues.append('An option position or entry is already reserved.')
    if state['cooldown_until'] and at < datetime.fromisoformat(state['cooldown_until']):
        issues.append('Loss cooldown active.')
    remaining = max(0, c['daily_loss_limit'] - state['losses_consumed'])
    if remaining <= 0:
        issues.append('Daily loss budget exhausted.')
    if issues:
        return {'eligible': False, 'reasons': list(dict.fromkeys(issues)), 'risk': None}
    spread = 100 * (quote['ask']-quote['bid']) / ((quote['ask']+quote['bid'])/2)
    if spread > c['max_spread_pct']:
        return {'eligible': False, 'reasons': ['Spread exceeds the configured maximum.'], 'risk': None}
    entry = tick_price(quote['ask'], c['slippage_bps'], tick, True)
    exit_stop = tick_price(stop, c['slippage_bps'], tick, False)
    exit_target = tick_price(target, c['slippage_bps'], tick, False)
    if not 0 < exit_stop < entry < exit_target:
        return {'eligible': False, 'reasons': ['Premium stop/entry/target ordering invalid.'], 'risk': None}
    flat = dec(c['flat_fee_per_order'])
    rate = dec(c['fee_bps']) / 10000
    risk_budget = min(dec(c['per_trade_risk']), dec(remaining))
    unit_risk = entry-exit_stop + rate*(entry+exit_stop)
    max_debit = min(dec(state['cash'])-flat, dec(c['capital'])*dec(c['max_debit_pct'])/100)
    limits = [(risk_budget-2*flat)/(unit_risk*lot), (max_debit-flat)/(entry*(1+rate)*lot), dec(quote['ask_quantity'])/lot]
    lots = max(0, int(min(limits).to_integral_value(rounding=ROUND_FLOOR)))
    if lots == 0:
        return {'eligible': False, 'reasons': ['NO SIZE: one whole lot does not fit risk, cash or displayed ask capacity.'], 'risk': None}
    quantity = lot*lots
    debit = entry*quantity+fee(entry*quantity, c)
    risk = debit - (exit_stop*quantity-fee(exit_stop*quantity, c))
    reward = exit_target*quantity-fee(exit_target*quantity, c)-debit
    if reward <= 0:
        return {'eligible': False, 'reasons': ['Costs consume the intended premium reward.'], 'risk': None}
    return {'eligible': True, 'reasons': ['Fabricated contract, book and risk gates pass.'],
        'risk': {'lots': lots, 'quantity': quantity, 'entry': float(entry), 'stop': stop, 'target': target,
            'planned_loss': money(risk), 'planned_reward': money(reward), 'net_rr': round(float(reward/risk), 3),
            'premium_debit_with_entry_cost': money(debit), 'remaining_daily_budget': remaining,
            'note': 'Illustrative fees and sampled fills. Planned stop loss is not guaranteed.'}}


def request_entry(state, contract, quote, at, *, stop=102, target=156):
    result = deepcopy(state)
    plan = entry_plan(result, contract, quote, at, stop, target)
    if plan['eligible']:
        result['pending'] = dict(contract=deepcopy(contract), created_at=at.isoformat(),
            expires_at=(at+timedelta(seconds=30)).isoformat(), max_entry=quote['ask']*1.01,
            risk=plan['risk'])
        event(result, at, 'RESERVED', 'Virtual entry reserved; requires a later qualified observation.', risk=plan['risk'])
    else:
        event(result, at, 'BLOCKED', '; '.join(plan['reasons']))
    return result, plan


def step(state, quote, at, gap=False):
    result = deepcopy(state)
    if result['last_at'] and at <= datetime.fromisoformat(result['last_at']):
        event(result, at, 'IGNORED', 'Duplicate or out-of-order processing time; state not repriced.')
        return result
    result['last_at'] = at.isoformat()
    p = result['position']
    if gap:
        result['pending'] = None
        result['data_block'] = 'Monitoring gap; no retrospective entry or exit fill.'
        if p:
            p.update(mark=None, exit_reason='MONITORING_GAP')
        event(result, at, 'GAP', result['data_block'])
        return result
    pending = result['pending']
    if pending:
        created = datetime.fromisoformat(pending['created_at'])
        if at > datetime.fromisoformat(pending['expires_at']):
            result['pending'] = None
            event(result, at, 'UNFILLED', 'Entry validity window expired.')
        elif at > created:
            contract = pending['contract']
            if quote.get('security_id') != contract['security_id'] or book_issues(quote, at):
                event(result, at, 'BLOCKED', 'Pending entry lacks a qualified exact-contract book.')
            else:
                book_at = datetime.fromisoformat(quote['book_source_at'])
                if book_at <= created:
                    event(result, at, 'BLOCKED', 'Cached book predates decision; no later fill evidence.')
                    return result
                if quote['ask'] > pending['max_entry']:
                    result['pending'] = None
                    event(result, at, 'UNFILLED', 'Premium moved beyond the frozen entry limit.')
                    return result
                # Recheck risk/cash/capacity at the actual later quote; cannot increase reserved size.
                result['pending'] = None
                plan = entry_plan(result, contract, quote, at, pending['risk']['stop'], pending['risk']['target'])
                if not plan['eligible']:
                    event(result, at, 'UNFILLED', '; '.join(plan['reasons']))
                    return result
                risk = plan['risk']
                risk['lots'] = min(risk['lots'], pending['risk']['lots'])
                quantity = risk['lots']*contract['lot_size']
                entry = dec(risk['entry'])
                debit = entry*quantity+fee(entry*quantity, result['config'])
                result['cash'] = money(dec(result['cash'])-debit)
                result['entries'] += 1
                result['position'] = dict(contract=contract, quantity=quantity, entry=float(entry), debit=float(debit),
                    stop=risk['stop'], target=risk['target'], opened_at=at.isoformat(),
                    last_book_at=quote['book_source_at'],
                    time_exit=(at+timedelta(minutes=20)).isoformat(), mark=quote['bid'], exit_reason=None)
                event(result, at, 'ENTRY', 'Assumed later-ask virtual fill; no actual exchange fill.', quantity=quantity, price=float(entry))
        return result
    if not p:
        return result
    if quote.get('security_id') != p['contract']['security_id']:
        p['mark'] = None
        result['data_block'] = 'Different contract; original position remains unresolved.'
        event(result, at, 'DATA_BLOCKED', result['data_block'])
        return result
    if book_issues(quote, at):
        p['mark'] = None
        result['data_block'] = 'Unqualified book; missing mark is not zero.'
        if at >= datetime.fromisoformat(p['time_exit']):
            p['exit_reason'] = p['exit_reason'] or 'TIME_EXIT'
        event(result, at, 'DATA_BLOCKED', result['data_block'])
        return result
    if datetime.fromisoformat(quote['book_source_at']) <= datetime.fromisoformat(p['last_book_at']):
        p['mark'] = None
        result['data_block'] = 'Book did not advance beyond the last qualified observation.'
        return result
    result['data_block'] = None
    p['last_book_at'] = quote['book_source_at']
    p['mark'] = quote['bid']
    reason = p['exit_reason'] or ('STOP' if quote['bid'] <= p['stop'] else 'TARGET' if quote['bid'] >= p['target']
        else 'TIME_EXIT' if at >= datetime.fromisoformat(p['time_exit']) else None)
    if reason:
        p['exit_reason'] = reason
        if quote['bid_quantity'] < p['quantity']:
            event(result, at, 'EXIT_PENDING', 'Displayed bid capacity is insufficient; no partial fill assumed.')
            return result
        raw = min(quote['bid'], p['target']) if reason == 'TARGET' else quote['bid']
        price = tick_price(raw, result['config']['slippage_bps'], p['contract']['tick_size'], False)
        proceeds = price*p['quantity']-fee(price*p['quantity'], result['config'])
        pnl = proceeds-dec(p['debit'])
        result['cash'] = money(dec(result['cash'])+proceeds)
        result['realized_pnl'] = money(dec(result['realized_pnl'])+pnl)
        result['losses_consumed'] = money(dec(result['losses_consumed'])+max(Decimal(0), -pnl))
        if pnl < 0:
            result['cooldown_until'] = (at+timedelta(seconds=result['config']['cooldown_seconds'])).isoformat()
        result['closed'].append(dict(**p, exit=float(price), exit_at=at.isoformat(), pnl=money(pnl), reason=reason))
        result['position'] = None
        event(result, at, 'EXIT', 'Assumed later-bid virtual exit; gap losses can exceed the planned stop.', reason=reason, price=float(price), pnl=money(pnl))
    else:
        event(result, at, 'MARK', 'Qualified synthetic bid observation; no fill assumed.', price=quote['bid'])
    return result


def simulate(side, scenario, config):
    if side not in ('CE', 'PE') or scenario not in SCENARIOS:
        raise ValueError('Choose a supported side and demo scenario.')
    if scenario == 'iv_crush' and side != 'CE':
        raise ValueError('The index-rises/CE-falls scenario is defined for CE only.')
    base = datetime(2026, 1, 12, 9, 50, tzinfo=IST)
    contract = dict(symbol='SYNTH-NIFTY', security_id='SYN-'+side+'-1', side=side, strike=24000,
        expiry='2026-01-13', lot_size=25, tick_size=.05, source='SYNTHETIC')
    if scenario == 'expiry_day':
        contract['expiry'] = base.date().isoformat()
    def quote(at, bid=119, ask=120, **kw):
        return dict(security_id=contract['security_id'], bid=bid, ask=ask, bid_quantity=500,
            ask_quantity=500, book_source_at=at.isoformat(), received_at=at.isoformat(), **kw)
    q0 = quote(base)
    if scenario == 'wide_spread':
        q0['ask'] = 140
    if scenario == 'stale':
        q0['book_source_at'] = (base-timedelta(seconds=40)).isoformat()
    state = new_account(config)
    if scenario == 'risk_cap':
        state['losses_consumed'] = config['daily_loss_limit']-1
    state, plan = request_entry(state, contract, q0, base)
    observations = [dict(at=base.isoformat(), bid=q0['bid'], ask=q0['ask'], equity=config['capital'], event='DECISION')]
    restored = False
    if plan['eligible']:
        path = [(3, 119, 120, False), (8, 132, 133, False), (13, 157, 158, False)]
        if scenario in ('stop_gap', 'cooldown'):
            path[-1] = (13, 90, 91, False)
        if scenario == 'iv_crush':
            path[-1] = (13, 95, 96, False)
        if scenario == 'missing_bid':
            path[-1] = (1300, None, 120, False)
        if scenario == 'restart_gap':
            path = [(3, 119, 120, False), (100, 115, 116, True), (103, 115, 116, False)]
        for seconds, bid, ask, gap in path:
            at = base+timedelta(seconds=seconds)
            if scenario == 'restart_gap' and gap:
                state = json.loads(json.dumps(state, allow_nan=False))
                restored = True
            book = quote(at, bid, ask)
            state = step(state, book, at, gap)
            position = state['position']
            mark = position['mark'] if position else None
            equity = money(dec(state['cash'])+dec(mark)*position['quantity']) if position and mark is not None else None if position else state['cash']
            observations.append(dict(at=at.isoformat(), bid=bid, ask=ask, equity=equity, event=state['events'][-1]['kind'], gap_before=gap))
        if scenario == 'cooldown':
            at = base+timedelta(seconds=20)
            state, _ = request_entry(state, contract, quote(at), at)
    latest = observations[-1]['equity']
    run_id = sha256(json.dumps([VERSION, side, scenario, config], sort_keys=True).encode()).hexdigest()[:20]
    return dict(schema=VERSION, run_id=run_id, classification='SYNTHETIC_TEST', side=side,
        scenario=scenario, scenario_label=SCENARIOS[scenario], contract=contract, assumptions=config,
        plan=plan, account=state, observations=observations, restart_restored=restored,
        marked_equity=latest, net_pnl=round(latest-config['capital'], 2) if latest is not None else None,
        probability=None, score=None, persisted=False, telegram_sent=False, live_order_execution=False,
        note='Fabricated prices, lot size and fees. No strategy evidence, market account or Telegram message. Marks exclude future exit fees; closed P&L includes both sides.')

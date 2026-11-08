"""Persistent, sampled-quote cash paper engine. This module has no broker client."""
import asyncio
from contextlib import closing
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_FLOOR
import json
from pathlib import Path
import sqlite3
import uuid
from threading import Lock
from app.services.equity_research import VERSION, age_ok, finite, watchlist
from app.services.market_data import IST, timestamp, utcnow
from app.services import equity_replay
from app.services.equity_session import POLICY, ENTRY_CUTOFF, EXIT_AFTER, in_cash_window


def dec(value):
    return Decimal(str(value))


def money(value):
    return float(dec(value).quantize(Decimal('0.01')))


def validate_config(config, now):
    if config.get('session_policy') != POLICY:
        raise ValueError('Refresh the dashboard and confirm the current cash continuous-session policy.')
    fields = {'capital': (100, 1e9), 'risk_pct': (.01, 5), 'daily_loss': (1, 1e7),
              'position_pct': (1, 100), 'fee_bps': (0, 100), 'slippage_bps': (0, 100),
              'max_spread_pct': (.01, 5), 'min_turnover': (0, 1e12)}
    result = {}
    for key, (low, high) in fields.items():
        value = config.get(key)
        if not finite(value) or not low <= value <= high:
            raise ValueError(f'Valid {key} is required.')
        result[key] = value
    maximum = config.get('max_positions')
    if type(maximum) is not int or not 1 <= maximum <= 5:
        raise ValueError('Choose 1 to 5 paper positions.')
    if config.get('assumptions_accepted') is not True or config.get('session_confirmed') is not True:
        raise ValueError('Confirm sampled-fill assumptions and this dated session.')
    day = now.astimezone(IST).date()
    if config.get('session_date') != day.isoformat() or day.weekday() >= 5:
        raise ValueError('Confirm today\'s weekday session in IST. Special sessions are unsupported.')
    if result['daily_loss'] > result['capital'] or result['daily_loss'] < result['capital']*result['risk_pct']/100:
        raise ValueError('Daily loss must fit paper capital and at least one planned risk unit.')
    result.update(symbols=watchlist(config.get('symbols')), max_positions=maximum, session_date=day.isoformat(),
                  assumptions_accepted=True, session_confirmed=True, session_policy=POLICY)
    return result


def fresh_quote(row, now):
    quote = row.get('quote') or {}
    bid, ask = quote.get('bid'), quote.get('ask')
    return (age_ok(quote.get('received_at'), now, 15) and age_ok(quote.get('last_trade_at'), now, 15)
            and finite(bid, True) and finite(ask, True) and ask >= bid)


def initial_state(config, now):
    return {'account_id': uuid.uuid4().hex, 'mode': 'RUNNING', 'strategy': VERSION, 'config': config,
            'started_at': now.isoformat(), 'checked_at': None, 'baseline': {}, 'used': [], 'pending': [],
            'positions': [], 'closed': [], 'cash': money(config['capital']), 'realized_pnl': 0,
            'equity': config['capital'], 'unrealized_pnl': 0, 'daily_pnl': 0, 'halt_latched': False,
            'events': [], 'data_status': 'Waiting for first observation; startup establishes a baseline.'}


def simulate(state, snapshot, now):
    """Pure transition: later receipt-time snapshots simulate fills; never historical bars."""
    state = json.loads(json.dumps(state, allow_nan=False))
    cfg = state['config']; day = cfg['session_date']
    start = datetime.combine(datetime.fromisoformat(day).date(), time(9, 15), IST)
    cutoff = start.replace(hour=ENTRY_CUTOFF.hour, minute=ENTRY_CUTOFF.minute)
    end = start.replace(hour=EXIT_AFTER.hour, minute=EXIT_AFTER.minute)
    rows = {r['symbol']: r for r in snapshot.get('items', []) if r.get('symbol') in cfg['symbols']}
    source_ok = snapshot.get('available') is True and snapshot.get('data_kind') == 'BROKER_OBSERVATIONS' and in_cash_window(now)
    state['checked_at'] = now.isoformat()

    def event(kind, symbol, message):
        state['events'].append({'at': now.isoformat(), 'kind': kind, 'symbol': symbol, 'message': message})

    if state.get('strategy') != VERSION or cfg.get('session_policy') != POLICY:
        if state['mode'] != 'REVIEW_REQUIRED':
            event('VERSION_REVIEW', None, 'Older strategy/session policy: entries paused. Existing positions remain visible; current continuous-window exits only.')
        state['mode'] = 'REVIEW_REQUIRED'; state['pending'] = []

    def fee(price, quantity):
        return money(dec(price)*quantity*dec(cfg['fee_bps'])/10000)

    # Exits continue in paused/halted modes. A missing quote cannot fabricate liquidation.
    remaining = []
    for position in state['positions']:
        row = rows.get(position['symbol'], {}); q = row.get('quote') or {}
        if not source_ok or not fresh_quote(row, now):
            position['mark'] = None; remaining.append(position); continue
        if not finite(q.get('bid_quantity')) or q['bid_quantity'] < position['quantity']:
            position['mark'] = None; remaining.append(position); continue
        price = dec(q['bid'])*(1-dec(cfg['slippage_bps'])/10000)
        position['mark'] = money(price)
        reason = 'Requested paper exit' if state.get('exit_requested') else 'Daily loss halt' if state['halt_latched'] else 'Session exit' if now >= end else 'Sampled stop observed' if price <= dec(position['stop']) else 'Sampled target observed' if price >= dec(position['target']) else None
        if reason and timestamp(q['received_at']) <= max(timestamp(position['opened_at']), timestamp(state.get('exit_requested_at')) or timestamp(position['opened_at'])):
            remaining.append(position); continue
        if reason:
            cost = fee(price, position['quantity'])
            proceeds = money(price*position['quantity']-dec(cost))
            pnl = money(dec(proceeds)-dec(position['entry_total']))
            state['cash'] = money(dec(state['cash'])+dec(proceeds))
            state['realized_pnl'] = money(dec(state['realized_pnl'])+dec(pnl))
            state['closed'].append(dict(position, closed_at=now.isoformat(), exit=money(price), pnl=pnl, reason=reason))
            event('PAPER_EXIT', position['symbol'], reason)
        else:
            remaining.append(position)
    state['positions'] = remaining

    def mark_account():
        if any(p.get('mark') is None for p in state['positions']):
            state.update(equity=None, daily_pnl=None, unrealized_pnl=None)
            return
        liquidation = sum((dec(p['mark'])*p['quantity']-dec(fee(p['mark'], p['quantity'])) for p in state['positions']), Decimal(0))
        equity = money(dec(state['cash'])+liquidation)
        state.update(equity=equity, daily_pnl=money(dec(equity)-dec(cfg['capital'])),
                     unrealized_pnl=money(sum((dec(p['mark'])*p['quantity']-dec(fee(p['mark'], p['quantity']))-dec(p['entry_total']) for p in state['positions']), Decimal(0))))

    mark_account()
    if state['daily_pnl'] is not None and state['daily_pnl'] <= -cfg['daily_loss']:
        state['halt_latched'] = True; state['mode'] = 'HALTED'
        event('HALT', None, 'Daily paper loss limit reached. Exits remain monitored.')
    can_enter = (state['mode'] == 'RUNNING' and not state['halt_latched'] and source_ok
                 and start <= now < cutoff and state['daily_pnl'] is not None)
    # An explicit later observation is mandatory; a cached signal quote cannot fill itself.
    pending = []
    for intent in state['pending']:
        row = rows.get(intent['symbol'], {}); q = row.get('quote') or {}
        if not can_enter or now-timestamp(intent['created_at']) > timedelta(seconds=90):
            event('UNFILLED', intent['symbol'], 'Paper intent expired/cancelled without a qualifying later quote.'); continue
        if (not fresh_quote(row, now) or timestamp(q.get('received_at')) <= timestamp(intent['created_at'])
                or row.get('blockers') or (row.get('identity') or {}).get('security_id') != intent['security_id']):
            pending.append(intent); continue
        if (row.get('status') != 'RESEARCH_CANDIDATE' or row.get('spread_pct') is None or row['spread_pct'] > cfg['max_spread_pct']
                or not row.get('signal') or row['signal']['id'] != intent['signal_id'] or not age_ok(row['signal'].get('known_at'), now, 180)):
            event('UNFILLED', intent['symbol'], 'Paper entry evidence no longer qualifies.'); continue
        ask = dec(q['ask'])*(1+dec(cfg['slippage_bps'])/10000)
        if ask > dec(intent['limit']) or q.get('ask_quantity') is None or q['ask_quantity'] < intent['quantity']:
            event('UNFILLED', intent['symbol'], 'Later sampled ask/size did not satisfy the paper limit.'); continue
        quantity = intent['quantity']; total = money(ask*quantity+dec(fee(ask, quantity)))
        if total > state['cash'] or len(state['positions']) >= cfg['max_positions']:
            event('UNFILLED', intent['symbol'], 'Paper funds/capacity changed.'); continue
        state['cash'] = money(dec(state['cash'])-dec(total))
        state['positions'].append(dict(intent, entry=money(ask), entry_total=total, opened_at=now.isoformat(), mark=money(dec(q['bid'])*(1-dec(cfg['slippage_bps'])/10000))))
        event('PAPER_ENTRY', intent['symbol'], 'Assumed all-or-none fill on a later sampled REST quote; not an exchange fill.')
    state['pending'] = pending
    mark_account()
    # Baseline each symbol independently. First observation never replays an old signal.
    for symbol in cfg['symbols']:
        row = rows.get(symbol)
        if not row or not row.get('last_closed_at'):
            continue
        if symbol not in state['baseline']:
            state['baseline'][symbol] = row['last_closed_at']; continue
        signal = row.get('signal')
        if not can_enter or not signal or symbol in state['used'] or timestamp(signal['known_at']) <= timestamp(state['baseline'][symbol]):
            continue
        state['used'].append(symbol)  # One observed attempt per instrument in this dated session.
        q = row.get('quote') or {}; identity = row.get('identity') or {}
        if (row.get('status') != 'RESEARCH_CANDIDATE' or row.get('blockers') or not fresh_quote(row, now)
                or not age_ok(signal.get('known_at'), now, 180) or signal.get('direction') != 'UP'
                or identity.get('verified_date') != day or row.get('spread_pct') is None
                or row['spread_pct'] > cfg['max_spread_pct'] or row.get('average_turnover_20') is None
                or row['average_turnover_20'] < cfg['min_turnover']):
            event('SKIP', symbol, 'Data, trend, turnover, spread or signal-age gate did not pass.'); continue
        if len(state['positions'])+len(state['pending']) >= cfg['max_positions']:
            event('SKIP', symbol, 'Paper position capacity reached.'); continue
        limit = dec(q['ask'])*(1+dec(cfg['slippage_bps'])/10000)
        stop = dec(signal['stop']); loss = limit-stop+limit*dec(cfg['fee_bps'])*2/10000
        if loss <= 0:
            event('SKIP', symbol, 'Invalid paper risk distance.'); continue
        risk = dec(cfg['capital'])*dec(cfg['risk_pct'])/100
        reserved_risk = sum((dec(p['risk_reserved']) for p in state['positions']+state['pending']), Decimal(0))
        remaining_daily = dec(cfg['daily_loss'])+min(dec(state['daily_pnl']), Decimal(0))-reserved_risk
        cash = dec(state['cash'])-sum((dec(p['cash_reserved']) for p in state['pending']), Decimal(0))
        quantity = int(min(risk/loss, remaining_daily/loss, dec(cfg['capital'])*dec(cfg['position_pct'])/100/limit,
                           cash/(limit*(1+dec(cfg['fee_bps'])/10000))).to_integral_value(rounding=ROUND_FLOOR))
        if quantity <= 0:
            event('SKIP', symbol, 'Remaining paper cash/risk budget cannot fund a whole share.'); continue
        state['pending'].append({'symbol': symbol, 'security_id': identity['security_id'], 'signal_id': signal['id'],
                                 'created_at': now.isoformat(), 'quantity': quantity, 'limit': float(limit), 'stop': float(stop),
                                 'target': float(limit+2*(limit-stop)), 'cash_reserved': money(limit*quantity*(1+dec(cfg['fee_bps'])/10000)),
                                 'risk_reserved': money(loss*quantity)})
        event('PAPER_INTENT', symbol, 'Reserved paper risk/cash; waiting for a later quote. Planned stops are not loss guarantees.')
    if now >= end and state['mode'] == 'RUNNING':
        state['mode'] = 'SESSION_ENDED'
    if state['daily_pnl'] is not None and state['daily_pnl'] <= -cfg['daily_loss']:
        state['halt_latched'] = True; state['mode'] = 'HALTED'; state['pending'] = []
    state['data_status'] = snapshot.get('note', 'Observation processed.')
    state['events'] = state['events'][-200:]; state['closed'] = state['closed'][-200:]
    return state


def pause_transition(state, now, exit_positions=False):
    state = json.loads(json.dumps(state, allow_nan=False))
    state['mode'] = 'HALTED' if state['halt_latched'] else 'PAUSED'; state['pending'] = []
    if exit_positions:
        state['exit_requested'] = True
        state['exit_requested_at'] = now.isoformat()
    return state


def observation_transition(state, snapshot, now, recovery=False):
    state = json.loads(json.dumps(state, allow_nan=False))
    if recovery or state.get('checked_at') and now-timestamp(state['checked_at']) > timedelta(seconds=90):
        state['baseline'] = {}; state['pending'] = []
        state['events'].append({'at': now.isoformat(), 'kind': 'RECOVERY_BASELINE', 'symbol': None,
                                'message': 'Pending paper intents discarded; current bars establish a new baseline. Open positions remain monitored.'})
    return simulate(state, snapshot, now)


class EquityPaper:
    def __init__(self, path, source):
        self.path = Path(path); self.source = source; self.task = None; self.error = None
        self.replay_lock = Lock()

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=3)
        db.execute('CREATE TABLE IF NOT EXISTS account (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS observations (id INTEGER PRIMARY KEY, account_id TEXT NOT NULL, at TEXT NOT NULL, payload TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS previous_runs (account_id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        equity_replay.create_table(db)
        return db

    def export_recording(self):
        with closing(self.connect()) as db, db:
            db.execute('BEGIN')
            row = db.execute('SELECT payload FROM account WHERE id=1').fetchone()
            return equity_replay.recording(db, json.loads(row[0]) if row else None)

    def replay_report(self):
        if not self.replay_lock.acquire(blocking=False):
            raise ValueError('A paper replay is already running. Retry after it finishes.')
        try:
            return equity_replay.replay(self.export_recording())
        finally:
            self.replay_lock.release()

    def qualification(self):
        from app.services.equity_qualification import qualification
        with closing(self.connect()) as db, db:
            db.execute('BEGIN')
            return qualification(db)

    def status(self):
        with closing(self.connect()) as db:
            row = db.execute('SELECT payload FROM account WHERE id=1').fetchone()
            previous = [json.loads(r[0]) for r in db.execute('SELECT payload FROM previous_runs ORDER BY rowid DESC LIMIT 10')]
        return {'paper_only': True, 'live_order_execution': False, 'worker_running': self.task is not None and not self.task.done(),
                'error': self.error, 'account': json.loads(row[0]) if row else None,
                'previous_runs': [{'account_id': r['account_id'], 'session_date': r['config']['session_date'], 'realized_pnl': r['realized_pnl'], 'closed_count': len(r['closed'])} for r in previous],
                'assumptions': ['Pilot continuous prefix: 09:15–15:15 IST only; entry cutoff 15:00, exit attempts from 15:05. No closing-auction fills.',
                                'Sampled REST receipts and last-trade times; no separately documented book timestamp.',
                                'All-or-none paper fills, no queue/partial-fill or intrabar path simulation.',
                                'Fees/slippage are user assumptions, not a complete Indian tax schedule.',
                                'No broker funds, orders or holdings are accessed. Session calendar is operator confirmed.']}

    def configure(self, config, now=None):
        now = now or utcnow(); config = validate_config(config, now)
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM account WHERE id=1').fetchone()
            old = json.loads(row[0]) if row else None
            if old and (old['positions'] or old['pending'] or old['mode'] == 'RUNNING'):
                raise ValueError('Pause the current paper run and resolve open/pending positions before starting a new run.')
            if old:
                db.execute('INSERT INTO previous_runs VALUES(?,?)', (old['account_id'], json.dumps(old, allow_nan=False)))
            state = initial_state(config, now)
            db.execute('INSERT OR REPLACE INTO account VALUES(1,?)', (json.dumps(state, allow_nan=False),))
            equity_replay.record(db, None, state, 'INIT', state, now)
        return self.status()

    def pause(self, exit_positions=False):
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM account WHERE id=1').fetchone()
            if row:
                before = json.loads(row[0]); now = utcnow()
                state = pause_transition(before, now, exit_positions)
                db.execute('UPDATE account SET payload=? WHERE id=1', (json.dumps(state, allow_nan=False),))
                equity_replay.record(db, before, state, 'EXIT_REQUEST' if exit_positions else 'PAUSE', {}, now)
        return self.status()

    def apply(self, account_id, snapshot, now=None, recovery=False):
        now = now or utcnow()
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM account WHERE id=1').fetchone()
            if not row:
                return
            state = json.loads(row[0])
            if state['account_id'] != account_id:
                return
            before = state
            state = observation_transition(state, snapshot, now, recovery)
            db.execute('UPDATE account SET payload=? WHERE id=1', (json.dumps(state, allow_nan=False),))
            equity_replay.record(db, before, state, 'OBSERVATION', {'snapshot': snapshot, 'recovery': bool(recovery)}, now)
            db.execute('INSERT INTO observations(account_id,at,payload) VALUES(?,?,?)', (account_id, now.isoformat(), json.dumps(snapshot, allow_nan=False)))
            db.execute('DELETE FROM observations WHERE id NOT IN (SELECT id FROM observations ORDER BY id DESC LIMIT 10000)')
            db.execute('DELETE FROM observations WHERE at<?', ((now-timedelta(days=7)).isoformat(),))

    async def run(self):
        recovery = True
        while True:
            try:
                status = await asyncio.to_thread(self.status); account = status['account']
                if account and (account['mode'] == 'RUNNING' or account['positions']):
                    now = utcnow(); local = now.astimezone(IST)
                    in_regular_window = in_cash_window(now)
                    if in_regular_window:
                        snapshot = await self.source.snapshot(account['config']['symbols'], scheduled=True)
                        await asyncio.to_thread(self.apply, account['account_id'], snapshot, recovery=recovery)
                        recovery = False
                    elif account['positions'] or local.date().isoformat() > account['config']['session_date'] or local.time().replace(tzinfo=None) >= EXIT_AFTER:
                        snapshot = {'available': False, 'data_kind': 'UNAVAILABLE', 'items': [],
                                    'note': 'Outside the regular weekday observation window; quotes are not fetched. Unresolved paper positions remain visible.'}
                        await asyncio.to_thread(self.apply, account['account_id'], snapshot, recovery=recovery)
                        recovery = False
                self.error = None
            except Exception:
                self.error = 'Paper processing unavailable; no real orders exist. Open paper positions may remain unresolved.'
            await asyncio.sleep(15)

    def start(self):
        if self.task is None:
            self.task = asyncio.create_task(self.run())

    async def close(self):
        if self.task:
            self.task.cancel(); await asyncio.gather(self.task, return_exceptions=True); self.task = None

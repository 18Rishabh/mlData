"""Offline single-position replay ledger. No market adapter or live transport."""
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from decimal import Decimal
from datetime import date, datetime, timedelta, timezone
IST = timezone(timedelta(hours=5, minutes=30))
from fills import number, simulate


class Replay:
    def __init__(self, path, *, capital, max_entry_spend, daily_loss_limit, sessions):
        self.path = str(path)
        capital, cap = number(capital), number(max_entry_spend)
        if not 0 < cap <= capital:
            raise ValueError('Explicit positive spend cap within capital required')
        loss = number(daily_loss_limit)
        if loss <= 0 or loss > capital:
            raise ValueError('Explicit positive daily loss limit within capital required')
        if not isinstance(sessions, dict) or not sessions:
            raise ValueError('Explicit dated session windows required')
        for day, window in sessions.items():
            if len(window) != 2:
                raise ValueError('Session needs open and close timestamps')
            opening, session_end = map(datetime.fromisoformat, window)
            if opening.utcoffset() is None or session_end.utcoffset() is None or opening >= session_end or any(t.astimezone(IST).date().isoformat() != day for t in (opening, session_end)):
                raise ValueError('Invalid dated session window')
        config = {'accounting_version': 2, 'capital': str(capital), 'max_entry_spend': str(cap),
                  'daily_loss_limit': str(loss), 'sessions': sessions}
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS replay_state (id INTEGER PRIMARY KEY, payload TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS replay_events (id TEXT PRIMARY KEY, request TEXT, result TEXT)')
            row = db.execute('SELECT payload FROM replay_state WHERE id=1').fetchone()
            if row:
                if json.loads(row[0])['config'] != config:
                    raise ValueError('Replay configuration cannot change on restart')
            else:
                state = dict(config=config, cash=str(capital), position=None, realized='0',
                             paused=False, last_at=None, consumed=[], closed_trades=[], daily_realized={}, halted_days=[], daily_baselines={}, settlements={})
                db.execute('INSERT INTO replay_state VALUES (1,?)', (json.dumps(state),))

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def state(self):
        with closing(self.connect()) as db:
            return json.loads(db.execute('SELECT payload FROM replay_state WHERE id=1').fetchone()[0])

    def pause_entries(self, paused):
        if type(paused) is not bool:
            raise ValueError('Boolean pause required')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            state = json.loads(db.execute('SELECT payload FROM replay_state WHERE id=1').fetchone()[0])
            state['paused'] = paused
            db.execute('UPDATE replay_state SET payload=? WHERE id=1', (json.dumps(state),))

    @staticmethod
    def start_day(state, day):
        if day in state['daily_baselines']:
            return
        earlier = sorted(d for d in state['config']['sessions'] if d < day)
        prior = state['settlements'].get(earlier[-1]) if earlier else None
        # Prior-session equity includes the overnight gap in today's result.
        baseline = prior['equity'] if prior else (state['cash'] if not state['position'] else None)
        state['daily_baselines'][day] = baseline

    @staticmethod
    def daily_risk(state, day, equity, at):
        baseline = state['daily_baselines'].get(day)
        daily = Decimal(equity)-Decimal(baseline) if baseline is not None else None
        if daily is not None and daily <= -Decimal(state['config']['daily_loss_limit']) and day not in state['halted_days']:
            state['halted_days'].append(day)
        state['daily_pnl'] = {'day': day, 'as_of': at.isoformat(), 'baseline_equity': baseline,
                              'equity': str(equity), 'net': str(daily) if daily is not None else None}
        return daily

    def settle(self, *, at, max_age_ms):
        """Checkpoint at supplied session close using a fresh final mark or flat cash."""
        if at.utcoffset() is None or type(max_age_ms) is not int or max_age_ms <= 0:
            raise ValueError('Aware close and positive freshness bound required')
        day = at.astimezone(IST).date().isoformat()
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            state = json.loads(db.execute('SELECT payload FROM replay_state WHERE id=1').fetchone()[0])
            window = state['config']['sessions'].get(day)
            if not window or at != datetime.fromisoformat(window[1]):
                raise ValueError('Settlement must equal supplied session close')
            if state['last_at'] and at < datetime.fromisoformat(state['last_at']):
                raise ValueError('Settlement cannot be backdated')
            if day in state['settlements']:
                return state['settlements'][day]
            value = state.get('valuation')
            if state['position']:
                if not value or value['status'] != 'FRESH' or not timedelta(0) <= at-datetime.fromisoformat(value['source_at']) <= timedelta(milliseconds=max_age_ms):
                    raise ValueError('Fresh closing mark required for carried position')
                equity = value['equity']
            else:
                equity = state['cash']
            self.start_day(state, day)
            self.daily_risk(state, day, equity, at)
            result = {'equity': equity, 'at': at.isoformat()}
            state['settlements'][day] = result
            state['last_at'] = at.isoformat()
            db.execute('UPDATE replay_state SET payload=? WHERE id=1', (json.dumps(state),))
            return result

    def process(self, intent, quote, *, contract, **assumptions):
        # Validation is shared with the single-snapshot model before state mutation.
        fill = simulate(intent, quote, **assumptions)
        tick = contract.validate(intent, assumptions['submitted_at'], assumptions['now'])
        if fill['quantity'] and number(fill['price']) % tick:
            raise ValueError('Simulated fill is not on the contract tick grid')
        request = json.dumps([json.loads(intent.payload()), asdict(quote), asdict(contract), assumptions],
                             sort_keys=True, default=str)
        from datetime import datetime, timezone
        now = assumptions['now'].astimezone(timezone.utc)
        identity = [intent.security_id, intent.symbol, intent.expiry, intent.option_side, intent.lot_size]
        quote_id = identity + [quote.source_at.astimezone(timezone.utc).isoformat()]
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT request,result FROM replay_events WHERE id=?', (intent.event_id,)).fetchone()
            if previous:
                if previous[0] != request:
                    raise ValueError('Conflicting replay event retry')
                return json.loads(previous[1])
            state = json.loads(db.execute('SELECT payload FROM replay_state WHERE id=1').fetchone()[0])
            if state['last_at'] and now < datetime.fromisoformat(state['last_at']):
                raise ValueError('Replay events must be chronological')
            position = state['position']
            reason = None
            day = now.astimezone(IST).date().isoformat()
            window = state['config']['sessions'].get(day)
            session_ok = bool(window) and all(datetime.fromisoformat(window[0]) <= t < datetime.fromisoformat(window[1]) for t in (assumptions['submitted_at'], quote.source_at, quote.received_at, now))
            if session_ok:
                self.start_day(state, day)
            if intent.action == 'BUY':
                if session_ok and state['daily_baselines'].get(day) is None:
                    reason = 'DAILY_BASELINE_UNAVAILABLE'
                elif day in state['halted_days']:
                    reason = 'DAILY_LOSS_LIMIT'
                elif state['paused']:
                    reason = 'ENTRIES_PAUSED'
                elif position:
                    reason = 'POSITION_ALREADY_OPEN'
                elif number(intent.limit_price)*intent.quantity + number(assumptions['fee_per_unit'])*intent.quantity > min(number(state['cash']), number(state['config']['max_entry_spend'])):
                    reason = 'ENTRY_SPEND_LIMIT'
            elif not position or position['identity'] != identity or intent.quantity > position['quantity']:
                reason = 'NO_MATCHING_LONG_POSITION'
            if quote_id in state['consumed']:
                reason = 'QUOTE_ALREADY_CONSUMED'
            if not session_ok:
                reason = 'OUTSIDE_SUPPLIED_SESSION'
            elif date.fromisoformat(day) > date.fromisoformat(intent.expiry):
                reason = 'CONTRACT_EXPIRED'
            if reason:
                fill = dict(mode='PAPER', status='REJECTED', quantity=0, remaining=intent.quantity, price=None, fee='0', reason=reason)
            if fill['quantity']:
                quantity = fill['quantity']
                price, fee = number(fill['price']), number(fill['fee'])
                cash = Decimal(state['cash'])
                if intent.action == 'BUY':
                    state['cash'] = str(cash-price*quantity-fee)
                    state['position'] = dict(position_id=intent.event_id, identity=identity, quantity=quantity, entry_price=str(price),
                        entry_cost_remaining=str(fee), entry_at=now.isoformat())
                    state['valuation'] = None
                else:
                    allocated = Decimal(position['entry_cost_remaining'])*quantity/position['quantity']
                    pnl = (price-Decimal(position['entry_price']))*quantity-fee-allocated
                    state['cash'] = str(cash+price*quantity-fee)
                    state['realized'] = str(Decimal(state['realized'])+pnl)
                    daily = Decimal(state['daily_realized'].get(day, '0'))+pnl
                    state['daily_realized'][day] = str(daily)
                    state['closed_trades'].append(dict(id=intent.event_id, position_id=position['position_id'], entry_at=position['entry_at'],
                        exit_at=now.isoformat(), side='LONG', quantity=quantity,
                        entry_price=position['entry_price'], exit_price=str(price), total_costs=str(fee+allocated)))
                    position['quantity'] -= quantity
                    position['entry_cost_remaining'] = str(Decimal(position['entry_cost_remaining'])-allocated)
                    if not position['quantity']:
                        state['position'] = None
                    state['valuation'] = None
                remaining = state['position']['quantity'] if state['position'] else 0
                equity = Decimal(state['cash'])+(number(quote.bid)-number(assumptions['fee_per_unit']))*remaining
                self.daily_risk(state, day, equity, now)
                state['consumed'].append(quote_id)
            state['last_at'] = now.isoformat()
            # Each intention gets one IOC-like evaluation; remainder is not queued.
            fill['remainder_policy'] = 'CANCELLED_AFTER_SNAPSHOT'
            db.execute('INSERT INTO replay_events VALUES (?,?,?)', (intent.event_id, request, json.dumps(fill)))
            db.execute('UPDATE replay_state SET payload=? WHERE id=1', (json.dumps(state),))
            return fill

    def mark(self, quote, *, now, max_age_ms, exit_fee_per_unit):
        """Fresh bid valuation only; never assumes that all size can be exited.

        Daily risk uses current equity less prior-session closing equity.
        """
        if type(max_age_ms) is not int or max_age_ms <= 0:
            raise ValueError('Positive maximum mark age required')
        for stamp in (now,quote.source_at,quote.received_at):
            if stamp.utcoffset() is None:
                raise ValueError('Aware timestamps required')
        fee=number(exit_fee_per_unit)
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            state=json.loads(db.execute('SELECT payload FROM replay_state WHERE id=1').fetchone()[0])
            if state['last_at'] and now < datetime.fromisoformat(state['last_at']):
                raise ValueError('Replay events must be chronological')
            position=state['position']
            day=now.astimezone(IST).date().isoformat()
            reason=None
            if not position:
                reason='NO_OPEN_POSITION'
            elif list(position['identity'][:4]) != [quote.security_id,quote.symbol,quote.expiry,quote.option_side]:
                reason='CONTRACT_MISMATCH'
            elif not datetime.fromisoformat(position['entry_at']) <= quote.source_at <= quote.received_at <= now or now-quote.source_at > timedelta(milliseconds=max_age_ms):
                reason='STALE_OR_INVALID_MARK_TIME'
            window=state['config']['sessions'].get(day)
            if not window or not all(datetime.fromisoformat(window[0]) <= t < datetime.fromisoformat(window[1]) for t in (quote.source_at,quote.received_at,now)):
                reason='OUTSIDE_SUPPLIED_SESSION'
            if date.fromisoformat(day) > date.fromisoformat(quote.expiry):
                reason='CONTRACT_EXPIRED'
            try:
                bid,ask=number(quote.bid),number(quote.ask)
                if bid <= 0 or ask < bid:
                    reason='INVALID_MARK_QUOTE'
            except ValueError:
                reason='INVALID_MARK_QUOTE'
            valuation={'status':'UNAVAILABLE','reason':reason,'as_of':now.isoformat(),
                       'unrealized_net':None,'equity':None,'combined_risk_pnl':None}
            if not reason:
                self.start_day(state, day)
                quantity=position['quantity']
                unrealized=(bid-Decimal(position['entry_price']))*quantity-Decimal(position['entry_cost_remaining'])-fee*quantity
                equity=Decimal(state['cash'])+bid*quantity-fee*quantity
                combined=self.daily_risk(state, day, equity, now)
                valuation.update(status='FRESH',unrealized_net=str(unrealized),
                    equity=str(equity), baseline_equity=state['daily_baselines'][day],
                    combined_risk_pnl=str(combined) if combined is not None else None,source_at=quote.source_at.isoformat())
            state['valuation']=valuation
            state['last_at']=now.isoformat()
            db.execute('UPDATE replay_state SET payload=? WHERE id=1',(json.dumps(state),))
            return valuation

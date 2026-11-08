"""Bounded, hash-linked paper decision recordings and offline chronological replay.

Hashes detect internal inconsistency, not authentic exchange provenance. No broker I/O.
"""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import re
from app.services.equity_research import VERSION, digest
from app.services.market_data import timestamp

SCHEMA = 'equity-paper-recording-v1'
MODEL = 'sampled-rest-paper-v2'
MAX_RECORDS = 2500
MAX_BYTES = 64 * 1024 * 1024


def create_table(db):
    db.execute('''CREATE TABLE IF NOT EXISTS equity_decisions (
        account_id TEXT NOT NULL, seq INTEGER NOT NULL, at TEXT NOT NULL,
        payload TEXT NOT NULL, PRIMARY KEY(account_id,seq))''')
    db.execute('''CREATE TABLE IF NOT EXISTS equity_session_evidence (
        account_id TEXT NOT NULL, day TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(account_id,day))''')


def record(db, before, after, kind, inputs, now):
    account_id = after['account_id']
    last = db.execute('SELECT seq,payload FROM equity_decisions WHERE account_id=? ORDER BY seq DESC LIMIT 1', (account_id,)).fetchone()
    previous = json.loads(last[1])['hash'] if last else None
    row = {'seq': last[0]+1 if last else 1, 'at': now.isoformat(), 'kind': kind,
           'input': inputs, 'before': digest(before) if before else None,
           'after': digest(after), 'previous': previous}
    row['hash'] = digest(row)
    db.execute('INSERT INTO equity_decisions VALUES(?,?,?,?)', (account_id, row['seq'], row['at'], json.dumps(row, allow_nan=False)))
    if kind == 'OBSERVATION':
        from app.services.equity_qualification import record_evidence
        record_evidence(db, after, inputs, now)
    # The first retained record may cease to be INIT. Export then marks it incomplete.
    db.execute('DELETE FROM equity_decisions WHERE account_id=? AND seq<=?', (account_id, row['seq']-MAX_RECORDS))
    db.execute('DELETE FROM equity_decisions WHERE rowid NOT IN (SELECT rowid FROM equity_decisions ORDER BY rowid DESC LIMIT 17500)')
    db.execute('DELETE FROM equity_decisions WHERE at<?', ((now-timedelta(days=7)).isoformat(),))


def recording(db, state):
    if state is None:
        raise ValueError('Start a paper run before exporting a recording.')
    account_id = state['account_id']
    rows, size = [], 0
    for (payload,) in db.execute('SELECT payload FROM equity_decisions WHERE account_id=? ORDER BY seq', (account_id,)):
        size += len(payload.encode('utf-8'))
        if size > MAX_BYTES:
            raise ValueError('Recording exceeds the 64 MiB export limit. No partial replay was produced.')
        rows.append(json.loads(payload))
    complete = bool(rows and rows[0]['kind'] == 'INIT' and rows[0]['seq'] == 1 and rows[0]['previous'] is None)
    result = {'schema': SCHEMA, 'model': MODEL, 'strategy': state['strategy'], 'account_id': account_id,
              'complete': complete, 'head_state_hash': digest(state), 'records': rows,
              'source': 'LOCAL_PAPER_RECORDER',
              'note': 'Internal hash consistency is not proof of exchange provenance. Derived research snapshots, not raw bar/tick history. Missing/pruned start records cannot be replayed.'}
    if len(json.dumps(result, allow_nan=False).encode('utf-8')) > MAX_BYTES:
        raise ValueError('Recording exceeds the 64 MiB export limit. No partial replay was produced.')
    return result


def check_packet(packet):
    if not isinstance(packet, dict) or packet.get('schema') != SCHEMA or packet.get('model') != MODEL or packet.get('strategy') != VERSION:
        raise ValueError('Unsupported paper recording schema, strategy or execution model.')
    rows = packet.get('records')
    if packet.get('complete') is not True or not isinstance(rows, list) or not 1 <= len(rows) <= MAX_RECORDS:
        raise ValueError('Complete bounded recording required; missing or pruned start cannot be replayed.')
    if not re.fullmatch(r'[a-f0-9]{32}', str(packet.get('account_id', ''))):
        raise ValueError('Invalid recording account identity.')
    previous = None; at = None
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {'seq','at','kind','input','before','after','previous','hash'}:
            raise ValueError('Invalid recording event shape.')
        current = datetime.fromisoformat(row['at'])
        if current.tzinfo is None:
            raise ValueError('Recording decisions need an explicit timezone.')
        if not current or at and current < at or row['seq'] != index+1 or row['previous'] != previous:
            raise ValueError('Recording is reordered, missing events or has invalid times.')
        if row['hash'] != digest({k:v for k,v in row.items() if k != 'hash'}):
            raise ValueError('Recording hash mismatch.')
        if row['kind'] not in ('INIT','OBSERVATION','PAUSE','EXIT_REQUEST') or index == 0 and row['kind'] != 'INIT' or index > 0 and row['kind'] == 'INIT':
            raise ValueError('Invalid recording event order.')
        previous, at = row['hash'], current
    return rows


def summary(state, equities):
    closed = state['closed']; wins = [p['pnl'] for p in closed if p['pnl'] > 0]; losses = [p['pnl'] for p in closed if p['pnl'] < 0]
    peak = state['config']['capital']; drawdown = 0
    for value in equities:
        if value is not None:
            peak = max(peak, value); drawdown = max(drawdown, peak-value)
    return {'closed_count': len(closed), 'open_count': len(state['positions']), 'pending_count': len(state['pending']),
            'realized_pnl': state['realized_pnl'], 'marked_equity': state['equity'], 'net_marked_pnl': state['daily_pnl'],
            'win_rate_pct': round(len(wins)/len(closed)*100, 2) if closed else None,
            'profit_factor': round(sum(wins)/-sum(losses), 4) if losses else None,
            'observed_max_drawdown': round(drawdown, 2), 'unavailable_marks': sum(v is None for v in equities),
            'unresolved': bool(state['positions'] or state['pending']), 'mode': state['mode'],
            'fee_bps': state['config']['fee_bps'], 'slippage_bps': state['config']['slippage_bps']}


def replay(packet):
    """Verify every saved transition, then stress the same observed path at 2x costs."""
    from app.services.equity_paper import initial_state, observation_transition, pause_transition, validate_config
    try:
        rows = check_packet(packet)
        init = rows[0]; now = datetime.fromisoformat(init['at']); recorded = init['input']
        config = validate_config(recorded['config'], now)
        state = initial_state(config, now); state['account_id'] = packet['account_id']
        if digest(state) != digest(recorded) or init['before'] is not None or init['after'] != digest(state):
            raise ValueError('Recording start state is not a fresh supported paper account.')
        stress = deepcopy(state)
        stress['config']['fee_bps'] *= 2; stress['config']['slippage_bps'] *= 2
        values, stressed_values = [state['equity']], [stress['equity']]
        observations = unavailable = gaps = recoveries = observed_rows = blocked_rows = missing_book_times = 0
        max_gap = 0; last_observed = None
        for row in rows[1:]:
            now = datetime.fromisoformat(row['at'])
            if row['before'] != digest(state):
                raise ValueError('Recording state continuity mismatch.')
            if row['kind'] == 'OBSERVATION':
                inputs = row['input']; snapshot = inputs['snapshot']
                if type(inputs['recovery']) is not bool or not isinstance(snapshot, dict) or not isinstance(snapshot.get('items', []), list) or len(snapshot.get('items', [])) > 10:
                    raise ValueError('Invalid bounded recorded observation.')
                # Snapshot receipt times cannot be in the future relative to its decision.
                if timestamp(snapshot.get('checked_at')) and timestamp(snapshot['checked_at']) > now:
                    raise ValueError('Observation was not available at its decision time.')
                for item in snapshot.get('items', []):
                    for value in (item.get('as_of'), (item.get('quote') or {}).get('received_at')):
                        if timestamp(value) and timestamp(value) > now:
                            raise ValueError('Quote/research observation comes from the future.')
                if last_observed:
                    gap = (now-last_observed).total_seconds(); max_gap = max(max_gap, gap); gaps += gap > 45
                last_observed = now; observations += 1
                unavailable += snapshot.get('available') is not True
                observed_rows += len(snapshot.get('items', []))
                blocked_rows += sum(bool(r.get('blockers')) or r.get('status') == 'BLOCKED' for r in snapshot.get('items', []))
                missing_book_times += sum(timestamp((r.get('quote') or {}).get('book_source_at')) is None for r in snapshot.get('items', []))
                recoveries += inputs['recovery'] or bool(state.get('checked_at') and now-timestamp(state['checked_at']) > timedelta(seconds=90))
                state = observation_transition(state, snapshot, now, inputs['recovery'])
                stress = observation_transition(stress, snapshot, now, inputs['recovery'])
            else:
                if row['input'] != {}:
                    raise ValueError('Unexpected paper-control input.')
                state = pause_transition(state, now, row['kind'] == 'EXIT_REQUEST')
                stress = pause_transition(stress, now, row['kind'] == 'EXIT_REQUEST')
            if row['after'] != digest(state):
                raise ValueError('Recorded decision does not reproduce with this engine version.')
            values.append(state['equity']); stressed_values.append(stress['equity'])
        if packet.get('head_state_hash') != digest(state):
            raise ValueError('Recording end state mismatch or missing final transition.')
        return {'schema': 'equity-paper-replay-v1', 'strategy': VERSION, 'model': MODEL,
                'classification': 'RESEARCH_ONLY', 'live_execution_qualified': False,
                'integrity': 'ALL_RECORDED_TRANSITIONS_REPRODUCED', 'account_id': packet['account_id'],
                'from': rows[0]['at'], 'to': rows[-1]['at'], 'recording_hash': rows[-1]['hash'],
                'coverage': {'observations': observations, 'unavailable_observations': unavailable,
                             'gaps_over_45_seconds': gaps, 'max_observation_gap_seconds': max_gap, 'recoveries': recoveries,
                             'research_rows': observed_rows, 'blocked_research_rows': blocked_rows,
                             'rows_without_independent_book_time': missing_book_times},
                'baseline': summary(state, values), 'double_cost': summary(stress, stressed_values),
                'limits': ['Derived recorded decisions, not an independent raw-bar historical backtest or verified market dataset.',
                           'Hashes detect inconsistency, not exchange authenticity; no train/test or out-of-sample qualification.',
                           '2x fee/slippage uses the same observed path and operator controls; liquidity and market impact are not stressed.',
                           'Receipt/last-trade timing is not book time; sampled all-or-none fills do not model intrabar stops or queue/partial fills.',
                           'Drawdown is observed at retained marks, not a complete path. Missing marks and unresolved positions limit interpretation.',
                           'No recorded observations or closed trades is not evidence of an effective strategy.']}
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError):
        raise ValueError('Recording is incomplete, inconsistent or unsupported. No replay result was accepted.') from None

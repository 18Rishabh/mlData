"""Opening-range experiment v1: deterministic, offline, no broker execution."""
import argparse
import json
import tempfile
from dataclasses import asdict
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from contracts import Contract
from fills import Quote, number
from journal import Intent
from replay import Replay, IST
from run_experiment import run, timestamp

VERSION='opening-range-15m-two-closes-v1'


def replay(document):
    """One entry attempt/day; nearest future expiry, ATM tie chooses lower strike.

    Entry uses two contiguous 1m closes outside the first 15m range. Reentry disabled.
    Exit on a completed close back inside range or >=15:15 IST. Limits use the
    last known book plus supplied slippage; only a later quote can fill. Missing
    books skip entry; missing exit quotes leave the position visibly open.
    """
    config=dict(document['experiment'])
    if type(config.get('lots')) is not int or not 1<=config['lots']<=100:
        raise ValueError('Explicit research lot count required')
    if config.get('symbol')!='NIFTY': raise ValueError('This experiment supports NIFTY only')
    config.update(strategy_version=VERSION,
        entry_rule='Two contiguous closed 1m bars outside first 15m range; one entry attempt per session.',
        exit_rule='Closed bar returns inside range or at/after 15:15 IST; later valid book required.',
        contract_rule='From supplied dated contracts: NIFTY long CE/PE; nearest expiry strictly after session date; closest strike to signal close, lower-strike tie.',
        cost_assumption='Explicit per-unit fees and adverse slippage on entry and exit; not exchange-verified charges.')
    # Validate configuration/provenance before replay and never infer risk limits.
    run({'experiment':config,'events':[]})
    contracts=[]
    seen=set()
    for item in document['contracts']:
        key=(item['security_id'],item['valid_from'])
        if key in seen: raise ValueError('Duplicate contract version')
        seen.add(key)
        c=dict(item); provenance=c.pop('metadata',None); strike=number(c.pop('strike'))
        if config.get('data_kind')=='RECORDED':
            if not isinstance(provenance,dict) or not provenance.get('sha256'):
                raise ValueError('Recorded contracts require dated master hash provenance')
            if provenance.get('tick_unit_verified') is not True:
                raise ValueError('Recorded contracts require verified source tick units')
            divisor=number(provenance.get('tick_divisor'))
            if divisor<=0:
                raise ValueError('Recorded contracts require explicit tick-unit divisor')
        c['valid_from']=timestamp(c['valid_from']); c['valid_until']=timestamp(c['valid_until'])
        if strike<=0 or c['valid_until']<=c['valid_from']: raise ValueError('Invalid dated contract')
        contracts.append((Contract(**c),strike))
    records=document['records']
    if not isinstance(records,list) or len(records)>100000: raise ValueError('Bounded chronological records required')
    events=[]; skipped=[]; latest={}; days={}; pending=None; last=None
    assumptions=config['fill_assumptions']; age=timedelta(milliseconds=assumptions['max_age_ms'])
    slip=number(assumptions['adverse_slippage'])

    def contract_at(sid,at):
        matches=[c for c,_ in contracts if c.security_id==sid and c.valid_from<=at<c.valid_until]
        if len(matches)!=1: raise ValueError('Missing or overlapping dated contract versions')
        return matches[0]

    with tempfile.TemporaryDirectory() as tmp:
        ledger=Replay(Path(tmp)/'strategy.db',capital=config['capital'],max_entry_spend=config['max_entry_spend'],daily_loss_limit=config['daily_loss_limit'],sessions=config['sessions'])
        for record in records:
            availability_key='available_at' if config.get('data_kind')=='RECORDED' and record.get('kind')=='BAR' else 'received_at'
            if availability_key not in record:
                raise ValueError('Recorded bars require documented availability time')
            at=timestamp(record[availability_key])
            if last is not None and at<last: raise ValueError('Records must be in availability order')
            last=at; day=at.astimezone(IST).date().isoformat()
            window=config['sessions'].get(day)
            if not window or not timestamp(window[0])<=at<timestamp(window[1]):
                raise ValueError('Record outside supplied session')
            if pending and at-pending['submitted']>timedelta(seconds=10):
                skipped.append({'at':at.isoformat(),'reason':'ORDER_QUOTE_TIMEOUT'});pending=None
            if record['kind']=='QUOTE':
                if record.get('source_time_kind')!='BOOK':
                    raise ValueError('Book timestamp required; last-trade/receipt times are not substitutes')
                q=dict(record['quote']); q['source_at']=timestamp(q['source_at']); q['received_at']=at
                quote=Quote(**q)
                if not quote.source_at<=at or at-quote.source_at>age:
                    skipped.append({'at':at.isoformat(),'reason':'STALE_OR_FUTURE_BOOK'});continue
                if number(quote.bid)<=0 or number(quote.ask)<number(quote.bid):
                    raise ValueError('Invalid two-sided book')
                if any(type(x) is not int or x<0 for x in (quote.bid_quantity,quote.ask_quantity)):
                    raise ValueError('Invalid book size')
                c=contract_at(quote.security_id,at)
                if quote.source_at<c.valid_from:
                    raise ValueError('Book predates available contract metadata')
                if [quote.symbol,quote.expiry,quote.option_side]!=[c.symbol,c.expiry,c.option_side]:
                    raise ValueError('Book contract identity mismatch')
                prior=latest.get(quote.security_id)
                if prior and quote.source_at<=prior.source_at:
                    skipped.append({'at':at.isoformat(),'reason':'DUPLICATE_OR_OLD_BOOK'});continue
                latest[quote.security_id]=quote
                if pending and pending['intent'].security_id==quote.security_id and quote.source_at>pending['submitted'] and quote.source_at>=pending['submitted']+timedelta(milliseconds=assumptions['latency_ms']):
                    intent=pending['intent']; master=contract_at(intent.security_id,pending['submitted'])
                    ledger.process(intent,quote,contract=master,submitted_at=pending['submitted'],now=at,**assumptions)
                    events.append(dict(kind='ORDER',at=at.isoformat(),submitted_at=pending['submitted'].isoformat(),
                        evidence_available_at=pending['submitted'].isoformat(),intent=asdict(intent),quote=asdict(quote),contract=asdict(master)))
                    pending=None
                position=ledger.state()['position']
                if position and position['identity'][0]==quote.security_id:
                    ledger.mark(quote,now=at,max_age_ms=assumptions['max_age_ms'],exit_fee_per_unit=assumptions['fee_per_unit'])
                    events.append(dict(kind='MARK',at=at.isoformat(),quote=asdict(quote)))
                continue
            if record['kind']!='BAR': raise ValueError('Unknown strategy record')
            if record.get('symbol')!='NIFTY': raise ValueError('Wrong underlying')
            start,end=timestamp(record['start_at']),timestamp(record['end_at'])
            opening=timestamp(window[0])
            if end-start!=timedelta(minutes=1) or not opening<=start<end<=at or at-end>age or (start-opening).total_seconds()%60:
                raise ValueError('Contiguous closed session-minute bars with timely availability required')
            o,h,l,close=(number(record[k]) for k in ('open','high','low','close'))
            if not 0<l<=min(o,close)<=max(o,close)<=h: raise ValueError('Invalid OHLC')
            state=days.setdefault(day,dict(end=None,bars=[],attempted=False,side=None,count=0))
            expected=state['end'] or opening
            if start!=expected: raise ValueError('Missing, duplicate or out-of-order session bar')
            state['end']=end; state['bars'].append((h,l))
            if len(state['bars'])<=15: continue
            high=max(x[0] for x in state['bars'][:15]); low=min(x[1] for x in state['bars'][:15])
            side='CE' if close>high else 'PE' if close<low else None
            state['count']=state['count']+1 if side and side==state['side'] else int(side is not None)
            state['side']=side
            position=ledger.state()['position']
            cutoff=end.astimezone(IST).hour*60+end.astimezone(IST).minute>=15*60+15
            if pending: continue
            action=None
            if position:
                # Carry positions are valued by ledger but this intraday strategy never adds.
                back_inside=close<=high if position['identity'][3]=='CE' else close>=low
                if cutoff or back_inside or day in ledger.state()['halted_days']:
                    c=contract_at(position['identity'][0],at); qty=position['quantity'];action='SELL'
            elif not cutoff and side and state['count']>=2 and not state['attempted']:
                state['attempted']=True
                choices=[(c,s) for c,s in contracts if c.symbol=='NIFTY' and c.option_side==side and c.expiry>day and c.valid_from<=at<c.valid_until]
                if not choices:
                    skipped.append({'at':at.isoformat(),'reason':'NO_DATED_CONTRACT'});continue
                c,strike=min(choices,key=lambda x:(x[0].expiry,abs(x[1]-close),x[1],x[0].security_id))
                c=contract_at(c.security_id,at);qty=c.lot_size*config['lots'];action='BUY'
            if action:
                q=latest.get(c.security_id)
                if not q or not timedelta(0)<=at-q.source_at<=age:
                    skipped.append({'at':at.isoformat(),'reason':'NO_FRESH_PRE_SIGNAL_BOOK'});continue
                limit=number(q.ask)+slip if action=='BUY' else number(q.bid)-slip
                if limit<=0: raise ValueError('Slippage leaves no positive exit limit')
                intent=Intent(f'{VERSION}:{at.isoformat()}:{action}',VERSION,c.security_id,c.symbol,c.expiry,c.option_side,action,qty,c.lot_size,str(limit))
                c.validate(intent,at,at)
                pending=dict(intent=intent,submitted=at)
        if pending: skipped.append({'at':last.isoformat(),'reason':'NO_LATER_FILL_QUOTE'})
    # Serialize timestamps once and reuse the common deterministic report pipeline.
    report=run(json.loads(json.dumps({'experiment':config,'events':events},default=str)))
    report['strategy_audit']={'version':VERSION,'records':len(records),'skipped':skipped}
    report['limitations'].append('Opening-range research experiment; no verified profitability. Missing exit books leave positions open. Costs and calendar are supplied assumptions.')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('input',type=Path)
    args=parser.parse_args()
    print(json.dumps(replay(json.loads(args.input.read_text(encoding='utf-8'))),indent=2))

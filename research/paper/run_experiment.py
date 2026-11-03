"""Replay explicit point-in-time paper events, producing a report for the viewer."""
import argparse
import json
import tempfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from contracts import Contract
from fills import Quote
from journal import Intent
from replay import Replay
from report import summarize


def timestamp(value):
    result=datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError('Timezone-aware event timestamps required')
    return result


def run(document):
    config=document['experiment']
    # Validate report provenance/definitions before running anything.
    summarize({'experiment':config,'closed_trades':[]})
    events=document['events']
    if not isinstance(events,list) or len(events)>10000:
        raise ValueError('Bounded event list required')
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        ledger=Replay(Path(tmp)/'replay.db',capital=config['capital'],
                      max_entry_spend=config['max_entry_spend'],
                      daily_loss_limit=config['daily_loss_limit'],sessions=config['sessions'])
        for event in events:
            if event['kind']=='SETTLE':
                results.append(ledger.settle(at=timestamp(event['at']), max_age_ms=config['fill_assumptions']['max_age_ms']))
                continue
            q=dict(event['quote'])
            q['source_at']=timestamp(q['source_at'])
            q['received_at']=timestamp(q['received_at'])
            quote=Quote(**q)
            assumptions=dict(config['fill_assumptions'])
            now=timestamp(event['at'])
            if event['kind']=='MARK':
                result=ledger.mark(quote,now=now,max_age_ms=assumptions['max_age_ms'],
                                   exit_fee_per_unit=assumptions['fee_per_unit'])
            elif event['kind']=='ORDER':
                intent=Intent(**event['intent'])
                submitted=timestamp(event['submitted_at'])
                if timestamp(event['evidence_available_at'])>submitted:
                    raise ValueError('Signal evidence was unavailable at submission')
                master=dict(event['contract'])
                master['valid_from']=timestamp(master['valid_from'])
                master['valid_until']=timestamp(master['valid_until'])
                result=ledger.process(intent,quote,contract=Contract(**master),
                    submitted_at=submitted,now=now,**assumptions)
            else:
                raise ValueError('Unknown paper event kind')
            results.append(result)
        state=ledger.state()
    # Group partial exits by the originating position rather than count them as
    # independent trades. Preserve net P&L via weighted exit and total costs.
    grouped={}
    for trade in state['closed_trades']:
        group=grouped.setdefault(trade['position_id'],[])
        group.append(trade)
    closed=[]
    open_id=state['position']['position_id'] if state['position'] else None
    for position_id,legs in grouped.items():
        if position_id==open_id:
            continue  # Partial realized results remain in ledger summary below.
        qty=sum(t['quantity'] for t in legs)
        closed.append(dict(id=position_id,entry_at=legs[0]['entry_at'],
            exit_at=legs[-1]['exit_at'],side='LONG',quantity=qty,
            entry_price=legs[0]['entry_price'],
            exit_price=str(sum(Decimal(t['exit_price'])*t['quantity'] for t in legs)/qty),
            total_costs=str(sum(Decimal(t['total_costs']) for t in legs))))
    report=summarize({'experiment':config,'closed_trades':closed})
    report['replay']={'events':len(results),'results':results,'cash':state['cash'],
        'realized_pnl':state['realized'],'open_position':state['position'],
        'valuation':state.get('valuation'),'halted_days':state['halted_days'],
        'daily_pnl':state.get('daily_pnl'), 'settlements':state['settlements']}
    report['limitations']=['Explicit supplied signal events replayed; strategy evidence and recorded provenance are not independently authenticated.',
        'Partial exits grouped by position; open positions excluded from closed-trade metrics.',
        'Minute snapshots cannot establish intraminute execution order or guaranteed fills.',
        'No broker connection or live orders.']
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(json.loads(args.input.read_text(encoding='utf-8'))),indent=2))

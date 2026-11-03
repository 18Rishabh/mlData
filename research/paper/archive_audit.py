"""Read-only audit of a local Index Desk chain archive. Never invent timestamps."""
import argparse
import json
import sqlite3
import zlib
import math
from datetime import datetime, timedelta, timezone
from contextlib import closing
from pathlib import Path


def audit(path, symbol):
    result={'symbol':symbol,'snapshots':0,'with_source_time':0,'with_bid_ask':0,
            'with_contract_ids':0,'corrupt':0,'first_received':None,'last_received':None,
            'legs':0,'valid_book_legs':0,'identified_book_legs':0,'sized_book_legs':0,
            'invalid_received_times':0,'session_counts':{}}
    positive=lambda value:type(value) in (int,float) and math.isfinite(value) and value>0
    uri=Path(path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        for received,payload in db.execute('SELECT received_at,payload FROM chain_snapshots WHERE provider=? AND symbol=? ORDER BY received_at',('dhan',symbol)):
            result['snapshots']+=1
            result['first_received']=result['first_received'] or received
            result['last_received']=received
            try:
                stamp=datetime.fromisoformat(received.replace('Z','+00:00'))
                if stamp.utcoffset() is None:raise ValueError()
                day=stamp.astimezone(timezone(timedelta(hours=5,minutes=30))).date().isoformat()
                result['session_counts'][day]=result['session_counts'].get(day,0)+1
            except (ValueError,TypeError,AttributeError):result['invalid_received_times']+=1
            try:
                snapshot=json.loads(zlib.decompress(payload))
                rows=snapshot.get('rows',[])
                result['with_source_time']+=bool(snapshot.get('source_at'))
                result['with_bid_ask']+=any(all(r.get(k) is not None for k in ('ce_bid','ce_ask','pe_bid','pe_ask')) for r in rows)
                result['with_contract_ids']+=any(r.get('ce_security_id') and r.get('pe_security_id') for r in rows)
                for row in rows:
                    for side in ('ce','pe'):
                        result['legs']+=1
                        bid,ask=row.get(side+'_bid'),row.get(side+'_ask')
                        if not all(positive(v) for v in (bid,ask,row.get(side+'_bid_quantity'),row.get(side+'_ask_quantity'))) or ask<bid:
                            continue
                        result['valid_book_legs']+=1
                        identity=str(row.get(side+'_security_id') or '')
                        if not identity.isdigit() or int(identity)<=0 or not positive(row.get('strike')):continue
                        result['identified_book_legs']+=1
                        size=row.get(side+'_lot_size')
                        if type(size) is int and size>0:result['sized_book_legs']+=1
            except (ValueError,TypeError,zlib.error,AttributeError):
                result['corrupt']+=1
    result['status']='COVERAGE_ONLY_NOT_REPLAY_APPROVAL'
    result['limitations']=['Counts test presence, not freshness or contract validity.',
        'Valid books require positive bid/ask and quantities on the same leg; sized books additionally contain a positive integer lot size, not proof of dated metadata.',
        'Point-in-time instrument metadata and strategy signals require separate records.',
        'Minute snapshots do not establish tick-level fill or stop/target ordering.']
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('--symbol',choices=['NIFTY','BANKNIFTY','SENSEX'],required=True)
    args=parser.parse_args()
    print(json.dumps(audit(args.database,args.symbol),indent=2))

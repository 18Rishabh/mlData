"""Read-only endpoint study. Receipt-time quotes are NOT fills or trade P&L."""
import json
import math
import sqlite3
import zlib
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta, timezone, time
from pathlib import Path
from statistics import median

IST=timezone(timedelta(hours=5,minutes=30))
HORIZONS=(5,15,30)
COSTS=(0,1,2,5)  # hypothetical extra rupees per unit, not a broker fee estimate

def stamp(value):
    value=datetime.fromisoformat(value.replace('Z','+00:00'))
    if value.utcoffset() is None:raise ValueError('Aware time required')
    return value

def positive(v):return type(v) in (int,float) and math.isfinite(v) and v>0

def book(row,side):
    return (all(positive(row.get(side+'_'+key)) for key in ('bid','ask','bid_quantity','ask_quantity'))
            and row[side+'_ask']>=row[side+'_bid'])

def study_event(event,lookup):
    out={'id':event['id'],'symbol':event['symbol'],'created_at':event['created_at']}
    def missing(reason):
        for h in HORIZONS:out[str(h)]={'status':reason}
        return out
    direction=(event.get('setup') or {}).get('direction')
    if direction not in ('UP','DOWN'):return missing('direction_unavailable')
    at=stamp(event['created_at']);local=at.astimezone(IST)
    if not time(9,15)<=local.time().replace(tzinfo=None)<time(15,30):return missing('outside_session')
    first=lookup(event['symbol'],at,None)
    if not first:return missing('missing_start')
    start=stamp(first['received_at'])
    if not 0<=(start-at).total_seconds()<=90 or start.astimezone(IST).date()!=local.date():return missing('missing_start')
    expiry=first.get('expiry')
    if not expiry or expiry<=str(local.date()):return missing('expiry_day_or_expired')
    if not positive(first.get('spot')):return missing('spot_unavailable')
    rows=[r for r in first.get('rows',[]) if positive(r.get('strike'))]
    if not rows:return missing('contract_unavailable')
    # Nearest strike determined at first post-signal observation, never by outcome.
    row=min(rows,key=lambda r:(abs(r['strike']-first['spot']),r['strike']))
    side='ce' if direction=='UP' else 'pe';identity=str(row.get(side+'_security_id') or '')
    if not identity.isdigit() or int(identity)<=0:return missing('contract_id_missing')
    if not book(row,side):return missing('invalid_entry_book')
    out.update(side=side.upper(),expiry=expiry,strike=row['strike'],security_id=identity,
               entry_received_at=first['received_at'],entry_ask=row[side+'_ask'],entry_spread=row[side+'_ask']-row[side+'_bid'])
    for h in HORIZONS:
        target=start+timedelta(minutes=h);end=lookup(event['symbol'],target,expiry)
        value={'status':'missing_end'}
        if target.astimezone(IST).time().replace(tzinfo=None)>time(15,30):value={'status':'session_censored'}
        elif end:
            endtime=stamp(end['received_at']);endlocal=endtime.astimezone(IST)
            if endlocal.date()!=local.date() or endlocal.time().replace(tzinfo=None)>time(15,30):value={'status':'session_censored'}
            elif not 0<=(endtime-target).total_seconds()<=90:value={'status':'missing_end'}
            elif end.get('expiry')!=expiry:value={'status':'contract_mismatch'}
            else:
                match=next((r for r in end.get('rows',[]) if r.get('strike')==row['strike'] and str(r.get(side+'_security_id') or '')==identity),None)
                if match is None:value={'status':'contract_mismatch'}
                elif not book(match,side):value={'status':'invalid_exit_book'}
                else:value={'status':'sampled_endpoints','change_per_unit':match[side+'_bid']-row[side+'_ask'],
                            'exit_bid':match[side+'_bid'],'exit_received_at':end['received_at']}
        out[str(h)]=value
    return out

def summary(rows):
    result={}
    for h in HORIZONS:
        values=[r[str(h)]['change_per_unit'] for r in rows if r[str(h)]['status']=='sampled_endpoints']
        result[str(h)]={'events':len(rows),'measured':len(values),'coverage':dict(Counter(r[str(h)]['status'] for r in rows)),
                       'median_bid_minus_ask':median(values) if values else None,
                       'hypothetical_extra_cost_per_unit':{str(c):{'median_after_allowance':median(v-c for v in values) if values else None,
                         'positive_endpoint_share':sum(v>c for v in values)/len(values) if values else None} for c in COSTS}}
    return result

def run(history_path,notification_path):
    uri=lambda p:Path(p).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri(notification_path),uri=True)) as db:
        events=[json.loads(r[0]) for r in db.execute('SELECT payload FROM alert_archive ORDER BY created,id')]
    events=[e for e in events if e.get('symbol') in ('NIFTY','SENSEX') and e.get('kind')=='SETUP CONFIRMED' and e.get('delivery')=='telegram_sent']
    events.sort(key=lambda e:(stamp(e['created_at']),e['id']))
    rows=[];nonoverlap=[];last={}
    with closing(sqlite3.connect(uri(history_path),uri=True)) as db:
        db.execute('BEGIN') # consistent read snapshot, no writes
        def lookup(symbol,at,expiry):
            args=['dhan',symbol,at.astimezone(timezone.utc).isoformat(),(at+timedelta(seconds=90)).astimezone(timezone.utc).isoformat()]
            sql='SELECT payload FROM chain_snapshots WHERE provider=? AND symbol=? AND received_at>=? AND received_at<=?'
            if expiry is not None:sql+=' AND expiry=?';args.append(expiry)
            record=db.execute(sql+' ORDER BY received_at,id LIMIT 1',args).fetchone()
            return json.loads(zlib.decompress(record[0])) if record else None
        for e in events:
            r=study_event(e,lookup);rows.append(r)
            at=stamp(e['created_at']);prior=last.get(e['symbol'])
            # Select episodes BEFORE knowing whether endpoints are measurable.
            if prior is None or (at-prior).total_seconds()>=1800:
                nonoverlap.append(r);last[e['symbol']]=at
    return {'definition':'delivered confirmed setups; creation-time proxy; ATM at first post-event receipt <=90s; same-contract bid-minus-ask endpoints',
            'horizons_minutes':HORIZONS,'all':summary(rows),'nonoverlap30':summary(nonoverlap),
            'by_symbol':{s:summary([r for r in rows if r['symbol']==s]) for s in ('NIFTY','SENSEX')},
            'session_counts':dict(Counter(str(stamp(r['created_at']).astimezone(IST).date()) for r in rows)),
            'rows':rows,'limitations':['Not fills, stop/target results, account P&L or win rates.',
            'No quote-source timestamps; price changes between snapshots and actual execution are unknown.',
            'Hypothetical extra-cost values are sensitivity inputs, not actual taxes/fees.',
            'Creation time is not exact user receipt; overlapping events and historical rule versions are pooled.',
            'No dated lot-size or risk sizing; no overnight results; current CE/PE strategy is not validated by this diagnostic.']}

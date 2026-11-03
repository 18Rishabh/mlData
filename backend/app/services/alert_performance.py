"""Fixed-horizon index observations, not a strategy backtest or calibrated confidence."""
import json
import sqlite3
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime,timedelta,time
from math import ceil
from statistics import median
from app.services.market_data import IST

HORIZONS=(5,15,30,60)


def direction(event):
    kind=event.get('kind','')
    if kind in ('INDICATOR UP','INDICATOR DOWN'):return kind.split()[-1]
    if kind=='SETUP CONFIRMED':return (event.get('setup') or {}).get('direction')
    if kind in ('PATTERN WATCH','CANDLE WATCH'):return (event.get('pattern') or {}).get('direction')
    # WAIT/conflict/invalidations and broad commentary aren't directional entry claims.
    return None


def outcome(event,candles,minutes,now):
    side=direction(event)
    if side not in ('UP','DOWN'):return {'status':'non_directional_or_unclassified'}
    ack=event.get('delivery_evidence',{}).get('api_acknowledged_at')
    if not ack:return {'status':'delivery_time_unknown'}
    try:
        stamp=datetime.fromisoformat(ack)
        if stamp.tzinfo is None:raise ValueError()
    except (ValueError,TypeError):return {'status':'delivery_time_unknown'}
    start=ceil(stamp.timestamp()/60)*60
    local=datetime.fromtimestamp(start,IST)
    end=local+timedelta(minutes=minutes)
    if local.weekday()>=5 or local.time()<time(9,15) or end.date()!=local.date() or end.time()>time(15,30):
        return {'status':'session_censored'}
    if end>now:return {'status':'pending'}
    bars=[candles.get(start+i*60) for i in range(minutes)]
    if any(b is None for b in bars):return {'status':'missing_candles'}
    base=bars[0]['open'];close=bars[-1]['close'];sign=1 if side=='UP' else -1
    high=max(b['high'] for b in bars);low=min(b['low'] for b in bars)
    return {'status':'measured','reference_at':local.isoformat(),'reference_price':base,
            'end_at':end.isoformat(),'return_pct':(close/base-1)*100,
            'directional_return_pct':sign*(close/base-1)*100,
            'favorable_excursion_pct':((high-base) if sign==1 else (base-low))/base*100,
            'adverse_excursion_pct':((base-low) if sign==1 else (high-base))/base*100}


def report(path,start,end,group,now):
    # Inclusive IST dates, bounded by API/CLI caller. Full archive, never UI's last-50 sample.
    a=datetime.combine(start,time.min,IST);b=datetime.combine(end+timedelta(days=1),time.min,IST)
    with closing(sqlite3.connect(path,timeout=10)) as db:
        rows=db.execute('SELECT decision,version,payload FROM alert_archive WHERE created>=? AND created<? ORDER BY created',
                        (a.timestamp(),b.timestamp())).fetchall()
        candles=defaultdict(dict)
        for provider,symbol,stamp,payload in db.execute('SELECT provider,symbol,time,payload FROM alert_candles WHERE time>=? AND time<?',
                                                       (a.timestamp(),b.timestamp())):
            candles[(provider,symbol)][stamp]=json.loads(payload)
        attempts={}
        # ISO offsets vary; compare parsed timestamps, not lexicographic text dates.
        for stamp,status in db.execute('SELECT started,status FROM alert_deliveries WHERE event_id IN (SELECT id FROM alert_archive WHERE created>=? AND created<?)',(a.timestamp(),b.timestamp())):
            attempts[status]=attempts.get(status,0)+1
        coverage=dict(db.execute('SELECT status,COUNT(*) FROM alert_monitor_minutes WHERE minute>=? AND minute<? GROUP BY status',
                                (a.timestamp(),b.timestamp())).fetchall())
    decisions=Counter();cohorts=defaultdict(list);sent=0;exact=0
    for decision,version,payload in rows:
        event=json.loads(payload);decisions[decision]+=1
        if event.get('delivery')!='telegram_sent':continue
        sent+=1
        if event.get('delivery_evidence',{}).get('api_acknowledged_at'):exact+=1
        try:d=datetime.fromisoformat(event['created_at']).astimezone(IST).date()
        except (KeyError,ValueError):continue
        period=d if group=='day' else d-timedelta(days=d.weekday())
        key=(str(period),event.get('symbol'),event.get('kind'),direction(event) or 'UNCLASSIFIED',version)
        provider=event.get('provenance',{}).get('provider')
        cohorts[key].append({str(h):outcome(event,candles[(provider,event.get('symbol'))],h,now) for h in HORIZONS})
    items=[]
    for key,events in sorted(cohorts.items()):
        horizons={}
        for h in map(str,HORIZONS):
            counts=Counter(e[h]['status'] for e in events)
            measured=[e[h] for e in events if e[h]['status']=='measured']
            values=[e['directional_return_pct'] for e in measured]
            horizons[h]={'counts':dict(counts),'sample_size':len(values),
                'positive_share':sum(v>0 for v in values)/len(values) if values else None,
                'median_directional_return_pct':median(values) if values else None,
                'median_adverse_excursion_pct':median(e['adverse_excursion_pct'] for e in measured) if measured else None}
        items.append(dict(period=key[0],symbol=key[1],kind=key[2],direction=key[3],version=key[4],alerts=len(events),horizons=horizons))
    return dict(start=str(start),end=str(end),group=group,events=len(rows),sent=sent,with_acknowledgement_time=exact,
                decisions=dict(decisions),attempts=attempts,monitoring_minutes=coverage,items=items,
                reliability='Not established',note='Descriptive index movement after API acknowledgement, not trading returns or win probability. Reference is the first subsequent 1m open. Overlapping alerts are correlated. Missing data and unknown legacy timing are excluded; no recipient read time is known.')

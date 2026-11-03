"""Offline pilot from exported alerts + sampled chain spot. Never implies OHLC accuracy."""
import argparse,csv,json,math
from bisect import bisect_left
from collections import Counter,defaultdict
from datetime import datetime,timedelta,time
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.alert_performance import direction
from app.services.market_data import IST


def run(data):
    prices=defaultdict(dict)
    for p in data['spots']:
        if type(p.get('spot')) in (int,float) and math.isfinite(p['spot']) and p['spot']>0:
            prices[p['symbol']][datetime.fromisoformat(p['time']).timestamp()]=p['spot']
    times={s:sorted(p) for s,p in prices.items()};rows=[]
    for e in data['events']:
        view=e.get('market_view') or {};stamp=datetime.fromisoformat(e['created_at']);side=direction(e)
        row=dict(id=e['id'],symbol=e['symbol'],kind=e['kind'],key=e['key'],observed_at=e['observed_at'],created_at=e['created_at'],
                 day=str(stamp.astimezone(IST).date()),direction=side,broader_direction=view.get('direction'),phase=view.get('phase'),
                 confidence=view.get('confidence'),conflict=side in ('UP','DOWN') and view.get('direction') in ('UP','DOWN') and side!=view['direction'])
        samples=times.get(e['symbol'],[]);i=bisect_left(samples,stamp.timestamp())
        for h in (5,15,30,60):
            status='non_directional_or_unclassified';result=None
            if side in ('UP','DOWN'):
                local=stamp.astimezone(IST)
                if local.time()<time(9,15) or (local+timedelta(minutes=h)).time()>time(15,30):status='session_censored'
                elif i>=len(samples) or samples[i]-stamp.timestamp()>90:status='missing_start'
                else:
                    target=samples[i]+h*60;j=bisect_left(samples,target)
                    if datetime.fromtimestamp(target,IST).time()>time(15,30):status='session_censored'
                    elif j>=len(samples) or samples[j]-target>90:status='missing_end'
                    elif datetime.fromtimestamp(samples[j],IST).date()!=local.date() or datetime.fromtimestamp(samples[j],IST).time()>time(15,30):status='session_censored'
                    elif any(b-a>120 for a,b in zip(samples[i:j],samples[i+1:j+1])):status='sampling_gap'
                    else:
                        status='sampled_proxy';base=prices[e['symbol']][samples[i]];end=prices[e['symbol']][samples[j]]
                        result=(end/base-1)*100*(1 if side=='UP' else -1)
                        if h==15:row.update(reference_time=datetime.fromtimestamp(samples[i],IST).isoformat(),reference_price=base,
                                             outcome_time=datetime.fromtimestamp(samples[j],IST).isoformat(),outcome_price=end)
            row[f'status_{h}']=status;row[f'return_{h}']=result
        rows.append(row)
    def stats(items,h=15):
        vals=[r[f'return_{h}'] for r in items if r[f'return_{h}'] is not None]
        return dict(alerts=len(items),measured=len(vals),positive_share=sum(v>0 for v in vals)/len(vals) if vals else None,
                    median_directional_pct=median(vals) if vals else None,coverage=dict(Counter(r[f'status_{h}'] for r in items)))
    groups={}
    for field in ('day','symbol','kind','confidence','conflict','phase'):
        grouping=defaultdict(list)
        for r in rows:grouping[str(r[field])].append(r)
        groups[field]={k:stats(v) for k,v in sorted(grouping.items())}
    # Non-overlap sensitivity: one directional observation per symbol per 15-minute episode.
    chosen=[];last={}
    for r in sorted(rows,key=lambda r:datetime.fromisoformat(r['created_at'])):
        if r['return_15'] is None:continue
        t=datetime.fromisoformat(r['reference_time']).timestamp()
        if t-last.get(r['symbol'],-1e20)>=900:chosen.append(r);last[r['symbol']]=t
    measured=[r for r in rows if r['return_15'] is not None]
    summary=dict(events=len(rows),directional=sum(r['direction'] in ('UP','DOWN') for r in rows),
                 horizons={str(h):stats(rows,h) for h in (5,15,30,60)},groups=groups,nonoverlap15=stats(chosen),
                 worst=sorted(measured,key=lambda r:r['return_15'])[:6],best=sorted(measured,key=lambda r:r['return_15'],reverse=True)[:6],
                 limitation='Creation-time proxy and sampled spot endpoints only. No exact delivery times, true OHLC excursions, matched baseline, rule-version control or validated reliability. Correlated events; no profitability inference.')
    return summary,rows


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--input',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();summary,rows=run(json.loads(Path(args.input).read_text(encoding='utf-8')))
    out=Path(args.output);out.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    with out.with_suffix('.csv').open('w',encoding='utf-8',newline='') as f:
        fields=sorted({k for r in rows for k in r});writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    print(json.dumps({k:summary[k] for k in ('events','directional','horizons','nonoverlap15','groups')},indent=2))

"""Offline OHLC diagnostic. Legacy event-creation proxy is never persisted as delivery evidence."""
import argparse,csv,json,math,sys
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from pathlib import Path
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.alert_performance import outcome,direction,HORIZONS
from app.services.market_data import IST


def run(events,history,retrieved):
    bars={};coverage={}
    for symbol,items in history.items():
        mapped={};invalid=0;counts=Counter()
        for bar in items:
            t=datetime.fromisoformat(bar['time']);values=[bar[k] for k in ('open','high','low','close')]
            if not t.tzinfo or t.second or t.microsecond or not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in values) or not bar['low']<=min(bar['open'],bar['close'])<=max(bar['open'],bar['close'])<=bar['high']:
                invalid+=1;continue
            epoch=int(t.timestamp())
            if epoch in mapped:raise ValueError('Duplicate historical timestamps: review before scoring')
            mapped[epoch]=bar;counts[str(t.astimezone(IST).date())]+=1
        bars[symbol]=mapped;coverage[symbol]={'valid':len(mapped),'invalid':invalid,'days':dict(counts)}
    rows=[];context=[]
    for event in events:
        if event.get('symbol')=='SYSTEM':continue
        created=datetime.fromisoformat(event['created_at']);view=event.get('market_view') or {}
        candle_map=bars.get(event['symbol'],{})
        # This synthetic clock is used only inside this offline experiment, never archive/UI.
        proxy={**event,'delivery_evidence':{'api_acknowledged_at':event['created_at']}}
        known_end=int(created.timestamp())//60*60
        prior=[candle_map.get(known_end-i*60) for i in range(1,7)]
        baseline=None
        if all(prior) and all(datetime.fromtimestamp(known_end-i*60,IST).date()==created.astimezone(IST).date() for i in range(1,7)):
            delta=prior[0]['close']-prior[-1]['close'];baseline='UP' if delta>0 else 'DOWN' if delta<0 else None
        row=dict(id=event['id'],symbol=event['symbol'],kind=event['kind'],key=event['key'],created_at=event['created_at'],observed_at=event['observed_at'],
                 day=str(created.astimezone(IST).date()),week=str(created.astimezone(IST).date()-timedelta(days=created.astimezone(IST).weekday())),
                 direction=direction(event),phase=view.get('phase'),confidence=view.get('confidence'),broader_direction=view.get('direction'),baseline_direction=baseline)
        for h in HORIZONS:
            result=outcome(proxy,candle_map,h,retrieved)
            row[f'status_{h}']=result['status'];row[f'return_{h}']=result.get('directional_return_pct')
            if result['status']=='measured':
                row[f'baseline_{h}']=result['return_pct']*(1 if baseline=='UP' else -1) if baseline else None
                row[f'mfe_{h}']=result['favorable_excursion_pct'];row[f'mae_{h}']=result['adverse_excursion_pct']
                if h==15:row.update(reference_at=result['reference_at'],reference_price=result['reference_price'],end_at=result['end_at'])
        rows.append(row)
        if event['kind']=='MARKET VIEW' and view.get('direction') in ('UP','DOWN'):
            context_proxy={**proxy,'kind':'INDICATOR '+view['direction']}
            result=outcome(context_proxy,candle_map,15,retrieved)
            context.append({'phase':view.get('phase'),'status_15':result['status'],'return_15':result.get('directional_return_pct')})
    def stats(items,h=15):
        vals=[r[f'return_{h}'] for r in items if r[f'return_{h}'] is not None]
        paired=[r for r in items if r.get(f'return_{h}') is not None and r.get(f'baseline_{h}') is not None]
        return dict(records=len(items),measured=len(vals),positive_share=sum(v>0 for v in vals)/len(vals) if vals else None,
                    median_directional_pct=median(vals) if vals else None,coverage=dict(Counter(r[f'status_{h}'] for r in items)),
                    paired_baseline_n=len(paired),paired_alert_positive_share=sum(r[f'return_{h}']>0 for r in paired)/len(paired) if paired else None,
                    baseline_positive_share=sum(r[f'baseline_{h}']>0 for r in paired)/len(paired) if paired else None,
                    median_alert_minus_baseline_pct=median(r[f'return_{h}']-r[f'baseline_{h}'] for r in paired) if paired else None,
                    median_favorable_excursion_pct=median([r[f'mfe_{h}'] for r in items if r.get(f'mfe_{h}') is not None]) if any(r.get(f'mfe_{h}') is not None for r in items) else None,
                    median_adverse_excursion_pct=median([r[f'mae_{h}'] for r in items if r.get(f'mae_{h}') is not None]) if any(r.get(f'mae_{h}') is not None for r in items) else None)
    groups={}
    for field in ('day','week','symbol','kind','confidence','phase'):
        grouped=defaultdict(list)
        for r in rows:grouped[str(r[field])].append(r)
        groups[field]={k:stats(v) for k,v in sorted(grouped.items())}
    chosen=[];last={}
    for row in sorted(rows,key=lambda r:datetime.fromisoformat(r['created_at'])):
        if row['return_15'] is None:continue
        t=datetime.fromisoformat(row['reference_at']).timestamp()
        if t-last.get(row['symbol'],-1e20)>=900:chosen.append(row);last[row['symbol']]=t
    measured=[r for r in rows if r['return_15'] is not None]
    return dict(clock='creation-time proxy; actual delivery unknown',retrieved_at=retrieved.isoformat(),candle_coverage=coverage,
                horizons={str(h):stats(rows,h) for h in HORIZONS},groups=groups,nonoverlap15=stats(chosen),
                context_direction15=stats(context),worst=sorted(measured,key=lambda r:r['return_15'])[:6],best=sorted(measured,key=lambda r:r['return_15'],reverse=True)[:6]),rows


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--events',required=True);parser.add_argument('--candles',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();events=json.loads(Path(args.events).read_text(encoding='utf-8'))['events'];history=json.loads(Path(args.candles).read_text(encoding='utf-8'))['symbols']
    summary,rows=run(events,history,datetime.now(IST));path=Path(args.output);path.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    with path.with_suffix('.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=sorted({k for r in rows for k in r}));writer.writeheader();writer.writerows(rows)
    print(json.dumps({k:summary[k] for k in ('horizons','nonoverlap15','context_direction15')},indent=2))

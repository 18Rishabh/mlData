"""Price-relative level ladder. Reference distance is not strength or probability."""
from datetime import date
import math
from app.services.market_data import IST, timestamp


def finite(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0


def level_map(research,bars,lines,zones,symbol,as_of):
    close=bars[-1]['close'];candidates=[];daily=[]
    def add(price,label,basis,kind,available,low=None,high=None):
        if not finite(price) or available is None or available>as_of:return
        side='resistance' if price>close else 'support' if price<close else 'at_close'
        row={'price':round(price,2),'label':label,'basis':basis,'classification':kind,
             'side':side,'available_at':available.isoformat(),'low':low,'high':high}
        candidates.append(row)
        if kind=='daily_reference':daily.append(row)
    for level in research.get('levels',[]):
        if level.get('name') in ('Previous-day high','Previous-day low'):
            add(level.get('price'),level['name'],'Completed prior-day price','daily_reference',timestamp(level.get('available_at')))
    pivots=research.get('daily_pivots') or {}
    try:valid=date.fromisoformat(pivots['source_date'])<as_of.astimezone(IST).date()
    except (KeyError,ValueError,TypeError):valid=False
    if valid and pivots.get('method')=='Classic':
        opened=as_of.astimezone(IST).replace(hour=9,minute=15,second=0,microsecond=0)
        for pivot in pivots.get('levels',[])[:7]:
            add(pivot.get('price'),'Pivot '+str(pivot.get('name')),'Calculated daily Classic pivot','calculated_pivot',opened)
    for zone in zones:
        if zone['kind']=='DEMAND CANDIDATE' and zone['high']<close:
            add(zone['high'],'Demand zone','Confirmed 5m price pivot','price_zone',timestamp(zone['confirmed_at']),zone['low'],zone['high'])
        elif zone['kind']=='SUPPLY CANDIDATE' and zone['low']>close:
            add(zone['low'],'Supply zone','Confirmed 5m price pivot','price_zone',timestamp(zone['confirmed_at']),zone['low'],zone['high'])
    # Round-number references fill missing ceiling context; never presented as observed resistance.
    step=500 if symbol=='SENSEX' else 100
    for i in range(3):
        add((math.floor(close/step)+1+i)*step,'Round-number watch','Round reference; unconfirmed','round_reference',as_of)
    def ordered(side):
        result=[]
        for row in sorted((r for r in candidates if r['side']==side),key=lambda r:abs(r['price']-close)):
            if any(abs(r['price']-row['price'])<.01 for r in result):continue
            result.append(row)
            if len(result)==3:break
        return result
    major=sorted(daily,key=lambda r:abs(r['price']-close))[:2]
    return {'close':close,'above':ordered('resistance'),'below':ordered('support'),'major':major,
            'dynamic':[{'label':name,'price':values[-1]} for name,values in lines.items()],
            'observed_ceiling_available':any(r['side']=='resistance' and r['classification'] in ('daily_reference','price_zone') for r in candidates),
            'note':'Major means daily price context, not a tested strength rating. Pivots are calculated; round references are unconfirmed. No targets or profit probabilities.'}

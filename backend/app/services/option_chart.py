"""Exact current-contract charts; historical candles are not replay evidence."""
from datetime import timedelta
from app.models.schemas import ResearchView
from app.services.structure_engine import aggregate, frame_analysis
from app.services.technical_context import chart_technicals
from app.services.indicator_signals import observations
from app.services.market_data import IST


def option_research(candles, now):
    grouped={str(m):aggregate(candles,m,now) for m in (1,5,15)}
    frames=[frame_analysis(grouped[str(m)],m,now) for m in (1,5,15)]
    emas={}
    for key,bars in grouped.items():
        emas[key]={}
        for period in (20,30,50,200):
            points=[]
            if len(bars)>=period:
                value=sum(b.close for b in bars[:period])/period
                for i in range(period-1,len(bars)):
                    if i>=period:value+=(bars[i].close-value)*2/(period+1)
                    points.append({'time':int(bars[i].time.timestamp()),'value':round(value,2)})
            emas[key][str(period)]=points[-240:]
    technical={str(f.minutes):chart_technicals(grouped[str(f.minutes)],f.history_complete) for f in frames}
    for key,bars in grouped.items():
        points=[];day=None;weighted=volume=0;valid=False;previous=None
        for b in bars:
            local=b.time.astimezone(IST)
            if day!=local.date():
                day=local.date();weighted=volume=0;valid=local.hour==9 and local.minute==15;previous=None
            if previous is not None and b.time-previous!=timedelta(minutes=int(key)):valid=False
            previous=b.time
            if b.volume is None or b.volume<0:valid=False
            if valid:
                weighted+=(b.high+b.low+b.close)/3*b.volume;volume+=b.volume
                if volume>0:points.append({'time':int(b.time.timestamp()),'value':weighted/volume})
        technical[key]['vwap']=points[-240:]
    return ResearchView(frames=frames,chart_bars={k:v[-240:] for k,v in grouped.items()},chart_emas=emas,
        chart_technicals=technical,
        indicator_signals={k:observations(v,int(k),now) for k,v in grouped.items()},
        levels=[],breakouts=[],zones=[],scenarios=[],option_summary={},notes=['Exact option premium; bullish PE premium does not mean bullish index.'])

"""Bounded deterministic PNG charts. No network, orders or fabricated volume."""
from datetime import date, timedelta
from io import BytesIO
import math
import threading
from app.services.market_data import IST, timestamp
from app.services.chart_levels import level_map

VERSION = 'telegram-chart-v2'
RENDER_LOCK = threading.Lock()  # Matplotlib's global font/render caches are not thread safe.


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def chart_data(snapshot, minutes, now, *, historical_day=None):
    """Live by default. Offline session review is explicit and never used by the sender."""
    if minutes not in (5, 15):
        raise ValueError('Only 5m and 15m charts are supported.')
    data = snapshot.model_dump(mode='json') if hasattr(snapshot, 'model_dump') else snapshot
    research = data.get('research') or {}
    watch = (research.get('level_watch') or {}).get(str(minutes), {})
    frame=next((f for f in research.get('frames',[]) if f.get('minutes')==minutes),{})
    if data.get('provider') == 'mock' or (data.get('quality') or {}).get('status')=='mock':
        raise ValueError('Simulated data is not a market chart.')
    if historical_day is None and (not (data.get('quality') or {}).get('usable_for_analysis') or not research.get('live_usable') or watch.get('status') != 'READY'):
        raise ValueError('Fresh complete live data is required. No simulated fallback.')
    if frame.get('history_complete') is not True:
        raise ValueError('Timeframe history contains missing candles.')
    as_of = timestamp(watch.get('as_of'))
    if not as_of or not 0 <= (now-as_of).total_seconds():
        raise ValueError('Closed-candle evidence is stale or future dated.')
    if historical_day is None and (now-as_of).total_seconds()>minutes*60+120:
        raise ValueError('Closed-candle evidence is stale or future dated.')
    if historical_day is not None:
        historical_day=date.fromisoformat(str(historical_day))
        if historical_day!=as_of.astimezone(IST).date() or historical_day>now.astimezone(IST).date():
            raise ValueError('Requested session does not match the completed dataset date.')
        local=now.astimezone(IST)
        if historical_day==local.date() and local.hour*60+local.minute<15*60+30:
            raise ValueError('Current-day session review is available only after market close.')
    raw = (research.get('chart_bars') or {}).get(str(minutes), [])
    if not raw or len(raw) > 240:
        raise ValueError('Bounded closed candles unavailable.')
    bars = []
    previous = None
    for bar in raw:
        at = timestamp(bar.get('time'))
        if not at or previous and at <= previous or any(not finite(bar.get(k)) or bar[k] <= 0 for k in ('open','high','low','close')):
            raise ValueError('Invalid chart candles.')
        if bar['high'] < max(bar['open'],bar['close'],bar['low']) or bar['low'] > min(bar['open'],bar['close'],bar['high']):
            raise ValueError('Invalid chart OHLC range.')
        previous = at
        if at+timedelta(minutes=minutes) <= as_of:
            bars.append({**bar, 'at':at})
    if not bars or bars[-1]['at']+timedelta(minutes=minutes) != as_of:
        raise ValueError('Closed candle and evidence timestamps differ.')
    bars = [b for b in bars if b['at'].astimezone(IST).date()==historical_day] if historical_day else bars[-72:]
    if not bars:raise ValueError('Requested session bars unavailable.')
    lines = {}
    for name in ('DEMA10','DEMA20','DEMA50'):
        lookup = {timestamp(p.get('time')):p['value'] for p in watch.get('lines',{}).get(name,[]) if finite(p.get('value'))}
        lines[name] = [lookup.get(b['at']) for b in bars]
    levels = []
    for kind in ('support','resistance'):
        for level in watch.get(kind,[])[:2]:
            available = timestamp(level.get('available_at'))
            if finite(level.get('price')) and available and available <= as_of:
                levels.append({**level, 'kind':kind})
    zones = []
    # Existing zones are confirmed on 5m candles even when the price chart is 15m.
    for zone in research.get('zones',[])[:6]:
        confirmed = timestamp(zone.get('confirmed_at'))
        if zone.get('kind') in ('DEMAND CANDIDATE','SUPPLY CANDIDATE') and confirmed and confirmed <= as_of and all(finite(zone.get(k)) for k in ('low','high')) and 0 < zone['low'] <= zone['high']:
            zones.append(zone)
    symbol = data['market']['symbol']
    if symbol not in ('NIFTY','BANKNIFTY','SENSEX'):
        raise ValueError('Unsupported index.')
    chain = data.get('options') or {}
    received = timestamp(chain.get('received_at')); source = timestamp(chain.get('source_at'))
    chain_ok = (chain.get('symbol') == symbol and received is not None and 0 <= (now-received).total_seconds() <= 60
                and (source is None or 0 <= (now-source).total_seconds() <= 60))
    if historical_day is not None:
        # A fresh HTTP receipt after close cannot authenticate closing-time OI/volume.
        chain_ok=chain.get('symbol')==symbol and source is not None and received is not None and 0<=(as_of-source).total_seconds()<=60 and 0<=(received-source).total_seconds()<=60
    try:
        chain_ok = chain_ok and date.fromisoformat(chain['expiry']) >= (historical_day or now.astimezone(IST).date())
    except (ValueError, KeyError, TypeError):
        chain_ok = False
    spot = bars[-1]['close']
    rows = chain.get('rows',[])
    if not isinstance(rows,list) or len(rows)>1000:
        chain_ok = False
    options = sorted(sorted([r for r in rows if isinstance(r,dict) and finite(r.get('strike')) and r['strike']>0], key=lambda r:abs(r['strike']-spot))[:11],key=lambda r:r['strike']) if chain_ok else []
    if len({r['strike'] for r in options})!=len(options):
        raise ValueError('Duplicate option strikes.')
    for row in options:
        for key in ('ce_oi','pe_oi','ce_volume','pe_volume'):
            if row.get(key) is not None and (not finite(row[key]) or row[key]<0):
                raise ValueError('Invalid option OI or volume.')
    level_note=' | '.join(f"{l['kind'].title()} {l['price']:,.2f}" for l in levels) or 'Nearby levels unavailable'
    trend_note=' | '.join(f"{name}: {values[-1]:,.2f}" if values[-1] is not None else name+': warming up' for name,values in lines.items())
    ladder=level_map(research,bars,lines,zones,symbol,as_of)
    next_note=' / '.join(f"{r['price']:,.2f} ({r['label']})" for r in ladder['above'])
    return {'symbol':symbol,'minutes':minutes,'as_of':as_of,'bars':bars,'lines':lines,'levels':levels,'zones':zones,
            'historical':historical_day is not None,
            'level_map':ladder,
            'options':options,'expiry':chain.get('expiry') if options else None,'option_received':received if options else None,
            'option_timing':'Source time verified' if source else 'Receipt time only; source time unavailable',
            'events':[e for e in watch.get('events',[]) if e.get('observed_at')==watch.get('as_of')],
            'caption':('SESSION REVIEW - not a live alert\n' if historical_day else '')+f"{symbol} | {minutes}m closed candles | {as_of.astimezone(IST):%d %b %H:%M} IST\n"
                      +level_note+'\n'+trend_note+'\n'
                      +'Next above: '+next_note+'\n'
                      'Shading: confirmed 5m price-pivot zone candidates, not resting orders.\n'
                      'Options OI and volume are expiry-specific snapshots, not index volume or trade signals. Missing values remain unavailable.'}


def render_chart(payload):
    # Lazy imports keep a disabled worker usable before the optional dependency is installed.
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import Rectangle
    from matplotlib.ticker import FuncFormatter
    with RENDER_LOCK:
        figure = Figure(figsize=(12,12),dpi=130,facecolor='#0b1825')
        FigureCanvasAgg(figure)
        axes = figure.subplots(3,1,gridspec_kw={'height_ratios':[3.5,1,1]})
        figure.subplots_adjust(left=.085,right=.73,top=.91,bottom=.12,hspace=.43)
        for ax in axes:
            ax.set_facecolor('#102333');ax.tick_params(colors='#b6cadb',labelsize=8)
            for spine in ax.spines.values():spine.set_color('#355063')
            ax.grid(alpha=.15,color='#86a2b6');ax.set_axisbelow(True)
        ax=axes[0];bars=payload['bars'];xs=list(range(len(bars)))
        for i,b in enumerate(bars):
            color='#55d8b0' if b['close']>=b['open'] else '#ff7b85'
            ax.vlines(i,b['low'],b['high'],color=color,linewidth=.8)
            ax.add_patch(Rectangle((i-.3,min(b['open'],b['close'])),.6,max(abs(b['close']-b['open']),.02),facecolor=color,edgecolor=color))
            if i and b['at'].astimezone(IST).date()!=bars[i-1]['at'].astimezone(IST).date():ax.axvline(i-.5,color='#7892a6',ls=':',alpha=.6)
        missing=[]
        for (name,values),color in zip(payload['lines'].items(),('#f3d565','#75c8ff','#c794ff')):
            if any(v is not None for v in values):
                ax.plot(xs,[float('nan') if v is None else v for v in values],color=color,lw=1.4,label=name)
            if values[-1] is None:missing.append(name)
        ladder=payload.get('level_map') or {}
        ladder_rows=ladder.get('above',[])+ladder.get('below',[])+ladder.get('major',[])
        low=min([b['low'] for b in bars]+[r['price'] for r in ladder_rows]);high=max([b['high'] for b in bars]+[r['price'] for r in ladder_rows]);pad=max((high-low)*.08,1)
        for z in payload['zones']:
            if z['high']<low-pad or z['low']>high+pad:continue
            confirmed=timestamp(z['confirmed_at'])
            start=next((i for i,b in enumerate(bars) if b['at']>=confirmed),len(bars))
            if start==len(bars):continue
            color='#55d8b0' if z['kind']=='DEMAND CANDIDATE' else '#ff7b85'
            ax.add_patch(Rectangle((start-.5,z['low']),len(bars)-start,z['high']-z['low'],facecolor=color,edgecolor='none',alpha=.12))
        selected=[]
        for level in ladder_rows:
            if any(abs(x['price']-level['price'])<.01 for x in selected):continue
            selected.append(level)
        annotations=[]
        for level in selected:
            if not low-pad<=level['price']<=high+pad:continue
            color='#55d8b0' if level['side']=='support' else '#ff7b85'
            if level['classification']=='round_reference':color='#e6b967'
            known=timestamp(level['available_at'])
            start=next((i for i,b in enumerate(bars) if b['at']>=known),len(bars))
            ax.hlines(level['price'],max(-.5,start-.5),len(bars)+8,color=color,ls=':' if level['classification']=='round_reference' else '--',lw=1.1 if level['classification']=='daily_reference' else .7)
            if level in ladder.get('above',[]):tag='R'+str(ladder['above'].index(level)+1)
            elif level in ladder.get('below',[]):tag='S'+str(ladder['below'].index(level)+1)
            else:tag='Daily'
            annotations.append((level['price'],tag,color))
        previous=None
        for price,tag,color in sorted(annotations):
            text_y=price if previous is None else max(price,previous+(high-low+2*pad)*.05)
            previous=text_y
            ax.annotate(f"{tag}\n{price:,.2f}",xy=(len(bars)-.5,price),xytext=(len(bars)+1,text_y),
                        color=color,fontsize=7,va='center',arrowprops={'arrowstyle':'-','color':color,'lw':.6},
                        bbox={'facecolor':'#102333','edgecolor':'none','alpha':.9})
        ax.axhline(bars[-1]['close'],color='#dce9f2',lw=.8,alpha=.6)
        ax.set_ylim(low-pad,high+pad);ax.set_xlim(-1,len(bars)+10);ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:,.0f}'))
        ticks=list(range(0,len(bars),max(1,len(bars)//6)));ax.set_xticks(ticks,[bars[i]['at'].astimezone(IST).strftime('%d %b\n%H:%M') for i in ticks])
        ax.set_title('PRICE + DEMA | green: support/demand | red: above | gold: round watch',color='#dbeaf2',fontsize=9,loc='left',pad=12)
        handles,labels=ax.get_legend_handles_labels()
        if handles:ax.legend(loc='upper left',facecolor='#102333',labelcolor='#dbeaf2',fontsize=8)
        if missing:ax.text(.01,.02,'Warm-up unavailable: '+', '.join(missing),transform=ax.transAxes,color='#f3d565',fontsize=8)
        side=figure.add_axes([.765,.12,.22,.79]);side.set_axis_off()
        def heading(y,title,color):side.text(0,y,title,color=color,fontsize=10,weight='bold',va='top')
        def item(y,row,prefix):
            value=f"{row['price']:,.2f}"
            if row.get('low') is not None:value=f"{row['low']:,.2f}-{row['high']:,.2f}"
            side.text(0,y,prefix+' '+value,color='#deedf5',fontsize=9,weight='bold',va='top')
            side.text(0,y-.025,row['label'],color='#b6cadb',fontsize=8,va='top')
            basis={'calculated_pivot':'CALCULATED / not tested','round_reference':'ROUND WATCH / unconfirmed','price_zone':'PRICE-PIVOT CANDIDATE','daily_reference':'DAILY PRICE REFERENCE'}.get(row['classification'],'Reference')
            side.text(0,y-.047,basis,color='#e6b967',fontsize=7,va='top')
        heading(.99,'NEXT ABOVE CLOSE','#ff9198')
        for i,row in enumerate(ladder.get('above',[])):item(.95-i*.09,row,'R'+str(i+1))
        heading(.66,'NEXT BELOW CLOSE','#55d8b0')
        for i,row in enumerate(ladder.get('below',[])):item(.62-i*.09,row,'S'+str(i+1))
        heading(.33,'MAJOR / DAILY CONTEXT','#c9b0ff')
        for i,row in enumerate(ladder.get('major',[])):item(.29-i*.08,row,'')
        if not ladder.get('major'):side.text(0,.28,'Daily price references unavailable',color='#b6cadb',fontsize=8,va='top')
        heading(.10,'DYNAMIC DEMA LINES','#b6cadb')
        for i,row in enumerate(ladder.get('dynamic',[])):
            value=f"{row['price']:,.2f}" if row['price'] is not None else 'Warm-up'
            side.text(0,.065-i*.025,row['label']+'  '+value,color='#b6cadb',fontsize=8,va='top')
        rows=payload['options']
        for panel,key,title in ((axes[1],'oi','OPEN INTEREST'),(axes[2],'volume','REPORTED OPTION VOLUME (cumulative snapshot)')):
            panel.set_title(title+' | selected expiry, nearest strikes',color='#dbeaf2',fontsize=10,loc='left',pad=9)
            if not rows:
                unavailable='Time-matched closing option data unavailable' if payload.get('historical') else 'Fresh matched option chain unavailable'
                panel.text(.5,.5,unavailable,ha='center',va='center',transform=panel.transAxes,color='#f3d565');panel.set_xticks([]);panel.set_yticks([]);continue
            indices=list(range(len(rows)));unknown=0
            for side,offset,color,label in (('ce',-.2,'#73b9ff','Call'),('pe',.2,'#d39bff','Put')):
                vals=[r.get(side+'_'+key) for r in rows];unknown+=sum(v is None for v in vals)
                panel.bar([i+offset for i in indices],[float('nan') if v is None else v for v in vals],width=.38,color=color,label=label)
            panel.set_xticks(indices,[f"{r['strike']:g}" for r in rows],rotation=30);panel.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v/100000:.1f}L' if v>=100000 else f'{v:g}'))
            panel.legend(facecolor='#102333',labelcolor='#dbeaf2',fontsize=7,loc='upper right')
            if unknown:panel.text(.01,.94,f'{unknown} missing values omitted, not zero',va='top',transform=panel.transAxes,color='#f3d565',fontsize=7)
        label='SYNTHETIC TEST / ' if payload.get('synthetic_test') else 'SESSION REVIEW / ' if payload.get('historical') else ''
        figure.text(.085,.965,label+f"{payload['symbol']}  /  {payload['minutes']}m CHART BRIEF",color='#e1f1f8',fontsize=16,weight='bold')
        figure.text(.085,.935,f"Closed through {payload['as_of'].astimezone(IST):%d %b %Y %H:%M} IST   |   Index volume unavailable; options shown separately",color='#b6cadb',fontsize=9)
        received=payload['option_received']
        figure.text(.085,.065,f"Options expiry: {payload['expiry'] or 'Unavailable'}  |  Received: {received.astimezone(IST).strftime('%H:%M:%S IST') if received else 'Unavailable'}\n{payload['option_timing']}  |  OI/volume: broker-reported units; no lot conversion",color='#b6cadb',fontsize=8,linespacing=1.7)
        footer='SESSION REVIEW: market closed / stale live inputs. Not a current trading alert.' if payload.get('historical') else 'Observations only; no buy/sell recommendation or order execution.'
        figure.text(.085,.025,'Pivots: calculated. Round watch: unconfirmed. Major: daily context, not strength.\n'+footer,color='#e9c88b',fontsize=8)
        image=BytesIO();figure.savefig(image,format='png',facecolor=figure.get_facecolor());figure.clear()
        content=image.getvalue()
        if len(content)>8*1024*1024:raise ValueError('Chart exceeds image size bound.')
        return content

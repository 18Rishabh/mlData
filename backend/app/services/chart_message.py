"""Plain-language chart explanation and safe, secret-free view links."""
from urllib.parse import urlencode, urlsplit
from app.services.market_data import IST, timestamp
from app.services.chart_image import chart_data


def chart_explanation(payload):
    close=payload['bars'][-1]['close'];values=[payload['lines'][k][-1] for k in ('DEMA10','DEMA20','DEMA50')]
    if any(v is None for v in values):
        trend='Trend alignment unavailable: one or more DEMA lines need more history.'
    elif close>values[0]>values[1]>values[2]:
        trend='The close is above DEMA10/20/50 in upward order. This describes past candles, not the next move.'
    elif close<values[0]<values[1]<values[2]:
        trend='The close is below DEMA10/20/50 in downward order. This describes past candles, not the next move.'
    else:
        trend='Price and DEMA lines are mixed; this snapshot does not establish clean trend alignment.'
    return {'title':'What the chart is saying','trend':trend,
            'levels':'R1/R2/R3 are the nearest references above the close; S1/S2/S3 are below. A calculated pivot is not tested resistance, and a round-number watch is unconfirmed.',
            'zones':'Green/red areas on the photo and boundary lines in the interactive chart mark confirmed price-pivot demand/supply candidates, not measured resting orders.',
            'risk':'A line can fail. Missing OI or volume is unavailable, not zero. No automatic order or buy/sell recommendation.',
            'timing':'Session review: not a live entry alert.' if payload.get('historical') else 'Completed-candle observation; compare the source time before using it.'}


def chart_payload(snapshot,minutes,now,allow_review=False):
    try:
        payload=chart_data(snapshot,minutes,now)
    except ValueError:
        if not allow_review:raise
        data=snapshot.model_dump(mode='json') if hasattr(snapshot,'model_dump') else snapshot
        at=timestamp(((data.get('research') or {}).get('level_watch') or {}).get(str(minutes),{}).get('as_of'))
        if at is None:raise ValueError('Session timestamp unavailable.') from None
        payload=chart_data(snapshot,minutes,now,historical_day=at.astimezone(IST).date())
    payload['explanation']=chart_explanation(payload)
    return payload


def chart_message(payload,origin,*,private_chat=True):
    parsed=urlsplit(origin)
    if parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
        raise ValueError('Safe dashboard origin required.')
    origin=origin.rstrip('/')+'/'
    def link(layout,zoom='session'):
        return origin+'?'+urlencode({'view':'charts','telegram':'1','symbol':payload['symbol'],'tf':payload['minutes'],'layout':layout,'zoom':zoom})
    close=payload['bars'][-1]['close'];ladder=payload.get('level_map',{})
    refs=' / '.join(f"{r['price']:,.2f}" for r in ladder.get('above',[])) or 'Unavailable'
    below=ladder.get('below',[]);row=below[0] if below else None
    support=(f"{row['low']:,.2f}-{row['high']:,.2f}" if row and row.get('low') is not None else f"{row['price']:,.2f}" if row else 'Unavailable')
    explain=chart_explanation(payload)
    trigger=payload.get('delivery_reason','')
    details='; '.join(f"{e.get('name','Level')} {e.get('state','')} @ {e['price']:,.2f}" for e in payload.get('delivery_crossings',[])[:2] if isinstance(e.get('price'),(int,float)))
    caption=(f"{payload['symbol']} | {payload['minutes']}m | {payload['as_of'].astimezone(IST):%d %b %Y %H:%M} IST\n"
             +('SESSION REVIEW - NOT LIVE\n' if payload.get('historical') else 'Closed-candle observation\n')
             +(trigger+'\n' if trigger else '')+(details+'\n' if details else '')
             +f"Close: {close:,.2f}\nNext above: {refs}\nNearest below: {support}\n\n"
             +'What it says: '+explain['trend']+'\nPivots: calculated. Round watches: unconfirmed. Zones: price-derived.\n'
             +'Open the interactive chart inside Telegram below: pinch/zoom, pan, tap candles and resize the explanation text. Private network: keep Tailscale connected. The chart loads latest evidence; compare timestamps.')
    keyboard=[
        [{'text':'Open chart inside Telegram','web_app':{'url':link('full','near')}}],
        [{'text':'Levels + explanation','web_app':{'url':link('levels')}},{'text':'Clean chart','web_app':{'url':link('clean')}}]]
    if not private_chat:
        keyboard=[[{'text':b['text'].replace('inside Telegram','workspace'),'url':b['web_app']['url']} for b in row] for row in keyboard]
        caption=caption.replace('inside Telegram below','in the workspace below')
    return {'caption':caption[:1000],'reply_markup':{'inline_keyboard':keyboard}}

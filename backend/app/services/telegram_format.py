"""Escaped, bounded Telegram HTML; presentation never determines alert eligibility."""
from datetime import datetime
from html import escape
import math
from urllib.parse import urlsplit
from app.services.market_data import IST


def text(value, limit=350):
    # Bound escaped output too, without cutting an HTML entity in half.
    parts=[]; size=0
    for char in str(value or "Unavailable")[:limit]:
        encoded=escape(char)
        if size+len(encoded)>limit: break
        parts.append(encoded); size+=len(encoded)
    return ''.join(parts)


def number(value):
    return f"{value:,.2f}" if type(value) in (int,float) and math.isfinite(value) else "Unavailable"


def greek_number(value):
    return f'{value:.6f}'.rstrip('0').rstrip('.') if type(value) in (int,float) and math.isfinite(value) else 'Unavailable'


def greek_lines(review):
    contracts=review.get('contracts') or []
    if not contracts:return ['<b>Greeks / IV:</b> Unavailable; buying assessment waits.']
    lines=['','<b>Current Greeks / IV (per unit)</b>']
    try:
        received=datetime.fromisoformat(contracts[0]['received_at']).astimezone(IST).strftime('%H:%M:%S IST')
        lines.append('Snapshot received '+received+'; contract update time unverified.')
    except (KeyError,TypeError,ValueError):
        lines.append('Snapshot receipt time unavailable.')
    for c in contracts[:2]:
        lines += [f"{number(c.get('strike'))} {text(c.get('side'),2)}: IV {number(c.get('iv'))}% / {text(c.get('iv_state'),20)} ({number(c.get('iv_change_pp'))} pp).",
                  'Delta '+greek_number(c.get('delta'))+' / Gamma '+greek_number(c.get('gamma'))+
                  ' / Theta '+greek_number(c.get('theta'))+' / Vega '+greek_number(c.get('vega'))]
        if c.get('iv_only_sensitivity') is not None:
            lines += ['Current vega x observed IV change: '+number(c['iv_only_sensitivity'])+'/unit (local sensitivity, not actual P&L).']
    lines += ['Delta: premium change per +1 underlying point; gamma: delta change per point. Vega: premium change per +1 IV percentage point; an IV fall reverses this effect.',
              'Negative theta: time-decay drag; provider time unit unverified, no per-day loss assumed. All else fixed; large moves need repricing. IV rising is not an automatic buy.']
    return lines


def level_lines(watch):
    lines=[]
    for label, key in [('Support', 'support'), ('Resistance', 'resistance')]:
        refs=watch.get(key) or []
        lines.append(f'<b>{label}:</b> '+(' / '.join(f"{number(r.get('price'))} ({text(r.get('name'),45)})" for r in refs[:2]) or 'Unavailable'))
    return lines


def level_event_lines(watch, limit=6):
    events=watch.get('events') or []
    meanings={
        'HELD TEST BELOW':'Support test held: dipped to the line, closed above',
        'REJECTED TEST ABOVE':'Resistance rejected price: tested the line, closed below',
        'FAILED BREAK ABOVE':'Breakout failed: price closed back below',
        'FAILED BREAK BELOW':'Breakdown failed: price closed back above',
        'CLOSED ABOVE':'Closed above; next candle must confirm follow-through',
        'CLOSED BELOW':'Closed below; next candle must confirm follow-through',
    }
    lines=[f"{e.get('minutes')}m {text(e.get('name'),30)} at {number(e.get('price'))}: <b>{text(meanings.get(e.get('state'),e.get('state')),75)}</b>" for e in events[:limit]]
    if len(events)>limit:lines.append(f'{len(events)-limit} more level events in the dashboard.')
    return lines


def beginner_summary(buying, watch, invalid):
    """Explain the existing verdict; never promote a watch to a buy or hold."""
    if invalid:
        return ['Earlier setup failed. This does not confirm the opposite trade.',
                'Existing position: this alert cannot decide HOLD or EXIT for you.']
    if buying.get('signal') in ('CE WATCH','PE WATCH'):
        side=buying['signal'].split()[0]
        return [f'{side} setup qualifies for review; this is not a BUY NOW instruction.',
                'Trend, confirmed setup and option checks agree. Review entry, stop and premium risk.']
    lines=['<b>New trade: WAIT. Neither CE nor PE qualifies.</b>']
    failed={c.get('name') for c in buying.get('checks',[]) if not c.get('passed')}
    reasons={
        'DEMA alignment':'Short-term price and trend lines disagree; entry direction is unclear.',
        'Fresh closed bars':'Recent completed candles are missing or stale.',
        '15m agreement':'The 15-minute trend does not confirm the same direction.',
        'Trend strength':'Trend strength is weak or unknown.',
        'Momentum':'Momentum does not support this direction, or is stretched.',
        'Extension':'Price is stretched from its trend line, or the distance cannot be checked.',
        'Confirmed setup':'No confirmed setup with a clear trigger and cancellation level.',
        'Room to reference':'Too little verified room before the next level, or setup levels no longer hold.',
        'Option screen':'The broader trend or option price/liquidity checks do not pass.',
        'Greeks and IV change':'Option sensitivity / IV checks do not pass; see details.',
    }
    # No matching directional contract is expected when no direction qualifies.
    priority=['Fresh closed bars','DEMA alignment','15m agreement','Greeks and IV change',
              'Confirmed setup','Trend strength','Momentum','Extension','Room to reference','Option screen']
    chosen=[reasons[k] for k in priority if k in failed][:2]
    if not chosen:
        chosen=[str(r).replace('DEMA10/20/50 warm-up incomplete (DEMA50 needs 99 candles).',
                  'Not enough candle history to calculate the trend lines.') for r in buying.get('reasons',[])[:2]]
    lines += ['• '+text(r,150) for r in chosen]
    contracts=(buying.get('greek_review') or {}).get('contracts') or []
    if not contracts or any(c.get('iv_change_pp') is None for c in contracts):
        lines.append('• IV change unknown: comparable recent option snapshots are missing.')
    return lines


def finite_value(value):
    return type(value) in (int, float) and math.isfinite(value)


def price_ladder(watch):
    """An ordinal price map, not a candle chart or fabricated price path."""
    close=watch.get('close')
    rows=[]
    for key, label in [('resistance','R'),('support','S')]:
        for ref in (watch.get(key) or [])[:2]:
            price=ref.get('price')
            if finite_value(price):rows.append((price, label, ref.get('name')))
    if finite_value(close):rows.append((close,'PRICE','Latest 5m close'))
    lines=['<b>📍 Price map · latest completed candle</b>','<pre>']
    if not watch.get('resistance'):lines.append('R: Not available')
    for price,label,name in sorted(rows,key=lambda row:row[0],reverse=True):
        lines.append(f'{label:5} {number(price):>10} | {text(name,24)}')
    if not finite_value(close):lines.append('PRICE: Not available')
    if not watch.get('support'):lines.append('S: Not available')
    lines += ['</pre>','R = resistance; S = support. Ordered by price, not drawn to scale.',
              'These are possible reaction levels, not guaranteed barriers. Missing R does not mean unlimited upside.']
    return lines


def paired_sections(buying, watch, invalid=False):
    """Each expandable topic keeps its values beside its explanation."""
    def section(title, data, meaning):
        return '<blockquote expandable><b>'+title+'</b>\n'+'\n'.join(data)+'\n<b>Meaning:</b> '+meaning+'</blockquote>'
    values=watch.get('values') or {};close=watch.get('close')
    v=[values.get('DEMA'+n) for n in ('10','20','50')]
    if all(finite_value(x) for x in [close]+v):
        if close>v[0]>v[1]>v[2]:trend='Price and all three lines are ordered upward.'
        elif close<v[0]<v[1]<v[2]:trend='Price and all three lines are ordered downward.'
        elif close>max(v):trend='Price is above all three lines, but the lines are not ordered upward.'
        elif close<min(v):trend='Price is below all three lines, but the lines are not ordered downward.'
        else:trend='Price sits among the lines; direction is mixed.'
    else:trend='Trend comparison unavailable: some values are missing.'
    metrics=buying.get('metrics') or {}
    data=['5m DEMA '+ ' / '.join(n+': '+number(x) for n,x in zip(('10','20','50'),v)),
          'ADX '+number(metrics.get('adx14'))+' / RSI '+number(metrics.get('rsi14'))+' / ATR '+number(metrics.get('atr14'))]
    result=[section('📈 Trend',data,trend+' 10 reacts fastest; 50 is slower. ADX = strength, not direction; RSI = momentum; ATR = typical range, not a target.')]
    if watch.get('events'):
        result.append(section('🔎 Level tests',level_event_lines(watch,2),'A held test is one observation, not a confirmed trade.'))
    review=buying.get('greek_review') or {};contracts=review.get('contracts') or []
    if contracts:
        data=[]
        for c in contracts[:2]:
            data += [f"{text(c.get('side'),2)} {number(c.get('strike'))}: IV {number(c.get('iv'))}% / {text(c.get('iv_state'),20)}; change {number(c.get('iv_change_pp'))} pp.",
                     'Delta '+greek_number(c.get('delta'))+' / Gamma '+greek_number(c.get('gamma'))+
                     ' / Theta '+greek_number(c.get('theta'))+' / Vega '+greek_number(c.get('vega'))]
        try:receipt=datetime.fromisoformat(contracts[0]['received_at']).astimezone(IST).strftime('%H:%M:%S IST')
        except (KeyError,ValueError,TypeError):receipt='unavailable'
        data.append('Snapshot received '+receipt+'; contract update time unverified.')
        result.append(section('🧮 Greeks / IV · per unit',data,
            'Delta = premium sensitivity per +1 index point; gamma = delta change per point. Vega = premium sensitivity per +1 IV percentage point; IV falls can hurt buyers. Theta = time sensitivity (time unit unverified). All else fixed; not a forecast.'))
        impact=[f"{text(c.get('side'),2)}: {number(c.get('iv_only_sensitivity'))}/unit" for c in contracts[:2] if finite_value(c.get('iv_only_sensitivity'))]
        if impact:result.append(section('🌡 IV effect estimate',impact,'Current vega × IV change only; not actual profit/loss. Rising IV alone is not a buy signal.'))
    else:result.append(section('🧮 Greeks / IV',['Unavailable'],'Missing option data is not zero risk; assessment waits.'))
    option=buying.get('options') or {}
    side=None if invalid else {'CE WATCH':'CE','PE WATCH':'PE'}.get(buying.get('signal'))
    candidate=next((c for c in option.get('contracts') or [] if side and c.get('side')==side),None)
    if candidate:
        result.append(section('💰 ATM comparison',
            [number(candidate.get('strike'))+' '+side+'; ask '+number(candidate.get('ask'))+'/unit; spread '+number(candidate.get('spread_pct'))+'%.'],
            'Indicative purchase quote. Spread is an entry/exit cost; this is not an entry instruction.'))
    oi=[]
    for side in ('CE','PE'):
        leaders=(buying.get('oi_leaders') or {}).get(side) or []
        oi.append(side+': '+(' / '.join(number(r.get('strike'))+': '+number(r.get('oi')) for r in leaders[:2]) or 'Unavailable'))
    result.append(section('📦 Highest OI · expiry '+text(option.get('expiry'),12),oi,
        'OI = open contracts in the returned chain. These strikes are not guaranteed support/resistance or proof of buying/writing.'))
    obs=option.get('observations') or {}
    if obs.get('status')=='READY':
        try:window='–'.join(datetime.fromisoformat(obs[k]).astimezone(IST).strftime('%H:%M:%S') for k in ('from','to'))+' IST'
        except (KeyError,ValueError,TypeError):window='Window unavailable'
        data=[window+' ('+text(obs.get('seconds'),5)+'s)']
        for c in (obs.get('contracts') or [])[:2]:
            vol=c.get('volume') or {}
            data.append(f"{text(c.get('side'),2)} {number(c.get('strike'))}: OI change {number(c.get('oi_change'))}; premium {number(c.get('ltp_change'))}/unit; IV {number(c.get('iv_change'))} pp.")
            data.append('Volume +'+number(vol.get('added'))+'; '+text(vol.get('trend'),20)+' ('+number(vol.get('rate_ratio'))+'x prior rate).')
        result.append(section('📊 Recent option activity',data,'Volume = option activity, not index volume. A higher rate means more activity, not a CE/PE direction. Snapshot changes; update times unverified.'))
    else:result.append(section('📊 Recent option activity',['OI / volume changes unavailable.'],text(obs.get('reason') or 'Comparable recent snapshots are missing; no activity trend can be inferred.',150)))
    return result


def telegram_payload(event, origin):
    kind=event.get("kind", "OBSERVATION")
    setup=event.get("setup") or {}
    direction={"UP":"BULLISH","DOWN":"BEARISH"}.get(setup.get("direction"),"DIRECTION UNAVAILABLE")
    invalid=kind=="SETUP INVALIDATED"
    confirmed=kind=="SETUP CONFIRMED"
    if kind == "MARKET VIEW":
        view=event.get("market_view") or {}
        icon={"UP":"\U0001f7e2","DOWN":"\U0001f534"}.get(view.get("direction"),"\U0001f7e1")
        title=view.get("phase","MARKET VIEW")+" / "+{"UP":"BULLISH","DOWN":"BEARISH"}.get(view.get("direction"),"SIDEWAYS / MIXED")
    elif setup and (confirmed or invalid):
        icon="⚪" if invalid else {"UP":"🟢","DOWN":"🔴"}.get(setup.get("direction"),"🟡")
        title=f"{direction} SETUP" + (" INVALIDATED" if invalid else " · CONFIRMED")
    elif kind.startswith("INDICATOR "):
        side=kind.removeprefix("INDICATOR ")
        icon={"UP":"\U0001f7e2","DOWN":"\U0001f534"}.get(side,"\u26aa")
        title={"UP":"BULLISH INDICATOR EVENT","DOWN":"BEARISH INDICATOR EVENT"}.get(side,"TREND / RANGE CHANGE")
        assessment=event.get("assessment") or {}
        if assessment.get("verdict"):
            title={"UP":"BULLISH CROSS","DOWN":"BEARISH CROSS"}.get(side,"CROSS REVIEW")+" / "+assessment["verdict"]
    else:
        icon="🔧" if event.get("symbol")=="SYSTEM" else "🟡"
        title=kind
    try:
        stamp=datetime.fromisoformat(event["observed_at"])
        if stamp.tzinfo is None:raise ValueError()
        stamp=stamp.astimezone(IST).strftime("%d %b · %I:%M %p IST")
    except (ValueError,TypeError,KeyError):
        stamp="Time unavailable"
    lines=[f"{icon} <b>{text(event.get('symbol'),30)} · {text(title,90)}</b>",text(stamp,60)]
    if event.get("preview"):
        lines.insert(0,"🧪 <b>LAYOUT TEST — SAMPLE DATA, NOT A LIVE SIGNAL</b>")
    if setup and (confirmed or invalid):
        lines += ["",f"<b>Level:</b> {text(setup.get('level_name'),100)} · 5-minute candles",
                  f"<b>{'Recorded trigger' if invalid else 'Trigger'}:</b> {number(setup.get('trigger'))}",
                  f"<b>Invalidation level:</b> {number(setup.get('invalidation'))}"]
        if invalid:
            lines += ["", "<b>Earlier setup no longer holds.</b>","This does not confirm an opposite-direction setup."]
        else:
            if setup.get("next_level") is not None:
                lines.append(f"<b>Next reference:</b> {number(setup.get('next_level'))} (not a target)")
            lines += ["", "<b>What invalidates it</b>",text(setup.get("invalidation_rule"),250)]
        for label,key in [("What changed" if invalid else "Why confirmed","evidence"),("Caution","concerns")]:
            values=setup.get(key)
            if isinstance(values,list) and values:
                lines += ["",f"<b>{label}</b>"]+["• "+text(v,220) for v in values[:2]]
    else:
        lines += ["",text(event.get("message"),1400)]
    lines += ["","<i>Experimental observation · not a trade instruction.</i>"]
    view=event.get("market_view") or {}
    if view.get("status") == "READY":
        # The assessment leads; raw event detail stays bounded beneath it.
        bias={"UP":"BULLISH","DOWN":"BEARISH"}.get(view.get("direction"),"SIDEWAYS / MIXED")
        overview=[f"<b>Broader bias: {bias} / {text(view.get('phase'),35)}</b>",
            f"Evidence confidence: {text(view.get('confidence'),15)}",
            f"Bullish {view.get('bullish_score')}/100 | Bearish {view.get('bearish_score')}/100 | Coverage {view.get('coverage')}/100",
            "Score measures rule agreement, NOT chance of winning."]
        signal_quality=view.get('signal_quality') or {}
        if signal_quality:
            overview += ["<b>Quality:</b> "+text(signal_quality.get('label'),90)]
            retest=next((c.get('text') for c in signal_quality.get('checks',[]) if c.get('label')=='Breakout retest'),None)
            if retest: overview += ["<b>Retest:</b> "+text(retest,150)]
        for label,key in [("Supports","supporting"),("Against / caution","opposing"),("Missing","missing")]:
            values=view.get(key,[])
            overview.append(f"<b>{label}:</b> "+text('; '.join(values[:2]) if values else 'None identified',300))
        for label,key in [("Support / demand","support"),("Resistance / supply","resistance")]:
            level=view.get(key)
            overview.append(f"<b>{label}:</b> "+(f"{number(level['low'])} - {number(level['high'])}" if level else "Unavailable"))
        oi=view.get('positioning',{})
        overview.append(f"<b>OI context:</b> PCR {number(oi.get('pcr'))}; previous-day baseline, 0 score points; not verified intraday flow.")
        watch=view.get('option_watch') or {}
        if watch:
            overview.append('<b>Options:</b> '+text(watch.get('signal'),20)+' / expiry '+text(watch.get('expiry'),12))
            side=watch.get('side') or {'UP':'CE','DOWN':'PE'}.get(view.get('direction'))
            contract=next((c for c in watch.get('contracts',[]) if c.get('side')==side),None)
            if contract:
                summary=(f"ATM {number(contract.get('strike'))} {side}: ask {number(contract.get('ask'))}/unit; "
                         f"spread {number(contract.get('spread_pct'))}%; delta {number(contract.get('delta'))}; "
                         f"gamma {contract.get('gamma')}; theta {contract.get('theta')}; vega {contract.get('vega')}; IV {number(contract.get('iv'))}%; "
                         f"OI change {contract.get('oi_change')} vs previous day.")
                overview.append(text(summary,300))
            overview.append(text('; '.join(watch.get('reasons',[])[:2]),180))
            overview.append('Indicative quotes; book time unverified. Greeks are sensitivities, not forecasts. No verified cheap/expensive premium.')
        observation=watch.get('observations') or {}
        if observation.get('status') == 'READY':
            times=[datetime.fromisoformat(observation[k]).astimezone(IST).strftime('%H:%M:%S') for k in ('from','to')]
            overview.append(f"<b>Observed option changes:</b> {times[0]}–{times[1]} IST ({observation['seconds']}s), expiry {text(observation.get('expiry'),12)}")
            for c in observation.get('contracts',[])[:2]:
                overview.append(f"{number(c.get('strike'))} {text(c.get('side'),2)}: OI change {number(c.get('oi_change'))} ({number(c.get('oi_pct'))}%); premium change {number(c.get('ltp_change'))}/unit; IV change {number(c.get('iv_change'))} percentage points.")
            overview.append('Snapshot observations only; OI/trade update times unverified. No participant intent inferred.')
        for path in view.get('paths',[]):
            overview.append(f"<b>{path['minutes']}m watch:</b> "+text(path['text'],240))
        overview += [text(view.get('invalidation'),220),"<i>Conditional paths, not timed forecasts. No validated probability.</i>"]
        if setup and (confirmed or invalid):
            overview += [f"<b>Setup trigger:</b> {number(setup.get('trigger'))}; <b>invalidation:</b> {number(setup.get('invalidation'))}"]
            if invalid: overview += ["Earlier setup invalidated. This does not confirm an opposite-direction setup."]
        color={"UP":"\U0001f7e2","DOWN":"\U0001f534"}.get(view.get('direction'),'\U0001f7e1')
        if signal_quality and signal_quality.get('tone')=='mixed': color='\U0001f7e1'
        # Lead with the actual event, not a broader trend that may oppose it.
        event_direction = kind.removeprefix('INDICATOR ') if kind.startswith('INDICATOR ') else setup.get('direction') if confirmed else None
        conflict = event_direction in ('UP','DOWN') and view.get('direction') in ('UP','DOWN') and event_direction != view['direction']
        short = view.get('short_term') or {}
        if invalid:
            headline = 'SETUP INVALIDATED'
        elif conflict:
            headline = 'WAIT / CONFLICTING DIRECTIONS'
        elif short.get('conflicts_with_broader'):
            headline = 'WAIT / SHORT-TERM CONFLICT'
        elif view.get('phase') != 'SUPPORTED' or signal_quality.get('tone') == 'mixed':
            headline = 'OBSERVATION / '+view.get('phase','WAIT')
        else:
            headline = 'ALIGNED TREND OBSERVED / '+bias
        if invalid or conflict or short.get('conflicts_with_broader'): color='\U0001f7e1'
        lead=["<b>Observed event:</b> "+text(title,90)]
        if conflict:
            lead.append('Event direction opposes the broader trend. Neither direction is a confirmed next move.')
        if short.get('conflicts_with_broader'):
            lead.append('Latest closed 1m trend opposes the broader trend; rebound/pullback possible.')
        lead.append('Closed-bar observation at the stated time; not a forecast or entry instruction.')
        # Short reading order: event -> context -> caution -> next check.
        concise=["<b>What changed</b>",text(event.get('message'),320),"",
                 f"<b>Broader bias: {bias}</b> / {text(view.get('phase'),35)}",
                 '<b>Quality:</b> '+text(signal_quality.get('label'),100)]
        if signal_quality and retest:
            concise.append(text(retest,150))
        concise += ['<b>Supports:</b> '+text('; '.join(view.get('supporting',[])[:1]) or 'No agreement established',180),
                    '<b>Caution:</b> '+text('; '.join(view.get('opposing',[])[:2]) or 'False signals remain possible',260),
                    '<b>Invalidation:</b> '+text(view.get('invalidation'),220)]
        if setup:
            concise.append(f"Setup trigger {number(setup.get('trigger'))}; invalidation {number(setup.get('invalidation'))}.")
        if invalid: concise.append('Earlier setup invalidated; this does not confirm an opposite-direction setup.')
        for path in view.get('paths',[]):
            if path.get('minutes') in (5,15): concise.append(f"<b>{path['minutes']}m watch:</b> "+text(path['text'],200))
        # Preserve factual option observations and the existing option context.
        for line in overview:
            if line.startswith(('<b>Options:', '<b>Observed option changes:', 'ATM ')) or 'percentage points.' in line:
                concise.append(line)
        if observation.get('status')=='READY': concise.append('OI/trade update times unverified; snapshot changes only.')
        concise.append('Evidence agreement is NOT chance of winning. No entry instruction.')
        timeframe='1m' if kind=='MARKET VIEW' else '15m' if str(event.get('key','')).startswith('15m:') else '5m'
        lines=[f"{color} <b>{text(event.get('symbol'),30)} / {text(headline,90)}</b>",text(stamp,60)+' / '+timeframe+' closed candle']+lead+[""]+concise
        if event.get('preview'): lines.insert(0,'<b>SAMPLE DATA, NOT A LIVE SIGNAL</b>')
    pattern=event.get('pattern') or {}
    if kind in ('PATTERN WATCH','CANDLE WATCH') and pattern:
        icon='\U0001f7e6' if kind=='CANDLE WATCH' else '\U0001f7e3'
        lines=[f"{icon} <b>{kind} / {text(event.get('symbol'),30)} / {pattern.get('minutes',15)}m</b>",
               text(stamp,60),f"<b>{text(pattern.get('stage'),20)}: {text(pattern.get('title'),90)}</b>","",
               '<b>What happened</b>',text(pattern.get('message'),400)]
        lines += [text(e,170) for e in pattern.get('evidence',[])[:2]]
        if pattern.get('origin_at'):
            origin_time=datetime.fromisoformat(pattern['origin_at']).astimezone(IST).strftime('%d %b %H:%M IST')
            lines.append('Original pattern closed '+origin_time+'. This alert is the later range break.')
        if view.get('status')=='READY':
            lines += ['','<b>Broader context:</b> '+text(view.get('direction'),10)+' / '+text(view.get('phase'),35)]
            if pattern.get('direction') in ('UP','DOWN') and view.get('direction') in ('UP','DOWN') and pattern['direction']!=view['direction']:
                lines.append('Pattern direction opposes the broader trend. Treat as a countertrend observation.')
        lines += ['', '<b>Watch next</b>',text(pattern.get('next_check'),420),
                  '<b>Invalidation / limit</b>',text(pattern.get('invalidation') or ('A stretch can persist. Watch expires after three candles; no reversal is confirmed.' if pattern.get('stage')=='STRETCH' else 'An opposite move can undo this observation. No trend reversal is confirmed.'),240),
                  '<b>Caution</b>']+[text(c,240) for c in pattern.get('cautions',[])[:2]]
        lines.append('Experimental closed-bar observation. Not a buy/sell signal or a validated success rate.')
        if event.get('preview'): lines.insert(0,'<b>SAMPLE DATA, NOT A LIVE SIGNAL</b>')
    if setup and (confirmed or invalid):
        icon='⚪' if invalid else ('🟢' if setup.get('direction')=='UP' else '🔴')
        action='SETUP INVALIDATED' if invalid else direction+' SETUP CONFIRMED'
        if confirmed and view.get('status')=='READY' and (view.get('phase')!='SUPPORTED' or (view.get('direction') in ('UP','DOWN') and view.get('direction')!=setup.get('direction')) or (view.get('short_term') or {}).get('conflicts_with_broader')):
            action='WAIT / '+direction+' SETUP'
        lines=[f"{icon} <b>{text(event.get('symbol'),30)} · {action}</b>",
               text(stamp.replace('Â·','·'),60)+' · 5m closed candle','',
               '<b>Reference</b> · '+text(setup.get('level_name'),90),
               '<b>Trigger</b> · '+number(setup.get('trigger')),
               '<b>Invalidation</b> · '+number(setup.get('invalidation'))]
        if invalid:
            lines += ['', 'Earlier setup no longer holds. This does not confirm an opposite-direction setup.']
        else:
            if setup.get('next_level') is not None:
                lines += ['<b>Next reference</b> · '+number(setup['next_level'])+' (not a target)']
            lines += ['', '<b>Watch next</b>', 'Review whether price holds the reference on completed 5m candles. Avoid chasing an extended move.',
                      '<b>Cancel condition</b>',text(setup.get('invalidation_rule'),240)]
            evidence=setup.get('evidence') or []
            if evidence:lines += ['', '<b>Why confirmed</b>',text(evidence[0],240)]
        if view.get('status')=='READY':
            lines += ['', '<b>Broader context</b> · '+text(view.get('direction'),15)+' / '+text(view.get('phase'),40)]
        concerns=(setup.get('concerns') or [])+(view.get('opposing') or [])
        if concerns:lines += ['<b>Caution</b> · '+text(concerns[0],240)]
        lines += ['', '<i>Conditional setup, not an entry instruction. Full evidence and options in the dashboard.</i>']
        if event.get('preview'):lines.insert(0,'<b>SAMPLE DATA, NOT A LIVE SIGNAL</b>')
    watch=event.get('level_watch') or {}
    if kind=='LEVEL WATCH':
        values=watch.get('values') or {}
        lines=[f"\U0001f4cd <b>{text(event.get('symbol'),30)} / LEVEL WATCH</b>",
               text(stamp,60)+' / closed candles',
               '<b>5m close:</b> '+number(watch.get('close')), '', '<b>What changed</b>']
        lines += level_event_lines(watch)
        lines += ['', '<b>5m DEMA10:</b> '+number(values.get('DEMA10'))+' / <b>DEMA20:</b> '+number(values.get('DEMA20'))]
        lines += level_lines(watch)
        lines += ['', '<b>Watch next</b>',
                  'Check whether the next closed candle holds or returns through the stated level. A rejected test is not a confirmed reversal.',
                  '<i>Potential reference levels, not guaranteed barriers. Buffered closed-bar observations; not an entry instruction.</i>']
        if event.get('preview'):lines.insert(0,'<b>SAMPLE DATA, NOT A LIVE SIGNAL</b>')
    elif setup and (confirmed or invalid):
        lines += ['']+level_lines(watch)
        if watch.get('events'):
            lines += ['<b>Level changes on this close</b>']+level_event_lines(watch,3)
    buying=event.get('buying_watch') or {}
    if buying and kind in ('LEVEL WATCH','SETUP CONFIRMED','SETUP INVALIDATED'):
        label='SETUP INVALIDATED' if invalid else buying.get('signal','WAIT')
        icon='\u26aa' if invalid else {'CE WATCH':'\U0001f7e2','PE WATCH':'\U0001f534'}.get(label,'\U0001f7e1')
        headline={'CE WATCH':'CE WATCH - bullish setup','PE WATCH':'PE WATCH - bearish setup'}.get(label,label)
        lines=[f'{icon} <b>{text(event.get("symbol"),30)} / {text(headline,60)}</b>',
               text(stamp,60)+' / completed 5m candle',
               '<b>Index price:</b> '+number(watch.get('close')), '']
        lines += beginner_summary(buying,watch,invalid)
        direction={'UPTREND':'UPWARD','DOWNTREND':'DOWNWARD','MIXED':'MIXED'}.get(buying.get('market_direction'),'UNAVAILABLE')
        lines += ['<b>Market direction (15m):</b> '+direction+'; separate from entry eligibility.']
        lines += ['']+price_ladder(watch)
        plan=setup or buying.get('setup') or {}
        if plan:
            lines += [f'<b>Setup trigger:</b> {number(plan.get("trigger"))} / <b>Cancel level:</b> {number(plan.get("invalidation"))} (index levels, not option stops)']
        lines += ['', '<b>What to do next</b>',
                  'The old setup is cancelled. Wait for a fresh setup.' if invalid else
                  'Wait for a clear direction, a held retest and complete option checks.' if label=='WAIT' else
                  'Check the next completed candle and your option-risk plan before considering an entry.',
                  'Already in a trade? HOLD/EXIT is not assessed: your position and stop are unknown.',
                  '', *paired_sections(buying,watch,invalid),
                  '<i>CE = call (upward view); PE = put (downward view). Experimental watch, not a guaranteed outcome.</i>']
        if event.get('preview'):lines.insert(0,'<b>SAMPLE DATA, NOT A LIVE SIGNAL</b>')
    payload={"text":"\n".join(lines),"parse_mode":"HTML","link_preview_options":{"is_disabled":True}}
    try:
        url=urlsplit(origin)
        if url.scheme=="https" and url.hostname and not url.username and not url.password and not url.query and not url.fragment:
            payload["reply_markup"]={"inline_keyboard":[[{"text":"Open Index Desk","url":origin}]]}
    except ValueError:
        pass
    return payload

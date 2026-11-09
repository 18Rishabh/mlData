"""Beginner-first index alert presentation; never changes eligibility or sends."""
from datetime import datetime
from html import escape, unescape
import math
import re
from urllib.parse import urlencode, urlsplit
from app.services.market_data import IST

VERSION = 'index-beginner-v2'


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def e(value, limit=180):
    return escape(str(value if value is not None else 'Unavailable')[:limit], quote=True)


def num(value, signed=False, decimals=2):
    if not finite(value):
        return 'Unavailable'
    rendered = f'{value:+,.{decimals}f}' if signed else f'{value:,.{decimals}f}'
    return rendered if len(rendered) <= 32 else 'Unavailable'


def count(value):
    return num(value, decimals=0) if finite(value) and value == int(value) else num(value)


def units(value):
    return len(unescape(re.sub(r'<[^>]*>', '', value)).encode('utf-16-le')) // 2


def levels(watch):
    close = watch.get('close')
    result = ['<b>📍 Nearby price levels</b>']
    for key, label, icon in [('resistance', 'Resistance above', '🔴'), ('support', 'Support below', '🟢')]:
        rows = [r for r in (watch.get(key) or []) if finite(r.get('price'))
                and finite(close) and (r['price'] > close if key == 'resistance' else r['price'] < close)]
        rows.sort(key=lambda r: abs(r['price']-close))
        if not rows:
            result.append(icon + ' <b>' + label + ':</b> Not available')
        else:
            result.append(icon + ' <b>' + label + '</b>')
        for row in rows[:2]:
            result += ['• <b>'+num(row['price'])+'</b> · '+e(row.get('name'), 45),
                       '    '+num(abs(row['price']-close))+' points '+('above' if key=='resistance' else 'below')+' the 5m close']
    result.append('References can fail. Missing levels mean unknown, not unlimited room.')
    return result


def why_wait(buying):
    from app.services.telegram_format import beginner_summary
    # Reuse the established reason ordering and missing-data logic.
    rows = beginner_summary(buying, {}, False)[1:]
    return [re.sub(r'^(?:•|â€¢)\s*', '', row) for row in rows[:3]] or ['The configured entry checks do not all agree.']


def details(buying, watch):
    """Complete topic blocks, ordered so the most useful explanations fit first."""
    values = watch.get('values') or {}
    close = watch.get('close')
    v = [values.get('DEMA'+str(period)) for period in (10,20,50)]
    if all(finite(x) for x in [close]+v):
        meaning = ('Price and trend lines line up upward.' if close>v[0]>v[1]>v[2] else
                   'Price and trend lines line up downward.' if close<v[0]<v[1]<v[2] else
                   'Price is above all three lines, but their order is mixed.' if close>max(v) else
                   'Price is below all three lines, but their order is mixed.' if close<min(v) else
                   'Price sits among the lines; direction is mixed.')
    else:
        meaning = 'Some trend values are missing; alignment cannot be checked.'
    metrics = buying.get('metrics') or {}
    blocks = ['<b>📈 Trend explained</b>\n'+meaning+'\n'
              +'5m DEMA '+' / '.join(str(period)+': '+num(x) for period,x in zip((10,20,50),v))+'\n'
              +'10 reacts fastest; 50 shows slower context.\n'
              +'ADX '+num(metrics.get('adx14'))+' = strength, not direction.\n'
              +'RSI '+num(metrics.get('rsi14'))+' = momentum. ATR '+num(metrics.get('atr14'))+' = recent range in points, not a target.']
    contracts = (buying.get('greek_review') or {}).get('contracts') or []
    option = buying.get('options') or {}
    greek = ['<b>🛡 Option risk: IV &amp; Greeks</b>', 'Expiry: '+e(option.get('expiry'), 12)]
    states = {'RAPID IV RISE': '⚠️ IV rising quickly', 'RAPID IV FALL': '⚠️ IV falling quickly',
              'STABLE': 'IV relatively stable', 'IV LITTLE CHANGED': 'IV changed little',
              'IV RISING': 'IV rising', 'IV FALLING': 'IV falling', 'IV CHANGE UNKNOWN': 'IV comparison unavailable'}
    for c in contracts[:2]:
        side = {'CE':'Call (CE)', 'PE':'Put (PE)'}.get(c.get('side'), 'Option')
        greek += [e(side)+' · strike '+num(c.get('strike')),
                  'IV '+num(c.get('iv'))+'% | change '+num(c.get('iv_change_pp'), True)+' percentage points',
                  e(states.get(c.get('iv_state'), c.get('iv_state') or 'IV comparison unavailable'), 55),
                  'Delta '+num(c.get('delta'), decimals=5)+' | Gamma '+num(c.get('gamma'), decimals=6),
                  'Vega '+num(c.get('vega'))+' | Theta '+num(c.get('theta'))]
        if finite(c.get('iv_only_sensitivity')):
            greek.append('IV-only effect: '+num(c['iv_only_sensitivity'], True)+'/unit; not actual profit/loss.')
        quote = next((q for q in (option.get('contracts') or []) if q.get('side')==c.get('side')
                      and finite(c.get('strike')) and q.get('strike')==c['strike']), None)
        if quote:
            greek.append('Indicative ask '+num(quote.get('ask'))+'/unit | spread '+num(quote.get('spread_pct'))+'%; quote update time unverified.')
    if not contracts:
        greek.append('Unavailable. Missing option data is not zero risk.')
    else:
        try:
            received = datetime.fromisoformat(contracts[0]['received_at'])
            if received.tzinfo is None:
                raise ValueError()
            greek.append('Snapshot received '+received.astimezone(IST).strftime('%H:%M:%S IST')+'; contract update time unverified.')
        except (KeyError, ValueError, TypeError):
            greek.append('Snapshot receipt time unavailable; contract update time unverified.')
        greek += ['Delta: premium sensitivity per +1 index point. Gamma: delta change per point.',
                  'Vega: sensitivity per +1 IV percentage point. Falling IV can hurt buyers.',
                  'Theta: time sensitivity; provider time unit unverified. All else fixed; not a forecast.']
    blocks.append('\n'.join(greek))
    oi = ['<b>📦 Where reported OI is highest</b>', 'Expiry: '+e(option.get('expiry'), 12)]
    for side in ('CE', 'PE'):
        rows = (buying.get('oi_leaders') or {}).get(side) or []
        oi.append(side+': '+('; '.join('strike '+num(r.get('strike'))+' → OI '+count(r.get('oi')) for r in rows[:2]) or 'Unavailable'))
    oi += ['OI counts outstanding positions in the returned chain. It does not reveal who bought or wrote them.',
           'High-OI strikes are not guaranteed support or resistance.']
    blocks.append('\n'.join(oi))
    obs = option.get('observations') or {}
    activity = ['<b>📊 What changed in options</b>']
    if obs.get('status') == 'READY':
        try:
            stamps = [datetime.fromisoformat(obs[k]) for k in ('from','to')]
            if any(t.tzinfo is None for t in stamps):
                raise ValueError()
            activity.append(' to '.join(t.astimezone(IST).strftime('%H:%M:%S') for t in stamps)+' IST ('+count(obs.get('seconds'))+'s)')
        except (KeyError, ValueError, TypeError):
            activity.append('Comparison time unavailable.')
        for c in (obs.get('contracts') or [])[:2]:
            volume = c.get('volume') or {}
            activity += [e(c.get('side'), 2)+' '+num(c.get('strike'))+': premium '+num(c.get('ltp_change'), True)+'/unit; OI change '+num(c.get('oi_change'), True, 0),
                         'IV '+num(c.get('iv_change'), True)+' pp; volume added '+count(volume.get('added')),
                         'Activity rate: '+e({'INCREASING':'increasing','SIMILAR':'similar','DECREASING':'decreasing'}.get(volume.get('trend'), 'unavailable'),20)
                         +' ('+num(volume.get('rate_ratio'))+'x prior rate).']
        activity += ['Volume is option activity, not index volume or a direction signal. Snapshot changes; update times unverified.']
    else:
        activity.append('Comparable recent snapshots unavailable; no activity trend inferred.')
    blocks.append('\n'.join(activity))
    if watch.get('events'):
        from app.services.telegram_format import level_event_lines
        blocks.append('<b>🔎 Level tests on this close</b>\n'+'\n'.join(level_event_lines(watch, 2))+'\nA held test is an observation, not a trade confirmation.')
    return blocks


def history_line(buying, side):
    """One-line track record of past watches for this side; empty when unavailable."""
    s = ((buying.get('history') or {}).get('sides') or {}).get(side) or {}
    h = s.get('30m') or {}
    n = h.get('measured') or 0
    if not s.get('signals'):
        return '📊 <b>Track record:</b> first recorded '+side+' watch for this index.'
    if not n or not isinstance(h.get('index_right_way_share'), (int, float)):
        return '📊 <b>Track record:</b> '+str(s['signals'])+' past '+side+' watches, none measured yet.'
    text = '📊 <b>Track record (30 min):</b> index moved the right way '+str(round(h['index_right_way_share']*n))+' of '+str(n)
    if isinstance(h.get('option_profit_share'), (int, float)):
        text += '; option bid-exit profitable '+str(round(h['option_profit_share']*n))+' of '+str(n)
    return text + ('. Too few to rely on.' if s.get('sample_status') != 'ENOUGH' else '.')


def index_payload(event, origin):
    buying = event.get('buying_watch') or {}
    watch = event.get('level_watch') or {}
    invalid = event.get('kind') == 'SETUP INVALIDATED'
    signal = buying.get('signal') if buying.get('signal') in ('CE WATCH','PE WATCH') else 'WAIT'
    icon, title = ('⚪','SETUP INVALIDATED · cancelled') if invalid else {
        'WAIT': ('🟡','WAIT · no new entry'),
        'CE WATCH': ('🟢','CE WATCH · review only'),
        'PE WATCH': ('🔴','PE WATCH · review only')}[signal]
    try:
        stamp = datetime.fromisoformat(event['observed_at'])
        if stamp.tzinfo is None:
            raise ValueError()
        timestamp = stamp.astimezone(IST).strftime('%d %b · %I:%M %p IST')
    except (KeyError, TypeError, ValueError):
        timestamp = 'Time unavailable'
    lines = [icon+' <b>'+e(event.get('symbol'), 20)+' / '+title+'</b>',
             '🕒 '+timestamp+' · completed 5m candle',
             '💹 <b>Index close: '+num(watch.get('close'))+'</b>', '']
    if event.get('preview'):
        lines.insert(0,'🧪 <b>SAMPLE DATA, NOT A LIVE SIGNAL</b>')
    if invalid:
        lines += ['<b>What changed</b>', 'The earlier setup no longer holds. This does not confirm an opposite trade.']
    elif signal == 'WAIT':
        lines += ['<b>⏸ New trade: WAIT</b>', 'Neither CE nor PE qualifies.', '', '<b>💡 Why we are waiting</b>',
                  *['• '+r for r in why_wait(buying)]]
    else:
        side = 'Call (CE)' if signal == 'CE WATCH' else 'Put (PE)'
        lines += ['<b>👀 '+side+' setup qualifies for review</b>',
                  'The configured checks agree; this is not a BUY NOW instruction.',
                  history_line(buying, 'CE' if signal == 'CE WATCH' else 'PE')]
    direction = {'UPTREND':'↗ UPWARD', 'DOWNTREND':'↘ DOWNWARD', 'MIXED':'↔ MIXED'}.get(buying.get('market_direction'), 'UNAVAILABLE')
    lines += ['', '<b>🧭 Market direction (15m):</b> '+direction,
              'Bigger-picture direction is separate from entry eligibility.']
    shocks = []
    for contract in ((buying.get('greek_review') or {}).get('contracts') or [])[:2]:
        change = {'RAPID IV RISE':'rising quickly', 'RAPID IV FALL':'falling quickly'}.get(contract.get('iv_state'))
        side = {'CE':'Call IV', 'PE':'Put IV'}.get(contract.get('side'))
        if change and side:
            shocks.append(side+' '+change)
    if shocks:
        lines.append('⚠️ <b>Option volatility:</b> '+e('; '.join(shocks))+'. Premiums can change even without an index move.')
    lines += ['', '<b>➡️ Next step</b>',
              'Wait for a fresh setup; the previous one is cancelled.' if invalid else
              'Wait for a clear direction, a retest that holds and complete option checks.' if signal == 'WAIT' else
              'Review the held retest, option price and your risk plan. Avoid chasing.']
    lines += ['', *levels(watch)]
    plan = event.get('setup') or buying.get('setup') or {}
    if plan:
        lines += ['Setup trigger '+num(plan.get('trigger'))+' | cancel level '+num(plan.get('invalidation')),
                  'These are index references, not option-premium stops.']
        if plan.get('invalidation_rule'):
            lines.append('Cancel condition: '+e(plan['invalidation_rule'], 220))
    lines += ['', '<b>Already in a trade?</b> HOLD/EXIT is not assessed: your position and stop are unknown.',
              '', 'Tap the details below for the numbers and their meaning.']
    footer = ['', '<i>CE = call (upward view); PE = put (downward view). Experimental watch, not an entry instruction.</i>']
    intro = '<b>🔎 Details &amp; explanations — tap to expand</b>\nTrend • option risk • OI / activity\nHistorical snapshot at the alert time; not a forecast.'
    kept = []
    omitted = False
    for block in details(buying, watch):
        quote = '<blockquote expandable>'+intro+'\n\n'+'\n\n'.join(kept+[block])+'</blockquote>'
        if units('\n'.join(lines+['',quote]+footer)) <= 3900:
            kept.append(block)
        else:
            omitted = True
    quote = '<blockquote expandable>'+intro+'\n\n'+'\n\n'.join(kept)
    if omitted:
        quote += '\nMore detail is available in the dashboard.'
    quote += '</blockquote>'
    payload = {'text':'\n'.join(lines+['',quote]+footer), 'parse_mode':'HTML', 'link_preview_options':{'is_disabled':True}}
    try:
        parsed = urlsplit(origin)
        if parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment:
            base = origin.rstrip('/')+'/'
            symbol = event.get('symbol')
            if symbol in ('NIFTY','BANKNIFTY','SENSEX'):
                url = lambda view: base+'?'+urlencode({'symbol':symbol,'view':view})
                payload['reply_markup'] = {'inline_keyboard':[
                    [{'text':'📈 '+symbol+' chart','url':url('overview'),'style':'primary'},
                     {'text':'🛡 Options & risk','url':url('options')}],
                    [{'text':'📘 Explain this alert','url':url('learn')+'#telegram-alert-guide'}]]}
    except (TypeError, ValueError):
        pass
    return payload

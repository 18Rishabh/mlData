"""Native Telegram rich tables; fixed, escaped, read-only index presentation."""
from datetime import datetime
from app.services.market_data import IST
from app.services.telegram_index import e, num, count, finite, units
VERSION = 'index-tables-v1'


def value(raw, signed=False, decimals=2):
    rendered = num(raw, signed, decimals)
    return '—' if rendered == 'Unavailable' else rendered


def quantity(raw, signed=False):
    return value(raw, signed, 0 if finite(raw) and raw == int(raw) else 2)


def table(caption, headers, rows):
    # Callers supply already-escaped or numeric cells. No arbitrary HTML/data.
    result = '<table bordered striped compact><caption>'+e(caption)+'</caption><tr>'
    result += ''.join('<th>'+e(label, 40)+'</th>' for label in headers)+'</tr>'
    for row in rows:
        result += '<tr>'+''.join('<td align="'+('left' if i == 0 else 'right')+'">'+cell+'</td>' for i, cell in enumerate(row))+'</tr>'
    return result+'</table>'


def select(rows, side):
    matches = [r for r in (rows or []) if r.get('side') == side]
    # Never silently combine multiple contracts of the same side.
    return matches[0] if len(matches) == 1 else {}


def detail_html(buying, watch):
    vals = watch.get('values') or {}
    metrics = buying.get('metrics') or {}
    close = watch.get('close')
    lines = [vals.get('DEMA'+str(n)) for n in (10,20,50)]
    if all(finite(x) for x in [close]+lines):
        takeaway = ('Price and all trend lines align upward.' if close>lines[0]>lines[1]>lines[2] else
                    'Price and all trend lines align downward.' if close<lines[0]<lines[1]<lines[2] else
                    'The trend lines are not fully aligned. Direction is mixed.')
    else:
        takeaway = 'Some trend values are missing; alignment cannot be checked.'
    trend = '<h3>1 · 📈 Is the trend clear?</h3><p><b>'+takeaway+'</b></p>'
    trend += table('5-minute trend lines', ['Line','Index level','Role'],
        [[e('DEMA '+str(n)), value(vals.get('DEMA'+str(n))), role]
         for n,role in [(10,'Fast'),(20,'Short trend'),(50,'Slower')]])
    trend += table('Strength, momentum and range', ['Measure','Reading'],
        [[label,value(metrics.get(key))] for label,key in [('ADX','adx14'),('RSI','rsi14'),('ATR (points)','atr14')]])
    trend += '<p><b>In plain language:</b> DEMA smooths price. ADX measures strength, not direction; RSI measures momentum. ATR is recent range, not a target.</p>'

    option = buying.get('options') or {}
    contracts = (buying.get('greek_review') or {}).get('contracts') or []
    call, put = select(contracts,'CE'), select(contracts,'PE')
    risk = '<h3>2 · 🛡 What can change the option price?</h3><p>Expiry: '+e(option.get('expiry'),12)+'</p>'
    risk += table('Compare Call and Put', ['Measure','Call (CE)','Put (PE)'],[
        ['Strike',value(call.get('strike')),value(put.get('strike'))],
        ['IV (%)',value(call.get('iv')),value(put.get('iv'))],
        ['IV change (pp)',value(call.get('iv_change_pp'),True),value(put.get('iv_change_pp'),True)],
        ['IV-only /unit',value(call.get('iv_only_sensitivity'),True),value(put.get('iv_only_sensitivity'),True)]])
    states = {'RAPID IV RISE':'IV rising quickly','RAPID IV FALL':'IV falling quickly',
              'IV RISING':'IV rising','IV FALLING':'IV falling','IV LITTLE CHANGED':'IV changed little','STABLE':'IV relatively stable'}
    for label, row in [('Call',call),('Put',put)]:
        risk += '<p><b>'+label+':</b> '+e(states.get(row.get('iv_state'),'IV comparison unavailable'))+'</p>'
    risk += '<p><b>In plain language:</b> IV is volatility priced into the option. Falling IV can hurt buyers. Rising IV is not a buy signal. pp = percentage points.</p>'
    risk += '<p>IV-only = current vega × observed IV change, with other factors fixed. It is not actual profit/loss.</p>'
    quote_rows = []
    for label,c in [('Call',call),('Put',put)]:
        q = next((q for q in option.get('contracts') or [] if q.get('side')==c.get('side')
                  and finite(c.get('strike')) and q.get('strike')==c.get('strike')), {})
        if q:
            quote_rows.append([label,value(q.get('ask')),value(q.get('spread_pct'))])
    if quote_rows:
        risk += table('Indicative quote: update time unverified',['Side','Ask /unit','Spread %'],quote_rows)
    risk += '<details><summary>🧮 Greeks: sensitivities &amp; definitions</summary>'
    risk += table('Same contracts as above',['Measure','Call (CE)','Put (PE)'],[
        [label,value(call.get(key),False,places),value(put.get(key),False,places)]
        for label,key,places in [('Delta','delta',5),('Gamma','gamma',6),('Vega','vega',2),('Theta','theta',2)]])
    risk += '<p><b>Delta:</b> premium sensitivity per +1 index point. <b>Gamma:</b> delta change per point.</p><p><b>Vega:</b> sensitivity per +1 IV percentage point. <b>Theta:</b> time sensitivity; provider time unit unverified. All else fixed, not a forecast.</p></details>'
    receipts = []
    for label,c in [('Call',call),('Put',put)]:
        try:
            stamp = datetime.fromisoformat(c['received_at'])
            if stamp.tzinfo is None:
                raise ValueError()
            receipts.append(label+' '+stamp.astimezone(IST).strftime('%H:%M:%S IST'))
        except (KeyError,TypeError,ValueError):
            receipts.append(label+' unavailable')
    risk += '<p>Snapshot received: '+e(' / '.join(receipts))+'. Contract update times unverified.</p>'

    oi_rows = []
    for side,label in [('CE','Call'),('PE','Put')]:
        rows = (buying.get('oi_leaders') or {}).get(side) or []
        oi_rows += [[label,value(r.get('strike')),quantity(r.get('oi'))] for r in rows[:2]] or [[label,'—','—']]
    oi = '<h3>3 · 📦 Where are positions concentrated?</h3><p>Expiry: '+e(option.get('expiry'),12)+'</p>'
    oi += table('Highest reported OI',['Side','Strike','OI'],oi_rows)
    oi += '<p><b>In plain language:</b> OI counts outstanding positions in the returned chain. It does not identify buying/writing or guarantee support/resistance.</p>'

    obs = option.get('observations') or {}
    activity = '<h3>4 · 📊 What changed since the earlier snapshot?</h3>'
    if obs.get('status') == 'READY':
        try:
            times = [datetime.fromisoformat(obs[k]) for k in ('from','to')]
            if any(t.tzinfo is None for t in times):
                raise ValueError()
            window = ' to '.join(t.astimezone(IST).strftime('%H:%M:%S') for t in times)+' IST'
        except (KeyError,ValueError,TypeError):
            window = 'Comparison time unavailable'
        seconds = obs.get('seconds')
        duration = (str(int(seconds)//60)+'m '+str(int(seconds)%60)+'s') if finite(seconds) and seconds >= 0 and seconds == int(seconds) else 'Duration unavailable'
        activity += '<p>'+e(window)+' · '+duration+'</p>'
        a,b = select(obs.get('contracts'),'CE'), select(obs.get('contracts'),'PE')
        av,bv = a.get('volume') or {}, b.get('volume') or {}
        pace = lambda row: e({'INCREASING':'Increasing','SIMILAR':'Similar','DECREASING':'Decreasing'}.get(row.get('trend'),'—'))
        activity += table('Changes over this window',['Measure','Call (CE)','Put (PE)'],[
            ['Strike',value(a.get('strike')),value(b.get('strike'))],
            ['Premium /unit',value(a.get('ltp_change'),True),value(b.get('ltp_change'),True)],
            ['OI change',quantity(a.get('oi_change'),True),quantity(b.get('oi_change'),True)],
            ['IV change (pp)',value(a.get('iv_change'),True),value(b.get('iv_change'),True)],
            ['Volume added',quantity(av.get('added')),quantity(bv.get('added'))],
            ['Rate vs prior',value(av.get('rate_ratio'))+'×' if finite(av.get('rate_ratio')) else '—',
                             value(bv.get('rate_ratio'))+'×' if finite(bv.get('rate_ratio')) else '—'],
            ['Activity pace',pace(av),pace(bv)]])
        activity += '<p><b>In plain language:</b> + means increased; − means decreased. 1× means the same activity rate as the prior comparison. Volume is option activity, not index volume or a direction signal. Update times are unverified.</p>'
    else:
        activity += '<p>Comparable recent snapshots are unavailable; no activity trend can be inferred.</p>'
    return [trend,risk,oi,activity]


def rich_payload(event, plain):
    head, separator, remainder = plain['text'].partition('<blockquote expandable>')
    if not separator:
        raise ValueError('Index detail boundary unavailable')
    _, closing, footer = remainder.rpartition('</blockquote>')
    if not closing:
        raise ValueError('Index detail boundary unavailable')
    # The existing top-level decision and warnings remain verbatim.
    html = '<p>'+head.strip().replace('\n','<br>')+'</p>'
    html += '<details><summary>📋 Details &amp; explanations</summary><p>Snapshot at the alert time, not a forecast. — means unavailable, not zero.</p>'
    blocks = detail_html(event.get('buying_watch') or {},event.get('level_watch') or {})
    html += ''.join(blocks)
    watch = event.get('level_watch') or {}
    if watch.get('events'):
        from app.services.telegram_format import level_event_lines
        html += '<h3>🔎 Level tests</h3><p>'+'<br>'.join(level_event_lines(watch,2))+'</p>'
    html += '</details><footer>'+footer.strip().replace('\n','<br>')+'</footer>'
    if len(html.encode('utf-8')) > 30000 or units(html) > 12000:
        raise ValueError('Rich index alert exceeds safe budget')
    result = {'rich_message':{'html':html,'skip_entity_detection':True}}
    if plain.get('reply_markup'):
        result['reply_markup'] = plain['reply_markup']
    return result

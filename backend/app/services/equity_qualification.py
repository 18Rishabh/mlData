"""Read-only operations evidence. No automatic live-execution approval."""
from datetime import datetime, time, timedelta
import json
from app.services.market_data import IST, timestamp
from app.services.equity_session import POLICY, END, EXIT_AFTER, in_cash_window
from app.services.equity_research import VERSION


def record_evidence(db, state, inputs, now):
    from app.services.equity_paper import fresh_quote
    local=now.astimezone(IST)
    if not in_cash_window(now) or state.get('strategy') != VERSION:return
    day=local.date().isoformat();account_id=state['account_id']
    old=db.execute('SELECT payload FROM equity_session_evidence WHERE account_id=? AND day=?',(account_id,day)).fetchone()
    value=json.loads(old[0]) if old else {'date':day,'account_id':account_id,'session_policy':POLICY,'first':now.isoformat(),'last':now.isoformat(),
        'observations':0,'fresh_quote_observations':0,'unavailable_observations':0,'gaps_over_45_seconds':0,
        'restart_baselines':0,'rows_without_book_time':0,'research_rows':0,'clock_regressions':0}
    if value.get('session_policy') != POLICY:return
    if value['observations']:
        gap=(now-timestamp(value['last'])).total_seconds()
        value['gaps_over_45_seconds']+=gap>45;value['clock_regressions']+=gap<0
    data=inputs['snapshot'];items=data.get('items',[])
    exact={r.get('symbol') for r in items}==set(state['config']['symbols']) and len(items)==len(state['config']['symbols'])
    good=data.get('available') is True and data.get('data_kind')=='BROKER_OBSERVATIONS' and exact and all(fresh_quote(r,now) for r in items)
    value['observations']+=1;value['fresh_quote_observations']+=good;value['last']=now.isoformat()
    value['unavailable_observations']+=data.get('available') is not True
    value['restart_baselines']+=bool(inputs.get('recovery'))
    value['rows_without_book_time']+=sum(timestamp((r.get('quote') or {}).get('book_source_at')) is None for r in items)
    value['research_rows']+=len(items)
    db.execute('INSERT OR REPLACE INTO equity_session_evidence VALUES(?,?,?)',(account_id,day,json.dumps(value,allow_nan=False)))
    db.execute('DELETE FROM equity_session_evidence WHERE day<?',((local.date()-timedelta(days=90)).isoformat(),))


def qualification(db):
    sessions=[];legacy=0
    for (payload,) in db.execute('SELECT payload FROM equity_session_evidence'):
        value=json.loads(payload);day=value['date']
        if value.get('session_policy') != POLICY:
            legacy+=1;continue
        start=datetime.combine(datetime.fromisoformat(day).date(),time(9,15),IST)
        ratio=value['fresh_quote_observations']/value['observations']
        complete=(timestamp(value['first'])<=start.replace(minute=20) and timestamp(value['last'])>=start.replace(hour=EXIT_AFTER.hour,minute=EXIT_AFTER.minute)
                  and value['gaps_over_45_seconds']==0 and value['clock_regressions']==0 and value['observations']>=1400 and ratio>=.99)
        sessions.append(dict(value,fresh_pct=round(100*ratio,2),complete_observation_window=complete))
    sessions.sort(key=lambda r:(r['date'],r['account_id']),reverse=True)
    complete_dates={r['date'] for r in sessions if r['complete_observation_window']}
    return {'schema':'equity-paper-qualification-v1','session_policy':POLICY,'status':'COLLECTING' if sessions else 'NOT_STARTED',
            'live_execution_qualified':False,'target_sessions':20,'complete_dates':len(complete_dates),'legacy_sessions_excluded':legacy,
            'retention_days':90,'sessions':sessions,'scope':'Transactional daily observation summaries retained 90 days; not independent exchange verification.',
            'gates':[{'label':'Full pilot observation windows','status':'EVIDENCE_PRESENT' if complete_dates else 'MISSING',
                      'detail':'Pilot monitoring 09:15–15:05 IST, start by 09:20; ≥1,400 observations, ≥99% fresh quote checks and no gap over 45 seconds. No auction observations.'},
                     {'label':'Twenty representative sessions','status':'REVIEW_REQUIRED' if len(complete_dates)>=20 else 'COLLECTING',
                      'detail':'Initial operations target, not statistical proof. Daily summaries retain 90 days; raw decision journals retain seven days. Archive recordings for independent review.'},
                     {'label':'Calendar, historical identity and adjustments','status':'UNVERIFIED','detail':'Current master and weekday clock are not historical exchange-calendar verification.'},
                     {'label':'Independent book timing and fills','status':'UNVERIFIED','detail':'REST receipt/last trade does not establish book timestamp, queue or actual fills.'},
                     {'label':'Strategy and live execution','status':'NOT_QUALIFIED','detail':'Holdout evidence, sufficient independent trades, execution/reconciliation and explicit later review remain required.'}]}

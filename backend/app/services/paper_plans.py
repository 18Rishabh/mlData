"""Prospective immutable watch plans. No orders, assumed fills or account P&L."""
from contextlib import closing
from datetime import datetime, timedelta, time
from hashlib import sha256
import json
import math
import sqlite3
from pathlib import Path
from app.services.market_data import IST

VERSION='held-retest-dema-iv-combination-v3'
RULE_SOURCES={name:sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
              for name in ('paper_plans.py','setup_watch.py','market_view.py','option_watch.py',
                           'buying_watch.py','level_watch.py','greek_review.py','dashboard.py')}
PROFILE={'capital':100000,'per_trade':3000,'daily':5000,'scope':'shared NIFTY/SENSEX',
         'sizing_status':'Not sized: no verified fill or cost/position inputs. Limits are not enforced by this observation journal.'}

def dt(value):
    if isinstance(value,str):value=datetime.fromisoformat(value.replace('Z','+00:00'))
    if not isinstance(value,datetime) or value.utcoffset() is None:raise ValueError('Aware timestamp required')
    return value

def fresh(value,now,seconds):
    try:return 0<=(now-dt(value)).total_seconds()<=seconds
    except (ValueError,TypeError):return False

def positive(v):return type(v) in (int,float) and math.isfinite(v) and v>0

def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS paper_plans(id TEXT PRIMARY KEY,symbol TEXT,day TEXT,status TEXT,created TEXT,finished TEXT,payload TEXT);
    CREATE INDEX IF NOT EXISTS paper_plan_day ON paper_plans(day,symbol);
    CREATE UNIQUE INDEX IF NOT EXISTS paper_one_active ON paper_plans(symbol) WHERE status='WATCHING';
    CREATE TABLE IF NOT EXISTS paper_plan_samples(plan_id TEXT,observed TEXT,payload TEXT,PRIMARY KEY(plan_id,observed));
    CREATE TABLE IF NOT EXISTS paper_plan_baselines(symbol TEXT PRIMARY KEY,checked TEXT,keys TEXT);
    ''')

def connect(path):return closing(sqlite3.connect(path,timeout=5))

def contract(snapshot,side,identity=None):
    chain=snapshot.options
    if identity:
        if chain.expiry!=identity['expiry']:return None
        row=next((r for r in chain.rows if r.strike==identity['strike'] and str(getattr(r,side+'_security_id',None))==identity['security_id']),None)
    else:
        rows=[r for r in chain.rows if positive(r.strike)]
        row=min(rows,key=lambda r:(abs(r.strike-chain.spot),r.strike)) if rows and positive(chain.spot) else None
    if row is None:return None
    get=lambda key:getattr(row,side+'_'+key,None)
    if not all(positive(get(k)) for k in ('bid','ask','bid_quantity','ask_quantity')) or get('ask')<get('bid'):return None
    security=str(get('security_id') or '')
    if not security.isdigit() or int(security)<=0:return None
    return {'expiry':chain.expiry,'strike':row.strike,'side':side.upper(),'security_id':security,
            'bid':get('bid'),'ask':get('ask'),'bid_quantity':get('bid_quantity'),'ask_quantity':get('ask_quantity'),
            'lot_size':get('lot_size'),'received_at':chain.received_at.isoformat(),
            'source_at':chain.source_at.isoformat() if chain.source_at else None}

def usable(snapshot,now):
    r=snapshot.research
    frame=next((f for f in r.frames if f.minutes==5),None) if r else None
    return bool(snapshot.provider!='mock' and snapshot.quality.usable_for_analysis and frame and frame.history_complete
        and fresh(frame.as_of,now,420) and fresh(snapshot.options.received_at,now,15)
        and (not snapshot.options.source_at or fresh(snapshot.options.source_at,now,15)))

def candidate(snapshot,now):
    r=snapshot.research;view=r.market_view
    if view.get('status')!='READY' or view.get('phase')!='SUPPORTED' or not fresh(view.get('as_of'),now,90):return []
    direction=view.get('direction');side={'UP':'ce','DOWN':'pe'}.get(direction)
    if not side:return []
    watch=view.get('option_watch') or {}
    if watch.get('signal')!=side.upper()+' WATCH' or not fresh(watch.get('received_at'),now,15):return []
    higher=next((f for f in r.frames if f.minutes==15),None)
    if not higher or not higher.history_complete or not fresh(higher.as_of,now,1020) or higher.direction!={'UP':'UPTREND','DOWN':'DOWNTREND'}[direction]:return []
    selected=contract(snapshot,side)
    if not selected or selected['expiry']<=now.astimezone(IST).date().isoformat():return []
    result=[]
    for setup in sorted(r.setups,key=lambda s:s['id']):
        retest=setup.get('retest') or {}
        if setup.get('state')!='CONFIRMED' or setup.get('direction')!=direction or retest.get('status')!='HELD' or not fresh(retest.get('as_of'),now,420):continue
        if not all(positive(setup.get(k)) for k in ('trigger','invalidation')):continue
        if (direction=='UP' and setup['trigger']<=setup['invalidation']) or (direction=='DOWN' and setup['trigger']>=setup['invalidation']):continue
        key=sha256(f"{VERSION}|{snapshot.market.symbol}|{setup['id']}|{dt(retest['as_of']).isoformat()}|{direction}".encode()).hexdigest()[:24]
        result.append((key,setup,selected))
    return result

def finish(db,plan_id,status,now):
    db.execute("UPDATE paper_plans SET status=?,finished=? WHERE id=? AND status='WATCHING'",(status,now.isoformat(),plan_id))

def expire(path,now):
    with connect(path) as db,db:
        for plan_id,day,created in db.execute("SELECT id,day,created FROM paper_plans WHERE status='WATCHING'").fetchall():
            if day!=now.astimezone(IST).date().isoformat() or now.astimezone(IST).time().replace(tzinfo=None)>=time(15,15):finish(db,plan_id,'SESSION_ENDED',now)
            elif (now-dt(created)).total_seconds()>=1800:finish(db,plan_id,'TIME_ENDED',now)

def failure(path,symbol,now):
    with connect(path) as db,db:
        db.execute("UPDATE paper_plans SET status='DATA_GAP',finished=? WHERE symbol=? AND status='WATCHING'",(now.isoformat(),symbol))
        db.execute('DELETE FROM paper_plan_baselines WHERE symbol=?',(symbol,))

def record(path,snapshot,now):
    symbol=snapshot.market.symbol
    if symbol not in ('NIFTY','SENSEX'):return
    if not usable(snapshot,now):failure(path,symbol,now);return
    items=candidate(snapshot,now);keys=[k for k,_,_ in items]
    with connect(path) as db,db:
        old=db.execute('SELECT checked,keys FROM paper_plan_baselines WHERE symbol=?',(symbol,)).fetchone()
        continuous=bool(old and fresh(old[0],now,120) and dt(old[0]).astimezone(IST).date()==now.astimezone(IST).date())
        active=db.execute("SELECT id,payload,created,day FROM paper_plans WHERE symbol=? AND status='WATCHING'",(symbol,)).fetchone()
        was_active=bool(active)
        if active:
            plan_id,payload,created,day=active;plan=json.loads(payload)
            if not continuous:finish(db,plan_id,'DATA_GAP',now)
            else:
                quote=contract(snapshot,plan['contract']['side'].lower(),plan['contract'])
                if quote:
                    db.execute('INSERT OR IGNORE INTO paper_plan_samples VALUES(?,?,?)',(plan_id,quote['received_at'],json.dumps(quote)))
                bars=snapshot.research.chart_bars.get('5',[])
                bar=bars[-1] if bars else None
                close_time=bar.time+timedelta(minutes=5) if bar else None
                invalid=bar and fresh(close_time,now,420) and close_time>dt(created) and (bar.close<plan['invalidation'] if plan['direction']=='UP' else bar.close>plan['invalidation'])
                if invalid:finish(db,plan_id,'INVALIDATED',now)
                elif not quote:finish(db,plan_id,'QUOTE_UNAVAILABLE',now)
                elif day!=now.astimezone(IST).date().isoformat() or now.astimezone(IST).time().replace(tzinfo=None)>=time(15,15):finish(db,plan_id,'SESSION_ENDED',now)
                elif (now-dt(created)).total_seconds()>=1800:finish(db,plan_id,'TIME_ENDED',now)
        db.execute('INSERT OR REPLACE INTO paper_plan_baselines VALUES(?,?,?)',(symbol,now.isoformat(),json.dumps(keys)))
        if not continuous or was_active or now.astimezone(IST).time().replace(tzinfo=None)>=time(14,45):return
        previous=set(json.loads(old[1]))
        for key,setup,quote in items:
            if key in previous:continue
            payload={'version':VERSION,'source_hashes':RULE_SOURCES,'profile':PROFILE,'setup_id':setup['id'],'direction':setup['direction'],
                     'trigger':setup['trigger'],'invalidation':setup['invalidation'],'next_reference':setup.get('next_level'),
                     'retest_at':dt(setup['retest']['as_of']).isoformat(),'contract':quote,
                     'snapshot_id':snapshot.snapshot_id,'provider':snapshot.provider,'view_at':snapshot.research.market_view.get('as_of'),
                     'rule':'Held closed-5m retest, aligned15m and option screen; observe until invalidation,30min,15:15IST or data loss.'}
            inserted=db.execute('INSERT OR IGNORE INTO paper_plans VALUES(?,?,?,?,?,?,?)',(key,symbol,str(now.astimezone(IST).date()),'WATCHING',now.isoformat(),None,json.dumps(payload))).rowcount
            if inserted:
                db.execute('INSERT INTO paper_plan_samples VALUES(?,?,?)',(key,quote['received_at'],json.dumps(quote)));break

def report(path,day,now):
    with connect(path) as db:
        rows=db.execute('SELECT id,symbol,status,created,finished,payload FROM paper_plans WHERE day=? ORDER BY created DESC',(day,)).fetchall()
        items=[]
        for plan_id,symbol,status,created,finished,payload in rows:
            plan=json.loads(payload)
            latest=db.execute('SELECT observed,payload FROM paper_plan_samples WHERE plan_id=? ORDER BY observed DESC LIMIT 1',(plan_id,)).fetchone()
            quote=json.loads(latest[1]) if latest else None
            items.append({'id':plan_id,'symbol':symbol,'status':status,'created_at':created,'finished_at':finished,'plan':plan,
                          'latest_quote':quote,'observed_change_per_unit':quote['bid']-plan['contract']['ask'] if quote else None,
                          'monitoring_overdue':status=='WATCHING' and not fresh(quote.get('received_at') if quote else None,now,120)})
    return {'day':day,'version':VERSION,'items':items,'profile':PROFILE,
            'note':'Prospective observations only. Bid-minus-original-ask is not a fill or P&L; no fees, positions or budget enforcement. Original plan is immutable. No orders or Telegram sends.'}

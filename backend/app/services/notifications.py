"""Closed-bar change alerts. Baseline on startup/recovery; no trade execution."""
import asyncio
from contextlib import closing
from datetime import datetime, time, timedelta
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import httpx
from app.services.telegram_format import telegram_request
from app.services.market_data import IST, utcnow
from app.services import alert_audit
from app.services import paper_plans

def pattern_alert_allowed(event, minutes):
    # 5m is chart context; new pattern notifications use completed 15m bars.
    category=event.get('category')
    if category=='PATTERN WATCH':return minutes==15
    if category=='CANDLE WATCH':return minutes==15 and event.get('stage')=='FOLLOW_THROUGH'
    return True


def material_changes(event):
    """Structural breaks and IV shocks, not every moving-average touch."""
    watch=event.get('level_watch') or {}
    changes=set()
    for item in watch.get('events') or []:
        if item.get('reference_kind') in ('support','resistance'):
            changes.add(('level',item.get('name'),item.get('state')))
    for item in watch.get('iv_events') or []:
        if 'RAPID' in str(item.get('iv_state',item.get('state',''))):
            changes.add(('iv',item.get('side'),item.get('iv_state',item.get('state'))))
    return changes

class ChangeDetector:
    def __init__(self):
        self.previous = {}
        self.reasons = {}
        self.resumed = set()

    def evaluate(self, snapshot, now):
        symbol = snapshot.market.symbol
        old = self.previous.get(symbol, {}).get("outlook")
        events = self._evaluate_legacy(snapshot, now)
        for event in events:
            if event['kind'] in ('LEVEL WATCH','SETUP CONFIRMED','SETUP INVALIDATED'):
                event['buying_watch'] = getattr(snapshot.research,'buying_watch',{})
                buying=event['buying_watch'] or {}
                if event['kind']=='SETUP CONFIRMED' and buying.get('signal') in ('CE WATCH','PE WATCH') and (event.get('setup') or {}).get('direction')!={'CE WATCH':'UP','PE WATCH':'DOWN'}[buying['signal']]:
                    event['buying_watch']={**buying,'signal':'WAIT','setup':None,
                        'reasons':['This setup direction conflicts with the combined buying assessment.']}
        view = getattr(snapshot.research, "market_view", {}) if snapshot.research else {}
        if (snapshot.provider == "mock" or not snapshot.quality.usable_for_analysis or
                view.get("status") != "READY" or symbol not in self.previous):
            if symbol in self.previous: self.previous[symbol].pop("outlook", None)
            return events
        try:
            stamp = datetime.fromisoformat(view["as_of"])
            if not 0 <= (now-stamp).total_seconds() <= 90:
                self.previous[symbol].pop("outlook", None)
                return events
        except (ValueError, KeyError, TypeError):
            self.previous[symbol].pop("outlook", None)
            return events
        current = {"time":view["as_of"], "phase":view["phase"], "direction":view["direction"],
                   "confidence":view["confidence"]}
        # Same 1m close keeps its first observed baseline; no intrabar state replacement.
        try:
            old_stamp = datetime.fromisoformat(old["time"]) if old else None
            if old_stamp and old_stamp.tzinfo is None: old = None
        except (ValueError, KeyError, TypeError):
            old = None
        if old and old["time"] == current["time"]:
            current = old
        self.previous[symbol]["outlook"] = current
        if old:
            gap = (stamp-old_stamp).total_seconds()
            changed = any(current[k] != old.get(k) for k in ("phase","direction","confidence"))
            if gap == 60 and changed:
                identity = f"{symbol}|{view['as_of']}|MARKET VIEW|{view['phase']}|{view['direction']}"
                events.append({"id":sha256(identity.encode()).hexdigest()[:24], "symbol":symbol,
                    "kind":"MARKET VIEW", "key":view["phase"]+" "+view["direction"],
                    "observed_at":view["as_of"], "created_at":now.isoformat(), "delivery":"dashboard",
                    "message":f"{view['phase']}: {view['direction']}. Evidence {view['score']:+d}/100; {view['confidence']} evidence confidence."})
                self.reasons[symbol] = "Broader market view changed on a completed 1m candle"
        for event in events: event["market_view"] = view
        return events

    def _evaluate_legacy(self, snapshot, now):
        symbol = snapshot.market.symbol
        research = snapshot.research
        self.reasons[symbol] = "Waiting for fresh inputs"
        if snapshot.provider == "mock" or not snapshot.quality.usable_for_analysis or not research:
            self.previous.pop(symbol, None)
            return []
        frame = next((f for f in research.frames if f.minutes == 5), None)
        if not frame or not frame.as_of or not frame.history_complete or frame.direction in ("STALE", "WARMING UP", "INCOMPLETE HISTORY"):
            self.previous.pop(symbol, None)
            return []
        age = (now-frame.as_of).total_seconds()
        if not 0 <= age <= 420:
            self.previous.pop(symbol, None)
            return []
        self.reasons[symbol] = "Waiting for the next completed 5-minute candle"
        states = {e.level: e.state for e in research.breakouts}
        setups = getattr(research, "setups", [])
        setup_states = {s["id"]:s["state"] for s in setups}
        current = {"time":frame.as_of,"direction":frame.direction,"states":states,"setups":setup_states}
        old = self.previous.get(symbol)
        # Freeze the first observation of a close. Repeated/out-of-order snapshots
        # must not rewrite any part of the baseline or replay an older transition.
        if old and frame.as_of <= old['time']:
            return []
        current['buying_label'] = (getattr(research,'buying_watch',{}) or {}).get('signal','WAIT')
        greek_review=(getattr(research,'buying_watch',{}) or {}).get('greek_review') or {}
        current['iv_states']={f"{c.get('expiry')}|{c.get('strike')}|{c.get('side')}|{c.get('security_id')}":c.get('iv_state','UNAVAILABLE')
                              for c in greek_review.get('contracts',[]) if c.get('security_id')}
        self.previous[symbol] = current
        # Restored checkpoints bridge only adjacent candles, never replay a gap.
        if not old:
            self.resumed.discard(symbol)
            self.reasons[symbol] = "Baseline established; waiting for a new closed candle"
            return []
        gap=(frame.as_of-old["time"]).total_seconds()
        self.resumed.discard(symbol)
        if gap!=300:
            self.reasons[symbol] = "Monitoring gap; new baseline established without replay"
            return []
        self.reasons[symbol] = "No qualifying change on the latest completed candle"
        candidates = []
        for setup in setups:
            if setup["state"] in ("CONFIRMED","INVALIDATED") and setup["state"] != old.get("setups",{}).get(setup["id"]):
                candidates.append(("SETUP " + setup["state"],setup["id"],
                    f"{setup['direction']} {setup['title']} at {setup['level_name']}. "
                    f"Buffered trigger {setup['trigger']:.2f}; invalidation {setup['invalidation']:.2f}. "
                    + setup["invalidation_rule"] + " Evidence: " + " ".join(setup["evidence"]) + " Concerns: " + " ".join(setup["concerns"])))
        for event in research.breakouts:
            if not setups and event.state in ("FOLLOW-THROUGH","FAILED BREAKOUT") and states[event.level] != old["states"].get(event.level):
                candidates.append((event.state,event.level,
                    f"{event.direction} at {event.level} {event.price:.2f}. {event.explanation} "
                    f"A close back across {event.price:.2f} invalidates continuation; a failed break already returned inside."))
        if frame.direction in ("UPTREND","DOWNTREND") and frame.direction != old["direction"] and frame.adx14 is not None and frame.adx14>=25:
            candidates.append(("STRONG TREND CHANGE","5m",
                f"5m changed from {old['direction']} to {frame.direction}; ADX14 {frame.adx14:.2f}. "
                "EMA20/50 alignment changed. Confirm the 15m context before considering a setup."))
        bars = research.chart_bars.get("5", [])
        if bars and frame.atr14 and abs(bars[-1].close-bars[-1].open)>=1.5*frame.atr14:
            candidates.append(("LARGE CLOSED CANDLE","5m",
                f"5m candle body {abs(bars[-1].close-bars[-1].open):.2f} points >= 1.5 x ATR14 ({frame.atr14:.2f}). "
                "Volatility expansion; direction alone is not an entry signal."))
        # New indicator events use only adjacent monitored 5m closes. No startup/recovery replay.
        signal=getattr(research, "indicator_signals", {}).get("5", {})
        fifteen=getattr(research, "indicator_signals", {}).get("15", {})
        fifteen_events = []
        if gap==300 and fifteen.get("status")=="READY" and fifteen.get("as_of")==frame.as_of.isoformat():
            for event in fifteen.get("events",[]):
                if not pattern_alert_allowed(event,15):continue
                item={**event,"key":"15m:"+event["key"]}
                fifteen_events.append(item)
                candidates.append((event['category'] if event.get("category") in ('PATTERN WATCH','CANDLE WATCH') else "INDICATOR "+event["direction"],item["key"],
                    "15m close: "+event["title"]+". "+event["message"]+" "+fifteen.get("caution","")))
        if gap==300 and signal.get("status")=="READY" and signal.get("as_of")==frame.as_of.isoformat():
            higher=next((f for f in research.frames if f.minutes==15),None)
            context=(higher.direction if higher and higher.history_complete and higher.as_of and
                     0<=(now-higher.as_of).total_seconds()<=1020 else "unavailable")
            for event in signal.get("events",[]):
                if not pattern_alert_allowed(event,5):continue
                candidates.append((event['category'] if event.get("category") in ('PATTERN WATCH','CANDLE WATCH') else "INDICATOR "+event["direction"],event["key"],
                    event["title"]+". "+event["message"]+" 5m context: "+signal.get("summary","")+
                    ". "+signal.get("context","")+" 15m context: "+context+". "+signal.get("caution","")))
        result=[]
        for kind,key,message in candidates:
            identity=f"{symbol}|{frame.as_of.isoformat()}|{kind}|{key}"
            result.append({"id":sha256(identity.encode()).hexdigest()[:24],"symbol":symbol,
                "kind":kind,"key":key,"observed_at":frame.as_of.isoformat(),
                "created_at":now.isoformat(),"message":message,"delivery":"dashboard",
                "pattern":next((e for e in signal.get("events",[])+fifteen_events if e["key"]==key),None) if kind in ('PATTERN WATCH','CANDLE WATCH') else None,
                "assessment":next((e.get("assessment") for e in signal.get("events",[])+fifteen_events if e["key"]==key),None) if kind.startswith("INDICATOR ") else None,
                "setup":next(({k:s.get(k) for k in ("direction","level_name","trigger","invalidation","next_level","invalidation_rule","evidence","concerns")} for s in setups if s["id"]==key),None) if kind.startswith("SETUP ") else None})
        from app.services.level_watch import alert_context
        watch = alert_context(research, frame.as_of)
        if watch:
            watch['iv_events']=[]
            if gap==300:
                rapid={'RAPID IV FALL','RAPID IV RISE'}
                for contract in greek_review.get('contracts',[]):
                    identity=f"{contract.get('expiry')}|{contract.get('strike')}|{contract.get('side')}|{contract.get('security_id')}"
                    before=old.get('iv_states',{}).get(identity)
                    state=current['iv_states'].get(identity)
                    if before and state!='UNAVAILABLE' and before!=state and (before in rapid or state in rapid):
                        watch['iv_events'].append(dict(side=contract.get('side'),strike=contract.get('strike'),state=state,previous=before))
        if watch and gap != 300:
            watch['events'] = []
        planning = [e for e in result if e['kind'].startswith('SETUP ')]
        for event in planning:
            event['level_watch'] = watch
        combination_changed=(current['buying_label']!=old.get('buying_label','WAIT') and
                             any(s in ('CE WATCH','PE WATCH') for s in (current['buying_label'],old.get('buying_label'))))
        if watch:watch['combination_changed']=combination_changed
        if gap == 300 and watch and (watch['events'] or watch.get('iv_events') or combination_changed) and not planning:
            identity = f"{symbol}|{frame.as_of.isoformat()}|LEVEL WATCH"
            result.append(dict(id=sha256(identity.encode()).hexdigest()[:24], symbol=symbol,
                kind='LEVEL WATCH', key='closed-levels', observed_at=frame.as_of.isoformat(),
                created_at=now.isoformat(), delivery='dashboard', level_watch=watch,
                message=('Combination changed: '+current['buying_label']+'. ' if combination_changed else '')+
                    '; '.join(f"{e['minutes']}m {e['name']}: {e['state']} at {e['price']:.2f}" for e in watch['events'])+
                    ' '.join(f" IV update: {e['side']} {e['state']}." for e in watch.get('iv_events',[]))))
        if result:self.reasons[symbol] = "Qualifying change detected"
        elif "CANDIDATE" in setup_states.values():self.reasons[symbol] = "Candidate present; waiting for confirmation"
        return result

class NotificationMonitor:
    async def paper_call(self,function,*args):
        # A cancelled to_thread future does not stop SQLite work. Drain it before
        # monitor shutdown so backups/tests never race an open journal connection.
        task=asyncio.create_task(asyncio.to_thread(function,*args))
        try:return await asyncio.shield(task)
        except asyncio.CancelledError:
            await task
            raise

    def __init__(self, dashboard, config):
        self.dashboard=dashboard
        self.config=config
        self.path=Path(config.notification_db_path)
        self.detector=ChangeDetector()
        self.task=None
        self.http=None
        self.last_checked={}
        self.errors={}
        self.delivery_error=None
        self.checkpoint_error=None
        self.audit_error=None
        self.paper_error=None
        self.rule_version,self.rule_manifest=alert_audit.rule_version()

    async def start(self):
        def initialize():
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("CREATE TABLE IF NOT EXISTS setup_journal (id INTEGER PRIMARY KEY, symbol TEXT, setup TEXT, state TEXT, observed TEXT, payload TEXT, UNIQUE(symbol,setup,state,observed))")
                db.execute("CREATE INDEX IF NOT EXISTS journal_lookup ON setup_journal(symbol,setup,id)")
                db.execute("CREATE TABLE IF NOT EXISTS notifications (id TEXT PRIMARY KEY, family TEXT, created REAL, payload TEXT)")
                db.execute("CREATE TABLE IF NOT EXISTS alert_checkpoints (symbol TEXT PRIMARY KEY, payload TEXT)")
                alert_audit.initialize(db,self.rule_version,self.rule_manifest,utcnow())
                paper_plans.initialize(db)
                for symbol,payload in db.execute("SELECT symbol,payload FROM alert_checkpoints"):
                    try:
                        saved=json.loads(payload)
                        checked=datetime.fromisoformat(saved["checked_at"])
                        state=saved["state"]
                        state["time"]=datetime.fromisoformat(state["time"])
                        now=utcnow()
                        if (saved.get("version")==1 and saved.get("provider")==self.dashboard.provider_name
                            and 0<=(now-checked).total_seconds()<=120
                            and 0<=(now-state["time"]).total_seconds()<=420
                            and now.astimezone(IST).date()==state["time"].astimezone(IST).date()
                            and isinstance(state["states"],dict) and isinstance(state["setups"],dict)
                            and isinstance(state["direction"],str)):
                            self.detector.previous[symbol]=state
                            self.detector.resumed.add(symbol)
                            self.detector.reasons[symbol]="Recent checkpoint loaded; awaiting fresh data"
                    except (ValueError,TypeError,KeyError,AttributeError):
                        continue
        await asyncio.to_thread(initialize)
        if self.config.telegram_enabled:
            self.http=httpx.AsyncClient(timeout=10)
        self.task=asyncio.create_task(self.run())

    async def checkpoint(self,symbol,checked,provider):
        state=self.detector.previous.get(symbol)
        def write():
            with closing(sqlite3.connect(self.path,timeout=5)) as db, db:
                if state:
                    payload={"version":1,"provider":provider,"checked_at":checked.isoformat(),"state":state}
                    db.execute("INSERT OR REPLACE INTO alert_checkpoints VALUES (?,?)",(symbol,json.dumps(payload,default=lambda v:v.isoformat())))
                else:
                    db.execute("DELETE FROM alert_checkpoints WHERE symbol=?",(symbol,))
        try:
            await asyncio.to_thread(write)
            self.checkpoint_error=None
        except Exception:
            self.checkpoint_error="Checkpoint storage unavailable; restart continuity is not guaranteed."

    async def save(self,event):
        # Persistent per-family cooldown and event dedup survive process restarts.
        def write():
            now=utcnow().timestamp()
            event.setdefault("provenance",{}).update({"rule_version":self.rule_version,"audit_schema":1})
            family=f"{event['symbol']}|{event['kind']}|{event['key']}"
            with closing(sqlite3.connect(self.path)) as db, db:
                previous=db.execute("SELECT MAX(created) FROM notifications WHERE family=?",(family,)).fetchone()[0]
                if previous is not None and now-previous<600 and event.get('kind') not in ('SETUP INVALIDATED','LEVEL WATCH'):
                    alert_audit.archive(db,event,now,"cooldown_suppressed",self.rule_version)
                    return False
                cursor=db.execute("INSERT OR IGNORE INTO notifications VALUES(?,?,?,?)",(event["id"],family,now,json.dumps(event)))
                alert_audit.archive(db,event,now,"accepted" if cursor.rowcount>0 else "duplicate",self.rule_version)
                db.execute("DELETE FROM notifications WHERE created < ?",(now-7*86400,))
                return cursor.rowcount>0
        return await asyncio.to_thread(write)

    async def deliver(self,event):
        # Dashboard observations remain archived; phone pushes are setup lifecycle only.
        try:
            reason=await asyncio.to_thread(self.push_reason,event)
            if reason:
                await asyncio.to_thread(alert_audit.delivery_skip,self.path,event,reason,utcnow())
                return
        except Exception:
            self.audit_error='Push policy storage unavailable; message not sent.'
            return
        if not self.config.telegram_enabled or not self.config.telegram_bot_token or not self.config.telegram_chat_id:
            reason='telegram_disabled' if not self.config.telegram_enabled else 'configuration_missing'
            try:await asyncio.to_thread(alert_audit.delivery_skip,self.path,event,reason,utcnow())
            except Exception:self.audit_error='Delivery audit write failed.'
            if reason=='configuration_missing':self.delivery_error='Telegram enabled but bot token or chat ID is missing.'
            return
        try:
            method,payload=telegram_request(event,self.config.frontend_origin)
            attempt=await asyncio.to_thread(alert_audit.delivery_start,self.path,event['id'],payload,utcnow())
        except Exception:
            self.audit_error='Delivery audit unavailable; message not sent.'
            self.delivery_error=self.audit_error
            return
        try:
            response=await self.http.post(
                f"https://api.telegram.org/bot{self.config.telegram_bot_token}/{method}",
                json={"chat_id":self.config.telegram_chat_id,**payload})
            acknowledged=utcnow()
            details=alert_audit.delivery_result(response)
        except Exception:
            # Network timeout can occur after acceptance: uncertainty is not proof of rejection.
            acknowledged=utcnow();details={'status':'transport_outcome_unknown'}
        try:
            await asyncio.to_thread(alert_audit.delivery_finish,self.path,attempt,event,details,acknowledged)
            self.audit_error=None
            self.delivery_error=None if details['status']=='api_accepted' else 'Telegram delivery failed or unverified. No automatic retry.'
        except Exception:
            self.audit_error='Delivery audit finalization failed; attempt outcome may be unknown. Do not retry automatically.'
            self.delivery_error=self.audit_error

    def push_reason(self,event):
        if event.get('symbol')=='SYSTEM':return None
        kind=event.get('kind')
        if kind not in ('SETUP CONFIRMED','SETUP INVALIDATED','LEVEL WATCH'):
            return 'dashboard_only_observation'
        setup=event.get('setup') or {}
        import math
        watch=event.get('level_watch') or {}
        if kind=='LEVEL WATCH':
            if (watch.get('status')!='READY' or watch.get('as_of')!=event.get('observed_at') or
                (not watch.get('events') and not watch.get('iv_events') and not watch.get('combination_changed') and (event.get('buying_watch') or {}).get('signal') not in ('CE WATCH','PE WATCH')) or
                not all(type(e.get('price')) in (int,float) and math.isfinite(e['price']) for e in watch.get('events',[]))):
                return 'level_observation_unavailable'
        elif not all(type(setup.get(k)) in (int,float) and math.isfinite(setup[k]) for k in ('trigger','invalidation')):
            return 'planning_levels_unavailable'
        with closing(sqlite3.connect(self.path,timeout=5)) as db:
            rows=db.execute("SELECT a.payload,d.started FROM alert_deliveries d JOIN alert_archive a ON a.id=d.event_id WHERE d.status IN ('api_accepted','attempt_started','transport_outcome_unknown') ORDER BY d.id DESC").fetchall()
        routine_seconds=max(15,min(120,getattr(self.config,'notification_routine_minutes',30)))*60
        recent=[]
        for payload,started in rows:
            prior=json.loads(payload)
            age=(datetime.fromisoformat(event['created_at'])-datetime.fromisoformat(started)).total_seconds()
            if prior.get('symbol')==event['symbol'] and age<routine_seconds:
                recent.append((prior,age))
        if kind in ('SETUP CONFIRMED','LEVEL WATCH') and recent:
            prior,age=recent[0]
            # Coalesce same-close messages and uncertain attempts without retrying.
            if age<90:return 'index_planning_cooldown'
            signal=(event.get('buying_watch') or {}).get('signal','WAIT')
            old_signal=(prior.get('buying_watch') or {}).get('signal','WAIT')
            transition=signal!=old_signal and any(s in ('CE WATCH','PE WATCH') for s in (signal,old_signal))
            seen=set().union(*(material_changes(p) for p,_ in recent))
            if not transition and not (material_changes(event)-seen):
                return 'index_planning_cooldown'
        for payload,started in rows:
            prior=json.loads(payload)
            if prior.get('symbol')!=event['symbol']:continue
            age=(datetime.fromisoformat(event['created_at'])-datetime.fromisoformat(started)).total_seconds()
            if kind=='SETUP INVALIDATED' and prior.get('key')==event.get('key') and prior.get('kind') in ('SETUP CONFIRMED','SETUP INVALIDATED'):
                same_day=datetime.fromisoformat(started).astimezone(IST).date()==datetime.fromisoformat(event['created_at']).astimezone(IST).date()
                return None if same_day and prior['kind']=='SETUP CONFIRMED' else 'no_active_pushed_setup'
            previous_plan=prior.get('buying_watch') or {}
            if kind=='SETUP INVALIDATED' and previous_plan.get('signal') in ('CE WATCH','PE WATCH') and (previous_plan.get('setup') or {}).get('id')==event.get('key'):
                same_day=datetime.fromisoformat(started).astimezone(IST).date()==datetime.fromisoformat(event['created_at']).astimezone(IST).date()
                return None if same_day else 'no_active_pushed_setup'
        return 'no_active_pushed_setup' if kind=='SETUP INVALIDATED' else None

    async def record_setups(self, snapshot):
        if snapshot.provider=="mock" or not snapshot.quality.usable_for_analysis:return
        setups=getattr(snapshot.research,"setups",[]) if snapshot.research else []
        def write():
            with closing(sqlite3.connect(self.path,timeout=5)) as db, db:
                for setup in setups:
                    observed=setup["observed_at"].isoformat()
                    previous=db.execute("SELECT state,observed FROM setup_journal WHERE symbol=? AND setup=? ORDER BY id DESC LIMIT 1",(snapshot.market.symbol,setup["id"])).fetchone()
                    if previous and (observed<=previous[1] or (previous[0]==setup["state"] and observed[:10]==previous[1][:10])):continue
                    payload={**setup,"symbol":snapshot.market.symbol,"recorded_at":utcnow().isoformat(),"observation":"First observation / resumed monitoring" if not previous or (datetime.fromisoformat(observed)-datetime.fromisoformat(previous[1])).total_seconds()>600 else "Recorded state change"}
                    db.execute("INSERT OR IGNORE INTO setup_journal(symbol,setup,state,observed,payload) VALUES(?,?,?,?,?)",(snapshot.market.symbol,setup["id"],setup["state"],observed,json.dumps(payload,default=str)))
                db.execute("DELETE FROM setup_journal WHERE observed<?",((utcnow()-timedelta(days=30)).isoformat(),))
        await asyncio.to_thread(write)

    async def journal(self, symbol):
        def read():
            with closing(sqlite3.connect(self.path,timeout=5)) as db:
                return [json.loads(row[0]) for row in db.execute("SELECT payload FROM setup_journal WHERE symbol=? ORDER BY observed DESC,id DESC LIMIT 100",(symbol,))]
        return {"symbol":symbol,"items":await asyncio.to_thread(read),"retention_days":30,"note":"Observed setup states, not backtested trades or profitability. Gaps may omit transitions."}

    async def report_auth_problem(self, message):
        now=utcnow()
        event={"id":sha256(("auth|"+now.isoformat()+message).encode()).hexdigest()[:24],
               "symbol":"SYSTEM","kind":"AUTHENTICATION","key":"Dhan renewal",
               "observed_at":now.isoformat(),"created_at":now.isoformat(),
               "message":message,"delivery":"dashboard"}
        if await self.save(event):
            await self.deliver(event)

    async def run(self):
        while True:
            now=utcnow()
            local=now.astimezone(IST)
            if local.weekday()<5 and time(9,15)<=local.time().replace(tzinfo=None)<=time(15,35):
                for symbol in self.dashboard.provider.supported_symbols():
                    try:
                        snapshot=await self.dashboard.get(symbol)
                        checked=utcnow()
                        self.last_checked[symbol]=checked.isoformat()
                        if not snapshot.quality.usable_for_analysis:
                            self.errors[symbol]="Inputs stale or incomplete; alerts suppressed."
                        else:
                            self.errors.pop(symbol,None)
                        try:
                            await asyncio.to_thread(alert_audit.record_market,self.path,snapshot,checked)
                            self.audit_error=None
                        except Exception:self.audit_error='Market audit write failed; future outcomes may have gaps.'
                        try:
                            await self.paper_call(paper_plans.record,self.path,snapshot,checked)
                            self.paper_error=None
                        except Exception:self.paper_error='Paper-plan recording unavailable; observations may have gaps.'
                        try:
                            await self.record_setups(snapshot)
                        except Exception:
                            self.errors[symbol]="Setup journal write failed; market alert checks continue."
                        for event in self.detector.evaluate(snapshot,checked):
                            event['provenance']={'provider':snapshot.provider,'snapshot_id':snapshot.snapshot_id,
                                'captured_at':checked.isoformat(),'quality':snapshot.quality.model_dump(mode='json'),
                                'frames':[f.model_dump(mode='json') for f in snapshot.research.frames]}
                            decision = getattr(snapshot.research, 'options_decision', {})
                            event['provenance']['options_decision'] = {
                                key: decision.get(key) for key in
                                ('schema', 'decision_id', 'state', 'action', 'eligible', 'reason_codes')}
                            if await self.save(event):
                                await self.deliver(event)
                            else:
                                self.detector.reasons[symbol]="Qualifying change already recorded or within 10-minute cooldown"
                        await self.checkpoint(symbol,checked,snapshot.provider)
                    except Exception:
                        try:await self.paper_call(paper_plans.failure,self.path,symbol,utcnow())
                        except Exception:self.paper_error='Paper-plan gap could not be recorded.'
                        try:await asyncio.to_thread(alert_audit.record_failure,self.path,getattr(self.dashboard,'provider_name','unknown'),symbol,utcnow())
                        except Exception:self.audit_error='Monitoring failure audit could not be stored.'
                        self.detector.previous.pop(symbol,None)
                        self.detector.reasons[symbol]="Market check failed; waiting for fresh data"
                        await self.checkpoint(symbol,utcnow(),None)
                        self.errors[symbol]="Market check failed; alerts suppressed until fresh data returns."
            try:await self.paper_call(paper_plans.expire,self.path,utcnow())
            except Exception:self.paper_error='Paper-plan expiry check unavailable.'
            await asyncio.sleep(30)

    async def status(self):
        def read():
            with closing(sqlite3.connect(self.path)) as db:
                return [json.loads(row[0]) for row in db.execute("SELECT payload FROM notifications WHERE created>=? ORDER BY created DESC LIMIT 50",(utcnow().timestamp()-7*86400,))]
        local=utcnow().astimezone(IST)
        in_schedule=local.weekday()<5 and time(9,15)<=local.time().replace(tzinfo=None)<=time(15,35)
        monitoring={symbol:{"reason":self.detector.reasons.get(symbol,"Waiting for first market check") if in_schedule else "Outside scheduled monitoring hours",
            "last_checked":self.last_checked.get(symbol),
            "last_candle":self.detector.previous.get(symbol,{}).get("time"),
            "candidate_count":sum(v=="CANDIDATE" for v in self.detector.previous.get(symbol,{}).get("setups",{}).values())}
            for symbol in self.dashboard.provider.supported_symbols()}
        return {"enabled":True,"items":await asyncio.to_thread(read),"last_checked":self.last_checked,
            "monitoring":monitoring,"checkpoint_error":self.checkpoint_error,"audit_error":self.audit_error,
            "errors":self.errors,"telegram_enabled":self.config.telegram_enabled,
            "delivery_error":self.delivery_error,
            "schedule":"Weekdays 09:15-15:35 IST; 30-second checks; fresh closed-bar transitions only."}

    async def close(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        if self.http:
            await self.http.aclose()

"""Persist sampled shadow-feed quality, not tick data or trading outcomes."""
import asyncio
from contextlib import closing
from datetime import datetime,timedelta,time
import json
import math
from pathlib import Path
import sqlite3
import uuid
from app.services.market_data import IST,utcnow,timestamp


class StreamQuality:
    def __init__(self,path,source):
        self.path=Path(path);self.source=source;self.run_id=uuid.uuid4().hex
        self.task=None;self.error=None;self.last_saved=None

    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=3)
        try:db.execute('CREATE TABLE IF NOT EXISTS samples (day TEXT,slot INTEGER,run TEXT,payload TEXT,PRIMARY KEY(day,slot))')
        except Exception:
            db.close()
            raise
        return db

    def capture(self,state,now):
        local=now.astimezone(IST)
        if local.weekday()>=5 or not time(9,15)<=local.time().replace(tzinfo=None)<time(15,30):return None
        slot=int((local-datetime.combine(local.date(),time(9,15),IST)).total_seconds()//30)
        # Explicit allowlist: no tokens, URLs, raw frames or exception strings.
        data={k:state.get(k) for k in ('connected','subscriptions','fresh_instruments','received_instruments','connections','messages','invalid_packets')}
        data.update(at=now.isoformat(),unsupported_packets=sum(state.get('unsupported_formats',{}).values()),comparisons=[])
        for label,c in state.get('rest_comparisons',{}).items():
            stamp=timestamp(c.get('as_of'));difference=c.get('absolute_price_difference')
            if stamp and 0<=(now-stamp).total_seconds()<=15 and type(difference) in (int,float) and math.isfinite(difference):
                data['comparisons'].append(dict(contract=label,as_of=c['as_of'],absolute_price_difference=difference))
        return local.date().isoformat(),slot,data

    def write(self,sample):
        day,slot,data=sample
        with closing(self.connect()) as db,db:
            db.execute('INSERT OR IGNORE INTO samples VALUES(?,?,?,?)',(day,slot,self.run_id,json.dumps(data)))
            db.execute('DELETE FROM samples WHERE day<?',((datetime.fromisoformat(day)-timedelta(days=30)).date().isoformat(),))

    async def record(self,now=None):
        now=now or utcnow()
        try:
            sample=self.capture(self.source(),now)
            if sample is None:return
            await asyncio.to_thread(self.write,sample)
            self.last_saved=now.isoformat();self.error=None
        except Exception:self.error='Quality sample could not be saved.'

    def start(self):
        if self.task is None:self.task=asyncio.create_task(self.run())

    async def run(self):
        while True:
            await self.record()
            await asyncio.sleep(30)

    def read(self,day,now):
        with closing(self.connect()) as db:
            rows=db.execute('SELECT slot,run,payload FROM samples WHERE day=? ORDER BY slot',(day.isoformat(),)).fetchall()
        local=now.astimezone(IST);start=datetime.combine(day,time(9,15),IST)
        # Include only elapsed sample slots; absence means unknown, never uptime.
        expected=0 if day.weekday()>=5 else min(750,max(0,int((local-start).total_seconds()//30)+1))
        if day>local.date():expected=0
        records=[(slot,run,json.loads(payload)) for slot,run,payload in rows if slot<expected]
        count=len(records);connected=sum(bool(d['connected']) for _,_,d in records)
        full=sum(bool(d['connected']) and (d.get('subscriptions') or 0)>0 and d.get('fresh_instruments')==d.get('subscriptions') for _,_,d in records)
        longest=streak=0;slots={slot for slot,_,_ in records}
        for slot in range(expected):
            streak=0 if slot in slots else streak+1;longest=max(longest,streak)
        runs={}
        comparisons={}
        for _,run,d in records:
            totals=runs.setdefault(run,dict(connections=0,invalid_packets=0,unsupported_packets=0))
            for k in totals:totals[k]=max(totals[k],d.get(k) or 0)
            for c in d['comparisons']:
                comparisons[(c['contract'],c['as_of'])]=c['absolute_price_difference']
        return dict(day=day.isoformat(),mode='shadow_only',promotion='NOT ASSESSED',
            sample_interval_seconds=30,expected_slots=expected,recorded_samples=count,missing_slots=max(0,expected-count),
            longest_missing_seconds=longest*30,coverage_pct=round(100*count/expected,2) if expected else None,
            connected_sample_pct=round(100*connected/count,2) if count else None,
            all_subscribed_fresh_sample_pct=round(100*full/count,2) if count else None,
            observed_process_runs=len(runs),reconnects_in_observed_runs=sum(max(0,r['connections']-1) for r in runs.values()),
            invalid_packets_in_observed_runs=sum(r['invalid_packets'] for r in runs.values()),
            unsupported_packets_in_observed_runs=sum(r['unsupported_packets'] for r in runs.values()),
            comparison_observations=len(comparisons),max_absolute_price_difference=max(comparisons.values()) if comparisons else None,
            latest=records[-1][2] if records else None,
            note='30-second samples, not continuous uptime. Missing slots are unknown. Weekday 09:15-15:30 IST schedule; exchange holidays/special sessions not inferred. Comparisons use different receive times, not an accuracy score. Counters cover observed process runs. A partial day cannot validate a full session.')

    async def report(self,day):
        data=await asyncio.to_thread(self.read,day,utcnow())
        return dict(data,recorder_running=self.task is not None and not self.task.done(),storage_error=self.error)

    async def close(self):
        if self.task:
            self.task.cancel();await asyncio.gather(self.task,return_exceptions=True);self.task=None

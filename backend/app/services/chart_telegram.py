"""Separate opt-in chart bot. At-most-once attempts; no order client or token renewal."""
import asyncio
from contextlib import closing
from datetime import datetime, time, timedelta
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import httpx
from app.services.chart_image import chart_data, render_chart
from app.services.chart_message import chart_message
from app.services.market_data import IST, utcnow
from app.services.equity_audit import calendar_day, CALENDAR


def market_window(now):
    local=now.astimezone(IST)
    # Annual NSE regular-session baseline; no special-session or unknown-year sends.
    return calendar_day(local.date())[0]=='SCHEDULED_REGULAR' and time(9,15)<=local.time().replace(tzinfo=None)<time(15,32)


class ChartTelegram:
    def __init__(self, dashboard, config):
        self.dashboard=dashboard;self.config=config;self.path=Path(config.chart_telegram_db_path)
        self.task=None;self.http=None;self.error=None;self.previous={};self.last_check=None
        self.lock=asyncio.Lock()

    def configured(self):
        if self.config.chart_telegram_interval_minutes % self.config.chart_telegram_minutes:return False
        if not self.symbols() or not (self.config.chart_telegram_origin or self.config.frontend_origin).startswith('https://'):return False
        token=self.config.chart_telegram_bot_token
        existing=[self.config.telegram_bot_token,self.config.news_telegram_bot_token]
        if not re.fullmatch(r'\d+:[A-Za-z0-9_-]{20,}',token or '') or not re.fullmatch(r'-?\d{1,20}|@[A-Za-z0-9_]{5,32}',self.config.chart_telegram_chat_id or ''):
            return False
        # A rotated token for an existing bot must not repurpose that bot either.
        return all(not other or token.split(':')[0]!=other.split(':')[0] for other in existing)

    def symbols(self):
        values=[v.strip().upper() for v in self.config.chart_telegram_symbols.split(',')]
        return values if 1<=len(values)<=3 and len(set(values))==len(values) and all(v in ('NIFTY','BANKNIFTY','SENSEX') for v in values) else []

    def connect(self):
        db=sqlite3.connect(self.path,timeout=5);db.execute('PRAGMA busy_timeout=5000')
        return db

    def initialize(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS chart_deliveries(id TEXT PRIMARY KEY, at TEXT NOT NULL, symbol TEXT NOT NULL, status TEXT NOT NULL, image_sha256 TEXT, message_id INTEGER)')
            db.execute("UPDATE chart_deliveries SET status='unknown' WHERE status='attempting'")

    async def start(self):
        if not self.config.chart_telegram_enabled:return
        if not self.configured():
            self.error='A distinct chart-bot token and destination must be configured privately.';return
        if self.dashboard.provider_name=='mock':
            self.error='Live data is required; chart delivery is blocked for mock providers.';return
        try:
            await asyncio.to_thread(self.initialize)
            self.http=httpx.AsyncClient(timeout=15,follow_redirects=False)
            self.task=asyncio.create_task(self.run())
        except Exception:
            self.error='Chart delivery initialization unavailable; no message sent.'

    def reserve(self,key,symbol,now,image):
        with closing(self.connect()) as db,db:
            db.execute('DELETE FROM chart_deliveries WHERE at < ?',((now-timedelta(days=30)).isoformat(),))
            cursor=db.execute('INSERT OR IGNORE INTO chart_deliveries VALUES(?,?,?,?,?,NULL)',
                (key,now.isoformat(),symbol,'attempting',hashlib.sha256(image).hexdigest()))
            return cursor.rowcount==1

    def finish(self,key,status,message_id=None):
        with closing(self.connect()) as db,db:
            db.execute('UPDATE chart_deliveries SET status=?, message_id=? WHERE id=?',(status,message_id,key))

    def attempted(self,key):
        with closing(self.connect()) as db:
            return db.execute('SELECT 1 FROM chart_deliveries WHERE id=?',(key,)).fetchone() is not None

    def event_key(self,payload,now):
        stamp=payload['as_of'];symbol=payload['symbol'];minutes=self.config.chart_telegram_minutes
        prior=self.previous.get(symbol);self.previous[symbol]=stamp
        if not market_window(now) or not 0<=(now-stamp).total_seconds()<=90:return None
        local=stamp.astimezone(IST);elapsed=local.hour*60+local.minute-(9*60+15)
        if local.date()!=now.astimezone(IST).date() or not 0<elapsed<=375 or elapsed%minutes:return None
        scheduled=elapsed%self.config.chart_telegram_interval_minutes==0
        adjacent=prior is not None and stamp>prior and (stamp-prior).total_seconds()<=minutes*60+90
        crossings=[e for e in payload['events'] if e.get('reference_kind') in ('support','resistance') and e.get('state') in ('CLOSED ABOVE','CLOSED BELOW','FAILED BREAK ABOVE','FAILED BREAK BELOW')]
        if self.config.chart_telegram_mode=='changes':
            if not adjacent:return None
            events=[e for e in payload['events'] if e.get('name') in ('DEMA10','DEMA20','DEMA50') or e.get('reference_kind') in ('support','resistance')]
            if not events:return None
            payload['delivery_reason']='Indicator / level observation'
        elif self.config.chart_telegram_mode=='hybrid':
            if not scheduled and not (adjacent and crossings):return None
            payload['delivery_reason']=('15-minute chart update' if self.config.chart_telegram_interval_minutes==15 else 'Scheduled chart update')+(' + support/resistance cross' if adjacent and crossings else '')
            payload['delivery_crossings']=crossings if adjacent else []
        else:
            if not scheduled:return None
            payload['delivery_reason']='Scheduled chart update'
        bot=self.config.chart_telegram_bot_token.split(':')[0]
        # A boundary that is both scheduled and a cross is one durable delivery.
        return hashlib.sha256(f'{bot}|{symbol}|{minutes}|{stamp.isoformat()}'.encode()).hexdigest()

    async def tick(self,now=None):
        if not self.config.chart_telegram_enabled or not self.configured() or self.http is None:return
        now=now or utcnow();self.last_check=now.isoformat()
        if not market_window(now):self.previous.clear();return
        if self.config.chart_telegram_mode=='interval':
            local=now.astimezone(IST)
            elapsed=(local.hour*60+local.minute-555)*60+local.second
            interval=self.config.chart_telegram_interval_minutes*60
            if elapsed<interval or elapsed%interval>90:return
        else:
            local=now.astimezone(IST);elapsed=(local.hour*60+local.minute-555)*60+local.second
            if elapsed<self.config.chart_telegram_minutes*60 or elapsed%(self.config.chart_telegram_minutes*60)>90:return
        if self.lock.locked():return
        async with self.lock:
            for symbol in self.symbols():
                if symbol not in self.dashboard.provider.supported_symbols():continue
                try:
                    snapshot=await self.dashboard.get(symbol)
                    payload=chart_data(snapshot,self.config.chart_telegram_minutes,now)
                    key=self.event_key(payload,now)
                    if not key:continue
                    if await asyncio.to_thread(self.attempted,key):continue
                    image=await asyncio.to_thread(render_chart,payload)
                    # Never publish a render after its live/fresh window has elapsed.
                    checked=utcnow()
                    chart_data(snapshot,self.config.chart_telegram_minutes,checked)
                    if not market_window(checked) or not 0<=(checked-payload['as_of']).total_seconds()<=90:continue
                    if not await asyncio.to_thread(self.reserve,key,symbol,checked,image):continue
                except Exception:
                    self.previous.pop(symbol,None)
                    self.error='Fresh chart evidence or rendering unavailable; no substitute sent.';continue
                status='unknown';message_id=None
                try:
                    message=chart_message(payload,self.config.chart_telegram_origin or self.config.frontend_origin,private_chat=str(self.config.chart_telegram_chat_id).isdigit())
                    response=await self.http.post('https://api.telegram.org/bot'+self.config.chart_telegram_bot_token+'/sendPhoto',
                        data={'chat_id':self.config.chart_telegram_chat_id,'caption':message['caption'],
                              'reply_markup':json.dumps(message['reply_markup'])},
                        files={'photo':('chart.png',image,'image/png')})
                    body=response.json()
                    if response.status_code==200 and body.get('ok') is True and type((body.get('result') or {}).get('message_id')) is int:
                        status='api_accepted';message_id=body['result']['message_id']
                    elif body.get('ok') is False:status='rejected'
                except Exception:pass  # An uncertain send is never automatically retried.
                try:await asyncio.to_thread(self.finish,key,status,message_id)
                except Exception:status='unknown'
                self.error=None if status=='api_accepted' else 'Chart delivery rejected or outcome unknown. No automatic retry of this chart.'

    async def run(self):
        while True:
            try:await self.tick()
            except asyncio.CancelledError:raise
            except Exception:self.error='Chart worker unavailable; private diagnostics suppressed.'
            await asyncio.sleep(30)

    def status(self):
        counts=None
        if self.config.chart_telegram_enabled and self.path.is_file():
            try:
                with closing(self.connect()) as db:
                    counts=dict(db.execute('SELECT status,COUNT(*) FROM chart_deliveries GROUP BY status').fetchall())
            except Exception:pass
        return {'enabled':self.config.chart_telegram_enabled,'configured':self.configured(),
                'running':self.task is not None and not self.task.done(),'error':self.error,
                'minutes':self.config.chart_telegram_minutes,'mode':self.config.chart_telegram_mode,
                'interval_minutes':self.config.chart_telegram_interval_minutes,'last_checked_at':self.last_check,
                'symbols':self.symbols(),'extra_cross_alerts':self.config.chart_telegram_mode=='hybrid',
                'counts':counts,'delivery_history_available':counts is not None,'live_order_execution':False,
                'scope':'Regular-session 5m/15m index observations through 15:30 IST, with up to 90s delivery grace. Annual NSE calendar only; amendments and special sessions unsupported. Fresh closed bars only.',
                'calendar_id':CALENDAR['id'],'calendar_scope':CALENDAR['scope'],
                'delivery':'API acceptance is not human receipt. Uncertain attempts are not automatically retried.'}

    async def close(self):
        if self.task:
            self.task.cancel();await asyncio.gather(self.task,return_exceptions=True)
        if self.http:await self.http.aclose()

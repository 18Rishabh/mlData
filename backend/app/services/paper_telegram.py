"""Allowlisted, read-only paper monitor. No paper controls or broker clients."""
import asyncio
from contextlib import closing
from datetime import timedelta
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlencode, urlsplit
import httpx
from app.services.market_data import IST, timestamp, utcnow
from app.services.chart_image import RENDER_LOCK

COMMANDS={'start','summary','positions','journal','report','chart','help'}

class TelegramRejected(ValueError):
    pass

def bounded(text,units=3500):
    return str(text).encode('utf-16-le')[:units*2].decode('utf-16-le',errors='ignore')

def number(value):
    return f'{value:,.2f}' if type(value) in (int,float) and math.isfinite(value) else 'Unavailable'

def stamp(value):
    at=timestamp(value)
    return at.astimezone(IST).strftime('%d %b %Y %H:%M:%S IST') if at else 'Unavailable'

def summary_text(status,now,title='Account summary'):
    account=status.get('account')
    head=f'PAPER / VIRTUAL MONEY — {title}\n'
    if not account:return head+'No paper run configured. Configure and confirm a dated virtual session in the dashboard. Opening this bot never starts one.\nReal order execution is disabled.'
    at=timestamp(account.get('checked_at'))
    fresh=at is not None and 0<=(now-at).total_seconds()<=90
    return head+f"Session {account['config']['session_date']} / {account['mode']}\nObserved: {stamp(account.get('checked_at'))}\n"+('Recent recorded observation\n' if fresh else 'STALE / missing current observation; historical values only\n')+f"Virtual capital: ₹{number(account['config'].get('capital'))}\nCash: ₹{number(account.get('cash'))}\nMarked equity: ₹{number(account.get('equity'))}\nSession P&L: ₹{number(account.get('daily_pnl'))}\nRealized P&L: ₹{number(account.get('realized_pnl'))}\nOpen / pending: {len(account['positions'])} / {len(account['pending'])}\n"+str(account.get('data_status',''))+'\nAssumed sampled fills and costs. Missing marks are not zero. No real orders.'

def command_text(command,status,now):
    if command in ('start','help'):
        return 'PAPER / VIRTUAL MONEY\nRead-only server paper monitor.\n/summary — virtual account\n/positions — open and pending\n/journal — retained events\n/report — costs and session report\n/chart — paper equity image\n/help — this guide\nUse the Mini App below to inspect details. Session setup remains in the dashboard with its confirmations. Tailscale is required on your device. No real orders.'
    account=status.get('account')
    if not account:return summary_text(status,now)
    if command=='positions':
        rows=[f"{p['symbol']} / {p['quantity']} virtual shares\nAssumed entry {number(p.get('entry'))} / mark {number(p.get('mark'))}\nStop {number(p.get('stop'))} / target {number(p.get('target'))}" for p in account['positions']]
        return bounded('PAPER / VIRTUAL MONEY — Positions\nObserved: '+stamp(account.get('checked_at'))+'\n'+('\n\n'.join(rows) or 'No open virtual positions.')+f"\nPending intents: {len(account['pending'])}\nMarks are recorded snapshots; check their time. Missing prices remain unavailable. Stops are assumptions, not guaranteed fills.")
    if command=='journal':
        return bounded('PAPER / VIRTUAL MONEY — Retained journal\n'+('\n'.join(f"{stamp(e.get('at'))} / {e.get('kind')} / {e.get('symbol') or 'Account'}\n{str(e.get('message',''))[:180]}" for e in account['events'][-12:]) or 'No retained events.')+'\nBounded retained journal; not a guarantee of complete history.')
    text=summary_text(status,now,'Session report' if command=='report' else 'Account summary')
    if command=='report':
        text+=f"\nClosed observations: {len(account['closed'])}\nAssumed fee/slippage per side: {number(account['config'].get('fee_bps'))} / {number(account['config'].get('slippage_bps'))} bps\nUnresolved positions remain part of the outcome. This is the cash pilot through before 15:15, not an exchange closing valuation. Paper results do not establish live profitability."
    return bounded(text)

def paper_image(status,points):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    account=status.get('account')
    if not account:raise ValueError('No paper account.')
    with RENDER_LOCK:
        fig=Figure(figsize=(10,7),dpi=120,facecolor='#0b1825');FigureCanvasAgg(fig)
        ax=fig.add_subplot(111);fig.subplots_adjust(top=.71,bottom=.19,left=.13,right=.95)
        ax.set_facecolor('#102333');ax.tick_params(colors='#bdd5e3');ax.grid(alpha=.12)
        for spine in ax.spines.values():spine.set_color('#355063')
        if len(points)>=2 and any(p['equity'] is not None for p in points):
            xs=[];ys=[]
            for i,p in enumerate(points):
                if p.get('gap_before'):xs.append(i-.5);ys.append(float('nan'))
                xs.append(i);ys.append(p['equity'] if p['equity'] is not None else float('nan'))
            ax.plot(xs,ys,color='#55d8b0',lw=2,marker='.',markersize=3)
            ticks=sorted({0,len(points)//2,len(points)-1});ax.set_xticks(ticks,[stamp(points[i]['at']).split(' ',3)[-1] for i in ticks])
        else:
            ax.set_xticks([]);ax.set_yticks([])
            ax.text(.5,.5,'Recorded equity unavailable; no value inferred' if len(points)>=2 else 'Waiting for enough recorded paper observations',ha='center',va='center',color='#e6c082',transform=ax.transAxes)
        ax.set_ylabel('Virtual marked equity / INR',color='#bdd5e3')
        fig.text(.08,.92,'PAPER / VIRTUAL MONEY',color='#55d8b0',fontsize=20,weight='bold')
        fig.text(.08,.86,'Session '+account['config']['session_date']+' / '+account['mode'],color='#dcecf5',fontsize=13)
        fig.text(.08,.80,'Equity ₹'+number(account.get('equity'))+' / P&L ₹'+number(account.get('daily_pnl')),color='#dcecf5',fontsize=13)
        fig.text(.08,.10,'Observed: '+stamp(account.get('checked_at')),color='#bdd5e3',fontsize=10)
        fig.text(.08,.055,'Recorded paper marks only. Gaps stay missing. Sampled fills/costs; no real orders.',color='#e6c082',fontsize=10)
        buf=BytesIO();fig.savefig(buf,format='png',facecolor=fig.get_facecolor());fig.clear();result=buf.getvalue()
        if len(result)>8*1024*1024:raise ValueError('Image exceeds bound.')
        return result

class PaperTelegram:
    def __init__(self,paper,config):
        self.paper=paper;self.config=config;self.path=Path(config.paper_telegram_db_path)
        self.tasks=[];self.http=None;self.ready=False;self.connected=False;self.username=None;self.error=None;self.last_check=None;self.baselined=False
        self.send_lock=asyncio.Lock();self.last_send=0

    def configured(self):
        token=self.config.paper_telegram_bot_token
        try:origin=urlsplit(self.config.paper_telegram_origin)
        except ValueError:return False
        existing=(self.config.telegram_bot_token,self.config.news_telegram_bot_token,self.config.chart_telegram_bot_token)
        owner=self.config.paper_telegram_owner_id or self.config.paper_telegram_chat_id
        chat=self.config.paper_telegram_chat_id
        return bool(self.paper and re.fullmatch(r'\d+:[A-Za-z0-9_-]{20,}',token or '') and re.fullmatch(r'\d{1,20}',owner or '') and (not chat or chat==owner) and origin.scheme=='https' and origin.netloc and not origin.username and not origin.password and not origin.query and not origin.fragment and origin.path in ('','/') and all(not t or t.split(':')[0]!=token.split(':')[0] for t in existing))

    def destination(self):
        return self.config.paper_telegram_chat_id or self.meta('paired_chat','')

    def connect(self):
        return sqlite3.connect(self.path,timeout=5)

    def initialize(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS deliveries(id TEXT PRIMARY KEY,at TEXT NOT NULL,status TEXT NOT NULL,message_id INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS points(account_id TEXT NOT NULL,at TEXT NOT NULL,equity REAL,pnl REAL,PRIMARY KEY(account_id,at))')
            db.execute("UPDATE deliveries SET status='unknown' WHERE status='attempting'")
            bot=self.config.paper_telegram_bot_token.split(':')[0]
            row=db.execute("SELECT value FROM meta WHERE key='bot_id'").fetchone()
            if row and row[0]!=bot:raise ValueError('Ledger belongs to another identity.')
            db.execute("INSERT OR IGNORE INTO meta VALUES('bot_id',?)",(bot,))

    def meta(self,key,default=None):
        with closing(self.connect()) as db:row=db.execute('SELECT value FROM meta WHERE key=?',(key,)).fetchone()
        return json.loads(row[0]) if row and key!='bot_id' else default

    def save(self,key,value):
        with closing(self.connect()) as db,db:db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(key,json.dumps(value)))

    def reserve(self,key,now):
        with closing(self.connect()) as db,db:
            db.execute('DELETE FROM deliveries WHERE at<?',((now-timedelta(days=30)).isoformat(),))
            return db.execute('INSERT OR IGNORE INTO deliveries VALUES(?,?,?,NULL)',(key,now.isoformat(),'attempting')).rowcount==1

    def attempted(self,key):
        with closing(self.connect()) as db:return db.execute('SELECT 1 FROM deliveries WHERE id=?',(key,)).fetchone() is not None

    def finish(self,key,status,message_id):
        with closing(self.connect()) as db,db:db.execute('UPDATE deliveries SET status=?,message_id=? WHERE id=?',(status,message_id,key))

    def buttons(self,tab='summary'):
        def button(label,view):return {'text':label,'web_app':{'url':self.config.paper_telegram_origin.rstrip('/')+'/?'+urlencode({'telegram':'paper','tab':view})}}
        return {'inline_keyboard':[[button('Open paper account',tab)],[button('Positions','positions'),button('Journal','journal'),button('Charts','charts')]]}

    def record_point(self,account):
        at=timestamp(account.get('checked_at'))
        if at is None:return
        def finite(v):return v if type(v) in (int,float) and math.isfinite(v) else None
        with closing(self.connect()) as db,db:
            db.execute('INSERT OR IGNORE INTO points VALUES(?,?,?,?)',(account['account_id'],at.isoformat(),finite(account.get('equity')),finite(account.get('daily_pnl'))))
            db.execute('DELETE FROM points WHERE at<?',((utcnow()-timedelta(days=30)).isoformat(),))
            db.execute('DELETE FROM points WHERE account_id=? AND at NOT IN (SELECT at FROM points WHERE account_id=? ORDER BY at DESC LIMIT 2000)',(account['account_id'],account['account_id']))

    def series(self,account_id):
        if not self.path.is_file() or not account_id:return []
        with closing(self.connect()) as db:
            rows=db.execute('SELECT at,equity,pnl FROM points WHERE account_id=? ORDER BY at DESC LIMIT 2000',(account_id,)).fetchall()
        points=[{'at':r[0],'equity':r[1],'pnl':r[2]} for r in reversed(rows)]
        for previous,current in zip(points,points[1:]):
            if (timestamp(current['at'])-timestamp(previous['at'])).total_seconds()>90:current['gap_before']=True
        return points

    async def api(self,method,body,files=None):
        url='https://api.telegram.org/bot'+self.config.paper_telegram_bot_token+'/'+method
        response=await self.http.post(url,data=body,files=files) if files else await self.http.post(url,json=body)
        result=response.json()
        if result.get('ok') is False:raise TelegramRejected('Telegram request rejected.')
        if not response.is_success or result.get('ok') is not True:raise ValueError('Telegram request unavailable.')
        return result.get('result')

    async def start(self):
        if not self.config.paper_telegram_enabled:return
        if not self.configured():self.error='Distinct paper bot, HTTPS origin and private destination required.';return
        try:
            await asyncio.to_thread(self.initialize);self.http=httpx.AsyncClient(timeout=30,follow_redirects=False)
            self.tasks=[asyncio.create_task(self.poll_loop()),asyncio.create_task(self.monitor_loop())]
        except Exception:self.error='Paper bot initialization unavailable.'

    async def bootstrap(self):
        me=await self.api('getMe',{});assert str(me['id'])==self.config.paper_telegram_bot_token.split(':')[0]
        self.username=me['username']
        webhook=await self.api('getWebhookInfo',{});assert not webhook.get('url')
        await self.api('setMyCommands',{'commands':[{'command':c,'description':d} for c,d in [('summary','Virtual account summary'),('positions','Virtual positions'),('journal','Retained paper events'),('report','Session and costs report'),('chart','Paper equity image'),('help','Read-only guide')]]})
        self.connected=True
        if await asyncio.to_thread(self.destination):await self.activate_destination()
        self.error=None

    async def activate_destination(self):
        destination=await asyncio.to_thread(self.destination)
        assert destination==(self.config.paper_telegram_owner_id or self.config.paper_telegram_chat_id)
        chat=await self.api('getChat',{'chat_id':destination});assert chat['type']=='private'
        await self.api('setChatMenuButton',{'chat_id':int(destination),'menu_button':{'type':'web_app','text':'Paper account','web_app':self.buttons()['inline_keyboard'][0][0]['web_app']}})
        self.ready=True
        if not self.config.paper_telegram_chat_id and not await asyncio.to_thread(self.attempted,'pair-welcome'):
            status=await asyncio.to_thread(self.paper.status)
            await self.send('pair-welcome',command_text('start',status,utcnow()),status,utcnow())

    async def send(self,key,text,status,now,photo=False,tab='summary'):
        destination=await asyncio.to_thread(self.destination)
        if not destination:return
        if await asyncio.to_thread(self.attempted,key):return
        image=None
        if photo and status.get('account'):
            points=await asyncio.to_thread(self.series,status['account']['account_id'])
            image=await asyncio.to_thread(paper_image,status,points)
        if not await asyncio.to_thread(self.reserve,key,now):return
        outcome='unknown';message_id=None
        try:
            async with self.send_lock:
                await asyncio.sleep(max(0,1.1-(time.monotonic()-self.last_send)))
                self.last_send=time.monotonic()
                if image:
                    result=await self.api('sendPhoto',{'chat_id':destination,'caption':bounded(text,1000),'reply_markup':json.dumps(self.buttons(tab))},files={'photo':('paper-account.png',image,'image/png')})
                else:result=await self.api('sendMessage',{'chat_id':destination,'text':bounded(text),'reply_markup':self.buttons(tab)})
            assert type(result['message_id']) is int
            message_id=result['message_id'];outcome='accepted';self.error=None
        except TelegramRejected:outcome='rejected';self.error='Paper notification rejected; no automatic retry.'
        except Exception:self.error='Paper notification outcome unknown; no automatic retry.'
        await asyncio.to_thread(self.finish,key,outcome,message_id)

    async def poll_once(self):
        updates=await self.api('getUpdates',{'offset':await asyncio.to_thread(self.meta,'offset',0),'limit':30,'timeout':15,'allowed_updates':['message']})
        if self.error=='Paper bot connection unavailable; private diagnostics suppressed.':self.error=None
        for update in updates:
            uid=update.get('update_id')
            if type(uid) is not int:continue
            # Persist consumption first; an interrupted command is not replayed.
            old=await asyncio.to_thread(self.meta,'offset',0)
            if uid<old:continue
            await asyncio.to_thread(self.save,'offset',uid+1)
            message=update.get('message',{});chat=message.get('chat',{});sender=message.get('from',{})
            owner=self.config.paper_telegram_owner_id or self.config.paper_telegram_chat_id
            if chat.get('type')!='private' or str(chat.get('id'))!=owner or sender.get('id')!=chat.get('id') or sender.get('is_bot'):continue
            text=message.get('text','')
            if not isinstance(text,str) or len(text)>200 or not text.startswith('/'):continue
            words=text.split();name=words[0][1:].split('@')
            if len(name)>1 and name[1].lower()!=self.username.lower():continue
            command=name[0].lower()
            if not self.ready:
                if command!='start':continue
                await asyncio.to_thread(self.save,'paired_chat',str(chat['id']))
                await self.activate_destination()
                continue
            status=await asyncio.to_thread(self.paper.status);now=utcnow()
            reply=command_text(command if command in COMMANDS else 'help',status,now)
            await self.send('command:'+str(uid),reply,status,now,photo=command=='chart',tab={'positions':'positions','journal':'journal','chart':'charts'}.get(command,'summary'))

    async def poll_loop(self):
        while True:
            try:
                if not self.connected:await self.bootstrap()
                elif not self.ready and await asyncio.to_thread(self.destination):await self.activate_destination()
                await self.poll_once()
            except asyncio.CancelledError:raise
            except Exception:self.error='Paper bot connection unavailable; private diagnostics suppressed.';await asyncio.sleep(15)

    async def monitor_once(self,now=None):
        if not self.ready:return
        now=now or utcnow();self.last_check=now.isoformat();status=await asyncio.to_thread(self.paper.status);account=status.get('account')
        if not account:self.baselined=True;return
        await asyncio.to_thread(self.record_point,account)
        events=account.get('events',[]);hashes=[hashlib.sha256(json.dumps(e,sort_keys=True).encode()).hexdigest() for e in events]
        prior=await asyncio.to_thread(self.meta,'cursor',{})
        current={'account_id':account['account_id'],'last':hashes[-1] if hashes else None}
        new=[];gap=False
        if self.baselined and prior.get('account_id')==account['account_id']:
            if prior.get('last') in hashes:new=events[len(hashes)-1-hashes[::-1].index(prior['last'])+1:]
            elif prior.get('last') is None:new=events
            else:gap=True
        elif self.baselined:
            await self.send('run:'+account['account_id'],summary_text(status,now,'New dated virtual run observed'),status,now)
        self.baselined=True;await asyncio.to_thread(self.save,'cursor',current)
        if gap:await self.send('gap:'+account['account_id']+':'+str(current['last']),'PAPER / VIRTUAL MONEY — Monitor gap\nRetained events no longer overlap the last monitored event. Earlier notifications were not replayed. Check the recorded journal.',status,now,tab='journal')
        new=[e for e in new if timestamp(e.get('at')) is not None and 0<=(now-timestamp(e['at'])).total_seconds()<=90]
        if len(new)>5:
            text='PAPER / VIRTUAL MONEY — Event batch\n'+('\n'.join(f"{e.get('kind')} / {e.get('symbol') or 'Account'}: {e.get('message','')}" for e in new))+'\nOpen the retained journal for details. Assumed fills; no real orders.'
            await self.send('batch:'+account['account_id']+':'+str(current['last']),text,status,now,photo=True,tab='journal');new=[]
        for event in new:
            identity={k:v for k,v in event.items() if k!='at'} if event.get('kind')=='SKIP' else event
            key='event:'+account['account_id']+':'+hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
            text=f"PAPER / VIRTUAL MONEY — {event.get('kind')}\n{event.get('symbol') or 'Account'} / {stamp(event.get('at'))}\n{event.get('message','')}\n"
            symbol=event.get('symbol');position=next((p for p in reversed(account['positions']+account['closed']) if p['symbol']==symbol),None)
            if position:text+=f"Virtual shares {position['quantity']} / entry {number(position.get('entry'))}\nStop {number(position.get('stop'))} / target {number(position.get('target'))}\nAssumed exit {number(position.get('exit'))} / realized P&L {number(position.get('pnl'))}\n"
            text+='Observed account: '+stamp(account.get('checked_at'))+'\nAssumed sampled fills/costs. No real orders.'
            await self.send(key,text,status,now,photo=event.get('kind') in ('PAPER_ENTRY','PAPER_EXIT'),tab='journal')
        local=now.astimezone(IST);same_day=account['config']['session_date']==local.date().isoformat();minute=local.hour*60+local.minute;elapsed=minute-555
        checked=timestamp(account.get('checked_at'));stale=checked is None or not 0<=(now-checked).total_seconds()<=90
        health=('worker-error' if status.get('error') or not status.get('worker_running') else 'marks-unavailable' if account.get('equity') is None else 'stale-observation' if same_day and account['mode']=='RUNNING' and 555<=minute<915 and stale else 'ok')
        old_health=await asyncio.to_thread(self.meta,'health')
        if health!=old_health:
            await asyncio.to_thread(self.save,'health',health)
            if health!='ok':await self.send('health:'+account['account_id']+':'+health+':'+str(account.get('checked_at')),summary_text(status,now,'Data / worker block'),status,now)
        if same_day and account['mode']=='RUNNING' and 15<=elapsed<360 and elapsed%15==0 and local.second<60:
            await self.send('summary:'+account['account_id']+':'+str(elapsed//15),summary_text(status,now),status,now,photo=True)
        if same_day and 915<=minute<975:
            await self.send('daily:'+account['account_id'],command_text('report',status,now),status,now,photo=True)

    async def monitor_loop(self):
        while True:
            try:await self.monitor_once()
            except asyncio.CancelledError:raise
            except Exception:self.error='Paper monitoring unavailable; no account control attempted.'
            await asyncio.sleep(15)

    def status(self):
        counts=None
        if self.config.paper_telegram_enabled and self.path.is_file():
            try:
                with closing(self.connect()) as db:counts=dict(db.execute('SELECT status,COUNT(*) FROM deliveries GROUP BY status').fetchall())
            except Exception:pass
        return {'enabled':self.config.paper_telegram_enabled,'configured':self.configured(),'running':bool(self.tasks) and all(not t.done() for t in self.tasks),'connected':self.connected,'ready':self.ready,'waiting_for_start':self.connected and not self.ready,'username':self.username,'error':self.error,'last_checked_at':self.last_check,'counts':counts,'read_only':True,'live_order_execution':False,'summary_minutes':15,'daily_report':'15:15–16:15 IST for the configured dated pilot; not exchange EOD','journal_scope':'Last 200 retained account events; startup baselines history. No complete notification guarantee.'}

    async def close(self):
        for t in self.tasks:t.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True);self.tasks=[]
        if self.http:await self.http.aclose()

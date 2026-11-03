"""Shared EOD context cache and at-most-once briefings in the existing news bot."""
import asyncio
from contextlib import closing, suppress
from datetime import date, datetime, timedelta
from html import escape, unescape
import json
import re
from pathlib import Path
import sqlite3

import httpx
from app.services.alert_audit import delivery_result
from app.services.market_data import IST, utcnow
from app.services.nse_mcp import NseMcp, SOURCE

POLICY = ('NSE end-of-day research context; not live quotes, news sentiment or an entry signal. '
          'Weekday morning 08:45-09:10 IST; closing 16:30-20:00 IST only after same-day data is published. '
          'Uses the existing news bot. No delivery retries or historical catch-up.')


def slot(now):
    local = now.astimezone(IST)
    minute = local.hour * 60 + local.minute
    if local.weekday() >= 5:
        return None
    if 525 <= minute < 550:
        return 'morning'
    if 990 <= minute < 1200:
        return 'closing'
    return None


def eligible(data, kind, now):
    try:
        current = now.astimezone(IST).date()
        effective = date.fromisoformat(data['as_of'])
        fetched = datetime.fromisoformat(data['fetched_at'])
        if fetched.tzinfo is None or fetched > now or fetched.astimezone(IST).date() != current:
            return False
        if kind == 'closing':
            return effective == current and now.astimezone(IST).hour >= 16
        return 0 < (current-effective).days <= 7
    except (TypeError, ValueError, KeyError):
        return False


def format_briefing(data, kind):
    e = lambda value: escape(str(value), quote=True)
    n = lambda value: 'Unavailable' if value is None else f'{value:,.2f}'
    pct = lambda value: 'Unavailable' if value is None else f'{value:+.2f}%'
    title = 'MORNING MARKET CONTEXT' if kind == 'morning' else 'CLOSING MARKET BRIEFING'
    lines = [f'<b>{title}</b>', 'NSE EOD session: ' + e(data['as_of']),
             'Retrieved: ' + e(datetime.fromisoformat(data['fetched_at']).astimezone(IST).strftime('%d %b %H:%M IST')),
             'Historical market state; separate from headline sentiment.', '']
    for key, label in [('stock_breadth', 'Stock participation'), ('index_breadth', 'Index participation')]:
        row = data.get(key) or {}
        count = lambda key: 'unknown' if row.get(key) is None else f'{row[key]:,.0f}'
        lines.append(f'<b>{label}:</b> {e(count("up"))} up / {e(count("down"))} down / {e(count("unchanged"))} unchanged. ' + e(row.get('reading') or 'Reading unavailable'))
    vix = data.get('vix') or {}
    lines += ['<b>India VIX:</b> ' + e(n(vix.get('level'))) + ' | day ' + e(pct(vix.get('change_1d_pct'))),
              'VIX describes volatility expectations, not market direction.', '']
    for index in data.get('indices', []):
        lines.append('<b>' + e(index['name']) + ':</b> close ' + e(n(index.get('close'))))
        for period in ('1D', '1W', '1M'):
            row = index.get('returns', {}).get(period)
            if row:
                lines.append(e(period + ': ' + pct(row['percent']) + (' | base ' + row['base_date'] if row.get('base_date') else '')))
    if not data.get('indices'):
        lines.append('NIFTY / BANKNIFTY performance unavailable.')
    for direction, label in [('gainers', 'Leading sectors / indices'), ('losers', 'Lagging sectors / indices')]:
        rows = data.get('movers', {}).get(direction) or []
        lines += ['', '<b>' + label + ':</b> ' + ('; '.join(e(r['name'] + ' ' + pct(r['percent'])) for r in rows) if rows else 'Unavailable')]
    if data.get('missing'):
        lines.append('Partial coverage: ' + e(', '.join(data['missing'])) + ' unavailable.')
    for warning in data.get('warnings', [])[:5]:
        lines.append('NSE note: ' + e(warning))
    lines += ['', 'Price returns exclude dividends. Different breadth universes can disagree.',
              'No SENSEX coverage in this NSE briefing. No CE/PE or order instruction.',
              '<a href="' + SOURCE + '">NSE data source and limitations</a>']
    footer, kept = lines[-4:], []
    for line in lines[:-4]:
        rendered = unescape(re.sub(r'<[^>]+>', '', '\n'.join(kept+[line]+footer)))
        if len(rendered.encode('utf-16-le')) // 2 <= 4000:
            kept.append(line)
    return {'text': '\n'.join(kept+footer), 'parse_mode': 'HTML', 'link_preview_options': {'is_disabled': True}}


class MarketContext:
    def __init__(self, config, client=None, provider=None):
        self.config = config
        self.enabled = bool(config.nse_context_enabled)
        self.path = Path(config.nse_context_db_path)
        self.client = client
        self.provider = provider
        self.task = None
        self.ready = False
        self.error = None
        self.data = None
        self.lock = asyncio.Lock()

    def connect(self):
        return closing(sqlite3.connect(self.path, timeout=5))

    @property
    def telegram_configured(self):
        c = self.config
        return bool(c.nse_briefings_enabled and c.news_telegram_enabled and c.news_telegram_bot_token
                    and c.news_telegram_chat_id
                    and c.news_telegram_bot_token.split(':')[0] != c.telegram_bot_token.split(':')[0])

    async def start(self):
        if not self.enabled:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.connect() as db, db:
                db.executescript('''
                    CREATE TABLE IF NOT EXISTS context_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS context_briefings(
                        id TEXT PRIMARY KEY,kind TEXT,as_of TEXT,status TEXT,started_at TEXT,finished_at TEXT,request TEXT,result TEXT);
                ''')
                row = db.execute("SELECT value FROM context_meta WHERE key='snapshot'").fetchone()
                self.data = json.loads(row[0]) if row else None
                prior = db.execute("SELECT value FROM context_meta WHERE key='error'").fetchone()
                self.error = json.loads(prior[0]) if prior else None
            self.client = self.client or httpx.AsyncClient(timeout=10, follow_redirects=False)
            self.provider = self.provider or NseMcp(self.client)
            self.ready = True
            self.task = asyncio.create_task(self.run())
        except Exception:
            self.error = 'Market-context storage unavailable; collection and briefings disabled.'

    def reserve_fetch(self, now):
        local = now.astimezone(IST)
        minute = local.hour*60+local.minute
        window = local.weekday() < 5 and (510 <= minute < 550 or 990 <= minute < 1230)
        if self.data and not window:
            return False
        if self.data and not self.data.get('missing') and not self.error:
            fetched = datetime.fromisoformat(self.data['fetched_at']).astimezone(IST)
            if fetched.date() == local.date():
                if minute < 550 and fetched.hour >= 8:
                    return False
                if minute >= 990 and self.data['as_of'] == local.date().isoformat():
                    return False
        with self.connect() as db, db:
            db.execute('BEGIN IMMEDIATE')
            values = dict(db.execute('SELECT key,value FROM context_meta'))
            if values.get('last_attempt') and (now-datetime.fromisoformat(values['last_attempt'])).total_seconds() < 900:
                return False
            if not window and values.get('initial_day') == local.date().isoformat():
                return False
            counter = 'attempts:' + local.date().isoformat()
            if int(values.get(counter, '0')) >= 24:
                return False
            for key, value in [('last_attempt', now.isoformat()), (counter, str(int(values.get(counter, '0'))+1)),
                               ('initial_day', local.date().isoformat())]:
                db.execute('INSERT OR REPLACE INTO context_meta VALUES(?,?)', (key, value))
            db.execute("DELETE FROM context_meta WHERE key LIKE 'attempts:%' AND key<?", ('attempts:'+(local.date()-timedelta(days=7)).isoformat(),))
        return True

    async def refresh(self, now):
        if not self.reserve_fetch(now):
            return
        try:
            data = await self.provider.fetch(now.astimezone(IST).date().isoformat(), now)
            effective = date.fromisoformat(data['as_of'])
            local = now.astimezone(IST)
            if not 0 <= (local.date()-effective).days <= 7 or effective == local.date() and local.hour*60+local.minute < 990:
                raise ValueError('EOD date not usable')
            if self.data and data['as_of'] < self.data['as_of']:
                raise ValueError('Regressing data date')
            self.data, self.error = data, None
        except Exception:
            self.error = 'NSE context refresh unavailable. Any displayed snapshot is cached EOD data.'
        with self.connect() as db, db:
            if self.data:
                db.execute('INSERT OR REPLACE INTO context_meta VALUES(?,?)', ('snapshot', json.dumps(self.data)))
            db.execute('INSERT OR REPLACE INTO context_meta VALUES(?,?)', ('error', json.dumps(self.error)))

    async def brief(self, now):
        kind = slot(now)
        if not self.telegram_configured or self.error or not kind or not self.data or not eligible(self.data, kind, now):
            return
        # Morning slots are per calendar date; closing slots per effective session.
        identity = kind + ':' + now.astimezone(IST).date().isoformat()
        payload = format_briefing(self.data, kind)
        with self.connect() as db, db:
            cursor = db.execute('INSERT OR IGNORE INTO context_briefings VALUES(?,?,?,?,?,?,?,?)',
                (identity, kind, self.data['as_of'], 'attempt_started', now.isoformat(), None, json.dumps(payload), None))
            if cursor.rowcount != 1:
                return
        try:
            response = await self.client.post('https://api.telegram.org/bot'+self.config.news_telegram_bot_token+'/sendMessage',
                json={'chat_id': self.config.news_telegram_chat_id, **payload}, timeout=15)
            result = delivery_result(response)
        except Exception:
            result = {'status': 'transport_outcome_unknown'}
        with self.connect() as db, db:
            db.execute('UPDATE context_briefings SET status=?,finished_at=?,result=? WHERE id=?',
                (result['status'], utcnow().isoformat(), json.dumps(result), identity))

    async def tick(self, now=None):
        if not self.ready:
            return
        async with self.lock:
            live_clock = now is None
            now = now or utcnow()
            await self.refresh(now)
            await self.brief(utcnow() if live_clock else now)

    async def run(self):
        while True:
            try:
                await self.tick()
            except Exception:
                self.error = 'Market-context worker unavailable; no briefing sent on this cycle.'
            await asyncio.sleep(60)

    def status(self, now=None):
        now = now or utcnow()
        result = {'enabled': self.enabled, 'running': bool(self.task and not self.task.done()),
                  'briefings_enabled': self.telegram_configured, 'policy': POLICY, 'error': self.error,
                  'status': 'disabled' if not self.enabled else 'unavailable', 'data': self.data,
                  'source_url': SOURCE, 'deliveries': []}
        if self.data:
            age = (now.astimezone(IST).date()-date.fromisoformat(self.data['as_of'])).days
            result['status'] = 'eod' if 0 <= age <= 7 and not self.error else 'cached_unavailable'
        if self.ready:
            try:
                with self.connect() as db:
                    result['deliveries'] = [dict(id=r[0], kind=r[1], as_of=r[2], status=r[3], started_at=r[4], finished_at=r[5])
                        for r in db.execute('SELECT id,kind,as_of,status,started_at,finished_at FROM context_briefings ORDER BY started_at DESC LIMIT 10')]
            except Exception:
                result['error'] = 'Market-context delivery audit unavailable.'
        return result

    async def close(self):
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
        if self.client:
            await self.client.aclose()

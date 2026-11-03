"""Independent, durable RSS news delivery. No trade recommendations or retries."""
import asyncio
from contextlib import suppress, contextmanager
from datetime import timedelta
import time
import hashlib
from html import escape, unescape
import json
from pathlib import Path
import re
import sqlite3
import httpx
from urllib.parse import urlsplit
from app.services.market_data import utcnow, IST
from app.services.news import parsedate_to_datetime_iso, polling_seconds
from app.services.news_reaction import reaction, reaction_lines
from app.services.alert_audit import delivery_result

from app.services.news_relevance import VERSION, market_relevance, same_story
from app.services.news_assessment import assess_news
from app.services.news_description import describe_news
from app.services.news_text import publisher_summary

FORMAT_VERSION = 'news-telegram-v2'



def interpretation(row):
    symbols = row.get("symbols", [])
    return {
        "sentiment": row.get("bias", "Mixed / unclear"),
        "impact": row.get("reason", "Market direction cannot be inferred from this headline."),
        "affected": ", ".join(symbols) if symbols else " / ".join(row.get("topics", ["Market context"])),
        "stock_direction": "Uncertain: a company mention does not establish its share-price direction." if symbols else "No supported stock mapping in this headline.",
        "horizon": "Timing and duration unknown; compare the next trading session if markets are closed.",
        "rule_version": VERSION,
        **describe_news(row, row.get('relevance') or market_relevance(row)),
    }


def format_news(row, followup=False):
    relevance = market_relevance(row)
    assessment = assess_news(dict(row, relevance=relevance), utcnow())
    description = describe_news(row, relevance)
    parts = urlsplit(row['url'])
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
        raise ValueError('Invalid original source link')
    e = lambda text: escape(str(text), quote=True)
    stamp = lambda value: parsedate_to_datetime_iso(value).astimezone(IST).strftime("%d %b %H:%M IST")
    published = stamp(row['published_at']) if row.get('publication_precision') != 'date_only' else parsedate_to_datetime_iso(row['published_at']).astimezone(IST).strftime('%d %b (time unavailable)')
    lines = ["\U0001f7e0 <b>" + ("NEWS: MARKET FOLLOW-UP" if followup else "IMPORTANT MARKET NEWS") + "</b>",
             e(relevance.get('category', 'Market context')) + " | " + e(relevance.get('stage', 'Headline report')),
             "", "<b>What happened</b>", e(row['title'][:500])]
    label = 'Open original NSE filing / circular' if row['source'].startswith('NSE ') else 'Read original webpage'
    footer = ["", e(row['source'][:120] + (' / ' + row['publisher'][:120] if row.get('publisher') else '')) + " | published " + e(published)]
    if row.get('first_seen'):
        footer.append('First seen: ' + e(stamp(row['first_seen'])))
    if row.get('discovery_delay_seconds') is not None:
        footer.append('Publication to discovery: ' + str(round(row['discovery_delay_seconds']/60, 1)) + ' min. Publication time is not the speech time.')
    else:
        footer.append('Exact publication delay unavailable.')
    footer.append('<a href="' + e(row['url']) + '">' + label + '</a>')
    summary = publisher_summary(row.get('summary'))
    blocks = [
        ['<b>Sentiment / expected index context</b>',
         ' / '.join(e(i['symbol'] + ': ' + i['direction']) for i in assessment['indices']),
         '<b>Direction confidence:</b> ' + e(assessment['direction_confidence']),
         e(publisher_summary(row.get('reason'), 260)) if assessment['status']=='current' else 'Current directional context withheld: precise fresh publication timing is unavailable.'],
        ['<b>Publisher description</b>', e(summary) if summary and summary.casefold() not in row['title'].casefold() else
         'No additional publisher description is available beyond the headline. Open the original source for the full details.'],
        ['<b>Why it matters</b>', e(relevance['reason']),
         e(relevance.get('explanation', 'Reported headline; check the original terms and effective date.')),
         e(description['transmission']), '<b>Potential exposure:</b> ' + e(relevance.get('affected') or interpretation(row)['affected'])],
        ['<b>Attention:</b> ' + e(assessment['urgency']) + (' ' + str(assessment['urgency_score']) + '/100' if assessment['urgency_score'] is not None else ' (no fresh numeric score)'),
         '<b>Source confidence:</b> ' + e(assessment['source_confidence']),
         'Attention is rule-based priority, not a probability or expected return.'],
        ['<b>What to check next</b>', e(description['watch_next'])],
        ['<b>Market reaction around discovery</b>', *[e(line) for line in reaction_lines(row.get('reaction'))],
         'These moves do not prove the headline caused them.'],
        ['Uncertain: a company mention does not establish its share-price direction. News context only; not a CE/PE buy signal.']]

    def visible_units(candidate):
        # Telegram counts text after entity parsing. Never truncate an HTML tag.
        visible = unescape(re.sub(r'<[^>]+>', '', '\n'.join(candidate)))
        return len(visible.encode('utf-16-le')) // 2

    for block in blocks:
        if visible_units(lines + [''] + block + footer) <= 4000:
            lines += [''] + block
    return {"text": "\n".join(lines + footer), "parse_mode": "HTML", "link_preview_options": {"is_disabled": True},
            "reply_markup": {"inline_keyboard": [[{"text": label, "url": row["url"]}]]}}


class NewsMonitor:
    def __init__(self, news, config, client=None, bars=None):
        self.news, self.config = news, config
        self.bars = bars or (lambda: {})
        self.path = Path(config.news_notification_db_path)
        self.client = client
        self.task = None
        self.error = None
        self.checked_at = None
        self.ready = False
        self.enabled = bool(config.news_telegram_enabled)
        self.configured = bool(config.news_telegram_bot_token and config.news_telegram_chat_id
                               and config.news_telegram_bot_token.split(":")[0] != config.telegram_bot_token.split(":")[0])

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    async def start(self):
        if not self.enabled:
            return
        if not self.configured:
            self.error = "Separate news bot token and chat ID required."
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS news_sources (source TEXT PRIMARY KEY, initialized_at TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS news_events (id TEXT PRIMARY KEY, title_key TEXT, first_seen TEXT, published_at TEXT, status TEXT, payload TEXT, request TEXT, started_at TEXT, finished_at TEXT, result TEXT)")
            db.execute("CREATE INDEX IF NOT EXISTS news_title ON news_events(title_key)")
            db.execute("CREATE INDEX IF NOT EXISTS news_seen ON news_events(first_seen)")
            db.execute("CREATE TABLE IF NOT EXISTS news_followups (event_id TEXT PRIMARY KEY, status TEXT, request TEXT, started_at TEXT, finished_at TEXT, result TEXT)")
        self.ready = True
        self.client = self.client or httpx.AsyncClient(timeout=15)
        self.task = asyncio.create_task(self.run())

    def ingest(self, batch, now):
        stamp = now.isoformat()
        healthy = {s["name"] for s in batch.get("sources", []) if s.get("status") == "ok"}
        with self.connect() as db:
            initialized = {r[0] for r in db.execute("SELECT source FROM news_sources")}
            recent = [(event_id, json.loads(payload)) for event_id, payload in db.execute(
                "SELECT id,payload FROM news_events WHERE first_seen>=? AND status IN ('queued','attempt_started','api_accepted','transport_outcome_unknown')",
                ((now-timedelta(hours=1)).isoformat(),))]
            for row in sorted(batch.get("monitor_items", batch.get("items", [])), key=lambda r: r["published_at"]):
                if row.get("feed_stale") or row["source"] not in healthy:
                    continue
                published = parsedate_to_datetime_iso(row['published_at'])
                date_only = row.get('publication_precision') == 'date_only'
                age = (now - published).total_seconds()
                if date_only and published.astimezone(IST).date() == now.astimezone(IST).date():
                    age = 0
                if age < 0:
                    continue  # Reconsider future-dated publication on a later poll.
                key = hashlib.sha256(re.sub(r"\W+", "", row["title"].casefold()).encode()).hexdigest()
                duplicate = db.execute("SELECT 1 FROM news_events WHERE title_key=?", (key,)).fetchone()
                state = "baseline" if row["source"] not in initialized else "expired" if age > 3600 else "duplicate" if duplicate else "queued"
                relevance = market_relevance(row)
                if state == 'queued' and not relevance['eligible']:
                    state = 'filtered_low_impact'
                related = next((event_id for event_id, previous in recent if same_story(row, previous)), None) if state == 'queued' else None
                if related:
                    state = 'related_duplicate'
                payload = dict(row, interpretation=interpretation(row), relevance=relevance, first_seen=stamp,
                               assessment=assess_news(dict(row, relevance=relevance), now),
                               discovery_delay_seconds=None if date_only else round(age), related_to=related)
                if state == 'queued':
                    payload['reaction'] = reaction(now, now, self.bars())
                    recent.append((row['id'], payload))
                db.execute("INSERT OR IGNORE INTO news_events(id,title_key,first_seen,published_at,status,payload) VALUES(?,?,?,?,?,?)",
                           (row["id"], key, stamp, row["published_at"], state, json.dumps(payload, ensure_ascii=False)))
            for source in healthy:
                db.execute("INSERT OR IGNORE INTO news_sources VALUES(?,?)", (source, stamp))

    async def deliver_one(self):
        now = utcnow()
        with self.connect() as db:
            rows = db.execute("SELECT id,published_at,payload FROM news_events WHERE status='queued' ORDER BY published_at LIMIT 1").fetchall()
            if not rows:
                return False
            event_id, published, payload = rows[0]
            row = json.loads(payload)
            age_basis = row.get('first_seen', published) if row.get('publication_precision') == 'date_only' else published
            if (now - parsedate_to_datetime_iso(age_basis)).total_seconds() > 3600:
                db.execute("UPDATE news_events SET status='expired' WHERE id=?", (event_id,))
                return True
            # Recheck pre-upgrade queue entries before any network send.
            row['relevance'] = market_relevance(row)
            row['assessment'] = assess_news(row, now)
            row['interpretation'] = interpretation(row)
            if not row['relevance']['eligible']:
                db.execute("UPDATE news_events SET status='filtered_low_impact',payload=? WHERE id=?",
                           (json.dumps(row, ensure_ascii=False), event_id))
                return True
            if row.get('first_seen'):
                row['reaction'] = reaction(parsedate_to_datetime_iso(row['first_seen']), now, self.bars())
            db.execute('UPDATE news_events SET payload=? WHERE id=?', (json.dumps(row, ensure_ascii=False), event_id))
            request = format_news(row)
            # Commit before HTTP: interrupted/ambiguous attempts are never replayed.
            db.execute("UPDATE news_events SET status='attempt_started',started_at=?,request=? WHERE id=?",
                       (now.isoformat(), json.dumps(request, ensure_ascii=False), event_id))
        try:
            response = await self.client.post("https://api.telegram.org/bot" + self.config.news_telegram_bot_token + "/sendMessage",
                                              json=dict(request, chat_id=self.config.news_telegram_chat_id))
            result = delivery_result(response)
        except Exception:
            result = {"status": "transport_outcome_unknown"}
        finished = utcnow().isoformat()
        with self.connect() as db:
            db.execute("UPDATE news_events SET status=?,finished_at=?,result=? WHERE id=?",
                       (result["status"], finished, json.dumps(result), event_id))
        self.error = None if result["status"] == "api_accepted" else "News delivery not confirmed; see delivery history. No automatic retry."
        return True

    async def update_reactions(self):
        """Reuse existing market candles; never wait on a broker call to send news."""
        now = utcnow()
        with self.connect() as db:
            rows = db.execute("SELECT id,first_seen,payload FROM news_events WHERE status='api_accepted' AND first_seen>=? ORDER BY first_seen DESC LIMIT 30",
                              ((now-timedelta(minutes=25)).isoformat(),)).fetchall()
        for event_id, seen, payload in rows:
            row = json.loads(payload)
            anchor = parsedate_to_datetime_iso(seen)
            row['reaction'] = reaction(anchor, now, self.bars())
            with self.connect() as db:
                db.execute('UPDATE news_events SET payload=? WHERE id=?', (json.dumps(row, ensure_ascii=False), event_id))
                if db.execute('SELECT 1 FROM news_followups WHERE event_id=?', (event_id,)).fetchone():
                    continue
                age = (now-anchor).total_seconds()
                if age < 15*60:
                    continue
                measured = any(w['minutes']==15 and w['status']=='measured' for i in row['reaction']['indices'] for w in i['windows'])
                if not measured:
                    if age >= 20*60:
                        db.execute('INSERT OR IGNORE INTO news_followups(event_id,status) VALUES(?,?)', (event_id,'unavailable'))
                    continue
                request = format_news(row, followup=True)
                # Durable attempt before HTTP; a restart never repeats a follow-up.
                db.execute('INSERT INTO news_followups(event_id,status,started_at,request) VALUES(?,?,?,?)',
                           (event_id,'attempt_started',now.isoformat(),json.dumps(request,ensure_ascii=False)))
            try:
                response = await self.client.post('https://api.telegram.org/bot'+self.config.news_telegram_bot_token+'/sendMessage',
                                                 json=dict(request,chat_id=self.config.news_telegram_chat_id))
                result = delivery_result(response)
            except Exception:
                result = {'status':'transport_outcome_unknown'}
            with self.connect() as db:
                db.execute('UPDATE news_followups SET status=?,finished_at=?,result=? WHERE event_id=?',
                           (result['status'],utcnow().isoformat(),json.dumps(result),event_id))
            if result['status'] != 'api_accepted':
                self.error = 'News follow-up delivery not confirmed; no automatic retry.'
            await asyncio.sleep(1.1)

    async def run(self):
        while True:
            started = time.monotonic()
            try:
                batch = await self.news.get()
                self.ingest(batch, utcnow())
                self.checked_at = utcnow().isoformat()
                # Bounded sends; durable overflow remains queued, with an explicit expiry.
                for _ in range(10):
                    if not await self.deliver_one():
                        break
                    await asyncio.sleep(1.1)
                await self.update_reactions()
            except asyncio.CancelledError:
                raise
            except Exception:
                self.error = "News polling or audit storage unavailable; delivery paused for this cycle."
            await asyncio.sleep(max(1, polling_seconds()- (time.monotonic()-started)))

    def status(self):
        result = {"enabled": self.enabled, "configured": self.configured, "running": bool(self.task and not self.task.done()),
                  "format_version": FORMAT_VERSION,
                  "checked_at": self.checked_at, "error": self.error, "counts": {}, "items": [],
                  "poll_seconds": polling_seconds(), "policy": "Policy comments are distinct from decisions. One related story per hour unless the claim, figures or stage changes. One 15-minute reaction follow-up when recorded data is available. Market-relevant catalysts only: English/Hindi headline rules for policy, economic data, energy, geopolitical disruption and major company developments. Tips and unsupported headlines stay in the dashboard. Relevance is not proof of price impact; some important news may be missed. First fetch is a baseline; maximum age 60 minutes; poll target 30 seconds during weekday 08:30-16:00 IST, 60 seconds otherwise; publisher delays apply; no automatic retry."}
        if self.ready:
            try:
                with self.connect() as db:
                    result["counts"] = dict(db.execute("SELECT status,count(*) FROM news_events GROUP BY status"))
                    result['followup_counts'] = dict(db.execute('SELECT status,count(*) FROM news_followups GROUP BY status'))
                    result['catalysts'] = []
                    for event_id, status, payload in db.execute("SELECT id,status,payload FROM news_events WHERE first_seen>=? AND status IN ('queued','api_accepted','attempt_started','transport_outcome_unknown') ORDER BY first_seen DESC LIMIT 10", ((utcnow()-timedelta(hours=24)).isoformat(),)):
                        row = json.loads(payload)
                        result['catalysts'].append(dict(id=event_id,status=status, **{key:row.get(key) for key in
                            ('title','url','source','published_at','publication_precision','first_seen','discovery_delay_seconds','relevance','assessment','reaction')}))
                    result["items"] = [dict(id=r[0], first_seen=r[1], status=r[2], started_at=r[3], finished_at=r[4],
                                             headline=json.loads(r[5])["title"], relevance=json.loads(r[5]).get("relevance"), reaction=json.loads(r[5]).get("reaction"), discovery_delay_seconds=json.loads(r[5]).get("discovery_delay_seconds"), related_to=json.loads(r[5]).get("related_to"), delivery=json.loads(r[6]) if r[6] else None)
                                       for r in db.execute("SELECT id,first_seen,status,started_at,finished_at,payload,result FROM news_events ORDER BY first_seen DESC LIMIT 20")]
            except Exception:
                result["error"] = "News audit storage unavailable."
        return result

    async def close(self):
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
        if self.client:
            await self.client.aclose()

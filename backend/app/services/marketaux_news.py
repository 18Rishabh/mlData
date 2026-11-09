"""Optional free-tier supplement with durable attempt accounting and no retries."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import sqlite3
from contextlib import closing
from app.services.news_text import publisher_summary


class MarketauxNews:
    INTERVAL_SECONDS = 1000
    DAILY_LIMIT = 90  # Reserve ten of the free plan's 100 requests.

    def __init__(self, key='', db_path=''):
        self.key = key
        self.db_path = db_path
        self.saved = []
        self.last_success = None
        self.next_attempt = None
        self.state = 'disabled'
        self.used = 0
        self.last_result_ok = False

    def reserve(self, now):
        """Commit before HTTP; restart, timeout and parallel calls still count."""
        if not self.db_path:
            raise ValueError('Persistent quota store required')
        path = Path(self.db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        day = now.astimezone(timezone.utc).date().isoformat()
        with closing(sqlite3.connect(path, timeout=2)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS marketaux_budget(day TEXT PRIMARY KEY, attempts INTEGER NOT NULL, last_attempt TEXT NOT NULL)')
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT attempts,last_attempt FROM marketaux_budget WHERE day=?', (day,)).fetchone()
            self.used = row[0] if row else 0
            latest = db.execute('SELECT last_attempt FROM marketaux_budget ORDER BY last_attempt DESC LIMIT 1').fetchone()
            if latest and (now - datetime.fromisoformat(latest[0])).total_seconds() < self.INTERVAL_SECONDS:
                self.state = 'quota_wait'
                return False
            if self.used >= self.DAILY_LIMIT:
                self.state = 'daily_limit'
                return False
            self.used += 1
            db.execute('INSERT INTO marketaux_budget VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET attempts=excluded.attempts,last_attempt=excluded.last_attempt',
                       (day, self.used, now.isoformat()))
            db.execute('DELETE FROM marketaux_budget WHERE day<?', ((now-timedelta(days=7)).date().isoformat(),))
        return True

    async def fetch(self, client, now):
        if not self.key:
            return [], self.status(now)
        if self.next_attempt and now < self.next_attempt:
            return self.rows(now), self.status(now)
        try:
            self.next_attempt = now + timedelta(seconds=self.INTERVAL_SECONDS)
            if not self.reserve(now):
                return self.rows(now), self.status(now)
            params = {'api_token': self.key, 'language': 'en', 'limit': 3, 'sort': 'published_at',
                      'published_after': (now-timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%S'),
                      'search': 'India | RBI | SEBI | "finance minister" | crude | OPEC | "bond yields" | "dollar index" | geopolitics | shipping | Nvidia | Nasdaq'}
            # Keys only travel to the fixed API host. Never expose request URLs/errors.
            async with client.stream('GET', 'https://api.marketaux.com/v1/news/all', params=params, timeout=8) as response:
                response.raise_for_status()
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > 250_000:
                        raise ValueError('Response too large')
            import json
            payload = json.loads(data)
            if not isinstance(payload.get('data'), list):
                raise ValueError('Invalid provider response')
            rows = []
            for item in payload['data'][:3]:
                if not isinstance(item, dict):
                    continue
                title = ' '.join(str(item.get('title') or '').split())[:500]
                parts = urlsplit(str(item.get('url') or ''))
                # Links are displayed only; the backend never fetches provider article URLs.
                if not title or parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
                    continue
                try:
                    published = datetime.fromisoformat(str(item.get('published_at', '')).replace('Z', '+00:00'))
                except (ValueError, TypeError):
                    continue
                if published.tzinfo is None or not 0 <= (now-published).total_seconds() <= 3600:
                    continue
                # Retain common article identifiers, not tracking/auth parameters.
                query = urlencode([(k, v) for k, v in parse_qsl(parts.query)
                                   if k.casefold() in ('id', 'articleid', 'article_id', 'prid', 'storyid', 'story_id', 'p')])
                rows.append({'title': title, 'url': urlunsplit((parts.scheme, parts.netloc, parts.path, query, '')),
                             'summary': publisher_summary(item.get('description')),
                             'published_at': published.astimezone(timezone.utc).isoformat(),
                             'publisher': str(item.get('source') or parts.hostname)[:120]})
            self.saved, self.last_success, self.state = rows, now, 'ok'
            self.last_result_ok = True
        except Exception:
            self.state = 'unavailable'
            self.last_result_ok = False
        return self.rows(now), self.status(now)

    def rows(self, now):
        if not self.last_success or (now-self.last_success).total_seconds() > 3600:
            return []
        return [dict(row, feed_stale=not self.last_result_ok or self.state not in ('ok', 'quota_wait')) for row in self.saved]

    def status(self, now):
        return {'name': 'Marketaux Free', 'status': 'ok' if self.last_result_ok and self.state in ('ok', 'quota_wait') and self.last_success else self.state,
                'last_success_at': self.last_success.isoformat() if self.last_success else None,
                'item_count': len(self.rows(now)), 'coverage_status': 'limited',
                'coverage': 'Supplement only: three articles per response; missing stories are possible.',
                'request_limit': self.DAILY_LIMIT, 'requests_used': self.used,
                'next_attempt_at': self.next_attempt.isoformat() if self.next_attempt else None,
                'note': 'Disabled until a free API key and persistent quota store are configured.' if not self.key else
                        'At most 90 attempts per UTC day and one per 1,000 seconds across restarts. No paid endpoints or automatic retries.'}

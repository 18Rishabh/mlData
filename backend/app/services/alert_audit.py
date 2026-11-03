"""Durable evidence for alert review. No credentials or raw Telegram responses."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import isfinite
from pathlib import Path

from app.services.market_data import IST


def rule_version():
    root=Path(__file__).parent
    names=('notifications.py','alert_audit.py','alert_performance.py','telegram_format.py','telegram_index.py','telegram_index_tables.py',
           'indicator_signals.py','pattern_watch.py','candle_patterns.py','market_view.py',
           'setup_watch.py','structure_engine.py','indicators.py','technical_context.py','crossover_context.py',
           'option_watch.py','option_observations.py','analysis_engine.py','level_watch.py','buying_watch.py','greek_review.py')
    manifest={n:sha256((root/n).read_bytes()).hexdigest() for n in names}
    return sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest(),manifest


def initialize(db,version,manifest,now):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS alert_rule_versions(version TEXT PRIMARY KEY, recorded TEXT, manifest TEXT);
    CREATE TABLE IF NOT EXISTS alert_archive(id TEXT PRIMARY KEY, created REAL, decision TEXT, version TEXT, payload TEXT);
    CREATE INDEX IF NOT EXISTS alert_archive_created ON alert_archive(created);
    CREATE TABLE IF NOT EXISTS alert_deliveries(id INTEGER PRIMARY KEY, event_id TEXT, started TEXT, finished TEXT, status TEXT, payload TEXT);
    CREATE INDEX IF NOT EXISTS delivery_event ON alert_deliveries(event_id,id);
    CREATE TABLE IF NOT EXISTS alert_candles(provider TEXT, symbol TEXT, time INTEGER, first_seen TEXT, payload TEXT, PRIMARY KEY(provider,symbol,time));
    CREATE TABLE IF NOT EXISTS alert_monitor_minutes(provider TEXT, symbol TEXT, minute INTEGER, status TEXT, PRIMARY KEY(provider,symbol,minute));
    ''')
    db.execute('INSERT OR IGNORE INTO alert_rule_versions VALUES(?,?,?)',(version,now.isoformat(),json.dumps(manifest)))
    # Preserve legacy payloads without inventing message text, send time or rule version.
    db.execute("INSERT OR IGNORE INTO alert_archive SELECT id,created,'legacy_unknown','unknown',payload FROM notifications")


def archive(db,event,created,decision,version):
    db.execute('INSERT OR IGNORE INTO alert_archive VALUES(?,?,?,?,?)',
               (event['id'],created,decision,version,json.dumps(event)))


def delivery_start(path,event_id,payload,now):
    # Persist before network I/O. A crash leaves an explicit uncertain attempt.
    with closing(sqlite3.connect(path,timeout=5)) as db,db:
        cursor=db.execute('INSERT INTO alert_deliveries(event_id,started,status,payload) VALUES(?,?,?,?)',
            (event_id,now.isoformat(),'attempt_started',json.dumps({'request':payload})))
        return cursor.lastrowid


def delivery_finish(path,attempt,event,details,now):
    with closing(sqlite3.connect(path,timeout=5)) as db,db:
        prior=json.loads(db.execute('SELECT payload FROM alert_deliveries WHERE id=?',(attempt,)).fetchone()[0])
        prior.update(details)
        db.execute('UPDATE alert_deliveries SET finished=?,status=?,payload=? WHERE id=?',
                   (now.isoformat(),details['status'],json.dumps(prior),attempt))
        if details['status']=='api_accepted':
            event['delivery']='telegram_sent'
            event['delivery_evidence']={k:v for k,v in details.items() if k!='status'}
            event['delivery_evidence']['api_acknowledged_at']=now.isoformat()
            db.execute('UPDATE notifications SET payload=? WHERE id=?',(json.dumps(event),event['id']))
            db.execute('UPDATE alert_archive SET payload=? WHERE id=?',(json.dumps(event),event['id']))


def delivery_skip(path,event,reason,now):
    with closing(sqlite3.connect(path,timeout=5)) as db,db:
        db.execute('INSERT INTO alert_deliveries(event_id,started,finished,status,payload) VALUES(?,?,?,?,?)',
                   (event['id'],now.isoformat(),now.isoformat(),reason,'{}'))


def record_market(path,snapshot,now):
    if snapshot.provider=='mock':return
    symbol=snapshot.market.symbol
    usable=snapshot.quality.usable_for_analysis
    with closing(sqlite3.connect(path,timeout=5)) as db,db:
        db.execute('INSERT OR REPLACE INTO alert_monitor_minutes VALUES(?,?,?,?)',
                   (snapshot.provider,symbol,int(now.timestamp())//60*60,'usable' if usable else 'unusable'))
        if not usable or not snapshot.research:return
        for b in snapshot.research.chart_bars.get('1',[]):
            prices=(b.open,b.high,b.low,b.close)
            if (b.time.tzinfo is None or b.time.second or b.time.microsecond or
                b.time+timedelta(minutes=1)>now or
                not all(isfinite(v) and v>0 for v in prices) or
                not b.low<=min(b.open,b.close)<=max(b.open,b.close)<=b.high):continue
            # First observed closed OHLC is immutable; subsequent broker revisions don't repaint outcomes.
            db.execute('INSERT OR IGNORE INTO alert_candles VALUES(?,?,?,?,?)',
                       (snapshot.provider,symbol,int(b.time.timestamp()),now.isoformat(),b.model_dump_json()))


def record_failure(path,provider,symbol,now):
    with closing(sqlite3.connect(path,timeout=5)) as db,db:
        db.execute('INSERT OR REPLACE INTO alert_monitor_minutes VALUES(?,?,?,?)',
                   (provider,symbol,int(now.timestamp())//60*60,'fetch_failed'))


def delivery_result(response):
    """Whitelist API metadata. Never retain chat/user objects, error text or request URLs."""
    result={'http_status':response.status_code,'status':'api_rejected'}
    try:body=response.json()
    except Exception:return {**result,'status':'response_unverified'}
    if response.status_code==200 and body.get('ok') is True:
        result['status']='api_accepted'
        message=body.get('result') or {}
        if type(message.get('message_id')) is int:result['telegram_message_id']=message['message_id']
        stamp=message.get('date')
        if type(stamp) is int and stamp>0:
            try:result['telegram_sent_at']=datetime.fromtimestamp(stamp,timezone.utc).isoformat()
            except (ValueError,OverflowError,OSError):pass
    elif type(body.get('error_code')) is int:result['api_error_code']=body['error_code']
    return result

"""Load a saved Dhan detailed master without backdating present-day metadata."""
import csv
import io
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from contracts import Contract
from fills import number


def resolve(path, *, captured_at, valid_until, event_at, exchange, security_id,
            symbol, expiry, strike, side, tick_divisor):
    with open(path,encoding='utf-8-sig',newline='') as handle:
        return resolve_rows(csv.DictReader(handle),captured_at=captured_at,valid_until=valid_until,
            event_at=event_at,exchange=exchange,security_id=security_id,symbol=symbol,
            expiry=expiry,strike=strike,side=side,tick_divisor=tick_divisor)


def resolve_archived(database, master_id, **criteria):
    """Hash-checked saved master; capture time comes from archive, never caller."""
    uri=Path(database).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        row=db.execute('SELECT captured_at,sha256,csv FROM masters WHERE id=?',(master_id,)).fetchone()
    if not row or hashlib.sha256(row[2]).hexdigest()!=row[1]:
        raise ValueError('Archived metadata missing or modified')
    return resolve_rows(csv.DictReader(io.StringIO(row[2].decode('utf-8-sig'))),
                        captured_at=datetime.fromisoformat(row[0]),**criteria)


def resolve_rows(rows, *, captured_at, valid_until, event_at, exchange, security_id,
                 symbol, expiry, strike, side, tick_divisor):
    for stamp in (captured_at,valid_until,event_at):
        if not isinstance(stamp,datetime) or stamp.utcoffset() is None:
            raise ValueError('Aware metadata times required')
    if not captured_at <= event_at < valid_until:
        raise ValueError('No point-in-time metadata coverage; do not backdate current master')
    if exchange != {'NIFTY':'NSE','BANKNIFTY':'NSE','SENSEX':'BSE'}.get(symbol):
        raise ValueError('Exchange mismatch')
    divisor=number(tick_divisor)
    if divisor<=0:raise ValueError('Explicit positive source tick-unit divisor required')
    matches=[r for r in rows if r.get('EXCH_ID')==exchange and r.get('SECURITY_ID')==security_id]
    if len(matches)!=1:raise ValueError('Missing or duplicate contract identity')
    row=matches[0]
    if any(row.get(k)!=v for k,v in [('SEGMENT','D'),('INSTRUMENT','OPTIDX'),('UNDERLYING_SYMBOL',symbol),('SM_EXPIRY_DATE',expiry),('OPTION_TYPE',side)]):
        raise ValueError('Contract attributes mismatch')
    if number(row['STRIKE_PRICE'])!=number(strike) or number(strike)<=0:
        raise ValueError('Strike mismatch')
    lot=number(row['LOT_SIZE']);tick=number(row['TICK_SIZE'])/divisor
    if lot<=0 or lot!=lot.to_integral_value() or tick<=0:
        raise ValueError('Invalid lot/tick metadata')
    return Contract(security_id,symbol,expiry,side,int(lot),str(tick),captured_at,valid_until)

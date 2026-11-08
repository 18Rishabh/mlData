"""Export one IST day of recorded chain snapshots to partitioned Parquet (Phase 0 storage target).

Reads the SQLite recorder database read-only and writes:
    <out_dir>/underlying=<SYMBOL>/date=<YYYY-MM-DD>/part-0.parquet

One row per option leg per snapshot. Missing bid, ask, OI or IV stays null: nothing is filled
with zero. The original database is never modified. The export is a copy for analysis and
backtests; the SQLite store remains the source of record.
"""
import json
import sqlite3
import zlib
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

IST = timezone(timedelta(hours=5, minutes=30))
IST_DAY_SQL = "date(received_at,'+5 hours','+30 minutes')"
FIELDS = ("ce_bid", "ce_ask", "ce_oi", "ce_iv", "pe_bid", "pe_ask", "pe_oi", "pe_iv")
SCHEMA = pa.schema([
    ("received_at", pa.string()), ("symbol", pa.string()), ("expiry", pa.string()),
    ("spot", pa.float64()), ("strike", pa.float64()),
    ("ce_bid", pa.float64()), ("ce_ask", pa.float64()), ("ce_oi", pa.int64()), ("ce_iv", pa.float64()),
    ("pe_bid", pa.float64()), ("pe_ask", pa.float64()), ("pe_oi", pa.int64()), ("pe_iv", pa.float64()),
])


def _clean_number(value, as_int=False):
    if type(value) not in (int, float) or value != value:
        return None
    if as_int:
        return int(value) if float(value).is_integer() and value >= 0 else None
    return float(value)


def _flatten(payload, received_at):
    rows = []
    spot = _clean_number(payload.get("spot"))
    for row in payload.get("rows") or []:
        rec = {"received_at": received_at, "symbol": payload.get("symbol"), "expiry": payload.get("expiry"),
               "spot": spot, "strike": _clean_number(row.get("strike"))}
        for field in FIELDS:
            rec[field] = _clean_number(row.get(field), as_int=field.endswith("_oi"))
        if rec["strike"] is not None:
            rows.append(rec)
    return rows


def export_day(db_path, out_dir, day_ist, symbols=None):
    """Export one IST day. Returns a summary dict, or None for invalid input or a missing database."""
    try:
        datetime.fromisoformat(day_ist)
    except (TypeError, ValueError):
        return None
    path = Path(db_path)
    if not path.exists():
        return None
    uri = f"file:{path.as_posix()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
        query = f"SELECT symbol, received_at, payload FROM chain_snapshots WHERE {IST_DAY_SQL} = ?"
        params = [day_ist]
        if symbols:
            query += " AND symbol IN (%s)" % ",".join("?" * len(symbols))
            params += list(symbols)
        query += " ORDER BY symbol, received_at"
        found = db.execute(query, params).fetchall()
    by_symbol = {}
    snapshots = skipped = 0
    for symbol, received_at, blob in found:
        try:
            payload = json.loads(zlib.decompress(blob))
        except (zlib.error, ValueError, TypeError):
            skipped += 1
            continue
        if payload.get("symbol") is None:
            payload["symbol"] = symbol
        snapshots += 1
        by_symbol.setdefault(symbol, []).extend(_flatten(payload, received_at))
    files = []
    for symbol, records in sorted(by_symbol.items()):
        if not records:
            continue
        table = pa.Table.from_pylist(records, schema=SCHEMA)
        target = Path(out_dir) / f"underlying={symbol}" / f"date={day_ist}"
        target.mkdir(parents=True, exist_ok=True)
        file_path = target / "part-0.parquet"
        pq.write_table(table, file_path, compression="zstd")
        files.append({"symbol": symbol, "rows": table.num_rows, "path": file_path.as_posix()})
    return {"day": day_ist, "snapshots": snapshots, "skipped_payloads": skipped,
            "files": files, "rows": sum(f["rows"] for f in files)}


def read_back(out_dir, symbol, day_ist):
    """Read an exported partition back. Returns a pyarrow table or None if absent."""
    file_path = Path(out_dir) / f"underlying={symbol}" / f"date={day_ist}" / "part-0.parquet"
    if not file_path.exists():
        return None
    return pq.read_table(file_path)

"""Columnar Parquet export of recorded option chains (one row per strike and side).

The SQLite chain_snapshots table stays the source of truth. Each export rewrites the
partition for one IST day from that table, so re-running an export is idempotent.
Partition layout: <out>/date=YYYY-MM-DD/underlying=NIFTY/expiry=YYYY-MM-DD/part.parquet
Missing values stay null; they are never converted to zero.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import zlib

SIDE_FIELDS = ("bid", "ask", "bid_quantity", "ask_quantity", "ltp", "previous_close",
               "oi", "prev_oi", "oi_change", "volume", "iv")
GREEK_FIELDS = ("delta", "gamma", "theta", "vega")
IST_DAY_SQL = "date(received_at,'+5 hours','+30 minutes')"


def _schema():
    import pyarrow as pa
    fields = [
        ("received_at", pa.string()), ("provider", pa.string()), ("underlying", pa.string()),
        ("expiry", pa.string()), ("spot", pa.float64()), ("source_at", pa.string()),
        ("strike", pa.float64()), ("side", pa.string()), ("lot_size", pa.int64()),
        ("security_id", pa.string()),
    ]
    fields += [(f, pa.float64() if f in ("bid", "ask", "ltp", "previous_close", "iv") else pa.int64())
               for f in SIDE_FIELDS if f not in ("bid_quantity", "ask_quantity")]
    fields += [("bid_quantity", pa.int64()), ("ask_quantity", pa.int64())]
    fields += [(g, pa.float64()) for g in GREEK_FIELDS]
    return pa.schema(fields)


def flatten_chain(chain, provider, received_at):
    """Turn one stored chain dict into per-side rows. Absent values stay None."""
    rows = []
    for row in chain.get("rows") or []:
        for side in ("ce", "pe"):
            greeks = row.get(f"{side}_greeks") or {}
            record = {
                "received_at": received_at, "provider": provider,
                "underlying": chain.get("symbol"), "expiry": chain.get("expiry"),
                "spot": chain.get("spot"), "source_at": chain.get("source_at"),
                "strike": row.get("strike"), "side": side.upper(),
                "lot_size": row.get(f"{side}_lot_size"), "security_id": row.get(f"{side}_security_id"),
            }
            for field in SIDE_FIELDS:
                record[field] = row.get(f"{side}_{field}")
            for field in GREEK_FIELDS:
                record[field] = greeks.get(field)
            rows.append(record)
    return rows


def archive_day(db_path, out_dir, day):
    """Export one IST day (YYYY-MM-DD) from SQLite into Parquet partitions.

    Returns counts only; no chain payloads are returned or logged."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise RuntimeError("pyarrow is required for the chain archive") from exc

    grouped = {}
    with closing(sqlite3.connect(db_path, timeout=5)) as db:
        cursor = db.execute(
            f"SELECT provider, received_at, payload FROM chain_snapshots WHERE {IST_DAY_SQL} = ? "
            "ORDER BY received_at", (day,))
        for provider, received_at, payload in cursor:
            chain = json.loads(zlib.decompress(payload))
            for record in flatten_chain(chain, provider, received_at):
                key = (record["underlying"], record["expiry"])
                grouped.setdefault(key, []).append(record)

    schema = _schema()
    written = []
    total_rows = 0
    for (underlying, expiry), records in sorted(grouped.items(), key=lambda item: (str(item[0][0]), str(item[0][1]))):
        if not underlying or not expiry:
            continue
        folder = Path(out_dir) / f"date={day}" / f"underlying={underlying}" / f"expiry={expiry}"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "part.parquet"
        temp = folder / "part.parquet.tmp"
        table = pa.Table.from_pylist(records, schema=schema)
        pq.write_table(table, temp, compression="zstd")
        os.replace(temp, target)
        written.append(str(target))
        total_rows += table.num_rows
    return {"day": day, "files": len(written), "rows": total_rows}


if __name__ == "__main__":  # python -m app.services.chain_archive --db <sqlite> --out <dir> --day YYYY-MM-DD
    import argparse
    parser = argparse.ArgumentParser(description="Export one IST day of recorded chains to Parquet.")
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--day", required=True, help="IST date, YYYY-MM-DD")
    args = parser.parse_args()
    print(archive_day(args.db, args.out, args.day))

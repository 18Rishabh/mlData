# Recorder Phase 0 spec (draft, not implemented)

Status: audit of current code plus target spec. No production change yet.
Goal reference: `docs/Indian options trading app build.md` (Phase 0), CLAUDE-style rules in the kit.

## What exists today (verified in source)
- `backend/app/services/history_store.py` writes `chain_snapshots(provider, symbol, expiry, minute, received_at, payload)` to SQLite.
- Payload is the whole chain as zlib-compressed JSON (one BLOB per row).
- Uniqueness is one row per provider, symbol, expiry and minute, via `INSERT OR IGNORE`.
- `dashboard.py` triggers the write at most once per minute per index.
- Retention deletes rows older than 30 days, pruned hourly.
- Bid and ask are inside the JSON payload if the provider supplied them (not verified per field here).

## Gaps against the goal
| Goal | Current | Gap |
|---|---|---|
| Every chain update, with bid/ask | At most one per minute | Cadence is 60 s; Dhan chain limit is 1 request per 3 s |
| Parquet partitioned by date/underlying/expiry, queried by DuckDB | SQLite JSON blobs | Not columnar; no DuckDB reads; slow for backtests |
| Keep history for backtests | 30-day delete | **Data needed for backtests is deleted after 30 days** |
| Per-row bid, ask, LTP, OI, IV, greeks as columns | Inside compressed JSON | Cannot query one strike across time cheaply |
| Health log and unattended run | Pilot gates and quota exist for exact-quote sampling | Separate path from the chain recorder |

## Decisions needed (in order)
1. **Retention:** stop the 30-day delete for the recorder archive. Keep app-state retention separate.
2. **Cadence:** REST at 3 s per index (rate-limited) versus WebSocket. Measure 3 s REST feasibility for NIFTY, BANKNIFTY and SENSEX together before choosing.
3. **Storage:** add a Parquet writer (pyarrow) partitioned `date/underlying/expiry`, appended each cycle; DuckDB for reads. Keep SQLite for app state.
4. **Schema:** one row per strike, side and timestamp with columns: ts_ist, underlying, expiry, strike, side, bid, ask, ltp, oi, iv, delta, gamma, theta, vega, spot, fut_price, source, feed_status.

## Rules to keep (from AGENTS.md and the kit)
- Store bid and ask on every snapshot. Never drop them to save space.
- Missing values stay missing (null), never zero.
- Store freshness and source age per row; never backfill a stale value silently.
- Times in IST; closing bar and expiry clock 15:30 IST.
- No credentials or tokens in the archive or docs.

## Acceptance for Phase 0
- Runs unattended for 5 regular sessions with a health log.
- Per-index counts of rows, strikes, null bid/ask rates and feed gaps reported each day.
- A DuckDB query can return one strike's bid/ask time series for a given date.
- Pilot cutoff (16 Nov 2026) and quota (1.5 GiB) are respected or explicitly changed by the user.

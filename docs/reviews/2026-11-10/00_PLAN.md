# 00 — Review plan (run 2026-11-10, 01:17 IST, market closed)

Output directory: `review/` inside the project root (`D:\mlData\mlData\review\`). `/review/` does not exist on this machine.

## Screens and features (from README, routes and frontend source)
Overview, DEMA & S/R, Liquidity, Pulse (news), Options, History, Alerts, Paper, Offline reports, Stocks & paper, Learn, Telegram chart/paper/news bots, CE/PE lab.

## Data sources
Dhan REST (quotes, option chain, candles, India VIX id 21), NSE market-context feeds, RSS/official feeds, Marketaux (quota), SQLite archives. Upstox and mock adapters exist.

## Test scenarios
- Offline unit suite (`backend/tests`) at working tree and at clean HEAD.
- Frontend production build.
- Static code review of indicator formulas, freshness gates, PCR, lot/expiry tables, recommendation outputs.
- Lot size and expiry checked against third-party sources (NSE circulars not opened directly).

## Checks I can and cannot do
| Check | Status |
|---|---|
| Offline tests (working tree + HEAD export) | Done |
| Frontend build | Done |
| Indicator formula reading | Done |
| Live feed latency, age vs. reference | **N/V** — market closed, no local backend on :8000, Dhan access only from cloud |
| Compare 10+ live values with NSE/broker | **N/V** — needs market hours and broker terminal |
| Screenshots at desktop/phone widths | **N/V** — no running app, no browser session |
| Scenario replay (clean trend, chop, event, expiry, stale, news conflict) | **N/V** — no stored scenario harness run performed in this pass |
| Stored-data WAIT share | **N/V** — not computed in this pass |

## Order followed
1. Read AGENTS.md, README, SESSION_HANDOFF (dated 2026-09-19, treated as point-in-time).
2. Run offline suite on working tree and clean HEAD export (scratchpad, repo untouched).
3. Read indicator, freshness, PCR, lot/expiry and recommendation code.
4. Verify lot size and expiry against sources.
5. Write files 01–08.

## Working-tree caveats
- Working tree changed during this session. `backend/app/services/buying_watch.py` is modified and `backend/app/services/entry_risk.py` is new (uncommitted). Neither was in the starting git status. Author unknown; not touched by me.
- `pnpm build` rewrote `frontend/dist/` (tracked, already dirty at start). That is a change I made; see 08 for restore options.
- No source files were edited.

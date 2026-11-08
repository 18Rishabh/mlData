# Options build roadmap (from the build report)

Source: `docs/Indian options trading app build.md`. Status is as of 2026-11-08 and reflects the
repo state on `feature/phase7-risk-score-recorder-report`. Nothing here places orders.

Status key: DONE (committed, tested), LOCAL (built and tested, not committed or deployed),
NEXT (buildable now), BLOCKED (needs something outside this repo: live data, time, credentials,
or your approval), LATER (depends on a NEXT or BLOCKED item).

## Phase 0: recorder and foundations

| # | Item | Status | Notes / what unblocks it |
|---|---|---|---|
| 0.1 | Chain recorder writes every snapshot (bid/ask, OI) | DONE | options_evidence pilot, regular session only |
| 0.2 | Recorder daily health report | DONE | recorder_daily_report.py, test_recorder_daily_report.py |
| 0.3 | `recorder_health.py` committed | NEXT | Imported by committed code, but untracked. HEAD does not import cleanly on a fresh checkout. Commit with its test. |
| 0.4 | Five clean regular-session health logs (Phase 0 exit gate) | BLOCKED | Needs market time. Run the daily report each session. |
| 0.5 | Dhan SENSEX coverage check | BLOCKED | Needs live Dhan access. |
| 0.6 | Storage in DuckDB / Parquet (report's target) | LATER | Current store is SQLite. Migrate only after 0.4, since the data format matters for backtests. |

## Phase 1: options cockpit

| # | Item | Status | Notes |
|---|---|---|---|
| 1.1 | Black-76 price, greeks, IV module | DONE | black76.py, 10 tests |
| 1.2 | Chain greeks (put-call parity forward, per-strike IV) | DONE | chain_greeks.py, GET /api/v1/options/greeks |
| 1.3 | Forward from ATM synthetic future instead of parity | BLOCKED | Needs futures quotes from the feed. Confirm the Dhan futures payload first. |
| 1.4 | UI panel for greeks and GEX (beginner-friendly, mobile) | NEXT | Needs the frontend changes. Build against the two read-only routes. |
| 1.5 | Live check of greeks against Dhan quotes | BLOCKED | Needs live market data. |

## Phase 2: data feeds

| # | Item | Status | Notes |
|---|---|---|---|
| 2.1 | Dhan as primary feed | DONE | dhan_provider.py |
| 2.2 | Kite Connect or Breeze fallback adapter | BLOCKED | Needs API credentials. Ask you for the choice. Only needed if SENSEX coverage fails. |
| 2.3 | Expired-option history via Dhan | BLOCKED | Needs live access; the report says ATM-relative strikes drift. |

## Phase 3: backtester

| # | Item | Status | Notes |
|---|---|---|---|
| 3.1 | Dated lot sizes, expiry weekday, BANKNIFTY monthly-only | DONE | options_contract_terms.py. Values are from the report; verify against NSE/BSE circulars. |
| 3.2 | Round-trip cost model (incl. STT change 1 Apr 2026) | DONE | options_costs.py. Matches report example (about Rs63). Verify rates against broker schedule. |
| 3.3 | Fill model (ask/bid, tick rounding, spread multipliers) | LOCAL, uncommitted | options_fills.py. Multipliers are assumptions; replace with recorder-measured spreads. |
| 3.4 | Expiry rollover and ATM-relative strike selection | LOCAL, uncommitted | options_selection.py. |
| 3.5 | Backtest engine on recorded snapshots (signal on bar close, fill on next bar) | LATER | Needs enough recorded history from 0.4. Build against a fixture first. |
| 3.6 | Exercise policy (square off before 15:30 vs exercise, with exercise STT) | LATER | Needs 3.5. Exercise STT function exists in options_costs.py. |
| 3.7 | Walk-forward folds with purge and embargo, untouched holdout, deflated Sharpe | LATER | Needs 3.5. |
| 3.8 | Regime splits (Nov 2024, Sep 2025, Apr 2026) | LATER | Needs 3.5 and enough data on each side. |

## Phase 4: positioning analytics

| # | Item | Status | Notes |
|---|---|---|---|
| 4.1 | GEX per strike, sign model, zero-gamma flip | DONE | chain_gex.py, GET /api/v1/options/gex. Sign convention and OI units unverified. |
| 4.2 | Confirm OI units and NSE sign convention | BLOCKED | Needs a source or a check against known NSE data. |
| 4.3 | IV rank and skew from recorded IV history | LATER | Needs history from 0.4. |
| 4.4 | Volume profile and TPO on the future | BLOCKED | Needs futures candles (see 1.3). |
| 4.5 | Order-flow / footprint approximation (labelled approximate) | LATER | Report says it can only be approximated from depth snapshots; NSE-only. |

## Cross-cutting

| # | Item | Status | Notes |
|---|---|---|---|
| X.1 | Deploy new read-only routes to Oracle | BLOCKED | Needs your deployment approval. Per AGENTS.md, preserve the cloud Dhan renewal environment and volumes, and compare against the current baseline before releasing. |
| X.2 | Verify report's secondary-source claims (prices, licences, SEBI point) | BLOCKED | Needs your check or permission for web research. Report marks several as unverified. |
| X.3 | Regulation: static IP and 10 orders/second for order placement | LATER | The project has no order execution. Relevant only if execution is ever added. |
| X.4 | SEBI Research Analyst registration before sharing calls | BLOCKED | Needs your decision and legal review. Do not share signals until resolved. |
| X.5 | Do not clone the three repos flagged as malware in the report | DONE | Not cloned. |

## What I will do next, in order

1. Commit the uncommitted slices (3.3 fill model and 3.4 selection, with tests and handoff), and 0.3 `recorder_health.py` with its test.
2. Build the UI panel (1.4) against the two read-only routes.
3. Build the backtest engine (3.5) against a recorded-data fixture.
4. Wait for the recorder to produce data, then run 0.4 and the holdout validation (3.7, 3.8).

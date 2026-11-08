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
| 0.4 | Five clean regular-session health logs (Phase 0 exit gate) | LOCAL, uncommitted | recorder_exit_gate.py evaluates the daily report. Gate is PENDING until five clean regular sessions exist (needs market time). Null rate per day not yet measured. |
| 0.5 | Dhan SENSEX coverage check | BLOCKED | Needs live Dhan access. |
| 0.6 | Storage in DuckDB / Parquet (report's target) | LOCAL, uncommitted | recorder_parquet_export.py writes read-only daily Parquet partitions (nulls kept). SQLite stays the source of record; DuckDB not added. |

## Phase 1: options cockpit

| # | Item | Status | Notes |
|---|---|---|---|
| 1.1 | Black-76 price, greeks, IV module | DONE | black76.py, 10 tests |
| 1.2 | Chain greeks (put-call parity forward, per-strike IV) | DONE | chain_greeks.py, GET /api/v1/options/greeks |
| 1.3 | Forward from ATM synthetic future instead of parity | BLOCKED | Needs futures quotes from the feed. Confirm the Dhan futures payload first. |
| 1.4 | UI panel for greeks and GEX on the Options page (beginner-friendly, mobile) | DONE | OptionsGreeksGex.jsx, commit 6ef5fa8. Browser-checked at 1366/390/320 px with stubbed data. Not yet checked against live data. |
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
| 3.3 | Fill model (ask/bid, tick rounding, spread multipliers) | DONE | options_fills.py. Multipliers are assumptions; replace with recorder-measured spreads. |
| 3.4 | Expiry rollover and ATM-relative strike selection | DONE | options_selection.py. |
| 3.5 | Backtest engine on recorded snapshots (signal on bar close, fill on next bar) | LOCAL, uncommitted | backtest_engine.py. Tested on a synthetic fixture only. Real results need recorded history (0.4). |
| 3.6 | Exercise policy (square off before 15:30 vs exercise, with exercise STT) | LOCAL, uncommitted | options_exercise.py. Exercise net is a lower bound: settlement charges are not modelled (not in report). |
| 3.7 | Walk-forward folds with purge and embargo, untouched holdout, deflated Sharpe | LOCAL, uncommitted | validation_splits.py and deflated_sharpe.py. Applying them to real results needs 3.5. |
| 3.8 | Regime splits (Nov 2024, Sep 2025, Apr 2026) | LOCAL, uncommitted | validation_splits.py and validation_report.py (folds, holdout, regimes, DSR per run). Thin regimes flagged INSUFFICIENT. |

## Phase 4: positioning analytics

| # | Item | Status | Notes |
|---|---|---|---|
| 4.1 | GEX per strike, sign model, zero-gamma flip | DONE | chain_gex.py, GET /api/v1/options/gex. Sign convention and OI units unverified. |
| 4.2 | Confirm OI units and NSE sign convention | BLOCKED | Needs a source or a check against known NSE data. |
| 4.3 | IV rank and skew from recorded IV history | LOCAL, uncommitted | iv_stats.py. Needs recorded daily IV history (min 20 values); skew offset is an assumption. |
| 4.4 | Volume profile and TPO on the future | LOCAL, uncommitted | volume_profile.py (POC and value area; excludes candles without volume). TPO not built. Needs futures candles (see 1.3). |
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

1. Commit `recorder_health.py` with its test (0.3). Committed code depends on it.
2. Build the backtest engine (3.5) against a recorded-data fixture.
3. Once the recorder has data: the Phase 0 exit check (0.4), then holdout validation (3.7, 3.8).
4. Live checks when Dhan access is available: 1.5, 2.3, 4.2.

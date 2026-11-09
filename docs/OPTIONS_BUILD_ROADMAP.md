# Options build roadmap (from the build report)

Source: `docs/Indian options trading app build.md`. Status is as of 2026-11-08 and reflects the
repo state on `feature/phase7-risk-score-recorder-report`. Nothing here places orders.

Status key: DONE (committed, tested), LOCAL (built and tested, not committed or deployed),
NEXT (buildable now), BLOCKED (needs something outside this repo: live data, time, credentials,
or your approval), LATER (depends on a NEXT or BLOCKED item). Nothing is deployed beyond HEAD
production release `head-20261108T122441Z`; see docs/SESSION_HANDOFF.md.

## Phase 0: recorder and foundations

| # | Item | Status | Notes / what unblocks it |
|---|---|---|---|
| 0.1 | Chain recorder writes every snapshot (bid/ask, OI) | DONE | options_evidence pilot, regular session only |
| 0.2 | Recorder daily health report | DONE | recorder_daily_report.py, test_recorder_daily_report.py |
| 0.3 | `recorder_health.py` committed | DONE | Committed in 2c384da with its test. |
| 0.4 | Five clean regular-session health logs (Phase 0 exit gate) | PASS on local copy, to confirm | Gate code in 389ca29. Run 2026-11-08 on backend/data/cloud-migration-20261013/history.sqlite3 (read-only): 14 weekday sessions 21 Sep to 12 Oct 2026 clean (about 375 minutes per index, no feed gap over 150 s). Holidays in the window (2 Oct) have no rows, as expected, per a web search of broker calendars (not the NSE circular). 28 Sep 2026 is a trading day with no rows: a recorder outage or copy gap, and the gate cannot see missing days. Bid/ask null rate per day not evaluated. Confirm against the NSE circular and whether the live recorder matches this copy. |
| 0.5 | Dhan SENSEX coverage check | BLOCKED | Needs live Dhan access. |
| 0.6 | Storage as Parquet export (report's target) | DONE | recorder_parquet_export.py in c4c3875: read-only daily partitions, nulls kept. Tested on synthetic data only. SQLite stays the source of record; DuckDB not added. |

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
| 3.5 | Backtest engine on recorded snapshots (signal on bar close, fill on next bar) | DONE | backtest_engine.py in 4fd04a6. Tested on a synthetic fixture only. Real results need recorded history (0.4). |
| 3.6 | Exercise policy (square off before 15:30 vs exercise, with exercise STT) | DONE | options_exercise.py in 6ecfc12. Exercise net is a lower bound: settlement charges are not modelled (not in report). Wired into backtest_engine as an opt-in annotation (`expiry_compare=True`, LOCAL, uncommitted): compares square-off with exercise for trades open on expiry day. P&L still assumes square-off; making exercise change P&L needs a decision on settlement charges. |
| 3.7 | Walk-forward folds with purge and embargo, untouched holdout, deflated Sharpe | DONE | validation_splits.py and deflated_sharpe.py in 6ecfc12. Applying them to real results needs 3.5 output on real data. |
| 3.8 | Regime splits (Nov 2024, Sep 2025, Apr 2026) | DONE | validation_report.py in c4c3875 (folds, holdout, regimes, DSR per run). Thin regimes flagged INSUFFICIENT. Synthetic tests only. |

## Phase 4: positioning analytics

| # | Item | Status | Notes |
|---|---|---|---|
| 4.1 | GEX per strike, sign model, zero-gamma flip | DONE | chain_gex.py, GET /api/v1/options/gex. Sign convention and OI units unverified. |
| 4.2 | Confirm OI units and NSE sign convention | PARTIAL (sign decided, OI bhavcopy unit open) | OI units: NSE's option-chain page states volume and OI are shown in contracts (https://www.nseindia.com/products-services/equity-derivatives-nifty50). The multiplier stays a user input (lot size if contracts). Bhavcopy OI unit NOT verified: 2026-11-09 search found community answers that lean to contracts and no retrieved NSE spec text (NSE F&O technical specification PDF not read); one old snippet implies notional value. Sign convention: no India-validated source found (searches 2026-11-08 and 2026-11-09); user decision 2026-11-09: default is `writers_short_both` (Indian retail mostly buy options, so writers are assumed short both legs). This is an assumption, not validated; under it total GEX is always negative and there is no zero-gamma flip. All three sign models stay selectable (`writers_short_both` committed 9b36e80); the flow-signed model needs OI change between snapshots and is not built. |
| 4.3 | IV rank and skew from recorded IV history | DONE | iv_stats.py in 6ecfc12. Needs recorded daily IV history at run time (min 20 values); skew offset is an assumption. |
| 4.4 | Volume profile and TPO on the future | PARTIAL | TPO ran on cached 1-minute index candles (IDX_I, backend/data/cloud-migration-20261013/dhan-candles.sqlite3): 6 sessions per index, 5 to 10 Oct and 12 Oct, all 375 minutes used. Index spot is a proxy for the future, not futures. Volume profile NOT run: the cached index volume (about 9 million per minute) is implausible for spot, so it is unverified. Futures candles still needed (1.3). |
| 4.5 | Order-flow / footprint approximation (labelled approximate) | BLOCKED (module built) | order_flow_approx.py (LOCAL, uncommitted): tick-rule buy and sell volume per bar, labelled APPROXIMATE. Not wired: the recorder stores neither trade volume nor depth. The stream parses 5-level depth and cumulative volume in memory only. Needs a recorder change (deployed, so needs your approval) and NSE-only scope. |

## Cross-cutting

| # | Item | Status | Notes |
|---|---|---|---|
| X.1 | Deploy new read-only routes to Oracle | BLOCKED | Needs your deployment approval. Per AGENTS.md, preserve the cloud Dhan renewal environment and volumes, and compare against the current baseline before releasing. |
| X.2 | Verify report's secondary-source claims (prices, licences, SEBI point) | BLOCKED | Needs your check or permission for web research. Report marks several as unverified. |
| X.3 | Regulation: static IP and 10 orders/second for order placement | LATER | The project has no order execution. Relevant only if execution is ever added. |
| X.4 | SEBI Research Analyst registration before sharing calls | BLOCKED | Needs your decision and legal review. Do not share signals until resolved. |
| X.5 | Do not clone the three repos flagged as malware in the report | DONE | Not cloned. |

## What is left

No item is NEXT. Everything remaining needs one of: market time (five regular recorder sessions for 0.4,
then real runs of 3.5 to 3.8), live Dhan access (0.5, 1.5, 2.3, 4.2), futures data (1.3, 4.4 TPO),
credentials (2.2), or your decision or approval (X.1, X.2, X.4).

When the recorder has data, the order is: the Phase 0 exit check (0.4), then backtest and holdout
validation on real history (3.5, 3.7, 3.8, and 3.6 once wired in).

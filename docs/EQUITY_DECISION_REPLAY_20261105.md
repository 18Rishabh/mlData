# Equity decision recording and chronological replay

Current update: this extension is now deployed with the [stock lab release](STOCK_LAB_RELEASE_20261105.md). The current v2 strategy/replay model uses a conservative continuous-session prefix; older v1 recordings are not silently reinterpreted. The initial local-only status below describes the earlier implementation turn.

Implemented locally on 5 November 2026. **Not deployed; real order execution remains absent.** This continues the [Stocks & paper foundation](STOCK_RESEARCH_PAPER_20261105.md) and [autonomous-trading roadmap](AUTONOMOUS_TRADING_PLAN_20261105.md).

## What this adds

The earlier observation table did not capture configuration, controls and recovery as a reproducible sequence. A new decision journal now records a fresh virtual account, each observed research snapshot, pause/exit requests and recovery flags. Account changes and their journal event commit in the same SQLite transaction. A failed journal write rolls back that account change; replay does not modify the current account.

Each event includes its sequence, decision timestamp, input, previous-event hash and before/after state hashes. Export takes a consistent database snapshot. Replay validates ordering and hashes, constructs the same fresh account and runs every event through the same pure paper transitions. It compares every resulting state hash and the final account hash. Altered, reordered, missing, unsupported or incomplete recordings fail without producing an accepted report.

The journal hashes detect internal inconsistencies. They are not signatures or proof that data came from an exchange. The recording contains derived research rows and sampled quotes; source hashes identify the history used, but raw historical candles/ticks are not included. This is **recorded-decision replay**, not an independent historical strategy backtest. It cannot establish that the research calculations themselves were free of future-data or corporate-action errors.

After verifying the recorded path, the replayer runs the same observed path and timed operator controls with twice the configured fee and slippage basis points. Cash, sizing, risk reservations and virtual fills are recalculated under those assumptions. The result can have different entries and quantities. Higher assumed costs need not yield a monotonically worse result when exposure changes. It is one sensitivity check, not a full robustness or market-impact study.

## In the dashboard

Under **More → Stocks & paper → Server paper trading**, after a paper account exists:

1. **Export decision recording** downloads its retained journal as compact JSON.
2. **Verify replay and stress costs** audits the journal and displays recorded-cost and doubled-cost comparisons. It does not restart the worker, change assumptions or submit broker requests.
3. Review closed observations, realized P&L, marked net P&L, observed drawdown, open/pending counts, missing marks and coverage gaps. Open/unresolved positions remain prominent; missing marks remain unavailable.
4. Expand **Replay evidence and limitations**, then **Export replay report** to preserve the reviewed snapshot and its recording hash.

Every report states its end time. It is not a current account valuation. A new replay request clears the prior display; a failed replay cannot leave a previous success looking like its result. A report belonging to another account is hidden when the account changes. The current run can continue while replay audits a consistent earlier snapshot.

New read endpoints: `GET /api/v1/equities/paper/recording`; compute endpoint: `POST /api/v1/equities/paper/replay`. Replay requires the same-origin/custom-header controls used by paper actions. Only one replay per engine instance runs at a time. These routes have no broker client and accept no uploaded dataset or arbitrary strategy code.

## Offline use

Use the existing backend Python environment; no new package is required:

```powershell
backend/.venv/Scripts/python.exe -B research/paper/equity_replay.py equity-paper-recording.json equity-paper-replay.json
```

Input is the exported recording, not the earlier account-status export or an offline index report. Output must be a new file. Existing output files and input files are preserved. Invalid/nonfinite/oversized JSON fails with a sanitized message. The command makes no network request. Its JSON report can be read directly; importing this schema into the older offline Paper Trading viewer is not implemented.

## Storage and compatibility

- New `equity_decisions` table in the existing dedicated paper database. Existing snapshot databases and settings are unchanged. No new credential, renewal process or service is added.
- Retains at most 2,500 events per virtual account, 17,500 journal events globally and seven days by event time. There is no guarantee a full multi-session history remains. Export useful recordings before retention prunes them.
- Export and offline input are bounded to 64 MiB. Oversized exports are rejected rather than silently truncated. Typical regular-session sampling is within the event-count bound, but payload size and operator actions can still exceed limits.
- An older account that predates this journal has no reproducible initial state. Its export is marked incomplete and replay refuses it. It is not backfilled from current holdings. Pause and resolve that virtual account before explicitly starting a fresh one.
- Initial state, strategy and execution-model identifiers are required. Future changes to decision/accounting semantics must update model/version compatibility and tests; a state mismatch cannot be waived to obtain a report.
- Prior virtual-account summaries remain available under the existing run archive. Dashboard decision export currently targets the current account only; this is not a full historical account management UI.

## Coverage and interpretation

The report counts observations, unavailable snapshots, research rows, blocked rows, rows lacking an independent book timestamp, gaps over 45 seconds and recovery baselines. Observed drawdown uses available event-state marks; missing marks can hide worse losses between observations. Win rate is unavailable with no closed observations; profit factor is unavailable when no loss denominator exists. Neither is an investment recommendation.

Limitations remain: REST receipt/last-trade time is not independent book time; all-or-none displayed-depth fills have no queue/partial-fill or intrabar path model; fees/slippage do not implement the complete Indian tax schedule. Same-path doubled-cost replay supplies no independent holdout, walk-forward test, realistic market impact or validated profitability. Operator controls may themselves reflect hindsight. No result qualifies live execution.

## Verification

- Backend suite: **362 tests pass**, including 13 new replay tests for exact state reproduction, doubled costs, timezone-preserving timestamps, tampering, reordering, future observations, incomplete starts, retention, atomic rollback, restart/gap recovery, manual exit on a later quote, missing marks, replay isolation, concurrency and offline-file preservation.
- Frontend: **62 unit tests**, **127 server-render cases**, production build. Existing bundle-size warning remains.
- Intercepted Chrome checks at **1366, 390 and 320 pixels** pass recording/report downloads, cost comparison, unavailable values, unresolved-position warnings, keyboard disclosure, failed replay clearing prior results, persistent account reload and no page overflow/runtime errors. Desktop/mobile screenshots inspected. These fixtures are synthetic and all broker/external calls are intercepted.
- No authenticated broker call, market-hours feed qualification, profitability measurement, deployment, environment edit, message, commit or push was performed. Current production remains the previously deployed clear-chart release.

Ignored local build: `.verification/equity-replay-build/index.html`, currently referencing `index-7BQkJkFN.js` and `index-Cr9Hwzb8.css`. Old assets may remain in that directory. A future rollout must select current HTML references and include the backend changes while preserving cloud environment, token-renewal ownership and persistent data.

## Remaining next steps

Build an independent, dated raw OHLCV/quote dataset with verified instrument identity, adjustments and exchange-session coverage. Recompute strategy observations chronologically from that dataset, then evaluate chronological holdouts and predeclared cost/liquidity sensitivities. Capture actual market-hours paper observations and review operations over multiple sessions. The current decision journal helps audit that future work; it does not complete those data and strategy qualification gates. Live order integration remains a separately gated stage.

# Prospective paper-plan journal

Version: held-retest-observation-v1. NIFTY and SENSEX intraday observations only.
No orders, simulated fills, account P&L, win rate or overnight advice.

## Fixed rule

Cloud market monitor evaluates fresh snapshots every30seconds during its existing
weekday session schedule. First healthy snapshot and recovery after missing/stale
inputs establish a baseline; existing held retests are not replayed. A recent
persisted baseline can resume after restart only within120seconds on the same IST day.

Create a new WATCHING plan when a newly eligible setup has two completed buffered5m
breakout closes, then a later held retest (existing setup engine); completed15m trend
agrees; market phase SUPPORTED and current option-watch screen agree. Require fresh
5m/15m/view/chain data, a positive two-sided quote with quantities and numeric contract
ID. Select ATM in the monitored expiry; lower strike breaks ties. Same-day/expired
contracts excluded. No automatic switch to another expiry or contract. Original
trigger/invalidation ordering is checked. Selection among qualifying setups is by
setup ID for reproducibility, not an optimized ranking.

No starts at/after14:45IST. One active observation per index. Freeze original setup,
trigger, invalidation, next reference, held-retest time, exact contract ID/strike/side/
expiry, ask/bid/quantities, lot size if present, receipt/source timestamp, snapshot ID,
provider, rule version and source-file hashes. SHA hashes support reproducibility,
not independently verified exchange provenance.

Append observations only for the original contract. End at a later fresh completed
5m close through the frozen invalidation,30minutes,15:15IST,missing contract quote,
unusable input or monitoring gap. No direct reversal in the same evaluation. The
periodic expiry sweep ends old plans even without new market snapshots; no exit fill
is invented. If the process is down, terminal time is detection time after recovery,
not a fabricated past timestamp. Missing fresh observations are visible as overdue.

## Storage and review

Additive tables in the existing notification SQLite database: paper_plans,
paper_plan_samples,paper_plan_baselines. Existing alerts, archives and Telegram
rules unchanged. Original plan payload never updated; status/finished time changes
separately. Samples deduplicate by plan and quote receipt timestamp. No automatic
pruning in v1; include these tables in existing volume backups. No imported historical
plans or synthetic production test entries.

GET /api/v1/paper-plans?day=YYYY-MM-DD returns that IST session and recorder error.
More > Paper Trading > Daily prospective plan review polls every30seconds while
open. The recorder itself does not require the page to be open. Each card separates
plan end time from the last observed quote time. Bid minus original ask is an
observed per-unit change, not a trade outcome. UI does not show a success percentage.

## Risk profile and current limitation

Records INR100000 capital, INR3000 per-trade planned loss and INR5000 combined daily
limit as profile context. Plans are NOT SIZED and do not reserve funds or daily risk.
No recorded cost model, current account positions or verified fill exists, so these
limits are NOT enforced by this observation journal. The separate manual contract
budget calculator remains the planning tool for sizing; do not read a WATCHING plan
as permission to trade. Turning this into account-level paper trading requires an
explicit fill model, fees/slippage, position sizing, open-risk reservation and exits.

## Verification

206backend tests,63SSR cases and production build passed. Tests cover baseline/no
replay, immutable levels/contract, cancellation, stale recovery, quote loss, time
expiry, two-index independence, restart continuity, bad books/expiry and API date
validation. Shutdown drains pending paper SQLite work before monitor close.
No interactive browser/mobile visual verification or market-hours real observation
has yet been performed. Forward sample collection and out-of-sample review remain.

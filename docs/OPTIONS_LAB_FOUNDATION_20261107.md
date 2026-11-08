# CE/PE lab and evidence foundation

7 November 2026. **Deployed; bounded regular-session recording pilot enabled through 16 November.** See the [active pilot and quality report](OPTIONS_RECORDING_PILOT_20261107.md). This implements the first usable simulation workspace and a bounded normalized-snapshot recorder from the [research plan](CE_PE_DECISION_WORKSPACE_PLAN_20261107.md). The [exact-contract extension](EXACT_OPTION_QUOTES_20261107.md) adds optional sampled quotes and a retained research cohort. Continuous futures/tick/depth acquisition, market options paper, strategy scoring and probability qualification remain incomplete.

## User workflow

Open `?view=ce-pe` or the prominent **CE/PE lab** dashboard shortcut in the deployed application. The same workflow is available locally.

1. Select CE (long call) or PE (long put).
2. Select a fabricated scenario: target, stop gap, wide spread, stale book, missing bid, insufficient risk budget, restart gap, expiry day or loss cooldown. The separate IV-crush scenario demonstrates an index rising while a CE premium falls.
3. Review virtual capital, planned-loss/day limits and debit cap. Expand **Review costs and session guardrails** for fee/slippage/spread assumptions, entry cap and cooldown. Defaults are illustrative, not recommended trading settings or a current tax schedule.
4. Accept the fabricated-data acknowledgement and choose **Run simulated scenario**. Changing side, scenario or assumptions clears previous results and acknowledgement.
5. Read **Summary**, then **Chart** and **Journal**. Export the JSON report to preserve a run. Text adjusts from 14 to 22px. Price-chart controls zoom the observation range and select a timestamp.

Interpretation:

- CLOSED is the result of an assumed paper exit; ENTRY BLOCKED means no position was opened.
- Planned stop risk includes illustrative costs. The stop-gap scenario intentionally demonstrates a realized loss worse than the planned stop.
- Net marked change is equity minus starting capital; open equity uses the observed synthetic bid and excludes future exit fees. Closed net P&L includes entry and exit costs. Unavailable marks produce unavailable total equity/P&L, not zero.
- The chart contains bid/ask observations and frozen premium entry/stop/target references. These are not reconstructed exchange candles or today’s prices. Monitoring gaps break paths.
- The fabricated contract has 25 units per lot. It is explicitly not the current NIFTY lot size or a real tradable contract.
- Every run is an independent, stateless exercise. It does not start a server account, enforce limits across separate demo runs, insert market evidence or send Telegram messages.
- Probability and strategy score remain unavailable. Synthetic profits are not strategy evidence.

## Simulation mechanics

[The pure simulation module](../backend/app/services/options_simulation.py) uses a separate SYNTHETIC contract namespace. It has no broker or Telegram dependency. Entry risk respects whole lots, available cash/debit cap, displayed ask capacity, accumulated losses, entry count and cooldown. Wins do not refill consumed daily loss. A flat exit-fee reserve remains outside the entry debit. Tick rounding/slippage/percentage and flat fees are explicit.

An eligible decision reserves a virtual entry, but cannot fill on that decision's book. A subsequent exact-contract, later-source-time, fresh two-sided book must pass the frozen premium limit and current sizing gates. Actual units cannot exceed the reservation. Expired pending entries remain unfilled. Marks use bid; duplicates/source-time regressions cannot manufacture later observations. Insufficient exit quantity keeps an exit pending, rather than inventing partial fills or execution at an old target. Gap/stale/missing states preserve positions and missing marks. Later usable books can resolve a pending exit at the later observed bid, including adverse moves.

The restart scenario serializes/restores the account state locally inside the deterministic calculation. It tests the transition contract; it is not a real process crash or a persistent market-account deployment. There is currently at most one open virtual position per run. No learned side selector, live candle trigger or calibrated take/skip model is present.

## Recorder scope and activation

[The evidence recorder](../backend/app/services/options_evidence.py) is independent of the stock ledger, enabled only by server configuration. Defaults:

- `OPTIONS_CAPTURE_ENABLED=false`.
- `OPTIONS_CAPTURE_DB_PATH` points to the separate options evidence database.
- `OPTIONS_CAPTURE_MAX_MB=128`, bounded to 2–2,048 MiB by configuration.
- A queue holds at most 32 payloads, each at most 1 MiB. The first version samples accepted NIFTY dashboard refreshes at most once per 60 seconds, using a monotonic cadence clock. It makes no additional broker requests or subscriptions.

The existing dashboard recorder/monitor cadence determines when observations exist. This is not a guaranteed one-minute series while the browser is closed. Missing source refreshes are not fabricated. Mock mode forces capture off; simulated source inputs are rejected even if a caller incorrectly identifies the provider as live. The source observer is optional and non-blocking; its failure does not stop dashboard analysis or existing alerts.

Normalized chain/index fields preserve original supplied times, IDs, expiry, null OI/Greeks and provider identity. Book source time, lot-history verification, trade prints, futures/depth and exchange completeness remain explicitly unverified/unavailable. No raw credential-bearing provider objects/errors/URLs are stored. Content hashes support deduplication and audit, not independent exchange provenance. Pagination exposes only bounded saved evidence.

The persistent SQLite schema stores immutable event payloads, local sequence, generation, capture knowledge time and digest. A generation start is saved after each startup. Queue/payload/source/storage failures increment local counters, and a gap record is committed with the next successful write. Counts of failures and pending gap details are process-local; a crash can lose the queued tail before it is recorded. Startup generation boundaries therefore do not prove a complete prior tail. A healthy current status does not erase saved discontinuities or establish exchange completeness.

Storage stops conservatively at quota and never silently prunes. Initialization refuses an unrelated database before changing its schema. SQLite page limits and a conservative payload/index/journal reserve bound normal usage; actual disk/filesystem failures remain reported failures. This low-frequency first stage uses SQLite; it does not claim the compressed high-frequency segment collector proposed for future ticks/depth.

No flag or cloud environment was changed in this task. Before activation: verify source clock/identity semantics, inspect real snapshot size, confirm storage/retention and preservation of cloud Dhan renewal ownership. Futures subscriptions, exact-contract pinning across monitored-expiry changes, dated master capture, feed qualification and high-frequency recording remain next work. Do not promote this normalized recorder to footprint or full historical-chain coverage.

## API and UI boundaries

- `GET /api/v1/options-lab`: scenario/default configuration and capture health; no source request.
- `GET /api/v1/options-lab/evidence?after=0&limit=5`: bounded read-only event pagination; no arbitrary path, broker refresh or pruning.
- `POST /api/v1/options-lab/simulate`: supported built-in scenario/side and finite bounded assumptions, explicit acceptance and existing same-origin/custom-header checks. Stateless computation only; no disk/account/message mutation. No imported arbitrary code, file path or market contract input.

Responses use `Cache-Control: no-store`. The standalone lab bypasses the main App's dashboard/news/notification hooks; status polls while visible and is single-flight. Simulation is requested only by its button. Failed simulations clear prior results; status/compute errors are distinct. Frontend report downloads happen locally. Existing Telegram Mini App precedence and stock-paper behavior are preserved.

## Verification

- Full backend suite: **441 tests passed**, including 15 new lab cases.
- Existing frontend helpers: **66 tests passed**; existing SSR suite: **156 render cases passed**.
- Browser lab checks passed **1366/390/320**: explicit-run consent/reset, both sides, missing marks, spread block, premium chart zoom/observation selection, journal, compute error clearing, report downloads, dashboard shortcut, 22px text/no overflow and no unrelated API work in the standalone lab. No uncaught runtime errors. Mobile screenshot inspected.
- Final production build passed into the ignored verification directory. The existing bundle-size advisory remains. Tracked/generated deployed frontend assets were not overwritten.
- Test harness initially used exact names for wrapping select labels; explicit accessible labels corrected the ambiguity. One SQLite fixture initially left a Windows file handle open; its context now explicitly closes it. These were corrected before the successful checks.

No cloud deployment, live broker audit, collector activation, source subscription, stock/options market account start or Telegram send occurred. The full strategy/probability implementation remains subject to the research plan's evidence gates.

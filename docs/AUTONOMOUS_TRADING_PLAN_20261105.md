# Indian automated trading: repository review and implementation plan

Research date: 5 November 2026. Proposed design, not an implemented trading system.
Assumption pending user preferences: personal Indian-market trading through Dhan,
starting with liquid cash equities/ETFs and 5/15-minute decisions. Capital and
operating budget remain unspecified. Index options are a separate later stage.

## Recommendation

Use selected concepts from TraderMonty's repository for research, candidate
selection, sizing and post-trade review. Build a small, deterministic execution
system separately. Keep AI-generated research outside the live order path.

The eventual service can select eligible instruments and manage entries/exits
without approving every individual trade, within a versioned strategy and an
explicitly authorized account/risk envelope. It must still require operator
attention for unresolved order state, authentication failure and other incidents.
Fully automatic does not mean profitable, continuously available or maintenance-free.

Current project instructions and implementation are analytics-only. This document
plans the requested expansion; it does not change that runtime boundary, install
skills, enable order access, create paid resources or authorize a live launch.

## 1. What the linked repository actually provides

[Repository](https://github.com/tradermonty/claude-trading-skills),
[canonical index](https://github.com/tradermonty/claude-trading-skills/blob/main/skills-index.yaml),
[workflow manifest](https://github.com/tradermonty/claude-trading-skills/blob/main/workflows/swing-opportunity-daily.yaml).

It combines agent instructions, reference material, Python helpers and structured
workflows for market review, screening, planning, research and journaling. The
README explicitly positions the project around human decision-making and says it
is not designed for fully automated trading or scalping. Installing these skills
does not supply an Indian execution platform or establish a profitable strategy.

Selected upstream documents and a sizing implementation were inspected. This was
not a complete repository/security audit; upstream code/tests were not executed.
Sources reference mutable `main`, not a verified pinned commit. Before reuse,
resolve and record an exact commit and audit that snapshot. GitHub's cached commit
listing and current raw documents differed in freshness, so no claim about a
precise latest commit or exhaustive skill count is made.

| Capability inspected | How it can help us | Required adaptation |
| --- | --- | --- |
| [VCP screener](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/vcp-screener/SKILL.md) | Identify contraction/breakout research candidates | Replace S&P/FMP universe and benchmarks with dated Indian OHLCV; validate locally |
| [CANSLIM screener](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/canslim-screener/SKILL.md) | Combine earnings, leadership and market direction for swing research | Indian filings, announcement availability, shareholding definitions and historical constituents |
| [Breadth analyzer](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/market-breadth-analyzer/SKILL.md) | Measure participation rather than index price alone | Compute Indian breadth; its existing public CSV is not NSE breadth |
| [Exposure coach](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/exposure-coach/SKILL.md) | Turn market context into an exposure policy | Treat critical missing/stale live inputs as blocking, rather than simply lowering a score |
| [Position sizer](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/position-sizer/SKILL.md) | Explain risk-distance and concentration constraints | INR, whole shares, dated lot/tick rules, real costs, margin and pending orders; do not inherit its risk defaults |
| [Drawdown circuit breaker](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/drawdown-circuit-breaker/SKILL.md) | Useful daily/weekly loss and cooldown structure | Live limits require reconciled positions, open risk, costs and unrealized P&L, beyond realized thesis records |
| [Pre-trade discipline gate](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/pre-trade-discipline-gate/SKILL.md) | Explicit allow/block/review decisions | Its current checklist is offline/manual; implement machine-enforced broker-side submission gates |
| [Backtest expert](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/backtest-expert/SKILL.md) | Cost, overfitting and robustness review | Independent Indian data and execution assumptions; evaluation scores do not prove an edge |
| [manifoldbt adapter](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/manifoldbt-backtester/SKILL.md) | Optional faster bar-based research backend | Beta/research-only metadata; separate dependency/license and fill-model review |
| [Edge pipeline](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/edge-pipeline-orchestrator/SKILL.md) | Trace hypotheses through structured drafts and review | Research exports remain unapproved candidates, never automatically promoted to live code |
| [Trader memory](https://github.com/tradermonty/claude-trading-skills/blob/main/skills/trader-memory-core/SKILL.md) | Preserve rationale, lifecycle and outcomes | Use transactional order/fill accounting for trading; local YAML is not the live execution ledger |
| [Signal postmortem](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/signal-postmortem) | Explain failures and recurring process problems | Reconcile with actual fills and record strategy/data versions |

The index distinguishes lifecycle labels from verification. For example, its
drawdown-circuit-breaker entry is labelled production while listing several
verification dimensions as not verified. That is an adoption-review trigger,
not proof of a defect or a claim of independent assurance.

One concrete integration trap: the pre-trade gate documents a normal exit code of
zero for valid non-GO decisions unless a stricter CLI flag is selected. A successful
process exit must never be treated as permission to place an order. Parse and
validate its decision artifact, input identity/time/version and explicit GO status.

The repository [license](https://github.com/tradermonty/claude-trading-skills/blob/main/LICENSE)
is MIT, requiring retained notices for copied material. Dependencies have their
own terms: the manifoldbt skill describes an Apache 2.0 plus Commons Clause
dependency. Do not infer that everything installed underneath the repository is
MIT or unrestricted. Prefer original project implementations of selected ideas
until dependency, security and licensing review is complete.

## 2. Existing app: what to reuse and what is missing

| Existing local capability | Reuse | Missing for automated trading |
| --- | --- | --- |
| [Dhan provider](../backend/app/services/dhan_provider.py) | Async data requests, caching, pacing, broker normalization | Equity universe, production execution interface, order/position reconciliation |
| [Dhan authentication](../backend/app/services/dhan_auth.py) | Preserve sole cloud renewal ownership | Verified execution-service credential handoff; no second owner |
| [Shadow stream](../backend/app/services/dhan_stream.py) | Decoder, reconnect/generation and diagnostic concepts | Promotion into a validated signal feed; current stream explicitly does not supply alerts/candles |
| [Stream quality](../backend/app/services/stream_quality.py) | Feed-quality observability | Trading-grade freshness gates, incident and execution telemetry |
| [Offline research](../research/paper/README.md) | Replay, provenance, fill and accounting concepts | Verified real datasets and a production broker ledger |
| [Index outcome study](../research/paper/index_study.py) | Closed-bar, gap-aware setup outcomes | Stock cross-sectional selection and tradable-instrument returns |
| [Chart workspace](CLEAR_CHART_20261105.md) | Mobile investigation and historical evidence | Engine status, orders, fills, risk and emergency controls |

The provider's supported universe currently names NIFTY/BANKNIFTY/SENSEX. The
shadow subscription mapping is not a general cash-equity feed adapter. Existing
index-point outcomes are not stock/option account returns. Existing simulations
and passing tests do not demonstrate live profitability.

The bounded research recorder and strict quote replay also document a book-time
limitation: last-trade time and local receipt time are not a separately documented
order-book timestamp. Preserve that distinction. Do not silently weaken the
existing strict replay requirements just to obtain a result. A receipt-time model,
if chosen, needs a separately named experiment and disclosed assumptions.

No new cloud/account readiness check was performed in this research turn. Earlier
deployment health evidence is not a qualification of the server for live trading.

## 3. Define stock selection before choosing technology

Start with one liquid, long-only pilot universe, for example 50 cash equities
selected from a dated broader list. Expand to roughly 100–200 only after measuring
coverage, costs and processing load. ETFs need the same spread/liquidity checks;
an ETF label does not make an instrument liquid.

Pipeline:

1. **Eligibility:** correct exchange/security ID/ISIN, active listing and product
   permission; applicable surveillance/restriction lists, corporate actions and
   trading sessions checked. Derivatives bans and cash restrictions are distinct.
2. **Tradability:** historical turnover, current two-sided spread, observed depth,
   order size versus liquidity, price bands and data coverage. Cheap price or
   high volume alone does not establish executable liquidity.
3. **Market/sector context:** dated Indian breadth, benchmark/sector direction and
   relative performance. Current EOD context is not an intraday breadth feed.
4. **Setup:** one measurable strategy family with explicit entry, invalidation,
   exit, time limits and no-trade conditions.
5. **Ranking:** compare eligible setups by predeclared relative strength, pattern
   quality, spread/cost burden and concentration. Keep raw components visible.
6. **Portfolio gate:** account risk, existing/pending exposure, sector overlap and
   available funds can reject even the highest-ranked candidate.

Initially research two distinct families: an intraday closed-bar opening-range or
trend-pullback hypothesis, and a separate daily swing/VCP hypothesis. Choose one
for the first execution pilot after evidence. Do not combine many correlated
indicators into a claimed probability. A ranking score is not a win rate.

The output should explain **why selected**, **what blocks entry**, **data time**,
**trigger**, **invalidation**, **planned exposure**, and **strategy version**.
Zero eligible candidates is a valid session result. There is no requirement to
trade every day or automatically buy the highest-ranked stock.

## 4. Data and research requirements

Store a dated instrument master, raw/normalized observations, source/receipt times,
session calendar, corporate actions, publication times and dataset hashes.
Never hardcode expiry weekdays, current lots or universal tick sizes into history.
The official [tick-unit FAQ](https://dhan.co/support/platforms/dhanhq-api/in-what-unit-is-the-tick-size-provided-in-the-scrip-master/)
should be checked against the actual master schema before normalization.

For stocks, keep split/bonus adjustments consistent: adjusted histories may drive
research indicators, while actual execution uses tradable prices. Earnings inputs
become usable when published, not at their accounting period end. Historical
screens need historical membership, including removed/delisted instruments where
available; otherwise label survivorship limitations.

For live bars, aggregate cumulative volume by validated increments, not by adding
each packet's total. Handle counter resets, reconnects and out-of-order events.
Finalize bars under a documented lateness policy; revisions are versioned, not
silently turned into earlier entry opportunities. Restore warm-up state after gaps.

For options, separate underlying signal quality from contract selection and actual
premium returns. Require exact expiry/strike/side/security ID and dated lot/tick
metadata, fresh executable quotes, expiry/event rules and liquidity limits.
[Dhan rolling options](https://dhanhq.co/docs/v2/expired-options-data/) are
ATM-relative minute histories with OHLC/IV/OI/volume fields, not historical books.
Changing ATM strike cannot be treated as one held contract. Endpoint window limits
and coverage must be rechecked against current documentation/account entitlement.

Backtest with chronological train/validation/untouched test windows and walk-forward
evaluation. Record every attempted strategy/parameter set. Test fees, spread,
slippage, delayed entry, partial/unfilled orders, gaps, price bands and same-bar
stop/target ambiguity. Never fill an order before its signal was available.

Use dated Indian brokerage/statutory/exchange charges per instrument, not the
existing research engine's approximate fees as a complete tax model. Report net
expectancy, drawdown, turnover, tail losses, sample/coverage and rejected/missing
cases, with uncertainty and day-level dependence. Compare a simple baseline and
cost-stress scenarios; one good backtest or 30 profitable paper days is insufficient.

## 5. Proposed application architecture

Keep the existing React/FastAPI dashboard. Add a small execution domain with clear
process and credential boundaries rather than rewriting the entire product.

```mermaid
flowchart LR
    R[Offline research and AI explanations] --> A[Reviewed strategy artifact]
    D[Broker market stream] --> F[Validate data and complete bars]
    F --> S[Deterministic strategy and ranking]
    A --> S
    S --> K[Account and instrument risk gates]
    K --> O[Durable order intent and single executor]
    O --> B[Broker]
    B --> U[Order stream plus REST reconciliation]
    U --> L[Orders fills positions and risk ledger]
    L --> K
    L --> V[Dashboard and incident alerts]
    F --> V
```

Suggested components:

- **Market worker:** bounded WebSocket subscriptions, normalized ticks/quotes,
  incremental indicators, calendar-aware bars, coverage and quality state.
- **Trading worker:** strategy evaluation, account-wide risk reservation, durable
  intents, broker submission and reconciliation. A single authority submits orders
  for each account. Exit/protection work has priority over new entries.
- **Dashboard/API:** reads engine state and accepts authenticated operator controls.
  Closing a browser must not affect the worker or broker-held protection.
- **Research jobs:** separate scheduled/on-demand work, never CPU-heavy backtesting,
  web scraping or LLM calls inside the trading event loop.

Python asyncio is a reasonable initial choice for a 5/15-minute strategy. Use
transactional durable storage: PostgreSQL is a proposed live ledger choice, while
existing analytics SQLite stores remain untouched. A carefully tested single-writer
SQLite pilot is possible; WAL alone does not solve recovery or concurrent risk
reservation. Raw research data can use partitioned compressed files. Redis is
optional for ephemeral distribution; it must not be the sole order/risk record.

Persist account mode, strategy/config/data versions, instrument identity, signals,
intent IDs, risk reservations, broker IDs, raw sanitized acknowledgements, fills,
positions, P&L baselines, reconciliation state, controls and incidents. Use unique
constraints and transactions. An entry must not be sent until its intent/risk
reservation is durably committed.

## 6. Execution correctness

Each order needs local and broker state rather than a boolean success flag:

`CREATED → RISK_RESERVED → SUBMITTING → ACKNOWLEDGED → PARTIALLY_FILLED → FILLED`

Alternative states include `REJECTED`, `CANCEL_PENDING`, `CANCELLED`, `EXPIRED`
and `UNKNOWN / RECONCILING`. A cancelled order can still have a partial position.
Late fills and cancel/fill races must reconcile from execution evidence.

Rules:

1. Create a unique intent key from account, strategy version, instrument, signal
   event and action. Repeated signal delivery does not create another intention.
2. Reserve funds and risk for open, pending and partially filled orders atomically.
3. Submit through an allowlisted broker adapter with bounded limit/slippage policy.
4. Use a broker correlation ID for lookup. Dhan documents correlation tracking;
   it does not establish exactly-once order submission or guaranteed deduplication.
5. On timeout, persist UNKNOWN and reconcile. Do not blindly retry a placement.
   A temporarily absent lookup result is not conclusive proof that submission failed.
6. Track actual filled quantity/cost and confirm appropriate protection. A partial
   fill needs protection for the filled quantity; rejected protection is an incident.
7. Use order events for low latency and order/trade/position REST snapshots for
   recovery. Dedupe fills, tolerate duplicates/reordering and detect external orders.
8. Restart in recovery mode: load durable state and reconcile before new entries.
   Never replay stale startup signals as new trades.

References: [Dhan orders](https://dhanhq.co/docs/v2/orders/) and
[order updates](https://dhanhq.co/docs/v2/order-update/). The latter covers all
account orders, including those placed through another platform.

Avoid manual and bot trading in the same netted instrument during the pilot.
Either use an appropriately permitted isolated account or enforce instrument and
position isolation. Account-wide flattening can close manual positions too;
make its scope explicit. Do not assume the broker supports reduce-only semantics
for every instrument; validate quantity and serialize exits to prevent reversal.

## 7. Risk and emergency behavior

Before entry check: mode/session, strategy authorization, credential/IP readiness,
data age/coverage, instrument permission, spread/depth, price bands, lot/tick/freeze
rules, funds/margin, pending risk, account/sector exposure and loss limits.

For cash shares, a starting sizing expression is:

`quantity = floor(min(risk_budget / stressed_loss_per_share,
                     remaining_position_value / entry_limit,
                     available_funds / funded_cost_per_share,
                     liquidity_quantity_limit))`

All terms need valid, finite observations. Planned stop distance is not a guaranteed
loss cap: gaps, slippage and unfilled stops can lose more. Options require whole
lots and explicit premium/margin loss scenarios; skip if the smallest valid size
exceeds the permitted envelope. Do not default to Kelly sizing from unvalidated
win/loss estimates, or increase size to recover losses.

Loss and exposure limits include realized/unrealized effects, costs, pending orders
and other account positions. Stale marks make current P&L unavailable, not zero.
Latch breached limits durably. Unpausing should not bypass a daily loss halt.

Provide distinct controls:

| Control | Behavior |
| --- | --- |
| Pause entries | No new exposure; monitoring, cancellations and protective exits continue |
| Cancel pending entries | Reconcile cancellations and any fills that raced with them |
| Exit bot positions | Bounded exits for the confirmed bot scope; continue monitoring until flat |
| Account emergency exit | Explicitly account-wide; may affect manual holdings/orders |
| Broker kill switch | A separate broker operation after its prerequisites are confirmed |

[Dhan's kill-switch documentation](https://dhanhq.co/docs/v2/traders-control/)
requires positions closed and no pending orders before activation. Consequently,
it cannot replace an emergency exit. [Exit All](https://dhanhq.co/docs/v2/portfolio/)
is a separate account-wide API; verify the resulting book even after success.
Use suitable broker-held protective orders where verified; Dhan documents
[Super Orders](https://dhanhq.co/docs/v2/super-order/) with entry, stop and target
legs. Neither protective orders nor a loss threshold guarantee a maximum loss.

Test disconnections, stale data, expired tokens, process crash, disk full, database
loss and broker unavailability. Block new entries on uncertainty. Keep an explicitly
designed risk-reduction path available; do not make a generic fail-closed switch
disable every protective exit. If the broker is unreachable, the app cannot promise
to flatten; alert and preserve an independent broker-app response procedure.

## 8. Speed, observability and reliability

For a 5/15-minute strategy the objective is predictable processing and correct order
state. Start with design targets, then measure them on the actual workload:

| Proposed engineering target | Measurement boundary |
| --- | --- |
| Signal/risk computation p95 below 50 ms for the pilot batch | Completed normalized input to locally validated decision; excludes bar wait/network |
| Durable intent transaction p95 below 20 ms | Local database commit on chosen hardware; target to benchmark, not a guarantee |
| No unbounded queue growth | Queue length, oldest-event age and backpressure under burst/reconnect |
| 100% ambiguity visible | Every placement timeout recorded as unresolved until reconciled |
| Zero unexplained position differences | Block new entries while discrepancies remain |
| Recover safely from a crash at every order transition | Durable state and broker reconstruction agree before resuming |

Record source/receipt/processing/submission/acknowledgement/fill times separately.
Report p50/p95/p99, not just averages. Broker response time is not fill latency;
no millisecond fill guarantee is claimed. A bar strategy also waits for the bar to
close and become available, regardless of how fast its arithmetic runs.

Use incremental indicators, bounded subscriptions/caches, persistent HTTP clients,
priority queues and rate budgets. Screen broadly after close, then stream a smaller
watchlist. Do not store an unlimited tick stream or poll every symbol separately
every second. Benchmark Indian regions against the actual broker path before
paying to relocate; server location alone does not establish speed.

Monitor instrument coverage/age, feed disconnects, bar gaps, clock offset, event-loop
lag, queue age, DB latency/disk, broker errors, rejected/unknown orders, protection
coverage, reconciliation and credential lifecycle. An independent watchdog must
notice a dead trading process; the dead process cannot send its own alert.
Notifications report state but never act as the execution bus.

Keep exactly one active executor. A database lease alone does not fence a partitioned
old process that can still call the broker. Enforce fencing at the sole order/signing
gateway; initially use recovery with operator-controlled failover rather than
unproven automatic active-active trading. A backup host's egress must also be eligible.

Retain sole cloud credential renewal. Do not copy the stale laptop seed into the
server. Future execution token handoff needs a secured local service/channel and
redacted logs. Do not assume Dhan offers the precise read-only scopes or independent
simultaneous token authorities a design would ideally use; verify account behavior.
Separate API route permissions, OS users and egress policies where appropriate.

## 9. Current Indian broker/exchange constraints

This is a planning summary, not account-specific eligibility confirmation:

- SEBI's [30 September 2025 circular](https://www.sebi.gov.in/sebi_data/attachdocs/sep-2025/1759232056254.pdf)
  set full framework applicability from 1 April 2026.
- NSE's [implementation standards](https://nsearchives.nseindia.com/content/circulars/INVG67858.pdf)
  discuss the 10-OPS threshold, identification/tagging and registration distinctions.
  Being below the threshold does not exempt API orders from all controls.
- NSE's [retail FAQ](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/FAQ_Retail%20Algo_03112025_NSE.pdf)
  distinguishes personal tech-savvy client hosting from vendor/broker hosting.
- The [current NSE application page](https://www.nseindia.com/static/trade/platform-services-non-neat-decision-support-tools-algorithm-trading)
  references April 2026 circular 73992. Its linked ZIP was not inspectable through
  the browsing tool; confirm latest applicable modalities and BSE requirements
  with the broker before execution onboarding.
- Dhan [authentication](https://dhanhq.co/docs/v2/authentication/) requires whitelisted
  static IP for external order operations. Tailscale's private UI address is not
  the public outbound IP the broker sees.
- Dhan [current support](https://dhan.co/support/platforms/dhanhq-api/what-are-the-api-rate-limits-for-dhan/)
  lists 10 order requests/s, 5 data requests/s, 1 quote request/s and 20 non-trading
  requests/s. Also honor minute/hour/day and modification budgets documented in
  the API reference, broker-specific semantics and any later revisions. Reserve
  budget for exits/cancellations; never design around older 25-orders/s marketing.
- Dhan [market-order support](https://dhan.co/support/platforms/dhanhq-api/what-happens-when-i-place-a-market-order-through-the-api/)
  says API market requests become protected limit orders. Do not backtest them as
  guaranteed unrestricted market fills. Confirm permitted order types by segment.

Broker enablement, tagging, allowed products, authentication/session handling and
authorizations are pre-live acceptance items. An open-source skill installation
does not satisfy them. A future multi-user commercial product requires a separate
regulatory and security design beyond this personal-account plan.

## 10. Self-hosted engine versus Dhan Cloud

| Path | Advantage | Evidence still needed |
| --- | --- | --- |
| Separate self-hosted worker alongside the existing dashboard | Control over ledger, telemetry, replay and deployment | Static public egress, capacity, backups, watchdog and recovery qualification |
| Dhan Cloud execution with our dashboard/research external | Broker-managed strategy hosting; official FAQ says its deployments are exempt from the external static-IP requirement | Persistence, restart/order recovery, external ledger connectivity, scheduling, observability and cost |

Dhan says Cloud targets strategies rather than general application hosting,
limits an execution cycle to [10 hours](https://dhan.co/support/platforms/dhanhq-api/how-long-can-a-deployment-run/),
permits [external databases](https://dhan.co/support/platforms/dhanhq-api/can-i-connect-to-external-databases/),
and uses a [resource-based estimator](https://dhan.co/support/platforms/dhanhq-api/what-are-the-charges-for-deploying-my-algo-on-dhan-cloud/).
See also its [static-IP FAQ](https://dhan.co/support/platforms/dhanhq-api/is-a-static-ip-required-for-dhan-cloud/).
Evaluate it with the same recovery tests; do not assume a managed runtime removes
execution/accounting responsibilities. Do not introduce a second credential owner.

Provisional preference: implement a portable deterministic engine and paper mode
first, then compare a self-hosted pilot with Dhan Cloud using measured costs and
recovery behavior. No migration or hosting purchase is proposed without this evidence.

Dhan's [data subscription FAQ](https://dhan.co/support/platforms/dhanhq-api/how-to-access-dhan-api/)
lists ₹499 plus applicable taxes monthly. Actual account entitlement/waivers were
not checked. Budget separately for brokerage/charges, historical datasets, compute,
database, backups and monitoring. Do not trade to earn a subscription waiver.
Size hardware from measured workload; a dedicated 2-vCPU/4-GB class pilot is a
capacity hypothesis, not a requirement or a current price quote.

## 11. Test ladder and acceptance gates

[Dhan explicitly says its sandbox is not live paper trading](https://dhan.co/support/platforms/dhanhq-api/can-i-use-dhanhq-sandbox-for-paper-trading-with-virtual-money-and-live-market-data/).
Use it to test integration shapes/workflows where available. Maintain our own
live-data paper engine, with honest fill assumptions and no route to live order
submission. Do not share a live submission client with a nominal paper mode.

| Gate | Required evidence |
| --- | --- |
| Data | Dated identities, verified units, contiguous eligible bars, documented timing and explicit missing cases |
| Strategy | Frozen version, out-of-sample costed results, baselines, sensitivity/overfitting record and stated limitations |
| Orders | Timeouts, duplicate signals/events, partial fills, rejected stops, cancellation races and REST recovery all tested |
| Risk | Concurrent reservations cannot overspend; manual/account state reconciled; limits persist through restart |
| Failure recovery | Crash at every submission boundary; disconnect, token expiry, DB/disk failure and clock skew drills |
| Operations | Monitoring, credentials, egress, backup restore, incident procedure and deployment rollback exercised |
| Live-data paper | At least 20–30 representative sessions as an initial operations observation window; sufficient independent trades/regimes separately required |
| Restricted live | Explicit later authorization, broker readiness, minimum permitted exposure and a monitored validation plan |
| Scaling | Actual fill/slippage/costs and recovery remain within predeclared tolerances; no unresolved account differences |

Minimum invariants: no unknown state counted as flat; no duplicated live intent;
filled quantity reconciles to trades/positions; paper mode cannot call live order
endpoints; risk checks are not skipped after restart; stale data cannot create a
new entry. Broker outage tests cannot promise orders will execute during an outage.

## 12. Staged delivery backlog

Estimates are planning ranges, not a promise of elapsed completion. Paper/live
observation depends on trading sessions and strategy frequency.

| Stage | Deliverable | Rough engineering effort | Exit condition |
| --- | --- | --- | --- |
| 0 | Confirm instrument/style/capital/loss envelope; broker path and calendar/data requirements | 2–3 days plus broker response time | Written scope and acceptance checklist |
| 1 | Dated equity universe, recorder, data-quality report and candidate explorer | 1–2 weeks | Coverage and timing qualification on real data |
| 2 | One deterministic strategy spec; chronological backtest and robustness report | 1–2 weeks after usable data | Evidence supports paper testing or hypothesis rejected |
| 3 | Transactional intents, fake broker, paper execution/risk/reconciliation and operator UI | 2–3 weeks | Failure/recovery test matrix passes |
| 4 | Market-hours live-data shadow/paper operation | Initial 20–30 sessions; longer if sparse | Operations stable and evidence reviewed |
| 5 | Restricted live pilot after explicit approval and broker enablement | Several monitored weeks | Actual execution matches tolerances |
| 6 | Scale carefully; optional second strategy/options module | Evidence-driven | New scope passes the same gates |

Initial proposed backlog units: equity instrument/calendar service; quote/bar
recorder; candidate-ranking report; strategy registry; costed replay adapter;
execution ledger/state machine; fake/sandbox/live broker adapters with strong
environment separation; risk reservation; reconciliation; engine-control API/UI;
watchdog and incident journal. These are proposed modules, not existing files.

First useful release: **Indian stock discovery + evidence reports + live-data
paper engine**, visible in the current dashboard. Next release: reviewed execution
adapter and recovery controls, still disabled for live orders until authorized.
Do not start by connecting every existing chart annotation to a BUY/SELL request.

## Research boundary and unresolved inputs

User preference questions were sent: cash/ETF versus index-option priority, style,
capital and monthly budget. Until answered, the assumptions at the top remain.
No actual stock recommendation, strategy profitability result, broker entitlement,
current server capacity or personal regulatory eligibility is established here.

No upstream skill/package was installed or executed; no application code or project
execution policy changed. No credentials, authenticated broker requests, cloud deployment,
paid resources, orders or messages were used. This documentation-only work did
not rerun application tests. The current deployed analytics app remains unchanged.

## Implementation follow-up

The subsequent user-authorized first stage is now implemented locally: NSE cash
watchlist research, evidence briefs and persistent automatic paper simulation.
See [implementation, article review, tests and limits](STOCK_RESEARCH_PAPER_20261105.md).
That follow-up ran application tests; the research-only boundary above describes
the earlier planning turn. Real order execution and the remaining validation gates
are still future work. No deployment was performed for this first stage.

The next local increment adds [transactional decision recording and chronological
paper replay](EQUITY_DECISION_REPLAY_20261105.md), including same-path doubled-cost
sensitivity. This audits retained paper decisions; independent raw-data backtests,
holdouts and market-hours operational qualification remain incomplete.

The [stock lab release and continuing qualification plan](STOCK_LAB_RELEASE_20261105.md)
adds independent OHLC studies, chronological holdouts, cost sensitivities and
transactional daily operations evidence. Production source checks also corrected
the detailed-master trading-symbol field and the current closing-auction boundary.
The current pilot uses a limited continuous-session prefix, not an assumed full
exchange day. Live execution remains absent and the later acceptance gates remain.

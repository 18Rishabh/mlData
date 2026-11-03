# F&O Desk: architecture, research, and delivery plan

Research date: 2026-09-18. Scope: a personal NIFTY/BANKNIFTY/SENSEX analytics desk;
market data and decision support only. No order placement. This document separates
the target architecture from what each milestone actually delivers.

Delivery status: milestone 1 is implemented and live Dhan checks passed for all
three indices. Charts, multi-timeframe structure, calendar history and a local
SQLite archive have also been implemented. Tick streaming, distributed ingestion,
replay and strategy validation remain planned. See [current verification](three-index-verification.md)
and [three-index rules and research](professional-dashboard-research.md).
Interactive browser acceptance and a full-session soak remain pending.

## Product outcome

Answer: What is the market doing? Where is option positioning concentrated?
What evidence supports or contradicts a setup? Is the data usable?

The intended workflow is live indices -> charts -> option chain -> OI changes and
PCR -> IV/Greeks -> indicators -> candidate levels -> explainable bias -> alerts.
The score is an experimental rule output, never a probability of profit.

## Research: what established projects do

| Primary source | Pattern observed | Application here |
| --- | --- | --- |
| [NautilusTrader architecture](https://nautilustrader.io/docs/latest/concepts/architecture/) | Adapters, a data engine, shared state, and lifecycle management are separate components | Normalize broker messages at the boundary; keep analysis independent of broker APIs |
| [NautilusTrader message bus](https://nautilustrader.io/docs/latest/concepts/message_bus/) | Components communicate through typed data/events and subscriptions | Add internal publications when streaming arrives, with explicit ownership |
| [QuantConnect LEAN engine](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/algorithm-engine) | A common engine processes incoming data and updates analysis | Reuse pure analytics for live data and future replay |
| [QuantConnect consolidators](https://www.quantconnect.com/docs/v2/writing-algorithms/consolidating-data/consolidator-types/combining-consolidators) | Smaller bars can feed larger-bar aggregation | Build 5m/15m bars from normalized 1m bars, anchored to the Indian session |
| [TradingView Lightweight Charts](https://tradingview.github.io/lightweight-charts/tutorials/demos/realtime-updates) | Initial history is loaded once; current/new bars use incremental updates | Keep the chart instance stable; update bars without rebuilding the chart |
| [websockets broadcasting](https://websockets.readthedocs.io/en/stable/topics/broadcast.html) | Slow subscribers need an explicit buffering/backpressure policy | Bounded per-browser latest-state queues; disconnect/recover slow consumers |
| [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) | Delivery is at most once; disconnected subscribers lose messages | Pub/Sub is optional fan-out, not our historical record |
| [HTTPX async clients](https://www.python-httpx.org/async/) | Long-lived clients permit connection pooling | Reuse one async HTTP client per provider and close it at shutdown |

These are transferable engineering patterns, not claims about the private
architecture of commercial Indian trading platforms. We do not need to embed a
full trading engine to use them.

## Broker constraints and corrections

- [Dhan option-chain API](https://dhanhq.co/docs/v2/option-chain/) uses
  `UnderlyingSeg=IDX_I` for indices. `INDEX` is an instrument type in the candle
  API, not this exchange-segment parameter. The documented example uses ID 13.
- Resolve instrument identifiers from the [Dhan instrument list](https://dhanhq.co/docs/v2/instruments/).
  NIFTY/BANKNIFTY defaults must be verified rather than inferred from another broker.
- Dhan option-chain requests have a three-second per-unique-request limit.
  A lock plus success/error caching prevents simultaneous browser requests from
  bypassing that limit. One process owns ingestion; more API workers would defeat
  in-memory coordination and are not supported in the initial deployment.
- The [general Dhan limits](https://dhanhq.co/docs/v2/) are five data requests per
  second and one quote request per second. A provider-wide pacer spaces data
  requests, and a shared batched quote request covers both indices.
- [Dhan candles](https://dhanhq.co/docs/v2/historical-data/) are columnar arrays.
  Validate equal lengths, timestamps, finite OHLC, and ordering before analysis.
- [Dhan quotes](https://dhanhq.co/docs/v2/market-quote/) contain nested `ohlc` and
  potentially unusable last-trade timestamps. Fetch time is not exchange time.
- A successful funds call does not establish that a market-data request is valid.
  Preserve HTTP status and safe error categories; do not infer entitlement from
  generic SDK failures.
- [Docker Compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
  does not apply changed container environment variables. Recreate the backend
  after changing root `.env`: `docker compose up -d --force-recreate backend`.

## Architecture decision

Use a **modular monolith**: React + FastAPI/asyncio, one market-data owner,
in-memory latest state, PostgreSQL for history when milestone 4 lands, and Redis
only when a measured need for cross-process fan-out exists.

```mermaid
flowchart LR
    REST[Broker REST: chains / history] --> A[Provider adapters]
    WS[Broker WebSocket: quotes] --> A
    A --> N[Typed data + timestamps + validation]
    N --> S[Shared latest state / request coordinator]
    S --> E[Pure indicator and assessment engine]
    E --> D[Versioned dashboard snapshot]
    D --> API[REST snapshot + browser stream]
    API --> UI[React + incremental charts]
    N --> Q[Bounded persistence queue]
    Q --> DB[(PostgreSQL)]
    DB --> R[Replay clock]
    R --> E
```

The diagram is the target. Milestone 1 implements REST coordination, validated
models, analysis gating, and the single-snapshot UI. Streaming, charts, and
persistence are separate delivery milestones.

### Module boundaries

- `core`: environment settings, typed failures, time conventions.
- `models`: normalized API contracts; missing values are nullable, not zero.
- `services/providers`: Dhan, Upstox, mock; no UI or trading logic.
- `services/cache`: per-key request deduplication, TTL, error cooldown, counters.
- `services/dashboard`: one coherent market/options/alerts response per refresh.
- `services/analysis_engine`: deterministic calculations and explicit evidence.
- `api`: validation, HTTP status mapping, response schemas, lifecycle wiring.
- `frontend`: cancellable requests, clear data health, presentation only.

### Time and data contracts

Store instants in UTC; display and define sessions with Asia/Kolkata semantics.
Record source time separately from receive time, and expose when source time is
unknown. Do not label an old quote fresh because it was fetched just now.
Candles have an explicit start time; closed-bar calculations must not silently
overwrite an earlier minute with a newer tick. Histories are sorted/deduplicated.
Session VWAP requires valid traded volume from an explicitly identified instrument.
Do not synthesize index VWAP from zeros or substitute futures without labeling it.

OI change in a broker chain is against the broker's previous-OI baseline (normally
previous day); it is not automatically the change in the last five seconds.
Positive OI change alone does not identify writing. Show observations before
introducing a separately validated price/OI classification model.

All components of a dashboard share one snapshot ID. This is a coherent assembly
of separately timestamped sources, not a claim of an atomic exchange snapshot.
Required stale/missing inputs suppress the score and directional alerts.

### High-performance principles

1. Fetch once per instrument/expiry cadence; browser count must not multiply work.
2. Pool network connections. Async REST avoids tying up threads in blocking SDK calls.
3. Bound concurrency, payload sizes, request duration, and queue length.
4. Separate quote cadence (fast) from chain cadence (>= broker limit) and candles
   (roughly once per minute). Do not poll all resources at tick frequency.
5. Compute once and share results. Recalculate derived state only when inputs change.
6. When streaming arrives, coalesce disposable UI states, never silently discard
   records needed for durable history. Surface persistence overflow as a gap.
7. Optimize from measurements: request counts, cache hits, latency percentiles,
   source age, reconnect count, queue depth, persistence lag, event-loop lag.
8. Pin dependencies and test with recorded/synthetic broker-shaped fixtures.

No Kafka, Kubernetes, microservices, GPU, or Rust rewrite is justified by two
indices and a personal dashboard. Revisit separation only when profiling reveals
CPU pressure, ingestion needs an independent lifecycle, or multiple users/workers
require a single shared feed owner.

## Delivery milestones and acceptance gates

### 1. Correctness and coherent snapshots — implement first

- Fix Dhan segment, defaults, expiry validation, nested quotes, and columnar bars.
- Use async REST with safe HTTP errors, timeouts, pooled connections, and cooldown.
- Normalize optional values, IV and Greeks; preserve missing previous OI.
- Add a shared `/api/v1/dashboard/{symbol}` endpoint and snapshot IDs.
- Route legacy market/options/alerts endpoints through the same coordinator.
- Add source/receive timestamps, quality issues, unavailable indicators, and
  score suppression when freshness/history cannot be established.
- Repair RSI behavior for flat/short series; specify Wilder smoothing.
- Replace overlapping UI timers with cancellable sequential refreshes; remove
  stale symbol races, show timestamps/health, label experimental scores.
- Add regression tests for broker fixtures, concurrent requests, stale inputs,
  failed responses, expiry rollover, null data, and API status mapping.

Acceptance: offline tests pass; frontend builds; both mock indices render;
concurrent requests share one refresh; a failed live request never returns mock
data; no private credentials appear in outputs. Live market-session acceptance
remains explicitly pending until verified with valid account access.

### 2. Dhan streaming and browser delivery

- A lifecycle-owned Dhan connection; subscribe both indices, parse documented
  binary messages, and maintain quote source/receive times.
- Heartbeat, jittered capped reconnect, re-subscribe, reconnect backfill, shutdown.
- Share the stream across browser tabs; keep option chains on throttled REST.
- Browser SSE for one-way snapshots (WebSocket only if bidirectional subscription
  needs justify it); initial REST snapshot followed by monotonic revisions.
- Queue at most the latest disposable state per slow browser; recover via snapshot.

Acceptance: recorded packet tests, forced disconnect/recovery tests, no duplicate
subscriptions, no unbounded queue growth, stale state visibly suppresses signals.

### 3. Charts and richer analysis

- Lightweight Charts candlesticks, 1m/5m/15m, crosshair and history loading.
- Exchange-session anchored bar aggregation; explicitly mark incomplete bars.
- Display IV, delta/gamma/theta/vega, and missing-data states.
- Candidate levels with distances, concentration, and change history; avoid calling
  the global maximum-OI strike guaranteed support or resistance.
- Versioned score components, prerequisites, and explanations; optional volume
  proxy only after instrument selection and clear UI labeling.

Acceptance: deterministic OHLC aggregation fixtures, chart update tests, browser
symbol switching and reconnect checks, indicator comparison against reference data.

### 4. Persistence and replay

- PostgreSQL migrations and tables: instruments, candles, chain_snapshots,
  chain_rows, assessment_snapshots, alert_events, ingestion_gaps.
- Candle unique key: provider/instrument/interval/start_time. Chain rows use
  snapshot_id/expiry/strike/side. Include schema and analysis versions.
- Batch writes outside the quote-processing path, bounded queue, visible failures.
- Retention: start with 30 days of chain snapshots and 180 days of candles;
  measure storage before committing to longer retention or partitioning.
- Replay reads the same normalized models with a simulated clock; no future data
  may enter a historical assessment. Persist events needed to reproduce decisions.

Acceptance: restart preserves history; duplicate ingestion is idempotent; a replay
produces the same assessment for the same inputs/version; gaps are discoverable.

### 5. Alerts and paper-trading evaluation

- Transition-based alert events with stable keys, deduplication, cooldown, and
  expiry/session reset. UI observations are not yet an alert delivery service.
- Paper journal with observed entry/exit, slippage assumptions, fees, and outcome.
- Evaluate out-of-sample across expiry/non-expiry and trending/ranging sessions.
- Report false positives, drawdown, sample size, and data exclusions; do not tune
  a score to a small favorable sample or present it as a win probability.

Acceptance: reproducible paper results and alert histories, not a profitability
promise. Live execution requires a separate future scope and risk design.

## Performance targets (proposed, not measured guarantees)

| Metric | Initial target / validation |
| --- | --- |
| Warm cached dashboard API | p95 <100 ms locally over 1,000 requests; report payload size |
| Shared refresh | 50 concurrent same-symbol requests cause one provider refresh |
| Dhan chain cadence | no duplicate unique request inside three seconds, including errors |
| Quote to browser after milestone 2 | p95 <500 ms under recorded-feed load, excluding broker delay |
| History/UI memory | bounded windows; 10,000-point chart test before increasing limits |
| Stability | one full market-session soak with freshness and reconnect metrics |

Cached-response benchmarks exclude broker latency and are not live-feed speed claims.

## Operational rules and open decisions

- Root `.env` owns runtime settings; `backend/.venv` owns Python dependencies.
- Use one backend worker until ingestion ownership is externalized.
- Liveness and data readiness are separate; an HTTP server can be up while its
  provider is unavailable. Protect remote deployments before exposing diagnostics.
- Never print broker tokens or raw authorization URLs. Preserve safe status/code
  diagnostics instead of blindly exposing response bodies.
- No automatic live-to-mock fallback. Mock must always be labeled.
- Confirm instrument IDs, account data access, timestamp semantics for indices,
  holiday/special-session calendars, and whether a futures volume proxy is desired.
- Existing working-tree changes are preserved; this plan does not require a reset,
  a deployment, a purchase, or changing private credentials.

# Stocks & paper: first implementation, 5 November 2026

Current update: these features are now deployed with the [stock lab release](STOCK_LAB_RELEASE_20261105.md). Its current continuous-session policy, v2 models and verification supersede the initial local-only status and clock assumptions below. Real execution remains absent.

Status: **implemented and tested locally; not deployed**. The production clear-chart release is unchanged. Real order execution remains absent. This is the first stage of the [autonomous trading roadmap](AUTONOMOUS_TRADING_PLAN_20261105.md), not completion of its live-execution stages.

Follow-up: [decision recording and chronological replay](EQUITY_DECISION_REPLAY_20261105.md) now adds a transactional hash-linked journal and doubled-cost comparison. Its updated test counts and limits supersede the earlier counts below. Raw-bar historical backtesting remains a separate qualification step.

## Use it

Open **More → Stocks & paper**, or `?view=stocks`, in a frontend built from this source. This page is independent of the selected NIFTY/BANKNIFTY/SENSEX index. Existing **Paper Trading** remains the offline report viewer.

1. Enter 1–10 unique NSE cash symbols and select **Load research**. The initial five symbols are editable examples, not recommendations. Opening the page alone does not fetch equity research.
2. Read each candidate's supporting evidence, blockers, timestamps, spread and turnover. Expand its research checklist. Export its JSON brief to keep the observed inputs and unanswered questions.
3. For automatic virtual trading, review all capital, risk, position, liquidity and cost assumptions. Confirm today's regular session and the simulation assumptions before starting. The initial numbers are illustrative and require review.
4. Watch virtual positions, pending intents, cash, marked equity and events. Pause cancels pending entries while continuing to monitor positions. Request paper exits waits for later qualifying observations; it cannot guarantee immediate closure.

Research requires the existing Dhan data provider and account data entitlement. Unsupported providers and missing data produce explicit unavailable states; there is no mock-data fallback. Cloud remains the sole existing token-renewal owner. This change adds no credential setup or renewal process.

## What is implemented

The read-only [equity data adapter](../backend/app/services/equity_data.py) resolves NSE E/EQUITY/EQ instruments from Dhan's public detailed master, rejecting conflicting identities. It hashes the master and records the verified date. A bounded watchlist, shared provider pacing, request coalescing and caches limit load: research snapshots 10 seconds, intraday history 60 seconds, daily history and instrument identities one hour. Errors are sanitized. Daily and 5-minute data are requested sequentially, followed by a batched quote, so slow history requests do not age the final quote unnecessarily. These are cache intervals, not guaranteed publication latencies.

The instrument master now has its own bounded cache and failure cooldown, shared across all watchlists; unrelated snapshot keys cannot evict it. Parsed NSE EQ identities are capped at 20,000, selected copies retain the master hash/date, and a day change requires a fresh master. Only one browser research refresh is admitted at a time. Extra requests receive unavailable data rather than building a refresh queue. Scheduled paper observations have separate cache capacity and block new browser refreshes while waiting or running; they can still wait for one already-active refresh and upstream latency. This bounds queued browser work, not guaranteed market-data latency or a general HTTP flood defense. These security changes are local only until deployed.

The deterministic [research module](../backend/app/services/equity_research.py) excludes forming bars. It computes SMA-seeded daily EMA20/50, a 20-daily-bar price change, an approximate mean close-times-volume turnover, and two-sided spread. Missing volume stays unavailable. Current-day daily candles are excluded. A daily close above EMA20 above EMA50 contributes 40 points, positive 20-bar change 25, and the opening-range condition 35. This fixed heuristic is not a calibrated probability, valuation or proven stock-selection edge. Critical data blockers withhold the score.

The opening-range hypothesis uses the first three complete 5-minute bars from 09:15 IST, then the earliest two consecutive strict closes above that range's high. Current-session gaps block confirmation. The identity must be verified today; quote receipt and last trade must each be no more than 15 seconds old, and the most recent complete 5-minute bar no more than 180 seconds old. Future timestamps are rejected. Daily warmup requires at least 50 bars and a latest date within seven calendar days; this does not prove complete exchange-session history.

The [paper engine](../backend/app/services/equity_paper.py) runs in the backend every 15 seconds, independently of the browser. It has no broker-order client. It is dormant until explicitly configured. It only polls its read-only source during regular weekday 09:15–15:30 IST, and retains unresolved positions outside that window. This is not an exchange-holiday or special-session calendar.

Paper rules:

- Cash shares, long only, one fixed strategy version, whole-share sizing, no leverage. Entry requires all technical conditions, configured turnover and spread limits, and current evidence.
- Startup establishes a per-symbol closed-bar baseline. Already visible signals do not replay. Each instrument's earliest signal gets at most one attempt per session; rejected attempts are recorded rather than chased.
- An intent atomically reserves virtual cash, risk and position capacity. Quantity is limited by per-entry risk, remaining daily risk including open/pending positions, funded cash and position concentration. A planned stop is not a guaranteed loss limit.
- A fill needs a later quote, within the 90-second intent lifetime, with the same identity, intact evidence, acceptable spread, enough displayed ask quantity and an assumed slipped ask within the fixed intent limit. The model uses all-or-none fills.
- Stop is the opening-range low; target is twice the initial price risk. New entries stop at 15:10; sampled session exits begin at 15:20. Stop/target checks use observed slipped bids, not inferred intrabar touches. Exit quantities require sufficient displayed bid depth.
- Exit quotes must be later than entry and, for a manual request, later than that request. A cached entry quote cannot immediately close itself. Missing/stale/insufficient-depth observations leave positions unresolved, their liquidation mark unavailable and new risk blocked.
- Costs and slippage are explicit basis-point assumptions. A daily marked-loss breach latches a halt and cancels pending entries. An unavailable mark is not zero profit/loss. Later price gaps can exceed assumed losses.
- Process restart or a processing gap over 90 seconds discards pending intents and establishes a new baseline; open positions persist. A generation check prevents an old in-flight observation from updating a replacement run.

SQLite stores the account and observation update in one transaction. The database is `equity-paper.sqlite3` alongside the configured snapshot database, with no existing database replacement. Persistence requires a configured snapshot path. Observations retain at most 10,000 records and seven days; current-run events and closed-trade details retain the last 200 each. Prior runs are archived before explicit new virtual accounts, with the last ten summaries exposed. Run archives are not automatically deleted. This bounded log is not a complete historical tick recorder or regulatory execution ledger.

Paper mutation endpoints require an exact same-origin request and the custom `X-Desk-Paper` header. They are local paper controls, not a separate user-account authorization system. Existing deployment access controls still matter. No broker funds, holdings or order endpoints are accessed.

## Review of the requested article

The [Medium article](https://medium.com/@hii_mohit/7-claude-skills-that-turned-me-into-a-stock-research-analyst-896762217d8d) presents seven skill choices. Their useful role here is structured company research; installing them would not establish a profitable execution system.

| Article item | Application to this project |
| --- | --- |
| financial-analysis | Verified financial inputs before valuation models |
| equity-research | Dated earnings notes and an explicit investment thesis |
| InvestSkill / us-stock-analysis | Research workflow ideas requiring Indian-source adaptation |
| stock-analyzer | Technical evidence to review against independently defined rules |
| Daloopa | Source-linked financial figures, subject to actual coverage and access |
| stock-analysis | Structured questions rather than unexplained buy/sell output |
| skill-creator | Reusable research instructions, not evidence of trading performance |

Primary documentation checked: [Anthropic financial-services plugins](https://github.com/anthropics/financial-services) describes financial-analysis and equity-research workflows; [Daloopa's plugin](https://github.com/daloopa/daloopa-plugin-claude) describes source-linked financial data and its account requirements. These do not establish complete Indian filing coverage. The community packages were not all audited, installed or executed.

Implemented adaptation: a company-quality, earnings/cash-flow, bear/base/bull and thesis-risk checklist, plus an exportable evidence brief. Financial statements, valuation and target prices remain explicitly unavailable until verified source figures and assumptions exist. No AI call is in the signal or paper-fill path. No upstream package, paid connector or automatic skill installation was added.

Data contracts checked against Dhan's official [instrument master](https://dhanhq.co/docs/v2/instruments/), [market quotes](https://dhanhq.co/docs/v2/market-quote/) and [historical data](https://dhanhq.co/docs/v2/historical-data/) documentation.

## Validation and practical limits

- 349 backend tests pass, including closed-bar timing, missing versus zero, malformed identity/data, stale/future observations, cash/risk reservations, restart recovery, duplicate prevention, depth/limit/exit rules, persistence, sanitized failures, same-origin controls and no overnight broker polling.
- 62 frontend unit tests and 123 server-render checks pass. Production build passes with the existing bundle-size warning.
- New intercepted Chrome checks pass at 1366, 390 and 320 pixels: research refresh, checklist/export, explicit start/pause/exit controls, persistent-state reload, unavailable marks, no overflow and no runtime errors. Existing workspace checks pass all 24 page/width combinations; synthetic option-fixture duplicate-key warnings remain.
- Test data and transports are synthetic/mocked. No authenticated broker request, market-hours feed check, actual account entitlement check, live fill or profitability validation was performed. Browser tests sent no real orders or external mutations.

REST receipt and last-trade age do not establish an independent order-book timestamp. Displayed size is not an execution guarantee. This simulator has no queue, partial fills, intrabar path, actual market impact, complete Indian tax schedule, corporate-action adjustment, surveillance restrictions, sector/benchmark ranking or verified fundamental database. It does not prove an executable edge.

The next stages remain recorded historical data, chronological costed replay, market-hours paper observation and independent risk review. Live execution additionally needs broker-specific enablement, current regulatory checks, a separate order lifecycle/reconciliation engine, partial-fill/timeout/restart tests, hard external controls and an explicitly authorized limited rollout. None of these gates is satisfied merely by the passing application tests.

Local build output is ignored under `.verification/stock-research-build`. Its current HTML references `index-B79oORdH.js` and `index-Cr9Hwzb8.css`; older assets can remain in that directory. A future release must package current HTML references and deploy the backend as well as the frontend, preserving cloud environment, renewal ownership and persistent volumes. This turn performs no deployment.

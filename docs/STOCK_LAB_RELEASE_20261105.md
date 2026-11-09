# Stock lab: implementation, release and qualification plan

Follow-up: the [historical data-quality audit](STOCK_DATA_AUDIT_20261105.md) is now deployed as `stock-audit-20261105T035746Z`; it updates the relevant backend and frontend files from this release while preserving the strategy and pilot-window rules.

5 November 2026. **Deployed and production tested.** This release extends [stock research and paper trading](STOCK_RESEARCH_PAPER_20261105.md) and [decision replay](EQUITY_DECISION_REPLAY_20261105.md). Real order execution remains absent.

## How to use the workspace

Open **More → Stocks & paper**. Three numbered controls open one workspace at a time; the page guide also opens and focuses the matching section.

1. **Inspect stocks:** load a small NSE cash watchlist, review supporting observations and missing inputs, expand the company checklist, or export a brief. These remain research heuristics rather than stock recommendations or calibrated probabilities.
2. **Test historical evidence:** choose one symbol and completed date range, fetch Dhan history or open a dataset JSON, review assumptions and reserve the last N declared sessions before running. The example settings are illustrative. The form collapses after a successful run and the results come into view. Changing inputs clears the old report and consent. Save the dataset and report for reproducibility.
3. **Monitor paper trading:** configure a dated virtual session explicitly, monitor positions and marks, pause or request exits, and review market-hours evidence. Advanced recording/replay/download controls are grouped under **Replay and export evidence**. This release does not start a paper account automatically.

The historical results compare earlier development sessions, later holdout sessions and the same holdout under doubled fee/slippage assumptions. The outcome chart stops at the first unknown session. Use **Inspect a session** to see coverage, setup knowledge time, entry, observed exit model and unresolved outcomes. Evidence and model limitations stay alongside the numbers. Desktop and phone layouts use readable cards, accessible native disclosures, explicit labels and keyboard-operable controls.

## Independent historical-data workflow

The current version uses the explicit `cash-continuous-prefix-v1` policy: 09:15–15:15 IST, 72 five-minute bars, entry cutoff 15:00 and modelled exit 15:05. This is a deliberately limited continuous-session prefix for every cash symbol, including non-CAS instruments whose market can continue later. It does not classify historical CAS membership or imply a complete exchange session.

Live-source testing found 72 bars per available TCS date, ending at 15:10. The current [NSE CAS page](https://www.nseindia.com/static/products-services/closing-auction-session) confirms that eligible cash stocks transition to the closing auction at 15:15. The old 15:20 exit and 75-bar expectation were therefore superseded. Models are now `nse-cash-orb-bars-v2`, `nse-cash-orb-paper-v2` and `sampled-rest-paper-v2`. Old recordings cannot silently replay under these changed rules; older paper strategies pause entries for review, and legacy observation summaries are excluded from the current policy count. Clients must explicitly send the current policy when accepting assumptions.

The real public master also demonstrated that `UNDERLYING_SYMBOL` contains the trading ticker while `SYMBOL_NAME` contains a company name. Mapping now uses that actual field, with a regression test using the public TCS row shape. Mock-only contract testing did not establish this; the production data check caught it and the correction was deployed.

The new [bar engine](../backend/app/services/equity_backtest.py) consumes `equity-bar-study-v1` raw daily and five-minute OHLCV. It does not replay precomputed candidate scores or use the paper decision journal as its historical input.

- One NSE EQ instrument with symbol, security ID and ISIN; source classification required. Bounds: 300 daily bars, 3,000 five-minute bars, 2–35 declared weekday sessions within 60 calendar days. Dates must be completed before today in IST. Ordered unique timestamps, finite positive OHLC, valid ranges and nonnegative-or-missing volume are checked.
- Dhan download accepts at most 45 calendar days and an exclusive end date no later than today. It fetches earlier daily warmup and five-minute history using the existing data client and pacing. Historical requests are single-flight and do not use the live paper observation lock. Source failures have no mock fallback.
- Dhan's official [historical-data contract](https://dhanhq.co/docs/v2/historical-data/) documents daily/intraday OHLCV, daily non-inclusive end dates and a 90-day intraday request ceiling. This application uses the smaller 45-day bound and clips intraday bars to the requested date interval.
- Prior completed daily close must exceed EMA20 above EMA50, with positive 20-bar change and configured mean turnover. The engine seeds EMAs with an SMA and excludes the session's own daily close. Insufficient/old daily history or missing required volume makes session outcomes unavailable, rather than a zero return.
- First three completed five-minute bars from 09:15 form the range. The earliest two consecutive strict closes above its high establish one attempt. Entry uses the next bar open, with assumed slippage. Entry is rejected if the opening price no longer preserves the range/stop relationship. No new entries from 15:00.
- Size is whole shares, bounded by fixed session capital, concentration and planned risk including assumed fees and stop slippage. Capital resets for each independent session; this is an outcome study, not a compounded portfolio account.
- Stop is the opening-range low; target is twice the entry-to-stop price distance. Gap below stop uses the worse open; favorable target gaps receive no improvement beyond the target. A bar touching both levels gets the stop first. Intrabar outcomes report a closing knowledge bound and unknown exact time, rather than an invented fill timestamp. Pilot exit uses the 15:05 bar open, before the closing-auction boundary.
- Missing five-minute bars stop further entries for that instrument/session. An open trade encountering a gap remains unresolved; later bars do not fabricate an intraday exit. Missing declared sessions remain unavailable. Closed-only P&L is distinguished from complete-session net outcomes.
- Coverage checks apply to the 72-bar pilot prefix. Later continuous bars from non-CAS instruments are outside this study's decision window, not missing bars to fill. No closing-auction quote is used to mark or exit a paper position. A next-bar-open historical fill is an assumption and may not be achievable after actual publication/processing delays.
- The last configured N declared sessions are separated chronologically; there is no parameter search. Repeated tuning/inspection can compromise an untouched holdout. The report includes dataset and fixed-spec hashes, source classification, coverage, development/holdout metrics and doubled-cost holdout sensitivity.

This bar model lacks historical spread/depth, order queues, partial fills and full market impact/tax treatment. It is deliberately labelled separately from the sampled-quote paper model. Current master identity does not establish historical identity validity. Dhan adjustment policy, corporate actions and a verified exchange calendar remain unqualified. Weekdays are candidate sessions, not proof that the exchange traded. Imported source assertions are unverified. A currently selected stock has survivorship/selection bias.

Consequently the result is always `UNQUALIFIED_RESEARCH`, or `SYNTHETIC_TEST` for fabricated data, and `live_execution_qualified=false`. A favorable return does not pass execution readiness.

## Market-hours operational evidence

The [qualification module](../backend/app/services/equity_qualification.py) updates a daily summary in the same transaction as each paper observation. The summary survives the seven-day raw-journal retention and retains 90 days of dated evidence. No old journal is silently promoted into a verified historical session.

A full pilot-observation window currently requires one account to have observations starting by 09:20, continuing through at least 15:05 IST, at least 1,400 observations, at least 99% passing the limited fresh two-sided quote checks, no gap exceeding 45 seconds and no recorded clock regression. A complete watchlist must be present. Summaries expose unavailable inputs, gaps, recovery baselines and missing independent book timestamps. These checks assess a retained observation window, not actual execution quality.

The initial operational target is 20 representative dates. Multiple partial runs on one date are not combined into an artificial full session. The UI never marks live trading qualified, even when this observation count is reached. Raw journals should be exported for independent review before pruning; daily aggregates cannot reconstruct every decision.

## API and resource boundaries

- `POST /api/v1/equities/history`: explicit symbol/start/exclusive-end request, existing Dhan data client only.
- `POST /api/v1/equities/backtest`: bounded dataset and assumptions; 4 MiB request cap, no arbitrary code or file path, one study at a time per application instance. Computation runs outside the event loop. Results are not persisted as paper accounts.
- `GET /api/v1/equities/paper/qualification`: reads retained observation summaries; no source refresh.
- Mutation/compute controls use the existing same-origin/custom-header checks. They do not create a multi-user authorization system.

A concurrent hardening change now shares the bounded instrument-master cache across watchlists and isolates/prioritizes scheduled paper refreshes. It is preserved in this release and covered by the full backend suite. Development database Compose hardening remains separate and is not deployed to the existing systemd host. No new package, paid connector, broker-order client, token owner or credential setting is introduced.

## Verification and deployment

Local verification: 385 backend tests, 66 frontend unit tests, 131 server-render cases and a production build pass. Existing bundle-size warning remains. Browser checks at 1366/390/320 cover progressive navigation, real component data loading with intercepted transports, fixed holdout assumptions, session selection, research/report downloads, replay controls, missing values, readiness, no overflow and no runtime errors. Fixture outcomes are fabricated and are not strategy evidence. Screenshots reviewed at desktop and phone widths.

Production preflight confirmed a healthy service, cloud renewal ownership/enabled state, no pending token persistence, running news/context services and no unrelated backend source mismatches. The reviewed rollback-safe deployment packages nine backend Python files plus only the three current HTML-referenced frontend files. It preserves the private environment, existing SQLite files, service configuration and older immutable assets. A backend restart is required for the new routes/worker; the worker remains dormant without an explicitly configured paper account. Production verification and release identifiers are appended after rollout.

Final release backup: `/opt/index-desk/releases/stock-lab-20261104T212325Z` (UTC release time). Current frontend references `index-DnJR9x2S.js` and `index-JpEtzSqq.css`. Twelve deployed file hashes and HTTP-served frontend hashes match. Environment bytes/metadata/inode and existing database identities were preserved; no environment write exists in the deployer. Final postflight: service/health/news/context healthy, cloud renewal owner/enabled true, persistence pending false, failure kind null. The paper worker is available, **no virtual account is started**, live execution remains false and operational evidence is **0/20 dates**.

Real-data smoke test through the deployed API and an isolated production Chrome browser retrieved 140 daily bars and 1,296 five-minute bars for TCS over 8 October–4 November. The v2 prefix contains 18 complete observed data sessions from 20 declared weekday candidates. The source did not supply 20 October or 4 November; those dates stay unavailable and are not automatically labelled holidays. This sample is inspected development/QA evidence, not an untouched validation set. Complete-period net outcomes are withheld when a declared session is missing. No profitability qualification is claimed.

The real production UI passed 1366/390/320 layouts, one expanded workspace, off-hours blocked research, data loading, the v2 historical report, interactive session selection, readiness/no-account state and no horizontal overflow. Exact released JS was observed. No uncaught runtime errors or unexpected mutations; the isolated test blocked all state-changing actions except the two stateless history/study requests. Real paper controls were not activated. Shared integrated-browser pointer/download instrumentation had limitations; its download event was not verified. Independent Chrome export checks passed against intercepted fixtures. Screenshots of the actual production mobile/desktop study and paper panel were inspected.

Ignored operational evidence: `.verification/stock-lab-deploy-result.json`, `stock-lab-postflight.json`, `stock-lab-real-check.json`, `stock-lab-production/results.json`; scoped runner `.verification/deploy_stock_lab.py`. Earlier releases at `stock-lab-20261104T205837Z` and `stock-lab-20261104T211009Z` were superseded by the master-field and versioned session-policy corrections. Rollback preserved environment/data and older immutable assets throughout. No synthetic message, new paid service, token-owner change, commit or push was performed.

## Next work and acceptance gates

1. **Data qualification:** retain real source datasets with capture hashes, verify the exchange-session calendar, adjustment/corporate-action treatment and historical identity. Review missing sessions before interpreting returns. Expand beyond one manually selected symbol only with a dated universe to expose survivorship bias.
2. **Independent strategy review:** freeze the hypothesis and settings, reserve genuinely later data, compare baselines and predeclare cost/liquidity sensitivities. Require enough independent trades/regimes; eight synthetic sessions or a small live-data sample cannot establish an edge.
3. **Real-session paper observation:** explicitly configure a virtual session before new setups, keep the server running through regular market hours, export evidence, investigate every gap/stale interval and check restart recovery. Accumulate representative dates; the application cannot manufacture elapsed market sessions during deployment testing.
4. **Operations qualification:** exercise backup/restore, process interruption, token handoff, disk/data failures and an independent watchdog. Summaries and UI health alone are insufficient.
5. **Future execution stage:** broker-specific enablement and current rules, a separately reviewed order lifecycle/reconciliation adapter, partial-fill/timeout/cancellation/restart tests, durable risk controls and explicit later authorization. No live-order implementation or activation is included in this release.

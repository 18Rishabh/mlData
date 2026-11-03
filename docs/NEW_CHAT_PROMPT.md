# Copy into a new coding-assistant chat

Continue Index Desk in D:/mlData/mlData.

Read docs/SESSION_HANDOFF.md first (latest entries supersede older milestones), then AGENTS.md, README.md, research/paper/README.md and docs/LOCAL_BROWSER_QA.md. Follow plan -> analyse -> implement -> test.

Current state:
- DEPLOYED (25 Sep): options buying watch in current/recorded assessments and existing Telegram events; nearest ATM CE/PE/WAIT with OI/Greeks/indicative-premium concerns. Market-hours postflight had fresh data and WAIT on all three indices. See docs/OPTION_BUYING_WATCH.md.
- DEPLOYED (25 Sep): persistent sanitized renewal-attempt history. Broker rejection cause remains unresolved; auto-renewal unverified. Current token due 26 Sep 06:12:27 IST, expiry 08:12:27 IST. See docs/DHAN_RENEWAL_RCA.md and latest handoff.
- DEPLOYED (24 Sep): explicit signal-quality panel and separate closed-bar breakout-retest status; existing Telegram alerts include quality context. No new retest alert category or changes to score weights/thresholds. Synthetic validation only; live behavior unobserved at premarket postflight. See latest handoff.
- DEPLOYED (24 Sep): option-strike beginner guide uses the automatically fetched broker chain. User requires automatic ingestion only. NSE reports/CSV imports were removed after local/cloud fetches timed out; do not deploy those prototypes. See docs/NSE_CONTEXT.md.
- DEPLOYED (24 Sep): broader market evidence scoring, early closed-1m watches, 15m indicator alerts, UI/Telegram context and synchronized price/momentum panes with historical crossover explanations. See docs/MARKET_ASSESSMENT.md and docs/CROSSOVER_REVIEW.md.
- Analytics and Paper Trading report viewer are deployed at https://index-desk.tailacb64c.ts.net/.
- Paper Trading imports offline JSON reports only. It has no simulated Buy/Sell controls, continuous runner or live portfolio. Demo reports are SYNTHETIC, not performance evidence.
- Local research implements dated master capture, bounded opt-in Dhan recording, overnight equity accounting and deterministic NIFTY opening-range replay. These are NOT running in production.
- One public master is archived locally; new recorder has zero live quote packets. Dhan Full packets document last-trade time, not separate book time. Never substitute last-trade/receipt time for book freshness or backdate today's master.
- Last validation: 37 paper tests, 34 frontend tests, 45 SSR cases, build and real headless Chrome checks at 1366x900, 390x844 and 320x740. Touch is emulated. Playwright works despite unavailable built-in browser tools; see QA instructions.
- Indicator events and exact-option charts are deployed; Telegram monitors index indicator events, not an option watchlist. Crossover risk/evidence analysis is deployed; see docs/CROSSOVER_REVIEW.md and docs/INDICATOR_SIGNALS.md.
- Deployed assets: index-C_ct7tB5.js / index-Dlt1GA1J.css. Deployment and rollback details are in the handoff.

First verify cloud health, alert monitoring and sanitized renewal status read-only. Automatic renewal was still unverified: last_renewed_at null, no auth error, scheduled eligibility 24 September 2026 at 06:36:29 IST. Treat this as a historical observation, not current status.

Next priority: make meaningful recorded-data paper trading possible. Resolve documented book-timestamp coverage, validate live capture and source tick units, obtain authentic dated metadata and bar availability times, then evaluate the deterministic strategy against real recordings with costs/slippage. Identify external blockers clearly; do not fabricate missing data, select real capital/risk limits or imply profitable results. Keep the existing report workflow beginner-friendly. User has been shown More -> Paper Trading -> import strategy.synthetic.report.json and understands it is only a demo viewer.

Preserve dirty/untracked work and generated-file boundaries. Never expose credentials, .env contents, private keys or token-bearing URLs. Cloud is the sole renewal owner. Preserve production environment, persistent volumes, alert thresholds and freshness checks. No live orders, local renewal or Telegram tests.

Implement/test locally first. Deploy only on a NEW explicit deployment request, not historical authorization. Distinguish implemented, tested and deployed work; update docs/SESSION_HANDOFF.md with results and remaining blockers.

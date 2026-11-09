# News and Stocks & paper usage guides

Deployed frontend release: `usage-guides-20261105T042722Z`. This release adds help and navigation; it does not change research rules, paper settings, broker access or Telegram delivery.

## News

Open [News & market events](https://index-desk-oracle.tailacb64c.ts.net/?view=news), then How to use news. The reading-order link also opens and focuses the guide. Its three steps are choose a question, verify publication time/source, then compare with market evidence.

Four working shortcuts choose Market risks, Company results, Official announcements or Upcoming events & filings. Each clears old stock/topic/keyword/High watch filters and restores India-first coverage while selecting the corresponding view. Keyboard focus moves to the view selector. The guide explains title-only search, combined filters, limited stock matching, and how ordinary Reset filters differs from choosing a new view.

Expandable sections explain attention versus expected return, headline direction, unscored/historical states, discovery-time price comparisons, date-only notices, cached feeds, EOD context and external calendar links. Direct evidence links open and focus Feed health, dated context and Telegram status. Feed/context links return from the external-source view to Today so their target exists. Missing feed/delivery responses show an unavailable placeholder rather than invented health. Telegram monitoring/API acceptance is distinguished from human receipt; page filters do not configure the bot. Help actions cannot enable Telegram or send a message.

## Stocks & paper

Open [Stocks & paper](https://index-desk-oracle.tailacb64c.ts.net/?view=stocks), then How to use Stocks & paper. Three shortcuts open and focus the matching workspace without loading broker research, fetching historical data or starting paper.

The guide covers comma-separated watchlists, research supports/blocks, score limitations, company checklist and exports. Historical instructions explain the exclusive end date, data-quality audit, illustrative assumptions, later holdout, doubled costs, unknown P&L, session inspector and report export. Paper instructions explain that the watchlist input is shared with new-session configuration, today's IST date and independent holiday check, virtual risk/cost limits, two explicit confirmations, pilot hours, startup/recovery baselines and the server worker's dependence on source/server availability.

Pause stops entries and cancels pending intents while retaining monitored positions. Exit requests require a qualifying later bid and may remain unresolved. Replay needs retained evidence; it differs from an independent bar study. Operational observation targets never approve live execution. No guide control starts or pauses a run, requests an exit, changes an account or places orders.

## Verification and release

Local checks: 66 frontend unit tests, 146 SSR cases, production build, and isolated Chrome at 1366/390/320 for both guides. News tests cover real filter reset/application, all shortcuts, focus/open evidence targets, calendar-to-Today navigation, cached items, failed-feed help and zero POSTs/external requests/runtime errors/overflow. Stock tests cover keyboard-open help, all workspace shortcuts, zero guide-triggered research/history/control requests, plus the existing complete study/audit/paper/replay regression using intercepted synthetic APIs. Screenshots inspected. Initial harness issues were a deferred-focus assertion race and a selector matching guide text as well as a real control; tests now wait for focus and scope the real replay control to its workspace.

Frontend-only publication contains exactly HTML and its two referenced assets, `index-BCN6HIwI.js` / `index-DyS7dw6U.css`. Matched the prior reviewed stock-audit HTML before deployment. Immutable assets published first, HTML atomically replaced, old assets and rollback copy retained. Three source/served hashes verified. Backend sources, environment, service PID/restart state and existing database inodes preserved; no service restart. Existing bundle-size advisory remains. No paper account started or synthetic Telegram message sent.

Live isolated Chrome passed at 1366, 390 and 320 pixels for both deployed guides: all four news presets, feed/Telegram evidence navigation, all stock workspace shortcuts, a single open stock workspace, untouched disabled paper-start confirmations and no configured paper account. Exact released JavaScript loaded; zero runtime errors, unexpected non-GET requests or overflow. All outgoing mutations were blocked. Browser exited 0 and cleanup completed. Production stock-phone and news-desktop screenshots inspected. Final postflight verified all three source/served hashes, active healthy service, news/context running, cloud renewal owner/enabled true, persistence pending false and failure kind null; paper account absent, live execution false.

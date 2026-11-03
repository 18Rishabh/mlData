# Desktop/mobile UI redesign

Updated 2026-09-19.

## Research and design decisions

Public product documentation describes useful workflows; it does not establish
that an interface makes its users profitable or that we can reproduce a best
trader's private workspace.

- [Zerodha Kite Marketwatch](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-mw/articles/new-marketwatch):
  organizes instruments and makes selected market information configurable.
  Applied here as a permanent three-index selector and focused workspace pages.
- [TradingView alert management](https://www.tradingview.com/support/solutions/43000595311-manage-alerts/):
  treats alert management as a dedicated workflow with views and controls.
  Applied as a separate alert centre with filters, unread tracking and clear status.
- [TradingView alerts](https://www.tradingview.com/support/solutions/43000520149-introduction-to-tradingview-alerts/):
  distinguishes alert conditions and delivery channels. Our interface separates
  server monitoring, browser sound and optional Telegram delivery.
- [Sensibull OI workspace](https://blog.sensibull.com/2024/03/08/enhanced-open-interest-page/):
  brings multiple views of positioning together. Here, option positioning and
  the chain share a dedicated page, apart from price/structure analysis.

These are workflow inspirations, not copies of those products or claims of
equivalent features. Rules/calculations and data quality gates remain unchanged.

## Implemented

- Overview, Options, History, Alerts and Learn workspaces.
- Dark navy surfaces, restrained green/red signals, consistent typography, larger
  controls, clear empty/error states, date-aware data status and guided summaries.
- Guided view on by default, saved on this device; compact mode retains the
  experimental legacy score. The indicator glossary explains limits as well as terms.
- Price chart and trend cards sit side by side on wide screens, stack below
  1050px, and use phone navigation/cards below 700px.
- Nearest-ATM option display defaults to up to 11 strikes. Full chain and Greeks
  remain available. Phone cards put call and put side by side within each strike.
- History can load independently of a live dashboard response. Phone session
  cards show the daily move, with expandable option samples and archive coverage.
- Alert centre: index/condition filters, unread-only view, local read status,
  mark-visible-as-read, explicit browser sound enablement and a test tone.
- Alert explanations separate the observed change, its meaning and the next check.
- Browser filters affect this browser's sound and list; they do not alter Telegram
  or server rules. Read status is local, not synchronized between devices.
- Sound remains off on page reload until enabled. App tabs keep the alert component
  mounted, so switching between workspaces does not stop polling or enabled sound.
  OS/browser background suspension is still a limitation.
- Old quotes are called snapshots; stale data never becomes directional guidance.
  Outside-hours messaging uses a weekday schedule, not an exchange holiday calendar.
- Memoized panels avoid re-rendering large chain/history/alert components on every
  clock tick. Existing abortable, sequential polling remains in place.
- No new dependencies or changes to credentials, trade execution or alert thresholds.

## Verification

- Frontend production build passed.
- Four Node presentation tests passed: stale/incomplete suppression, valid/mixed
  trends, ATM edge cases and missing values, and India-time regular-hours hints.
- Five React server-render checks passed for research, options, learning,
  notifications and history, including missing/warming inputs.
- All 43 backend regression tests passed.
- Running localhost:8000 returned HTTP 200 with the rebuilt page title.
- Browser inventory was empty and opening the in-app browser returned
  "Browser is not available: iab". Screenshot, touch, keyboard interaction,
  live audio and real-device viewport verification have not been performed.

Reproduce frontend checks from frontend/:

```powershell
node --test tests/presentation.test.mjs
node tests/render-check.mjs
pnpm build
```

Refresh an already-running app to load the rebuilt assets. For a new start use
the root run.ps1 command documented in README.

# Clear chart workspace — local implementation, 5 November 2026

The price chart now starts with candles, EMA20/50, at most one enabled reference
below and above the latest completed close, and a separate RSI panel. Historical
markers, marker text, extra averages, opening range and zones start off. No
indicator calculations, setup rules, notifications or broker requests were added.

## Reading workflow

1. Select the index and 1/5/15-minute timeframe. Read the freshness/status line
   and latest completed close time first.
2. Use **Clean** for trend context or **Levels** for enabled reference families.
   **Custom** opens individual settings. The visible legend lists the actual lines;
   plotted reference names/prices sit outside the candle area.
3. Choose RSI, MACD or ADX/DI. **Compare indicators** opens all three independent
   panels below price, sharing time, horizontal range and candle selection. RSI
   and ADX/DI use a 0–100 range; MACD's scale includes zero. Panel badges identify
   their order. Phones also default to just one lower panel.
4. Hover, tap or touch and hold a completed candle. The inspector retains that
   selection after leaving the plot and during polling. Its OHLC, EMA, RSI, MACD
   and ADX/DI readings all match the exact candle/timeframe. Missing readings are
   unavailable; an actual numeric zero stays zero. Start and close times are IST.
5. Choose any observation under **Events on this candle**, or use the historical
   event selector/filter. Multiple observations on one candle remain accessible.
   Evidence, conflicts/cautions and existing next checks are shown individually.
   Selecting an event focuses its candle and adds a gold marker. Hidden overlays
   do not delete history. Optional historical markers group by candle; the text
   switch controls every historical label.
6. **Return to latest** releases the selection; **Latest candles** also resets
   the visible range. **Reset view** restores Clean + RSI. **Full session** shows
   the latest returned session. **Expand chart** offers a larger workspace, with
   a sticky close button and Escape support.

Display preferences persist in device-local storage under a new versioned key.
Storage failure falls back safely. Timeframe and candle selection do not persist
across page reloads. Current levels/zones are explicitly reference snapshots,
not proof of what was known at a historical candle. Setup history retains only
each setup's latest recorded transition; it is not a complete event journal.
Historical/stale data remain labelled. A developing yellow snapshot, when eligible,
stays separate from the completed-candle inspector. No Buy/Sell decision is derived.

## Implementation and review

- [ClearChart.jsx](../frontend/src/ClearChart.jsx) replaces the original Chart
  implementation through its existing export in [Research.jsx](../frontend/src/Research.jsx).
- [ChartCandleDetails.jsx](../frontend/src/ChartCandleDetails.jsx),
  [clearChart.mjs](../frontend/src/clearChart.mjs) and
  [clearChart.css](../frontend/src/clearChart.css) contain the inspector, presentation
  helpers and responsive styling. Existing DEMA and other analysis sections remain.
- [OptionChart.jsx](../frontend/src/OptionChart.jsx) reuses the workspace and passes
  its existing freshness result to the chart status/developing-snapshot gate.
- Review corrected asynchronous range-command restoration when panels rebuild,
  zero/threshold visibility on independent scales, historical marker text bypassing
  the labels switch, multi-event selection, and setup transitions being presented
  neutrally rather than suggesting a directional entry.

## Verification

- 59 frontend unit tests and 116 SSR/render cases passed.
- Production build passed, with the existing large-chunk warning.
- New real-Chrome checks at 1366/390/320px passed: clean defaults, separate panels,
  filters, multiple same-candle observations, escaped text, same-candle values,
  missing versus zero, polling selection retention, mouse/touch selection,
  timeframe reset, expand/Escape, preference reload and empty history.
- Existing chart/report, momentum/history, exact-option contract switch,
  developing-candle and pattern/stale-suppression browser suites passed at all
  three widths. No uncaught runtime errors or horizontal page overflow in those
  runs. Existing synthetic mock-expiry duplicate-key console warnings remain in
  the options fixture; they are not live-provider validation failures.
- Desktop and mobile chart screenshots inspected. The Compare screenshot hides
  navigation only during capture so it can show the full tall canvas. Normal
  phone navigation remains fixed, and the page scrolls vertically.
- Backend/paper suites were not rerun: this is frontend presentation work.

Ignored QA: `.verification/clear-chart-browser/results.json`, screenshots there,
and existing `.verification/browser/*-results.json`. Build output is isolated in
`.verification/clear-chart-build`; current HTML references
`index-DlGxeCwd.js` and `index-DpJ7CPz7.css`. Older generated assets may also be in
that directory; any future release must select only current HTML references.
The tracked pre-existing frontend build modification was preserved.

## Initial implementation boundary (superseded below)

The implementation turn was local only. No deployment, cloud access, environment/credential change, token
renewal, broker call, Telegram send, commit or push occurred. Production remains
the previously deployed structured-alert-card release. Production interaction
and market-hours data freshness have not been verified for this chart update.


## Deployment verified ? 5 November 2026 IST

User explicitly requested deployment. Revalidated 59 frontend tests,116 render
cases and production build (existing chunk warning). Read-only Oracle preflight
matched the reviewed alert-card release; health/service, news/context workers and
sole renewal ownership were healthy.

Frontend-only three-file release `/opt/index-desk/releases/clear-chart-20261104T192726Z`
(UTC timestamp): `index-DlGxeCwd.js` / `index-DpJ7CPz7.css`. Immutable assets were
published before atomic HTML replacement; older assets and previous HTML retained.
Source/served hashes verified. Environment bytes/metadata/inode, backend source,
existing SQLite identities and service identity/restart count were preserved. No
backend restart, credential change, forced broker renewal or Telegram send.

Actual private HTTPS Overview tested at1366/390/320px: Clean + RSI reset, three
Compare panels, selecting a real historical event and its explanation, expanded
view/open-close and no horizontal page overflow. 1/15/5-minute inspector matching,
Levels preset and keyboard help disclosure also passed. Browser loaded the exact
released JS. This verifies presentation with recorded off-hours data, not current
market-hours freshness. Touch behavior was verified in local emulated Chrome;
no physical-phone touch pass is claimed.

Final SSH postflight after browser checks: health ok, service active, news/context
running, renewal owner/enabled true, persistence pending false, failure kind null.
Ignored deployer `.verification/deploy_clear_chart_20261105.py` reuses reviewed
prior frontend-only guards, with reviewed alert-card baseline and current-HTML
asset selection. Safe preflight/deploy/postflight and production browser records
are in `.verification/clear-chart-*-20261105.json`. No commit or push; prior dirty
work/generated-file boundaries remain preserved.

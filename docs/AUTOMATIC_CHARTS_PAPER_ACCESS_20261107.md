# Automatic chart alerts and direct Paper workspace

## Enabled chart schedule

The separate **@SuppDemandBot** now runs on the cloud server with NIFTY selected, 5-minute completed candles, and `hybrid` delivery:

- Routine image + explanatory caption + native Telegram Mini App buttons every 15 minutes, first 09:30 and last eligible close 15:30 IST.
- Extra alerts on new adjacent completed 5m support/resistance crossing observations, including a failed break that closes back across the reference. DEMA-only observations and wick touches do not create these extras.
- One durable delivery for a boundary that qualifies both ways; no repeated attempt after API rejection, timeout or uncertain outcome.
- Startup and gaps establish a baseline, suppressing earlier crossing events. Routine slots still require fresh complete data; missed slots are not backfilled.
- Source close must be no more than 90 seconds old, including after rendering. The worker checks near 5m boundaries every 30 seconds and uses the existing provider cache/pacing. It is not a tick alert or an execution engine.

The annual NSE 2026 calendar baseline excludes its known holidays, weekends and unsupported special sessions. Unknown years are blocked. Calendar amendments are not a complete automated feed; unscheduled market changes can still suppress alerts through freshness gates. No special Muhurat session is enabled. The regular-session scope is informed by [NSE market timings](https://www.nseindia.com/resources/exchange-communication-holidays), not a claim of support for every exchange auction or derivative session. Up to 90 seconds of post-close delivery grace allows the 15:30 candle if strict live evidence remains available.

NIFTY-only was used as the stated default matching previous messages; no alternative index selection was received. No automatic paper run or real order was enabled.

## Configuration and rollout

The chart bot uses a separate root-owned `0600` service environment overlay and an additive systemd drop-in. Existing renewal `.env` bytes/inode and Dhan ownership were preserved; the original service file, existing databases and previous bot credentials were not replaced. A chart-only origin setting keeps its Mini App URL independent of other bots' URLs.

First release: `alerts-paper-20261106T190127Z` (7 November IST), three backend files plus HTML/current JS/CSS. Private activation initially rolled back because Pydantic rejected a string `5` for the literal integer timeframe. Reproduced without credentials, added a strict before-validator accepting only environment strings `5`/`15`, then deployed `alerts-final-20261106T190641Z`. Activation succeeded with enabled/configured/running true, mode hybrid, interval 15, timeframe 5 and NIFTY-only. No synthetic market alert was sent during weekend verification. Actual next-session delivery remains to be observed.

For future deployments, preserve the chart-only overlay/drop-in and enabled worker. Earlier rollout helpers that assert chart delivery is disabled are no longer applicable unchanged. The existing cloud `.env` remains owned by token renewal. The chart ledger is persistent alongside the existing service data and must not be replaced during upgrades.

## Easier server paper access

Open the main **Paper** tab or the **Server paper trading** quick-access card near the top. A direct [Server paper trading page](https://index-desk-oracle.tailacb64c.ts.net/?view=server-paper) opens the monitor immediately. The old imported JSON viewer is now labelled **Offline reports** to avoid confusing it with the server simulator.

The server simulator follows the existing fixed long-only NSE cash-stock strategy with virtual capital and sampled broker observations. A configured dated run continues with the browser closed, records virtual positions/assumed fills/costs/P&L, and retains replay evidence. It helps evaluate the strategy rules, risk assumptions, missing data and operational reliability. It does not establish real execution quality or live profitability.

1. On a supported regular trading day, open Paper and expand **Configure a new virtual session**.
2. Choose the stock watchlist, dated session, virtual capital and risk/fill-cost assumptions.
3. Read and explicitly confirm both session and sampled-fill assumptions before starting.
4. Monitor virtual cash, positions, blocks and events. Export and replay with higher costs after observing a run.

Opening this page or the shortcut never starts a run. The current server has no paper account configured. Paper observation retains its separate conservative continuous-session pilot cutoff before 15:15; the new index-chart alert schedule does not extend paper entry/exit hours. Missing quotes cannot fabricate exits or zero losses. No broker order client is present.

## Separate paper Telegram bot

A separate read-only paper monitor is a feasible next feature; it has **not** been created. It should use its own BotFather identity and private destination, and notify about virtual entry/exit events, data blocks, loss halts and dated P&L summaries. It should reuse recorded server evidence, suppress duplicates durably, label unresolved positions/missing marks, and link to the paper monitor. It should not start a session or alter paper controls simply because an alert was opened. No new token or bot registration is needed for the UI improvements delivered here.

## Validation

418 backend tests, 66 frontend unit tests, 153 server render cases and build passed. New scheduling tests cover coalescing, non-slot crossings, DEMA/wick exclusion, startup/gap recovery, final-close grace, symbol filtering, polling admission and environment-string conversion. The dedicated Paper browser harness passed 1366/390/320: direct link and quick access, visible primary Paper tab, open monitor, preserved two confirmations/disabled start, no stock-research fetch, no mutation and no overflow. Final live-browser and postflight results are recorded in the latest session handoff.


Final production verification passed at 1366/390/320 with the released bundle: direct Paper URL, primary Paper tab, top shortcut, initially open monitor, both confirmations unchecked and start disabled, no unexpected research fetch, no mutation, no runtime error or overflow. Phone layout was visually inspected. Final source/HTML hashes, chart-only overlay permissions/drop-in, healthy service and enabled/configured/running hybrid worker were verified. Cloud renewal ownership/enabled, existing news/context workers and prior data inodes are preserved; no paper account exists. Automatic chart history is still empty because activation occurred outside regular hours. The next live-session send remains to be observed.

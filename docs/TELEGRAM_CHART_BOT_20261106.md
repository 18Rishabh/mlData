# Separate Telegram chart bot

**Current update, 7 November IST:** [automatic NIFTY chart delivery is enabled](AUTOMATIC_CHARTS_PAPER_ACCESS_20261107.md): routine 15-minute images plus native Mini App buttons, with extra completed-5m support/resistance crosses. Annual-calendar regular sessions only; strict freshness gates and no retries/backfill. Paper has a new direct UI tab. The earlier disabled-state notes below are historical.

Status: chart backend and interactive page deployed on 6 November 2026. The separate @SuppDemandBot identity and intended private destination have been verified privately. Scheduled chart delivery remains disabled; no schedule was chosen. Existing index/news bots, cloud token renewal and service data are preserved. Telegram accepted one requested NIFTY session-review photo with four interactive-view buttons; see the delivery entry below.

## Interactive chart and explanation

### Telegram Mini App update (7 November IST)

The new **Open chart inside Telegram** button uses Telegram's `web_app` button type, rather than a normal URL button. It launches a compact Mini App inside Telegram, with no dashboard navigation or unrelated background API polling. The same real interactive candle chart supports pinch, zoom buttons, pan, Clean/Levels/Full + DEMA and 5m/15m. Tapping/pointing at a candle updates the OHLC/DEMA reading below; a candle-time selector provides a touch/keyboard alternative. The visible-window summary updates as the chart zooms or pans. Level cards and trend explanation remain explicitly tied to the full chart's as-of time, not recomputed as a historical trading signal.

**A− / A+** resize reading text from 14 to 22px, retained locally where storage is available. Chart-axis text is capped at 14px to keep phone candles usable. Changing text size preserves zoom. The Mini App integrates the official Telegram SDK for readiness, expansion, supported swipe control and Return to chat; a SDK load failure leaves the chart usable with a notice. Telegram user data is not sent to the backend or used as authentication. Access remains protected by the existing private Tailscale network; **Tailscale must be connected on the phone**. No public hosting, login or broker/order capability was added. Latest-session data may differ from the original alert.

Mini App buttons require private chats. The chart message builder retains normal URL buttons for groups/channels and requires an HTTPS origin. Automatic chart delivery remains disabled. The private bot's Chart menu and launch-message acceptance are checked separately; client-side launch on the user's physical Telegram device is not claimed by browser tests. See [Telegram Mini Apps](https://core.telegram.org/bots/webapps) and [inline keyboard contract](https://core.telegram.org/bots/api#inlinekeyboardbutton).

Local validation: 415 backend tests, 66 frontend unit tests, 150 render cases, build; dedicated SDK-stubbed Mini App and regular dashboard Chrome checks at 1366/390/320. Covers zoom-linked range text, candle pointer selection, accessible selector, text resizing without zoom reset, 22px mobile overflow, index/frame/layout/full-screen controls, SDK/error fallbacks and no unrelated API requests or mutations. Live SDK/browser results and final delivery status are in the latest handoff.

Open **More → Chart alerts**, or [the NIFTY chart](https://index-desk-oracle.tailacb64c.ts.net/?view=charts&symbol=NIFTY&tf=5&layout=levels&zoom=near).

- **Clean** shows candles; **Levels** adds R1/R2/R3, S1/S2/S3 and daily-context references plus demand/supply boundaries; **Full + DEMA** adds DEMA10/20/50. Full level names and their classifications are in the cards below, keeping chart labels short.
- Select 5m/15m, recent candles or full chart range. Zoom buttons, mouse wheel/pinch, horizontal drag, reset and full screen work on the interactive chart. Escape closes full screen. The explanatory section remains below the chart.
- A Telegram photo supports native magnification. Earlier alerts used four URL buttons; new private-chat alerts use Mini App buttons as described above. Both require the same private network access as the app and load latest available evidence, not an archived immutable copy of that exact photo. Compare timestamps.
- After-hours data is explicitly **SESSION REVIEW / NOT LIVE**. The read-only data endpoint accepts `review=true` to allow validated completed-session evidence; the automatic sender and PNG preview retain their stricter live-data gates. Opening the page never sends a message.
- Chart lines summarise evidence at the displayed as-of time; they were not necessarily known at every earlier candle. Photo zone shading starts when known. Interactive zone boundaries are current context across the viewport.
- OI and cumulative option volume remain separate panels on the photo when timing is verified. The interactive page reports their availability; it does not invent an OI history. Missing closing-time evidence stays unavailable.

Deployment: `chart-bot-20261106T181404Z`, 11 scoped payload files, verified served hashes. Existing environment bytes/inode, SQLite inodes and renewal ownership were preserved; no paper account was started. Local checks: 415 backend tests; 22 chart tests rerun after final explanation wording; 66 frontend unit tests; 149 render cases; production build; browser controls at 1366/390/320. Browser tests found and fixed a queued resize callback after chart removal. Production browser verification and real-message outcome are recorded in the latest handoff.

The following implementation notes retain the earlier development/test history; older “not deployed/no message” statements describe those earlier checks.

## What a photo contains

- NIFTY, BANKNIFTY or SENSEX completed-candle price chart with DEMA10/20/50 from the existing research engine, not a new indicator definition.
- Up to two nearby supports and resistances, with numeric levels in the caption. Lines outside the displayed price range are omitted from the plot but retained in the caption. Insufficient DEMA warm-up is labelled; no replacement value is invented.
- Confirmed 5m demand/supply price-pivot candidates. Green/red shading begins only when the zone became known; these are not measured resting orders, traded supply/demand or volume-confirmed zones. The same 5m zones are labelled as such on a 15m chart.
- Separate call/put open-interest and reported option-volume panels for up to 11 nearest strikes of the matched selected expiry. These are snapshots, not a historical OI series or complete-chain totals. Volume is the broker-reported cumulative snapshot, not five-minute incremental volume. Index spot volume is explicitly unavailable. Missing OI/volume remains omitted/unavailable, while actual zero remains zero; no lot conversion is inferred.
- Closed-bar time, option expiry/receipt time, source-time availability, research-only boundary and no-order-execution note.

The 1560 x 1560 PNG uses headless Matplotlib/Agg, with a shared renderer lock and bounded 72 displayed bars, 240 source bars, 11 strikes and 8 MiB output. The dependency is pinned to Matplotlib 3.11.2, verified against its [PyPI release](https://pypi.org/project/matplotlib/3.11.2/). Telegram's [sendPhoto contract](https://core.telegram.org/bots/api#sendphoto) accepts multipart image uploads; the image dimensions and size fit its documented limits. There is no image-generation AI, browser screenshot dependence, order client or new broker authentication owner.

## Delivery choices

The implementation supports two outbound modes. `interval` uses a default 5m chart at 15-minute boundaries measured from 09:15 IST (first possible scheduled chart 09:30). It only fetches near a scheduled boundary and does not backfill missed slots. `changes` checks for new existing closed-bar support/resistance or DEMA10/20/50 events, baselines startup/recovery and skips old signals. There is no inbound command/getUpdates bot in this version; an on-request-only choice would require that additional work before activation.

Current conservative monitoring window is weekdays 09:15 to before 15:15 IST, not a complete verified exchange calendar. Holidays/special sessions are not verified automatically. Snapshot quality, live research state, complete timeframe history and a matching closed-bar timestamp are required. A send additionally requires the close to be at most 90 seconds old. Option panels require matched symbol/expiry, a nonexpired date and source/receipt ages no more than 60 seconds; otherwise those panels explicitly show unavailable. This is a research chart, not a recommendation.

## Private activation checklist

1. Create a **new** bot with [BotFather](https://t.me/BotFather) using `/newbot`. Choose its name and unique username. Do not post its token into this chat, screenshots, source files or commits.
2. Start the new bot in Telegram and determine the intended private chat/group/channel destination through a secure setup flow. Bot creation alone does not grant access to a destination. No destination is assumed or copied from an existing bot.
3. Configure these new settings privately through the service environment. Prefer a separate protected environment overlay; do not replace the existing `.env`, Dhan token store, service data or volumes. Setting names are listed below; no actual secrets are stored in this document.
4. Review the chosen chart timeframe, message trigger, interval and destination. Inspect the preview/status endpoints first. Enabling delivery requires an explicit configuration/deployment step; installing code or opening a preview does not send.
5. Deploy the pinned dependency plus the scoped backend change and restart under the normal guarded deployment procedure. Verify disabled state before adding credentials; then verify identity/destination before any separately requested real photo. The current code is deployed disabled; runtime scheduling still requires separately chosen settings.

| Setting | Meaning / default |
| --- | --- |
| `CHART_TELEGRAM_ENABLED` | `false`; no task, client, database or sends while disabled |
| `CHART_TELEGRAM_BOT_TOKEN` | New token, privately configured; excluded from settings repr |
| `CHART_TELEGRAM_CHAT_ID` | Explicit numeric chat ID or channel username; excluded from settings repr |
| `CHART_TELEGRAM_MINUTES` | 5 or 15; default 5 |
| `CHART_TELEGRAM_MODE` | `interval` or `changes`; default interval, inactive until enabled |
| `CHART_TELEGRAM_INTERVAL_MINUTES` | 5 to 60; default 15; must be divisible by chart timeframe |
| `CHART_TELEGRAM_DB_PATH` | Separate durable chart delivery SQLite file; default backend/data/chart_telegram.sqlite3 |

Existing index/news bot identity is rejected, including a different token with the same bot-ID prefix. No existing token or chat is reused as fallback. The enabled worker reuses DashboardService and its shared provider pacing/cache; it does not renew tokens independently.

## Preview and status

- `GET /api/v1/chart-bot`: secret-free configuration/running/error state, selected mode/timeframe, last check, delivery counts and live-order false. Unknown delivery history is `null`, not a fabricated zero.
- `GET /api/v1/chart-bot/preview/NIFTY.png?minutes=5`: stateless fresh PNG; also BANKNIFTY/SENSEX and minutes=15. No send occurs. Invalid symbol/timeframe returns 422; concurrent preview returns 409; stale, mock or unavailable evidence returns a sanitized 503, never a synthetic fallback. Rendering admission remains occupied until the render completes even if the HTTP request is cancelled. Response is no-store.

## Delivery reliability and tests

Before a request, a unique bot/mode/symbol/timeframe/closed-bar intent is inserted durably, including the image hash. Duplicate attempts are suppressed across worker restarts. Interrupted sends become unknown; timeout, rejection or malformed responses are never blindly retried. This deliberately favours avoiding duplicates over guaranteeing delivery; a lost chart may stay lost. API acceptance only establishes Telegram acceptance, not human receipt. Persistent delivery audit retains 30 days. Disabled mode creates no file/client/task. Errors/status never include bot tokens, destinations, response bodies or private exception text.

Twelve new tests cover 5m/15m payloads, DEMA warm-up, future/forming/invalid bars and future zones/levels, stale/future/expired/mismatched option data, real PNG dimensions/size, preview errors and no-send behavior, disabled mode, existing-bot refusal, durable dedup/restart, interval skip, change baseline/gap recovery, rejected/unknown outcomes and storage failure. Tests use synthetic fixtures and mocked Telegram transport; no real Telegram message was sent. A labelled synthetic preview was rendered and visually inspected. Full backend suite: 405 tests passed. The final renderer/worker/API subset (12 tests) was rerun after the last plotting edits and passed. No cloud deployment or live send occurred.


## Level-map update after chart feedback

The v2 renderer adds a labelled above/below ladder, dynamic DEMA readout and major daily-context panel. `chart_levels.py` ranks eligible prior-day prices, confirmed zone boundaries and prior-session Classic pivots by distance from the last close; no strength score or probability is inferred. Up to three strictly higher references and three strictly lower references are shown, deduplicated by price, plus two closest daily-context prices. Missing upper context is supplemented with explicitly unconfirmed round watches: 100-point steps for NIFTY/BANKNIFTY and 500 for SENSEX. Those step sizes are display conventions, not empirically established resistance.

Pivot source dates must precede the chart day; future references/zones remain excluded. Major means daily timeframe context, not certified significance. R1/R2/R3 and S1/S2/S3 are ladder positions, not original pivot names; each original name and classification is displayed separately. Expanded axes include all selected levels, leader lines separate nearby numeric labels, and right-hand notes distinguish calculated pivots from price candidates and round watches. Six new method tests plus existing chart tests passed; full backend suite now 412 passing tests. No cloud deployment, bot activation or real send occurred.


## Verified delivery and final production checks

Telegram accepted the requested NIFTY 5m session review through @SuppDemandBot (message ID 2), closed through **6 November 2026 15:30 IST**, with photo, explanatory caption and four view buttons. This is API acceptance, not verified human reading. Source was the real deployed dashboard, independently fetched for this send; no synthetic replacement was used. Closing-time OI/volume were unavailable and explicitly omitted. No repeated attempt or automatic retry occurred. The manual send has its own local durable SQLite intent ledger; it is separate from the disabled cloud worker audit.

Production Chrome checks passed at 1366/390/320: actual released bundle and chart data, session-review label, zoom range changes, all layouts, 5m/15m switching, full screen/Escape, explanation and no horizontal overflow. No uncaught browser error or mutating API request occurred. Production screenshots and actual sent PNG were inspected. Final read-only postflight confirmed exact release source/HTML hashes, healthy service, no pending token persistence, cloud renewal ownership/enabled, existing news/context workers running, preserved data inodes and service unit, no paper account and chart scheduling disabled. Private bot credentials remain locally ignored; no cloud environment secrets were added/replaced. Automatic market-hours delivery remains a separate configuration step after the user chooses a trigger.


## Mini App deployment and launcher verified

Deployed `telegram-mini-20261106T184033Z` (7 November IST): two backend message-builder/worker files plus HTML and two current assets. Actual production browser checks passed at 1366/390/320 using the real Telegram SDK and real chart data: compact Mini App shell, no unrelated API polling, zoom-linked range text, candle-tap readings, 22px text with preserved zoom/no overflow, views, timeframe and full-screen controls. The initial rollout's mistaken deployment status endpoint caused a full rollback; original source/HTML hashes and health were verified before correcting the check and deploying successfully. No application fix was needed for that rollout failure.

Telegram accepted launch message **4** with three `web_app` buttons; the private chat's persistent **Chart** menu was set and read back successfully. The launch message labels the latest evidence **6 November 2026, 15:30 IST — SESSION REVIEW / NOT LIVE**. No new photo was used as the interactive launcher. This proves Bot API acceptance and browser operation, not successful launch on the user's physical Telegram client. Keep Tailscale connected on the phone. The interface refreshes evidence through its explicit Refresh chart data button; zoom/pan and text changes only affect presentation.

Final read-only postflight verified release source/HTML hashes, active healthy service, preserved data inodes and service unit, cloud renewal ownership/enabled with no pending persistence, existing news/context workers running, no paper account and chart scheduling off. Existing environment bytes/inode were unchanged by deployment. Credentials remain privately stored locally; no cloud secret overlay, bot scheduler, order or public hosting was introduced.


Preferred delivery format confirmed: **one chart photo with explanatory caption and native Mini App buttons directly beneath it**. Telegram accepted combined message 5 on 7 November IST, using the 6 November 15:30 IST completed-session evidence. This uses the already-deployed sendPhoto format; automatic scheduling remains disabled.

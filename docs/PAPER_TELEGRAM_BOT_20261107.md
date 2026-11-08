# Dedicated Telegram paper monitor

Bot identity: **[@PaprTedBot](https://t.me/PaprTedBot)**. This is separate from the news/index/chart bots and reads the existing server paper account. It does not create a paper run, alter its configuration, pause it, request exits or place broker orders.

## Starting and using it

Open the bot and press **Start** from the same Telegram account already verified with the personal chart bot. The new bot's polling service is pre-authorized for that owner identity, but it does not assume an outbound destination: only a private `/start` whose sender matches the owner binds the chat in its own durable ledger. Other users, groups and mismatched senders are ignored. The private Paper account menu and welcome appear after binding. Restart restores the pairing; an old Start is not replayed as a new command.

| Command | Result |
| --- | --- |
| `/summary` | Virtual capital/cash, marked equity, realized/session P&L, mode, open/pending counts and observation time |
| `/positions` | Virtual shares, assumed entry/mark, stop/target and pending-intent count |
| `/journal` | Latest retained account events, labelled as bounded history |
| `/report` | Dated pilot report, closed observations and assumed per-side costs |
| `/chart` | Actual recorded virtual-equity image, when an account exists; otherwise an honest no-account response |
| `/help`, `/start` | Read-only guide and Mini App launch buttons |

No account is created by these commands. Use the dashboard's **Paper** tab on a supported regular session, review its watchlist/virtual capital/risk/cost assumptions, and confirm both setup acknowledgements deliberately.

## Notifications

- New recorded virtual entry/exit events include a paper-equity image, explanatory caption and native Mini App buttons. Other retained events include risk halts, skipped/unfilled intents, recovery and controls observed from the dashboard.
- Repeated identical SKIP reasons are coalesced per virtual run. More than five new events are batched with journal access. Events older than 90 seconds are not emitted as new alerts.
- Fifteen-minute account snapshots are sent while the current dated run is RUNNING, near regular pilot boundaries. Idle/no-account periods do not generate invented summaries.
- One dated **pilot-session report** is eligible from 15:15 to before 16:15 IST. It describes the configured cash pilot, whose observations stop before 15:15, not a verified exchange closing valuation.
- Worker errors, missing marks and stale active-session observations produce labelled data-block updates. Source timestamps and unavailable values remain explicit.

Every notification says **PAPER / VIRTUAL MONEY**. Assumed fills and costs are not actual exchange execution, and paper P&L does not establish live profitability. Real trading is absent.

## Telegram Mini App

The [private Mini App](https://index-desk-oracle.tailacb64c.ts.net/?telegram=paper) has Summary, Positions, Journal and Charts. It uses the official [Telegram Mini App](https://core.telegram.org/bots/webapps) interface; the device must remain connected to Tailscale. Telegram user data is not sent to the backend or used as a replacement for the existing private-network access control.

Status refreshes every 15 seconds while visible. Text size is adjustable. Charts refresh on request. A failed status refresh clears the account view, and stale observations retain an explicit historical label.

The account chart is **virtual equity captured by this monitor**, not a cash-stock price chart. Zoom/earlier/later, point inspection and all-observation controls operate on real recorded marks. Null marks and monitoring gaps over 90 seconds break the curve rather than joining values across missing history. Up to 2,000 points per account are retained for 30 days. It starts collecting when this monitor observes a configured run, not retrospectively.

The optional interactive NIFTY chart is clearly labelled **separate index market context**. It reuses the existing closed-candle chart workspace; it is not a chart of the paper stock or a paper execution signal. Configuration and paper controls remain in the existing dashboard.

## Reliability and privacy

The enabled service polls Telegram with durable update offsets and permits only the owner's private commands. Consumption is persisted before execution. Outbound intent is stored before HTTP, with at-most-once attempts and no automatic retry after rejection, timeout or an uncertain result. Interrupted attempts become unknown at restart. Delivery history retains 30 days. API acceptance is not verified human reading. Serial pacing limits outbound chat messages to approximately one per 1.1 seconds.

The monitor baselines retained account events at startup. If the retained journal no longer overlaps its cursor, it reports a gap and does not replay an assumed complete history. The engine retains its latest 200 account events; this bot is not a complete transactional event outbox. Use the paper decision recording for deeper audit/replay.

Credentials and owner identity are privately configured in a separate root-owned `0600` systemd environment overlay. They are excluded from settings repr, API responses, source packages and logs. The cloud Dhan renewal environment, existing bot overlays, databases and service data remain separate. Existing webhooks are not deleted or taken over.

New read-only endpoints: `GET /api/v1/paper-bot` and `GET /api/v1/paper-bot/series`. No bot control/send endpoint was added. The series endpoint uses the current account identity and returns `Cache-Control: no-store`; callers cannot choose another account ID.

## Verification

426 backend tests passed, including identity collision, disabled side effects, owner-only Start pairing, allowlisted read-only commands, offsets/dedup/restart, startup/gap baselines, event freshness, rejected/unknown/storage outcomes, real PNG, missing equity and temporal gaps, daily pilot bounds and read-only API behavior. The frontend unit suite (66) and render cases (156) pass, along with the production build. Dedicated Mini App browser checks pass at desktop and phone widths for four tabs, equity zoom/inspection, gaps/null values, larger text, stale/error/no-account states and zero mutations. The existing Telegram chart browser checks also pass after extracting the shared SDK hook.

Live deployment, connection and device-verification status are recorded in the latest session handoff. Market-hours paper alerts have not been qualified through a real account run, and physical Telegram client opening cannot be inferred from browser/SDK tests.


## Final deployed status

Final release: `paper-complete-20261107T074907Z`, JS `index-RMsYsDxZ.js`, CSS `index-CFmf1iXH.css`. The bot is enabled, configured, running and connected to Telegram. It is waiting for the verified owner to press Start; pairing, the Paper account menu and the welcome will complete automatically. No outbound destination has yet been bound.

The deployed read-only Mini App passed actual production Chrome checks at 1366/390/320 with the real Telegram SDK: actual no-account state, all four tabs, larger text, no trading controls, no unrelated API work, no overflow/runtime error or mutating request. Synthetic-account browser checks separately cover positions, journal, equity zoom/selection, null/time gaps, entirely unavailable equity, stale status and refresh errors. Physical Telegram client opening is not established by these browser tests.

Final postflight confirmed exact source/served HTML hashes, protected paper/chart overlays, active chart/news/context services, cloud renewal ownership/enabled, unchanged renewal environment and preserved existing database inodes. No paper account or real order was started. The separate root-owned paper overlay and additive service drop-in are preserved across upgrades. Bot-observed equity begins only after an actual virtual run exists. Real market-hours paper-notification qualification remains pending.

A final deployment initially rolled back cleanly because its connection check ran before asynchronous Telegram bootstrap completed. Rollback source/HTML/service state were verified; the deployment now waits for that connection. A successful long poll clears its transient connection-error status. Unit tests cover this recovery. The final paper test subset (8 tests) was rerun after these final image/recovery changes and passed; the full suite previously passed 426 tests. Do not reuse older disabled-bot rollout assertions after this activation.

# NSE market context and Telegram briefings

The context worker adds completed-session NSE information to Pulse and sends
clearly labelled briefings through the **existing news Telegram bot**. A third
bot is unnecessary. The separate price/technical-alert bot remains unchanged.
There is no order execution and no NLP-generated trading recommendation.

## Included information

- Stock and equity-index advances, declines, unchanged counts and NSE's readings.
- India VIX closing level and daily change, labelled as volatility context.
- NIFTY 50 and NIFTY BANK close plus available daily/weekly/monthly price returns.
  Longer periods include their actual base-session dates; dividends are excluded.
- Three leading and three lagging sector/theme indices by daily percentage change.
- Effective NSE session, retrieval time, missing sections and source warnings.

These use three distinct read-only tools in **four queries per bundle**:
`get_market_mood`, `get_index_movers`, and `get_index_performance` for each index.
Avoiding overlapping tools reduces requests. No per-headline MCP requests, stock
scraping, LLM calls, intraday quote fallback or change to immediate news delivery.
More of the 36 tools can be added when a concrete research feature needs them;
this release implements the recommended EOD-first phase, not continuous polling
of every tool. See the [full review](NSE_MCP_REVIEW_20261103.md).

## Telegram schedule: IST

| Message | Eligibility window | Data requirement |
| --- | --- | --- |
| Morning market context | Weekdays 08:45 to before 09:10 | A prior session within 7 calendar days, retrieved that calendar day |
| Closing market briefing | Weekdays 16:30 to before 20:00 | Effective NSE session must equal today's date; no previous-session substitute |

The morning message describes the last published session. It does not assert
that today is a trading day; weekday exchange holidays are not independently
resolved here. A holiday can therefore receive a dated morning review, while a
closing message requires genuine same-day EOD data. No weekend messages. No
historical catch-up after the windows. Source failures may delay or suppress a
briefing; the configured time is not a delivery guarantee.

Refresh before the morning window, starting 08:30, and seek closing data from 16:30
through 20:30. Retry collection no more than every 15 minutes, with at most 24
bundles/calendar day recorded before I/O. Stop refreshing a complete current
phase. At cold startup outside these windows, allow one initial bundle per day;
otherwise reuse the persistent snapshot. API/UI requests only read this cache.

Each tool has a 25-second total budget and 600KB response cap. Only fixed public
NSE endpoints and allowlisted data tools are used. No arbitrary tool execution.
The public service sometimes returns 404 for initialized notifications although
the session still answers tools. One read-only tool call validates such a
session; a404 on that call permits one fresh initialization, then fails closed.
No raw session identifier, remote error or private response is logged or stored.

## Persistence and duplicate prevention

`NSE_CONTEXT_ENABLED` enables collection; `NSE_BRIEFINGS_ENABLED` separately
enables the scheduler. Both default false. Briefings additionally require the
existing news-bot enabled/token/chat configuration; no new token is needed.
Keep local briefing scheduling disabled when Oracle owns delivery.

`NSE_CONTEXT_DB_PATH` defaults to `backend/data/market_context.sqlite3`. It stores
the latest projected snapshot, collection reservations and delivery audit. This
is separate from the existing news and broker databases. API status includes
delivery state, never bot credentials or chat IDs.

A unique daily morning/closing record is inserted **before** the Telegram call.
Multiple workers sharing that database and service restarts cannot repeat that
slot. An interrupted attempt remains uncertain; rejected/unknown sends are not
retried automatically. This favours avoiding duplicate alerts over guaranteed
delivery. Telegram API acceptance does not establish phone receipt or reading.

## UI and interpretation

Pulse's Market context panel explicitly says **NSE end of day**. Prior data stays
dated and is labelled cached/unavailable after a collection failure. Missing
values say unavailable; zero is displayed only when actually supplied. No
SENSEX data is invented, and stock/index breadth can differ because the universes
differ. Every retained tool section must match the mood's effective session.
Index identity and period base dates are checked. Future/current intraday dates
are not presented as completed EOD context.

NSE describes its service as informational/educational, with delayed intraday and
EOD data, not a real-time trading feed. [Source and terms](https://www.nseindia.com/nse-mcp).
Do not use this context as a CE/PE entry instruction or a probability of profit.

## Validation and release state

Local implementation: 14 new backend tests cover schedule/date gates, partial
data, missing versus zero, persistent request spacing, restart/send idempotency,
uncertain transport outcomes, HTML escaping/UTF16 limits and MCP error handling.
The full 315-test backend suite and 83 rendering cases passed; production build
passed with the existing large-bundle warning. Live adapter returned all four
sections for the 3 November 2026 session. These are transport/projection checks,
not an independent audit of every NSE figure or a future uptime guarantee.

## Oracle deployment: 4 November IST

Installed five backend files and three built frontend files; release backup:
`/opt/index-desk/releases/market-context-20261103T190005Z`.
Enabled only the two new context flags. Verified all other environment settings,
file owner/mode, unrelated Python sources and existing SQLite identities were
preserved. No API key or broker token was copied from the PC. Oracle remains
the broker renewal owner, enabled with no pending persistence.

Postflight verified all eight deployed hashes, health OK, context worker and
briefings enabled/running, and the new SQLite snapshot matching the API cache.
First production snapshot: effective 3 November 2026, retrieved 19:00:10 UTC
(00:30:10 IST 4 November). Breadth, VIX and both NIFTY/BANKNIFTY performance
sections were available. Sector rankings were unavailable on that cloud fetch
and explicitly marked partial; the local live probe had returned them. Recovery
will be attempted in the next collection window, without inventing rankings.
The news worker remains running/error null.

No synthetic Telegram message or broker request was made. Delivery audit has
zero briefing attempts because activation occurred outside both send windows.
The next morning window starts 08:45 IST 4 November; actual phone delivery remains
to be observed. This is an active cloud implementation, not just a local preview.

# F&O Desk

Personal NIFTY/BANKNIFTY/SENSEX market-data and decision-support dashboard.
**No order placement. No automatic fallback from live data to mock.**

Read the [research, architecture decisions, and detailed roadmap](docs/architecture-and-roadmap.md).
Read the [professional dashboard research and implementation rules](docs/professional-dashboard-research.md).
Current features include coherent snapshots, charts, trend/structure analysis,
seven-trading-session history, and durable full-chain recording. Dhan tick streaming
and replay remain subsequent milestones.

## Dashboard navigation

- **Overview:** guided market summary, price chart, timeframe comparison and conditional setups. Expand Technical details for daily pivots and MACD/Bollinger/Supertrend readings with explanations; optional chart overlays are off by default.
  The deployed [clear chart workspace](docs/CLEAR_CHART_20261105.md) adds Clean/Levels/Custom presets, separate synchronized indicator panels and a candle inspector with grouped historical events. See that document for verification and deployment status.
- **DEMA & support/resistance:** separate 5m/15m chart with DEMA10/20/50, optional EMA50/200,
  nearest previous-day/opening-range references and closed-candle crosses, failed breaks
  and wick tests. Telegram combines level observations with numeric references and
  uses a 30-minute minimum per-index gap for routine updates. Qualified-watch changes, structural-level changes and rapid IV warnings can bypass that gap; startup/gap baselines still suppress replay. See [definitions and research](docs/DEMA_LEVEL_WATCH.md).
- **Liquidity & demand/supply:** visible Overview panel with nearest confirmed pivot zones,
  closed-price distances, reference highs/lows and ATM option activity. These are
  price-derived candidates, not observed resting orders or execution-liquidity scores.
- **Pulse:** free-source Market Intelligence with India-first headlines, earnings/call
  headline filtering, official policy feeds, publisher RSS, and clearly labelled external calendar/research links including official CNBC Awaaz live TV. The deployed news update polls every 30 seconds on weekdays 08:30-16:00 IST and 60 seconds otherwise; publisher delays apply. It adds NSE feeds, attention assessments and an optional quota-limited Marketaux Free adapter. See [detailed Telegram messages and deployment checks](docs/TELEGRAM_NEWS_UPDATE_20261103.md). The independent cloud [Telegram news bot](docs/NEWS_TELEGRAM.md) monitors new headlines while the dashboard is closed, with its own delivery audit.
  The deployed [NSE market-context panel and briefings](docs/MARKET_CONTEXT.md)
  add dated EOD breadth, VIX, index performance and available sector rankings.
  The same news bot sends weekday morning context at 08:45 IST and closing
  context after same-day EOD publication, with persistent duplicate prevention.
- **Options:** nearest-ATM strikes, positioning changes and optional Greeks. Phone layouts use call/put cards. Nearby-contract comparison and bought-option risk scenarios show per-unit amounts and contract-matched hypothetical lot totals. The expiry explorer compares exact strikes across selected and monitored expiries without changing monitoring; see [validation and limits](docs/OPTIONS_EXPIRY_LOTS.md).
- **History:** seven completed sessions, with expandable option details on phones.
- **Alerts:** unread events, index/condition filters, local read status, sound test and delivery status. Open performance review for daily/weekly archive diagnostics; see [recording and limits](docs/ALERT_AUDIT.md) and the [historical OHLC review](docs/ALERT_RETROSPECTIVE_OHLC_20261002.md).
  Telegram's [beginner-friendly index alerts](docs/TELEGRAM_INDEX_LAYOUT.md)
  lead with status, reason and next step, then labelled nearby levels. One
  expandable panel holds technical detail; chart/options/help buttons open the
  matching index and a plain-language guide.
- **Paper:** direct server paper monitor, also available from the prominent Server paper trading shortcut. Virtual cash/positions, sampled-fill assumptions, costs and replay evidence; a configured run can continue while the browser is closed. Opening the page does not start a run. See [automatic charts and paper access](docs/AUTOMATIC_CHARTS_PAPER_ACCESS_20261107.md).
- **Offline reports (More):** browser-local JSON report viewer, with provenance warnings and closed-trade/replay account summaries. No strategy execution or broker connection.
- **Stocks & paper (More):** independent NSE cash watchlist, explainable closed-bar research and evidence exports; a historical bar-study lab with chronological holdouts and cost sensitivity; persistent automatic paper simulation, decision replay and market-hours evidence. The [deployed stock lab workflow and qualification plan](docs/STOCK_LAB_RELEASE_20261105.md) explains the 09:15–15:15 pilot prefix and its earlier cutoff/exit rules. Explicit assumptions and controls are required; real order execution is absent.
  The deployed [historical data-quality audit](docs/STOCK_DATA_AUDIT_20261105.md) separates candle gaps from annual-schedule holidays, flags identity/adjustment uncertainty and exports the evidence before a study.
- **Learn:** a short reading workflow and expandable indicator/market-structure explanations. Experimental concepts are labelled separately from available calculations.

Guided view is on by default. Desktop navigation becomes a bottom bar on phones.
See [UI research and verification](docs/ui-redesign.md).

The deployed [news and Stocks & paper usage guides](docs/USAGE_GUIDES_20261105.md) add expandable reading routines, practical setup instructions and shortcuts to the real controls on each page.

The separate [Telegram paper monitor](docs/PAPER_TELEGRAM_BOT_20261107.md), **@PaprTedBot**, provides read-only private commands, virtual-trade/data notifications, account-chart images and a four-tab Paper Mini App. Owner-only Start pairing keeps it separate from the chart/news bots. It reads the existing paper account; opening it never starts a session or enables real orders.

A [separate Telegram chart bot and interactive chart page](docs/TELEGRAM_CHART_BOT_20261106.md) are deployed. More → Chart alerts provides Clean/Levels/Full + DEMA views, zoom/pan, full screen, a next-level ladder and explanations. The new Telegram Mini App opens the actual chart inside Telegram, with candle-linked readings, zoom-linked range text and adjustable text size. Private Tailscale access remains required on the device. Photos include separate option OI/volume panels when timing is verified. [Automatic NIFTY delivery](docs/AUTOMATIC_CHARTS_PAPER_ACCESS_20261107.md) is enabled every 15 minutes in the regular-session window, plus qualifying completed-candle support/resistance crossings. Combined photo + Mini App buttons remain the preferred format. Completed-session reviews are explicitly labelled, with no order execution.

## Implemented

The [CE/PE simulation lab and bounded evidence foundation](docs/OPTIONS_LAB_FOUNDATION_20261107.md) is deployed at `?view=ce-pe`, with premium-risk failure scenarios, interactive observation charts, NIFTY full-chain snapshots, and separate exact-quote cohorts for NIFTY, BANKNIFTY and SENSEX. A [controlled recording pilot and quality report](docs/OPTIONS_RECORDING_PILOT_20261107.md) is enabled through 16 November 2026, with regular-session gates and a 1.5 GiB quota. Exact-quote capture is sampled from existing dashboard refreshes, not continuous; market options paper/probabilities remain unavailable pending qualification.

Start with the [CE/PE lab user guide](docs/CE_PE_LAB_USER_GUIDE.md): step-by-step use, 28 worked exercises/examples, verified default results, chart/journal interpretation, quality reports and troubleshooting.
The guide is also [available inside the application](https://index-desk-oracle.tailacb64c.ts.net/?view=ce-pe-guide), including on phones. Choose **How to use this lab** in the CE/PE lab to read it while preserving the current exercise's inputs and result. Chapter search, example shortcuts, adjustable text and a full-guide download are included.

The [exact-contract catalog stage](docs/OPTIONS_CONTRACT_CATALOG_20261107.md) adds dated public metadata observations, strict identity matching, observed lots and visible freshness. The [exact-contract quote extension](docs/EXACT_OPTION_QUOTES_20261107.md) adds a durable daily research cohort and bounded sampled REST observations through the shared broker client. Historical lot rules, tick-price units and book timestamps remain unverified; market-hours qualification is next.

- FastAPI backend and responsive React/Vite dashboard.
- Mock, Dhan REST, and Upstox REST + Market Data Feed V3 adapters.
- One dashboard snapshot shared across market/options/observations.
- Async HTTP connection pools, concurrent-request deduplication, short-lived caches,
  and shared failure cooldowns. Dhan quotes batch all three configured indices.
- Automatic active-expiry selection when expiry settings are blank.
- Validated Dhan columnar candles, nested quotes, OI, IV, and Greeks.
- Explicit source/receive times, quote age, data-quality issues, and stale-state gating.
- EMA20 seeded with an SMA and Wilder RSI14 on closed session candles.
- Experimental EMA/RSI bias score (-60 to +60); not a probability.
- IV columns and optional delta/gamma/theta/vega columns.
- Process liveness, per-symbol data readiness, and safe cache diagnostics.
- Three-index monitor; 1m/5m/15m candlestick charts with EMA20/50 and reference levels.
- Wilder ATR/ADX/DI, trend matrix, buffered breakout/failure/rejection observations,
  conditional scenarios and confirmed price-derived supply/demand candidates.
- Seven completed **trading sessions before today**, daily returns and rolling ATM OI/IV.
  Sessions follow returned daily bars; insufficient coverage is explicit. Dhan history is supported; other adapters show an
  explicit history-unavailable state.
- SQLite full-chain archive, one snapshot/minute/index during normal market hours
  while this process runs. Matching-strike comparisons respect expiry changes.

Index VWAP is deliberately unavailable until a valid traded-volume instrument is
configured. Missing previous OI stays unknown. OI increases are observations,
not automatic proof of option writing. Maximum-OI strikes are candidate levels.

## Start on this PC and your phone

```powershell
cd D:\mlData\mlData
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

PC: http://localhost:8000. On your phone, join the same Wi-Fi and open the Mobile
URL printed by the script (currently http://192.168.31.186:8000).
Keep the PC awake and terminal running. Press **Enable sound** for active-page alerts.
Optional Telegram push requires your private bot configuration and a restart.
See [mobile setup, alert rules and Telegram instructions](docs/mobile-and-alerts.md).
After changing a token in .env, restart the backend to load it.

## Run with Docker

Copy the sample only on initial setup; preserve an existing private configuration.

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Dashboard: http://localhost:5173/
API documentation: http://localhost:8000/docs

After changing root `.env`, recreate the backend so Compose applies the new
environment; `docker compose restart` alone does not do that:

```powershell
docker compose up -d --force-recreate backend
```

Docker currently includes PostgreSQL and Redis as future infrastructure.
The application uses local SQLite at `backend/data/history.sqlite3` for chain
history, retained for 30 days. The backend bind mount preserves it across container
recreation. `SNAPSHOT_DB_PATH` overrides the location; an empty value disables it.
Redis/PostgreSQL are not yet used by the application. Run one backend worker.
PostgreSQL is reachable only inside the Compose network; no database host port
is published. Existing `pgdata` storage is retained. This configuration change
takes effect only when that development stack is recreated.

## Run locally

Backend (Python 3.12):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend (Node 22.13+; Node 24 recommended):

```powershell
cd frontend
npm install --global pnpm@11.19.0
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:5173/ to match the default CORS origin. For another origin,
set `FRONTEND_ORIGIN` and restart the backend. `VITE_API_BASE` is the browser-visible
backend URL. Use **one backend worker**: in-memory rate coordination is per process.

## Provider configuration

Runtime configuration belongs in root `.env`. Python dependencies belong in
`backend/.venv`. `BROKER_PROVIDER` takes precedence over legacy `DATA_MODE`.

Mock:

```env
BROKER_PROVIDER=mock
DATA_MODE=mock
```

Dhan:

```env
BROKER_PROVIDER=dhan
DATA_MODE=dhan
DHAN_CLIENT_ID=your_client_id
DHAN_ACCESS_TOKEN=your_access_token
DHAN_NIFTY_SECURITY_ID=13
DHAN_BANKNIFTY_SECURITY_ID=25
DHAN_SENSEX_SECURITY_ID=51
DHAN_NIFTY_EXPIRY=
DHAN_BANKNIFTY_EXPIRY=
DHAN_SENSEX_EXPIRY=
```

Dhan index option-chain requests use exchange segment `IDX_I`; the candle
instrument type is `INDEX`. Verify IDs against the official instrument master.
Blank expiries select the earliest currently active expiry. A configured expiry
must be present in the broker's active list; old dates are rejected explicitly.
Tokens and data entitlement must be valid. A 401 is an authentication response,
not evidence of an instrument/parser problem.

Upstox:

```env
BROKER_PROVIDER=upstox
DATA_MODE=upstox
UPSTOX_ACCESS_TOKEN=your_access_token
UPSTOX_NIFTY_INSTRUMENT_KEY=NSE_INDEX|Nifty 50
UPSTOX_BANKNIFTY_INSTRUMENT_KEY=NSE_INDEX|Nifty Bank
UPSTOX_NIFTY_EXPIRY=
UPSTOX_BANKNIFTY_EXPIRY=
UPSTOX_MARKET_FEED_MODE=full
```

An unavailable stream is not replaced with a candle masquerading as a live quote.
The stream is lifecycle-managed and closed on backend shutdown.

## Data health

The source timestamp and time the backend received data are separate. Unknown
quote source time, quotes older than 15 seconds, chain receipt older than 15 seconds,
insufficient/gapped current-session history, or incomplete OI totals withhold the
assessment. Indices may not supply a usable last-trade timestamp through every
broker endpoint; this remains visibly unverified until a trustworthy feed exists.

The legacy EMA/RSI score requires at least 20 closed current-day minute bars.
The new trend matrix warms up from ten calendar days of minute history, resampled
into complete session-anchored bars. There is no exchange holiday calendar yet.
An off-hours dashboard may therefore show stale/unavailable analysis. The latest
closed candle must be no older than three minutes. Spot ticks do not overwrite
historical bars. Full session/calendar handling is a subsequent milestone.

## API

- `GET /api/v1/dashboard/{symbol}`: combined snapshot for NIFTY/BANKNIFTY/SENSEX.
- `GET /api/v1/overview`: compact three-index quotes and quality status.
- `GET /api/v1/history/{symbol}`: seven completed trading sessions and archive coverage.
- `GET /api/v1/context`: provider, available indices, refresh interval.
- `GET /api/v1/health`: process liveness only.
- `GET /api/v1/ready/NIFTY`: 503 when required analysis inputs are unusable.
- `GET /api/v1/diagnostics`: refresh count, duration, cache statistics.
- Legacy `/market/{symbol}`, `/options/{symbol}`, `/alerts/{symbol}` share the same snapshot coordinator.
- `GET /api/v1/debug/dhan/{symbol}`: safe request metadata, expiry, row count;
  no raw broker payloads or credentials.

Current APIs are for a local personal deployment. Remote hosting/authentication is
not implemented.

## Verification

From `backend`:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m scripts.benchmark_dashboard
.\.venv\Scripts\python.exe -B -m scripts.check_provider
.\.venv\Scripts\python.exe -B -m scripts.check_instruments
```

The first two commands are offline. The third makes read-only requests to the
configured provider and prints safe summaries. The fourth reads Dhan's public
instrument list without sending account credentials.

From `frontend`:

```powershell
pnpm build
```

See [mobile and alerts verification](docs/mobile-and-alerts.md) for the latest measured results
and remaining live/browser validation limits.

Production hosting, informational levels and Dhan token renewal: [setup and operating guide](docs/hosting-and-token-renewal.md).

## Continuing in a new session

Start with [current session handoff](docs/SESSION_HANDOFF.md).
Use the [new-chat prompt](docs/NEW_CHAT_PROMPT.md) with a specific next task.

See [ChatGPT MCP setup](docs/CHATGPT_MCP_SETUP.md) for the authenticated read-only endpoint.

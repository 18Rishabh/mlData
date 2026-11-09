# Assemble a NIFTY options cockpit from open parts

A solo trader can build this app for about **₹500–1,000 a month in data fees** by putting together parts that already exist. You do not need to write a trading terminal from scratch. The core pieces are:

- **A broker data API.** Dhan's ₹499/month Data API is the best primary feed because its option chain already includes greeks and it serves expired-options history. Add Kite Connect (₹500/month) or ICICI Breeze (free) for SENSEX/BSE coverage and a stable WebSocket.
- **A Python backend:** FastAPI, DuckDB over Parquet, and Black-76 greeks from opengreeks.
- **A React front end** on TradingView Lightweight Charts v5. Its plugin system is the supported way to draw order blocks, fair value gaps, volume profiles and footprint cells.
- **A daily recorder of your own option-chain snapshots, running from day one.** No affordable Indian source sells historical bid/ask for expired options, so this record is what makes realistic backtests possible later.

marketcalls/OpenAlgo is the closest open-source template. It has about 3k stars, 36 broker plugins, and ships a GEX dashboard, an IV smile and a live option chain. Several features need honest labels because of Indian retail data limits:

- **Footprint and order flow** can only be approximated from broker depth snapshots, and no deep-depth broker feed covers SENSEX.
- **GEX** depends on a dealer-positioning assumption imported from the US that may be wrong for NSE.
- **Backtests** silently break if they ignore the April 2026 STT hike, three lot-size revisions and the September 2025 expiry-day move.

For your own use, the regulation is light: a static IP for order placement and staying under 10 orders per second. Showing explicit buy/sell suggestions to anyone else turns the tool into Research Analyst activity. All of this sits against a base rate of **91% of individual F&O traders losing money in FY25** ([Business Standard](https://www.business-standard.com/amp/markets/news/net-losses-of-traders-in-fo-widens-in-fy25-sebi-study-125070701221_1.html)). That base rate is the reason the risk score below is designed the way it is.

## OpenAlgo already solves a third of the problem

Indian open-source options tooling clusters in one serious project and a long tail of small experiments. **marketcalls/openalgo** (about 2,976 stars, AGPL-3.0, pushed November 2026) is the most complete India codebase. It includes 12 options tools:

- a multi-leg strategy builder with live greeks
- a live option chain
- historical greeks
- OI tracking
- max pain
- a rolling ATM straddle chart
- a 3D vol surface
- a GEX dashboard
- an IV smile

It sits on top of 36 broker plugins ([OpenAlgo README](https://raw.githubusercontent.com/marketcalls/openalgo/main/README.md)). Its architecture is worth copying in outline even if you never run it:

- **Backend:** Flask and Flask-SocketIO.
- **Front end:** React 19 with TypeScript, Vite, Tailwind and shadcn/ui.
- **Storage:** SQLite for operational state, and DuckDB ("Historify") for historical bars.
- **Streaming:** a unified WebSocket proxy that normalizes every broker's stream, with ZeroMQ as the internal bus ([OpenAlgo README](https://raw.githubusercontent.com/marketcalls/openalgo/main/README.md)).

Its greeks service makes the right modelling choices for Indian index options ([OpenAlgo docs](https://docs.openalgo.in/api-documentation/v1/data-api/optiongreeks)):

- **Black-76** priced against a per-expiry **synthetic future**.
- An explicit interest rate that defaults to zero.
- Newton-Raphson IV.

Two limits matter. OpenAlgo's backtesters handle portfolio allocation and SIPs, not intraday options strategies ([OpenAlgo docs](https://docs.openalgo.in/readme.md)). And AGPL-3.0 means copying its code into anything you later host for others creates source-disclosure obligations. Neither limit matters for a purely personal tool.

The rest of the field is small. VarunS2002's NSE Option Chain Analyzer (about 672 stars) is the best-known standalone analyzer, but it scrapes the NSE website ([repo](https://github.com/VarunS2002/Python-NSE-Option-Chain-Analyzer)). Most Indian GEX projects have 0–17 stars. The research found **no well-starred, maintained Streamlit or Dash option-chain app**. The serious work has moved to Python backends with React front ends.

| Repo | What to take from it | Caveat |
|---|---|---|
| [marketcalls/openalgo](https://github.com/marketcalls/openalgo) | Broker abstraction, WebSocket proxy, option chain, GEX, IV smile, Black-76 greeks design | AGPL-3.0; no intraday options backtester |
| [marketcalls/opengreeks](https://github.com/marketcalls/opengreeks) | Rust Black-76 greeks/IV. Self-reported ~0.3 ms to refresh a ~200-option NIFTY chain vs ~9 ms for vollib ([PyPI](https://pypi.org/project/opengreeks/)) | 27 stars; benchmarks are self-reported |
| [marketcalls/openalgo-charts](https://github.com/marketcalls/openalgo-charts) | TypeScript charting terminal for Indian markets | Young (about 190 stars) |
| [vollib/py_vollib](https://github.com/vollib/py_vollib) / [lballabio/QuantLib](https://github.com/lballabio/QuantLib) | Reference implementations for validating greeks in tests | Too slow or too heavy for live chain refreshes |
| [Matteo-Ferrara/gex-tracker](https://github.com/Matteo-Ferrara/gex-tracker) | Cleanest readable GEX-by-strike/expiry code (calls +, puts −) | US ×100 multiplier; inactive since 2023 |
| [aakash-code/GammaGEX](https://github.com/aakash-code/GammaGEX) | NSE GEX plus vanna/charm, IV skew and a 0–100 composite on OpenAlgo + Upstox | Single commit; appears to keep the US ×100 alongside lot sizes, a likely porting bug |
| [neeleshroy2023/gex-alerts](https://github.com/neeleshroy2023/gex-alerts) | GEX levels from the Upstox chain, with change alerts | 2 stars |
| [EazyDuz1t/EzOptions-Schwab](https://github.com/EazyDuz1t/EzOptions-Schwab), [simonro/Edge-GEX-Lab](https://github.com/simonro/Edge-GEX-Lab), [gammagrid/gammagrid](https://github.com/gammagrid/gammagrid) | UI patterns for GEX/DEX/vanna/charm by strike, gamma flip and walls | US data sources |
| [joshyattridge/smart-money-concepts](https://github.com/joshyattridge/smart-money-concepts) | FVG, BOS/CHoCH, order blocks, liquidity sweeps ([PyPI](https://pypi.org/project/smartmoneyconcepts/)) | v0.0.27, PyPI status "Planning"; pin the version |
| [bfolkens/py-market-profile](https://pypi.org/project/marketprofile/) | POC, value area, initial balance, HVN/LVN | BSD; dormant since 2020 |
| [sajal101agrawal/nse-option-chain-database](https://github.com/sajal101agrawal/nse-option-chain-database) | 5 years of bhavcopy-backed chain history, for IV rank and OI backfill | 0 stars; check it before relying on it |
| [anurag-roy/kite-option-chain](https://github.com/anurag-roy/kite-option-chain) | Next.js plus Kite option chain built from instruments and quotes | Stale since 2024 |
| Broker SDKs: [pykiteconnect](https://github.com/zerodha/pykiteconnect), [DhanHQ-py](https://github.com/dhan-oss/DhanHQ-py), [upstox-python](https://github.com/upstox/upstox-python) | Official clients, all pushed in Sept–Nov 2026 | — |

**Avoid these repos.** Three repos turned up by "gamma exposure" and "dealer gamma" searches look like GitHub malware or SEO bait: `RaeloidMystic294/flashalpha-js-resp`, `fableentrack98906/resp-orderflow-terminal` and `Turboheartblaze/resp-fortuna-vision-public-preview`. All three have about 42 stars, a push on the same day (2026-11-07), HTML as the language, random-looking owner names and a "resp-" naming pattern. Do not clone or run them. Treat any new repo with that same pattern the same way.

## A recorder-first architecture on a ₹1,000 budget

The design follows the production pattern seen across these repos:

1. One process ingests the broker WebSocket.
2. In-memory chain state is enriched with vectorized greeks every 1–3 seconds.
3. Derived metrics (PCR, max pain, GEX, OI change) are computed per snapshot.
4. A time-series store holds the history.
5. A FastAPI WebSocket layer serves a React chart.

The deliberate addition is a **snapshot recorder that writes every chain update, including bid and ask, to Parquet**. Fill realism in backtests depends entirely on stored bid/ask. Broker historical APIs return OHLC, OI and sometimes IV, but not historical quotes.

```mermaid
flowchart LR
  subgraph Sources
    D[Dhan Data API<br/>chain+greeks, expired options,<br/>20/200-level depth]
    K[Kite Connect or Breeze<br/>SENSEX/BFO ticks, 3k instruments]
    N[News: NSE/BSE RSS, publisher RSS,<br/>Marketaux]
    X[NSE reports: bhavcopy, FII/DII,<br/>participant OI, India VIX]
  end
  subgraph Backend [Python backend on one VPS with static IP]
    I[Ingest workers<br/>normalize ticks]
    S[(In-memory chain state)]
    G[Analytics engine<br/>Black-76 greeks via opengreeks,<br/>GEX, PCR, OI build-up, VWAP, profiles]
    R[Recorder<br/>Parquet partitioned by date/underlying/expiry]
    DB[(DuckDB over Parquet<br/>+ SQLite app state)]
    NL[News pipeline<br/>dedupe, entity link, FinBERT, LLM summary]
    SIG[Signal + risk engine<br/>rules, optional calibrated model]
    BT[Backtester<br/>vectorbt research, event-driven validation]
    API[FastAPI REST + WebSocket]
  end
  subgraph Frontend [React + TypeScript]
    C[Lightweight Charts v5<br/>primitives: OB/FVG/zones, profiles,<br/>markers: events]
    P[Panels: option chain, greeks, GEX,<br/>sentiment, news, signals, backtest reports]
  end
  D --> I
  K --> I
  X --> R
  N --> NL
  I --> S --> G --> API
  I --> R --> DB
  G --> R
  DB --> BT
  DB --> SIG
  G --> SIG --> API
  NL --> DB
  NL --> API
  BT --> API
  API --> C
  API --> P
```

| Layer | Choice | Why |
|---|---|---|
| Broker abstraction | Thin adapter interface of your own, or run OpenAlgo as a separate service | Brokers change APIs. OpenAlgo already normalizes 36 of them |
| Greeks/IV | opengreeks for live; py_vollib or QuantLib in tests | Black-76 against a synthetic forward avoids estimating dividends on NIFTY and SENSEX |
| Indicators | pandas-ta-classic or TA-Lib on the server; `trading-signals` (JS) for live incremental updates | The original `pandas-ta` is stuck on a beta release from Sept 2025 and rated low-health; `pandas-ta-classic` shipped 0.9.0 on 28 Oct 2026 ([depscope](https://mcp.depscope.dev/pkg/pypi/pandas-ta), [PyPI RSS](https://pypi.org/rss/project/pandas-ta-classic/releases.xml)) |
| SMC | `smartmoneyconcepts`, pinned, with parameters exposed in the UI | The only real open-source Python library for SMC |
| Storage | DuckDB over partitioned Parquet; add QuestDB only for full tick depth | Lowest operational burden; OpenAlgo and NautilusTrader both use DuckDB or Parquet |
| Backtesting | vectorbt for sweeps; custom loop or NautilusTrader for options fills | See the backtesting section |
| Chart | TradingView Lightweight Charts v5 (Apache-2.0, ~35 kB) | Free for personal use; plugin API for zones and profiles |
| API/UI | FastAPI + WebSocket; React, TanStack Query, Zustand | Same front-end stack OpenAlgo uses |
| Hosting | One VPS with a fixed IPv4 | A whitelisted static IP is mandatory for API order placement |

The charting choice needs one point made explicitly. TradingView's Advanced Charts library ships 100+ indicators and the full drawing toolset, but both proprietary TradingView libraries are **"only available to companies for use in public web projects"** and are not offered for personal or hobby use ([TradingView](https://www.tradingview.com/free-charting-libraries/)). A solo personal build therefore uses Lightweight Charts v5. It provides multiple panes, a separate markers module, and three plugin types ([TradingView blog](https://www.tradingview.com/blog/en/tradingview-lightweight-charts-version-5-50837), [plugin docs](https://tradingview.github.io/lightweight-charts/docs/plugins/intro.md)):

- **Series primitives:** rectangles tied to time and price, which can also render on the scales.
- **Pane primitives:** pane-wide overlays such as watermarks and shading.
- **Custom series:** your own data structure and rendering logic.

SciChart and Highcharts are commercial alternatives if you later want WebGL performance on huge tick sets.

## Dhan plus one BSE-capable feed covers almost everything

Order APIs are now free at nearly every Indian broker. Market data is where the costs and capabilities differ:

- **Zerodha** cut Kite Connect data (live plus historical) to **₹500/month** in May 2025. Its free Personal tier has no market data ([Kite forum](https://kite.trade/forum/discussion/comment/49590), [Marketcalls](https://www.marketcalls.in/fintech/zerodha-makes-trading-api-free-for-personal-use-bundles-historical-data-with-connect-api.html)).
- **Dhan** charges **₹499/month, or ₹399/month billed yearly**, for real-time data, history, depth and option chain ([OpenAlgo Dhan docs](https://docs.openalgo.in/connect-brokers/dhan)).

What makes Dhan the primary pick is what that price includes:

- An option chain that returns delta, gamma, theta, vega, IV and OI per strike ([Dhan docs](https://dhanhq.co/docs/v2/option-chain/)).
- **Expired options data:** five years rolling at 1/5/15/25/60-minute bars with OI and IV.
- 20-level and 200-level depth ([madefortrade](https://madefortrade.in/t/introducing-options-data-and-full-market-depth-on-dhanhq-data-apis/56937), [OneTradeJournal](https://onetradejournal.com/trading-apis/historical-data-api-india)).

Kite, by contrast, still serves no expired options; Zerodha says it is "evaluating" them ([Kite forum](https://kite.trade/forum/discussion/comment/53016/)). Kite also has no option-chain or greeks endpoint, so you build the chain from its instrument list.

Dhan has one coverage gap that matters for SENSEX. Its 20-level depth is explicitly "NSE Equity and Derivatives" only ([Dhan docs](https://dhanhq.co/docs/v2/20-market-depth)). The research also could not confirm that its option chain or expired data includes SENSEX. Kite's WebSocket does carry SENSEX, at 3,000 instruments per connection and 3 connections per key ([Kite docs](https://kite.trade/docs/connect/v3/websocket/)). Breeze ticks include BFO (BSE F&O) OI and are free with an ICICI Direct account ([breeze-connect](https://pypi.org/project/breeze-connect/), [OneTradeJournal](https://onetradejournal.com/trading-apis/historical-data-api-india)). The practical rule: **test Dhan with the SENSEX underlying in the first week**. If it works, Dhan alone is enough. If not, add Kite or Breeze.

| Source | Monthly cost | Use it for | Limits to know |
|---|---|---|---|
| Dhan Data API | ₹499 (₹399 yearly) + taxes | Primary chain with greeks; expired-options backtests; 20/200-level NSE depth | Option chain allows 1 unique request per 3 s; expired strikes are ATM-relative (±10 near-expiry index, ±3 otherwise) |
| Kite Connect | ₹500 | Stable ticks for 3,000 instruments, SENSEX index, intraday history | 5-level depth; no expired options; no chain/greeks endpoint |
| ICICI Breeze | Free with an ICICI account | BFO/SENSEX ticks, 1-second option history | 5-level depth; 1,000 candles per request; history depth disputed |
| Fyers Standard / Prime | Free / price not found | Backup feed; TBT 50-depth experiments (1 symbol on Standard, 15 on Prime) | 50 data requests per minute on Standard; exceeding the minute limit more than 3 times blocks you for the day ([Fyers](https://fyers.in/api-docs/v3/getting-started/plans-and-limits/)) |
| Upstox | Core free; Plus needed for expired instruments | `option_greeks` WebSocket mode; 30-level depth for 50 instruments | Plus price not verified ([Upstox](https://upstox.com/developer/api-documentation/announcements/expired-instruments-api)) |
| TrueData / Global Datafeeds | Roughly ₹1,500–2,500 live per forum users; archives by quote | Full historical tick archives, if you ever need them | Not needed for an MVP ([Tradingqna](https://tradingqna.com/t/need-reliable-tick-by-tick-data-for-indian-markets-suggestions/194950.md)) |
| Marketaux | $0 (100 requests/day) to $49 (10,000 requests/day) | Ticker-tagged news | India coverage depth not verified ([Marketaux](https://marketaux.com/pricing)) |
| NSE/BSE RSS and downloadable reports | Free | Corporate announcements, bhavcopy, FII/DII, participant OI | Do not scrape the HTML/API pages |

**Scraping nseindia.com is fine for a weekend prototype and wrong as a foundation.** NSE's Terms of Use, Clause 9, prohibits "any systematic or automated data collection activities". Clause 8 requires written permission to redistribute content ([NSE ToU](https://www.nseindia.com/static/nse-terms-of-use)). Its robots.txt disallows `/api/`, and it blocks cloud IPs ([Unofficed forum](https://forum.unofficed.com/t/update-nsepython-not-working-in-aws-google-cloud-and-webservers/670)). nsepython, jugaad-data and similar libraries therefore break whenever NSE changes its firewall rules. That fragility is exactly why the VPS-hosted app should use a broker API.

## How to build each feature, and which ones the data can honestly support

The test for each feature is whether **Indian retail data can actually support it**. Most features pass. Order flow and GEX pass only with caveats shown in the UI.

| Feature | Build approach | Realism with retail Indian data |
|---|---|---|
| Live quotes, candles, indicators | Broker WebSocket → 1-minute bar builder → pandas-ta-classic/TA-Lib; `trading-signals` for the forming bar | Full |
| Option chain + greeks | Dhan chain, or self-computed Black-76 against a synthetic forward | Full; compute your own for consistency |
| VWAP, anchored VWAP | Cumulative price×volume ÷ volume from session open or a clicked anchor | Full for futures and stocks. Index spot has no volume, so use the near-month future |
| Volume profile | Bin 1-minute (or tick) volume by price; render as a series primitive; POC/VAH/VAL | Good on futures. Spreading OHLC volume evenly across each bar's range is an approximation |
| Market profile (TPO) | 30-minute letter brackets per price bin; `marketprofile` for POC, value area and initial balance; custom series to draw | Full. No maintained JS TPO renderer was found, so you build this one |
| Order flow / footprint / delta | Classify each tick's volume change as buy or sell by LTP vs bid/ask (tick rule); aggregate per price per bar | **Approximate.** Broker ticks are conflated snapshots, not every trade |
| Liquidity / depth heatmap | Dhan 20/200-level or Upstox 30-level depth on a few ATM strikes and the future | NSE only; small instrument caps; no SENSEX |
| GEX, DEX, gamma flip | Γ·OI·contract units·S²·0.01 per strike; sweep spot to find zero-gamma | Computable; **the sign assumption is uncertain for India** |
| OI build-up, PCR, max pain | Per-contract price ΔOI classification; put/call OI ratios | Full (OI refreshes periodically, not per tick) |
| SMC zones, S/R, supply/demand | `smartmoneyconcepts` → rectangles via series primitives | Full, but definitions depend on parameters |
| Event history and replay | Event table + markers + `setVisibleRange`; replay via `series.update()` | Full |
| News summaries + sentiment | RSS/Marketaux → FinBERT → LLM for watchlist items | Good for headlines; validate the models yourself |
| Market mood composite | Z-scored India VIX, PCR, FII flows, breadth, momentum, gold/Nifty | Full, using NSE reports |

### Greeks and IV need a forward, a rate and the real expiry clock

NSE index options are European and cash-settled. Price them with **Black-76**, using as the forward either the ATM synthetic future implied by put-call parity or the near-month future. Use an explicit RBI/T-bill rate, and measure time to expiry in fractional years to the actual 15:30 IST close. Recompute the full chain every 1–3 seconds with opengreeks or fast-vollib, and keep py_vollib or QuantLib in unit tests as the reference.

Dhan's and Angel's broker-supplied greeks are useful for cross-checking. Angel users report values that differ from Sensibull's ([SmartAPI forum](https://smartapi.angelone.in/smartapi/forum/post/16123)). Your own engine is the only way to keep greeks consistent across live display, the snapshot history and backtests.

IV rank needs a daily ATM IV history. Reconstruct it from bhavcopy using `nse-option-chain-database` or jugaad-data, then extend it with your own recorder.

### Gamma exposure: the sign convention is the key decision

Almost every GEX repo uses the SqueezeMetrics/Perfiliev convention ([FlashAlpha](https://flashalpha.com/articles/how-to-calculate-gamma-exposure-gex-formula-worked-example)):

- GEX per strike = Γ × OI × multiplier × S² × 0.01.
- Calls are counted positive and puts negative, on the assumption that dealers are long calls (customers overwrite them) and short puts (customers buy protection).
- The source calls this "an assumption, not a law".
- The zero-gamma flip is the spot level where cumulative GEX crosses zero.

That customer-hedger story describes the US. In NSE index options, retail is widely reported to be a net option *buyer*, and the writers are prop desks and FPIs rather than designated market makers. A direct port of the US sign can therefore point the wrong way. The research found no source that validates an India-specific positioning model. The Indian GEX products are cautious too: FYERS ships Delta Flip and Gamma Flip but publishes no formula and says interpretation "depends on how market participants are positioned" ([FYERS](https://fyers.in/community/t/introducing-delta-exposure-and-gamma-exposure-on-fyers/24735)).

Build GEX with three explicit choices:

- **A selectable sign model:** classic (calls +, puts −), "writers short both", or a flow-signed variant inferred from OI build-up. Optionally inform it with NSE's participant-wise OI split (client/FII/Pro/DII).
- **The right multiplier.** Replace the US ×100 with lot size when OI is quoted in contracts, or ×1 when OI is in units, because broker APIs differ.
- **A proper zero-gamma calculation.** Use Perfiliev's method: recompute every option's gamma over a grid of hypothetical spot levels and find the root of total GEX. This is more accurate than interpolating between strikes.

Label the panel with the active assumption. GammaGEX's mix of a ×100 multiplier and separately configured lot sizes ([repo](https://github.com/aakash-code/GammaGEX)) shows how easily this goes wrong.

### Order flow is an approximation and should be labelled one

True NSE tick-by-tick data, meaning the full order book, comes only via a leased line or an authorized vendor. NSE's own pricing for even a Level 1 software product starts around **₹25.5 lakh a year** ([NSE](https://www.nseindia.com/static/market-data/real-time-data-subscription), [OneTradeJournal](https://onetradejournal.com/trading-apis/real-time-market-data-cost)). Kite's 5-level snapshots are, in one practitioner's words, not enough for order flow ([Tradingqna](https://tradingqna.com/t/need-reliable-tick-by-tick-data-for-indian-markets-suggestions/194950.md)).

The workable path:

- Subscribe to Dhan's 200-level depth, which updates on every order-book and trade-book change, or its 20-level feed (50 instruments per connection). Fyers TBT is an alternative for a handful of instruments.
- Restrict it to the NIFTY future and a few ATM strikes.
- Infer the aggressor side of each volume change with the tick rule.
- Render the result with `lightweight-orderflow-charts`, an npm package providing footprint custom series, session volume profile, VWAP and a delta subchart for Lightweight Charts ([pkgstats](https://www.pkgstats.com/pkg:lightweight-orderflow-charts)). Its licence and repo were not visible, so audit it before use.

Label the output **"approximate delta"**. For SENSEX there is no verified deep-depth broker source, so liquidity heatmaps and footprints should be NSE-only.

### Historical analysis: events, zones, similar setups and replay

The "how did the market behave around X" buttons reduce to four components:

- **An event store** with columns `event_type` (RBI_MPC, BUDGET, FOMC, CPI, ELECTION_RESULT, WEEKLY_EXPIRY, MONTHLY_EXPIRY), `timestamp_ist`, `importance` and `actual/consensus`. Draw low-importance events with the markers module and high-importance ones as shaded vertical bands from a primitive. Clicking a marker jumps the chart with `timeScale().setVisibleRange`.
- **A zone engine.** `smartmoneyconcepts` returns FVG top/bottom with a mitigation index, BOS/CHoCH levels, order blocks with volume, and liquidity sweeps ([PyPI](https://pypi.org/project/smartmoneyconcepts/)). Every output depends on `swing_length`, `close_break` and the mitigation rules, so expose those parameters in the UI. Validate visually against LuxAlgo's Pine version on the same data ([TradingView](https://www.tradingview.com/script/CnB3fSph-Smart-Money-Concepts-LUX/)), and reimplement rather than port it, because its licence was not confirmed. A swing pivot is confirmed only `swing_length` bars after it forms, so **every backtest and similarity search must key on the confirmation bar**, or it will look ahead.
- **A "similar setups" search.** Precompute a feature vector per bar or event: N-bar returns, ATR-normalized range, last BOS direction, distance to the nearest unmitigated OB/FVG, IV/PCR and DTE. Find nearest neighbours, list each match with its forward 1/5/20-bar outcomes, and let a click jump to it with the same zones overlaid.
- **Replay.** Call `setData` up to the cursor, then stream bars through `series.update()`. Stepping backwards is awkward because `setData` resets the axes, a known pain point the maintainers deferred to a future major release ([LWC issue #1518](https://github.com/tradingview/lightweight-charts/issues/1518)). Save and restore the visible logical range on each step back. Hide every event, zone and indicator stamped after the cursor.

### News and market sentiment cost almost nothing

The pipeline:

1. Ingest NSE/BSE announcement RSS ([NSE RSS](https://www.nseindia.com/static/rss-feed)) plus publisher RSS headlines, with Marketaux as an option.
2. Deduplicate by URL hash and headline similarity.
3. Map company names to NSE symbols.
4. Score headlines locally with FinBERT.
5. Send only watchlist and F&O-stock items to an LLM for a 2–3 line summary and a structured verdict (sentiment, event type, horizon).
6. Aggregate a time-decayed score per symbol.

At a few hundred articles a day on a small model, the LLM cost should be in the single-digit dollars per month. That is an estimate, not a quoted price.

India-specific FinBERT fine-tunes exist but report no evaluation metrics:

- `kdave/FineTuned_Finbert` was trained on GPT-generated labels ([HF](https://huggingface.co/kdave/FineTuned_Finbert)).
- `ArpitJha/Indian-FinBert` is an MIT LoRA adapter on ProsusAI/finbert ([HF](https://huggingface.co/ArpitJha/Indian-FinBert)).

Hand-label a few hundred Indian headlines to benchmark these against generic FinBERT and the LLM before trusting any of them. Store headlines, links and your own summaries, not full article text.

For a market-mood gauge, copy Tickertape's Market Mood Index recipe ([Tickertape](https://help.tickertape.in/support/solutions/articles/82000143107-how-is-mmi-built-)):

- **Components:** FII activity, volatility and skew, momentum, breadth, price strength and gold demand.
- **Method:** z-score each component against a 45-day rolling mean and SD, map it to 0–100, and equal-weight.

Source the inputs from NSE's downloadable reports or broker APIs: India VIX, PCR, FII/DII cash and participant OI, and advance/decline.

## Backtests break on costs, lot sizes and expiry dates

No general open-source backtester ships Indian option data. The engine matters less than the data model:

- **NautilusTrader** is the strongest engine for this job. It has native `OptionContract` and `OptionSpread` types, an option-chain manager with ATM-relative and delta-based strike selection, and quote-driven fills against the replayed best bid/offer. It reads backtest data from a Parquet catalog you build yourself, and it does not model queue position ([NautilusTrader docs](https://nautilustrader.io/docs/latest/concepts/options/)).
- **vectorbt** suits fast parameter sweeps on the index or on a prebuilt per-strike premium series.
- **backtesting.py and Backtrader** are single-feed prototyping tools only, and Backtrader is unmaintained ([AutoTradeLab](https://hn.jakechampion.name/reader/https://autotradelab.com/blog/nautilus-vs-vectorbt-vs-freqtrade-20-python-quant-trading-frameworks-compared)).
- **AlgoTest and Tradetron** are commercial references. AlgoTest starts at ₹499/month with 25 free backtests a week. Tradetron offers best, worst and mid fill scenarios ([AlgoTest](https://algotest.in/blog/best-backtesting-software-for-options-trading-in-india/)). Use them to cross-check a few strategies.

Expiry rollover is a data-modelling problem, not a framework feature. A long weekly option is a new instrument every week, so a "continuous ATM" series has to be rebuilt from a rule applied with the expiry calendar as it stood on each historical date.

Indian contract terms changed repeatedly in 2024–2026, so any backtest that hard-codes today's values corrupts its own history. On costs: a ₹100-premium NIFTY lot of 65 costs about **₹63 to round-trip at Zerodha's rates, roughly 1% of premium before spread**. A ₹20-premium lot costs about ₹50, nearly **4%**, because the ₹20-per-order brokerage dominates small premiums. Both figures are calculated from Zerodha's published rates; they are not quoted anywhere.

| Check | What to model | Source |
|---|---|---|
| Cost stack | ₹20 per order; STT 0.15% of sell premium and 0.15% of intrinsic value on exercise (from 1 Apr 2026, up from 0.10%/0.13%); NSE txn 0.03553%, BSE 0.0325%; GST 18% on brokerage + fees; stamp 0.003% on buys; SEBI ₹10/crore | [Zerodha charges](https://zerodha.com/charges/), [ICICI Direct](https://www.icicidirect.com/ilearn/futures-and-options/articles/stt-changes-in-budget-2026-what-f-o-traders-should-know) |
| Lot sizes as a dated table | NIFTY 25→75 (20 Nov 2024) →65 (from the 6 Jan 2026 weekly); BANKNIFTY 15→30 (Nov 2024) →35 (Apr 2025) →30 (Dec 2025); SENSEX 10→20 (Nov 2024) | [Zerodha Z-Connect](https://zerodha.com/z-connect/business-updates/sebis-new-rules-for-index-derivatives-heres-whats-changing), [Zerodha bulletin](https://zerodha.com/marketintel/bulletin/429705/revision-in-lot-size-of-index-derivative-contracts-from-december-30-2025), [Fyers](https://fyers.in/notice-board/revision-in-market-lot-for-index-derivative-contracts-from-25th-april-2025/) |
| Weekly availability | Since 20 Nov 2024, only one weekly index per exchange: NIFTY (NSE) and SENSEX (BSE). BANKNIFTY is monthly-only | [Zerodha bulletin](https://zerodha.com/marketintel/bulletin/392870/discontinuation-of-weekly-derivatives-contracts-from-november-2024) |
| Expiry weekday | NSE Thursday → Tuesday and BSE Tuesday → Thursday for contracts expiring from 1 Sep 2025; apply holiday shifts | [Moneylife](https://www.moneylife.in/article/nse-equity-fo-contracts-to-expire-on-tuesdays-bse-on-thursdays-from-1st-september/77434.html) |
| Fills | Buy at ask, sell at bid. With only OHLC/LTP, add a spread model by moneyness, DTE and time of day (widest at the open, far OTM, and the last hour of expiry day); ₹0.05 tick; report best- and worst-case fills | Design; spreads must be measured from your own recorder |
| Theta and IV crush | Use recorded premiums or recorded IV, never constant-IV pricing; tag event days | [Upstox](https://upstox.com/learning-center/futures-and-options/options-trading-strategies-why-expiry-days-can-wipe-out-profits/article-1959/) |
| Exercise | Choose explicitly between squaring off before 15:30 and letting ITM options exercise, which incurs exercise STT and brokerage | [Zerodha charges](https://zerodha.com/charges/) |
| Expired-data quirks | Dhan's expired strikes are ATM-relative, so the actual strike drifts across timestamps, and its end date is non-inclusive | [OneTradeJournal](https://onetradejournal.com/trading-apis/historical-data-api-india) |
| Regime splits | Validate separately around Nov 2024, Sep 2025 and Apr 2026; never extrapolate BANKNIFTY weekly results | Design |
| Look-ahead | Signal on bar close, fill on the next bar's ask; use SMC confirmation bars; no end-of-day OI or IV inside intraday logic | Design |
| Overfitting | Walk-forward folds with purge and embargo; untouched final holdout; deflated Sharpe | Design |
| Capital granularity | Flag when one minimum lot exceeds the per-trade risk budget | Design |

## A risk score that measures required move against typical move

The base rate sets the design constraints. SEBI found that **91% of individual equity-derivative traders lost money in FY25**, with net losses after costs of **₹1,05,603 crore**, up 41% on FY24 ([Business Standard](https://www.business-standard.com/amp/markets/news/net-losses-of-traders-in-fo-widens-in-fy25-sebi-study-125070701221_1.html)). The average loss per trader was **₹1,10,069**, against ₹86,728 in FY24, when 91.1% lost ([Value Research](https://www.valueresearchonline.com/stories/225398/average-trader-lost-rs-1-1-lakh-fo-fy25/)). A government figure for FY26 reportedly puts retail F&O losses at ₹91,685 crore with an average of ₹1.17 lakh; only the headline was seen ([Moneylife](https://www.moneylife.in/article/brh-wealth-kreators-case-sc-stays-86-lakh-award-against-cdsl-over-unauthorised-pledge-of-investors-shares/article/retail-fo-traders-lose-91685-crore-in-fy2526-despite-sebi-curbs-average-loss-hits-117-lakh-govt/81318.html)).

The engineering conclusion is that an entry engine has to earn its suggestions against that distribution. **"No trade" should be the default output**, and signal strength should be kept separate from risk.

**The entry signal** is a rule-based confluence score from 0 to 100 with five components:

- **Trend:** price vs VWAP and EMA 20/50, higher-timeframe alignment, ADX.
- **Momentum:** RSI/ROC, opening-range breakout.
- **Volatility regime:** India VIX level and percentile, ATR percentile, ATM IV rank.
- **Options positioning:** PCR and its change, OI build-up class, OI walls as support/resistance, distance from max pain.
- **Timing:** DTE, minutes since open, event flag.

**The risk score** is a separate number, built around a question a trader can check: *how far must the underlying move to break even, net of the cost stack and spread, compared with how far it typically moves in the holding window?* Typical move comes from ATR or from the IV-implied move. Penalties are layered on top for:

- theta burn per hour as a percentage of premium
- spread as a percentage of premium
- high IV percentile (crush risk)
- 0-DTE and expiry-day afternoon far-OTM strikes
- proximity to scheduled events
- strike distance in ATR units

Size positions with fixed fractional risk of 0.5–1% of capital, or at most quarter-Kelly. With NIFTY at 65 units per lot, small accounts will often see the **"minimum lot exceeds risk budget"** flag. The engine should show that flag rather than round down the risk.

An optional ML layer can come later. A LightGBM model with triple-barrier labels ("premium hits +X% before −Y% or a time stop, after costs") must be trained only on features available at snapshot time, validated with purged walk-forward folds inside each regime, and calibrated (isotonic or Platt) so the UI shows an honest probability. No published, validated India-specific scoring framework was found. This design is standard quant practice, not a proven edge.

## Personal use is lightly regulated; sharing signals is not

The SEBI retail algo framework (circular of 4 Feb 2025) became mandatory for all brokers from **1 April 2026** after a glide-path extension ([SEBI](https://www.sebi.gov.in/legal/circulars/feb-2025/safer-participation-of-retail-investors-in-algorithmic-trading_91614.html), [SEBI extension](https://www.sebi.gov.in/sebi_data/attachdocs/sep-2025/1759232056254.pdf)). Its main requirements for a personal app:

- **Static IP for order placement.** Orders must come from a broker-whitelisted static IP. Data-only use needs none ([Zerodha](https://zerodha.com/z-connect/general/a-comprehensive-overview-of-nses-circular-on-the-new-retail-algo-trading-framework)).
- **10 orders per second.** Below that rate, a self-built algo needs no exchange registration. Only one API key per user may run such an unregistered algo, and orders carry a generic algo ID.
- **Session and IP rules.** IP changes are limited to about once a week, and API sessions must end before the next trading day ([Kotak Neo](https://www.kotakneo.com/investing-guide/articles/retail-algo-trading-rules-nse-circular/)).
- **Broker-specific:** Dhan allows two static IPs and has required one since January 2026 ([OpenAlgo Dhan docs](https://docs.openalgo.in/connect-brokers/dhan)).

Sources differ on whether the 10-OPS limit applies "per segment per exchange" or "per exchange". Design for the stricter reading ([Sansa Legal](https://www.sansalegal.com/post/sebi-algorithmic-trading-framework-2026-what-retail-traders-in-india-must-know)).

The bigger line is around research. SEBI's 2025 RA FAQs, as summarized by compliance commentators, say **algorithm-generated buy/sell/hold recommendations on Indian securities need Research Analyst registration whether free or paid**. Purely educational content and general commentary without calls or targets do not ([ComplianceCalendar](https://www.compliancecalendar.in/learn/when-sebi-research-analyst-registration-is-not-required)). Black-box strategy providers need both RA registration and exchange empanelment ([Zerodha](https://zerodha.com/z-connect/business-updates/explaining-the-latest-sebi-algo-trading-regulations)). No SEBI text addresses a tool that suggests trades only to its own builder; the position below is inferred from the definitions.

| Do | Don't |
|---|---|
| Run signals for your own account only | Post or forward "Buy NIFTY 24500 CE" style outputs to friends, Telegram or social media without RA registration |
| Place orders from a whitelisted static-IP VPS, well under 10 OPS (design for the per-exchange reading) | Run orders for non-family accounts on your credentials or IP; that is what the static-IP rule targets |
| Use broker APIs or licensed vendors for anything hosted | Scrape nseindia.com from a server or redistribute NSE content (ToU Clauses 8 and 9) |
| Store headlines, links and your own summaries | Republish full news articles |
| Keep shared versions to data and indicators (PCR, OI, GEX), with no calls or targets | Sell or rent the strategy as a black box without RA registration plus empanelment |
| Check licences: AGPL (OpenAlgo), LuxAlgo Pine terms, `lightweight-orderflow-charts` | Embed TradingView Advanced Charts in a personal project; it is licensed only to companies' public projects |

## Ship the recorder in week one and the signal engine last

The order of the roadmap follows from the data constraints. Recorded bid/ask history makes every later feature more realistic, so recording starts before anything else. The signal engine comes last because it needs a trustworthy backtester to validate it. Durations are rough estimates for evening-and-weekend work.

| Phase | Scope | Exit criterion |
|---|---|---|
| **0. Foundations (1–2 weeks)** | Open a Dhan Data API account (test SENSEX coverage) plus Kite or Breeze if needed; VPS with static IP; ingest worker; **Parquet recorder of chain snapshots with bid/ask, OI, IV and greeks**; dated `contract_spec` and holiday/expiry calendar tables | The recorder has run unattended for 5 sessions |
| **1. MVP cockpit (3–5 weeks)** | FastAPI + React + Lightweight Charts; candles with VWAP/EMA/RSI; live option chain with your own Black-76 greeks; PCR, OI build-up, max pain, India VIX panel | Replaces your broker screen for watching NIFTY/SENSEX |
| **2. History explorer (3–4 weeks)** | Event store and markers; click-to-jump; SMC zones (FVG/OB/BOS/liquidity) with parameter controls; S/R and supply/demand; bar replay | You can answer "what did NIFTY do the last 8 RBI days" in two clicks |
| **3. Backtester (4–6 weeks)** | vectorbt sweeps on the index; event-driven options simulator on Dhan expired data plus your recorder; full cost stack; regime splits; best/worst fills; cross-check against AlgoTest | One strategy reconciles with AlgoTest within its fill bands |
| **4. Positioning analytics (3–4 weeks)** | GEX/DEX with selectable sign model and zero-gamma sweep; volume profile and TPO on the future; IV rank/skew | Every panel shows its assumption label |
| **5. Order-flow approximations (2–3 weeks, optional)** | Dhan 20/200-level depth on the future and ATM strikes; tick-rule delta; footprint and depth heatmap via `lightweight-orderflow-charts` | NSE-only, labelled "approximate" |
| **6. News and mood (2 weeks)** | RSS/Marketaux → FinBERT → LLM summaries; MMI-style composite | Hand-labelled benchmark completed |
| **7. Signals and risk score (ongoing)** | Confluence score, separate required-vs-typical-move risk score, sizing guardrails, paper trading log; ML only after 3+ months of recorded data | Paper results tracked against backtest expectations |
| **8. Execution (optional)** | Order placement through the broker API with kill switch, OPS throttle and daily loss cap | Stays under 10 OPS; personal account only |

## Conclusion

Data access is no longer the hard part of a personal Indian options terminal. Two broker subscriptions cost less than a single TradingView Premium plan, and OpenAlgo plus Lightweight Charts cover most of the plumbing. What remains hard is **epistemic honesty about what the data supports**. A retail order-flow chart is an inference from snapshots. An Indian GEX number embeds an imported, unverified view of who is short gamma. A backtest is only as good as its record of a contract market that changed lot sizes three times and expiry weekdays once in eighteen months. The most valuable thing you can build is therefore not any single indicator but a **proprietary, timestamped archive of bid/ask chains**. It turns every later feature from an approximation into a measurement, and no vendor sells it cheaply.

The same honesty decides the regulatory question. A tool that shows data and an explicit risk score, and that frames entries as "required move vs typical move", stays useful to its builder and close to the safe side of the RA line. A tool that emits strike-specific calls becomes regulated the moment anyone else sees them. Building the risk score first, and treating "no trade" as a legitimate output, is both the defensible engineering choice and the defensible legal one.

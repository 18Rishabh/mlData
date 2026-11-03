# Three-index market desk: evidence, scenarios, and seven-day context

Research and implementation scope: 2026-09-18. Indices: NIFTY, BANKNIFTY, SENSEX.
Updated preference (2026-09-19): **seven completed trading sessions before today**,
identified by returned daily bars. No-bar dates do not consume rows; insufficient
returned history remains explicit. See mobile-and-alerts.md for current behavior.

## Publicly documented workflows

- [Sensibull](https://sensibull.com/) groups option chains, OI, IV/Greeks, and
  broader positioning tools. Apply the principle of linked price/option context.
- [Bloomberg's equity volatility analytics](https://data.bloomberglp.com/professional/sites/10/750114_Real-Time-Volatilities.pdf)
  illustrates option-monitor and volatility-surface workflows. Our first version
  exposes ATM premiums/IV and historical positioning rather than a fabricated
  volatility surface or unverified institutional positioning.
- [Bookmap](https://bookmap.com/en/features) visualizes actual market-depth and
  transaction data. A cash-index OHLC series does not contain resting orders.
  Price-derived demand/supply candidates must be distinguished from order flow.
- [TradingView volume profiles](https://www.tradingview.com/support/solutions/43000502040-volume-profile-indicators-basic-concepts/)
  organize traded volume by price. Index volume is not a substitute for an actual
  futures/ETF volume feed. Volume confirmation remains unavailable here.
- [Fidelity ADX](https://www.fidelity.com/viewpoints/active-investor/average-directional-index-ADX)
  distinguishes strength from direction. [ATR](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/atr)
  measures volatility, useful for scaling a breakout buffer.

These sources document capabilities, not proof that a trader or dashboard is
profitable. The implementation below is our explicit rule design, not a claimed
institutional strategy or a forecast with a calibrated probability.

## Dashboard design

1. Three-index monitor: live price/change, quality, and selected index.
2. Candlestick chart: 1m/5m/15m, EMA20/50, previous-day high/low and opening range.
3. Trend matrix: direction, EMA alignment, RSI, Wilder ATR/ADX and DI; closed bars
   only, sufficient history required, overnight gaps excluded from gap detection.
4. Breakout evidence: level, buffer, candle close, follow-through, rejection, and
   failed break back through the level. A wick beyond a level is not confirmation.
5. Conditional scenarios: what would strengthen continuation/reversal and what
   invalidates that scenario. No prediction of what must happen next.
6. Demand/supply candidates: confirmed swing pivots with ATR-sized zones. These
   are price-derived observations, not identified institutional orders.
7. Options: OI totals/deltas, previous-day PCR where complete, ATM premiums/IV,
   largest per-strike increases/decreases, and price/OI quadrants where available.
8. Seven-trading-session table: index OHLC/returns, rolling ATM call/put OI and IV,
   explicit missing dates, historical sampling times, and contract-roll caveats.

## Rule specification

- Aggregate complete 1-minute candles into 5m and 15m bins anchored at 09:15 IST.
  Exclude a bin if a constituent minute is absent or the bin has not closed.
- EMA20/50 indicates alignment; RSI14 describes momentum; ADX14/DI describes
  strength/direction; ATR14 scales recent realized range. Use Wilder smoothing.
- Breakout candidate: a closed 5m bar beyond a known level by 0.15 * ATR14.
  Follow-through: two consecutive closes outside. Failure: an observed close back
  inside after a buffered breach within the latest three 5m bars. Rejection:
  a wick through the level followed by an inside close. These thresholds are
  experimental and versioned, not backtested success rates.
- Previous-day high/low and the first 15 complete minutes define reference levels.
  Opening-range checks start after that range has closed, preventing look-ahead.
- Pivot zones require two completed bars on each side; the two-bar confirmation
  delay is explicit. A later close through the zone invalidates it.
- Stale/unverified live inputs withhold live trend classifications and scenarios.
  Historical figures remain inspectable with their original dates/timestamps.

## Historical-data truthfulness

[Dhan daily history](https://dhanhq.co/docs/v2/historical-data/) supplies past index
bars. [Dhan rolling options](https://dhanhq.co/docs/v2/expired-options-data/) supplies
ATM-relative expired-option series, including OI, IV, strike, and spot. Live probes
returned data for all three indices. Request both call and put series and display
the actual observed dates and selected strikes.

Rolling ATM histories can change strike and expiry. They are **not** the historical
full chain, a constant-contract return series, or a historical full-chain PCR.
Do not fill a missing rolling date from another contract or label an early sample
as the session close. Display the latest returned sample time per date.

The live chain's previous-OI fields support previous-day OI comparison on its
current expiry. Exact seven-day full-chain comparisons need actual saved chain
snapshots. Start a durable local SQLite archive (one snapshot/minute/index while
the backend is running during normal market hours), preserve expiry/strike identity,
and show which dates are covered. Until coverage exists, mark it unavailable.
SQLite is a pragmatic local store for this personal app; PostgreSQL migration and
an independent always-on ingestion service remain later scaling steps.

Seven-session index change uses the latest completed-session close versus the last
returned close before the selected session window, with the baseline date shown. Prior-day change is against the
broker's previous close. Partial current-day bars are labelled live/partial.

## Verification

37 tests pass, including SENSEX routing, session aggregation, no-look-ahead opening
ranges, breakout rejection/failure, indicator warm-up, seven-date gaps, rolling
parsing, expiry-aware comparisons, restart persistence and missing data. All three
live endpoints and the frontend build passed. Browser and full-session soak
validation remain pending. See [measured results](three-index-verification.md).

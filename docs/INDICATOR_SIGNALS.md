# Indicator events and exact-option charts

Reviewed and deployed 23 September 2026. No Telegram test sent. Exact option
chart data was verified read-only after deployment; pre-market signals remained
paused. Active indicator alert delivery has not yet been observed.

The Overview chart now offers EMA20/30/50, SMA22/33, Bollinger 20/2,
Supertrend ATR10 x3, optional RSI/ADX/DI and MACD panes, and latest-event markers.
Oscillator/SMA history is bounded to 120 completed bars; EMA history to 240.
One marker groups simultaneous events; the signal panel explains every event.
The panel uses completed 5-minute candles; chart lines follow the selected timeframe.

Telegram index monitoring adds independent 5m indicator events. A 15m alignment
is context, not a prerequisite. Existing setup confirmation rules are unchanged.
Existing freshness, simulated-data suppression, startup/recovery baselines,
persistent deduplication and 10-minute per-family cooldown remain. New indicator
alerts require adjacent monitored 5m closes; missing cycles are not replayed.

Rules:
- EMA20/30 and SMA22/33: previous fast <= slow, current fast > slow (bullish);
  reverse for bearish. Equality alone does not trigger an event.
- RSI14 crossing 50, MACD12/26 crossing EMA9 signal, +DI/-DI crossings.
- ADX14 crossing below 20: weak trend / sideways risk; crossing above 25:
  stronger trend, with DI supplying direction. Neither proves a range or breakout.
- Supertrend direction switch; close moving outside Bollinger upper/lower band.
- FVG: third candle low > first high or high < first low, consecutive closed bars.
  This is a three-candle range pattern, not proof no trades occurred in the region.
- BOS: first close across latest two-left/two-right confirmed pivot in an 80-bar
  search window. Pivot must be known before the crossing candle.
- BOS structure label (2026-11-10): the break is compared with the last two confirmed swing highs and lows.
  Against an earlier lower-high/lower-low (or higher-high/higher-low) sequence = CHOCH (change of character);
  with it = CONTINUATION; otherwise UNCLEAR. Event key stays BOS_UP/BOS_DOWN (same alert families and
  cooldowns); `structure` field and title carry the label. No independent evidence that CHoCH predicts.
- Order-block candidate: full range of last opposite candle within ten bars before
  that BOS. Explicit heuristic; no institutional-order inference or retest promise.

Each alert describes the event, overall 5m context, numeric momentum/strength,
15m context and whipsaw concerns. Indicators share price inputs; counts are not
probabilities or independent confirmations. No automatic Buy/Sell recommendations.

Options -> expiry explorer -> Exact option-contract chart -> strike + CE/PE ->
Load option chart. Exact chain security ID must match current public-master lot
metadata; unavailable/mismatched contracts fail without nearest substitution.
Requests share Dhan pacing and bounded candle cache (60s); only an opened chart
polls. Contract changes cancel prior requests. No background option alert watchlist
is created: Telegram still monitors NIFTY/BANKNIFTY/SENSEX, not the selected option.
Bullish PE premium is not bullish index direction.

Options get session VWAP from typical-price candle volume, only after observed
session open and with no missing bars/volume. This is a candle approximation,
not tick VWAP. Index VWAP remains unavailable. Historical current-master matching
identifies the contract, not authentic historical master validity for paper replay.
OI distribution remains on Options; it is not a volume-at-price/OI-profile overlay.
The screenshot's ambiguous AD 10 indicator is not guessed or enabled.
Daily pivots remain references; their existing calendar-coverage caveat remains.

Source review: https://zerodha.com/varsity/chapter/moving-averages/ (EMA and crossover
interpretation/whipsaws); https://dhanhq.co/docs/v2/historical-data/ (exact security,
OPTIDX minute history). Existing indicator formulas retain their documented seeds.
Read-only NIFTY option candle access was verified after deployment; real signal
delivery has not been observed.
Browser checks use intercepted synthetic responses, never actual market signals.

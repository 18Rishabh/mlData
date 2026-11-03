# Crossover evidence review and implementation plan

## Two-chart release - deployed 24 September 2026

Reviewed requested EMA/SMA presentation against existing source and retained
closed-bar/freshness/cooldown rules. Price panel defaults to EMA20/50 and SMA50;
EMA30 remains optional. Second pane defaults to MACD/signal, with RSI and ADX/DI
tabs. One chart engine shares time, zoom and crosshair across both panes.
Historical cross arrows carry short labels. Tap a marked candle or select an
event for the nearby explanation and RSI/ADX evidence available at that candle.
Historical markers are reconstructed from plotted values (including their
rounding), cover only available series history, skip gaps, and never trigger
notifications. Current zones are not retrospectively used as supporting evidence.
The lower indicator is selected separately; missing warm-up stays unavailable.

EMA20/SMA50 now also has a first-supporting follow-through event within three
adjacent bars, under the same evidence rule as EMA20/30. No repeat on subsequent
supporting candles. Raw cross and later support remain distinct. Existing live
monitor startup baseline and 10-minute per-family cooldown remain unchanged.
Broader context, early watches, 15m events and automatic option-chain explanations
from the preceding local work are included; no NSE/manual-CSV features included.

131 backend tests, 41 frontend helpers, 48 SSR checks and production build pass.
Chrome desktop/mobile 1366/390/320 checks pass historical selection, momentum
tabs, timeframe reset, chart/readout and prior UI workflows. Mobile screenshot
inspected. Cloud assets match local build: index-BWEu9Wx3.js / index-BH8WHQie.css.
Pre-market postflight healthy at 24 Sep 08:40 IST; no Telegram test or live-market
delivery observation. Rollback index-desk:before-two-chart-20260924.

23 September 2026. User requested detailed source review, then plan/review/implement/deploy.

## Source review

Read the complete rendered pages in headless Chrome after web text extraction
omitted their bodies. Saved read-only text under ignored .verification.

- [Dhan article](https://dhan.co/blog/trading-strategies/ema-sma-crossover-strategy-for-traders/):
  discusses EMA vs SMA, examples 9/20, 20/50 and 50/200, price holding beyond
  averages, volume and support/resistance checks, and sideways-market whipsaws.
  Its FAQ instead mentions 9/21. These are examples, not validated parameters
  for this app; we do not adopt its accuracy/efficacy marketing claims.
- [Chartink scanner](https://chartink.com/screener/bullish-ema-20-30-scanner):
  daily cash-stock EMA20 crossing above EMA30, high above 40, EMA200 at least
  the daily open. It does NOT require price above EMA200. Those stock-selection
  rules and displayed scanner outcomes do not establish intraday index performance.
  No scanner trade instruction or stop placement was copied into execution.

## Plan and rule review

Keep raw crosses visible, add explanatory evidence and separate later follow-through.
Do not change existing setup-confirmation/alert freshness/cooldown rules. Current
assessment is not a probability or a Buy/Sell recommendation. Use all available
completed warm-up bars; never seed EMA200 from truncated chart display history.

Our explicit experimental definitions (not attributed to the articles):
- Strong candle: directional body >=50% of high-low, close in directional outer
  quarter, beyond both averages. Zero range fails, not a division by zero.
- RSI14 >50 bullish / <50 bearish; high RSI does not independently imply reversal.
- EMA50 and EMA200: price on the directional side AND one-bar slope agrees.
  A missing EMA200 slope needs 201 bars and remains unavailable, never a passed filter.
- Average separation below 0.10 ATR14, ADX14 below 20, or >=2 actual adjacent
  crosses in the last 10 bars flags elevated whipsaw risk. Cross counts never
  bridge sessions or missing bars. Missing/zero ATR cannot pass separation.
- Verdict priority: high whipsaw risk, missing evidence, mixed/wait, supporting
  evidence. Equal averages have no direction. A new cross always waits for a
  later completed candle even if the other checks agree.
- EMA20/30 follow-through event: first supporting assessment within the next
  three contiguous bars, averages maintain direction and closes hold beyond
  both from the cross onward. Repeated strong bars do not repeat confirmation.
- EMA20/SMA50 is added as a distinct event/comparison; SMA22/33 remains separate.
- EMA200 and SMA50 are optional chart overlays. Periods count selected-frame bars.
- Slow average and confirmed two-left/two-right swing on the protective side are
  contextual invalidation references. Missing swings remain unknown. No stop order,
  sizing, guaranteed risk cap, tick rounding or option-premium stop is inferred.
- Volume is optional context: current candle / prior 20-bar average, 1.5x labelled
  expansion. Missing or zero baseline remains unavailable; it is not a mandatory
  index filter. EMA/RSI agreement reuses price data, not independent evidence.

## Presentation and safeguards

UI shows support, risks/missing checks, what to wait for and invalidation references.
Telegram crossover headers include the verdict so a bullish cross with high risk
is not presented as an unqualified bullish call. Exact options remain chart-only;
index direction and option premium direction are not interchangeable.
Stale, incomplete, future and simulated inputs keep existing suppression. Initial
monitor baseline does not replay old crosses. No live orders or Telegram tests.

## Release verification

Deployed after 118 backend tests, 36 frontend tests, 45 SSR checks, build and
Chrome assessment QA at three widths. All three live index APIs returned usable
reviews during postflight; monitoring healthy. No Telegram test; actual delivery
of a newly graded crossover alert remains unobserved. See SESSION_HANDOFF.md.

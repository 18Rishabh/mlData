# Candlestick observations and timeframe policy

Researched, reviewed and deployed on 2 October 2026. See SESSION_HANDOFF.md for production verification and the separate broker-access limitation.

## What the sources support

- [Zerodha hammer and shooting star](https://zerodha.com/varsity/chapter/single-candlestick-patterns-part-3/): shape needs prior trend context; long shadow at least twice the real body. Identical shapes in different trends have different interpretations. Examples include failures, not a validated intraday success rate.
- [Zerodha engulfing](https://zerodha.com/varsity/chapter/multiple-candlestick-patterns-part-1/): a two-candle real-body pattern interpreted with the preceding trend.
- [CME chart types](https://www.cmegroup.com/education/courses/technical-analysis/chart-types-candlestick-line-bar): chart intervals depend on trading horizon; candles summarize OHLC over that interval.
- [CME reversals](https://www.cmegroup.com/education/courses/technical-analysis/technical-patterns-reversals): completion and confirmation matter; patterns are indications rather than certainties.
- [Schwab reversal observations](https://www.schwab.com/learn/story/ways-traders-spot-rallys-potential-end): bearish engulfing after a rally is a potential warning to corroborate with other evidence.
- [John Bollinger](https://www.bollingerbands.com/bollinger-band-rules) and [Fidelity RSI](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/RSI): band touches and oversold readings alone do not establish reversal. Extremes can persist in trends. Neither validates RSI24 plus lower-band close as usually successful.

These are educational descriptions, not independent tests of our exact rules on NIFTY/BANKNIFTY/SENSEX. There is no measured win rate or established universally best intraday interval here. Agreement among price indicators is not independent evidence.

## Timeframes and timing

Use **15m closed bars for new PATTERN WATCH and CANDLE WATCH notifications**. Use 5m for earlier chart observations; existing regular indicator/setup notifications keep their existing policy. This is a frequency-versus-delay choice, not a demonstrated accuracy improvement. No new 1m pattern notifications.

A directional candle formation appears on the chart after it closes. Only a later closed 15m candle strictly beyond its frozen range, within the next two candles, qualifies for CANDLE WATCH. Thus follow-through is observed 15–30 minutes after the pattern close. An opposite range close cancels the pending view. A gap, new session or expiry cancels it too. Intrabar wicks do not count as closing breaches. Formation and follow-through retain separate timestamps. No startup/recovery replay; existing cooldown/dedup apply.

The RSI/Bollinger recovery window remains three bars: 45 minutes on 15m, 15 minutes on 5m. These are observation expiry windows, **not trade holding periods**. A suitable holding horizon or performance ranking requires separate historical out-of-sample evaluation, regime analysis and costs. No such study was performed here.

## Exact local rules

All ratios below are operational definitions, not optimized research results:

- Context: three consecutive prior same-session closes falling for bullish candidates, rising for bearish candidates. This is a local trend proxy, not a major-trend reversal claim.
- Hammer: lower shadow >=2 body, upper shadow <=15% range, body <=35% range, after falling closes.
- Shooting star: symmetric upper-shadow rule after rising closes.
- Doji: body <=10% range takes precedence over wick names; neutral chart-only context.
- Bullish/bearish engulfing: opposite body colors; current body covers prior body, with at least one strict extension. Current body >=50% current range; prior body >10% prior range. The pattern range spans both candles.
- Directional candidates must have range >= half the median of up to 14 prior same-session ranges. At least three prior bars needed.
- Later follow-through: close above bullish pattern high or below bearish pattern low, within two adjacent candles; original opposite range edge is the invalidation reference.
- Positive valid OHLC, closed bars only, no gap/session carryover. History displays the final 120 candle timestamps; current service requires its existing 51-bar warmup and complete/fresh inputs.
- No spot-index volume confirmation is invented. No score changes, orders, target returns or claimed probability.

## Developing candles and presentation

The amber 5m/15m candle is a partial aggregate from contiguous **completed 1m bars**, starting at its session-aligned interval. It shows completed-minute count, source time, expected close and a descriptive shape. It is not tick-live OHLC and can change. It stays separate from all closed-bar indicator inputs and never emits Telegram.

Preview requires usable non-mock inputs, weekday session time, no minute gaps, age <=90 seconds and an unfinished interval. The browser also hides expired/stale previews. Market holiday handling relies on absence of fresh usable data; the preview helper is not an exchange-calendar service.

Cyan named chart markers and CANDLE WATCH cards distinguish candle observations from purple PATTERN WATCH indicator cards. Telegram shows timeframe, pattern, later range break, original close time, evidence, broader context, next check and invalidation. Doji/formation-only events stay on the chart. Completed forms may still fail after a range break.

## Verification scope

Synthetic backend tests cover symmetry, body containment, prior trend, closed-only/no repaint, gaps, expiry, cancellation, developing freshness and notification timing. Browser checks cover desktop/mobile named markers, distinct alert cards, partial snapshots and stale suppression. These validate mechanics and presentation, not predictive reliability. No real Telegram delivery or live-market performance test was made.

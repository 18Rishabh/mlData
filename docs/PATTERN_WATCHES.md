# Named indicator observations

Researched, reviewed and deployed: 2 October 2026. See SESSION_HANDOFF.md for production verification and the separate broker-access limitation.

These rules identify past/current closed-candle conditions. They do not establish
that a reversal will occur, that a trade is profitable, or that a pattern works
most of the time on NIFTY, BANKNIFTY or SENSEX. No win rate was found or measured
for these exact rules/timeframes. Threshold 24 (and symmetric 76), the three-bar
window and the price confirmation are experimental application choices.

## Research findings

- [John Bollinger's rules](https://www.bollingerbands.com/bollinger-band-rules):
  a band touch alone is not a trade signal; price can follow a band in a trend.
  Outside-band closes may initially indicate continuation. This contradicts
  treating a below-band close as reliable reversal confirmation.
- [Fidelity RSI guide](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/RSI):
  conventional zones are below 30 and above 70; extremes can persist in trends.
  The source does not validate the user's 24 threshold or our exact combination.
- [Fidelity MACD guide](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/macd):
  signal-line crosses describe momentum changes, but ranges cause whipsaws.
- [Fidelity ADX guide](https://www.fidelity.com/viewpoints/active-investor/average-directional-index-ADX):
  above 25 is a conventional strength reference; below 20 is a weak-trend reference.
  Strength is not direction or future profitability.

## Implemented rules

All use completed 5m or 15m index bars. New PATTERN WATCH notifications now use
15m only; 5m patterns remain chart context. See CANDLE_PATTERNS.md for the
timeframe policy and its limits. Chart history and live event detection
share the same backend computation. RSI14 uses the existing Wilder series;
Bollinger uses SMA20 and two population standard deviations. At least 51 bars
are required by the existing indicator service. Historical annotations cover
the available final 120 oscillator points, with an adjacent prior point needed.

| Named pattern | Observation | Stage |
| --- | --- | --- |
| RSI + lower-band stretch | RSI <24 AND close < lower band; first entry into the combined condition | STRETCH, neutral |
| RSI + upper-band stretch | RSI >76 AND close > upper band; first entry into the combined condition | STRETCH, neutral |
| Lower-band recovery | Within the next 3 same-session adjacent bars after lower stretch: close strictly inside both current bands, RSI >30, close > preceding bar high | RECOVERY, upward observation |
| Upper-band cooling | Symmetric: inside bands, RSI <70, close < preceding bar low | RECOVERY, downward observation |
| RSI leaves oversold/overbought | Prior RSI <=30 and current >30, or prior >=70 and current <70 | MOMENTUM |
| MACD + DI / ADX alignment | New MACD/signal crossing; DI agrees with its direction; ADX >=25 | ALIGNMENT |

No future candle is used. A stretch alert is not a reversal alert. Recovery is
also not a confirmed trend reversal. Recovery includes the stretch candle's low
(upward) or high (downward) as a closed-bar invalidation reference, not an order
stop or profit target. The reference is shown; this release does not add a separate
automatic recovery-invalidation subscription. An unfinished recovery watch expires
after 3 bars. Gaps/session changes reset it. Flat-width bands cannot create a
stretch until a later valid outside-band close.

Do not repeat a continuing stretch on each candle. A recovery consumes its seed.
RSI-only recovery is omitted on the same candle as a band recovery. MACD-only
events are replaced by the alignment event when all alignment conditions hold.
Other independent observations may still coincide; this is not a vote count.

## Alerts and presentation

New `PATTERN WATCH` category with purple badge and square named chart marker.
Chart selector shows the name, evidence, risk, next check and close availability
time. Historical markers are not replayed to Telegram. Current cards are hidden
when input quality is unusable. Ordinary trend scores are unchanged.

Telegram pattern messages use: stage/name/timeframe, what happened, measured
evidence, broader context/conflict, next check, invalidation/limit and caution.
Ordinary messages use event-first headlines, a shorter what-changed/context/
caution/invalidation/next-check layout. Existing factual OI comparison is retained.

The existing monitor requires fresh, non-mock input and adjacent monitored 5m
closes. 15m patterns are emitted only on their matching close. Startup/recovery
establishes a baseline. Persistent per-family 10-minute cooldown and event IDs
prevent repeats across restart. No live Telegram test was sent.

## Validation and limits

Synthetic tests cover strict thresholds, symmetry, gaps, future bars, recovery
expiry, missing data, immutable earlier events, monitor baseline/duplicates and
bounded escaped Telegram HTML. These verify mechanics, not predictive accuracy.
Browser tests use intercepted synthetic data only. Real-market shadow observation
and a cost-aware, out-of-sample evaluation remain future work.

The market holiday does not establish why earlier broker requests returned 401.
That data-access issue remains a separate unresolved deployment limitation.

# Broader market assessment (local implementation)

Update 24 September: DEPLOYED with the reviewed two-chart release. See latest
SESSION_HANDOFF entry; earlier local-only status below is historical.

Requested 24 September 2026: earlier, clearer Telegram/UI signals with broader
evidence, OI context, zones, counterarguments and confidence. No deployment in
this task; production remains the 23 September code plus 24 September token.

## Plan and review

1. Verify cloud health/monitoring/renewal read-only; inspect existing rules.
2. Keep current freshness thresholds, setup rules and persistent 10-minute
   per-family cooldown. Enrich existing alerts rather than weaken confirmations.
3. Add a grouped evidence budget, 30/60m context and conditional near-term paths.
4. Add closed-1m state-change watches and closed-15m indicator events; baseline
   startup/recovery and exclude unfinished candles.
5. Test direction symmetry, missing/future/stale data, timing, Telegram escaping
   and mobile presentation before considering deployment.

Review finding: several price indicators measure overlapping evidence, so counting
each as an independent vote would exaggerate confidence. OI is not an identified
buyer/seller flow. The existing Dhan chain supplies `previous_oi` from the previous
day, not five minutes ago; its documented response has no exchange timestamp.
Receipt time must not be substituted for a market timestamp. Source:
https://dhanhq.co/docs/v2/option-chain/ (reviewed 24 September 2026).

## Rules (experimental, not outcome calibrated)

Fixed 100-point budget: 5m trend 20, 15m trend 20, 30m trend 15, 60m trend 15,
5m momentum 15, 5m price structure 15. 5/15/30m trends require 50 complete bars and
close/EMA20/EMA50 alignment. 60m explicitly uses close/EMA20 and EMA20 slope,
requiring 21 complete bars: the existing 10-calendar-day feed cannot reliably
provide 50 hourly bars. Broker fetches remain unchanged. Momentum requires RSI >=55 / <=45, DI and MACD
histogram agreeing. Structure uses the existing confirmed two-close buffered
setup, not a new breakout threshold. Missing inputs earn no points and reduce
coverage; available weights are never renormalized. Mixed earns neither side.
Bullish/bearish scores are separate; net >=25 / <=-25 determines a directional
view, otherwise mixed. All inputs remain subject to existing overall data quality.
Additional frames must have current-session closes, complete history, no future
close and age <= their duration +120 seconds. Cached responses recompute quality.

Early watch requires completed 1m direction agreement and >=40 same-side points.
Supported requires 5/15/30/60m alignment, >=70 points, no opposite-side points,
ADX >=25, and 1m agreement. Strong evidence confidence additionally requires 100%
coverage. An early/supported watch with >=70 coverage, without higher-timeframe conflict or weak ADX is moderate;
otherwise low. These labels describe rule agreement, NOT success probability.

Distance from EMA20 >=1.5 x 5m ATR or the last 5m body >=1.5 ATR flags an extended
move. An opposing reference/zone within 0.5 ATR flags limited room. Either changes
a directional phase to WAIT / RETEST. Zones must already be confirmed. Support/
resistance are nearest price references around the last closed 1m price, including
existing previous-day/opening-range levels and price-derived zone candidates.

5/10/15-minute cards are conditional review horizons, not targets, probability
forecasts or promises of timing. Without ATR/reference coverage, numeric paths
are withheld. Daily range context is dated and calendar coverage is unverified.
OI/PCR/peak strikes and previous-day OI changes are displayed with zero directional
score weight. No intraday OI delta, constituent breadth, futures flow or index VWAP
is invented. Supertrend and Bollinger context has no extra independent score vote.

## Notification behavior

All existing eligible alerts receive the same broader assessment as the UI.
An additional market-view event reports a phase, direction or evidence-confidence
change between two adjacent observed completed 1m closes. Same-bar changes,
startup, stale recovery and gaps do not replay it. A recent persisted checkpoint
also carries this baseline. Monitoring still checks every 30 seconds during its
existing schedule, with broker candle publication latency on top; no instant
or before-the-move guarantee. Existing per-family cooldown is unchanged.
15m indicator events require a READY signal matching the new 5m close timestamp
and adjacent monitored 5m bars. They do not repeat on the next 5m close.
No Telegram test or actual send is performed during local verification.

UI text accompanies green/red/amber colors. Stale/disconnected views withhold
scores and paths, including an independent 90-second age check on the 1m close.
Individual inputs, contribution budgets, OI provenance, missing evidence and
limitations are expandable. Early watches are experimental observations only.

## Local validation - 24 September 2026

131 backend tests; 36 frontend helper tests; 47 SSR render cases; production
build pass. Dedicated intercepted-data Chrome checks pass at 1366/390/320 widths:
scores, input details, historical alert assessment/filter, stale/future/old-candle
suppression, no overflow and no runtime errors. Inspected mobile screenshots.
Artifacts: .verification/browser/market-assessment-*.png and results JSON.
Build assets: index-CN7VurCN.js / index-D-hVDyg7.css, written to a temporary output
directory. Vite warns the main JS exceeds its 500kB advisory threshold (502kB,
158kB gzip); build succeeds. Existing generated frontend/dist was not replaced.
No forecasting-performance validation, real Telegram delivery test or deployment.

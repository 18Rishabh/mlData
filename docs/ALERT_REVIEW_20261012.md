# Alert review: 12 October 2026

Reviewed just after midnight on 13 October IST. No 13 October session alerts or candles existed yet; this report covers the latest completed session, 12 October.

## Verdict

Partly useful for observing levels and avoiding unqualified entries, but not yet effective enough for concise trade planning. All 51 Telegram-accepted alerts said WAIT. Some bearish observations preceded further declines, while frequent minor upward crosses during the downtrend could confuse a beginner. The record does not establish profitable CE/PE entries, and WAIT cannot be scored as a winning trade.

## Evidence and method

Read-only export from the production notification archive: 492 events, 51 Telegram API-accepted deliveries, and 1,125 archived one-minute Dhan index candles (375 per index). Actual sent HTML was inspected. Delivery acknowledgement is evidence of API acceptance, not recipient reading. No alerts were sent, configuration changed, or deployment performed for this review.

Forward moves in the accompanying CSV start at the first full minute after API acknowledgement and require every candle through the stated horizon. They use that minute's open to the last minute's close. Blank horizons cross the session end. These are index points, not option profits, executable fills, or backtest returns. Prices are from the application's Dhan archive, not an independent exchange reconciliation; later archived candles cannot prove data was available at the time of an earlier alert.

## Session and activity

| Index | Alerts | First minute open | Last minute close | Open-to-close change |
|---|---:|---:|---:|---:|
| NIFTY | 18 | 22,593.20 | 22,363.35 | -229.85 (-1.02%) |
| BANKNIFTY | 15 | 55,350.15 | 54,812.25 | -537.90 (-0.97%) |
| SENSEX | 18 | 72,771.32 | 71,924.68 | -846.64 (-1.16%) |

These are session open-to-close changes, not change from the previous close.

- 48 LEVEL WATCH alerts and 3 SETUP CONFIRMED alerts; all final decisions WAIT. No CE WATCH or PE WATCH. Across all 121 archived events carrying a buying assessment, all were WAIT.
- Each index received an alert roughly every 20 minutes (median); minimum observed per-index gap was about 15 minutes. Combined across three indices, that still meant 51 messages, with several arriving together.
- Delivery delay from completed candle: minimum 4 seconds, median 20.4 seconds, maximum 38 seconds.
- Suppression worked: 285 dashboard-only observations, 67 index-planning cooldown delivery skips, 3 no-active-pushed-setup skips, plus 86 archive-level cooldown suppressions. These categories represent different processing stages, not independent duplicate-message counts.
- Each index had 355 recorded usable monitoring minutes, first usable at 09:36 and last at 15:31. The exported coverage also contains unusable minutes before and after that range. Full later candle coverage does not erase the lack of usable early live analysis.

## Concrete examples

| Closed candle IST | Observation sent (all final WAIT) | Following 30-minute index change | Interpretation |
|---|---|---:|---|
| SENSEX 10:45 | DEMA20 resistance test rejected | -246.57 | Useful bearish warning; did not qualify a PE entry. |
| NIFTY 11:00 | 15m DEMA50 resistance test rejected | -38.90 | Useful continuation context. |
| BANKNIFTY 10:40 | Closed above fast DEMA10 | -212.25 | A small upward cross did not establish reversal. |
| NIFTY 10:40 | Closed above fast DEMA10 | -63.85 | Same risk of over-reading a countertrend bounce. |
| BANKNIFTY 11:50 | DEMA10 support held; crossed DEMA20 | +107.30 | Some bounce observations were useful; wider direction still differed. |
| SENSEX 14:30 | 15m DEMA10 resistance test rejected | +10.84 | A valid observation did not guarantee downward follow-through. |

Examples are illustrative, not a selected-sample success rate. The CSV includes all 51 alerts and all available 5/15/30/60-minute horizons.

## Problems found

1. **Too much repeated WAIT information.** A per-index cooldown reduced spam, but 51 messages conveyed no change to the final trade decision. Preserve significant breaks, failures and risk changes; bundle routine moving-average observations.
2. **Opening-range references missing from all 48 LEVEL WATCH price maps.** They showed previous-day references, while separate setup alerts did reference opening-range lows. The archive proves inconsistent coverage; its exact live input/cache cause still needs tracing. Do not invent missing references or infer that the completed archive was available earlier.
3. **Trend disagreement is conflated with uncertainty about direction.** The 15m frame became DOWNTREND during the session, yet a strict ordering of DEMA10/20/50 could still fail. Explain 'broader downtrend; short-term bounce; no qualified entry' instead of implying all direction is unknown.
4. **Dependent checks inflate the blocker list.** Among delivered assessments: setup, room and option checks failed 51/51; 15m alignment 49/51; DEMA alignment 37/51. These are not independent confirmations of risk: without a selected side, downstream checks fail automatically. Source inspection confirms that dependency.
5. **Greek failure counters can be misleading.** All 102 displayed CE/PE contract Greek records had valid current Greek values. Of 43 failed aggregate Greek checks, 37 were caused by no selected directional side ('Matching contract assessment unavailable'), 4 by unavailable matched IV history for the selected side, and 2 by IV shock/sensitivity filters. Across both contracts, 16/102 lacked the matched IV comparison. This is not evidence that Greeks were missing in 43 alerts. The sent beginner text generally filtered the misleading internal reason; fix the underlying check semantics too.
6. **Confirmed structure is not a qualified option setup.** BANKNIFTY received the same opening-range trigger (55,016.18) at 12:45 and 13:45, while the final decision stayed WAIT. SENSEX at 13:45 referenced a 72,377.23 trigger after its close had reached 71,875.95. Label established structure and distance from trigger explicitly, and distinguish it from a fresh opportunity.

## Prioritised improvements

1. Trace and correct missing opening-range coverage, including the first usable-session delay. Add regression coverage for references staying available throughout the session.
2. Present separate **market direction**, **new-entry eligibility**, and **data quality** states. Explain the first actual blocker; dependent checks should be 'not assessed', not separate failures.
3. Send immediate material state changes (qualified setup, invalidation, major reference break/retest, significant IV risk). Use a configurable 30-minute combined summary for unchanged WAIT/routine observations. This is a proposed cadence, not a deployed change.
4. Rank minor fast-line crosses beneath wider trend and nearby structural levels. Show numeric conditions needed for eligibility only when the data supports them.
5. Evaluate changes in replay across several sessions with matched option bid/ask history, fees and slippage before loosening entry filters. A falling index alone does not prove a profitable PE purchase was available. The built-in performance report excludes LEVEL WATCH from directional outcomes and can classify SETUP CONFIRMED direction even when final action is WAIT; it must not be presented as trading accuracy.

No trading thresholds were loosened and no deployment was performed. This review identifies shortcomings; it does not establish an optimal strategy from one session.

# First historical alert review — 2 October 2026

**Reliability as a prediction is not established.** The retained evidence supports
a preliminary comparison of alert direction and later sampled index prices. It
does not support a trading win rate or confidence probability.

## Evidence and method

Reviewed 1,356 market alerts marked sent to Telegram, from four represented
sessions: 25, 29, 30 September and 1 October. Seven system/authentication records
were excluded. No retained market alerts represent 28 September; the reason has
not been established. This is not complete coverage of every trading session.

Of these records, 888 have an explicit directional indicator/setup classification.
The other 468 (market-view commentary, neutral conditions, invalidations, large
candles and unclassified trend changes) are not graded as directional entries.
Even a directional indicator describes an observation, so the following is a
future-direction diagnostic, not a test that its original factual statement was
true or false.

Exact delivery times were not stored. Reference is the first sampled chain spot
at or after alert **creation**, no more than 90 seconds later. Outcome is the
first sample at or after the fixed reference-plus-horizon time, within 90 seconds.
Intervening sample gaps over 120 seconds and cross-session windows are excluded.
Actual endpoint times are recorded in the CSV. Thus a nominal 15-minute outcome
may occur up to 16.5 minutes after its reference sample. Neither reference is a
verified executable price or exact delivery-time quote. No missing points are
forward-filled. Full OHLC is unavailable; no true excursions/barrier ordering or
option profitability is inferred.

Reproducible script: `backend/scripts/retrospective_sampled.py`. Local input,
result JSON and event-level CSV are in `.verification/retrospective-*-20261002.*`.
Use these private local artifacts; do not commit generated market archives.

## Results

Positive means any strictly positive price movement in the alert's direction,
including tiny changes. Costs and spreads are not deducted.

| Horizon | Measurable directional alerts | Positive directional movement | Median directional movement |
| --- | ---: | ---: | ---: |
| 5 minutes | 885 | 45.5% | -0.0048% |
| 15 minutes (predeclared primary) | 863 | 54.0% | +0.0117% |
| 30 minutes | 833 | 54.4% | +0.0118% |
| 60 minutes | 736 | 50.3% | +0.0017% |

At 15 minutes, 25 directional alerts were censored by session boundaries. There
were 772 distinct symbol/observed-time groups; 285 contained multiple alerts,
with up to 10 at one timestamp. They are not independent evidence. Selecting
only the first measurable directional observation per symbol with at least
15 minutes between references leaves 191 observations: 55.0% positive, median
+0.0150%. Cross-index/common-session correlation still remains.

| Session | Measurable at 15m | Positive directional movement |
| --- | ---: | ---: |
| 25 September | 224 | 50.4% |
| 29 September | 181 | 51.4% |
| 30 September | 230 | 53.0% |
| 1 October | 228 | 60.5% |

The sample changes materially by session. It has no matched trend/time-of-day
baseline, reliable release-era segmentation, untouched holdout or adequate
independent sessions for a confidence claim. Do not select the best horizon/day
and call that the alert's accuracy.

## What confidence and conflicts mean in this sample

1,278 records carried LOW evidence confidence, 45 MODERATE and 33 STRONG. Only
33 had the SUPPORTED phase; most were WAIT, WAIT/RETEST, EARLY WATCH or mixed.
These are context labels, not probabilities about each trigger's later return.
Only 14 STRONG-context directional records were measurable at 15m. This cannot
calibrate that label. A confidence label for the broader view may also oppose
the short-term event direction.

309 directional events opposed the recorded broader direction. Of 298 measurable
conflicts, 55.0% moved in the event direction at 15m. The combined non-conflict/
neutral-context group was 53.5% across 565 measurable observations. This pilot
does **not** justify automatically removing all countertrend observations.

Confirmed setups had 15 positive directional endpoints among 34 measurable
records (44.1%). This is a reason to inspect individual setup paths and original
invalidation rules, not a strategy loss rate: endpoints do not establish which
barrier happened first or whether an entry was ever valid.

## Concrete examples (IST, sampled prices)

- **Failed later direction:** BANKNIFTY, 29 September, 12:15, upward 15m RSI50
  and FVG observations, LOW / WAIT-RETEST. First subsequent sample 12:16:15 at
  54,358.75; outcome sample 12:31:15 at 54,102.95: **-0.4706%** in the upward
  observation's direction. Two alerts describe the same episode, not two
  independent failures.
- **Bearish alert followed by a rise:** BANKNIFTY, 1 October, 14:40, downward
  RSI50 observation, LOW / WAIT. Sample 14:41:31 at 54,345.05; 14:57:25 at
  54,529.30: **-0.3390%** directional result. This is a concrete example of the
  user's concern. The original cross can be factual while subsequent direction
  fails; original delivered wording cannot be reconstructed exactly.
- **Aligned later direction:** BANKNIFTY, 1 October, 12:40, downward EMA20/SMA50
  observation, LOW / SIDEWAYS-MIXED. Sample 12:41:04 at 54,764.90; 12:56:18 at
  54,378.00: **+0.7065%** directional result. A low-context-confidence event can
  precede a large move too; neither success nor failure alone validates a rule.

## Recommendations for review — signal rules unchanged

1. Keep explicit “observation / wait / conflicting timeframe” wording. Separate
   trigger direction from broader context and any hypothetical entry decision.
2. Consider grouping same-symbol/same-close observations into one message. Review
   the 285 multi-alert groups to determine whether this reduces noise without
   hiding distinct invalidations. This is proposed, not applied.
3. Investigate confirmed-setup paths and late signals first; preserve examples
   of both success and failure. Do not remove a family based on 34 endpoints.
4. Do not call existing evidence labels measured confidence. Accumulate exact
   message/send evidence, usable candles and independent sessions, then compare
   labels against condition-specific outcomes and matched baselines.
5. Keep new candle/pattern watches experimental. None was in the historical
   delivered sample; any historical replay must remain separately labelled.
6. Resolve broker data authorization so forward collection can run. The current
   upstream 401 prevents fresh analysis; holiday alone is not a demonstrated cause.

New durable recording and daily/weekly review implementation are described in
`ALERT_AUDIT.md`. Legacy timing gaps remain unknown, even after migrating records.
The fuller plan's OHLC/path, baseline and holdout stages remain pending; this
report deliberately completes only the feasible sampled-price pilot.

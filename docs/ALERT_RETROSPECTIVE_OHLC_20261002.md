# Historical alert review with minute candles — 2 October 2026

**The alerts have not demonstrated a dependable predictive advantage.** At the
predeclared 15-minute horizon, 57.8% of 863 measurable directional observations
were followed by movement in their direction. A simple prior-momentum baseline
at the same times achieved 57.0%. With overlapping observations reduced, alerts
were 57.3% versus the baseline's 58.3%. These small, correlated, four-session
results do not establish a probability of success or profitable trading edge.

This is the primary OHLC follow-up to ALERT_RETROSPECTIVE_20261002.md. That earlier
document preserves the sampled-price pilot, whose different reference prices and
endpoint offsets produced different figures. Do not combine the two experiments
or use the earlier sampled percentages as exact minute-candle results.

## Data and clock

- Preserved production record: 1,356 market alerts, four represented sessions
  (25, 29, 30 September and 1 October). Seven system messages excluded.
- Read-only Dhan historical endpoint retrieval succeeded for all three indices:
  2,999 valid 1m OHLC candles each, zero malformed/duplicate timestamps. It covers
  22 September–1 October; the first date has 374 bars, other dates 375, including
  complete candles on the four evaluated sessions. Historical candles for
  28 September exist, but retained alerts for that date do not; do not assume no
  signals or full monitoring coverage.
- These candles were retrieved afterward and may include provider revisions;
  they are not proof of the exact feed values seen by the original alert engine.
- Exact old Telegram timing is unknown. Use the first complete-minute open at or
  after event **creation** and the close after 5/15/30/60 contiguous minutes. This
  is an explicit creation-time proxy, not an invented delivery or trade fill.
- Only 888 records have the explicit directional indicator/confirmed-setup
  classification used in this experiment. Other messages remain unclassified or
  contextual; invalidation and WAIT are not turned into buy/sell claims.
- A later horizon outside the session is censored, not a failure. Missing candles
  would be excluded, never filled. At15m:863 measured, 25 session-censored;
  remaining 468 not directionally graded.

Reproducible source: `backend/scripts/retrospective_ohlc.py`; private local JSON
and event-level CSV: `.verification/retrospective-ohlc-results-20261002.*`.
Original event dictionaries remain unchanged. No synthetic delivery timestamp
is imported into the durable archive or exact-timing production review.

## Baseline and outcomes

The baseline direction is the sign of the previous five-minute price change,
using six consecutive 1m closes that were already complete **before alert
creation**. Its return uses exactly the same future entry reference and horizon
as the corresponding alert. It never reads the unfinished minute at creation.
This is a simple contemporaneous momentum comparison, not a fully matched
non-alert-time/regime control or a tradable execution strategy.

| Horizon | Measured alerts | Positive directional movement | Median directional move | Prior-momentum baseline positive share |
| --- | ---: | ---: | ---: | ---: |
| 5m | 885 | 43.8% | -0.0074% | 43.5% of 882 matched records |
| 15m (primary) | 863 | 57.8% | +0.0163% | 57.0% of 863 |
| 30m | 833 | 55.0% | +0.0148% | 54.7% of 833 |
| 60m | 736 | 50.3% | +0.0042% | 52.4% of 736 |

For the 882 paired 5m records the alert share is44.0%; three have no non-flat
baseline. Do not compare different-denominator figures as a formal advantage.
Positive includes tiny changes and ignores spreads, fees, latency and option
pricing. These are direction diagnostics, **not win rates**.

For 15m, median favorable excursion was 0.0802% and adverse excursion0.0746%.
Both can occur during the same path; these medians do not imply available targets
or stops, nor reveal intrabar ordering. Median alert-minus-baseline return was 0:
many alert and baseline directions were identical.

Choosing only the first measurable observation per symbol at least 15m after the
previous chosen reference leaves 218 observations: 57.3% positive for alerts versus
58.3% for momentum. This reduces overlap but does not remove shared market/day
dependence. There are only four sessions; a nominal binomial confidence interval
treating 863 events as independent would overstate the evidence. No calibrated
probability, significance claim or reliability badge is warranted.

## Daily and partial-week view (15m)

| Date | Measured | Alert direction positive | Momentum baseline |
| --- | ---: | ---: | ---: |
| 25 September | 224 | 51.8% | 51.8% |
| 29 September | 181 | 56.4% | 59.1% |
| 30 September | 230 | 53.9% | 50.0% |
| 1 October | 228 | 68.9% | 67.5% |

Week beginning 21 September contains only 25 September: 224 observations, 51.8% for
both. Week beginning 28 September contains only three represented sessions:
639 observations, 59.9% versus 58.8%. These are **partial weeks**, not complete
weekly performance. Much of the apparent aggregate strength comes from 1 October,
when the basic momentum baseline also did well.

## Context, confidence and examples

Existing LOW/MODERATE/STRONG labels describe evidence agreement, not the future
return of each event. Only 14 directional events with STRONG broader context were
measurable; their 15m positive share was 42.9%. That small sample neither calibrates
nor refutes the label. Do not relabel its numerical score as a win probability.

A separate context-only diagnostic evaluated 336 MARKET VIEW records with an
explicit UP/DOWN broader direction: 43.5% aligned at 15m, median -0.0214%. This is
**not** a trade-entry test—many messages were WAIT or concerned a longer trend.
It reinforces why a broader bearish header should not be read as “price must
fall next.” This cohort remains separate from the 863 directional events above.

- BANKNIFTY, 29 September, 12:15: upward 15m RSI50/FVG, LOW / WAIT-RETEST. Reference
  12:16 open 54,366.30; 15m directional result **-0.4336%**, favorable excursion
  0.0499%, adverse 0.4621%. Two simultaneous messages are one market episode.
- BANKNIFTY, 1 October, 12:40: downward EMA20/SMA50, LOW / SIDEWAYS-MIXED. Reference
  12:41 open 54,768.35; 15m directional result **+0.7237%**, favorable excursion
  0.7263%, adverse 0.0246%. A large success does not establish a reliable family.
- BANKNIFTY, 1 October, 14:40: downward RSI50, LOW / WAIT. Reference
  14:41 open 54,345.25; 15m directional result **-0.2662%**, adverse excursion
  0.2847%. Price rose after the bearish observation?the concern the user raised.
- Confirmed setups: 20 positive endpoints among 34 measurable records (**58.8%**),
  exactly matching the momentum baseline on those events. The earlier sampled
  pilot was 44.1%; reference/endpoint conventions can materially change a small
  cohort. Neither is an original stop/target evaluation. Do not tune from the
  earlier pilot alone.

## Proposed next actions — not signal changes

1. Retain the explicit observation/WAIT/conflict wording and distinguish trigger
   direction from broad context. Do not expose a probability badge yet.
2. Review consolidation of same-symbol/same-close alerts: 285 of 772 timestamp
   groups had multiple messages, up to 10 at once. Consolidation may improve
   clarity; preserve separate invalidation timing. Not implemented here.
3. Review setup paths against their originally recorded invalidation rules;
   count neither favorable endpoints nor simultaneous barrier hits as trades.
4. Continue collecting exact send evidence and first-observed candles. Evaluate
   independent sessions and changed rule versions separately. New pattern/candle
   rules were absent from this delivered sample and need forward observation.
5. Before tuning, add matched non-alert times, volatility/trend regime controls,
   sensible movement thresholds and chronological holdout. Freeze the proposed
   change before evaluating that holdout. Do not optimize the horizon per alert.

No signal thresholds, direction filters or confidence labels were changed by this
retrospective. Durable recording and descriptive daily/weekly UI were deployed.
The UI deliberately leaves legacy exact-timing outcomes unknown; this labelled
historical proxy experiment is a separate report.

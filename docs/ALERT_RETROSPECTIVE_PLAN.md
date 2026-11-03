# Historical Telegram alert retrospective — plan

Prepared 2 October 2026 after the candle/pattern release. This is an evaluation
plan, not an accuracy result or authorization to tune alert rules automatically.
First produce evidence and recommendations; change rules in a separate task.

## Available evidence verified on production

- Consistent read-only-source SQLite backup preserved at
  `/opt/index-desk-retrospective-notifications-20261002.sqlite3` (mode 600).
- 1,363 notification records marked `telegram_sent`, from 25 September to
  2 October 2026. Seven are authentication/system messages, leaving 1,356 market
  alerts. All 1,356 contain recorded market context and reference prices.
- This flag means the API send succeeded; it does not prove the recipient read
  the alert. Exact Telegram delivery timestamps/message IDs and exact rendered
  historical message text were not stored. Do not reconstruct old wording using
  today's formatter and present it as what was actually sent.
- Existing notification retention is seven days and API listing is only the
  latest 50; use the full preserved database, not just the UI/API list.
- 320 setup journal rows are available, but journal coverage is not a complete
  record of every potential alert or every suppression.
- The history database contains only `chain_snapshots`: 3,008 per index, spanning
  18 September–1 October, with possible gaps. Snapshot spot prices can support a
  coarse sampled-price review; they are not complete OHLC candles, and cannot
  establish true intervening highs/lows or which level was touched first.
- Dhan dashboard data currently fails with upstream 401. Historical candle
  availability must be verified independently when broker access works.
- New candle/pattern rules have no historical delivered-alert sample in this
  snapshot. Replaying them retrospectively is a different experiment and must
  never be combined with actual delivered alerts.

## Questions and analysis order

1. **Was the message faithful to the evidence at the time?** Compare recorded
   trigger direction, broader direction, WAIT/conflict state, freshness, strength
   and invalidation. Classify misleading headline, correct caution, conflicting
   horizons, late detection, duplicate observation and missing context separately.
2. **What happened afterward?** Join each alert to the correct index and exchange
   session. Record movement at 5, 15, 30 and 60 minutes, plus session close when
   available. Show the full path around important failures, not just one endpoint.
3. **Did the specific claim hold?** A bullish momentum event, a bearish broader
   trend, an invalidated setup, a neutral stretch and a WAIT warning need different
   outcome definitions. Do not score every bearish word as a short recommendation.
4. **Did the alert add information?** Compare against contemporaneous simple
   trend/momentum baselines and matched non-alert times. Review alarm frequency,
   contradictory clusters, delay, missed moves and incremental usefulness.
5. **What should be retained or changed?** Present ranked retain/reword/combine/
   suppress/investigate recommendations with counts, representative examples,
   failure conditions, expected tradeoffs and uncertainty. Do not deploy them.

## Dataset and timing rules

- Keep immutable event IDs, source/provider, symbol, category/key, inferred versus
  explicit direction, timeframe, rule/release era, observed candle close, event
  creation time, reference price, recorded context, evidence confidence label,
  invalidation and available setup metadata.
- Separate rule eras using deployment records. Unknown version boundaries remain
  unknown; do not assume today's code generated every old event.
- Two clearly labelled reference clocks: (a) observed candle close for signal
  diagnostics; (b) first fully subsequent 1m bar open at/after event creation for
  a conservative reaction-after-availability study. Never use a partly elapsed
  minute's open as an achievable entry. Exact delivery-time latency is unknown.
- Fetch verified historical index 1m OHLC and audit timestamps, timezone, session,
  gaps and duplicates. Never fill missing candles with zeros or forward-fill an
  outcome through a gap. End-of-session and unavailable horizons are censored,
  not failures; never bridge into the next session silently.
- Preserve current archives before retention expires. If only sampled chain spot
  prices are available, report actual observation offsets/gaps and sampled returns
  separately; do not substitute them for OHLC excursion or barrier tests.
- Index movement is not option P&L. Option analysis requires the exact contract,
  strike, expiry, timestamp and quote quality; account for IV/theta/spreads and
  costs before discussing any hypothetical profitability.

## Outcome definitions to freeze before scoring

- Report raw and direction-adjusted index returns at all fixed horizons. Primary
  comparison horizon: 15 minutes; other horizons are diagnostics, not a search for
  whichever makes each alert look best.
- Report maximum favorable/adverse excursion only with complete later OHLC.
  For invalidation versus favorable threshold, return `order unknown` when both
  occur in the same bar. Avoid invented tick ordering.
- Setup outcomes follow their originally recorded close/level/invalidation rule.
  Link invalidation to the original setup episode rather than treating it as a
  fresh opposite trade signal.
- Neutral/WAIT observations get condition-specific reviews: persistence, recovery,
  conflict resolution and whether directional entry would have been premature.
  No manufactured directional hit rate for neutral observations.
- Directional summaries include raw positive-return share and movement magnitude.
  A separate flat band may use 0.25 of contemporaneous 15m ATR14, fixed in advance,
  with 0 and 0.1 ATR sensitivity tables. If historical ATR cannot be reproduced
  without lookahead, omit the normalized label; do not infer it from future data.

## Confidence and controls

- Existing evidence confidence/score describes indicator agreement; it is **not**
  a calibrated probability. Compare outcomes by the recorded label, but do not
  convert a score of 70 into 70% success.
- Show sample size, distinct sessions, missing/censored count, median return,
  spread of returns, adverse excursion and uncertainty for every group.
- Cluster overlapping alerts from the same symbol/move. Present event-level and
  episode-level results; shared market moves across indices are correlated.
  Use session/block uncertainty estimates rather than treating 1,356 alerts as
  independent trials. Small slices stay descriptive without a reliability rating.
- Matched baselines use only information available at the event: same symbol,
  time-of-day bucket and recorded trend/volatility regime. A high hit rate in an
  already trending market may add little beyond following that trend.
- Slice by category/timeframe, aligned versus conflicting context, regime,
  time of day and rule era. Predeclare comparisons and report all of them to
  reduce cherry-picking. Review both strongest successes and largest failures.
- Use chronological development/holdout periods for any proposed changes. This
  seven-day retained sample is a pilot, not enough to establish broad reliability.
  New rules need forward observation and independent sessions before confidence
  claims. No fitting and grading on the same episodes.
- Delivered-alert data alone cannot measure missed opportunities or suppressed
  signals. That requires a separately labelled historical replay/monitoring log;
  historical availability and feed outages must be included.

## Deliverables for the next task

1. Coverage and provenance report, including what cannot be evaluated.
2. Event/episode table with contemporaneous message intent, later path, outcomes,
   confidence label, uncertainty and missing-data flags.
3. Timeline examples: “alert at time X → observed market path → why it matched,
   failed, arrived late or was ambiguous.”
4. Summary by alert family and context against matched baselines.
5. A prioritized proposed-change list with supporting evidence and an explicit
   holdout/forward-test plan. User reviews this before alert-rule changes.

No historical accuracy percentage has been calculated in this deployment task.


## Progress on 2 October 2026

Durable audit recording and daily/weekly UI are deployed (ALERT_AUDIT.md).
Legacy records were preserved and a sampled-price pilot completed. A later
read-only historical candle request succeeded for all three indices, enabling
the OHLC follow-up and contemporaneous momentum baseline documented in
ALERT_RETROSPECTIVE_OHLC_20261002.md. Earlier 401 failures are point-in-time
observations; latest dashboard checks return stale/unusable snapshots.
Exact legacy delivery times remain unknown. Full regime-matched controls,
original setup barrier-path studies, holdout and confidence calibration remain
pending; no signal-rule changes have been applied from these results.

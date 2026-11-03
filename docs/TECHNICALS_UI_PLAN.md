# Technical details: screenshot review and UI plan

Analysis only, 22 September 2026. No application implementation or deployment in
this review. Screenshots are visual references, not live prices or instructions.

## Placement and interaction

Extend Overview's existing `Research.jsx` Trend at a glance panel. Keep its compact
1m/5m/15m summary. Add a `Technical details →` link by the chart and trend summary
that opens and scrolls to one shared full-width accordion below the research area.
Do not add another primary mobile navigation item or duplicate indicator tables.

Three expandable sections:

1. **Pivot levels — where price may react.** Show daily basis, source session date,
   pivot, and nearest level above/below the comparison price. Expand for R3–S3,
   exact values, signed distance in points and percent, and calculation method.
   Optional chart toggle shows only nearest levels initially; all levels opt-in.
2. **Moving averages — direction over different horizons.** Start with existing
   EMA20/50. Expand to a period/SMA/EMA comparison with text such as “closed price
   above average”; avoid bull/bear icons as the only explanation.
3. **Indicators — momentum, strength and movement.** Reuse RSI14, ADX14 with DI,
   ATR14. Group momentum separately from trend strength and volatility. Add MACD
   later with explicitly defined parameters; further oscillators are lower priority.

Use touch-friendly disclosure buttons with visible focus and expanded state. Each
row opens inline on mobile and desktop; no hover-only help. Return focus to the
trigger on collapse where appropriate. Link “Learn more” to the matching Learn
entry using a shared explanation registry rather than duplicated prose.

Every expanded explanation answers: what it measures; what this reading means;
how it informs context; what it does not establish. Example: ADX measures trend
strength; a high reading can accompany either direction, so read DI and price
structure alongside it. ATR measures movement size, not direction. An absolute
ATR alone cannot justify “less volatile”; show points and percent of closed price,
and require a defined historical baseline before using relative-volatility labels.

## Data and interpretation rules

- Explicitly show calculation interval, period count, completed-bar timestamp,
  source and freshness. A 20-period average on 5m bars is not a 20-day average.
- Keep daily pivot basis independent of intraday chart interval. Use the prior
  completed daily session and show its actual date; validate coverage before
  calling it the latest session. Do not use today's partial daily bar.
- Indicator interpretations compare against the same completed-bar close. A live
  quote may be displayed separately with its own timestamp. Pivot distances may
  use the shared dashboard quote when fresh, explicitly labelled as such.
- Fixed historical levels can remain visible while live guidance/distances are
  paused for stale quotes. Missing history/values remain unavailable, never zero.
- Screenshot R1 23,394.83 is 19.47 below screenshot LTP 23,414.30, although its
  +54.12 annotation is distance from the pivot. Name the distance baseline.
- Pivot naming varies. TradingView Classic and Traditional have different R3/S3
  formulas. The screenshot appears consistent with Traditional-style outer levels;
  this is an inference, not confirmation of the other app's implementation. Publish
  our chosen formulas and method instead of promising identical vendor values.
- Do not create a bullish/bearish vote from all indicators: ADX and ATR are not
  directional votes; correlated oscillators are not independent evidence.
- Oversold is not an automatic reversal/buy signal. Negative ROC alone does not
  prove acceleration. MACD requires its signal-line context; screenshot parameter
  labels for stochastic/UO are insufficient to reproduce the calculations exactly.
- Keep new context display-only; preserve alert eligibility, thresholds, freshness
  checks and cloud-only renewal ownership.

## Source mapping and efficient implementation sequence

`structure_engine.py` already provides completed 1m/5m/15m EMA20/50, RSI14,
Wilder ATR14/ADX14/DI, prior daily OHLC references and confirmed swing zones.
Swing-pivot zones and formula-based daily pivot levels must have distinct labels.
`Research.jsx` currently has a wide All indicator values table; replace that
presentation with the shared readable details instead of adding a second table.
`Learn.jsx` supplies much of the educational content.

Phase 1: reuse existing values with the expandable explanations; add tested daily
pivot calculations from validated prior-session OHLC and compact level distances.
No extra broker calls for values already in the dashboard snapshot.

Phase 2: add SMA comparisons and a separately labelled daily view. Dhan currently
fetches 10 calendar days of intraday data and 30 calendar days of daily data. That
does not support 100/200-day averages. Add cached, bounded daily history backfill,
coverage checks and documented EMA seeding/warm-up before enabling those rows.
Share backend calculations and cache across UI consumers; do not fetch per row.

Phase 3: MACD and optional stochastic/other oscillators only with clear parameter,
history, smoothing and interpretation definitions. Avoid overwhelming the default
view with every screenshot indicator.

## Validation before any release

Numerical fixtures for pivot methods and distances; completed-session selection
over weekends/holidays; partial daily bar exclusion; missing/stale/gapped data;
insufficient long-period history and EMA seeding; snapshot identity on symbol and
timeframe switches. Verify disclosures and links by keyboard and touch, price and
IST timestamp consistency, 360/390px phone and laptop layouts without overflow,
and chart labels with nearest/all-level toggles. Run relevant backend/frontend
checks and build, then review locally before deployment. No Telegram test.

## Primary references

## Additional screenshots: indicators and market-structure concepts

Added 22 September 2026. Extend the planned scope across existing destinations;
the screenshots' trade buttons, promotions and social claims are not requirements.

| Information | Main UI home | Related context / future alert |
| --- | --- | --- |
| EMA/SMA, pivots, Supertrend, Bollinger Bands | Overview chart: searchable Indicators disclosure, optional overlays | Technical details and Learn; closed-bar crossings/flips only after validation |
| RSI and MACD | Technical details; optional single lower chart pane | Momentum explanation; confirmed state change, not automatic trade advice |
| OI by strike and OI change | Options: expandable OI distribution for selected expiry | Link from liquidity context; matched-strike, matched-expiry changes only |
| VWAP | Learn initially; chart only for supported traded instrument | Requires valid volume and session definition; spot index VWAP remains unavailable |
| Market structure and BOS | Overview trend / conditional setups | Confirmed swing sequence and close beyond defined swing; link to Learn |
| Liquidity concepts | Existing Liquidity & demand/supply panel plus Learn | Distinguish inferred price areas from Options bid/ask execution liquidity |
| Fair Value Gap (FVG) | Learn first; later optional shaded chart zones | Formation, first revisit, fill/invalidation observations after replay validation |
| Order blocks | Learn first; later experimental chart candidates | No alert until a reproducible definition and outcome review exist |

The OI Profile label alone does not establish the other app's algorithm. Implement
an explicitly named OI-by-strike distribution from our chain, not a claimed clone
of a proprietary price/time profile. Historical profiles would require a separate
definition and adequate recorded coverage. Never infer option writing from OI alone.
The screenshot is on an option-contract chart: our index indicators must not be
presented as option-premium indicators. Any later contract chart needs its exact
security ID, expiry, strike, side and its own OHLC/volume/history.

Each concept gets one reusable Learn entry: definition, small annotated diagram,
how to read it, failure example, data requirements and links back to the relevant
view. Local explanatory text and live readings share that entry via “Why?” links.
Show capability states explicitly: educational, available, insufficient data or
experimental. A chart selector should keep only a few overlays enabled initially.

Proposed FVG convention for a future detector: three consecutive completed bars;
bullish candidate when third-bar low exceeds first-bar high, bearish candidate when
third-bar high is below first-bar low. This is a chosen operational convention,
not proof of unfilled orders or a promise that price returns. Reject missing-bar
and overnight gaps in the intraday detector. Define zone boundaries and touch,
partial/full-fill and close-through states separately; confirmation time is the
third close. Store immutable formation evidence and deterministic lifecycle events.

For BOS, choose and document confirmed swing rules and require closed-bar evidence.
Do not relabel existing reference-level breakouts as BOS. A swing requiring right
bars becomes known only after those bars close; replay and alerts must use that
confirmation time, never the earlier swing timestamp. Order-block conventions vary;
select one explicitly before coding, and retain “candidate” wording. OHLC patterns
cannot establish institutional intent or actual resting orders.

New alerts are a later, separately tested feature. Use opt-in event types with
symbol/timeframe/level, evidence timestamp, invalidation and “Explain” link. Apply
existing freshness gates, closed-bar rules, deduplication/cooldown, and persist event
identity across restarts. Avoid repeated notifications while a condition stays true.
Keep current thresholds and eligible alerts unchanged; do not send Telegram tests.
No confidence percentages without measured out-of-sample calibration.

Sequence: shared Learn explanations and links; existing technicals plus pivots;
OI distribution and optional Supertrend/Bollinger/MACD; structure/FVG replay and
experimental overlays; only then validated opt-in alerts. Test numerical fixtures,
no-look-ahead replay, symbol/expiry isolation, gaps, stale inputs, zone lifecycle,
alert deduplication and mobile interaction before release.

Additional references:
- [TradingView Supertrend definition](https://www.tradingview.com/support/solutions/43000634738-supertrend/)
- [Fidelity Bollinger Bands](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/bollinger-bands)

## Earlier review references

- [TradingView pivot definitions and formulas](https://www.tradingview.com/support/solutions/43000521824-pivot-points-standard/)
- [Fidelity ATR explanation](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/atr)
- [Fidelity ADX explanation](https://www.fidelity.com/viewpoints/active-investor/average-directional-index-ADX)

No new live cloud-health or renewal verification was needed/performed for this
design review. Prior handoff's renewal status remains a point-in-time observation,
not proof of successful automatic renewal.

# DEMA and level watch

Research and implementation plan, 8 October 2026.

Sources: [TradingView DEMA definition](https://www.tradingview.com/support/solutions/43000589132-double-exponential-moving-average-ema/)
and [moving-average context](https://www.tradingview.com/support/solutions/43000502589-moving-averages/).
DEMA = 2 EMA(price, N) - EMA(EMA(price, N), N). Reduced lag can increase false
signals. These rules are observations, not a validated trading strategy.

- Separate 5m/15m chart: DEMA10/20/50, optional EMA50/200; numeric reference cards.
  Periods mean candles, not days. SMA-seed both EMA stages without intermediate
  rounding; first DEMA needs 2N-1 bars. Incomplete history disables calculations.
- Use previous-day high/low and the complete first 15-minute opening range.
  The nearest two references below/above the closed price are labelled potential
  support/resistance; original names remain visible. Role reversal is not proof
  that a reference will hold. Missing references remain unavailable.
- Observe only completed, fresh, adjacent same-session candles. No events during
  startup, data recovery, a monitoring gap or an intrabar update.
- Close above/below: previous close on the other side, latest close beyond a
  0.15 x prior ATR14 buffer. Failed break: immediately preceding buffered cross
  returns through its reference on the next candle. Wick rejection/held test:
  wick reaches the previous known reference, close retreats beyond the buffer.
  For moving lines use each close's corresponding line for crosses; wick tests
  use the prior line known before the test candle. Check failures before crosses.
  Require reference availability by the first candle used in each comparison.
  The buffer is a noise filter chosen for consistency with existing breakouts,
  not a researched optimal parameter. No traded index volume is invented.
- Telegram: combine matching 5m/15m events into one message, or attach them to
  an existing setup message from the same candle. Include close, DEMA10/20/50,
  numeric nearest support/resistance, event level, and next check. Shared
  15-minute per-index push cooldown for new setups and level watches, persisted
  across restarts; existing setup cancellation exemption remains. Suppressed
  events are archived and are never delayed/replayed as current signals.
- Dashboard records every new level-event candle (deduplicated), while other
  observation families retain their existing save/push rules. No news changes,
  order placement, token changes or credentials in output.

Validate formula/warm-up, crossings and rejected/failed tests, missing/gapped/
stale data, reference availability, batching, persistent push cooldown, HTML
escaping, responsive rendering and production compilation before deployment.

## Local verification

Implemented in `level_watch.py`, separate `LevelWatch.jsx`, and the existing
notification detector/formatter. 211 backend tests passed, including five new
level-watch tests and extended persistent-push tests. 67 frontend SSR render
cases passed. Vite production compilation passed (existing >500 kB bundle-size
warning). Headless Chrome checks passed at 1440px and 390px: chart mount,
timeframe switching, EMA toggle, no page overflow, and no JavaScript errors.
Both screenshots were visually inspected. Browser checks used labelled synthetic
data and sent no Telegram messages. No deployment or credentials changed.

## Buying-watch refinement (same day)

Research: [OIC on OI](https://www.optionseducation.org/referencelibrary/faq/general-information),
[OIC on option pricing](https://prd-web.optionseducation.org/optionsoverview/options-pricing),
and [Dhan option-chain field definitions](https://dhanhq.co/docs/v2/option-chain/).
OI is outstanding positions, with a buyer and seller for each contract. It cannot
identify writing/buying intent or establish a directional barrier. Dhan documents
volume as day volume and warns OI updates more slowly than LTP. Option price also
depends on time and implied volatility: correct underlying direction does not
ensure an option profit. DEMA lines reuse price; no independent-evidence score.

Timing decision: 15 minutes between new qualifying pushes is a design compromise
for intraday use, replacing the original 30-minute limit. It is NOT a timer that
sends every 15 minutes, or an empirically optimal parameter. Evaluate new closed
5m candles; coalesce coincident 15m events. Startup/recovery do not replay events.
Confirmed setup invalidations bypass cooldown, including when the setup was
previously shown in a delivered combination LEVEL WATCH. Other condition changes
remain subject to the cooldown; no promise of immediate withdrawal on every change.

New buying_watch.py: CE WATCH requires ordered close > DEMA10 > DEMA20 > DEMA50
on 5m and 15m; PE mirrors this. Both timeframes must be complete/fresh. Require
5m ADX >=20, RSI 50-70 CE / 30-50 PE, price within 1.5 ATR of DEMA20, a fresh
confirmed same-direction setup holding its trigger, positive invalidation distance,
and next known reference at least 1.5x that underlying distance away. This is NOT
option premium reward/risk. Require the existing broader/ATM quote/Greeks/IV/expiry
screen and no short-term conflict. DEMA50 needs 99 bars, so missing warm-up means
WAIT. Thresholds are experimental, unvalidated; OI and volume add context, not a
directional vote. Missing activity data stays unavailable and is not counted as
confirmation. No overnight approval or budget enforcement is introduced.

The dashboard option-watch, personal plan and new chart share the final combination
assessment to avoid contradictory labels. A newly qualifying combination can
produce a LEVEL WATCH even without a new line cross (same cooldown). Telegram
includes explanations, DEMA10/20/50, ADX/RSI/ATR, up to two support/resistance
references each, top two OI strikes per side from the returned chain, selected ATM
quote when eligible, and matched recent OI/premium/IV/volume observations.

Volume: compare current-minus-five-minute day-volume counter to the preceding
five-minute counter increment, normalized by actual seconds (each 300-360s).
Require same session/symbol/expiry/strike/security ID, nonnegative monotonic
counters and acceptable snapshot source timestamps. Missing/reset data is unknown;
zero prior activity has no ratio. Rate >1.2x is INCREASING, <0.8x DECREASING,
otherwise SIMILAR; descriptive 20% band, not a trading edge. These are option
receipt-window observations in provider units, not spot-index traded volume or
verified exchange-time flow. No new broker requests: second baseline comes from
the existing local SQLite archive.

Prospective paper-plan intake now inherits the stricter final combination through
option_watch; rule provenance bumped to held-retest-dema-combination-v2 and includes
new dependencies. Existing journal entries remain immutable.

Refinement validation: 217 backend tests, 70 SSR render cases, production build,
desktop/mobile browser controls and expanded OI/volume content passed. The build
retains its bundle-size warning. Synthetic screenshots inspected. Local only;
no Telegram test sent, no cloud deployment or token changes.

## Greeks and IV gate (same day)

Sources: [OIC volatility and Greeks](https://prd-web.optionseducation.org/advancedconcepts/volatility-the-greeks),
[OIC vega](https://www.optionseducation.org/advancedconcepts/vega) and the Dhan
option-chain field definitions above. Delta is local premium sensitivity to one
underlying point; gamma is delta sensitivity to one point; vega is premium
sensitivity to one IV percentage point. Negative theta indicates time decay, but
Dhan does not document its time unit: never convert raw theta into daily or
5-minute rupee losses. Rho is not supplied. Positive vega means IV rises generally
help an existing long option and IV falls hurt; a new purchase after an IV surge
may be vulnerable to an IV reversal. No IV percentile or fair-value estimate.

greek_review.py requires fresh option receipt/source, valid signed delta and
nonnegative gamma/vega, nonpositive theta, positive IV. The candidate must also
have a matching 300-360s same-session IV observation: exact expiry, strike, side,
security ID and observation endpoint equal to the current receipt. Unknown IV
comparison now forces WAIT. Do not equate missing data with unchanged IV.

Experimental caution gates (not empirically calibrated): absolute IV change >=1
percentage point OR relative change >=10% is a RAPID IV RISE/FALL; either withholds
the buying watch. A current-vega times observed-IV-change sensitivity magnitude
>=5% of current ask also withholds it. This is a local sensitivity scenario, NOT
attribution of realized premium movement or a prediction. Large IV changes make
linear approximations less reliable. Lesser IV movements do not establish a
good premium or future stability. Other trend/setup/liquidity gates still apply.

Telegram shows current CE and PE Greeks and IV with receipt time, preserving six
decimal places for small gamma, plus the IV change/state, sensitivity explanation
and numerical local IV effect. The separate chart has an expanded Greek/IV panel
with per-contract values, +/-1-point/IV-point local scenarios and reason for WAIT.
Entering/leaving rapid IV states on the same exact contract can create a coalesced
LEVEL WATCH at a new monitored 5m close without a price cross. Startup, monitoring
gaps and contract rolls do not replay transitions. Normal 15-minute push cooldown
still applies; this is not an immediate IV-risk alarm or an open-position monitor.

Paper-plan provenance now held-retest-dema-iv-combination-v3; existing journal
records untouched. New service included in alert and paper-rule hashes.
Validation:223 backend tests,72 SSR render cases,production build and mobile/
desktop expanded-panel checks passed. Bundle-size warning persists. No deployment,
credentials changed or real Telegram messages sent.

## Review and production deployment - 8 October 2026

Reviewed against live cloud sources and deployed the explicit 19-file release.
Fixed detector baselines so repeated/out-of-order candles cannot overwrite the
first observation; every missed 5m candle now rebaselines all families without
replay. Added a finite-derived-value guard to Greek sensitivity calculations.
The chart reuses reference series on refresh and clears crosshair selection when
switching to an empty symbol/timeframe.

Final checks:226 backend tests,72 SSR cases,production build and desktop/mobile
browser checks passed. Production built assets exactly match the local build:
`index-C_zBwN7z.js` and `index-DOXWNMAY.css`. Existing bundle-size warning remains.
Cloud health is healthy; private HTTPS index/assets match by SHA256. All 19 source
hashes match; unrelated sources, environment content/permissions, data/secrets
volume identities and cloud renewal ownership preserved. Source backup and rollback
image retained. No synthetic Telegram message sent.

Postflight around 09:35 IST: NIFTY/SENSEX/BANKNIFTY dashboard HTTP200, quality ready,
usable true; 5m/15m DEMA50 available; two Greek contracts and two matched IV
comparisons per index. All combinations WAIT at that snapshot. Market Telegram
worker enabled with no delivery/audit/checkpoint/paper errors; news worker running.
Paper-plan version held-retest-dema-iv-combination-v3 with no API error.
This supersedes the earlier local-only and historical HTTP502 status notes.

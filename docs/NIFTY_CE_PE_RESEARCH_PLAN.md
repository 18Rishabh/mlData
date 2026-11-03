# NIFTY CE / PE decision-support research plan

Researched 2026-10-06. Proposal only: no runtime changes, deployment, live trade
recommendation or order execution. Intraday long-option buying is the provisional
scope; user holding period, capital and maximum acceptable rupee loss are pending.

## Research findings and primary sources

- NSE defines CE as call and PE as put. Current published NIFTY options rules use
  Tuesday weekly/monthly expiries, adjusted to the previous trading day for holidays.
  Read actual expiry and lot size from the current contract master; do not hardcode.
  https://www.nseindia.com/static/products-services/equity-derivatives-nifty50
- Delta describes directional premium sensitivity; gamma changes delta; theta and
  vega describe time and volatility effects. Correct index direction alone does not
  guarantee positive option P&L. These sensitivities are not success probabilities.
  https://support.zerodha.com/category/account-opening/glossary/futures-and-options/articles/what-are-option-greeks
  https://zerodha.com/varsity/chapter/the-option-greeks-delta-part-1/
- Dhan exposes option-chain prices, bid/ask, OI, IV and Greeks and expiry lists.
  Instrument metadata supports exact contract identity. Availability in documentation
  does not establish our current per-contract quote timestamps or executable fills.
  https://dhanhq.co/docs/v2/option-chain/
  https://dhanhq.co/docs/v2/instruments/

These sources explain mechanics; they do not validate the strategy below.
Local evidence: ALERT_RETROSPECTIVE_OHLC_20261002.md reports four correlated sessions,
57.3% directional-positive observations after reducing overlap versus 58.3% for a
momentum baseline. These are index-direction diagnostics, not option win rates.
The new quieter notification policy has not been evaluated as a profitable strategy.

## Proposed decision rules to test

1. Freshness first: usable, contiguous completed 5m/15m bars, current-session levels,
   valid quote/chain freshness and contract identifiers. Missing inputs => WAIT.
   Receipt freshness is distinct from exchange book freshness. Without verified
   executable pricing, show a watchlist candidate, not an executable entry claim.
2. One initial setup family: confirmed breakout followed by a held retest. Mark
   previous-day high/low and the completed first-15-minute opening range. Before
   opening-range completion, no signal based on that range. Use existing buffered
   adjacent closed-bar confirmation. Formal retest and timeout rules must be fixed
   before evaluation; do not assume current retest labels constitute a proven system.
3. CE candidate: completed 15m bullish structure plus 5m resistance break and held
   retest; numeric invalidation below the setup and adequate room to next resistance.
   PE candidate: symmetric bearish structure, support break and failed reclaim;
   invalidation above the setup and room to next support. No direct flip merely
   because a one-minute indicator or headline changes.
4. WAIT: contradictory timeframes, range-bound conditions, extended move, missing
   levels/quotes, expiry-day contract, poor liquidity, exhausted risk budget or an
   imminent scheduled major event. Initial research version excludes same-day expiry
   and overnight positions. Event windows require an actual verified calendar;
   RSS alone is not a complete event calendar.
5. News explains context or triggers a reassessment; it never independently chooses
   CE or PE. OI changes do not establish buyer/writer intent. Correlated price-based
   indicators are not independent votes or a calibrated confidence percentage.

## Contract selection and risk

Compare ATM and one-step ITM contracts in the nearest suitable non-expiry-day
expiry; compare next expiry when necessary. Use exact expiry/strike/side/security ID,
current lot size, positive two-sided quotes and sufficient displayed quantities.
Existing 0.40-0.70 absolute delta and 3% spread screens are experimental; do not
claim optimality. Evaluate spread as part of potential net payoff, not only percent.
Do not select far OTM solely because its premium is cheap. No contract is guaranteed
best; if budget cannot support one suitable lot, output WAIT.

Each candidate needs a timestamped underlying trigger, entry-validity window,
underlying invalidation, next reference, indicative option entry range, and an
explicit option-level risk plan. Do not translate NIFTY points directly into option
profit or stop prices. Greeks may support labelled scenarios, not guaranteed quotes;
provider theta units must be established before time-decay calculations.

Let L be verified lot size, E planned option purchase price and S planned exit price.
Estimated stop loss per lot = (E-S)*L + fees + slippage allowance.
Size is constrained by both this planned risk and premium affordability. A stop is
not a guaranteed maximum loss; gaps/illiquidity can lose the full premium plus costs.
Display total debit and full-premium loss alongside planned stop risk. Ask user for
per-trade and daily loss budgets before recommending size. No averaging down or
automatic order placement. Exit conditions should include underlying invalidation,
option risk threshold, a predeclared time stop and end-of-session cutoff; exact
parameters remain research choices to freeze before testing.

## Stable state and alert format

Maintain one NIFTY plan: WAIT -> WATCH CE/PE -> conditions satisfied -> cancelled,
expired or completed. Retain plan ID, original levels and contract; show any revision
explicitly. Opposite plan requires cancellation and its own confirmation. A cooldown
must never suppress cancellation or data-loss withdrawal of an active plan. Current
production does not implement this complete trade lifecycle or user position tracking.

Proposed card (numeric fields withheld until real data and risk inputs exist):
NIFTY | CE candidate / PE candidate / WAIT
As of: IST timestamp and closed candle; data age
Reason: one sentence
Contract: expiry, strike, side; lot size
Consider only if: underlying condition and option entry range
Cancel if: numeric underlying invalidation / option risk condition
Next reference: price, not guaranteed target
Planned loss: rupees; full premium at risk: rupees
Valid until: time / next required review

## Validation and delivery order

A. Audit data readiness and freeze one setup's definitions, costs, event exclusions,
   execution assumptions and exit logic. Repair quote-time gaps before actionable
   pricing. Preserve cloud token owner and no-execution scope.
B. Replay using only information available at each decision time. Evaluate exact
   option contracts with bid/ask, fees, slippage and latency, not rolling ATM spot
   proxies. If historical option books are absent, gather prospective snapshots and
   label historical results as index-only. Avoid inventing fills and intrabar order.
C. Separate development and chronological holdout sessions; compare against simple
   momentum using matching timing/cost assumptions. Report net expectancy, drawdown,
   loss tails, fillability, coverage and trade count by regime/expiry distance. Win
   rate alone is insufficient. A small profitable sample does not establish an edge.
D. Paper-evaluate prospectively across multiple market conditions before enabling
   an actionable label. Fix criteria before looking at holdout results; if evidence
   is weak or confidence intervals broad, remain paper/watch-only.
E. Only then implement the simple decision card and event-driven lifecycle alerts.
   Current production stays unchanged during this research/planning task.

## User inputs still needed

Intraday versus overnight, trading capital, maximum loss per trade and per day,
and any existing NIFTY option position. No current CE/PE call has been made: this
session did not retrieve a fresh live NIFTY chain or verify an executable quote.

## User clarification

User replied "intraday or holding bot", interpreted as both intraday and overnight.
Support two explicitly separate modes, never silently carry an intraday loss:
- Intraday: closed-bar setup with predefined session exit; no overnight carry.
- Overnight/swing: separate daily/hourly trend and catalyst review, multi-session
  invalidation and holding horizon, expiry beyond intended holding period, and
  premium/IV comparison. Overnight stops cannot cap losses during gaps. Size against
  an explicit overnight loss/debit budget; no default reuse of intraday size.
Validate each mode independently. Trading capital and loss budgets remain unknown.

## Confirmed risk profile and local first implementation - 2026-10-06

User confirmed capital INR100000, planned loss INR3000 per trade, INR5000 per day,
and both intraday and overnight interest, then requested continuation.
Local NIFTY Options card now shows CE WATCH / PE WATCH / WAIT using existing fresh
option screens, an agreeing completed15m trend and a fresh confirmed numeric setup.
This is an observation, not the full proposed validated strategy or a saved plan.
Overnight directional guidance stays WAIT pending separate higher-timeframe/event
review. No new signal engine, order execution or profitable-edge claim.

Contract risk scenarios include a NIFTY budget calculator. Explicit manual inputs:
losses taken including charges, reserved open-position risk, available capital,
round-trip costs/slippage per unit; intraday option-premium stop or overnight exit
date. Values start blank; explicit user verification required; contract/side/expiry
or IST-day changes reset inputs. No account sync or assumed zero losses. Wins do not
refill the daily budget in this conservative research implementation.
Remaining risk = max(0,5000-losses-reserved); trade cap = min(3000,remaining).
Whole-lot ceiling respects matched current lot metadata, quote freshness, displayed
ask quantity and premium affordability. Intraday stop risk includes allowance;
overnight uses full premium+allowance and requires exit before expiry on a later day.
Same-day expiry excluded. Quotes remain indicative, stop loss is not guaranteed.
No persistence or automatic reservation: refresh manual inputs after every trade.

Files: frontend/src/NiftyPlan.jsx, TradeBudget.jsx, tradeBudget.mjs; integrated in
Options.jsx and OptionRisk.jsx. Risk tests and render checks updated. Local only;
no cloud, Telegram, credentials or volume changes. Full stateful alert lifecycle,
exact-option historical cost-aware validation and overnight strategy remain pending.

## SENSEX extension and deployment - 2026-10-06

User requested review/deploy then SENSEX. Both now deployed in one reviewed release.
The same risk limits are shared across indices, not a separate INR5000 allowance
for each. Each index uses its own selected chain and matched contract lot metadata.
Manual budgets must include combined losses/open risk; no account or cross-panel
synchronization. Quote receipts expire watches after15s; known stale exchange
source timestamps block budget sizing.19risk tests,61SSR cases and build passed.
Full overnight direction and strategy-validation work remain pending; this release
only provides watch observations and hypothetical budget ceilings. No orders.

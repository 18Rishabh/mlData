# Options comparison and risk release

22 September 2026. Scope reviewed before implementation: frontend-only comparison
of five nearby strikes in the currently loaded expiry, with long-call/long-put
hypothetical expiry payoff and bounded pre-expiry Greek sensitivity estimates.
Includes the preceding local compact Overview and shared selected-quote changes.
No backend, market alert rule, token ownership or data-fetch behavior changes.

## Calculations and limits

Entry assumption is the current ask. Expiry value is max(spot - strike, 0) for
calls and max(strike - spot, 0) for puts; P&L subtracts ask and entered costs.
Break-even includes entered costs; long-premium maximum loss is ask plus costs.
All amounts are per unit. Lot metadata is not verified, so no lot cash totals,
order quantity or trade sizing is claimed. Zero costs explicitly exclude fees/taxes.

Before-expiry estimate starts at midpoint; change = delta*dS + 0.5*gamma*dS^2
+ theta*(calendar hours/24) + vega*(IV percentage-point change). Exit estimate
subtracts half the unchanged current spread; P&L subtracts ask and costs. The zero
scenario loses the full spread. Constant Greeks/spread are simplifying assumptions;
this is not a full repricing model. Limits: +/-1% index move, 0-24 elapsed hours,
+/-2 IV points. Withhold within 24 hours of expiry, at/past expiry, for missing or
invalid quote/identity/Greeks/IV, implausible modeled prices, or unusable/stale data.
Expiry date comes from the current chain; regular index expiry close assumed 15:30 IST.
Receipt time is not a claim of independently verified exchange option-quote age.

Five nearest strikes are compared by strike or spread percent; unknown spreads sort
last. OI, volume, quantity and delta are displayed without an opaque ranking score.
Chosen strike/security ID stays fixed across refresh; missing contracts withhold
calculations. Symbol/expiry changes remount the simulator and reset its assumptions.
Outputs recalculate against current snapshots and are not a saved or executed trade.

## Validation and next work

23 frontend helper tests and 83 backend tests passed. 29 SSR checks and production
build passed. No available browser/app surface, so actual viewport, touch, disclosure
interaction and device appearance remain unverified. Production verification is
recorded in SESSION_HANDOFF.md after deployment.

Deferred explicitly: additional expiries, verified lot-based totals, multi-leg/short
option models, outcome lab, futures/breadth and streaming. Renewal success remains
unverified; no new broker request or token rotation was introduced by this release.

Sources: https://dhanhq.co/docs/v2/option-chain/ and
https://www.optionseducation.org/advancedconcepts/volatility-the-greeks .

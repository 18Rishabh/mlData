# 05 — Recommendation and risk quality (trader and PM lens)

## What the app actually outputs
The app does **not** output BUY CE / BUY PE / HOLD as an order-type recommendation. Its outputs are:

| Label | Where | Meaning in code |
|---|---|---|
| `CE WATCH` / `PE WATCH` | buying watch (buying_watch.py) | review only; tagged "review only" in labels |
| `WAIT` / `WAIT · no new entry` / `WAIT / CONFLICTING DIRECTIONS` | buying watch, setup watch | default, and every failed check |
| `HOLD` | one place in backend | not used as an action |

- Decision output contains `entry: None, stop_loss: None, targets: None, risk_plan: None, probability: None, live_order_execution: False` (decision_workspace.py:80-82). The app explicitly does not produce a stop, target or risk/reward for a directional call.
- Setup Watch does state invalidation: "two consecutive buffered 5-minute closes confirm; inside close invalidates" (handoff, Delivered features). So a **setup** has an invalidation rule. A **CE WATCH** label does not show one in the reviewed output.

## Against the required checklist
| Required element | Present? | Evidence |
|---|---|---|
| Entry condition (completed-candle trigger) | Partly (setup watch) | handoff, Setup Watch |
| Stop-loss | No (None) | decision_workspace.py:80 |
| Target | No (None) | decision_workspace.py:80 |
| Risk-reward | No | not found |
| Planned loss in rupees | Partly: option risk scenarios with lot totals | README:29 (not re-run; N/V) |
| Lots affordable | Partly: risk routes take lot size | risk_routes.py:32 |
| Validity time | Partly: as_of timestamps | buying_watch.py `as_of` |
| Invalidation | Partly (setup watch only) | handoff |
| Costs (brokerage, STT, taxes, spread) | Yes, in break-even check (uncommitted) and paper costs | buying_watch.py diff; README:36 |
| Theta/decay | Yes, in break-even check (uncommitted) | buying_watch.py diff message: "spread, charges, decay" |

## Useful and uncommitted: break-even check
The working-tree change adds "Index must move about N points in 30 min just to break even ... a typical 30-min move is about M" (buying_watch.py diff). This is the most trader-useful idea in the reviewed code. It is **not committed** and it currently breaks two tests and flips CE WATCH to WAIT. Commit it only after the tests pass, and record that it was reviewed.

## Event, expiry and liquidity warnings
- Event days (RBI, CPI, Fed, budget, results): **not warned on the decision screen**. Pulse links to calendars only (README:24).
- Expiry day: the app models Tuesday expiry (options_contract_terms.py:26) but does not warn about expiry-day gamma or pin behaviour on the buying screen. An `expiryPin.mjs` module exists in the frontend; its user-facing effect is N/V.
- Gaps and low liquidity: stale/gap checks exist for the chart (analysis_engine.py:45-46). Spread width and liquidity are not checked in the buying watch except through the break-even check.
- Holiday: no calendar (README:211-212).

## Discipline features
| Feature | Present? |
|---|---|
| Position sizing | Only via option risk scenarios (N/V) |
| Daily loss limit | Not found |
| Max trades per day | Not found |
| Cooldown after losses | Alerts have a 10-minute per-family cooldown (handoff). No trade-level cooldown in the decision output |
| Averaging-down block | Not found; no add-to-position logic exists, so none is suggested |
| Urgency / flashing | Alerts have sound. Not reviewed visually (N/V) |
| No live orders | Yes (`live_order_execution: False` throughout) |

## Scenario tests (a–f)
Not run in this pass (**N/V**). Required inputs: stored data for a trending day, a choppy day, an event day, an expiry day, a stale feed, and a news-contradicts-technicals case. The app's offline tests cover some of these paths (test_buying_watch, test_setup_watch, test_news_impact), but I did not count WAIT vs trade shares.

## Assessment (Inferred from code)
- Safety posture is strong: no order path, many "not a probability" labels, WAIT as default, fresh-input gating.
- Trade-completeness is weak: a directional label without a stop or invalidation in the same view is what a beginner would act on. The app does not promise profit, but it does not stop an impulsive first trade either.
- The uncommitted change currently makes the output more conservative (CE WATCH → WAIT). That is the right direction, but it has broken tests and an oversize Telegram message.

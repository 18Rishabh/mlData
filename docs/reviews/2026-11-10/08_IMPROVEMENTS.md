# 08 — Improvements (prioritised)

P0 = misleading or unsafe. P1 = high value. P2 = polish.
Effort: S (under a day), M (days), L (weeks).

## P0

### P0-1. Uncommitted change breaks 2 tests and makes a Telegram message oversize
- **Problem:** `buying_watch.py` (modified) and `entry_risk.py` (new) are uncommitted. They cause `test_ce_pe_and_no_oi_directional_score`, `test_iv_fall_and_rise_block_buying_with_values_visible`, and `test_telegram_precision_and_size_with_full_context` (4157 > 4096 chars). HEAD has only the unrelated `test_equity_replay` failure.
- **Evidence:** 03_accuracy.md "Test results"; `backend/tests/test_greek_review.py:86`.
- **Fix:** Decide whether the break-even check is intended. If yes: update the three tests to the new order and text, add a length guard in the Telegram sender (split or shorten at a safe boundary, as `news_notifications.py:83` does), and commit. If no: revert `buying_watch.py` and remove `entry_risk.py`. Do not commit with failing tests.
- **Effort:** S. **Impact:** prevents a silently dropped alert and a wrong WAIT/CE WATCH flip.
- **Re-test:** `python -B -m unittest discover -s tests` shows 1 failure (the pre-existing equity replay one) or 0.

### P0-2. A directional label without stop or invalidation in the same view
- **Problem:** CE WATCH / PE WATCH carries `stop_loss: None`, `targets: None` (decision_workspace.py:80). A beginner can act on the label without seeing where the idea is wrong.
- **Evidence:** decision_workspace.py:80-82; 05_recommendation_risk.md.
- **Fix:** Either (a) show the invalidation from Setup Watch next to every CE/PE WATCH label, or (b) rename the label to "Conditions met – review" and keep the entry/stop in the setup card. Option (a) is better for beginners.
- **Effort:** M. **Impact:** high on safety.
- **Re-test:** Screenshot of the decision card on desktop and 390 px; each directional label has a visible invalidation line.

## P1

### P1-1. "Support/resistance" fields are max-OI strikes
- **Problem:** `support=chain.max_put_oi_strike`, `resistance=chain.max_call_oi_strike` (analysis_engine.py:72). Name and downstream copy overstate what they are.
- **Fix:** Rename to `oi_put_wall` / `oi_call_wall` (or keep the key and change the label to "Max put OI strike (candidate)"). Keep README:83 wording on the UI.
- **Effort:** S. **Impact:** medium on interpretation.
- **Re-test:** `grep -rn "support" backend/app frontend/src` shows labelled candidates only.

### P1-2. Lot-size and expiry table is unverified against NSE circulars
- **Problem:** Values come from a secondary report and the file says so (options_contract_terms.py:8-10). NIFTY 65 and Tuesday expiry match third-party sources. BANKNIFTY and SENSEX values are not checked. Holiday shifts are not modelled.
- **Fix:** Open NSE circulars (FAOP70616, the expiry-day circular) and record the circular number and date in the table. Add holiday-shift handling from the NSE holiday list, or block expiry-dependent output on holiday weeks.
- **Effort:** S (verify), M (holiday model). **Impact:** high, because lot size drives every rupee figure.
- **Re-test:** Unit test for each dated entry with its circular reference; a test for a holiday-week expiry.

### P1-3. Bias regime is effectively price-vs-EMA20
- **Problem:** Price-vs-EMA20 alone (+40) passes the BULLISH threshold (+25). Both inputs are price-only and correlated (analysis_engine.py:53-54).
- **Fix:** Either require RSI or ADX to agree before a BULLISH/BEARISH regime, or show the score as "price vs EMA20" with RSI as a separate line. Add volume or futures confirmation when available.
- **Effort:** S–M. **Impact:** medium.
- **Re-test:** Unit tests for each quadrant (price above/below EMA × RSI zone) asserting the regime.

### P1-4. No exchange holiday calendar
- **Problem:** Market-closed days rely on the 3-minute candle gate (analysis_engine.py:42). On holidays the app shows stale or unavailable, and the label may look like a feed fault. Expiry is not shifted.
- **Fix:** Add an NSE holiday list (dated, sourced) and show "Market holiday" instead of "stale".
- **Effort:** S–M. **Impact:** medium, reduces false alarms.
- **Re-test:** Fixture for a holiday date shows "Market closed (holiday)" and no stale alert.

### P1-5. No event-day or expiry-day warning on the decision screen
- **Problem:** RBI, CPI, Fed, budget and results days are not flagged. Expiry is modelled but not warned on the buying screen.
- **Fix:** A dated event list (sourced) that adds a visible caution to CE/PE WATCH on those days.
- **Effort:** M. **Impact:** high for a beginner.
- **Re-test:** Fixture for an event day shows the caution text.

### P1-6. Live freshness not verified during market hours
- **Problem:** The app's core promise (no stale data shown as live) is not measured in this review.
- **Fix:** Run the N/V checks in 02_speed_freshness.md during the next market session, with reference values from a broker terminal.
- **Effort:** M. **Impact:** very high on trust.
- **Re-test:** Table of 10+ samples with delay and worst case, stored under `review/`.

## P2

### P2-1. Frontend main chunk 746 kB
- **Problem:** One JS chunk, Vite warning (`pnpm build`). Slow first load on phones over Tailscale.
- **Fix:** Route-level code splitting (OptionsLab and CE/PE lab are large). Measure before and after.
- **Effort:** S–M. **Impact:** medium on phones.

### P2-2. Handoff document is stale
- **Problem:** `docs/SESSION_HANDOFF.md` says "Updated: 2026-09-19", while today is 2026-11-10 and the last commits are on 2026-11-10. AGENTS.md requires an update after material work.
- **Fix:** Update the handoff with the current state, without secrets.
- **Effort:** S.

### P2-3. Very long single-line JSX components
- **Problem:** e.g. `OptionsLab.jsx:66` is one line of about 2,000 characters. Hard to review and hard for a phone or screen reader.
- **Fix:** Split into sub-components with line breaks.
- **Effort:** M. **Impact:** maintainability.

### P2-4. Pre-existing failing test
- **Problem:** `test_equity_replay.EquityReplayTests.test_offline_cli_preserves_input_and_existing_output` fails at HEAD.
- **Fix:** Investigate; not investigated in this pass.
- **Effort:** S.

### P2-5. Missing trader features
- FII/DII flows, max pain, user-defined watchlist, RBI/CPI/Fed calendar, user-set alert thresholds beyond fixed families.
- **Effort:** M–L each. **Impact:** completeness (4-point category).

## Quick wins this week
1. Resolve P0-1 (commit or revert; fix the Telegram length).
2. Verify the three lot-size entries against NSE circulars (P1-2, the first part).
3. Rename max-OI fields (P1-1).
4. Add invalidation text to CE/PE WATCH (P0-2 option a, if quick).
5. Update the handoff (P2-2).

## Target first-screen layout (mobile)
1. Status line: "Data fresh · 4 s ago" or "Stale · last update 09:42" in text and icon.
2. Decision: "WAIT — no new entry" or "CE WATCH — review only", with reason in one sentence.
3. Invalidation: the level and time that cancels the idea.
4. Break-even check: "Must move about N points in 30 min; typical move M."
5. Event or expiry caution if applicable.
6. Market context (regime, VIX, PCR, labelled "OI-based").
7. Everything else behind expand controls.

## 30/60/90-day roadmap
- **30 days:** P0-1, P0-2, P1-1, P1-2 (verify), P1-4 (holiday). Start the N/V freshness test on 3 market sessions and record results.
- **60 days:** P1-3 (regime rule), P1-5 (event calendar), P1-6 (live freshness sign-off), P2-1 (code splitting), scenario tests a–f with stored data.
- **90 days:** Trade-level journal with costs and paper results; re-run the scorecard with the same categories; P2-5 features as needed. Do not present any probability until a tested sample with costs exists.

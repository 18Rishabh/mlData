# Alert quality fixes - 13 October 2026

## Changes

- Dhan index history requests now use date-only start and the following date as exclusive end, matching the existing option-history request convention. Read-only production broker comparison for 12 October: same-day timestamp bounds returned zero bars; date-only 12 October to 13 October returned all 375 bars, starting 09:15. The old ten-day request ending 12 October 15:30 returned bars only through 9 October. This confirms a request-boundary defect; next live-session verification is still needed to establish its full effect on opening-range availability.
- Buying assessments preserve fresh 15-minute market direction separately from final entry eligibility. Telegram shows both. No signal threshold was relaxed.
- Without an ordered 5-minute directional candidate, dependent option/setup checks are not assessed; valid CE and PE Greek observations remain available. No false missing-contract reason is generated solely because no direction was selected.
- Routine level/setup messages default to a minimum 30-minute gap per index, configurable with NOTIFICATION_ROUTINE_MINUTES (effective bounds 15 to 120). This is event-driven throttling, not a guaranteed timed summary or one combined message across indices.
- A new qualified watch, withdrawal/change of a previously pushed watch, new structural reference event, or rapid IV event can bypass the routine gap. Same-close messages within 90 seconds remain coalesced. Previously pushed setup invalidations keep their immediate cancellation path. Transport-uncertain attempts remain recorded and are not blindly retried.
- Qualified-watch withdrawal is now detected even without a new moving-average cross.

## Validation

256 backend tests passed, including request date boundaries, opening-range availability through current-day cache refresh, valid Greeks with mixed entry direction, separate market direction, priority delivery and watch withdrawal.

An offline delivery-policy replay of the same accepted 12 October archived candidates selected 32 messages (NIFTY 10, BANKNIFTY 10, SENSEX 12), versus 51 actually delivered under the old policy. This replay does not recompute market inputs, new reference levels or entry rules and is not a prediction of the next session's message count. No test Telegram message or order was sent.

## Remaining verification

Check the next live session after enough completed candles: opening-range values remain present, historical windows contain the current session, material transitions arrive, routine repeats are reduced, and valid Greek observations are not described as unavailable merely because entry direction is mixed. The existing 20-current-session-minute analysis warm-up remains intact; this release does not claim alerts from market open.

A combined multi-index periodic digest and more detailed numerical next-entry conditions remain separate work. No UI bundle changes in this release; the backend reasons and Telegram presentation are improved.

## Deployment

Deployed via guarded five-file release. Running source hashes match; process health OK; Telegram enabled with no delivery, audit or checkpoint errors. Cloud renewal owner and automatic renewal remain active, with no pending persistence. Environment, persistent volumes and frontend assets preserved. Rollback image: `index-desk:before-alert-quality-20261013`.

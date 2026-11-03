# Ingestion reliability release - 12 October 2026

## Implemented

- Index and selected-option candle requests retain the original ten-calendar-day
  warm-up. Completed-session candles persist in a separate `dhan-candles.sqlite3`
  next to the existing snapshot database, on the production data volume.
- During the following hour, refresh only today's entire session each60seconds
  (existing cache TTL). Today's response is authoritative: corrections and gaps
  replace the previous response, and a failed request cannot return an old success.
- Reconcile the full ten-day window hourly. Key includes instrument/segment/type,
  interval and session date; old cache records are pruned after two days. Cached
  data is validated on read. Storage failure falls back to ordinary full broker
  requests; empty prior history is not recorded as a successful warm-up.
- Existing private `/api/v1/diagnostics` now exposes per-endpoint request count,
  failures, total/last request duration, chain-cache statistics and candle-cache
  hits/refills/storage errors. Counters reset on process restart; these are not
  account-wide quota metrics. No tokens/request bodies recorded.
- Option observations distinguish missing baseline, stale current/source time,
  wrong comparison window, expiry mismatch, missing ATM strike and unmatched
  contract IDs/values. Telegram activity section displays the bounded reason.

## Verification and boundaries

237 backend tests pass. New coverage includes provider request dates, restart
reuse, correction handling, no stale fallback, date/instrument isolation, hourly
refresh, corrupted storage, empty history and observation failure explanations.
Signal gates, paper-plan rules, closed-bar/freshness checks and alert cooldowns
unchanged. No streaming or historical strategy evaluation implemented here.

Five production files deployed with source/image rollback protection; existing
environment, renewal ownership, persistent volumes and frontend assets preserved.
Initial postflight: all deployed source hashes match; container healthy, HTTPS200,
Telegram monitor enabled, no delivery/audit/checkpoint errors. Three initial
history fills succeeded with zero storage or broker request failures. At initial
check all indices were WAIT with no usable current-session candle; this is not
evidence of a live trade setup. Subsequent cache reuse is recorded in handoff.

## Next phase

Measure request volume, payload and gap rates over market sessions; add a shared
daily budget before expanding API use. Dhan WebSocket requires separate binary
decoder, reconnect/gap recovery and token rotation testing. Current-session
incremental windows beyond this daily split should only follow a persisted gap
and correction reconciliation design. No claim of quantified efficiency or
trading-performance improvement yet.

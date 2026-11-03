# Dhan stream shadow rollout - 12 October 2026

This is a diagnostic integration, not an alert data-source migration.

## Implemented

- One socket started only by the production process holding Dhan renewal ownership.
- Index ticker subscriptions and Full subscriptions for the monitored ATM CE/PE
  contracts (up to nine instruments). Option contracts come from REST security IDs;
  stale IDs are unsubscribed and old state discarded when the ATM selection changes.
- Binary packet boundaries and lengths checked before updating state; ticker,
  quote and Full packets supported, including five-level displayed depth.
- Unknown variants excluded and type/length counted; OI-only updates cannot make
  a price fresh. Out-of-order trade timestamps ignored, old generations cleared.
- Freshness requires current connection, generation, recent receipt and recent
  non-future last-trade timestamp. This does not verify OI/depth timestamps.
- Token changes reconnect with the new in-memory credential. Ping/pong, bounded
  queues, cancellation and reconnect backoff implemented. HTTP401/403/429 and
  broker disconnect responses slow retries to120seconds. No raw library errors
  or token-bearing connection URLs are logged.
- Diagnostics under `/api/v1/diagnostics` -> ingestion.stream. Price comparisons
  are receipt-time observations, not an accuracy score. Nothing feeds alerts,
  candles, Greeks/IV or paper trades. REST remains authoritative; it supplies
  history and gap recovery. Stream-based candle rebuilding is not implemented.

## Validation

245 backend tests pass, including framing/depth fields, malformed frames, unknown
variants, source/generation freshness, subscribe/unsubscribe, token changes and
redaction. Production first connected and received160messages, then rejected an
undocumented length variant. Follow-up guard prevents that case from causing
reconnection loops. Subsequent broker HTTP429 required a cooldown; do not describe
the stream as fully validated or ready to drive alerts. Latest live status is in
the session handoff.

Before promotion: collect normal-session packet-format coverage, verify sustained
freshness for all selected instruments, measure disconnect/gap behavior and
timestamp-aligned differences, and test recovery under real token rotation.
Unknown formats require verified schemas; never infer their fields by guessing.
No orders, extra Telegram alerts or subscription purchases made.

## Deployment

Only main.py,dhan_provider.py,dhan_stream.py changed. Latest protected release
stage `/opt/index-desk-stream-20261012-r3`; rollback to the pre-stream REST image is
`index-desk:before-stream-20261012`. r2/r3 backup tags contain intermediate shadow
builds. Existing environment, renewal, volume identities and frontend preserved.


## Decoder fix and live verification (same day)

The five-minute follow-up showed reconnect churn and zero fresh instruments.
Fixes: malformed frames clear quote state and are counted without closing the
socket; broker disconnects still reconnect with backoff. Backoff resets only
following a sustained connection, not every first quote. Depth quantities and
order counts now use unsigned fields, matching the official Dhan Python SDK.

Live packets across all nine NSE/BSE/index instruments showed last-trade epochs
19800 seconds ahead of UTC (IST wall-clock encoding). A feed-specific fixed19800s
normalization now retains raw_trade_epoch separately. This is based on observed
feed behavior, not a claim that the documentation specifies this convention.
No dynamic nearest-time adjustment is allowed; genuinely future/stale normalized
timestamps still fail freshness. Tests cover raw retention and shifted timestamps.
Official SDK consulted: https://github.com/dhan-oss/DhanHQ-py/blob/main/src/dhanhq/marketfeed.py

248 backend tests passed. r4 introduced safe packet diagnostics and stopped the
reconnect loop; r5 contains the complete timestamp/unsigned-count fix. Latest
stage /opt/index-desk-stream-20261012-r5. First r5 check: connected,one connection,
zero invalid packets and five fresh instruments while subscriptions warmed up.
Final sustained verification is in SESSION_HANDOFF.md. All operation remains
shadow-only; no signal eligibility change or stream-derived candle backfill.

# Recorded replay validation — 23 September 2026

Local research only. No market-performance result has been produced.

## Evidence reviewed

- [Dhan Full packets](https://dhanhq.co/docs/v2/live-market-feed/)
  document last-trade time at bytes 15–18 and five depth levels at bytes
  63–162. Existing decoder offsets match. No separate book timestamp is documented;
  trade time and receipt time must not replace it.
- [Dedicated depth](https://dhanhq.co/docs/v2/full-market-depth/) documents price,
  quantity and order count with sequence/row-count headers. Neither 20 nor 200
  levels documents book time. Switching feeds does not resolve strict replay timing.
- [Instrument columns](https://dhanhq.co/docs/v2/instruments/) describe TICK_SIZE
  without explicitly specifying paise-to-rupee conversion. Keep the divisor
  explicit and unverified pending authoritative unit evidence for the segment.
  Price magnitude and third-party adapters are insufficient.
- [Historical candles](https://dhanhq.co/docs/v2/historical-data/) provide epoch
  timestamps and OHLC, not historical first-availability timestamps. A later
  download cannot establish availability at a past decision time.

## Archive assessment

Read-only audit of `.verification/paper-recordings.sqlite3`: one master captured
22 September at 13:33:24.698865 UTC, matching stored SHA-256, zero market packets.
Capture was after the Indian index session and cannot validate that morning's
contracts. Hash integrity does not prove historical validity or tick units.

Audit now checks master hashes, aware times, master-before-packet ordering,
missing master references, receipt regressions, raw decoding and agreement with
saved parsed metadata. Positive two-sided depth is counted separately from replay
readiness. Contract identity/expiry/tick coverage requires the master resolver and
separate evidence; this audit does not certify those properties.

## Required before real replay

1. Obtain documented book timing and validate raw protocol/entitlement during
   market hours, retaining distinct source and receipt times.
2. Capture dated contract metadata before decisions, with verified tick units and
   coverage for every selected contract. Never backdate today's master.
3. Record completed-bar observations prospectively: original response, instrument,
   interval, request/receipt times, bar time semantics and revisions. Availability
   is no earlier than actual recorded receipt. Missing observations remain missing;
   bar end must not be used as an invented availability timestamp.
4. Check session continuity and clock consistency before deterministic replay.
5. Evaluate explicit costs/slippage and sensitivity only after those gates pass;
   report missed fills, incomplete exits and open positions. No risk defaults chosen.

No authenticated live capture was attempted: the cloud renewal check showed a
failure and checks were outside market hours. Real replay remains blocked.

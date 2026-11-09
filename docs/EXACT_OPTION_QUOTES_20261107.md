# Exact-contract quote recorder

This extends the CE/PE lab's evidence foundation. It records research observations only: no broker orders, market options paper entries, setup scores or probabilities.

Initially deployed 2026-11-07 as `exact-quotes-20261107T131759Z`, with both flags off. The subsequent [controlled recording pilot](OPTIONS_RECORDING_PILOT_20261107.md) enables both flags through 16 November and adds a quality report/session gates. Final live checks passed at 1366/390/320 pixels with the real status API, no runtime errors, no mutating requests and no unrelated API polling. Backend/frontend hashes, active chart and paper bots, Dhan renewal ownership, protected bot overlays and existing database inodes were verified. Market-hours collection and physical Telegram behavior were not exercised by these weekend checks.

## Capture policy

Both `OPTIONS_CAPTURE_ENABLED` and `OPTIONS_QUOTE_CAPTURE_ENABLED` must be true, with Dhan selected and evidence storage initialized. Both are enabled for the bounded pilot; opening the UI does not configure either flag. The quote sampler has no independent polling loop: fresh existing NIFTY dashboard refreshes trigger it, with at least 15 seconds between attempts and only one request in flight.

Admission requires a same-process index source timestamp and chain receipt within 15 seconds, a fresh public contract catalog, and a regular session from the existing annual calendar, 09:15 inclusive to 15:30 exclusive IST. Unknown calendar years, listed holidays and special sessions are excluded. Amendments and emergency closures remain unverified. Chain receipt freshness does not prove chain exchange time; an absent chain source timestamp remains an evidence limitation.

The first eligible daily selection contains CE and PE at ATM and one adjacent strike on each side, plus the catalog-selected nearest future. Selection requires exact IDs to agree between the chain and catalog. Ambiguous or missing identities block sampling. The seven original identities are committed to the evidence database before requesting quotes. A restart restores that day's cohort instead of replacing it with current ATM. Later samples include both the original identities and the current seven-contract selection, capped at 14 unique IDs. This is a daily research cohort, not a list of paper positions or a held strategy contract.

A changed or unavailable original identity blocks the batch; the sampler never redirects it to another strike. A new IST date permits a new cohort. Future-dated retained state blocks capture. The cohort's catalog observation and file fingerprint are retained; historical effective lot rules remain unverified. New batches/cohorts also retain index spot/source time, chain receipt/source time, selected expiry and selection processing time. Older records are not backfilled. This selection context does not provide a complete candle/strategy decision replay dataset.

## What quotes mean

The internal reader calls the existing provider's shared `marketfeed/quote` path, using the same HTTP pool, auth gate and quote pacer. It creates no new token owner, broker connection or stream subscription. There is no browser endpoint accepting arbitrary security IDs. Response fields use a strict allowlist; unrelated instruments and raw errors are not stored.

Each requested identity gets a record, including missing-quote issues when absent. The projection retains last price, cumulative volume/OI, last quantity, parsed last-trade time, response receipt time and up to five displayed levels on each side. Numeric zero in OI/volume remains zero. Missing fields remain null. A zero-price padded level does not become a valid bid/ask. Crossed/locked books, unsorted levels and stale/future trade times are flagged.

Trade time is never assigned to book source time. Book source time stays null and execution verification stays false. Repeated last quantity is not a unique trade print. No footprint, aggressor side, signed volume or automatic fills are derived. These distinctions follow the fields exposed by [Dhan's quote documentation](https://dhanhq.co/docs/v2/market-quote/).

Successful quote transactions are awaited, with a 20-second broker-request bound and a 15-second seed-to-receipt admission bound. Quota, metadata, provider or storage failure records a local capture gap and exposes a sanitized status. The original cohort survives a failed later request. Shutdown drains an in-flight bounded sample before closing the catalog/recorder. Queue/crash/completeness and storage quota limitations of the evidence foundation remain; no continuous market coverage is claimed.

## UI and validation

Open **CE/PE lab → Market evidence recorder**. It shows whether exact-contract sampling is off, saved samples for the current process, the frozen cohort date and capture errors. Stored evidence remains accessible through the existing bounded evidence pagination. Historical samples do not qualify real-time entry readiness.

Twelve new tests cover missing/zero/malformed fields, bounded depth, separate clocks, crossed books, annual session gates, durable cohort-before-request, ATM changes and restart, identity changes, chain/catalog disagreements, failed storage, stale/mock/disabled/cadence admission, late responses and the shared provider path. The full backend suite passed 463 tests. Existing CE/PE browser checks passed at desktop and phone widths; the production build passed with the existing chunk-size advisory.

Next: controlled market-hours recording, source/clock and data-completeness reports, storage sizing, decision-to-observation linkage and exact-contract historical backtests. Paper decisions and calibrated probabilities require separate qualification.

# CE/PE contract identity foundation

Status: deployed on 2026-11-07 as part of the CE/PE lab; the subsequent [bounded recording pilot](OPTIONS_RECORDING_PILOT_20261107.md) is enabled through 16 November. No market options paper account, trading recommendation, probability or order execution was added. The [quote recorder extension](EXACT_OPTION_QUOTES_20261107.md) describes the following implementation stage.

## What changed

The optional normalized NIFTY recorder now has a public Dhan contract catalog. It starts only when Dhan capture is explicitly enabled and evidence storage starts successfully. Disabled or mock operation creates no catalog task or HTTP client. The existing dashboard/alert paths never wait for its download.

The catalog refreshes hourly, retries failures after five minutes and uses a bounded public CSV download (128 MiB, 16 KiB rows, 300,000 derivative identities and at most 10,000 accepted NIFTY records). Refreshes publish a complete replacement only after parsing succeeds. Errors are sanitized; failures withhold matches even if an older catalog remains in memory. Status requests read cached state and initiate no downloads.

Every accepted option match requires the same NSE derivative security ID, expiry, strike and CE/PE side. Conflicting or malformed duplicate identities are withheld. Lot sizes must be positive whole numbers. Metadata must have been observed earlier than or at processing time, on the same IST date, less than one hour ago. Expired options cannot match. Nearest futures are selected using actual catalog expiry dates; ambiguous identities at the nearest expiry are withheld.

Snapshots retain matching contract records, the public file SHA-256 and metadata observation time. They do not mutate the original chain. Separate catalog observation/failure events provide operational context; these still depend on the recorder's queue and storage limits. Queue acceptance is not a durable-write guarantee. The full catalog is not archived: only its manifest/nearest future and contract records attached to captured snapshots are retained. Restart requires a new catalog fetch and does not manufacture earlier metadata.

Raw tick sizes are preserved with `tick_size_inr: null`. Their unit conversion remains unverified. Observed lot sizes are not historical effective-date rules. Neither is used to qualify market entries or replace the synthetic lab's explicitly fabricated contract.

The CE/PE lab recorder panel shows catalog freshness, observed time and nearest future identity, with clear warnings about missing historical validity and tick units. It does not imply that futures quotes or executed order flow are available.

## Read-only cloud audit

The audit at 2026-11-07 12:47 UTC found the service healthy, Dhan cloud renewal active and both chart/paper bots connected. Protected environment fingerprints remained unchanged. No paper account was present. Production still serves the earlier paper-complete release.

This was a Saturday audit: the stream had no fresh instruments and the NIFTY chain was stale. The chain supplied contract IDs but no source timestamp or lot sizes. The public catalog supplied 4,407 NIFTY options and three NIFTY futures, with observed lots of 65. Raw ticks were 5 for sampled options and 10 for futures. These observations are dated evidence, not permanent exchange specifications. The underlying security ID in the catalog was 26000; it must not be substituted with the index quote ID 13.

Futures subscription membership, depth entitlement, executed-trade completeness and regular-session performance remain unverified. No broker subscriptions, credentials, schedules or server configuration were changed by this stage.

## How to read the UI

Open **CE/PE lab** from the dashboard. The existing simulation remains fabricated practice. In **Market evidence recorder**:

- **Off:** capture/catalog is disabled; opening this page does not enable it.
- **Fresh:** the observed public catalog can match exact identities now; this is not an entry signal.
- **Unavailable or stale:** lot and identity enrichment are withheld until a successful fresh download.
- **Nearest catalog future:** identity only; no futures quotes, depth or trade prints are captured by this stage.

## Verification and next steps

Ten added catalog tests cover streaming parsing, bounds, file fingerprints, lot validation, duplicate conflicts, exact matching, freshness/date boundaries, futures ambiguity, disabled lifecycle, failed refresh/cancellation and snapshot projection. The full backend suite passed 451 tests. Browser checks passed at 1366/390/320 pixels, including catalog status/error rendering and 22px text without horizontal overflow. Production build passed with the existing bundle-size advisory. Tests use synthetic fixtures, not market-hours qualification.

Next: record a stable set of exact option contracts and the catalog-selected future through the existing paced broker client; retain identities across ATM changes/restarts; distinguish receipt time from trade/book source time. Then qualify freshness, costs and virtual fills during actual sessions. No strategy success rate or probability should be published before independent historical and prospective validation.

Primary references: [Dhan instrument catalog](https://dhanhq.co/docs/v2/instruments/), [Dhan quote fields](https://dhanhq.co/docs/v2/market-quote/), [NSE contract specifications](https://www.nseindia.com/static/products-services/equity-derivatives-contract-specifications). The NSE price steps do not independently establish the units of Dhan's CSV tick field.

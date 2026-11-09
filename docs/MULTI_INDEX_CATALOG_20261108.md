# Multi-index contract catalog

Deployed 8 November 2026. Fresh production catalog coverage is present for all three
indexes; no market-session quote observations have yet been verified.

The observed public contract catalog now parses NIFTY and BANKNIFTY on NSE and
SENSEX on BSE. It uses the existing public detailed master file and the exchange
mapping already used by the on-demand contract metadata service. Refresh cadence,
download/row bounds and broker request settings are unchanged.

## Identity and compatibility

- BSE security IDs have a separate internal namespace, so the same numeric ID on
  NSE and BSE cannot overwrite or invalidate the other exchange's record.
- Conflicting rows within an exchange remain blocked, including conflicting index
  names, lots, strikes or malformed rows. No last-row-wins behavior.
- Exact matches require the requested index as well as security ID, expiry, side
  and strike. The default index remains NIFTY for existing callers.
- Nearest future selection is independent for each index; duplicate futures at the
  same nearest expiry remain ambiguous. Actual returned expiry dates are used.
- NSE internal keys and existing NIFTY cohort identities are preserved. Quote cohorts
  retain exchange identity when validating persisted contracts.
- Limits remain 128 MiB per file, 16 KiB per row and 300,000 tracked derivative IDs.
  Retained recognized contracts are capped at 10,000 per index and 30,000 total.

Catalog status adds per-index counts, freshness, nearest future and a flag describing
whether the exact-quote recorder supports that index. An index with no returned
contracts is not marked fresh. The existing `contracts` field retains its NIFTY
meaning; `total_contracts` counts all recognized records.

## Per-index quote cohorts

The deployed exact-quote sampler selects the nearest three strikes and nearest
future independently for NIFTY, BANKNIFTY and SENSEX. Each index has its own durable
daily cohort, with exchange and symbol identity checked on restore; the legacy
`QUOTE_COHORT` remains the NIFTY record. SENSEX quote requests use `BSE_FNO`, while
both NSE indices use `NSE_FNO`. The existing shared 15-second attempt gate, provider
pacer, one in-flight request, 14-ID batch cap, pilot dates, freshness checks and
storage quota are unchanged. Existing refreshes remain the only trigger.

Full-chain snapshots remain NIFTY-only. Exact quotes are sampled evidence, not
validated book timestamps, trade prints, executable liquidity, paper entries or
live recommendations. No additional quota or broker polling loop was enabled.

## UI and scope

The lab shows **Contract metadata by index**, with distinct metadata freshness and
quote-recording support. The recorder panel also displays each index's frozen
cohort date. Old servers show an unavailable-detail message; stale catalogs do not
display fresh counts. Mobile layouts were inspected.

The catalog and exchange-aware sampler are deployed for all three indexes. At the
post-deployment check, the refreshed catalog reported 4,410 NIFTY, 2,499 BANKNIFTY
and 4,355 SENSEX contracts. These are current metadata counts, not quote samples or
historical exchange-rule verification. No regular-session exact quotes had been
collected yet; all cohort dates remained not sampled and qualification remained
DATA_BLOCKED. Historical lot validity and tick-unit verification remain false;
rupee tick size remains unknown. No market paper account or live entry is enabled.

## Verification

Per-index cohort regressions cover durable isolation, legacy NIFTY restoration,
exchange-segment routing, retained BSE identity, and continued NIFTY-only chain
snapshots; the focused set has 48 backend tests and the full backend suite has 529
passing tests. The updated recorder panel passed 81 frontend tests, 163 SSR render
checks and a production build. Production API and all five HTTPS assets were
verified; the recorder panel showed all three indexes as supported and not sampled.
Browser checks at 1366/390/320px showed all three index rows without horizontal
overflow and made no changes. The catalog-stage UI previously passed nine
fresh/stale/legacy browser cases. Five catalog backend cases cover exact multi-index
matches, same-number cross-exchange IDs, conflicting BSE records, wrong-exchange
rejection and independent futures. Production build retained the existing
large-chunk advisory. Logs: [catalog audit](../audit/catalog-20261108/) and
[deployment/postflight evidence](../audit/).

Next: during the next configured regular session, verify real exchange-specific
quote batches and review per-index quality and storage growth. Do not treat metadata
coverage or REST displayed depth as source-clock qualification. Keep entry
qualification blocked until independent feed, historical rules, risk and strategy
validation are complete.

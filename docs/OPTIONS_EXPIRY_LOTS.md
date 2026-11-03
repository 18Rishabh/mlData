# Expiry explorer and contract-matched lot totals

22 September 2026. Implemented, tested locally and DEPLOYED. Plan: verify cloud
health and renewal, check browser availability, review official instrument/expiry
contracts, implement a separate explorer, and test before any new release.

## Scope

- GET /api/v1/option-expiries/{symbol}: Dhan's four nearest active expiry dates plus
  an active configured monitoring expiry. Other providers return an explicit error.
- GET /api/v1/option-explorer/{symbol}?expiry=YYYY-MM-DD: allowlisted expiry chain
  with optional ce_lot_size/pe_lot_size and metadata receipt time/error.
- Monitoring/recorder/default options keep their configured or auto-selected expiry.
  Explorer selection never writes configuration or changes alert rules.
- Dedicated bounded chain cache separates symbol AND expiry; monitor and explorer
  share requests for an identical chain. Existing broker pacing and 3.1-second TTL
  retained. At most 15 explorer/monitor chains fit in 16 slots across three indices.
- UI compares an exact strike across monitored and selected expiries. A missing
  strike is unavailable; no near-strike substitution. Prices are separate received
  snapshots, not simultaneous prices or independently verified exchange quote ages.
- Hypothetical whole-lot totals (1-100 lots) scale current ask premium, entered
  per-unit costs, maximum loss and scenario P&L. Per-unit calculations remain visible.
  Lot totals are not an order or a suggested position size.

## Public metadata

Dedicated credential-free HTTP client retrieves the detailed public Dhan CSV on
request only. Streamed input is bounded to 128 MiB and 16 KiB per row; only relevant
index option records remain in memory. One in-flight download is shared; success
cached one hour and keyed by IST date, failures cool down for five minutes. No stale
metadata reuse and no persistent file/volume requirement. Loading metadata can make
an initial chain receipt stale; calculations wait for the next fresh refresh.

Matching requires exchange, derivatives segment, OPTIDX, underlying symbol, contract
ID, expiry, strike and CE/PE side. Lot units must be positive integral numbers.
Conflicting duplicate identities are unavailable. Underlying symbol is matched rather
than assuming the master underlying ID equals configured quote ID (the live SENSEX
sample used a different underlying ID). Copy-on-enrich preserves monitoring objects.
Failures return generic status and null lots, never raw HTTP/error data. Frontend
independently checks same IST metadata date and age <=1 hour before cash scaling.

Source: https://dhanhq.co/docs/v2/instruments/ and
https://images.dhan.co/api-data/api-scrip-master-detailed.csv . Retrieval time proves
when metadata was obtained, not exchange publication time or future immutability.
Expiry discovery/chain contract: https://dhanhq.co/docs/v2/option-chain/ .

## Validation

93 backend tests; 27 frontend helper tests; 34 SSR render cases plus three snapshot
identity assertions; production build passed. Tests cover distinct expiry caches,
configured expiry preservation, invalid choices, exact metadata matching, invalid
lots, duplicates, stale date/age, credential-free public requests, failure cooldown,
sanitized errors, lot arithmetic, missing Greek estimate and overflow. SSR verifies
loading/unavailable/missing-strike views, not browser interaction.

Live public CSV parsed 9,564 valid index-option identities. Local matcher tested
against read-only cloud dashboard snapshots: all calls and puts matched on 236 NIFTY,
364 BANKNIFTY and 196 SENSEX strikes. No local broker credential or renewal process
used for the initial local validation. After deployment, authenticated explorer requests
verified both monitored and alternate expiries: NIFTY 22/29 Sep (236/268 strikes),
BANKNIFTY 29 Sep/27 Oct (364/355), SENSEX 24 Sep/1 Oct (196/182). Every returned call
and put matched a lot size; default monitoring expiries stayed unchanged.
No browser/app surface available; actual laptop/mobile/touch QA remains pending.

Production now serves JS index-OjMcq2lr.js / CSS index-BXwiO_t-.css with the new
backend endpoints. Container/HTTPS/alert monitoring checks passed. Rollback image:
index-desk:before-expiry-lots-20260922. Production environment, permissions and volumes
preserved; no token rotation or Telegram test. Automatic renewal still not verified;
observe the scheduled window separately. Full release record: SESSION_HANDOFF.md.

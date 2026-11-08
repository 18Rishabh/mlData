# Per-index recorded-data qualification gaps

Implemented locally on 8 November 2026; not deployed.

The bounded recorded-data quality audit now returns an additive `qualification`
section, schema `options-observation-gaps-v1`. It groups recognized exact-option
observations by NIFTY, BANKNIFTY and SENSEX and counts:

- Incomplete contract identity (exchange/segment, underlying, side, expiry, strike).
- Missing option-book source timestamps and stale/future source times (5-second audit window).
- Unverified recorded book-clock declarations, independently of timestamp presence.
- Missing/invalid top bid/ask quantities and prices.
- Missing observed lot sizes and tick sizes in rupees.

Futures are counted only as context. Unrecognized index identities are counted as
unassigned, never guessed from security ID. Malformed and synthetic batches remain
excluded by the existing whole-batch validation. Numeric-string strike/tick metadata
is supported; book prices remain strict finite numbers. Expiry checks use IST dates.
Partial audits remain explicitly incomplete.

The report inspects observations at their recording time, not current market freshness.
Receipt time and last-trade time do not substitute for option-book source time. A
recorded verification flag is only a declaration; it cannot independently establish
the clock's meaning or the feed's trustworthiness.

Every index remains DATA_BLOCKED with market-entry qualification false. Historical
contract-rule validation, independent feed validation, a qualified market risk engine
and strategy validation remain unconditional blockers. Even complete-looking fixture
records do not bypass those requirements. The existing market capability remains
unchanged; no order or entry path was added.

## UI

The CE/PE lab's Recorded data quality panel adds an expandable section for each index.
No option observations displays **not assessed**, rather than suggesting zero errors
means a validated feed. Each section shows counts and plain-language reasons. Older
server reports show a compatibility message. The exported quality JSON contains the
same per-index detail. Synthetic practice remains separate.

The current exact-contract collector/catalog is scoped to NIFTY. This batch does not
expand collection to BANKNIFTY/SENSEX or make new broker requests. Their empty evidence
is made visible rather than inferred from NIFTY. Future multi-index recording must
establish provider coverage, exact identities and dated rules separately.

## Verification

518 backend tests passed, including seven new qualification/integration tests.
81 frontend helpers and 163 existing SSR cases passed. Nine offline browser cases
covered current, partial and legacy reports at 1366/390/320px, with no mutating calls,
runtime errors or horizontal overflow. Mobile screenshot inspected. Final build
passed with the existing large-chunk advisory. Browser data were fixtures, not live
market observations. Evidence: [qualification audit](../audit/qualification-20261108/).

Next: release the pending practice and qualification UI changes through guarded
preflight, then inspect regular-session evidence and qualify the actual provider
contract/book-time inputs. A blocked state should only change when its prerequisites
are implemented and supported by evidence; it is not a configuration switch.

# Durable synthetic options lifecycle

Local implementation, 8 November 2026. This is a developer-facing persistence
foundation, not a market paper account or live recommendation feature. No API,
UI, background runner, broker connection or deployment was added in this batch.

## Implemented

[OptionsLedger](../backend/app/services/options_ledger.py) wraps the existing
[long-option simulator](../backend/app/services/options_simulation.py) with SQLite
transactions. Explicit initialization creates separate synthetic tables; normal
reads/writes require an existing database. Opening a ledger never runs a strategy.

One account shares its virtual cash, consumed loss budget, entry cap and one-position
limit across contracts. Each reservation requires an explicitly synthetic contract,
premium stop, premium target and quoted book. Fees and slippage remain explicit
illustrative assumptions from the simulator, not verified Indian brokerage/taxes.

Supported commands:

| Command | Behavior |
| --- | --- |
| RESERVE | Checks risk/cash/contract/book and reserves an entry; no immediate fill |
| OBSERVE | Processes a later exact-contract book; may fill, mark or exit |
| GAP | Cancels reservations and leaves an open position unresolved pending later evidence |

Each command supplies an account ID, unique request ID, expected revision and
timezone-aware observation time. Repeating identical content returns its original
committed result. Reusing an ID with different content or submitting an old revision
fails. State and command records commit together; transition failures roll back.
The returned revision from a retried historical command can be older than the latest
account state; call `read` before preparing a new command.

Observation time must advance. An interval over 15 seconds automatically invokes
the gap path: the first returned book cannot invent a missed fill. A subsequent
qualified book can resolve an exit. Missing prices stay null, insufficient displayed
exit quantity leaves EXIT_PENDING, and stop gaps can exceed planned loss.

Summaries expose WAIT/HOLD/EXIT_PENDING with `scope=RECORDED_OBSERVATION` and `as_of`.
These describe the stored synthetic observation, not a current recommendation.
Reading an old account does not refresh its mark or infer an exit. Live orders and
market qualification are always false.

An account permits entries only on its original IST session date; loss limits never
silently reset. Later observations can resolve its existing position. This prototype
allows at most 256 commands per account and 8 KiB of serialized command input. It
retains original results for duplicate-request handling. Reads and identical retries
remain available at capacity. There is no archive/compaction or account-wide disk
quota yet; do not connect it to continuous capture.

## Verification and review

All 497 backend unittest tests passed, including 11 new ledger cases covering restart,
later fills, costed target/stop exits, insufficient capacity, missing bids, automatic
monitoring gaps, duplicate requests, concurrent revision races, atomic rollback,
invalid clocks, synthetic-only admission and session boundaries. Existing simulation
and API tests passed with optional keyword stop/target parameters added to
`request_entry`. Frontend files were unchanged, so UI checks were not repeated.

Review tightened database opening to avoid accidental file creation, labelled summary
states as recorded observations, bounded command storage, and added automatic gap
detection. Test databases were temporary. No persistent user account was created.
Full test log: [backend-tests.txt](../audit/ledger-20261108/backend-tests.txt).

## Next integration

Add an explicitly synthetic practice-account interface and an export/replay verifier
before exposing this to users. Keep it separate from the existing deployed server
paper account. Market adaptation still requires independently qualified contract
identity/rules, exchange book timing, dated cost assumptions, durable account controls
and validation. The shared live index decision capability remains DATA_BLOCKED.

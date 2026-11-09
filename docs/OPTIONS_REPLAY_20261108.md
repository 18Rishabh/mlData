# Synthetic account export and replay

Local implementation; not deployed or connected to the practice UI.

The [ledger](../backend/app/services/options_ledger.py) exports a consistent read-only
snapshot of its account, assumptions, ordered commands and final result. Commands
include input fingerprints and intermediate-result hashes. The
[verifier](../backend/app/services/options_replay.py) reconstructs the account in a
temporary database using the recorded engine version and compares every result.
It never writes to or advances the original account.

Verification requires contiguous revisions, unique command IDs, supported schema,
engine and ledger versions, explicit synthetic classification, exact field sets,
matching inputs/intermediate results and an identical final account. Missing,
reordered or inconsistent records fail. Limits are 256 commands and a 4 MiB export;
the command-line reader also rejects duplicate JSON keys and oversized input before
parsing. Existing export files cannot be overwritten.

## Command-line use

From the repository root in PowerShell, with an existing **synthetic** account database:

```powershell
$env:PYTHONPATH='backend'
backend/.venv/Scripts/python.exe -B -m app.services.options_ledger_cli export --database '<synthetic-database-path>' --account '<account-id>' --output '<new-export-path>.json'
backend/.venv/Scripts/python.exe -B -m app.services.options_ledger_cli verify '<export-path>.json'
```

Replace placeholders with actual paths and an existing synthetic account ID. These
commands do not create an account, start monitoring or access a broker. Export first
verifies the journal and then writes a new file. Errors emit a bounded generic
message without dumping database content. The verifier's summary is a recorded
observation with an `as_of` time; HOLD is not current trade advice.

## What verification establishes

It proves reproducibility under this engine for the supplied inputs. It does **not**
authenticate where inputs came from, establish exchange fills, independently validate
the simulator's financial assumptions or establish a profitable strategy. A person
who controls the entire export can regenerate a self-consistent synthetic history.
There is no signature or trusted external anchor.

The source account's configuration is immutable through the current ledger API.
Export reads configuration from the final state; future editable configuration needs
versioned configuration events before replay can support it. Unsupported future
versions are rejected instead of silently applying current rules.

## Verification

Nine regression tests cover completed and empty accounts, unresolved gaps, original
database preservation, altered cash/config/version/hash, removed/reordered/duplicate
commands, changed input with a recomputed fingerprint, malformed/oversized exports,
duplicate JSON keys, missing source files and output overwrite refusal.

Full suite evidence: [backend-tests.txt](../audit/replay-20261108/backend-tests.txt).
Frontend and cloud files were not changed. Next: an explicitly synthetic practice
interface that creates/loads accounts and presents this export/replay result, with
separate controls and wording from live-market recommendations.

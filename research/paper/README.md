# Offline paper research

The separate [equity decision replay](../../docs/EQUITY_DECISION_REPLAY_20261105.md)
audits exported Stocks & paper journals and compares doubled fee/slippage inputs:
`backend/.venv/Scripts/python.exe -B research/paper/equity_replay.py equity-paper-recording.json equity-paper-replay.json`.
It uses the existing backend environment, makes no network requests and refuses
existing output files. This schema is not imported by the older report viewer.
It replays derived recorded decisions, not independently recomputed raw history.

An additional [Indian index outcome study](../../docs/INDEX_STUDY.md) now measures
5/15/30-minute index-point outcomes for NIFTY, BANKNIFTY and SENSEX using supplied
dated sessions and completed one-minute bars. Its reports open in the same Paper
Trading viewer, separately from option/account replay results. It includes an
offline saved-Dhan-chart importer; automatic historical collection is not added.

Index Desk places no orders. This directory is separate from the deployed app.
The ledger and strategy run offline. Only the opt-in recording CLI has a read-only
market-data transport; it never loads .env, renews tokens or calls order endpoints.
The dashboard Paper Trading page imports reports in browser memory without upload.

## Run and inspect

From repository root:

```powershell
backend/.venv/Scripts/python.exe -B -m unittest discover -s research/paper -v
backend/.venv/Scripts/python.exe -B research/paper/strategy_replay.py research/paper/strategy.synthetic.json
backend/.venv/Scripts/python.exe -B research/paper/run_experiment.py research/paper/replay.synthetic.json
```

Save stdout as UTF-8 JSON to open in More > Paper Trading. The checked-in
strategy.synthetic.report.json and replay.synthetic.report.json demonstrate the
viewer. All fixture prices, capital, lots, costs and limits are fabricated test
inputs, NOT performance evidence or recommended trading settings.

## Recorded data and dated metadata

Capture the public Dhan detailed master without credentials:

```powershell
backend/.venv/Scripts/python.exe -B research/paper/recording.py master .verification/paper-recordings.sqlite3
backend/.venv/Scripts/python.exe -B research/paper/recording.py audit .verification/paper-recordings.sqlite3
```

The archive stores original CSV bytes, SHA-256 and actual UTC download completion
time. It cannot establish historical validity before that capture. On 22 September
2026 at 13:33:24 UTC a 35,315,702-byte public master was captured locally; no live
quote packets have been recorded by this new collector yet. The archive is ignored
by Git. No production archive or environment was changed.

master_snapshot.resolve_archived(database, master_id, **criteria) opens the archive
read-only, verifies the content hash, and uses its stored capture time. Criteria
include exact exchange, security ID, underlying, expiry, strike, side, valid_until,
event_at and explicit tick_divisor. resolve(path, ...) also supports saved CSVs.
Duplicates, backdated coverage and mismatches fail closed. Source tick units must be
verified; do not infer a divisor from price magnitude or synthetic examples. Hashes
establish local integrity, not independently signed exchange provenance.

The opt-in bounded feed command is:

```text
python research/paper/recording.py feed ARCHIVE --master-id SAVED_ID --instruments subscriptions.json --seconds 60
```

subscriptions.json is an array of exact {"ExchangeSegment":"NSE_FNO",
"SecurityId":"..."} records matching the current saved master (BSE_FNO also
supported). Supply existing DHAN_ACCESS_TOKEN and DHAN_CLIENT_ID in the process
environment using the existing secret-management workflow, never command arguments.
Do not create a local renewal owner. Recorder duration is limited to 900 seconds,
50 contracts, 100,000 packets / 64 MiB per run. It has no scheduler or reconnect loop;
failures stop safely, with sanitized diagnostics. Running capture repeatedly needs
an explicit retention/storage plan. The transport has not been live-validated.

Critical timestamp distinction: Dhan Full packets document last-trade time and
bid/ask depth, but no separate book timestamp. The collector preserves last_trade_at,
received_at, raw packet and master reference; source_at stays null and
strict_replay_ready stays false. It does NOT relabel receipt/last-trade time as a
fresh book timestamp. Zero/missing depth is not usable fill evidence. Float32 values
are preserved without silently guessing tick normalization.

Official protocol references:
- https://dhanhq.co/docs/v2/live-market-feed/
- https://dhanhq.co/docs/v2/instruments/
- https://dhanhq.co/docs/v2/annexure/

The existing production minute-chain archive also lacks source_at (600 sampled rows
across three indices, prior audit). archive_audit.py opens a local copy read-only.
Neither archive currently supplies strict recorded-data strategy results. A feed
with documented book timing, complete recordings and verified dated contract/tick
metadata remains necessary. Market-bar availability times also must be recorded.

The read-only audit now checks hashes, timestamp ordering and raw/parsed packet
agreement, and lists replay blockers separately from archive integrity. See
[recorded replay validation](../../docs/RECORDED_REPLAY_VALIDATION.md) for source
findings, current evidence and the collection requirements before real replay.

## Deterministic opening-range experiment v1

strategy_replay.py uses supplied NIFTY 1-minute bars and timestamped option books.
Records must be ordered by receipt/availability time. All bars must be complete,
start at the supplied session open, remain contiguous, and arrive within the explicit
freshness bound. Missing/duplicate bars reject the experiment rather than fill gaps.

- First 15 completed bars define the range.
- Two consecutive closes above/below it trigger one CE/PE entry attempt per day.
- Among dated contracts available at signal time, choose nearest expiry strictly
  after the session date; closest strike to the signal close; lower strike on ties.
- Use explicit lots; at most one long position; no averaging or short selling.
- Exit after a completed close back inside the range, at/after 15:15 IST, or after a
  daily loss halt is observed at a subsequent completed bar.
- Limit is fixed from a fresh book already available at the signal plus/minus
  explicit adverse slippage. Only a later source quote after latency can fill it.
- Intent gets one eligible snapshot evaluation; unfilled remainder cancels.
  Pending quotes time out after 10 seconds. No future book sets a past limit.
- Missing entry books skip that day's attempt. Missing exit books leave the position
  open and visible; no assumed end-of-day liquidation. Partial exits can retry on
  later qualifying bars. No intrabar stop guarantee is implied.

Input consists of experiment settings, dated contracts (including strike) and
records of kind BAR or QUOTE; strategy.synthetic.json is the schema example.
For RECORDED experiments, every BAR must include an explicit available_at time
separate from its market end_at. QUOTE records continue to use received_at for
transport availability and must separately provide a documented BOOK source_at.
Every RECORDED contract must also include metadata.sha256 for the dated master,
metadata.tick_unit_verified=true, and a positive metadata.tick_divisor. The
resolver does not infer source units from price magnitude or synthetic values.
QUOTE must state source_time_kind=BOOK. This declaration is validated structurally,
not independently authenticated. Dhan LAST_TRADE_ONLY packets are rejected.
Supply real archived metadata and availability evidence before using RECORDED mode.
No strategy parameter optimization or capital recommendation is performed.

## Ledger, fills and daily accounting

Replay requires explicit capital, maximum entry spend, daily loss limit and dated
session windows. The calendar and cost model are supplied, not exchange-verified.
Metadata covers submission and evaluation; identity, lot and tick-grid checks apply.
Only fresh matching two-sided books can simulate fills. Buy uses ask plus slippage;
sell uses bid minus slippage; displayed size limits whole-lot fills. Queue position
and guaranteed execution are not modeled. Fees are per-unit approximations, not an
Indian brokerage/tax calculation.

SQLite transactions persist immutable event identities, cash, position, allocated
entry costs, realized P&L, pause and daily halt state. Conflicting retries fail.
Consumed contract/source timestamps cannot provide liquidity twice. State retains
bounded history in JSON; this is not a production execution ledger. journal.py is
an independent intention-only journal: RECORDED_ONLY never means a fill.

Accounting version 2 uses session baseline equity:
- Flat account: baseline is previous session's settlement if available, otherwise
  cash before the first event of the new session.
- Carried position: baseline requires the preceding supplied session's settlement.
  A fresh closing bid mark less assumed exit costs must exist near session close.
- settle(at=session_close,max_age_ms=...) checkpoints that equity. run_experiment
  accepts SETTLE events. Backdated, stale and wrong-time settlements fail.
- Daily P&L = current liquidation-value equity minus baseline. Overnight gaps count
  in the new day's result; lifetime unrealized profit is reported separately.
- Missing baseline means unavailable daily P&L and no new entries that session.
  Valid exits remain allowed. Breaches latch until the next dated session, even if
  equity recovers. No forced liquidation or hard per-trade loss cap is promised.

Old ledger configurations are rejected; start a new experiment database rather than
silently migrate old risk state. The opening-range strategy is intraday and does
not automatically settle overnight positions. Explicit-event replay supports those
checkpoints. Replay and report group partial exits by originating position. An
unfinished position is excluded from closed-trade metrics, but its cash and realized
partial exits remain in account state. Closed-trade drawdown excludes intratrade
losses; absent/stale valuations are unavailable, never zero.

## UI verification and remaining work

Local viewer renders daily baseline/equity/P&L, its evaluation timestamp, open-position
warnings, readable trade cards and expandable explanations. Mobile layout uses one
trade card per row with wrapping identifiers and 44px summary/file controls. Imports
are capped at 2 MiB; malformed JSON, unreadable files and invalid accounting fields
are rejected; racing file reads cannot replace a newer selection.

Automated import and render checks are covered. Headless Chrome browser checks now
pass at 1366x900, 390x844 and 320x740: imports, errors, details, overflow, chart
hover and emulated touch-and-hold. See docs/LOCAL_BROWSER_QA.md. Physical-device
and live-market testing remain separate.
No real-market replay profitability has been established. No new changes from this
work have been deployed; existing cloud alerts and renewal ownership are untouched.

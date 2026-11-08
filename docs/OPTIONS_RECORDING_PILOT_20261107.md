# Controlled options recording and quality report

The CE/PE lab now has a recorded-data quality report and a bounded cloud recording pilot. It does not provide market paper entries, buying probabilities or order execution.

## Active pilot

The configured regular-session dates are **9, 11, 12, 13 and 16 November 2026**, using the existing annual NSE calendar. Normalized NIFTY snapshots and exact-contract REST samples are admitted only from **09:15 inclusive to 15:30 exclusive IST**. Holidays, unsupported special sessions, unknown calendar years and after-hours collection are blocked. Later calendar amendments and emergency closures remain unverified.

Capture ends after **16 November** without extending itself. The storage quota is **1536 MiB (1.5 GiB)**. New snapshot/quote offers pause at 90% usage to preserve a reserve; in-flight/queued transactions remain subject to the hard quota. Evidence is not silently pruned. Neither five configured sessions nor the storage budget guarantees five complete sessions of data.

The existing dashboard refreshes trigger collection. NIFTY chain snapshots have a 60-second minimum gap; exact quote attempts have a shared 15-second minimum across NIFTY, BANKNIFTY and SENSEX, one request in flight and the existing shared broker pacer. These are minimum intervals, not guaranteed continuous coverage. Each index's exact-contract cohort is independently frozen per session date. SENSEX requests use BSE_FNO; NIFTY and BANKNIFTY use NSE_FNO. Full-chain snapshots remain NIFTY-only. Per-index exact-quote support is deployed, but real exchange-specific quote observations still require regular-session verification. Metadata is fetched at startup for readiness and refreshed when stale during regular sessions, with five-minute checks. Public metadata refresh also stops after the pilot date.

Activation on Saturday 7 November verified a fresh public catalog containing 4,410 NIFTY option/future records. The recorder correctly showed **Outside regular session**, with zero market chain snapshots and quote batches. Startup/catalog events are operational records, not market evidence. No future market session has been qualified by this setup check.

After the multi-index release, the refreshed production catalog reported 4,410 NIFTY, 2,499 BANKNIFTY and 4,355 SENSEX contracts, with exact-quote sampling support on each. At the Sunday 8 November premarket postflight all cohort dates were **Not sampled** and qualification remained DATA_BLOCKED. No regular-session quote request/result or market qualification is claimed.

A subsequent read-only production quality check on 8 November returned
**AWAITING_REGULAR_SESSION**, with zero quote batches and zero chain snapshots.
The annual calendar marks 8 November `SPECIAL_SESSION_UNSUPPORTED`, so no
special-session collection was attempted. The next configured eligible pilot day
is Monday 9 November, 09:15-15:30 IST; 10 November is a scheduled holiday.

## How to use the report

Open **CE/PE lab → Recorded data quality**. Choose a date in the previous 30 days, or leave the date blank for today. Use **Refresh quality report** after new samples arrive; **Export quality report** saves the displayed JSON. Reports are cached for 30 seconds and show their generation time. An unsuccessful request clears the displayed report and disables export until a successful refresh.

Read the report in this order:

1. **State:** Awaiting regular session/data means there is no usable sampling evidence for that date yet. Collecting unqualified means observations exist, not that a strategy is ready. Data issues or Partial audit require investigation.
2. **Quote batches and minutes with samples:** these describe observed samples. They do not prove complete coverage, including before the first or after the last sample.
3. **Missing quotes, trade clocks, displayed books and unknown OI/volume:** unknown values remain unknown. A numeric zero in OI/volume is retained as an observed zero. Missing book time is not replaced with trade time.
4. **Gap events and recorder starts:** these show locally recorded interruptions/process boundaries. They are not a complete exchange packet-loss count or crash-recovery guarantee.
5. **Storage:** near-quota collection pauses require review. Existing evidence is preserved.

Exports include per-contract observed gaps, receipt clocks, index-clock problems, malformed/future evidence counts and the audit watermark. Recorded issue flags are supplemented with independent trade-clock checks. The audit is bounded to 20,000 events, 256 MiB of payload and an eight-second scan budget; a reached bound is explicitly marked **Partial audit**. Short paged SQLite reads release read locks between pages so reports do not hold one session-long read transaction against the writer. They are served through a bounded shared cache.

All states retain **paper-entry qualification pending** and **probability unavailable**. Verified book timestamps, tick-price units, historical lot validity, realistic fills, costs and independent strategy validation remain separate requirements.

## Evidence linkage and integrity

Each new quote batch and original daily cohort now includes its selection context: index source time/spot, chain receipt/source time, selected expiry and selection processing time. An absent chain source time remains null. Earlier records without this context are not backfilled with later information. Existing exact-contract/restart/identity checks remain in force.

Concurrent chain and quote transactions finalize event counters under the same writer lock after commit. The concurrency regression verifies that one pending failure group produces one durable gap event and that stored event counts agree with finalized counters. A separate regression ensures that dashboard failures outside the pilot/session window do not create recording gaps. Source failures from admitted quote requests retain their original admission time when applying this gate. Existing historical records are preserved; gap events are dated when committed and may summarize earlier buffered failures.

## Operations and release checks

The pilot uses an additive root-owned `40-options-recording.conf` service drop-in. It configures only the two capture flags, the dated stop, quota and separate evidence database path. It does not edit the cloud renewal environment, Telegram secret overlays or their drop-ins. Preserve this file and all persistent databases during future deployments; old deployment scripts asserting that capture is disabled are no longer applicable.

The quality feature passed local browser checks at 1366/390/320 pixels, including date selection, export, failure recovery and 22px text without overflow. The final full backend suite passed **473 tests**, including concurrent-writer and after-hours source-failure regressions. Real production checks verified the active pilot/quality UI with no browser mutations, unrelated API polling or runtime errors. Service, bots, Dhan renewal ownership and existing data were preserved. Physical Telegram behavior and market-hours sampling were not exercised by these weekend checks.

Next: inspect the first regular-session quality export, resolve source-clock/coverage problems, measure storage growth, then acquire and validate independent exact-contract historical data. Recorded samples alone do not establish a profitable strategy or calibrated probability.

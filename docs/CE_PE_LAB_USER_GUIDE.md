# CE/PE lab: practical user guide with worked examples

Version checked: 7 November 2026, against the implemented simulation and recording/quality code.

[Open the CE/PE lab](https://index-desk-oracle.tailacb64c.ts.net/?view=ce-pe)

This guide helps you practise the controls, understand the numbers and evaluate collected data. All worked trade examples below are **fabricated application exercises**. Prices, fills, lot size and charges in those examples are not today's market observations or suggested trading settings.

## Contents

- [1. What is available](#1-what-is-available)
- [2. Your first ten minutes](#2-your-first-ten-minutes)
- [3. Understand the controls](#3-understand-the-controls)
- [4. Read the result correctly](#4-read-the-result-correctly)
- [5. Worked scenario exercises](#5-worked-scenario-exercises)
- [6. Experiments with risk and costs](#6-experiments-with-risk-and-costs)
- [7. Use the chart and journal](#7-use-the-chart-and-journal)
- [8. Understand real-data recording](#8-understand-real-data-recording)
- [9. Read the data-quality report](#9-read-the-data-quality-report)
- [10. A practical session-review routine](#10-a-practical-session-review-routine)
- [11. Exports and your learning notebook](#11-exports-and-your-learning-notebook)
- [12. Troubleshooting](#12-troubleshooting)
- [13. Readiness checklist and glossary](#13-readiness-checklist-and-glossary)

## 1. What is available

The page contains three areas with different purposes:

| Area | What you can do | What the result means |
|---|---|---|
| Simulated scenarios | Choose CE/PE, change assumptions, run an exercise and inspect Summary/Chart/Journal | Tests how the application behaves on a fixed fabricated path |
| Market evidence recorder | Inspect configured recording, catalog freshness, stored-event counts and cohort date | Shows whether the server can collect the required observations |
| Recorded data quality | Select a date, refresh the audit and export it | Describes recorded samples, missing values and data problems |

Available features include premium-based sizing, illustrative fees/slippage, whole-lot checks, later-observation entry assumptions, stop-gap losses, missing marks, a cooldown example, chart zoom/observation selection, text-size controls and JSON exports.

Currently unavailable in this lab:

- A live recommendation to buy a particular CE or PE.
- A validated setup score or calibrated probability of winning.
- A persistent account that paper-trades real market options.
- Broker order placement.
- A live footprint chart, verified executed order flow or an editable strategy builder.
- Automatic Telegram delivery of simulation results.

The **Stock paper account** link opens a separate feature. Running an options exercise does not start that account. The **Index charts** and **Market option chain** links also open separate views; their prices are not substituted into the fabricated exercise.

### CE and PE in this lab

CE selects the fabricated long-call contract; PE selects the fabricated long-put contract. The demonstration uses a premium path rather than predicting direction from indicators.

The Target reached example deliberately has the same premium path for both sides. Equal CE/PE results therefore demonstrate consistent accounting, not equal real-world profitability or a directional edge. The special “Index rises, CE premium falls” exercise is available for CE only.

## 2. Your first ten minutes

1. Open the lab from the link above or the **CE/PE lab** shortcut on the dashboard. The private address requires the approved network access on your device.
2. Leave the default assumptions unchanged for your first exercise.
3. Set **Option side → CE · long call**.
4. Set **Situation → Target reached**.
5. Open **2. Review costs and session guardrails** and read the assumptions.
6. Tick the acknowledgement about fabricated prices, lot size, fills and costs.
7. Click **Run simulated scenario**.
8. Read **Summary** first. Then open **Chart** and **Journal**.
9. Export the demo report if you want to keep the result.
10. Change Situation to **Gap through premium stop** and repeat.

Changing the side, scenario or assumptions clears the previous result and acknowledgement. Tick the acknowledgement again before the next run. This prevents a displayed result from appearing to belong to newly edited inputs.

Expected first comparison with defaults:

| Exercise | Final state | Closed net P&L |
|---|---|---:|
| CE: Target reached | CLOSED | +₹848.10 |
| CE: Gap through premium stop | CLOSED | −₹799.00 |

Both paths initially pass the same risk checks. The second loses more than the planned stop risk because the next observed bid is below the stop.

Every run starts an independent demonstration. Repeating a winning exercise is not collecting new strategy evidence, and losses/limits do not carry across separate button clicks.

## 3. Understand the controls

### Main assumptions

| UI field | Default | How to use it |
|---|---:|---|
| Virtual capital | ₹100,000 | Starting funds for this single exercise |
| Planned loss limit | ₹600 | Maximum budget used to size the intended stop loss, including illustrative costs |
| Daily loss limit | ₹1,000 | Loss-budget constraint within the exercise's account state |
| Maximum premium debit | 20% | Limits premium committed at entry relative to starting capital |

The planned-loss limit must be no greater than the daily loss limit, and the daily limit must fit within virtual capital. For example, ₹1,200 planned risk with a ₹1,000 daily limit is rejected as an inconsistent configuration.

### Expanded assumptions

| UI field | Default | Meaning |
|---|---:|---|
| Illustrative fee per side | 10 basis points | 0.10% of entry notional and separately of exit notional |
| Additional flat fee per order | ₹20 | Added to each assumed entry and exit |
| Slippage per side | 5 basis points | 0.05% adverse adjustment before tick rounding |
| Maximum entry spread | 3% | Rejects a spread above the configured threshold |
| Maximum entries per session | 3 | Entry-count gate within a simulation state |
| Cooldown after loss | 300 seconds | Five-minute re-entry block within the exercise |

These charges are simplified inputs, not a current broker tariff or complete tax schedule. The scenario set does not exercise every possible entry-count or multi-trade sequence; setting an entry cap of three does not generate three trades.

Within a simulation state, realized losses consume the daily allowance; profits do not refill previously consumed losses. Across separate Run clicks, the exercise resets. The daily limit is therefore an exercise constraint, not a persistent account-wide limit applied to your activity across the page.

The controls do not let you type an actual strike, choose a real expiry, edit the stop/target or upload a strategy. The built-in entry/stop/target path is fixed by the exercise. Use **A− / A+** to adjust text from 14px to 22px.

## 4. Read the result correctly

### State labels

| State | Interpretation |
|---|---|
| ENTRY BLOCKED | Initial checks rejected the exercise's entry; no position opened |
| UNFILLED | The original plan was eligible, but no accepted entry fill is present |
| OPEN / UNRESOLVED | A virtual position remains open without a final resolved exit |
| EXIT PENDING | Exit intent exists but usable exit evidence is missing |
| CLOSED | The exercise has an assumed exit and a realized result |

The top state summarizes the account. The journal can still contain blocked later actions. In the cooldown exercise, **CLOSED** is correct for the first trade, while a later re-entry attempt is **BLOCKED** in the journal.

### Amounts and ratios

| Result | Read it as |
|---|---|
| Premium entry/stop/target | Rupees per option unit, not index points or total contract cost |
| Reserved lots / units | Whole fabricated lots and the corresponding quantity |
| Premium debit + entry fee | Money committed at entry, not the same as intended stop loss |
| Planned stop risk | Estimate under the assumed stop-side fill and costs; not a guaranteed maximum loss |
| Planned reward / net R:R | Estimated reward after illustrative costs, compared with planned loss |
| Closed net P&L | Realized P&L from assumed completed trades after both sides' costs |
| Net marked change | Marked equity minus starting capital; can be unavailable |
| Virtual cash | Cash remaining; excludes the value of a still-open option |
| Losses consumed | Recorded realized losses used by the exercise's loss-budget gate |

A displayed R:R of **1:1.694** means approximately ₹1.694 intended reward per ₹1 intended loss under those assumptions. It is not a probability, quality score or promise that either price will fill.

Open-position equity is marked at the observed synthetic bid and excludes future exit fees. Missing marks make total marked equity unavailable. A closed P&L of zero while a position remains open does not mean the position has no risk or no unrealized loss.

### Demo identity and rounding

The fixed exercise clock begins **12 January 2026 at 09:50 IST**. The normal fabricated expiry is 13 January; the expiry-day exercise changes it to 12 January. The contract is in the `SYNTH-NIFTY` namespace with **25 units per fabricated lot**, and a fabricated tick of ₹0.05. These are exercise constants, not current exchange specifications.

Known display limitation: some paths can show a one-paise difference between cash-derived Net marked change and separately rounded Closed net P&L. For example, the CE-premium-falls exercise displays −₹674.12 marked change and −₹674.13 closed P&L. Keep the report's individual fields rather than silently changing one to force agreement. This is a rounding limitation, not another fee or a trading signal.

## 5. Worked scenario exercises

For each exercise, restore the defaults shown in Section 3 unless a change is specified. Choose the named Situation, acknowledge the assumptions and run. If you changed several settings earlier, reloading the page restores the server defaults; export any result you want to retain first.

### Example 1 — CE target reached: understand the full lifecycle

**Select:** CE → Target reached.

Expected plan:

| Field | Default result |
|---|---:|
| Quantity | 1 fabricated lot / 25 units |
| Adjusted entry | ₹120.10 per unit |
| Stop reference | ₹102.00 per unit |
| Target reference | ₹156.00 per unit |
| Premium debit including entry fee | ₹3,025.50 |
| Planned loss | ₹500.55 |
| Planned reward | ₹848.10 |
| Net R:R | 1:1.694 |

The Journal should show:

| Demo time, IST | Event | What happened |
|---|---|---|
| 09:50:00 | RESERVED | A decision reserved an entry; no immediate fill |
| 09:50:03 | ENTRY | A later qualified synthetic ask supported the assumed entry |
| 09:50:08 | MARK | Bid ₹132 updated the virtual valuation |
| 09:50:13 | EXIT | Target policy closed at an adjusted ₹155.90 |

Final closed profit is **₹848.10** and cash/equity is **₹100,848.10**. The observed final bid is ₹157, but the target policy caps the assumed exit at the ₹156 reference before adverse slippage/tick rounding. It does not award the most favorable observed price.

**Check your understanding:** why is debit ₹3,025.50 while planned loss is only ₹500.55? Debit is the amount paid to open; planned loss assumes recovering some premium at an exit. That recovery is uncertain.

### Example 2 — PE target reached: separate side from premium accounting

**Select:** PE → Target reached.

With unchanged defaults, expect the same one-lot sizing and **+₹848.10** closed P&L. The synthetic contract ID changes to the PE contract. There is no independent index forecast or historical PE performance behind this path.

**Lesson:** the selector changes which fabricated long option is being accounted for. It does not rank CE against PE.

### Example 3 — Gap through premium stop: planned risk can be exceeded

**Select:** CE or PE → Gap through premium stop.

Initial planned loss is **₹500.55**. The next relevant observed bid falls to ₹90, below the ₹102 stop reference. The assumed adverse exit is ₹89.95, producing **−₹799.00** closed P&L and **₹99,201.00** ending cash/equity.

The realized loss exceeds the plan by **₹298.45**. Inspect the final observation and STOP exit in the journal. The application does not insert an unseen ₹102 fill between observations.

**Lesson:** planned risk is an estimate under the specified execution assumptions, not a guaranteed loss ceiling.

### Example 4 — Index rises, CE premium falls: premium risk is separate

**Select:** CE → Index rises, CE premium falls.

The fabricated final bid is ₹95; the assumed exit is ₹94.95. Closed net P&L is **−₹674.13**. The scenario is described as an index-rise/CE-fall illustration, but it does not run a Greeks model or demonstrate a measured IV contribution. There is no underlying index path or IV series to inspect in this premium chart.

**Lesson:** use this to understand why a favorable directional story alone is insufficient. Do not treat the scenario as an IV forecast. See the one-paise display limitation in Section 4.

### Example 5 — Wide spread blocks entry

**Select:** Wide spread blocks entry.

The fabricated decision has bid ₹119 and ask ₹140. The lab uses the midpoint spread formula:

`spread % = (ask − bid) / ((ask + bid) / 2) × 100`

This is approximately **16.22%**, above the default 3% threshold. Expect **ENTRY BLOCKED**, a spread reason and no entry/exit trade. Starting capital remains unchanged.

**Lesson:** a chosen scenario can be rejected before position sizing, even when cash is available.

### Example 6 — Stale book blocks entry

**Select:** Stale book blocks entry.

The synthetic source book is 40 seconds old. The simulation requires both source/receipt clocks to be within five seconds and not in the future. Expect **ENTRY BLOCKED** with a timestamp reason.

**Lesson:** a visible quote is not necessarily usable now. This five-second simulation rule is different from the real recorder's admission rules; synthetic book timestamps do not establish that real REST books have equivalent source clocks.

### Example 7 — Bid disappears after entry

**Select:** Bid disappears after entry.

The first entry opens normally. At demo time **10:11:40**, bid is missing after the scheduled time-exit point. Expect:

- **EXIT PENDING**.
- Marked equity and Net marked change: **Unavailable**.
- Closed net P&L: **₹0**, because nothing has closed.
- Virtual cash: **₹96,974.50**, with an unresolved option still held.
- A DATA_BLOCKED journal event and no invented exit price.

**Lesson:** cash alone is not account equity. Missing bid does not mean the option is worth zero, and zero realized P&L does not mean the open position is safe. A new run starts a new exercise; it does not supply a later quote to resolve the previous one.

### Example 8 — One lot exceeds risk budget

**Select:** One lot exceeds risk budget.

The exercise preloads **₹999 of consumed losses** against the default ₹1,000 daily budget, leaving only **₹1**. Expect **ENTRY BLOCKED** with **NO SIZE** because one whole lot cannot fit the remaining budget.

**Lesson:** the visible ₹600 per-trade limit does not override a smaller remaining daily allowance. This is intentionally seeded state, not evidence that your earlier button clicks lost ₹999.

### Example 9 — Restart and monitoring gap

**Select:** Restart and monitoring gap.

The demonstration serializes/restores its state, records a gap at **09:51:40**, makes the mark unavailable and waits for another qualified observation. At **09:51:43**, it exits with reason **MONITORING_GAP** at an adjusted ₹114.90.

Closed net P&L is **−₹175.88**; cash-derived marked change is **−₹175.87** because of the documented rounding limitation. The chart breaks across the gap.

**Lesson:** the engine does not reconstruct an execution during an unobserved interval. This is a deterministic restore exercise, not a test where your browser restart actually resumes an options account.

### Example 10 — Expiry-day contract blocked

**Select:** Expiry-day contract blocked.

Expect **ENTRY BLOCKED** with the expiry-day/expired-contract reason. The fabricated contract expires on the fabricated decision date.

**Lesson:** this is an implemented demonstration gate. It does not mean that the current real market is on expiry day, and it is not a live expiry calendar tool.

### Example 11 — Loss cooldown blocks re-entry

**Select:** Loss cooldown blocks re-entry.

The first trade loses **₹799.00** at **09:50:13**. With the default five-minute cooldown, re-entry remains blocked until **09:55:13**. A new attempt at **09:50:20** is blocked; inspect **Journal → Loss cooldown active**.

The account's headline remains **CLOSED** because the first trade is closed. Clicking Run again starts a fresh exercise and therefore does not continue this cooldown across runs.

**Lesson:** use the journal to distinguish a completed trade from a later rejected action.

## 6. Experiments with risk and costs

Use **Target reached** and change one assumption at a time. Re-acknowledge after each edit. These are controlled application experiments, not recommended risk settings.

### Example 12 — Reduce planned loss limit to ₹200

Keep the other defaults. Expect **NO SIZE / ENTRY BLOCKED**: the smallest whole fabricated lot requires approximately ₹500.55 of planned loss under the original costs. The lab does not buy a fractional lot to satisfy ₹200.

### Example 13 — Increase planned loss to ₹1,200 and daily limit to ₹2,000

Change both together so the configuration remains valid. Expect:

| Field | Result |
|---|---:|
| Lots / units | 2 / 50 |
| Premium debit plus entry fee | ₹6,031.00 |
| Planned loss | ₹961.10 |
| Planned reward | ₹1,736.20 |
| Net R:R | 1:1.806 |
| Closed target P&L | +₹1,736.20 |

The R:R changes partly because fixed per-order costs are distributed over more units. It does not mean the underlying setup became more accurate.

### Example 14 — Reduce capital to ₹10,000

Leave maximum debit at 20%. That permits approximately ₹2,000 premium commitment, below the default one-lot debit. Expect **NO SIZE**, despite having enough cash to pay some premium and a ₹600 planned-risk input.

**Lesson:** cash affordability, debit cap and stop-risk affordability are separate constraints.

### Example 15 — Reduce maximum premium debit to 2%

Keep capital at ₹100,000. The same ₹2,000 debit cap again prevents the roughly ₹3,025.50 entry. Expect **NO SIZE**.

### Example 16 — Increase the flat fee from ₹20 to ₹50

Leave all other defaults. The one-lot target remains eligible, but:

| Field | Flat fee ₹20 | Flat fee ₹50 |
|---|---:|---:|
| Planned loss | ₹500.55 | ₹560.55 |
| Planned reward | ₹848.10 | ₹788.10 |
| Net R:R | 1:1.694 | 1:1.406 |
| Closed target P&L | +₹848.10 | +₹788.10 |

The two ₹30 fee increases reduce round-trip profit by ₹60. If you set the flat fee to ₹100 instead, the smallest lot no longer fits the default ₹600 planned-risk limit, so the entry is blocked.

### Example 17 — Tighten maximum spread to 0.5%

The normal fabricated bid/ask is ₹119/₹120, a midpoint spread of approximately **0.837%**. With a 0.5% maximum, even Target reached is **ENTRY BLOCKED**. The label describes the fabricated path; it does not override your admission settings.

### Example 18 — Increase slippage to 100 basis points

This is 1% per side. With other defaults, expect adjusted entry **₹121.20**, planned loss **₹551.80**, planned reward/closed target P&L **₹783.11**, and R:R **1:1.419**. Compare the export with the baseline.

### Example 19 — Enter inconsistent limits

Set planned loss to ₹1,200 while leaving daily loss at ₹1,000. Expect a validation error: **Risk must fit the daily limit and virtual capital.** No new result should appear. Correct the inputs, acknowledge again and rerun.

## 7. Use the chart and journal

### Chart walkthrough

1. Run Target reached and choose **Chart**.
2. Identify the bid and ask from the legend. Both are option-premium observations in rupees per unit.
3. Read the separate entry/stop/target references. A reference line is a policy level, not a guaranteed fill.
4. Choose **Zoom in** to show the last two observations, then **All observations** to restore the full sequence.
5. Use **Inspect observation** to select a timestamp and read its bid, ask and marked equity.
6. Repeat with Bid disappears or Restart and monitoring gap. Unavailable values and long monitoring gaps break the line.

The chart is not a live candlestick feed, does not calculate underlying support/resistance and does not contain RSI/OI/volume/IV panes. The current selector inspects observations; it does not let you replay or place a trade on a historical candle. A large time jump is part of a scenario and need not be a browser problem.

### Journal dictionary

| Event | Meaning |
|---|---|
| RESERVED | Entry plan accepted provisionally; later qualified evidence still required |
| ENTRY | An assumed synthetic entry filled under the exercise policy |
| MARK | Position valuation updated; not a new fill |
| BLOCKED | An attempted action failed a gate |
| UNFILLED | A pending plan could not become an accepted entry |
| DATA_BLOCKED | Required current observation is missing or unqualified |
| GAP | Monitoring continuity was interrupted |
| EXIT_PENDING | Exit intent exists but displayed bid capacity is insufficient |
| EXIT | Assumed synthetic close, including reason and realized P&L |

An EXIT PENDING account can also arise from a missing book after the time exit, with DATA_BLOCKED as the most recent journal event. The account headline and event names are related but not interchangeable.

## 8. Understand real-data recording

Scroll to **Market evidence recorder**. Running a simulation never inserts its generated prices into this recorder.

| Field | Meaning |
|---|---|
| RUNNING | Recorder infrastructure is running; check Recording session separately |
| Recording session | REGULAR SESSION, OUTSIDE REGULAR SESSION, PILOT COMPLETE or DISABLED |
| Pilot ends after | Configured stop date, not a claim that validation finishes then |
| Saved events | All durable event kinds, including startup/catalog records; not a quote count |
| Detected capture failures | Process-local capture failures; not exchange packet loss |
| Exact-contract catalog | Whether observed public identities can currently be matched |
| Catalog observed | Metadata observation time, not a historical effective-date guarantee |
| Nearest catalog future | Catalog identity; it alone does not establish fresh futures quotes |
| Exact-contract quote samples | Saved quote batches in the current process; resets after restart |
| Frozen research cohort | Date of the retained daily research contract set |
| Verified depth/book time/lot history | These remain unavailable/unverified |

The initial daily cohort contains CE/PE at ATM and one adjacent strike each side, plus the nearest catalog future. The cohort is saved before quote acquisition. Later ATM movement adds the current neighbourhood while retaining the original identities, subject to the 14-ID batch bound and strict metadata checks. It is a research sample set, not a portfolio or live entry recommendation.

The pilot configured on 7 November covers regular sessions **9, 11, 12, 13 and 16 November 2026**, 09:15 inclusive–15:30 exclusive IST. It excludes listed holidays and unsupported special sessions. Calendar amendments and source outages can still prevent recording. Capture stops after 16 November; it does not automatically extend.

Snapshots use a 60-second minimum interval; exact-quote attempts use a 15-second minimum. Existing server refreshes trigger them. This does not guarantee every minute/15-second interval will be observed, and opening the lab does not force a broker refresh or enable/extend recording.

### Two useful recorder examples

**Example 20 — RUNNING on Saturday, zero quote samples.** This is expected when Recording session says OUTSIDE REGULAR SESSION. Startup/catalog events can raise Saved events while market quote counts remain zero.

**Example 21 — Fresh catalog, but no quote batches.** Fresh catalog means identities were observed recently. Quotes may still be blocked by missing index source time, stale inputs, identity mismatch, broker problems or storage limits. Read capture errors and the quality report; do not infer quote freshness from catalog freshness.

Catalog freshness can expire outside market hours because regular refreshes are restricted. A stale weekend catalog is not itself proof the server failed. The next eligible refresh must restore metadata before quote admission.

### Storage

The configured quota is **1536 MiB = 1.5 GiB**, approximately 1.61 decimal GB. New recording offers pause at 90% usage as a reserve; hard transaction limits still apply. Existing evidence is not silently deleted.

**Example 22 — Measure growth.** Suppose a future session begins with a 40 MiB database and ends at 180 MiB. Growth was **140 MiB** for that session. This is an illustrative calculation, not measured pilot usage. Compare several sessions before extrapolating; chain sizes, cadence and contract coverage vary. Used percentage is rounded, so 0.00% can still represent a small non-empty database.

More physical free disk does not automatically raise the application quota. The quota is server configuration and the application's current validation ceiling is 2048 MiB. Values above that require a code/configuration change as well as sufficient disk.

## 9. Read the data-quality report

1. Find **Recorded data quality** below the recorder.
2. Leave Report date blank for today, or select a date within the previous 30 days. Future dates are rejected.
3. Click **Refresh quality report** after new observations arrive. The server can reuse a result for 30 seconds; read the generation timestamp.
4. Inspect state, counts, storage and **Why this is not trading qualification**.
5. Export the report before drawing comparisons or reporting a problem.

### Quality states

| State | Interpretation and next action |
|---|---|
| AWAITING REGULAR SESSION | No admitted quote samples yet on a closed/unsupported date; review on an eligible session |
| AWAITING DATA | No admitted quote samples on the selected regular-session date; inspect recorder/source status |
| COLLECTING UNQUALIFIED | Samples exist without the report's counted issue flags; validation remains pending |
| DATA ISSUES | Inspect missing/stale/invalid observations and saved gaps before analysis |
| PARTIAL AUDIT | Processing bounds were reached; exported counts cover only the scanned part |

Book timestamps, historical metadata and execution quality remain unverified even under COLLECTING UNQUALIFIED. “No counted issues” is not a qualification pass.

### Quality metrics

| Metric | How to interpret it |
|---|---|
| Quote batches | Successfully stored batch events; one batch can contain several contracts |
| Minutes with quote samples | Distinct minute buckets with observed batches; not full-session completeness |
| Missing quotes | Requested contract rows absent from a response |
| Stale / future trade clocks | Last-trade clock outside the permitted observation relationship |
| Missing trade clocks | Source last-trade time could not be established |
| Invalid displayed books | Locked/crossed or out-of-order displayed depth |
| Missing two-sided books | Required displayed bid/ask prices absent in the projection |
| Unknown OI / volume | Fields unavailable; these are not replaced by zeros |
| Chain snapshots without source time | Chain exchange freshness cannot be established from those snapshots |
| Recorded gap events | Locally persisted failure summaries, potentially written after the failures occurred |
| Recorder starts | Persisted startup boundaries; not necessarily a crash count |
| Storage used / quota | Recorder file use against its configured allowance |

Some additional fields, including index-clock issues and per-contract gaps, are in the JSON export rather than separate visible UI rows. Quote-level problems can overlap: a missing quote can also have missing clock and OI fields, so adding issue columns does not give a unique number of bad quotes.

The audit has limits of 20,000 events, 256 MiB of payload and an eight-second scan budget. If reached, the report says Partial audit. A server-side error clears the displayed report and disables export; an old successful report should not remain presented as a new one.

### Worked quality interpretations

**Example 23 — 40 batches and zero missing quotes.** It establishes that those stored batches had their requested rows. It does not prove an entire session was covered, that every book was executable or that every trade clock was fresh. Read the other metrics and the first/last sample times in the export.

**Example 24 — Unknown OI / volume = 3 / 5.** Three quote observations have unavailable OI and five have unavailable volume. Some can be the same observations. Do not replace them with zero or conclude there was no activity.

**Example 25 — Last trade is old, receipt is recent.** A request can return now even when the last reported trade occurred much earlier. Receipt freshness and last-trade freshness are different. Neither clock establishes when the displayed order book was last updated.

**Example 26 — 60 sample minutes in a 375-minute regular session.** This is 60 observed minute buckets, not proof that all the other periods were observed or that each observed minute had complete data. Do not label that dataset a complete session.

**Example 27 — Storage reaches 90%.** New recording offers pause. Save the quality report and have the quota/archive plan reviewed. Do not delete the database to make the warning disappear; it contains the evidence needed for the review.

**Example 28 — Three recorder starts.** The service recorded three startup boundaries. Releases can cause these starts. They do not automatically mean three crashes, and they cannot prove all data before a restart was saved.

These quality examples are explanatory hypothetical reports, not claims about the actual pilot's collected data.

## 10. A practical session-review routine

### Before a configured regular session

Check the date, pilot end, Recording session, current error messages and storage. An early check before 09:15 can correctly show OUTSIDE REGULAR SESSION. A catalog identity check is separate from source-clock and quote admission.

### After recording has had time to receive fresh inputs

Refresh quality and check whether quote batches have actually appeared. If they have not, investigate the displayed block reason instead of assuming the enabled flag means collection succeeded. Save one export with the observed time and status.

### During the session

Review counts and gaps periodically without interpreting raw OI/depth as entry recommendations. Do not repeatedly adjust risk controls to make a synthetic run green; preserve the baseline and change one assumption at a time.

### After the session

Export the report again and compare sampling span, missingness, per-contract gaps, startup boundaries and file size. Record known interruptions. Wait at least the 30-second report cache period if checking for the final update. A partial scan or unknown clock must remain an explicit limitation in later research.

Once enough real observations exist, the next engineering step is to resolve clock/coverage/storage problems and validate independent exact-contract history. A five-session recording pilot cannot by itself establish a profitable strategy or calibrated probability.

## 11. Exports and your learning notebook

There are two different downloads:

| Button | Content | Appropriate use |
|---|---|---|
| Export demo report | SYNTHETIC_TEST, scenario, side, assumptions, plan, state, observations, journal and run identifier | Reproduce a controlled exercise and compare accounting/gates |
| Export quality report | Date, generated time, sampled-data audit, counts, storage, per-contract summaries and limits | Review collected evidence and report source/coverage problems |

The quality export is a summary, not a full raw market-data download. Simulation exports do not become persistent paper trades or recorder events.

The same scenario/side/assumptions/version can produce the same deterministic run identifier. Repeating that run does not create an independent observation. Keep your exported reports before changing inputs or reloading; the page is not a persistent simulation-history account.

Suggested notebook:

| Date | Side / situation | Changed assumption | Expected gate or result | Observed result | Lesson / question | Export filename |
|---|---|---|---|---|---|---|
| Your date | CE / Target reached | None | One lot, +₹848.10 closed P&L | Fill in | Difference between debit and stop risk | Fill in |
| Your date | CE / Target reached | Planned loss ₹200 | NO SIZE | Fill in | Whole-lot risk floor | Fill in |
| Your date | CE / Bid disappears | None | EXIT PENDING, unknown equity | Fill in | Cash is not total equity | Fill in |

For a bug report, include the side, exact Situation, all modified assumptions, state/event observed and the appropriate export. Include the quality date/generated time for recorder questions. Credentials and bot tokens are not needed.

## 12. Troubleshooting

| What you see | What to check |
|---|---|
| Run button disabled | Configuration loaded, acknowledgement checked, no request already running |
| Result vanished after editing | Expected reset; acknowledge and run the new inputs |
| PE has no CE-premium-falls scenario | Expected CE-only exercise |
| Target reached is blocked | Your assumptions can override entry eligibility; read the reason |
| Validation error | Planned risk ≤ daily limit ≤ capital; finite values; entry count/cooldown whole numbers |
| Net marked change unavailable | Inspect open position/book/gap; do not replace unknown valuation with zero |
| Final R:R differs from simple price ratio | Fees, slippage, whole lots and tick rounding are included |
| Stop/target are not editable | Built-in scenario policy; no strategy builder is available |
| Graph has few points or a broken line | Synthetic observations and intentional gaps; use the inspector |
| More Saved events but no quote batches | Startup/catalog records can increase event counts |
| Quote count resets after restart | Recorder panel count is process-local; inspect the date-based quality report |
| Frozen cohort unavailable | No qualifying daily selection has been saved yet; inspect source/metadata gates |
| Catalog fresh, but verified book time unavailable | Expected distinction; public metadata does not validate book clocks |
| Catalog stale on a closed day | Refresh is restricted; admission requires fresh metadata at the next eligible session |
| Refresh shows the same quality numbers | Check generation time and 30-second cache; no new samples may exist |
| Quality export disabled | Current report has not loaded or failed; recover with a successful refresh |
| Pilot complete | Configured date ended; extending it requires server configuration review |
| No Telegram message after running | Simulation sends no messages and does not start a bot/account |
| Account seems reset on a new run | Each simulation is intentionally independent |
| One-paise closed/marked difference | Known separate-rounding limitation described in Section 4 |

## 13. Readiness checklist and glossary

### You can use the current lab effectively when you can explain

- Why the target example's ₹3,025.50 entry debit is different from its ₹500.55 planned loss.
- Why the stop-gap loss is ₹799 even though the initial plan passed a ₹600 risk limit.
- Why an absent bid makes equity unavailable while closed P&L may still be zero.
- Why a blocked later re-entry can coexist with a CLOSED headline.
- Why identical CE/PE synthetic results do not compare real strategies.
- Why a fresh catalog, RUNNING recorder or zero counted issues does not establish paper-entry readiness.
- Why a missing source clock or partial audit cannot be repaired by assuming complete data.
- Which export supports a simulation question and which supports a recording-quality question.

### Glossary

| Term | Meaning here |
|---|---|
| Premium | Price of one option unit in the exercise |
| Lot | A fixed quantity of units; fabricated as 25 in this demo |
| Bid / ask | Displayed buy-side / sell-side prices used by the exercise's valuation/fill policy |
| Spread | Difference between ask and bid, measured against the midpoint for the entry gate |
| Basis point | 0.01 percentage point; 10 basis points = 0.10% |
| Slippage | Assumed adverse price adjustment |
| Mark | Current valuation observation; not an execution |
| R:R | Planned reward relative to planned loss |
| Cohort | Retained daily set of exact research contract identities |
| OI | Reported open interest; no buyer/writer identity is inferred by this lab |
| Receipt time | When a response was received |
| Trade source time | Time associated with the last reported trade |
| Book source time | Time associated with displayed depth; unverified in the REST recorder |
| GiB / MiB | Binary storage units; 1 GiB = 1024 MiB |
| Qualification | Evidence-based acceptance of a later capability; currently pending for market options paper/probabilities |

Related implementation references: [simulation foundation](OPTIONS_LAB_FOUNDATION_20261107.md), [contract catalog](OPTIONS_CONTRACT_CATALOG_20261107.md), [exact quote sampling](EXACT_OPTION_QUOTES_20261107.md), [recording pilot and audit](OPTIONS_RECORDING_PILOT_20261107.md), and [research roadmap](CE_PE_DECISION_WORKSPACE_PLAN_20261107.md).

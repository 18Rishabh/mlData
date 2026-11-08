# Historical stock-data audit

Status: deployed to Oracle as `stock-audit-20261105T035746Z`. This increment follows the [stock lab release](STOCK_LAB_RELEASE_20261105.md). No paper session was started and no order execution was added.

## Using the audit

Open Stocks & paper, then Test historical evidence. Fetch a historical dataset or open a saved raw-bar JSON dataset. The server validates and audits the dataset before displaying it as loaded. Four cards distinguish complete 72-bar pilot windows, missing/partial windows, scheduled holidays and holiday/data conflicts. Expand Review dates and next steps to inspect dates, choose all dates, see the first missing candle and review omitted internal weekdays. Save data-quality audit exports the evidence separately. Each new historical study also recomputes and embeds its audit in the exported report.

Changing dates/symbol clears the dataset and audit. Importing/fetching clears old results and acceptance. Inputs are disabled during requests to prevent mismatched assumptions. If the audit fails, the dataset is not accepted for a new study. This frontend requires the matching backend audit route.

## What is verified

The server contains a reviewed transcription of the NSE cash-market annual 2026 schedule from [NSE/CMTR/71775, dated December 12, 2025](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf). Its version, official source, review date and deterministic manifest fingerprint are exported. This is an annual baseline, not an exchange-amendment service. Subsequent changes, emergency closures, historical CAS membership and special-session hours are not independently verified. Other years are explicitly uncovered; the announced November 8 Muhurat session is not treated as a normal pilot day.

Each declared date is compared with the 72 unique five-minute timestamps from 09:15 through 15:10 IST. Tail candles are counted separately and cannot fill missing pilot slots. A holiday with candles is a conflict requiring investigation. A missing date outside the holiday list remains a missing-data investigation, not a newly inferred holiday. Omitted internal weekday candidates are shown without adding them to the model.

The original declared sessions and chronological holdout remain unchanged. A holiday annotation never silently excludes a session or turns missing returns into zero. This deliberately avoids improving reported performance by changing the sample after inspection. Calendar/data conflicts remain visible research blockers; audit coverage alone does not authenticate prices.

The bounded same-origin `POST /api/v1/equities/audit` accepts the same validated raw dataset as the study. It performs no network or broker operation, shares the study's admission flag and enforces the 4 MiB input limit. Uploaded source, identity and audit fields cannot establish verification. Historical symbol/security-ID/ISIN continuity and corporate-action/adjustment coverage remain UNVERIFIED even if an uploaded file claims otherwise. The frozen study specification now includes the audit-method fingerprint; the dataset and calendar fingerprints remain separately inspectable.

## Captured-data check

Re-audited the previously captured TCS sample offline; no new broker request. For the 20 declared weekday candidates from October 8 through November 4, 2026: 18 full pilot windows, one scheduled holiday (October 20, Dussehra), one missing-data date (November 4), zero partial windows or holiday/candle conflicts. The missing November 4 history remains unresolved; annual-calendar membership does not establish actual trading or the cause of source absence. Full-period returns stay unavailable. This sample has already been inspected and is not an untouched holdout.

## Remaining qualification

Review dated exchange amendments and any subsequent holiday-date changes, then obtain corporate-action coverage and dated identity mapping. A separately specified sample-selection policy would be needed before calendar exclusions could change a future study. Reserve genuinely unseen sessions before further tuning, compare fixed baselines, and collect the planned real market-hours paper evidence. Current work does not qualify live execution.

## Validation status

Local checks passed: 393 backend tests, 66 frontend unit tests, 137 server-render cases and production build. Final isolated Chrome checks passed at 1366, 390 and 320 pixels: download/import audit, holiday versus missing data, all-date filtering, audit export, old-result clearing, historical study and the existing paper/replay workflow. Zero runtime errors, external requests or horizontal overflow. Browser helpers closed with exit 0. The initial browser failure exposed an ambiguous accessible name on the date filter; an explicit label fixed it. Desktop study and phone audit screenshots were inspected. The deployment is recorded below.

Final build: `index-Bk7Ree10.js` and `index-UAqRt4-A.css`; existing bundle-size advisory remains. The six-file release package contains three backend files, HTML and two referenced assets. Fresh live source/account preflight passed before publication.


## Deployment

User explicitly requested deployment. Published to [Index Desk / Stocks & paper](https://index-desk-oracle.tailacb64c.ts.net/?view=stocks) in `/opt/index-desk/releases/stock-audit-20261105T035746Z`. The prior release remains available for rollback; old immutable assets were retained.

Preflight matched the previous reviewed stock-lab backend and frontend source manifest and confirmed no paper account. Only the two changed backend files, the new audit service, HTML and its two referenced assets were published. The backend was briefly restarted before publishing HTML. Import, health and six-file source/served hash checks passed. Environment bytes, ownership, mode and inode were unchanged; existing database inodes and service definition were preserved. No environment or persistent-volume replacement occurred. Cloud owns renewal; enabled/owner remain true, persistence pending false, failure kind null. News/context workers remain running, paper worker available, no account configured, zero operations dates and live order execution false.

Live isolated Chrome passed at 1366, 390 and 320 pixels using the previously captured real TCS dataset. Verified the 18 complete / 1 missing / 1 scheduled-holiday / 0 conflict counts, all-20-date and two-issue filters, audit download, recomputed study evidence, unchanged final holdout date, unavailable full-period return, single open workspace and no horizontal overflow. Loaded the exact released JavaScript. Zero uncaught errors or unexpected mutations; only stateless audit/backtest POSTs were allowed, all paper controls blocked. No new broker historical download was needed. Production phone screenshot inspected. Browser exited 0 and cleanup completed.

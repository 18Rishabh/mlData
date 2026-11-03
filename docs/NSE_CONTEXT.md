# Option-strike explanations and NSE daily context

## Current scope - supersedes the prototype described below

User subsequently required automatic ingestion only. Public participant OI,
sector CSV, FII/DII cash and allIndices requests also timed out from the cloud
server on 24 September 2026. None passed the ingestion requirement.

Removed the NSE report page, navigation, CSV import workflow, backend endpoint
and service from application source. Prototype files are preserved only under
.verification/nse-prototype-excluded for reference, not deployment. The remaining
strike guide uses existing automatically fetched Dhan/broker option data.
No NSE streaming, participant dashboard or sector heatmap is being shipped.
The following sections record the superseded prototype, not current app features.

Implemented locally on 24 September 2026. Not deployed. Existing broader-market
assessment work remains intact and also pending deployment.

## Plan and review

Review the existing Options page and official NSE sources; distinguish contract
positions, trading volume and cash rupees. Add strike explanations and dated
reports, then test parsers, failure behavior, browser imports and mobile layouts.
Preserve live broker feeds, freshness gates, renewal ownership and alert rules.

Sources reviewed:
- https://www.nseindia.com/all-reports-derivatives lists participant-wise OI and
  participant-wise trading-volume reports.
- https://www.nseindia.com/reports/fii-dii provides cash-market FII/FPI/DII activity.
- https://www.nseindia.com/static/market-data/real-time-data-subscription describes
  exchange real-time feeds and authorized vendors. Daily CSVs are not streaming.

Public HTTPS probes from this environment to current/historical NSE archive files
and the cash endpoint timed out. No successful authentic report fetch or current
NSE format compatibility has been verified in this session. No cookies, access
control bypass, subscriptions or broker credentials used. No market figures from
these probes were invented. Synthetic fixtures test mechanics only.

## UI

Options -> "What is happening at this strike?": choose any returned strike.
Calls/puts show premium and OI changes against previous-day baselines, moneyness,
and conventional price/OI pattern names explicitly labelled heuristics. Missing
or stale data withholds interpretation. The chain cannot identify participant
categories at a strike; OI alone cannot prove writing or who initiated a trade.

Desktop "NSE reports" / mobile More -> NSE reports:
- Four participant groups, six instrument classes, long/short/net counts in
  contracts. OI is end-of-day outstanding positions; volume is daily activity.
- Optional older OI CSV gives changes versus that exact report date, never assumed
  consecutive-session changes or proven fresh buying/shorting.
- FII/FPI and DII cash bought/sold/net values in Rs crore, kept separate from
  derivatives counts. This is cash activity reported by NSE; the endpoint does
  not encode venue scope, so it is not presented as an NSE-only cash total.
- Sector heatmap of supported index returns, dated and equal-sized, with signed
  numbers and rose/fell labels. Partial coverage is explicit. Not constituent
  breadth, market-cap weights or live streaming.

Each report retains its content date and source status. Uploaded CSV authenticity
is unverified. Files stay in page memory only. New dates reset reports/comparisons;
failed imports remove the affected report. Obsolete async imports are discarded.
Report data does not feed live signal scores or Telegram alerts.

## Download and parsing boundaries

GET /api/v1/nse-reports?report_date=YYYY-MM-DD fetches fixed NSE hosts/paths only:
`content/nsccl/fao_participant_oi_DDMMYYYY.csv`, `fao_participant_vol_DDMMYYYY.csv`,
`content/indices/ind_close_all_DDMMYYYY.csv` and `/api/fiidiiTradeReact`.
The cash endpoint is latest-only: a response whose date differs from the selected
date is withheld, not relabelled. Default selection is the previous weekday,
not a verified previous trading session. Holidays and publication times are not
invented. Today/future dates are withheld to avoid treating incomplete reports as
completed history. Historical imports are allowed with explicit dates.

Downloads are user-view-triggered, cached 15 minutes including failures, max 8
date keys, no redirects, max 1 MB per response, 8-second HTTP timeouts and 12-second
overall timeout per report. No background polling. Raw reports are parsed by the
viewer; downloaded means transport success, not validated report contents.

CSV parser supports quoting/escaped quotes, at most 1000 rows/64 columns/1 MB.
Rejects HTML, missing dates, invalid/future/current dates, unknown/duplicate groups,
missing/nonfinite/negative/fractional contract counts, mismatched supplied totals,
duplicate sectors and mixed report dates. Zero remains valid. Cash net is checked
against buy minus sell; missing inputs never become zero. Exact column matching
fails closed if NSE changes formats. Imports never execute formulas or HTML.

Real NSE streaming is NOT connected. The existing option chain remains broker
data. No claim that the new download adapter works live until an authentic dated
report is successfully received and parsed.

## Local validation

133 backend tests, 44 frontend helper tests, 50 SSR render cases and production
build pass. Chrome checks pass at 1366/390/320 widths for report dates, missing
volume, previous-OI comparison, invalid import clearing, upload provenance,
heatmap, all-strike selection and price/OI pattern explanations. No overflow or
runtime errors. Mobile screenshots inspected; data is intercepted synthetic data.
Artifacts: .verification/browser/nse-context-results.json, nse-sectors-*.png and
strike-guide-*.png. Build output in TEMP: index-72NDHWqk.js / index-DtQ1GEHd.css.
Vite main-chunk advisory remains (523kB, 165kB gzip); build succeeds.

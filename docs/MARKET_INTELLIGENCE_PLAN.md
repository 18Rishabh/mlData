# Indian market intelligence: research and implementation plan

Research date: 20 September 2026. Status: proposal only; no application changes or deployment in this research session. Prices and product entitlements are observations, not purchase recommendations or guarantees.

## Recommendation

Extend Market Pulse into an India-first event and company research workspace. Combine exchange disclosures, economic calendars, company investor-relations documents, existing publisher headlines and Dhan market observations. Use Screener for imported fundamental snapshots; evaluate Trendlyne's official connector as an optional paid research source. No single website covers all these needs reliably.

Working assumptions: free sources first; begin with the union of NIFTY 50, BANKNIFTY and SENSEX constituents plus a small personal watchlist. Expand to all eligible stock derivatives after measuring coverage and resource use. This is analysis support, with no order execution.

## What the project currently has

Source inspection: `backend/app/services/news.py`, `dhan_provider.py`, API/models and current session handoff.

- Pulse has six RSS sources: ET stocks, commodities, economy and politics, plus BBC business/world. Fetching is on demand with a 120-second cache; it is not an always-running news recorder.
- Current high-watch labels indicate keyword relevance. Directional heuristics are narrowly based on explicit oil-price direction; they are not measured impact or calibrated probabilities.
- There is no stock entity mapping, earnings calendar, consensus database or structured fundamental history.
- The market provider is currently built around three indices. Stock analysis requires an instrument registry and provider/UI changes, not just another headline filter.
- Prior handoff records Pulse as deployed and tested. Deployment was not rechecked during this research session.

## Source comparison

| Source | Best use | Integration route and limitation | Decision |
| --- | --- | --- | --- |
| [NSE RSS catalogue](https://www.nseindia.com/static/rss-feed) | Announcements, board meetings, financial results, corporate actions | Official published feeds; catalogue warns of delivery delays. Feed endpoints, permitted usage and cloud reliability still need validation. | First company-event source to trial. |
| [BSE data portal](https://marketdata.bseindia.com/) | Official corporate datasets | Subscription/API products with onboarding and agreements; exact cadence and entitlements need confirmation. | Coverage fallback or paid upgrade, not assumed free real-time API. |
| [Company investor relations: Infosys example](https://www.infosys.com/investors/reports-filings/quarterly-results/2025-2026/q3.html) | Results, presentations, management calls, transcripts | Original documents and separately scheduled calls; formats vary by issuer. | Evidence behind extracted earnings facts. |
| [Screener exports](https://support.screener.in/article/28-export-screen-results) | Screening and long-term financial comparisons | Official support says no API. Premium CSV exports include exchange codes and industry. | User-authorized CSV import; never pretend it is live news. |
| [Screener filings](https://www.screener.in/filings/) | Convenient research navigation | Results, announcements and call discovery on its website. Public visibility does not establish automated extraction rights. | Deep links alongside company pages. |
| [Trendlyne MCP plans](https://trendlyne.com/subscription/mcp/plans/) | Structured financials and company documents | Official connector; Pro ₹299/month, 2,000 monthly calls; Max ₹499/month, 10,000. Both list EOD prices. Forecaster and F&O excluded; individual use only. | Promising optional research upgrade. Validate authentication, storage/display rights and unattended server use first. |
| [Tijori](https://www.tijorifinance.com/dashboard/) | Business exposure, revenue mix and operating context | Useful research website; an official general-purpose integration API was not verified. | Reference links/manual research initially. |
| [Forex Factory](https://www.forexfactory.com/calendar) | Global macro events affecting Indian markets | Calendar and weekly ICS/CSV/JSON/XML exports. Do not assume export fields match live website fields or that recurring redistribution is permitted. | Useful supplementary calendar; insufficient for Indian company events. |
| [Investing.com calendar widget](https://ca.investing.com/webmaster-tools/economiccalendar) | Fast embedded economic calendar | Official customizable widget subject to its terms; an embed is not a raw-data API for our scoring. | Optional display shortcut. |
| [TradingView calendar widget](https://www.tradingview.com/widget-docs/widgets/calendars/economic-calendar/) | Another embedded calendar option | Official widget, not evidence of API access or data-storage rights. | Alternative to Investing, not an additional duplicate panel. |
| [Trading Economics calendar API](https://docs.tradingeconomics.com/economic_calendar/streaming/) | Structured economic releases and streaming | Paid API; verify India coverage, consensus entitlements, request limits and licensing against a sample. | Upgrade if reliable actual-versus-forecast data becomes essential. |
| [RBI RSS](https://www.rbi.org.in/Scripts/rss.aspx) | Indian monetary policy, regulation and official releases | Published RSS categories; scheduled MPC events and release notifications are separate concerns. | Core Indian macro source. |
| [MoSPI release calendar](https://mospi.gov.in/release-calendar) | CPI, GDP, IIP schedules | Current fiscal-year calendar and revisions must be checked; no assumption of a public streaming API. | Core Indian scheduled events. |
| [Federal Reserve calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) and [EIA schedule](https://www.eia.gov/petroleum/supply/weekly/schedule.php) | Fed decisions and oil-inventory releases | Primary schedules; account for US daylight saving and holiday changes. | Focused global spillover coverage. |
| [Global Datafeeds announcements API](https://docs.globaldatafeeds.in/subscribecorporateannouncements-2174523m0) | Faster structured corporate event delivery | Documented WebSocket subscription, with BSE examples and attachment/timestamp fields. Price, latency and NSE coverage not verified. | Trial only if public-feed latency proves inadequate. |

NSE also offers an [institutional corporate-data subscription](https://www.nseindia.com/static/market-data/corporate-data-subscription): its EOD announcement service is listed at ₹500,000 annually and delivered after 20:00 IST. This is a different product from public RSS and unsuitable as the starting point for personal intraday monitoring.

Keep the existing ET/BBC headlines as context while prioritising Indian companies, policy and directly relevant global events. Do not add many overlapping feeds merely to increase headline count. No paywall bypass, logged-in scraping or full-article copying is proposed. Access rights and automation permissions remain source-specific implementation gates.

## Using Screener efficiently

1. Build focused screens and export chosen financial columns using the user's own eligible account.
2. Import CSV into Index Desk with source, import time, reporting period and exchange-code mapping.
3. Use snapshots for watchlist selection: growth, profitability, leverage, valuation and cash conversion. Show the date prominently.
4. Join selected companies to fresh exchange disclosures and Dhan observations using a verified security mapping.
5. Link back to Screener and original filings for deeper reading. Refresh snapshots deliberately; do not describe them as continuously updated.

For automated document/financial retrieval, trial Trendlyne rather than inventing a Screener API. A normal Trendlyne website subscription does not automatically include its connector, according to its [subscription FAQ](https://help.trendlyne.com/support/solutions/articles/84000399412-does-my-trendlyne-subscription-include-access-to-the-mcp-server-). Cheap connector plans do not solve analyst-consensus or live-options coverage.

## What the user should see

Keep the compact index strip. Retain the short **Pulse** navigation label, with **Market Intelligence** as the page title. Use four internal views rather than adding more main-navigation buttons:

| View | Compact information |
| --- | --- |
| Today | Relevant catalysts, affected companies/indices, importance, interpretation, source and age |
| Calendar | Today/this week, IST times, results, calls, RBI, inflation, Fed and oil events |
| Stocks | Watchlist; open a company drawer with catalysts, observed move, fundamentals and filings |
| Results | Reporting period, revenue/profit changes, guidance, call status and source documents |

Filters: NIFTY / BANKNIFTY / SENSEX / Watchlist; then earnings, policy, banking, crude, geopolitical and corporate events. Preserve unknown/unmapped stories in a separate review bucket rather than assigning random stock symbols.

Each compact row answers: **What happened? Who is affected? Why might it matter? When was it published? What has price actually done?** Expand only for evidence and detailed metrics. On mobile, keep the headline readable and use horizontally scrollable filter chips; colour must always have a text label.

Example layout only, not a real event:

`ABC Bank | Results tomorrow, time unconfirmed | High event risk | Direction unknown`

`Revenue +12% YoY | Profit +8% YoY | Consensus unavailable | Open filing`

## Impact and colour: avoid a misleading single score

Use three independent labels initially:

- **Importance:** High / Medium / Low, based on disclosed event type, materiality and relevance to the selected instrument. Explain the reason; this is editorial priority, not expected percentage return.
- **Potential direction:** green supportive, red adverse, amber mixed, grey unknown; always identify the stock/sector/index and horizon. Interpretations are hypotheses.
- **Evidence:** official filing / attributed reporting / unconfirmed, with timestamp and source health. Official filing means issuer/exchange provenance, not independent verification of the company's claim.

Upcoming results should usually show event risk and unknown direction. Positive profit growth is not automatically an earnings beat. A beat requires a valid, pre-release consensus for the same metric and accounting basis. YoY/QoQ comparisons must remain separately labelled.

An oil move can affect producers and consumers differently. A rate cut can support credit demand while pressuring bank margins. Therefore do not propagate one headline colour to every index constituent. Separate direct constituent exposure from inferred sector/global effects. Index weights, if used, must have an effective date and suitable source rights.

Defer numeric bullish/bearish confidence and a 0-100 impact score until there is enough point-in-time outcome history to evaluate them. Any later priority score must expose its inputs and must not be described as a probability of profit.

## Three research workflows

### Intraday catalysts

Track fresh announcements, results, guidance, management changes, material orders, financing/dilution, regulatory actions and relevant sector news. Display closed-bar price reaction, gap, cash-market VWAP, same-time relative volume and movement relative to sector/index. Treat the observation as occurring after the event, not proof the headline caused it. Stale prices disable reaction summaries.

### Earnings and stock options

Represent result date, publication time, management call and transcript availability separately. Calls may occur after results; an announced board meeting is not an exact earnings-release timestamp. Include postponed/cancelled events and dates with unknown times.

For non-financial companies compare like-for-like revenue, profit, EPS, margins and guidance. For banks prioritise NII, NIM, asset quality, provisions, deposits and loan growth. Preserve consolidated/standalone basis, quarter, units, currency and revisions; missing values stay unknown.

Options need eligible underlying, actual contract/expiry, lot size, fresh bid/ask, spread, volume, OI and IV. The [Dhan option-chain documentation](https://dhanhq.co/docs/v2/option-chain/) supports underlying-based chains, but entitlement and stock coverage must be tested through the existing adapter with conservative rate limits. Do not monitor every stock's full chain by default.

Show event-volatility context: correct stock direction can still lose money on an option when implied volatility falls after results; the [Options Industry Council explains this earnings effect](https://prd-web.optionseducation.org/news/the-crush-is-real). Also display expiry/settlement context: NSE describes individual-stock options as [physically settled](https://www.nseindia.com/static/products-services/equity-derivatives-individual-securities). Track current F&O eligibility and ban status from authoritative exchange data, not a permanently hardcoded list.

### Longer-term company research

Combine financial history, cash flow versus profit, debt, return on capital, valuation, ownership/pledges, business exposure and management commitments. Maintain a dated thesis with supporting evidence, risks and what changed since the last result. Keep this assessment separate from today's price momentum.

## Implementation sequence

| Phase | Deliverable | Completion gate |
| --- | --- | --- |
| 0. Prove access | Source/permission matrix; small sample across banks, IT and commodity-sensitive firms | Confirm available fields, permitted use, source timestamps, latency and quotas; choose fallback links/imports where ingestion is unavailable |
| 1. India-first event foundation | Security registry, watchlist, official company-event ingestion, background collection, persistent event history and source health | Resolve ISIN/NSE/BSE/Dhan IDs, aliases and dated index membership; deduplicate syndicated news and revised filings without losing evidence |
| 2. Calendar and compact UI | Today/Calendar views, earnings and calls, Indian macro plus selected global releases | Correct IST/DST handling, unknown-time state, rescheduling and source links; no unverified forecast fields |
| 3. Results and company research | Basic earnings scorecards, CSV import, financial history and optional Trendlyne trial | Validate extraction against original documents, accounting basis and missing data; no false consensus beats |
| 4. Market reaction and options | Stock adapter support and small on-demand options shortlist | Fresh closed-bar observations, quota compliance, contract accuracy, eligibility and liquidity checks |
| 5. Evaluation and optional alerts | Event journal, historical outcome analysis and deduplicated watchlist alerts | Point-in-time evaluation, explicit observation horizons, realistic latency; alert preferences and delivery limits |

Recommended first release: phases 0-2, plus a minimal results card where structured source data is reliable. Start with a small stock universe; expand only after measuring coverage. Paid consensus and broad options scanning can wait.

## Engineering and validation details

- Store source publication time, first received time, scheduled time, revisions and observation time separately. Historical analysis must use only information available at that time.
- Core records: security, dated index membership, event, source document, event revision, financial fact, estimate snapshot, market observation and source health. Use stable IDs; title matching alone is insufficient.
- Reuse FastAPI/httpx and SQLite, with bounded collection/concurrency, conditional requests and backoff. Separate fetching from dashboard requests. Avoid continuous expensive document/LLM processing on the small server.
- For PDFs, extracted facts require document/page provenance and validation. Ambiguous tables should remain unparsed rather than inventing values. Filing text is untrusted data, never instructions to the application.
- Respect per-provider retention/display conditions. Do not infer permission from an accessible endpoint. Store only permitted content; retain source links and bounded metadata otherwise.
- Tests should cover duplicate/revised events, stock-name ambiguity, stale sources, date-only events, US DST, cancellations, corrected results, accounting units, negative/zero comparison bases and absent consensus.
- Verify mobile at 360px, keyboard navigation, text alongside colours, partial-provider outages and no misleading zeroes. Regression-check existing indices and cloud-only renewal ownership.
- Any future deployment needs relevant backend/frontend tests, build, source smoke checks, rollback and post-deploy health checks. Preserve cloud environment and persistent volumes.

## Research limits and status

Official product pages/documentation were researched; vendor marketing latency was not independently measured. No paid account trial, feed SLA benchmark or licensing agreement was completed. Public source availability does not guarantee full coverage or production suitability. No subscriptions were purchased, messages sent, credentials changed or app deployment performed.

This session produced research and a plan only. Application tests were not rerun for documentation-only work. The next concrete task is the phase-0 access proof followed by the India-first event foundation.

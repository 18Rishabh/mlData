# Free news implementation - 3 November 2026

Status: implemented and tested locally, then deployed with the
[detailed Telegram update](TELEGRAM_NEWS_UPDATE_20261103.md). The local-only
validation record below predates that deployment; the linked release note has
Oracle checks and preservation evidence. No synthetic Telegram message was sent.
Prior research is retained in the
[first](LIVE_NEWS_RESEARCH_20261103.md) and [second](LIVE_NEWS_RESEARCH_FOLLOWUP_20261103.md) reports.

## Implemented

- Added official NSE company-announcement and circular RSS feeds: 19 configured
  RSS sources. Announcements match issuer names against the existing limited
  tracked-company aliases; this is not all NSE listings or all index constituents.
  Shared brands such as SBI Life, ICICI Lombard and Reliance Power are not mapped
  to SBI, ICICI Bank or Reliance Industries.
- NSE announcement descriptions contain the development; titles contain issuer
  names. Combine those explicitly and parse NSE's local timestamp as IST. Scan
  the bounded announcement feed before matching companies, rather than dropping
  tracked issuers after the first 100 filings. Existing 1.5 MB response limit
  remains. NSE circular midnight dates are treated as date-only, with no precise
  discovery-delay or fresh numeric-score claim.
- Poll target: 30 seconds weekdays 08:30-16:00 IST; 60 seconds otherwise, including
  overnight global news. Shared cache is at most 15 seconds. HTTP validators,
  concurrency limit, baseline suppression, deduplication and delivery expiry
  remain. Polling/processing and publisher delay mean this is not instant news.
- Added concrete global yield/dollar, selected US technology and supply-chain
  catalyst rules. Forecasts/tips and routine scheduled company notices do not
  qualify merely because they mention a tracked company.
- Added attention assessment in dashboard and Telegram formatting. Retained
  observed closed-bar reaction measurements and no-causality qualification.

## Feed validation

Read-only local public-network probes at 18:05-18:13 UTC on 3 November:

| Candidate | Observation | Decision |
| --- | --- | --- |
| NSE announcements | HTTP200; roughly 2,350 items, including current 3 November filings | Added, issuer-filtered |
| NSE circulars | HTTP200; 20 entries with midnight dates | Added as date-only |
| PIB press releases | First timeout; subsequent HTTP200 redirect yielded zero items and a different language/region | Not added; no coverage claim |
| Income Tax directory | HTTP403 | Not relied on |
| Income Tax RSS | HTTP200, 10 entries; newest 26 December 2025 | Not added as fresh coverage |

The new parser fetched all 19 configured RSS endpoints successfully in a local
2.62-second check. Source coverage distinguished empty, quiet, recent and date-only
states. Successful transport is not evidence of completeness. These observations
are local and after-hours, not Oracle or market-session latency measurements.

Repeat without API keys, broker activity or notifications:

```powershell
cd backend
.\.venv\Scripts\python.exe -B -m scripts.check_news_sources
```

## Optional Marketaux Free

The adapter is disabled when `MARKETAUX_API_KEY` is empty. It uses one fixed
financial-news endpoint, broad macro keywords, English, and three articles per
response. It deliberately does not require a detected Indian equity entity for
every story, which would exclude many global catalysts. It does not scrape article
bodies. Publisher identity and original links remain available in the returned
rows. No actual key or live authenticated provider response was available/tested.

Configure a free key privately through normal environment management; never paste
it into chat, commit it, or replace broker settings. [Configuration example](../.env.example)
contains placeholder fields only. `NEWS_PROVIDER_DB_PATH` defaults to
`backend/data/news_provider.sqlite3` and must remain writable and persistent for
an enabled adapter. Configuration is passed through the app lifespan; direct
`NewsService()` public-feed checks leave the keyed provider disabled.

Controls: at most 90 attempts per UTC day and one per 1,000 seconds (about 16.7 min),
including restart and cross-midnight protection. This remains below 100 attempts
per 24h even if provider reset timing differs. SQLite reserves the attempt before
HTTP, and failures/timeouts count. No response retry or pagination. An unavailable
quota store prevents network calls. Cached results from failed fetches are stale.
Keys and token-bearing request URLs never enter source-status payloads or alerts;
the new key field is omitted from Settings representation. The reader never visits
provider-supplied article URLs. Optional API failures do not disable RSS.

This limit applies to this installation/store, not requests made elsewhere using
the same key. The free quota and three-article cap mean this is supplemental
coverage, not the fastest or complete pipeline. No subscription or paid fallback
was added. Confirm applicable personal-use/display terms before enabling it in a
different or public product.

## Attention assessment

`news-attention-v1` is an explicit heuristic, not a calibrated forecast:

- Category base points, an action/notice increment, original-source increment and
  age deduction are listed as score factors. 80+ critical, 60+ high, 40+ watch.
- Source confidence describes provenance. Direction confidence is separate.
- Fresh eligible headlines can have a 0-100 score. Stale, older-than-one-hour,
  future, date-only, undated or unsupported headlines have no numeric score.
- Index direction remains mixed/unclear except existing unambiguous English crude
  context for NIFTY/SENSEX; BANKNIFTY remains mixed. No invented earnings-surprise,
  novelty, expected-return, probability, CE/PE or automatic execution signal.
- Stored catalyst assessments are labelled as assessed when the alert was
  prepared; they are not current forecasts. Feed failure suppresses current UI
  scoring. Initial messages do not wait for a model or a broker reaction query.

Relevance version is `news-impact-v4`. First fetch for each newly enabled source
still establishes a baseline, suppressing historical sends. Existing archives and
ambiguous delivery outcomes are not replayed. No database migration is required
for assessment fields stored in existing JSON payloads; the optional budget table
is additive and separate.

## Verification

- 294 backend tests passed, including 20 new news tests for timestamps, issuer
 identity, scoring/freshness, quota/restart/midnight, malformed responses,
 secret-free metadata and optional-provider integration with mocked HTTP.
- 79 frontend SSR render cases passed, including scored, date-only, unavailable
 and historical attention states.
- Production Vite build passed. Existing chunk-size warning remains.
- Static news-card preview in the integrated browser:390px and1366px widths,
 no horizontal overflow; assessment expansion works. This is component preview
 validation, not a full live-app or phone-delivery test.
- Read-only public19-feed fetch passed locally. No Marketaux live key test,
 Oracle validation/deployment, real Telegram send or daytime latency benchmark.

Generated preview/probe files stay under ignored `.verification`; built frontend
assets are generated outputs. Review source changes before committing and rebuild
for the intended release. No commit was made.

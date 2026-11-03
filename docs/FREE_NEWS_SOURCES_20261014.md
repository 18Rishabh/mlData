# Free news coverage - 14 October 2026 IST

User constraint: no paid APIs, subscriptions or paid trials. Private personal
headline reader; link to original articles, without copying paywalled full text.

## Verified and enabled

Added four publisher feeds to the existing 13. Each returned HTTP 200 and dated
RSS items both locally and from Oracle before deployment:

| Source | Feed | Purpose |
| --- | --- | --- |
| Mint Markets | https://www.livemint.com/rss/markets | Indian market developments |
| Mint Companies | https://www.livemint.com/rss/companies | Company developments, subject to impact filter |
| Mint News | https://www.livemint.com/rss/news | Policy and macro coverage; filter unrelated headlines |
| NDTV Profit | https://feeds.feedburner.com/ndtvprofit-latest | Business news; filter unrelated sports/general stories |

Official directories: https://www.livemint.com/rss and
https://www.ndtv.com/rss?site=classic. Mint specifies personal noncommercial
headline reading. These are public RSS endpoints, not low-latency licensed wires.

Existing coverage: Moneycontrol Hindi markets/economy, CNBC TV18 English
markets/economy, ET markets/commodities/economy/politics, RBI releases/notices,
SEBI releases, BBC business/world. CNBC English is not CNBC Awaaz TV transcription.

## Researched but not enabled

| Candidate | Observed limitation |
| --- | --- |
| Bloomberg Markets public RSS | Current RSS locally; Oracle HTTP error. Not dependable for this deployment. No paid Bloomberg API connected. |
| Moneycontrol English MCtopnews / marketreports | Returned old 2017 / 2024 items despite HTTP 200. Current Hindi feeds retained. |
| Financial Express /market/feed/ and /feed/ | HTML or HTTP 410 with no usable items in checks. |
| Business Standard | Tested English endpoints were not usable RSS; Hindi markets feed returned old 2025 items. |
| PIB official release RSS | Valid RSS but zero items at test time; no coverage claim. |
| CNBC Awaaz | No verified dedicated current Hindi feed. Hindi-hosted guessed endpoint returned the English CNBC feed, so not added as separate coverage. |

Endpoint observations are point-in-time, not claims that publishers have no other
feeds or will always fail. No scraping of paywalls or TV audio was added.

## Alert behavior and verification

Added STT/LTCG/SEBI/Finance Minister terms to the general-feed prefilter so these
headlines reach the existing impact assessment. Passing this prefilter alone does
not trigger Telegram. Existing news-impact-v3 eligibility, freshness, durable
duplicate suppression, first-source baselines and one reaction follow-up remain.

Polling target: 60 seconds weekdays 08:30-16:00 IST, 180 seconds otherwise, plus
processing time. Publisher delays remain possible. Only qualifying new stories
trigger alerts; news alone is not a CE/PE recommendation. Measured before/after
index changes show association, not proven causality or predictive correlation.

Feed health now distinguishes empty, date-only, quiet and recent coverage from
successful transport. A quiet feed may have no new stories, not an outage.

272 backend tests, 75 frontend render checks and production build passed. After
final host cleanup, all 35 news tests passed again. Four scoped release files
deployed; SHA256 hashes and HTTP health verified. Backup:
`/opt/index-desk/releases/news-free-20261013T183738Z` (UTC timestamp).
Live check: 17/17 sources fetched successfully, 17 source baselines, news enabled,
no reported last error, service active/no restarts. Cloud token renewal remained
enabled with no pending persistence. Environment, keys and persistent volumes
were not replaced. No manual Telegram simulation was sent.

Daytime latency and complete live reaction follow-ups for the new sources still
need observation during a market session; an after-hours check cannot prove them.

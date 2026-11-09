# Fast news for Indian index monitoring

Research date: 3 November 2026. Public vendor pages and documentation searched online. This is a procurement recommendation, not a measured latency benchmark. No purchase, integration, deployment or live Oracle inspection performed. Prior free-only preference remains in force.

See the [second research pass](LIVE_NEWS_RESEARCH_FOLLOWUP_20261103.md) for the user-supplied Drishti, NewsAPI and Finnhub links; additional providers; plan limitations; and updated practical shortlist. Clarification: NewsAPI's documented default cache can be bypassed using its `X-No-Cache` request header; it is not an unavoidable five-minute delay.

## Shortlist

| Service | Evidence and recommendation |
| --- | --- |
| [LSEG Reuters Machine Readable News](https://www.lseg.com/en/data-analytics/financial-news-service/machine-readable-news) | Institutional streaming news with metadata and optional analytics. First candidate for India/global macro evaluation. Headlines Direct is described as LSEG's fastest path and delivered in New York; verify Indian content and end-to-end delivery to our host. Obtain a product-specific quote. |
| [Bloomberg Event-Driven Feeds](https://professional.bloomberg.com/products/data/enterprise-catalog/event-driven-feeds/) | Machine-readable headlines, web/social content, analytics and economic data. Institutional alternative/complement; confirm enterprise news entitlement separately from Terminal or price feeds. No demonstrated India speed winner. |
| [Informist/NSE Cogencis](https://informistmedia.com/nse) | Indian MoneyWire, EquityWire and CommodityWire. Real-time terminal news is exclusive to NSE Cogencis WorkStation; public website is a limited end-of-day selection. Strong domestic candidate, but programmatic news rights/API must be confirmed. |
| [Newsquawk enterprise](https://www.newsquawk.com/enterprise) | Own analyst headlines/research through live API covering macro, geopolitics, equities, fixed income, FX and energy. Vendor describes hedge fund, trading-firm and broker licensing. Specialist external/social API feeds are described as planned by end-2026, not all currently available. |
| [TrueData](https://www.truedata.in/products/marketdataapi) | Advertises India news with NSE/BSE symbols, sector tags and sentiment, plus sub-second JSON packets. Candidate to benchmark: packet delivery does not establish original-event-to-ingestion latency. Obtain news-specific protocol, sources, timestamps, pricing and SLA. Market-tick pricing is not a news quote. |
| [SwiftCog](https://swiftcog.com/) | India news/events over REST and WebSocket; separate corporate announcements. No independent comparative latency established. Publisher logos explicitly imply no affiliation; confirm content rights, upstream delay and coverage. |
| [RavenPack](https://www.ravenpack.com/solutions/research/wrds) | Structured sentiment/relevance/novelty analytics candidate. Confirm Indian event/index coverage and underlying feed latency; analytics is not itself proof of earliest acquisition. |
| [Dataminr](https://www.dataminr.com/use-cases/financial-services/) | Enterprise emerging-event discovery candidate for geopolitical/supply-chain coverage. [ICE integration](https://www.ice.com/fixed-income-data-services/access-and-delivery/desktop-web-platforms/news-and-alerts/dataminr) documents alerts in ICE Connect. Verify current API/product access rather than assume a retail self-serve service. |
| [Benzinga](https://www.benzinga.com/apis/) | Possible US-company/technology supplement. Its [guidebook](https://www.benzinga.com/apis/guidebook/) documents TD Ameritrade integration, evidence of brokerage usage rather than proof of Indian-policy coverage. |

[Newsquawk pricing](https://www.newsquawk.com/pricing) lists Basic USD199/month and Pro USD399/month billed monthly. These are application plans, not API quotes. [FinancialJuice](https://www.financialjuice.com/) shows delayed content and a separate [Pro purchase](https://pro.financialjuice.com/purchase) route; reviewed official evidence did not establish a supported self-serve API. Third-party scrapers do not establish licensed API access. Verify prices and entitlements before purchase.

No audited ranking of provider usage among Indian traders was found. Product/customer statements establish commercial offerings and stated usage, not independent market share or comparative speed.

## Social and aggregators

[X Filtered Stream](https://docs.x.com/x-api/posts/filtered-stream/introduction) documents roughly 4-5-second P99 latency. [Powerstream](https://docs.x.com/x-api/powerstream/introduction) is the lower-latency option under selected enterprise plans; no numeric guarantee established here. Use selected official accounts and established reporters with stable account IDs. Preserve original posts, attribution, corrections and event stage. This covers X, not all social media. A badge alone does not establish authority.

[NewsAPI pricing](https://newsapi.org/pricing) states its free developer tier has a 24-hour delay and is development-only. Business lists USD449/month and real-time availability, which is not a source-to-device latency guarantee. [Caching documentation](https://newsapi.org/docs/caching) describes default caching of five minutes or 100 further requests, whichever comes first.

[NewsCatcher](https://www.newscatcherapi.com/) says most content is available within ten minutes or less, with smaller publications potentially taking longer: useful context, unsuitable as the primary fastest-alert feed. [Upstox News API](https://upstox.com/developer/api-documentation/get-news/) retrieves past-seven-day instrument/holding/position news; this does not establish streaming macro coverage or a low-latency SLA. WebSocket transport alone never proves fast upstream collection.

## Existing project findings

Local [news.py](../backend/app/services/news.py) configures 17 RSS feeds, 60-second weekday polling at 08:30-16:00 IST and 180 seconds otherwise, with shared cache up to30 seconds. [news_notifications.py](../backend/app/services/news_notifications.py) accounts for elapsed cycle time. [news_relevance.py](../backend/app/services/news_relevance.py) explicitly implements an eligibility gate, not a predicted impact score. Git status was clean before research. Current Oracle runtime was not inspected.

Uniform arrivals relative to a 60-second poll imply approximately30 seconds average polling wait and up to about60 seconds, plus publisher/fetch/processing/delivery delay. Faster polling cannot retrieve a statement not yet published into RSS. Global overnight/weekend news also matters. Earlier [free-source research](FREE_NEWS_SOURCES_20261014.md) records the free-only constraint.

## Proposed system

1. Independently ingest licensed wire/squawk feeds, official releases/exchange announcements and allowlisted social posts. Retain free RSS for breadth.
2. Persist source ID, original text/link, source timestamp and precision, provider availability time if supplied, backend receipt and delivery timestamps. Unknown timestamps stay unknown.
3. Deduplicate related stories while retaining changed facts, figures, policy stages, denials and corrections.
4. Send an initial alert using fast relevance/urgency rules. Add model-assisted explanation asynchronously; do not delay initial delivery for a full language-model response.
5. Use persistent dashboard updates and an immediate notification route. A Telegram acknowledgement is not proof of phone display.
6. Separately ingest timely crude, DXY, bond yield, USD/INR and US futures data. Price-movement alerts should not wait for news articles or invent a causal headline.
7. Add observed1/5/15-minute reactions only with fresh complete closed bars. Price association does not prove causality.

### Scoring

- Urgency0-100 is attention priority based on India exposure, materiality, novelty, surprise when expectations are reliable, immediacy and freshness. Starting bands could be80+ critical,60+ high,40+ watch; calibration is required.
- Expected direction is positive/negative/mixed/unknown **per index/sector**, with horizon and explanation. Crude moves, rates and US technology news do not have a universal index effect.
- Confidence is separate: low/medium/high with source evidence and stage (official decision/comment/proposal, sourced report, rumour, correction). Authenticity does not prove future impact.
- Observed price reaction is a separate field, or unavailable. Missing is not zero.

A score90 does not mean90% probability of a market fall. Text sentiment is not a return forecast. Initial alert may explicitly say impact pending.

Illustrative alert, not an actual event: HIGH - FM opens discussion on securities tax; no enacted change. India relevance high. Potential transmission: participation uncertainty. Direction unclear. Link and published/received/delivered times shown.

## Benchmark before buying

Run a10-20-trading-session comparison, longer for rare events. Include Indian policy comments, scheduled releases, filings, geopolitical/oil events and US earnings. Record exclusive and missed events, not only shared headlines. Measure first credible arrival by category, P50/P95/P99 source-to-receipt where timestamps are reliable, receipt-to-alert, outages, corrections and false urgent alerts. Date-only/edited timestamps cannot support precise latency claims.

Ask for India-specific samples, exact source entitlements, original/ingestion timestamps, delivery regions, push/reconnect/replay behavior, language/social coverage and personal-dashboard/Telegram/AI-processing/retention rights. Obtain written news-specific quotes. No universal fastest provider established by public marketing claims.

Proposed internal engineering target: initial alert within one second of backend receipt, benchmarked under load. This is not a source-to-phone promise. Test host capacity and keep heavy inference off ingestion. Preserve token ownership, credentials and persistent data.

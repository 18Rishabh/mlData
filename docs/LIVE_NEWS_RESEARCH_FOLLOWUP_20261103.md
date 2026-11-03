# Second research pass: Indian market news APIs

Date: 3 November 2026. Supplements [the first research pass](LIVE_NEWS_RESEARCH_20261103.md), preserving its scope: NIFTY/BANKNIFTY/SENSEX news, Indian policy/tax/regulation, global macro, geopolitics, crude/supply chains, yields/dollar and US technology. User's earlier free-only preference remains unchanged; prices below are research, not purchase authorization.

## Method and limits

Opened all three user-supplied links and searched the exact phrase `news api use by stock traders india`, followed by provider-specific documentation, pricing, transport and coverage searches. Chrome was attempted through the connected browser tool but reported unavailable. Exact query was run through web search instead. Finnhub's JavaScript documentation was inspected in the integrated browser because web text extraction returned no readable content.

This is deeper documentation research, not hands-on measurement. No vendor accounts, private API keys, paid trials, subscriptions or production changes. No independently measured latency winner or audited Indian trader market-share ranking was found. A documented product or use-case page does not establish widespread adoption. Prices are listed currency/monthly billing where available, without currency conversion; confirm entitlements and taxes before subscribing.

## The supplied links

### Drishti comparison

The [comparison article](https://drishti.manasija.in/blog/best-indian-stock-market-news-apis-2026), dated22 September2026, explicitly discloses vendor authorship and says it does not measure latency, completeness or price. It is useful for discovering products, not proof that its first-ranked service is fastest. Its candidates are Drishti, Marketaux, EODHD, NewsAPI and GNews.

[Drishti pricing](https://drishti.manasija.in/docs/pricing): Sandbox has1,000 one-time trial credits and no live WebSocket. Starter is INR2,000/month with100 active symbols and10,000 credits; Pro is INR10,000/month with1,000 symbols and50,000 credits. Full-market access requires Enterprise agreement. WebSocket events are not charged REST credits; REST recovery can consume credits. Rate allowance and credit balance are separate limits.

[WebSocket documentation](https://drishti.manasija.in/docs/guides/websockets): Starter/Pro subscriptions require symbols. Empty-symbol full-feed access is Enterprise. Disconnects have no server-side replay; recovery needs REST catch-up. This creates an important procurement question: how do unassigned FM, crude, currency or geopolitical stories reach a symbol-limited subscriber? Do not infer broad macro coverage from a company-watchlist stream.

The [news endpoint overview](https://drishti.manasija.in/docs/api-reference/news) describes company/market retrieval with symbol, scrip-code, sentiment and date filters. It does not establish source-to-customer P95 latency or complete social/TV coverage. Drishti becomes an affordable India-specific evaluation candidate, not a replacement for domestic/global macro coverage without sample evidence.

### NewsAPI India page

The [India landing page](https://newsapi.org/s/india-news-api) demonstrates country-filtered top headlines and business/technology categories. It establishes a query interface, not a latency SLA, comprehensive Indian financial coverage, security mapping, impact model or social firehose.

[Pricing](https://newsapi.org/pricing): Developer is100 requests/day,24-hour delayed and development-only, including restrictions on internal production. Business lists USD449/month with250,000 requests/month and real-time availability. That makes the free tier unsuitable for this alert system and does not make paid coverage the fastest.

Correction/clarification to the first pass: [cache documentation](https://newsapi.org/docs/caching) describes a default five-minute/100-further-request cache, but also documents `X-No-Cache: true` to bypass it. Cache status/expiry headers allow verification. A properly configured request can avoid that cache; upstream discovery and ingestion still require measurement. Full article content is not included according to the pricing FAQ.

### Finnhub

The supplied [company-executive endpoint](https://finnhub.io/docs/api/company-executive) returns executive/board information and compensation; it is not a breaking-news endpoint. Browser-rendered official documentation confirms these separate scopes:

- [Market news](https://finnhub.io/docs/api/market-news): general, forex, crypto and merger categories, with an incremental ID filter.
- [Company news](https://finnhub.io/docs/api/company-news): documented for North American companies.
- [News sentiment](https://finnhub.io/docs/api/news-sentiment): premium, documented for US companies.

Consequently Finnhub is a possible US/global supplement, not a demonstrated NSE/BSE news-and-sentiment solution. Global price/fundamental coverage must not be extrapolated to every news endpoint. Endpoint availability in one tier also does not establish latency or premium streaming entitlements.

## Additional providers investigated

### Global Datafeeds: important new India-specific candidate

Its [API list](https://newsdocs.globaldatafeeds.in/list-of-apis-1759052m0) documents single-company, multi-company and general-news endpoints,120 days of history and a continuous one-minute update frequency. [Webhooks](https://newsdocs.globaldatafeeds.in/webhook-2068702m0) can push articles/updates with summary, sentiment and metadata. Push transport does not erase the documented update cadence.

The [trial/source page](https://newsdocs.globaldatafeeds.in/-api-trial-1759051m0) names Business Standard, Economic Times, Moneycontrol, Livemint and DailyForex. This makes the source mix inspectable but does not establish every CNBC/official/social source. Ask for a news-specific quote and original-publication-to-delivery measurements. Existing exchange-price distribution experience is not proof of a news SLA.

### Marketaux: plausible free evaluation, not a complete fast monitor

[Pricing](https://www.marketaux.com/pricing): Free100 requests/day, three articles/request, with advertised instant access. Basic USD29/month,2,500 requests/day and20 articles/request; Standard USD49/month,10,000/day and50/request. Advertised instant access is not independently verified original-source latency.

[Documentation](https://www.marketaux.com/documentation) includes entity sentiment from-1 to+1 and keyword/domain/date/entity filters. `countries` refers to identified entities' exchange country, while `locale` is a separate publisher-location filter. `must_have_entities=true` excludes stories without detected entities. For macro monitoring, do not require a stock entity or use India-only entity filters for every query; that can hide global catalysts. Sentiment is textual tone, not index-impact probability.

Arithmetic:100 requests/day spread over24h means one request every14.4minutes. Used entirely within a375-minute Indian session, it allows one every3.75minutes before pagination, other queries or retries. At three articles/response, a high-volume feed can also be truncated. These are budget implications, not measured vendor delay.

### EODHD: contextual news and sentiment

Its [official news documentation](https://eodhd.com/financial-apis/stock-market-financial-news-api) describes ticker/topic/general news and article sentiment, plus a separate daily aggregated sentiment endpoint. Daily aggregation is unsuitable as the initial score for a newly breaking event. Indian price symbols do not establish equivalent Indian news coverage: test actual NSE/BSE news. No source-to-receipt guarantee established here. News-specific entitlement should be confirmed rather than using a broad advertised starting price.

### GNews: broad language coverage, delayed free tier

[Pricing](https://gnews.io/pricing): Free100 requests/day, up to10 articles/request and12-hour delay. Essential lists EUR49.99/month,1,000 requests/day and real-time articles. This is discovery/context rather than demonstrated fastest Indian-market delivery. The delayed free tier cannot meet immediate-alert requirements.

### Finlight: evaluate raw versus enriched delivery

[Streaming page](https://finlight.me/news-websockets) documents separate raw and enriched streams, allowing early raw delivery before sentiment/entity enrichment. This directly fits the proposed alert-then-explain architecture. Indian publisher breadth and actual acquisition delay remain unverified.

[Pricing](https://finlight.me/pricing) lists Free5,000 requests/month with12-hour delay and no streaming/sentiment; Pro Light USD29/month with5,000 monthly WebSocket dispatches but no sentiment; Standard USD99/month with25,000 dispatches and sentiment. However, its streaming page says WebSockets require Standard or higher. This public inconsistency must be resolved in writing before choosing a plan. Do not assume the USD29 tier is sufficient.

### NewsData.io: streaming exists, free freshness still unresolved for this use

[Streaming documentation](https://newsdata.io/documentation/real-time-streaming) supports registered queries and one credit per delivered article per connected client. It even lists one registered query for free accounts. However, [pricing](https://newsdata.io/pricing) and [its free-plan explanation](https://newsdata.io/blog/top-free-news-apis/) state a12-hour free delay. A free socket entitlement is not proof of fresh data. Ask whether streaming preserves that delay. Paid streaming also needs original-source timing tests and volume budgeting.

### Alpha Vantage: premium news, not assumed free

[Current official documentation](https://www.alphavantage.co/documentation/#news-sentiment) labels NEWS_SENTIMENT a premium function and provides fiscal, monetary, macro, energy and technology topic filters. Do not rely on older guides describing it as a free-news solution. Exact Indian coverage and latency remain unverified.

### Other domestic professional-distribution leads

[NewsRise](https://newsrise.org/) states it supplies Indian currency/debt/policy news to Refinitiv's Eikon. The page uses legacy terminal branding, so confirm current Workspace distribution and entitlements; this is evidence of stated terminal distribution, not a public self-serve API.

[Accord Fintech](https://www.accordfintech.com/data-feed-solutions) advertises API/FTP financial data including news and announcements. This is a possible platform-content supplier, with news-specific source mix, transport, price and latency still requiring confirmation. No claim that it is fastest.

## Updated shortlist by purpose

| Requirement | Candidates to evaluate | Decisive question |
| --- | --- | --- |
| Company-linked Indian announcements/news | Drishti, TrueData, SwiftCog | Correct symbols, earliest arrival, corrections and reconnect recovery? |
| Broad India market/macro article feed | Global Datafeeds; broader Marketaux queries | Does it actually capture FM/tax/RBI/SEBI headlines and at what delay? |
| Affordable global streaming supplement | Finlight; paid NewsData.io | India/global sources, raw acquisition speed, entitlement and volume cost? |
| Professional India reporting | Informist/NSE Cogencis, Reuters/LSEG; verify NewsRise distribution | Indian-policy examples and licensed programmatic route? |
| Institutional global/macro | Reuters/LSEG, Bloomberg; Newsquawk supplement | Incremental first-arrival coverage by event category? |
| Direct selected social posts | Official X stream, or appropriately licensed provider | Authorship, event stage, permitted usage, source-to-receipt timing? |
| Free-only improvement | Existing RSS/official sources, Marketaux evaluation | Coverage and measured detection improvement within actual quotas? |

This is an evaluation order, not a measured speed ranking. Informist/LSEG/Bloomberg/Newsquawk/TrueData/SwiftCog evidence and institutional analytics candidates are retained in the [first pass](LIVE_NEWS_RESEARCH_20261103.md).

## What the system must measure

Use four source clocks where available: original event/publication, vendor ingestion/availability, backend receipt and phone display. Also record alert API acknowledgement, which is not equivalent to display. A quick HTTP response, a WebSocket, or sub-second packet dispatch is not the same as early discovery.

Evaluate category coverage separately: FM comments/tax; RBI/SEBI/market rules; constituent-company filings; geopolitics/oil/shipping; US rates/dollar; US tech earnings. Use both symbol-based and broad macro queries. Track original source, duplicates, materially changed statements and correction lag. Never treat missing news or missing price data as neutral sentiment.

Start with a10-20-trading-session comparison and extend for rare events. Obtain P50/P95/P99 latency and missed-event counts per category, with timestamp precision and provenance. Events absent from one provider must count as misses rather than disappearing from a shared-headline-only comparison. Source embargoes and distinct event stages must not be mislabelled as timing wins.

Keep urgency, estimated index/sector direction, confidence and observed reaction separate. Article sentiment, daily aggregate sentiment, importance tags and novelty are different measurements. Preserve provider scores with their definitions; do not average them into an apparently calibrated probability. Show the first headline promptly and add explanation later. Live price monitoring for crude, DXY, yields, USD/INR and US futures complements the news layer.

## Practical decision

For a modest paid evaluation, start with an India-specific company stream and a broad domestic macro feed; test Drishti versus TrueData/SwiftCog for the first role and Global Datafeeds for the second. Add a global stream only if it improves category coverage or timing. For unlimited speed priority, retain the institutional wire/India desk shortlist from the first pass. For free-only use, improve and measure the current RSS/official-source system; none of the inspected free offerings establishes exhaustive instant media/social coverage.

Do not buy a company-watchlist plan expecting it to cover every global catalyst. Do not buy a terminal expecting enterprise news API rights. Choose after authentic event samples and a written entitlement-specific quote. No code integration, live token work or deployment was undertaken in this research pass.

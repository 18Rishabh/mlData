# Detailed Telegram news alerts - 3 November 2026

Deployed to Oracle. This release includes the previously local
[free-news implementation](FREE_NEWS_IMPLEMENTATION_20261103.md).

**4 November IST update:** saved the user-provided Marketaux key privately in
the ignored local environment and narrowly installed it on Oracle. First live
fetch succeeded at 18:31:43 UTC on 3 November, returning two eligible recent articles.
News worker enabled/configured/running, error null. Other environment settings
and ownership/permissions preserved; Oracle remains the sole broker renewal
owner. No application source changed for this activation.

[Marketaux Free](https://www.marketaux.com/pricing) allows 100 requests/day and
three articles/request. Our adapter uses at most 90 attempts per UTC day, one
every 1,000 seconds, with persistent accounting. This supplements faster RSS
polling; it is not an instant or exhaustive feed. Qualifying new stories use the
same description/sentiment/score/source-link formatter. Initial baselines and
duplicate suppression still apply; connection success does not establish phone
receipt of a new alert. No synthetic Telegram message was sent.

## Message contents

New qualifying news alerts now include:

- Original headline and policy/development stage.
- Publisher-provided RSS/API description, when available. Excerpts are plain
  text, bounded to420 characters, and labelled separately from our explanation.
  No article scraping, paywall access or model-generated factual summary is added.
  Missing descriptions are stated explicitly.
- Sentiment/context for NIFTY, BANKNIFTY and SENSEX, with direction confidence.
  Existing conservative crude-price context is retained; other unsupported
  directions remain mixed/unclear. No invented target or return probability.
- Why it matters, potential exposure and conditional transmission channels.
- Separate rule-based attention score and source confidence.
- What to check next: confirmation, official terms, expectations, effective dates
  or actual supply/market changes, as appropriate to the headline category.
- Existing available closed-bar market reactions, qualified as non-causal.
- Publisher attribution, publication/discovery timing and original link both
  inline and as a button. NSE URLs are labelled as filings/circulars, because
  the original source can be a PDF or XML rather than an article webpage.

Only the original headline and supplied feed excerpt are treated as reported
content. Explanation text is conditional context, not additional verified facts.
Score limitations and unknown direction remain explicit. No language-model or
broker-reaction request blocks initial news delivery.

Formatter version: `news-telegram-v2`; relevance: `news-impact-v4`; attention:
`news-attention-v1`. Text is HTML-escaped and built in complete sections within
4,000 rendered UTF-16 units, leaving room below Telegram's4,096-character ceiling.
The source link remains even if optional explanation sections exceed that budget.
No automatic retry or historical catch-up was introduced.

## Deployment and verification

Before release, read-only checks found the older17-feed Oracle bot healthy,
configured and running. Broker renewal owner/enabled were true, pending persistence
false. The first release attempt stopped before upload because the strict source
baseline check encountered CRLF bytes from previous Windows releases. Verified
all differences were LF/CRLF-only against Git HEAD, corrected that check, and
retained pinned remote raw hashes for the actual deployment guard.

Scoped release installed9 Python files and3 built frontend files, with backup:

`/opt/index-desk/releases/news-telegram-20261103T182404Z`

Release runner staged/compiled source, checked content hashes, stopped the service,
applied files atomically, restarted and checked health/worker/owner state. It has
a scoped rollback path. Environment bytes/permissions, unrelated Python source
hashes and existing SQLite file identities were verified preserved. No local
credential was copied and no additional renewal owner was started.

Postflight at18:27:10 UTC:

- Health OK; new formatter active; news worker running/error null.
-19 RSS sources fetched;19 durable source baselines, including both NSE feeds.
- After-hours polling60s; weekday08:30-16:00 IST target30s.
- All12 deployed hashes matched. No systemd failure restart recorded at release.
- Source confidence/direction/description/link formatting verified on the server
  with a local-only synthetic object. It was never sent to Telegram.
- Telegram accepted count remained1,124 from preflight through postflight;
  follow-up count remained76. New NSE baseline entries were recorded without
  a historical message flood. Future genuine qualifying events remain eligible.
- Renewal enabled/owner true, persistence pending false, failure kind null.
  This is a runtime-state check, not a forced broker renewal or profile test.
- Marketaux remained disabled; no private key configured or paid provider used.

Local validation:301 backend tests passed, including62 news tests; production
frontend build passed with the existing chunk-size warning. Prior frontend79 SSR
cases and390/1366px component layout checks passed for the included UI update.
No synthetic Telegram messages were sent. A future real qualifying alert is
still needed to observe end-to-end phone delivery of this formatter.

Deployment/probe runners and safe results remain under ignored `.verification`.
No commit was made. Cloud token renewal, secrets and persistent data remain owned
by the existing Oracle service.

## NSE MCP

Reviewed the supplied NSE MCP page and discovered both public tool catalogs.
See the [MCP assessment](NSE_MCP_REVIEW_20261103.md):36 tools were listed, with no
news tool. It was not added to the instant-alert pipeline. No market-data tool,
connector installation or model-training workflow was invoked during the initial
review. The [expanded review](NSE_MCP_REVIEW_20261103.md) now lists all 36 tools
and subsequent public read-only market-data probes.

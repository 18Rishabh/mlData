# Deployed update: 4 November 2026

The deployed news update adds two NSE RSS sources, 30-second weekday daytime polling
and 60-second polling otherwise, and a separate rule-based attention assessment.
It also adds an optional Marketaux Free adapter, disabled without a private key,
with durable quota accounting; Marketaux Free is now enabled on Oracle.
Telegram alerts add publisher descriptions, explicit sentiment/confidence,
conditional impact explanations, what to check next, and inline/button source
links. See [deployment and validation](TELEGRAM_NEWS_UPDATE_20261103.md).
The dated sections below preserve historical releases.

# Historical deployment record: 14 October 2026

Free-only source expansion is deployed: Mint Markets/Companies/News and NDTV
Profit, bringing coverage to 17 feeds. See [verified free sources and deployment
checks](FREE_NEWS_SOURCES_20261014.md). Bloomberg was excluded after an Oracle
fetch failure; no paid API was connected. Feed health distinguishes a successful
fetch from recent, quiet, empty or date-only coverage.

Oracle now runs `news-impact-v3`. See [coverage review, timing, market-reaction
method and deployment evidence](NEWS_REVIEW_20261013.md). The current runtime path
is `/opt/index-desk/backend/data/news_notifications.sqlite3`. The dated historical
sections below describe earlier releases; current polling is 60 seconds during
weekday 08:30-16:00 IST and 180 seconds otherwise. News alerts are event-driven,
with at most one measured 15-minute reaction follow-up per delivered story.

---

# Separate Telegram news bot

The cloud worker polls the existing RSS reader independently of the dashboard and market session. It uses NEWS_TELEGRAM_ENABLED, NEWS_TELEGRAM_BOT_TOKEN and NEWS_TELEGRAM_CHAT_ID. The news bot ID must differ from the market bot ID, even if either token is rotated. Local delivery defaults off to avoid two machines sending the same news.

Coverage: available Moneycontrol Hindi, CNBC TV18 English, RBI, ET and relevant BBC RSS headlines. CNBC TV18 English is not CNBC Awaaz television transcription. Coverage and publisher timing are incomplete; this is not an instantaneous newswire.

Every message includes original headline/source/link, publisher time in IST, affected known stock names or topics, sentiment/context, possible effect, and uncertainty about stock direction and timing. Current directional inference is deliberately limited to the existing unambiguous English crude-price rules. Other headlines are mixed/unclear; Hindi direction is unassessed. Stock aliases cover only a limited set of companies. A mention is not evidence of bullish/bearish share-price impact. No model confidence, entry/exit instruction or validated predictive accuracy is claimed.

The first successful fetch for EACH source becomes its baseline, so initial historical headlines are not sent. Later unseen headlines are eligible only within 60 minutes of publication, with successful source freshness and nonfuture dates. The worker considers all parsed feed items, beyond the smaller dashboard display cap; upstream parsing still caps each feed at 100 items. IDs and normalized headline text deduplicate persistently. Different wording of the same story may still produce separate messages; edited existing URLs are not resent.

Poll interval: 120 seconds plus send duration. At most 50 queued items are processed per cycle, spaced 1.1 seconds apart; overflow remains queued and expires at 60 minutes from publication. These constraints mean not every publisher story will be delivered, particularly after downtime or a large burst. No historical catch-up flood. No automatic retry for rejected or uncertain sends.

Persistent /srv/backend/data/news_notifications.sqlite3 stores source baselines and each observed event: original metadata, interpretation/rule version, first_seen, published_at, disposition, outgoing message, attempt start, acknowledgement time, allowlisted Telegram message ID and server timestamp. Tokens and destination IDs are excluded from this archive. An interrupted attempt remains attempt_started (unknown outcome); it is not retried. Records are not automatically pruned. Back up the existing data volume.

GET /api/v1/news-notifications and the Pulse page show configuration, worker status, counts and recent delivery history. API acceptance is not evidence that a user read the message. Delivery error detail is sanitized. Future daily/weekly outcome analysis can use this evidence, but stock price collection, measured news impact, causal attribution and confidence calibration are not implemented by this release.

References checked 2026-10-02:
- Telegram sendMessage / Message metadata: https://core.telegram.org/bots/api#sendmessage
- SEC investor education on company and market factors and stock risks: https://www.investor.gov/introduction-investing/investing-basics/investment-products/stocks
- Official Moneycontrol Hindi RSS directory: https://hindi.moneycontrol.com/rss

Validation: 194 backend unit tests, including baseline/duplicate/freshness/timeout auditing and bot separation; 57 frontend SSR cases; production Vite build. MockTransport tests send no real messages. Real bot identity and private destination were verified before cloud configuration. Live delivery acknowledgement must be checked separately from configuration success.

## Market relevance filter - deployed 2026-10-06

News Telegram eligibility now requires a concrete English/Hindi headline catalyst:
rate/liquidity policy, economic data for major economies, energy/shipping changes,
trade/fiscal/market policy, selected geopolitical disruptions, or reported material
developments for supported index-company aliases. Tips, explainers, personal finance,
speculative forecasts and unsupported headlines are recorded as filtered_low_impact.
A source, topic tag or stock mention alone does not qualify. This is conservative
headline matching, not comprehensive semantic understanding or a measured impact
score. It can miss important news or admit headlines whose actual impact is small.
Hindi company aliases are limited. Different wording of the same event may repeat.
The broader dashboard RSS feed remains unchanged. Messages add Why it matters.
New candidates and pre-existing queued rows are checked before send. Filter reason
and news-impact-v2 version are saved in payload.relevance. Existing freshness,
baseline, deduplication and no-retry rules remain. 197 backend tests passed.
# NSE market-context briefings

The existing news bot also sends clearly labelled, dated NSE EOD briefings:
weekday mornings at 08:45 IST and closing reviews after same-day EOD publication
from 16:30IST. No additional bot token is required. The news delivery path remains
independent. See [schedule, cache, safeguards and deployment](MARKET_CONTEXT.md).

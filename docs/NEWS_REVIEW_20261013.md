# News coverage review and release - 13 October 2026

## Proven miss

Oracle's durable audit recorded the CNBC TV18 headline about the Finance Minister
hearing views on LTCG/STT at 14:53:03 IST, with publication timestamp 14:50:07 IST.
The v2 filter rejected it as lacking a concrete catalyst. The later Hindi report
was also rejected. The FM's conditional rupee-volatility comments were rejected
as speculation. This was a filtering failure despite successful feed ingestion.

Reports describe openness to discussion, not an announced tax reduction. We did
not verify the exact speech time. Publisher publication times are not event times.

References researched:
- [Business Standard: FM open to LTCG/STT debate](https://www.business-standard.com/finance/news/nirmala-sitharaman-rbi-rupee-volatility-global-challenges-india-investments-126101300651_1.html)
- [Financial Express: tax discussions and rupee comments](https://www.financialexpress.com/policy/economy/ltcg-tax-amp-stt-key-discussion-subjects-rbi-will-rein-in-rupee-volatility-fm-sitharaman/4360168/)
- [SEBI official RSS description](https://www.sebi.gov.in/rss.html)
- [CNBC economy publisher feed](https://www.cnbctv18.com/commonfeeds/v1/cne/rss/economy.xml)

## Retrospective market comparison

Existing dashboard completed one-minute candles were read after the session.
Reference: the last completed minute at app discovery (14:53 IST), not speech
time, publication time, hypothetical delivery, or a trade entry. Windows require
every intermediate minute; no missing candles are filled with zero.

| Index | 5 minutes before discovery | 5 minutes after | 15 minutes after |
| --- | --- | --- | --- |
| NIFTY | +30.55 points / +0.14% | +10.35 / +0.05% | -3.05 / -0.01% |
| BANKNIFTY | +12.40 / +0.02% | +9.55 / +0.02% | -16.50 / -0.03% |
| SENSEX | +101.98 / +0.14% | +36.45 / +0.05% | -4.48 / -0.01% |

This does not establish causation, statistical correlation, or option profit.
Some movement preceded discovery. Headlines alone cannot identify which of the
day's simultaneous factors drove a breakout. Raw public-news/candle audit and
calculated comparison are in ignored `.verification/news-audit-20261013.json`
and `.verification/news-tax-reaction.json`.

## Changes deployed

- `news-impact-v3`: equity-tax comments, currency policy, exchange/derivatives
  regulation and relevant official notices complement the existing macro,
  energy, geopolitical and major-company filters. Explicit stages distinguish
  discussion, clarification, consultation, reported action and official notice.
- Analyst demands, generic outlook commentary and explicitly immaterial reports
  stay filtered. These remain heuristic headline rules, not complete semantic
  understanding or an impact-probability model.
- CNBC economy and official SEBI added: 13 configured feeds. SEBI date-only
  publication metadata is disclosed. First fetch is a baseline; later current-day
  date-only notices use discovery age, never an invented precise release time.
- Poll target 60 seconds weekdays 08:30-16:00 IST, 180 seconds otherwise; 30-second
  shared fetch cache avoids the former two-minute cache/poll interaction.
  Conditional HTTP requests reduce unchanged downloads. Healthy copies win over
  stale duplicates. Successful fetch does not guarantee fresh or complete coverage.
- Changed titles at a reused URL are assessed again. Exact-title deduplication
  remains durable. Conservative same-story grouping uses a one-hour window and
  separates stages, contrary wording and changed figures. Not all paraphrases or
  languages are recognised. A later materially different story can still alert.
- Alerts separate what happened, why it matters, affected markets, measured
  reaction and trade context. They disclose publication, discovery and delay.
- Existing broker candles are reused without extra news-triggered broker requests.
  New news sends immediately. Before-5m and after-5m/15m comparisons update the
  dashboard; one durable 15-minute Telegram follow-up is allowed if at least one
  index has a complete window. Missing data, off-session discovery and gaps are
  explicit. Data can arrive late; after 20 minutes without a complete comparison
  no follow-up is sent. Attempts are stored before HTTP; ambiguous sends never retry.
- No headline overrides CE/PE qualification, places orders or measures option P&L.
- New mobile/laptop news cards show stages and coloured index moves with text signs.

## Verification and deployment

269 backend tests passed, including 32 news tests and today's missed headlines.
75 frontend SSR cases passed; production Vite build passed (existing >500 KB
bundle warning). Headless Chrome 390px/1366px layout checks passed without overflow;
the mobile screenshot was inspected. Telegram tests used MockTransport, not live
test messages.

Scoped nine-file release deployed to Oracle; hashes verified, health HTTP 200,
news worker enabled/running with no error, all 13 feeds fetched, v3 rules visible,
renewal enabled and no pending persistence. Service memory about 103 MB,
NRestarts 0. Backup: `/opt/index-desk/releases/news-20261013T182043Z`.
Existing environment, token stores and market databases were preserved. News DB
changes are additive; no old rejected stories were requeued. Old source identities
were retained; new sources were baselined without a catch-up flood.

Deployment occurred after market close. The next session must establish live
publisher latency and actual reaction-follow-up delivery; unit tests and one
retrospective example do not establish ongoing alert usefulness. RSS cannot
guarantee capture of a spoken comment at the moment it is made. Faster polling
does not remove the publisher's publication/refresh delay.

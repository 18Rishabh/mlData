# Durable alert evidence and daily/weekly reviews

Implemented 2 October 2026. Deployment status is in SESSION_HANDOFF.md.

## Stored from activation onward

The existing notification SQLite volume now also holds an unpruned audit archive:

- `alert_archive`: accepted and cooldown-suppressed candidate IDs, original event
  payload, observation/creation times, provider, snapshot ID, data-quality fields,
  trend/indicator frames and rule-version fingerprint. Existing event payloads
  include assessments, setup/pattern levels, broader context and option observations.
- `alert_rule_versions`: SHA256 manifest of signal/context/formatter/audit source
  files. Preserve deployment source backups to map this fingerprint back to code.
- `alert_deliveries`: exact outgoing Telegram content/HTML/options/button payload
  **without chat ID, bot token or token-bearing request URL**; attempt-start time,
  response-received/finalization time, API success/rejection, HTTP/error numeric
  codes, Telegram message ID and server-side sent timestamp when returned.
- `alert_candles`: provider/symbol/time keyed completed 1m OHLC, volume when present
  and first-observed time. Valid usable non-mock candles only; original closed bars
  are immutable, so subsequent provider revisions do not repaint recorded outcomes.
  Late backfills are identifiable through first-observed time. This does not archive
  ticks, order books or every historical broker revision.
- `alert_monitor_minutes`: last observed usable/unusable/fetch-failed status per
  provider/symbol/minute during scheduled monitoring. Missing rows can mean downtime;
  absence must not be interpreted as continuous successful monitoring.

The seven-day notification feed remains a small UI view. Audit tables have **no
automatic pruning** in this release. They grow over time: back up the persistent
volume using consistent SQLite backups and monitor disk usage. Existing full-chain
snapshots still have their separate 30-day retention; not every option-chain row
is duplicated indefinitely by this feature.

Startup copies retained legacy notifications into the archive with unknown rule
version. It does not manufacture old exact text, delivery times, API IDs or candles.
Existing older preserved snapshots remain separate evidence.

## Delivery semantics and failures

The exact request content is persisted before a send. If that write fails, the
send is withheld and an audit error is exposed. Disabled/missing-configuration
sends are recorded as skipped. A successful API response persists accepted status,
server timestamp and message ID; acknowledgement timestamp is measured locally.

Telegram's Message.date is its sent timestamp in Unix seconds, not a read receipt:
[official Telegram Message documentation](https://core.telegram.org/bots/api#message).
Local attempt/acknowledgement clocks have finer resolution but require correct
server time. They do not establish device receipt time either.

Timeouts are `transport_outcome_unknown`, not confirmed non-delivery. A crash or
database failure after sending may leave `attempt_started`; never infer success
or failure from that state or automatically resend. Raw exception strings, API
error descriptions, chat/user objects and credentials are not stored. Alerts are
not retried automatically. No additional daily/weekly Telegram sends were added.

## Review UI and API

Alerts → **Open performance review**. Select one day, seven days or 31 days, an
ending IST date, and daily or Monday-based weekly grouping. The private API is
`GET /api/v1/alert-performance?days=7&group=day&end=YYYY-MM-DD` (1–31 days).
It reads the full archive, independently of the feed's latest-50 restriction.

The primary displayed diagnostic is 15-minute index movement; details include
5/15/30/60m coverage and median directional returns. Rows separate symbol, event
kind, direction and rule fingerprint. Legacy unknown versions stay separate.

Only explicitly directional indicator events, confirmed setups and directional
pattern/candle events are eligible. Commentary/WAIT/invalidation/unclassified
events are not silently transformed into entry predictions. Even eligible events
are observations rather than recommendations.

Reference is the first complete-minute open at/after local API acknowledgement.
Only that minute and subsequent closed bars contribute. Horizons require complete
contiguous same-session 1m coverage; unfinished outcomes, session boundaries,
missing candles and unknown delivery times remain distinct, with null percentages.
Returns are index-price diagnostics, not realizable entries or option P&L. Full
OHLC permits excursion calculation; no intrabar barrier ordering is invented.

“Positive directional move” is not a win rate. It includes tiny positive changes,
does not subtract costs, and counts correlated alerts individually. The UI always
states **Reliability: Not established**. Matched baselines, episode-level inference,
confidence calibration, meaningful effect thresholds and chronological holdout
remain research stages in ALERT_RETROSPECTIVE_PLAN.md; this release does not
present naive percentages as a trust score or change trading/alert rules.

The earlier sampled-price pilot is separately documented in
ALERT_RETROSPECTIVE_20261002.md and is not merged into exact-timing UI metrics.

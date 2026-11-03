# Shadow stream session-quality report

The cloud recorder samples the existing Dhan shadow stream every30seconds on
weekdays between09:15 and15:30IST. No additional WebSocket or broker request is
opened by recording. It does not change alerts, place orders or promote the feed.

Report: `/api/v1/stream-quality`, optionally `?day=2026-10-12`.
Unsupported providers return an unavailable response. Invalid date queries are
validated by FastAPI. Archive failures return503 without raw exception details.

Data persists in `stream-quality.sqlite3` alongside the existing snapshot database
on the data volume. Samples are retained30days. Each day/30second slot is stored
once, with a process-run ID and explicit safe fields. On restart, existing samples
are preserved; missing slots are not filled with guessed values.

Interpretation:

- Coverage is recorded slots / elapsed scheduled slots. Time before deployment
  and process downtime remain missing, not healthy.
- Connected/fresh percentages use recorded samples only. They are not continuous
  uptime estimates. Both coverage and health percentages must be reviewed.
- Longest missing period measures unsampled slots, not proven feed downtime.
- Process-run counter maxima allow restart-aware reconnect/invalid packet totals;
  counters can include events earlier in the observed process's lifetime.
- REST comparisons are included only when received within15seconds; repeated
  comparison timestamps are deduplicated. Differences are per-unit price points
  across contracts and unequal receive times, not execution cost or an accuracy score.
- Weekday hours are a configured observation schedule, not a verified exchange
  holiday/special-session calendar.
- Promotion always remains NOT ASSESSED. A partial session does not establish
  full-session reliability or strategy profitability.

253 backend tests pass, including persistence across restarts, missing slots,
duplicate slots, stale comparisons, failure isolation and secret-free records.
No frontend changes; this release exposes a private JSON report.

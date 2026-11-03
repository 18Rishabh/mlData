# Beginner-friendly index alerts

**Current details layout:** `index-tables-v1`, deployed 4 November 2026 IST, uses
native rich-message comparison tables and collapsible advanced Greeks. The
initial `index-beginner-v2` record below documents the earlier same-day release;
the table upgrade is recorded at the end.

Deployed to Oracle on 4 November 2026 IST. New combined level/setup index alerts
use formatter `index-beginner-v2`. This updates presentation, without changing
entry eligibility, closed-bar gates, alert frequency, delivery retries or order
execution. Existing historical Telegram messages keep their original text.

## Reading order

1. **Status:** yellow WAIT, green CE watch, red PE watch, or grey cancelled setup.
   Text labels explain the state; colour alone does not carry meaning. A watch
   is for review, not BUY NOW. Unknown signals are shown as WAIT.
2. **Time and index close:** explicit completed 5-minute candle, date and IST time.
3. **Why:** a short explanation of the existing blockers, including missing IV
   comparisons when relevant. Fifteen-minute direction remains separate from
   entry eligibility.
4. **Option-risk warning:** rapid call/put IV changes remain visible without
   expanding technical detail. They do not become directional signals.
5. **Next step:** one clear action to review or wait, without assuming the user's
   existing position, stop or entry.
6. **Nearby levels:** labelled support below/resistance above, nearest first,
   with point distances from the completed close. Invalid/wrong-side references
   are excluded. Missing levels remain unknown, not unlimited room. This replaces
   the fixed-width ASCII price map.
7. **One expandable technical panel:** trend explanation and DEMA/ADX/RSI/ATR,
   IV/Greeks and available indicative quotes, IV-only sensitivity, highest OI,
   recent option activity and level tests. Data stays beside its explanation.

OI counts no longer show meaningless trailing decimals. Changes show their
sign, snapshot/expiry details stay explicit, and time-unit/update-time limits
remain beside the affected data. Greeks and IV estimates are not profit forecasts.

## Interactive controls

The existing technical-alert bot now supplies three working URL buttons:

- **Index chart:** opens the exact NIFTY/BANKNIFTY/SENSEX Overview.
- **Options & risk:** opens that same index's Options view.
- **Explain this alert:** opens the Learn page's seven expandable explanations
  for WAIT, directional watches, cancellation, levels, trend, option risk and OI.

Only allowlisted symbols/pages are accepted by initial dashboard navigation;
unknown values fall back to NIFTY/Overview. These buttons open a newly refreshed
dashboard, not a replay of the old alert. Existing private-dashboard access is
still required. URL buttons do not send commands, place orders or start a
second Telegram update poller.

Telegram's [Bot API](https://core.telegram.org/bots/api#formatting-options)
supports expandable HTML quotations; the initial release used standard
`sendMessage` HTML. The current combined-index alert uses `sendRichMessage` for
native tables. The chart button uses the documented primary button style.
Client themes/versions control exact colours, collapsed previews and layout;
arbitrary webpage CSS is not embedded in Telegram messages.

## Bounds and verification

HTML values are escaped. Numeric values must be finite; missing values remain
Unavailable while real zeroes display as zero. The formatter budgets by rendered
UTF16 units, retaining complete technical blocks rather than cutting HTML or
entities. The message stays within 4000 units; omitted optional blocks point to
the dashboard. It emits only one expandable quotation.

Validation: 321 backend tests, including 15 Telegram-specific tests, and 85 frontend
rendering cases passed. The new tests cover verdict separation, cancellation,
actual-side/nearest levels, signed changes, escaping, Unicode limits, immutable
input, safe link origins and real index-specific destinations. Production build
passed with the existing chunk-size warning. Audit rule manifests now include
the new formatter module.

Offline supplied-example preview: 3064 rendered UTF16 units. Its browser mock
starts collapsed, expands to show the Greeks/activity and has no horizontal
overflow at 390px and 1366px. This is a browser approximation, not a Telegram
client screenshot. No synthetic alert was sent.

## Deployment

Six files installed: three Python files and three built frontend files. Backup:
`/opt/index-desk/releases/index-alerts-20261103T191947Z`.

Verified hashes, environment bytes/permissions, unrelated sources and existing
SQLite identities. Health OK; news and context workers running, broker renewal
owner true and persistence pending false. Cloud-side offline formatting verified
the version, rendered length, three buttons and inclusion in the audit manifest.

Opened the deployed private dashboard using the exact guide and Options URLs:
both selected SENSEX correctly; the guide was present, Options was the active
page, and 390px layouts had no horizontal overflow. No actual phone receipt of
this new formatter has been observed; the next eligible real alert will use it.

## Native table upgrade: 4 November 2026 IST

Review of the supplied expanded message found repeated Call/Put labels, several
metrics on one line, interleaved definitions and raw second counts. The revised
details use four numbered questions, six compact tables and explanations placed
after each comparison:

1. **Is the trend clear?** DEMA line/level/role table, followed by a separate
   strength/momentum/range table and one plain-language interpretation.
2. **What can change the option price?** Call and Put columns for strike, IV,
   IV change and IV-only sensitivity. Advanced Greeks have their own nested
   collapsible comparison and definitions. Available indicative quote data
   adds a small table. Snapshot receipt times remain separate from verified
   exchange contract-update times.
3. **Where are positions concentrated?** Side/strike/OI rows, with expiry and
   the warning that positions do not identify buying/writing or guarantee levels.
4. **What changed?** Call/Put columns for premium, OI, IV, volume and activity
   pace, with the exact comparison window and readable duration such as 5m 58s.

All tables have at most three columns. `—` means unavailable, not zero; genuine
zeroes remain numeric. Signed changes and Greek precision are retained. Distinct
or duplicate contracts are not silently combined. Each section displays the
strikes relevant to its own data. The top decision, urgent IV warnings, next
step, reference levels and three URL buttons are unchanged.

The official [rich-message API](https://core.telegram.org/bots/api#rich-messages)
documents tables and collapsible content. A cloud capability probe submitted an
empty request with no chat or message: HTTP 400 confirmed the method was
recognised, and no message could be sent. This avoids placing unsupported
table/pre entities inside a standard expandable quotation.

Combined-index alerts now select `sendRichMessage`; other alert types retain
`sendMessage`. Exact content is still saved before network I/O. A timeout is
recorded as unknown, with no retry or automatic transport fallback. Message
acknowledgement handling continues to retain only approved API metadata, not
credentials, chat/user objects or raw errors.

The original plain formatter remains available for historical tooling, with its
4000 rendered UTF16 limit. Rich messages instead keep complete sections within
30KB HTML and 12000 rendered UTF16 units, below the documented rich-message
limit. This allows the activity comparison to remain complete. The supplied
sample is 6378 UTF8 bytes with six tables; no numbers are truncated mid-row.

Validation: 326 backend tests passed, including rich HTML structure, equal table
column counts, missing/zero/sign handling, escaping, duplicate-side contracts,
legacy transport compatibility and durable rich-send timeout auditing. The
backend-only release did not change frontend assets; prior 85 rendering checks
remain applicable. Browser preview tested at 360px/390px and 1366px without
horizontal or table overflow, including the expanded advanced table. Browser
styling approximates Telegram; actual client appearance is not yet observed.

Four Python files deployed, backup:
`/opt/index-desk/releases/index-tables-20261103T193406Z`.
Cloud offline formatting verified version, method, six tables, size and audit
manifest. Hashes/environment/existing data preserved; health OK, news/context
workers running, renewal owner true and persistence pending false. No synthetic
Telegram alert, broker rotation, new bot or order execution. Next eligible
combined index alerts use the table layout.

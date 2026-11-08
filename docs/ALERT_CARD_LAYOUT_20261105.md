# Readable recorded-alert cards

Implemented and deployed 5 November 2026 IST. Production release backup:
`/opt/index-desk/releases/alert-cards-20261104T185551Z` (UTC timestamp).

The supplied SENSEX screenshot showed five structured DEMA observations rendered
as one semicolon-separated message. A read-only production notification inspection
confirmed that the saved event already contains separate timeframe, reference,
state and level fields. This change uses those fields; it does not parse the
message into invented market facts or change the backend alert.

## New reading order

1. Index symbol, timestamp, recorded-snapshot label and read status.
2. Option assessment at alert time, where supplied, including WAIT with its reason.
3. Separate 5-minute and 15-minute sections, each with a short factual summary and
   a three-column table: reference, what happened, reference level.
4. Expandable event definitions, reference-level cards and a visible next check.
5. Original unmodified message, recorded market context and archived Greeks/IV
   under details. Delivery/read controls remain.

For the screenshot's example, the 5-minute section says price closed above three
references; the 15-minute section says moves below two references did not hold.
The recorded option assessment remains WAIT. No trend alignment, follow-through
or trade eligibility is inferred from the number of upward observations.

| Recorded state | Display label | Meaning |
| --- | --- | --- |
| CLOSED ABOVE | Closed above | Buffered close above the reference; follow-through not established |
| CLOSED BELOW | Closed below | Buffered close below the reference; follow-through not established |
| FAILED BREAK BELOW | Returned above | Earlier close below did not hold; price returned above |
| FAILED BREAK ABOVE | Returned below | Earlier close above did not hold; price returned below |
| REJECTED TEST ABOVE | Test rejected | Wick reached the prior known line; close stayed below |
| HELD TEST BELOW | Test held | Wick reached the prior known line; close stayed above |

The return direction is particularly important: FAILED BREAK BELOW is not displayed
as a bearish break. Colours/arrows describe the side of the reference, never an
entry recommendation. Unknown states stay neutral with the original label; missing
levels show Unavailable and genuine zero remains zero. Prices retain two decimals.

Other alert types use the same readable card header and footer. Available setup
trigger/invalidation and market-context phase/confidence appear in labelled fact
tiles. Pattern evidence, next checks, invalidation and experimental warnings remain
available in a distinct section. Long legacy observations retain their full message
under details rather than manufacturing a structured interpretation. Archived Greek
sections are labelled at alert time; other uses retain their current default label.

Code: [AlertCard](../frontend/src/AlertCard.jsx),
[presentation mappings](../frontend/src/alertPresentation.mjs),
[card styling](../frontend/src/alertCards.css) and
[notification integration](../frontend/src/Notifications.jsx).

## Verification

- 55 frontend unit tests and 110 SSR cases passed.
- Production build passed, retaining the existing large-chunk warning. Ignored
  build output preserves the existing generated frontend directory. Final assets:
  `index-InzdJwup.js`, `index-C0DWPQyq.css`.
- Headless Chrome checks passed at 1366, 390 and 320px: the five supplied
  observations stay in two timeframes, failed-break meaning, original message,
  disclosure keyboard/pointer interactions, missing-versus-zero, escaped labels,
  retained pattern warnings, index filter and local Mark read behavior.
- No horizontal page or table scrolling, uncaught runtime errors, external requests
  or mutating API requests occurred in those checks. All APIs were intercepted.
- Desktop and phone card screenshots inspected. The sticky navigation is hidden
  only during isolated card screenshots to avoid capture overlap; application
  navigation behavior is unchanged.

Reproduce with Playwright/Chromium available:

```text
node frontend/tests/alert-card-browser.mjs
```

The script starts/closes an isolated loopback Vite server. Optional
`PLAYWRIGHT_MODULE` and `CHROME_PATH` identify installed tools. Ignored screenshots
and safe results are under `.verification/alert-card-browser`.

This is a frontend presentation change. No alert conditions, freshness checks,
cooldowns, stored observations, market calculations, Telegram formatting/sending,
credentials or renewal ownership changed. Backend/paper suites
were not rerun. The initial production inspection read cached notifications only;
it did not force a broker request or send a message.

## Deployment verification

User explicitly requested deployment. Revalidated 55 frontend tests, 110 SSR cases
and the build, then matched the prior workspace release before applying three
current HTML-referenced frontend files. Immutable assets were published before
atomic HTML replacement; old assets and a private release backup were retained.
Backend source, private environment bytes/ownership/permissions/inode, existing
SQLite identities and service identity were preserved. No backend restart occurred.
Source and HTTP-served page/asset hashes matched the release.

The actual saved SENSEX LEVEL WATCH on the private production Alerts page was
verified: two timeframe sections, five rows, two Returned above labels, WAIT at
alert time and preserved original message. All passed no page/table horizontal
overflow at 1366, 390 and 320px. Explanations and original-message disclosures
opened by keyboard. The first shared-browser pointer click timed out waiting for
a stable target; local pointer checks had already passed, and production keyboard
interaction succeeded. No successful production pointer check is claimed.

Final read-only postflight after browser testing: health OK, service active,
news/context workers running, sole renewal owner/enabled true, persistence pending
false and failure kind null. Existing Telegram messages and all signal rules are
unchanged; no synthetic message, credential edit, forced broker request, commit
or GitHub push occurred. These checks validate presentation, not live-market
freshness or profitability.

Ignored release runner/results: `.verification/deploy_alert_cards_20261105.py`,
`.verification/alert-cards-deploy-result-20261105.json` and
`.verification/alert-cards-postflight-20261105.json`.

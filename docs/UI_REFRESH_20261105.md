# Page-by-page UI refresh

Implemented and deployed 5 November 2026 IST. Current production release backup:
`/opt/index-desk/releases/workspace-ui-20261104T183751Z` (UTC release timestamp).

## Design

Each of the eight workspaces now has a consistent header, a section icon, an
accent colour, an explicit scope label and a short reading order. Colours identify
sections; they do not imply a trading recommendation. Status, direction and
missing values retain written labels rather than relying on colour alone.

Selected-index pages show NIFTY/BANKNIFTY/SENSEX with NSE/BSE identity. News,
Alerts, Learn and Research explicitly describe their broader scope instead of
implying the top ticker filters them. The imported report determines a research
study's index. Quote headers retain snapshot/simulated/paused status; this change
does not establish data freshness independently of the existing application gate.

The Guided view preference controls reading-guide visibility. Desktop guides
include short explanations. Phones use three compact numbered links so useful
content remains within reach. Links scroll to and focus the actual section;
relevant collapsed details open. Existing direct alert-guide links still work.

## Page priorities

| Page | Start with | Next |
| --- | --- | --- |
| Overview | Index snapshot and input status | Market evidence, chart/setups, then changes observed on this page |
| Options | Selected index, expiry and positioning | Risk/liquidity, then ATM call/put chain comparison |
| News | Original publication time/source and headline relevance | Focus tabs and optional dated EOD context |
| Context | Available price evidence | Separate valuation card with its missing-data boundary |
| History | Seven completed sessions, excluding today | Recorded setup journal and coverage |
| Alerts | Recorded changes and filters, now before operational cards in DOM order | Monitoring status, delivery and browser sound |
| Learn | Reading routine | Expand the term or alert explanation needed |
| Research (navigation: Paper Trading) | Import a local JSON report, now before prospective plans | Coverage and outcomes, then recorded plan review |

Research study outcomes now have an accessible desktop comparison table with
captions and row/column headers. Phones retain readable cards. Directional
movement uses signed values and restrained positive/negative colour; unavailable
values remain explicit. The report's synthetic/imported-data warning and original
limitations remain. Existing paper-account reports continue to import.

File import has a prominent upload area, size/type guidance and a browser-local
privacy explanation. Tables, section headings, news cards, badges and navigation
have a consistent dark navy treatment and visible focus states. Secondary page
headings are visually consolidated under the shared page header; component
descriptions remain. No dependencies, live calculations, freshness thresholds,
strategy rules, alert policies, cloud environment or delivery settings changed.

## Verification

- 51 frontend unit tests and 97 SSR cases passed.
- Production build passed; the existing large-chunk warning remains. Output is
  ignored verification data, preserving the prior generated frontend directory.
- New browser checks covered all eight pages at 1366, 390 and 320px: 24 page/width
  combinations, valid unique jump targets, focused destinations, correct shared
  scope, guide toggle, desktop table/mobile cards and no page overflow.
- Existing browser checks passed at all three widths: chart controls/crosshair,
  emulated touch, legacy report imports, errors, details and missing baseline.
  An outdated ambiguous primary-chart locator was scoped to the primary chart,
  because the application already contains a second DEMA chart.
- Index-study import checks passed at all three widths: real browser file import,
  escaped dataset labels, null-versus-zero values and invalid-import clearing.
- Desktop and phone screenshots were inspected. Browser tests used intercepted
  offline APIs, with no external or mutating API requests and no uncaught runtime
  errors. The existing synthetic mock expiry can produce duplicate-key warnings
  in the options fixture; this is not a live provider validation.

Relevant code: [page guides](../frontend/src/PageGuide.jsx),
[workspace styling](../frontend/src/workspace.css),
[page composition](../frontend/src/main.jsx),
[study table/cards](../frontend/src/IndexStudy.jsx).

Reproduce the new checks with Playwright/Chromium available:

```text
node frontend/tests/workspace-browser.mjs
```

First generate the existing offline mock fixture, if absent:

```text
backend/.venv/Scripts/python.exe -B frontend/tests/browser-fixture.py
```

Optional `PLAYWRIGHT_MODULE` and `CHROME_PATH` identify installed tools. The check
starts/closes a loopback Vite server. Ignored screenshots and results are saved
under `.verification/workspace-browser`. Physical-device, native Safari and live
market-hours verification remain separate. Production visual/interaction checks
are recorded below.

## Deployment and production testing

User explicitly requested deployment and testing. Revalidated 51 frontend tests,
97 SSR cases and the production build. The three-file frontend release selected
only assets referenced by the current HTML, excluding older verification builds.
Published immutable assets before atomically replacing HTML; retained old assets
for open tabs and a private release backup for rollback. JS `index-agUiESJ5.js`,
CSS `index-C25VG-u6.css`.

Preflight matched the reviewed index-study release. Local HTTP page/asset hashes
matched the new build after publication. Backend source hashes, environment
bytes/ownership/permissions/inode, existing SQLite identities and service identity
were preserved. The backend was not restarted. Final read-only postflight after
browser testing: health OK, service active, news/context workers running, cloud
renewal owner/enabled true, persistence pending false, failure kind null.

The shared private production browser verified all eight page headings and guide
targets at 1366px, with zero uncaught runtime errors during that check. At 390px
and 320px, all eight pages passed actual bottom-nav/More navigation and every
reading-guide link focused its destination. No horizontal page overflow was
observed at any of the 24 page/width combinations. The reading-guide toggle and
study explanation disclosure worked.

A synthetic report was selected through the actual file picker on the production
page. The desktop comparison table was visible at 1366px; phone cards replaced it
at 390px/320px. All three had no horizontal overflow. The report stayed local to
the browser and was explicitly labelled synthetic. This validates the viewer,
not real historical results or fresh market data. Navigation aborts outstanding
read requests when leaving a page as designed. No synthetic Telegram message,
environment change, token rotation, backend deployment or GitHub push occurred.

Ignored deployment records: `.verification/deploy_workspace_ui_20261105.py`,
`.verification/workspace-ui-deploy-result-20261105.json` and
`.verification/workspace-ui-postflight-20261105.json`.

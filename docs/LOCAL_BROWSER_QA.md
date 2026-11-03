# Local browser checks

Completed 22 September 2026 using headless installed Chrome and Playwright.
Widths: laptop 1366x900; mobile emulation 390x844 and 320x740.
All three passed. Screenshots were inspected as well as automated assertions.

The test uses synthetic data only, from a fixed 315-minute mock session. All API
requests are intercepted. Unknown APIs return a controlled offline error. No broker,
renewal, notifications delivery or production connection is needed. The synthetic
report is labelled clearly and never represents real strategy performance.

Coverage: chart canvas, populated EMA values, overlay controls, desktop crosshair,
mobile touch-and-hold, timeframe reset, paper navigation/file inputs, invalid and
oversized imports, missing baseline, keyboard-expanded details, mobile trade cards,
no horizontal page overflow, no runtime errors or mutating API requests.

## Reproduce

1. Run `backend/.venv/Scripts/python.exe -B frontend/tests/browser-fixture.py`.
2. Start Vite from frontend on loopback port 5173.
3. Run `node frontend/tests/browser-check.mjs` from the repository root.
   Playwright must be available. Optionally set PLAYWRIGHT_MODULE to its absolute
   file URL, CHROME_PATH to an installed Chrome executable, and UI_URL to the local
   Vite URL. These settings contain no credentials. No project dependencies changed.
4. Read `.verification/browser/results.json` and screenshots in that directory.

This session used the preinstalled Playwright in the Codex Node runtime and installed
Google Chrome. The Vite dev server was started with `--host 127.0.0.1`.

The tests simulate touch in Chromium. They do not certify physical mobile devices,
Safari, a native file-picker dialog, broker feed freshness or production deployment.
The regular local UI still needs the configured API for market views; the synthetic
fixture is injected only into the isolated automated browser context.

Indicator extension checks: browser-check.mjs also toggles EMA30 and oscillator
panes. option-chart-browser.mjs uses the same Playwright/Chrome environment and
UI_URL; verifies exact-option CE/PE switching and overflow at 1366/390/320 widths
with intercepted synthetic responses. It does not verify broker entitlement.

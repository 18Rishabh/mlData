# External app review, 2026-11-10

Snapshot review written by another assistant session while the market was closed (provisional 35/100, with about 36
points unverified). Start with 07_scorecard.md and 08_IMPROVEMENTS.md.

Status of its findings after follow-up the same day (details in docs/SESSION_HANDOFF.md, "review follow-up, Batch A"):
- P0-1 failing tests / oversize Telegram text: reviewed mid-change; fixed before commit (suite green; Telegram trims
  details to 3,900 visible characters).
- P0-2 no invalidation next to CE/PE WATCH: done (trigger, cancel level, next level, break-even on Overview and panel).
- P1-2 lot sizes: checked against Dhan's master (NIFTY 65, BANKNIFTY 30, SENSEX 20, SENSEX 25 from Jan 2027);
  break-even now uses the contract's own lot.
- P1-4 holiday calendar: market status now calendar-aware on the decision screen.
- P1-5 expiry-day warning: on the Overview; scheduled-event calendar still open.
- P1-6 live freshness sign-off, P1-3 volume confirmation, P2 items: open.

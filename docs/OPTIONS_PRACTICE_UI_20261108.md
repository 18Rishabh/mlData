# Persistent synthetic practice UI and API

Implemented locally on 8 November 2026. Not deployed. The current production release
remains decision-ledger-20261107T184607Z.

The CE/PE lab now contains **Persistent practice account**, below the existing
scenario simulator. It is explicitly fabricated practice, separate from market
recording, live decisions and the existing server paper account.

## User flow

1. Review the scenario form's virtual capital, loss limits and illustrative costs.
2. Accept the separate saved-practice acknowledgement and create an account.
3. Select NIFTY, BANKNIFTY or SENSEX, CE/PE and explicit premium stop/target.
4. Reserve a sample entry, then advance a normal sample to simulate a later fill.
5. Explore high/low prices, a missing bid or a monitoring gap. Watch cash, position,
   remaining loss budget, latest event and closed-trade history.
6. Reload to recover the same account. Verify/download history to export a replay-
   checked synthetic journal. Changing the simulator form does not alter a saved account.

Every step uses a fixed virtual session and advances three simulated seconds. Sample
bid/ask pairs are 119/120, 160/161 and 80/81; lot size 25 and tick 0.05 are fabricated
for every index. High/low samples may not reach custom target/stop values. Dates,
prices, fills, liquidity and costs are not market evidence. HOLD/EXIT_PENDING are
recorded simulation states, not current advice.

## Integration and safeguards

- Four endpoints: GET `/api/v1/options-practice`, POST `/create`, POST `/step`,
  and GET `/export` under that prefix.
- The service object is configured next to the snapshot database as
  `synthetic-options-practice.sqlite3`. Construction and status reads do not create
  storage, accounts or workers. No snapshot path means the API reports unavailable.
- The first explicit create initializes the isolated ledger. There is one account,
  up to 256 commands; no reset/delete/automatic rollover route. Existing assumptions
  cannot be replaced by another create request. Session capacity and entry/loss limits
  remain enforced; this is a bounded prototype, not continuous paper trading.
- Writes require same-origin and X-Desk-Paper headers, explicit acceptance, bounded
  8 KiB JSON and strict fields. Inputs never contain database paths or arbitrary quotes.
- Revision conflicts return 409; ambiguous failures disable further UI steps until
  reload. The UI takes an existing contract identity from the saved position/reservation.
- Export verifies replay before download and labels the result as reproducibility,
  not authenticated market evidence. No broker, scheduler or messaging integration.

## Tests and review

511 backend tests passed, including five API tests for the complete flow, restart,
origin/body/acceptance checks, duplicate create/step requests, conflicts, missing
quotes and unresolved gaps. 81 frontend helper tests and 163 SSR cases passed.

A real local FastAPI server with a temporary database and Vite/Chromium exercised
three end-to-end flows at 1366/390/320px, one for each index. It checked no writes on
page load, explicit creation, reservation/fill/close, persisted custom stop/target
after reload, verified JSON downloads, other-client revision conflicts and recovery,
runtime errors and horizontal overflow. Mobile screenshot inspected. Final production
build passed with the existing large-chunk advisory.

Evidence: [test logs and browser results](../audit/practice-20261108/). No production
account was created, no deployment was attempted and no live recommendation enabled.

Next: release this scoped practice integration after production preflight, then
continue real-contract/time qualification independently from these synthetic results.

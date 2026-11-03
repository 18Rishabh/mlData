# NIFTY / SENSEX option-replay readiness - 6 October 2026

Status: strict historical fill validation is NOT READY. No live trade recommendation.
Checked cloud archive read-only starting 19:44:46 IST. No broker requests, source
changes, credentials, token renewal or database writes were performed by the audit.

| Archive measure | NIFTY | SENSEX |
| --- | ---: | ---: |
| Retained chain snapshots | 3,758 | 3,758 |
| Snapshots with bid/ask fields present | 3,370 | 3,370 |
| Snapshots with paired contract IDs present | 3,370 | 3,370 |
| Snapshots with chain source timestamp | 0 | 0 |
| Undecodable snapshots | 0 | 0 |

Coverage spans 18 September through 6 October; this is not proof of complete sessions.
Latest receipts: NIFTY 6 October 15:29:04 IST; SENSEX 15:29:01 IST. Presence counts
above do not establish positive quotes, adequate quantity, matched historical lots,
exchange quote freshness, or a fill. They came from the original presence audit.
The locally strengthened audit additionally measures valid same-leg quotes,
identity, integer lot size and IST session coverage; its new fields have unit tests
but were not rerun across the full production archive in this turn.

Safe aggregate evidence: .verification/planning-archive-audit-20261006.json.
Read-only orchestration: .verification/audit_planning_archives.py.

## Why actual option profit cannot yet be claimed

The official Dhan option-chain schema provides security IDs, top bid/ask and
quantities, but does not document a separate timestamp for those quotes. Live Full
packets document last-trade time; that is not the same as book time. Source absence
is therefore not fixed by copying receipt time or merely switching to WebSocket.
- https://dhanhq.co/docs/v2/option-chain/
- https://dhanhq.co/docs/v2/live-market-feed/

Minute snapshots cannot determine whether a stop or target was reached first between
observations. Today's contract master cannot validate past lot sizes by backdating.
Underlying-direction accuracy is not option profitability. The existing paper engine
is tested infrastructure, not evidence the proposed CE/PE strategy works.

## Next executable research stages

1. Sampled-price diagnostic, explicitly separate from strict fills: use a frozen
   setup definition, signal availability times, and exact contract ID/expiry/strike/
   side; select the first recorded ask after signal availability and subsequent bids.
   Label all prices as observed samples, not trades or guaranteed exits. No within-
   minute stop/target claims. Missing contract, quote, baseline or observation remains
   unavailable. Report overlapping episodes separately. Without dated lot metadata,
   report per-unit movement only, never invented rupee account performance.
2. Freeze parameters and declare transaction-cost/slippage sensitivity before seeing
   results. INR100000 capital, INR3000 planned per-trade risk and INR5000 daily limit
   remain shared across NIFTY/SENSEX; no recycling daily loss allowance using winners.
   Actual tax/fee estimates and option stop rules still need to be specified.
3. Record future decisions prospectively: exact immutable setup, rule version,
   availability timestamp, selected contract, dated lot metadata, quote receipt/source
   fields, budget inputs, and every cancellation/exit. Keep simulation separate from
   production market-alert performance. No execution or invented book timestamp.
4. Evaluate disjoint development/holdout sessions and forward paper sessions, using
   actual contract observations and explicit limitations. Measure net cost-sensitive
   outcomes, missing exits, drawdown and coverage. Do not promote watch labels to buy
   advice simply because a small sample has positive returns.
5. Overnight needs a separate frozen daily/hourly setup, event calendar, expiry
   horizon and gap-risk evaluation. It stays WAIT; intraday results cannot validate it.

## Work completed this turn

Extended research/paper/archive_audit.py with same-leg positive bid/ask/quantity,
contract identity, lot-size presence, aware receipt-time and IST session counts.
Added regression coverage for crossed books, missing identities, invalid receipt time
and IST date boundaries. All 42 offline paper-research tests pass. No production
release: the deployed NIFTY/SENSEX planning and Telegram behavior remain unchanged.

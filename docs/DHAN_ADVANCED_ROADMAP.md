# Advanced decision support for Index Desk

Research date: 22 September 2026. Proposals only; no new application implementation,
installation, authenticated broker request, credential change or deployment.

## Evidence

The submitted URL combined four addresses. Reviewed them separately. The new
https://docs.dhanhq.co/mcp/, /skills/ and /api/v2/ routes, including MCP installation
and tools links, returned identical landing content in the research tool. The
https://dhanhq.co/ homepage failed retrieval. Detailed claims were checked against
the official v2 documentation and dhan-oss repository below. MCP tool-level access,
account entitlements and real-market feed coverage have not been validated.

Existing application already retains bid/ask, quantities, contract IDs and Greeks,
and has closed-bar setups, freshness gating, same-contract comparisons, a journal
and Telegram alerts. The earlier DHAN_CAPABILITY_REVIEW.md describes an older
point-in-time implementation; its claim that bid/ask fields are dropped is superseded.
The compact UI from the preceding task remains local and undeployed.

## Proposed products, in priority order

1. Options risk and contract comparison. Extend existing liquidity view to compare
   nearby strikes and expiries by valid spread, displayed quantity, volume, OI and
   delta. Avoid one opaque best-option score. Add expiry payoff and pre-expiry
   scenarios for spot movement, elapsed time and IV change. Show lot-adjusted cash
   amounts, fees assumptions, bid/ask costs and model limitations. Missing values
   cannot rank as zero. Match contract IDs and validate expiry/lot sizes before use.
   A spot invalidation level is not an option-premium stop. IV percentile requires
   a comparable historical series; it is not available from one chain snapshot.
2. Setup outcome lab. Extend journal with 15/30/60-minute and session-end underlying
   moves, maximum favorable/adverse movement and time to invalidation. These are
   observed paths, not trade returns. Define paper entries, exits and ambiguity rules
   before computing strategy statistics. Show sample count, costs, drawdown and
   out-of-sample periods. Rolling ATM history changes contracts; never treat it as a
   held option. Record missing coverage and avoid hindsight in pivot availability.
3. Futures confirmation. Resolve the actual near-month contract and show its own
   VWAP, volume relative to the same time in prior sessions, OI change and spot/futures
   basis. Handle expiry/roll boundaries. Present alignment/conflict with spot setups,
   without changing alert eligibility initially. Price/OI combinations are descriptive
   and do not reveal who initiated a position. Futures volume is not spot-index volume.
4. Constituent breadth and stock watchlist. Build a validated instrument registry and
   dated constituent universe. Show advances/declines, percent above VWAP, relative
   strength and sector participation with fresh/total coverage counts. Weighted index
   contribution needs separately sourced dated weights. Link existing news symbols
   to securities; price reaction after news does not prove causation.
5. Streaming transport. One bounded cloud WebSocket subscription for selected indices,
   futures and option contracts, with reconnect/backoff, gap backfill, timestamps and
   token-rotation recovery. Browser receives sanitized app events, never broker tokens.
   Keep closed-bar confirmation rules intact. Measure latency and resource cost; this
   is faster delivery rather than proof of better signals.
6. Evidence-based assistant. Explain the app's timestamped snapshots, evidence,
   conflicts and missing inputs in plain language. Example: why was this setup
   invalidated, and what changed since the previous close? Use deterministic
   calculations and cite stored observations. Start with application read-only tools;
   direct Dhan MCP requires inspection of actual scopes/tool permissions. An LLM must
   not invent values or replace the deterministic alert engine.

Later: optional read-only position exposure, multi-leg scenarios and a 20-level
book for selected NSE contracts. Skip broad 200-level recording until usefulness,
entitlement, retention and small-server capacity are measured. Visible depth can
change or disappear and does not establish hidden liquidity or institutional intent.

## Delivery sequence and validation

Foundation: observe successful automatic cloud renewal and persistence; inspect
sanitized data-plan status before promising new feeds. Renewal remains unverified
from the preceding turn; this research did not recheck production.

First release: contract comparison and risk scenarios using existing normalized
fields plus validated contract metadata. Test missing/crossed quotes, stale gating,
lot sizing, expiry changes and payoff arithmetic. Validate live samples separately.
Second release: outcome lab and persisted comparable contract observations.
Third release: instrument registry, futures context and breadth, then bounded streams.
Keep experimental context separate from existing alerts until evaluation supports
an explicit rule change. No order execution in the proposed scope.

## Sources and limits

- Option chains, Greeks, bid/ask, expiry list: https://dhanhq.co/docs/v2/option-chain/
- Quotes, volume, VWAP, five-level depth: https://dhanhq.co/docs/v2/market-quote/
- Security/contract metadata: https://dhanhq.co/docs/v2/instruments/
- Daily/intraday candles and derivative OI: https://dhanhq.co/docs/v2/historical-data/
- Rolling expired options: https://dhanhq.co/docs/v2/expired-options-data/
- Binary WebSocket feeds: https://dhanhq.co/docs/v2/live-market-feed/
- 20/200-level books (NSE equity/derivatives only): https://dhanhq.co/docs/v2/full-market-depth/
- Account holdings/positions: https://dhanhq.co/docs/v2/portfolio/
- Profile data-plan status and authentication: https://dhanhq.co/docs/v2/authentication/
- API limits: https://dhanhq.co/docs/v2/
- MCP overview: https://docs.dhanhq.co/mcp/
- Official skills/examples: https://github.com/dhan-oss/dhanhq-skills
- ScanX access limitation: https://raw.githubusercontent.com/dhan-oss/dhanhq-skills/main/skills/dhanhq/references/scanx-data.md

Data APIs require an active data plan according to the official skills repository;
free trading APIs do not establish free data access. No current price or additional
subscription is assumed. Skills provide instructions/examples, not extra market data.
ScanX reference says there is no documented public API; automated fundamentals or
fair-value estimates need a separately validated source and dated assumptions.

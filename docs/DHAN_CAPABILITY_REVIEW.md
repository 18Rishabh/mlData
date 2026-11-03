# Dhan capability review for Index Desk

Reviewed 22 September 2026. Research only: no packages installed, broker requests made, credentials changed or features deployed during this review.

## Evidence and scope

The requested [new documentation site](https://docs.dhanhq.co/) and [skills section](https://docs.dhanhq.co/skills/) returned the same landing-page content through the research tool, including when opening several deeper routes. Detailed claims below were cross-checked against the linked official Dhan v2 documentation and official dhan-oss skills repository. This is a capability review, not verification of every endpoint or the account's entitlements.

Inspected local provider, auth, normalized models and session handoff. Existing app uses REST quotes, chains, candles and rolling option history; streams are not implemented for Dhan. OptionRow currently drops documented best bid/ask fields. The last deployed release includes stock-news filtering, zones and Decide, but the valuation card remains a placeholder.

## Documented capabilities and proposed additions

| Area | Documented capability | Proposed Index Desk use | Priority |
| --- | --- | --- | --- |
| Option chain | Bid/ask prices and quantities, contract ID, OI, volume, IV, Greeks, expiry discovery | Contract liquidity cards and spread filtering beside existing chain | First |
| Quote snapshots | LTP/OHLC, five-level depth, traded volume, average price, pending quantities and circuit limits | Selected stock/futures/option quote detail | First |
| Instrument master | Exchange/security identifiers and contract metadata | Replace the three-index-only configuration with validated stock/contract resolution | First |
| Live feed | WebSocket ticker/quote/full modes | Faster selected-market updates and connection health | Second |
| Full depth | 20/200-level NSE equity/derivative books | Optional order-book ladder and persistence observations | After basic liquidity |
| Candle history | Daily and intraday OHLCV; derivative OI | Stock charts, relative volume, VWAP context, research replay | Second |
| Expired options | Rolling historical OHLC, IV, OI, volume, strike and spot | Extend current seven-session context and evaluate volatility behaviour | Later |
| Portfolio/funds | Holdings, positions, funds and margin calculations | Optional read-only exposure dashboard and scenario sizing | Later, if wanted |
| Trading controls | Orders, super/forever orders, conditional triggers, order updates and control endpoints | Outside this project's no-order-execution scope | Exclude |
| Skills | API references, examples and workflows | Reviewed development reference; not a new market-data feed | Optional |
| ScanX | Website-based fundamentals and screening | Company research links; evaluate permitted structured access separately | Research only |

### 1. Best immediate addition: contract liquidity

[Option-chain API](https://dhanhq.co/docs/v2/option-chain/) documents top bid/ask price and quantity plus security IDs, alongside fields already used by Index Desk. Retain these in the backend model and expose bid, ask, spread in rupees/percent and displayed top quantities. Do not require a new vendor or full-depth subscription before testing this route. The documented chain cadence is one unique request every three seconds; keep existing pacing conservative.

Proposed calculations: spread = ask minus bid; spread percent = spread divided by midpoint. Missing, zero-sided or crossed quotes are unavailable/invalid, not zero spread. Record snapshot time and contract identity. Displayed quantity is not guaranteed execution and cannot support an exact slippage prediction.

### 2. Price zones and actual displayed depth must stay separate

[Quote API](https://dhanhq.co/docs/v2/market-quote/) documents five-level buy/sell depth and volume-weighted average price for traded instruments. It supports batching up to 1,000 instruments at one request per second. Start with the selected contract and a small stock watchlist.

Keep three distinct UI concepts: price-derived demand/supply candidates; displayed order-book bids/offers; options open-interest concentrations. OI is not resting orders. A spot index is calculated, so futures or constituent/option books must show their own instrument labels; never rename a futures book as the spot index's order book.

[Full-depth documentation](https://dhanhq.co/docs/v2/full-market-depth/) restricts this service to NSE equities and derivatives, with up to 50 instruments per 20-level connection and one per 200-level connection. Consequently do not promise that route for SENSEX/BSE. Verify entitlement before implementation. Begin with 5-level or top-of-book; deeper feeds add parsing, memory and recording costs. Orders can be cancelled; a visible concentration is not guaranteed support or proof of institutional activity.

### 3. Live streaming

[Live-feed docs](https://dhanhq.co/docs/v2/live-market-feed/) specify binary event packets, ticker/quote/full modes, five connections per user and up to 5,000 instruments per connection, subscribed in messages of at most 100. These are documented ceilings, not an operating target for the small server.

Use one cloud connection for the chosen indices and a bounded contract/watchlist set. Forward sanitized data to the frontend. Add reconnect/backoff, subscription restoration, stale-stream detection and candle backfill after gaps. Token rotation must reconnect through the existing single cloud auth owner. Never expose the credential-bearing socket URL to browser clients or logs. Keep completed-candle analysis unchanged even while quotes update faster.

### 4. Stocks, breadth and news reaction

[Instrument documentation](https://dhanhq.co/docs/v2/instruments/) is the foundation for security-ID/segment resolution and contract metadata. Cache and validate the current master, handle expiry/lot-size changes, and keep dated index membership separately; an instrument master alone does not establish index weights.

Once stock quotes/candles work, add watchlists, advancing/declining counts, participation above moving averages, and post-news returns relative to the index. Weighted index contribution requires authoritative dated weights. News association and temporal price reaction do not establish causation.

### 5. Historical research

[Historical API](https://dhanhq.co/docs/v2/historical-data/) documents daily candles and 1/5/15/25/60-minute intervals, up to five years of intraday history for active instruments and a 90-day request window. Coverage must be sampled. Build daily/weekly trend context and same-time volume comparisons for traded stocks. Preserve the requested seven completed sessions as the default UI; larger history belongs in an optional research view.

[Expired-options API](https://dhanhq.co/docs/v2/expired-options-data/) documents up to five years, 30 days per request, and rolling relative strikes. Near-expiry index coverage extends to ATM plus/minus ten; other contracts have narrower documented coverage. Our app already uses rolling data, so this is an extension. Do not treat a changing ATM series as one held contract or manufacture strategy P&L from it. Research needs actual contract matching, event-time availability and costs.

### 6. Option analytics we compute ourselves

Existing IV/Greeks and retained contract data can support an IV-skew chart, expiry comparison, same-contract premium/OI changes and a hypothetical payoff tool. These are application calculations, not necessarily separate Dhan endpoints. Label model assumptions, expiry, lot size and costs; payoff at expiry differs from mark-to-market before expiry. IV percentile needs a sufficiently long comparable series. Avoid presenting max-pain or dealer-gamma estimates as reliable targets or known dealer positions.

### 7. Company fundamentals and skills

The [official skill repository](https://github.com/dhan-oss/dhanhq-skills) includes references for orders, portfolio, market data, chains, instruments, funds, live feeds, errors, ScanX, workflows, option analysis and backtesting. Skills provide documentation and examples; MCP exposes tools; neither grants new data rights or replaces backend integration. Do not install trading examples into the production app as a shortcut.

Its [ScanX reference](https://raw.githubusercontent.com/dhan-oss/dhanhq-skills/main/skills/dhanhq/references/scanx-data.md) lists fundamentals, financial statements, ownership, technicals and screeners, but explicitly says there is no documented public API. Website links are immediately useful; a durable automated import still needs access/usage validation and extraction tests. Do not claim that ordinary Dhan quote endpoints now provide company results, consensus estimates or a comprehensive breaking-news calendar.

### 8. Account and risk context

[Portfolio](https://dhanhq.co/docs/v2/portfolio/) and [funds/margin](https://dhanhq.co/docs/v2/funds/) could power an optional personal exposure view. Read-only holdings/positions can be useful, but they add private account information and are not needed for the present index dashboard. Keep order placement, modifications, cancellations, position conversion and fund-changing workflows outside scope.

## Authentication findings

[Official authentication docs](https://dhanhq.co/docs/v2/authentication/) document renewal only for active tokens generated through Dhan Web. Renewal replaces the token and invalidates the old one. Our implementation uses the documented GET RenewToken path and access-token/dhanClientId headers; the documentation does not establish the cause of the repeated HTTP 400.

The same page documents API-key login and PIN/TOTP token generation as separate flows, not a universal refresh-token repair. Any change needs a deliberate credential-handling design. First improve sanitized broker error-code diagnostics and reproduce once on the cloud, without printing response bodies or tokens. Preserve sole cloud ownership. No authenticated request or forced renewal was performed for this research.

## Cost and access

Trading APIs being free does not make all market data free: Dhan's authentication documentation distinguishes paid Data API access. Existing working access does not prove 20/200-level entitlement. Check current account subscriptions and an approved sample before purchases; no subscription or paid upgrade is proposed as a prerequisite today.

Respect the [published limits](https://dhanhq.co/docs/v2/): quote traffic one request/second, data traffic five/second with a daily cap, plus endpoint-specific restrictions. Budget centrally across background jobs and user views rather than independently per tab.

## Recommended order

1. Authentication diagnostics and entitlement visibility; avoid another silent pre-market expiry.
2. Preserve option-chain bid/ask, quantities and IDs; add clear spread/activity cards.
3. Instrument registry and a small stock watchlist; connect existing news symbols to real instruments.
4. Dhan WebSocket transport with gap recovery and freshness-aware UI.
5. Stock volume/VWAP, breadth and event-reaction research.
6. Optional deeper book and historical option analysis after measurement.

For each phase test missing/invalid values, timestamps, symbol/expiry changes, broker errors and quotas. Validate on market-hours samples before calling a feature live-tested. Nothing in this review is implemented or newly deployed.

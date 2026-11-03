# Dhan APIs: alert-quality research, 12 October 2026

Research only. No application changes, authenticated probes, subscriptions or deployments.
Compared official documentation with current dhan_provider.py and buying_watch.py.
The supplied HTML routes returned the documentation landing page; the official
llms.txt pointed to working per-page Markdown exports used below.

## Verified capabilities

- [Full Market Depth](https://docs.dhanhq.co/markdown/api/v2/guides/full-market-depth.md):
  binary WebSocket, 20 or 200 price levels, quantities and order counts. NSE equity
  and derivatives only. 20 levels allows 50 instruments per connection; 200 levels
  allows one. Do not assume BSE/SENSEX coverage. The prose reverses bid/ask in one
  sentence while the packet table correctly labels bid buy / ask sell; validate
  decoder behavior against captured packets before using imbalance calculations.
- [CAS](https://docs.dhanhq.co/markdown/api/v2/guides/cas-live-feed.md): Closing Auction
  Session feed, marked Pro Traders Plan. Indicative equilibrium price, buy/sell
  quantities at that price, five-level depth, imbalance, reference price and an
  indicative index close. Auction context only, not ordinary intraday ticks or a
  final official close. Verify rollout, instruments, session and entitlement.
- [Market Movers](https://docs.dhanhq.co/markdown/api/v2/market-analytics/fetch-market-movers.md):
  POST /v2/data/marketmovers. Rankings by highest OI, OI gainers/losers, volume and
  price gainers/losers; valid categories depend on instrument. Derivatives need
  expiry. NSE/BSE segments listed, equity universes include NIFTY_50 and NIFTY_BANK;
  maximum100 results. Rankings alone are not complete breadth or weighted index
  contribution. Published universe enum does not list SENSEX.
- [Technical Data](https://docs.dhanhq.co/markdown/api/v2/market-analytics/fetch-technical-data.md):
  POST /v2/data/technical. NSE_EQ/IDX_I, EQUITY/INDEX, 1/5/15/D timeframes, latest
  closed candle. Selected SMA/EMA, RSI, MACD histogram, ATR, ADX and other oscillators,
  classic/Fibonacci/Camarilla pivots. DEMA is not listed; retain local DEMA.

## Proposed implementation sequence

1. Capability checks: minimal read-only samples; verify real response schemas,
   entitlement, timestamps, instrument coverage and rate budgets. No plan purchase.
2. Technical reconciliation: compare local and broker EMA/RSI/ATR/ADX at identical
   closed timestamps, periods, sessions and warm-up. Show disagreements as quality
   diagnostics, not an extra independent bullish vote. Add separately labelled
   pivot references; never relabel calculated pivots as observed swing barriers.
3. Market context: movers panel filtered to relevant universe/expiry; flag activity
   concentration. Use full constituent quotes and current memberships for breadth;
   current weights also needed for weighted contribution. BSE_FNO access is not
   evidence of SENSEX-universe support.
4. Twenty-level depth: start with selected NIFTY/BANKNIFTY option contracts and
   a relevant future. Measure spread, displayed liquidity and hypothetical fill
   cost at an explicit quantity. Track persistence rather than a single large order.
   Futures and option-premium levels stay separate from spot-index support levels.
   Depth orders can cancel; not proof of trades or participant intent.
5. CAS later: separate end-of-day auction panel/summary when the relevant session
   is verified. Never infer an overnight gap direction from an indicative close.

## Alert quality and validation

- First improve matched exact-contract OI/IV observation continuity and expose gap
  causes. These four APIs are not a replacement Greek/IV history feed.
- Keep closed5m setup evaluation, 15m context and existing per-index cooldown.
  Faster input does not require faster Telegram messages.
- Depth is initially an informational liquidity warning, not a directional score.
  Do not apply NSE-only gates to SENSEX and make it permanently unavailable.
- Feed states: connected/fresh, stale, disconnected, unsupported and not entitled.
  Parse bounds, separate bid/ask freshness, reconnect and token-rotation handling
  required. No credential-bearing WebSocket URLs in logs.
- Shadow-record proposed features with current alerts before changing gates.
  Compare data coverage, eligible/blocked counts, flips, latency, spread/fill-cost
  estimates and paper outcomes after costs on held-out sessions. No claimed win rate.
- [Rate limits](https://docs.dhanhq.co/markdown/api/v2/guides/rate-limits.md) currently
  list Data APIs5/sec and7000/day, separate quote/chain limits. Cache and batch
  selected technical indicators; confirm which budget these newer endpoints share.

Suggested alert sections: setup -> broader participation -> option liquidity ->
Greek/IV risk -> decision. Each has values, timestamp/coverage and plain-English
meaning. New feeds should reduce ambiguity and identify poor data/liquidity, not
turn a WAIT into an unsupported BUY instruction.

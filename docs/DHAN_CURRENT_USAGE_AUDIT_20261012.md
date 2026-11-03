# Current Dhan API usage audit

12 October 2026. Read-only source audit; reviewed provider, cache, HTTP, history,
dashboard and notification sources match production file hashes. No live traffic
measurement or entitlement test, and no implementation/deployment changes.

## Implemented

- Option chain: all returned strikes for selected expiry; contract IDs, LTP,
  previous close, OI and previous OI, volume, IV, delta/gamma/theta/vega,
  top bid/ask prices and quantities. Automatic active-expiry selection;
  limited multi-expiry explorer. Chain cache3.1s per symbol/expiry with in-flight
  request sharing. Expiry cache1hour. Recorded full chains once/minute/index
  during configured market session. Not a tick archive or continuous capture
  of every expiry. Chain receipt time is not every contract's source time.
- Rolling expired options: charts/rollingoption,5m ATM CE/PE,30-calendar-day
  requests, near expiry; BANKNIFTY monthly, other configured indices weekly.
  Requests close/IV/OI/strike/spot. Cache1hour; historical UI shows seven completed
  sessions. Does not request open/high/low/volume or use multiple relative strikes.
  Rolling ATM history can switch contract; not a fixed-contract P&L series.
- Intraday history:1m index candles over10calendar days, TTL60s; selected option
  candles similar. Daily30day index history TTL1hour. Closed-bar validation and
  local higher-timeframe analysis. Historical requests set oi=false; candle parser
  does not retain open_interest. Appropriate for spot index, but an unused
  capability for actual futures/options.
- REST quotes batch all three indices plus VIX; cache1.1s, quote pacing1.05s.
  Shared asynchronous HTTP client, bounded caches, same-key deduplication and
  failure cooldown. Data pacing0.21s. Actual start timing also depends on cache,
  monitor/UI demand and request latency; cache TTL is not polling frequency.

## Gaps and priority

1. Persist completed candles and request a recent overlap window rather than
   refetching10days every minute. Merge by instrument/time, retain correction and
   gap reconciliation; keep enough warm-up for DEMA50. Similarly cache historical
   rolling data by immutable completed windows instead of repeatedly reloading.
2. Add per-endpoint request counts, payload sizes, latency/cache-hit metrics and
   a shared daily request budget. No explicit7000/day counter or10unique-scrips/
   8second chain subscription guard found. Current restricted universe reduces
   exposure but is not a general limiter. Avoid claiming measured efficiency.
3. Dhan Live Market Feed is not implemented. Existing Upstox streaming code is
   a different adapter. Introduce one cloud-owned Dhan socket for indices and
   selected option IDs, reconnect/backfill/token rotation/freshness states first.
   Standard Full mode includes5-level depth and OI; published packet fields do
   not include IV/Greeks, so preserve REST chains for these.
4. Extend expired data with OHLC/volume and selected ATM offsets for replay and
   held-out evaluation, observing actual contract continuity. Historical data
   is a research input, not a current signal or guaranteed backtest fill.
5. Dedicated20/200depth is not implemented. Start with regular Full-feed5depth,
   then add NSE20depth if measured liquidity needs justify it. Never present
   futures/option premium depth levels as spot-index support/resistance.

## Official references retrieved via Markdown exports

- https://docs.dhanhq.co/markdown/api/v2/expired-options-data/get-expired-options-data.md
  Up to5years,45days/call,1/5/15/25/60m,OHLC/volume/IV/OI/strike/spot,
  relative strikes,weekly/monthly and near/next/far expiries.
- https://docs.dhanhq.co/markdown/api/v2/option-chain/get-option-chain.md
- https://docs.dhanhq.co/markdown/api/v2/historical-data/get-intraday-historical.md
  Up to5years,90days/call; provider recommends local storage.
- https://docs.dhanhq.co/markdown/api/v2/historical-data/get-daily-historical.md
- https://docs.dhanhq.co/markdown/api/v2/guides/live-market-feed.md
  Ticker/Quote/Full modes, binary packets, LTT,volume,OI,Full5depth; actual field
  availability varies by instrument. LTT does not timestamp every OI/depth field.
- https://docs.dhanhq.co/markdown/api/v2/guides/full-market-depth.md
  Dedicated20/200depth; NSE equities/derivatives only.

Keep existing closed5m setup decisions and15m context/cooldown. Faster input does
not mean more Telegram alerts. First measure completeness and ingestion latency;
validate any signal-gate changes separately in shadow/paper evaluation.

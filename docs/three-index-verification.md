# Three-index analytics verification

Date: 2026-09-18. Supersedes the earlier verification record for the features below.

## Passed

- 37 backend unittest tests, including SENSEX API routing and overview, seven
  calendar dates, missing dates, complete closed-bar aggregation, opening-range
  availability, breakout/follow-through/failure/rejection, Wilder ATR/ADX,
  delayed pivot confirmation, expiry-aware comparisons and SQLite restart persistence.
- Vite production build with lightweight-charts 5.2.0: approximately 378 kB JS,
  121 kB gzipped. Chart lifecycle cleanup and cancellable requests are implemented.
- Live Dhan dashboard responses: all three returned HTTP 200 and quality ready.
  NIFTY: 236 option rows; BANKNIFTY: 364; SENSEX: 196 at the check time.
- Each returned warmed 1m/5m/15m frames from ten calendar days of minute history:
  2699 / 539 / 179 closed bars at that observation time.
- Each history endpoint returned seven calendar dates, three historical index
  bars and three latest-per-date samples for each ATM call and put series,
  with no history-provider issues. Missing dates remain explicit.
- Full-chain archive is enabled. At launch it correctly reports insufficient
  historical dates rather than manufacturing earlier snapshots.
- In-process mock benchmark: 50 concurrent requests share one snapshot/refresh;
  1000 subsequent requests measured 2.77 ms median, 5.48 ms p95, 22490-byte payload.
  These results exclude broker/network latency and are not a live-chain load test.

## Current limitations

- Dhan quotes/chains use paced REST polling; this is not tick-by-tick streaming.
  Quotes refresh after each five-second frontend polling delay. Intraday history
  is cached for sixty seconds; plotted candles are completed bars.
- Rolling ATM histories are not full-chain archives, fixed-contract histories or
  guaranteed closing samples. Actual strike and sample timestamps are displayed.
- Exact chain comparison needs at least two recorded dates on compatible expiry.
  The archive only records while the backend is running; 30-day retention.
- Price-derived zones are not observed resting orders. There is no futures volume
  or order-book adapter yet. No success probability is claimed for the rules.
- Mock and Upstox adapters currently display a history-unavailable explanation;
  Dhan is the verified historical-data adapter.
- Browser runtime discovery returned no available browser. Production compilation
  and HTTP checks passed; interactive visual QA and full-session soak testing
  have not been completed.
- Keep the local application on one backend worker; shared distributed ingestion,
  remote authentication, replay and backtesting remain roadmap items.

See [research and rules](professional-dashboard-research.md) and
[architecture roadmap](architecture-and-roadmap.md).

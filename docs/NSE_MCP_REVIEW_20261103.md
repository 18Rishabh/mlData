# NSE MCP review - 3 November 2026

User supplied [NSE's MCP page](https://www.nseindia.com/nse-mcp). Read the page and
[linked terms](https://www.nseindia.com/static/nse-terms-of-use), then performed
read-only `initialize` / `tools/list` discovery against the two published servers.
No market-data tools were called; no account, registration or credentials were used.

| Server | Published endpoint | Catalog result |
| --- | --- | --- |
| Bhavcopy | https://mcp.nseindia.in/bhavcopy/cm/mcp | 21 tools |
| Cash market | https://mcp.nseindia.in/cmmkt/mcp | 15 tools |

Catalogs include history, quotes, indices, breadth, movers and corporate actions.
No news tool or push-news subscription appeared in either catalog. This is a
point-in-time discovery result, not a guarantee about future tools.

NSE describes its intraday data as delayed by 1-3 minutes and its history as
end-of-day. Its `get_market_mood` description concerns market breadth and volume,
not sentiment extracted from news. The service is free without an API key, but
NSE states informational/educational use rather than real-time trading or
commercial products. Its disclaimer does not grant model-training rights.

Decision: leave MCP out of the fast Telegram-news ingestion path. A separate,
clearly delayed informational research feature could be evaluated under the
applicable terms. It does not replace licensed/broker live quotes, closed-bar
freshness checks, or the publisher/official-release news feeds. No MCP connector
or application integration was added.

Safe catalog results are retained in ignored
`.verification/nse-mcp-metadata-20261103.json`; the metadata probe now saves
descriptions and input schemas as well as names.

## 4 November IST follow-up: all 36 tools

The initial review above is historical. Subsequently queried both catalogs again
and made small public, read-only data probes. No application MCP integration,
broker/account operations or execution was added. The table below follows actual
server descriptions, which sometimes differ from the marketing examples.

### Bhavcopy server: 21 tools

| Tool | Actual purpose |
| --- | --- |
| `get_top_by_volume` | Most active stocks for a date, by share volume or rupee turnover; up to 50. |
| `get_top_movers` | Daily stock gainers/losers with OHLCV; unadjusted prices require split/bonus checks. |
| `nse_lookup_symbol` | Find exact ticker names; no price data. |
| `get_market_mood` | India VIX level/change/range, index breadth, available mainboard stock breadth and benchmark changes. Fixed descriptive rules, not a forecast. |
| `get_index_valuation` | Index P/E, P/B, dividend yield and distribution/percentiles within a dated available lookback window. |
| `get_market_breadth` | Total stocks, advances, declines, unchanged, A/D ratio and market volume for a date. |
| `get_corporate_actions` | Actual NSE events, ex-dates, raw purpose, action types and supported adjustment factors. |
| `compare_indices` | Compare 2-10 indices: price returns, annualised volatility, drawdown and available valuations. |
| `get_index_movers` | Rank best/worst **indices** over1D/1W/1M/3M/6M/1Y, with equity/all-index scope; useful for sector rotation. |
| `get_ltp_by_date` | Historical stock closing price; non-trading dates resolve to an earlier available session. |
| `get_bulk_quote` | Latest available EOD OHLC, previous close, change, volume and date for up to 50 stocks. |
| `get_volume_analysis` | Average/extreme volume, spikes above twice average, and recent five-day volume trend. |
| `get_stock_history` | Daily raw stock OHLCV, up to three months per call; pagination for longer periods. |
| `get_index_snapshot` | Dated EOD index OHLC/change, volume, turnover and published valuations; name filtering. |
| `search_symbols` | Company/symbol search with latest close and percentage change. |
| `get_stock_vs_index` | Matched-date stock/benchmark returns, outperformance in percentage points, beta and correlation; supported stock split/bonus adjustments already applied. |
| `compare_stocks` | Rank up to 10 stocks by historical return, with maximum drawdown; raw unadjusted prices. |
| `get_index_history` | Daily index OHLC/change, volume, turnover and available valuation fields; up to 12 months per call. |
| `moving_average` | Simple moving average over N trading days; not intraday EMA/DEMA. |
| `get_52_week_high_low` | Raw stock extremes, dates, range position and distance from extremes; check splits/bonuses. |
| `get_index_performance` | Index 1D change, 1W/1M/3M/6M/1Y/2Y price returns with dated bases, and 52-week range. |

### Cash-market server: 15 tools

| Tool | Actual purpose |
| --- | --- |
| `cm_get_live_market_data` | Gainers/losers variation dataset; argument values `gainers` or `loosers`. Metadata states **five-minute** refresh. |
| `cm_get_equity_stocks` | Equity-series prices/change/volume/range; symbol-prefix filter, up to 500 results; stated one-minute refresh. |
| `nse_get_losers` | Flattened stock losers sorted by percentage loss; up to 50. |
| `cm_get_call_auction_stocks` | CA/CB series call-auction prices and volume; stated one-minute refresh. |
| `cm_get_bond_stocks` | NSE-listed debt instrument prices, previous close/change and published range; stated one-minute refresh. |
| `cm_get_live_gainers` | Raw gainers grouped by index segment; explicitly **not sorted** by percentage change. |
| `nse_get_gainers` | Flattened stock gainers sorted by percentage gain; up to 50. |
| `cm_get_data_status` | Gainers/losers cache availability and last crawl times. |
| `cm_get_stock_quote` | Exact-symbol quote across equity/SME/debt/call auction, including series and latest timestamp. |
| `cm_get_index_quote` | Exact-name index quote, OHLC/range and published week/month/year comparisons with base dates. Our sample call failed HTTP 404. |
| `cm_get_sme_stocks` | SM/ST series SME prices/change/volume/range; stated one-minute refresh. |
| `cm_get_live_losers` | Raw losers grouped by index segment; explicitly **not sorted** by percentage change. |
| `cm_get_live_indices` | Approximately 140 indices across broad/sectoral/thematic/strategy/derivatives/fixed-income groups, with filters and timestamps. |
| `nse_get_market_movers` | Sorted gainers and losers together; all securities or NIFTY/BANKNIFTY/NIFTYNEXT50 filter. Preferred ranked-movers tool. |
| `cm_get_allstocks_status` | All-stocks cache availability, crawl time and segment counts. |

Important discrepancy: the website example for `get_index_movers` describes
constituent stock contributions, but the actual tool description and successful
sample return **index rankings**, not heavyweight stock point contributions.

## Read-only sample results

At 18:32-18:34 UTC on 3 November (00:02-00:04 IST on 4 November):

- `get_market_mood(date='today')` returned effective date 2026-11-03 with
  requested_date 2026-11-04. Stock breadth was labelled mixed and index breadth
  broad advance. Different universes can have different readings; neither is a
  news-sentiment probability. We did not independently audit every market figure.
- `cm_get_data_status` returned a five-minute crawl interval and 15-minute cache
  TTL; `cm_get_allstocks_status` returned a one-minute crawl interval. Recent
  after-hours crawl timestamps do not make the underlying quotes live.
- `get_index_movers` succeeded with an explicit 2026-11-03 date and returned
  sector/theme index rankings. An earlier `today` call failed; do not assume
  every tool accepts defaults identically.
- `cm_get_index_quote(indexName='NIFTY 50')` returned HTTP 404. Other initial calls
  also encountered HTTP errors. Catalog presence does not establish availability
  or reliability. Sample responses are retained in ignored verification files.

## Useful role and limits for this app

Best prospective use is a separate informational panel: EOD breadth, India VIX,
sector/index rotation, index performance and valuation, then historical
stock-versus-index comparison. Those may help explain participation and exposure;
they do not prove that a headline caused a move or predict profitable trades.
Keep descriptive market state separate from headline sentiment and observed
closed-bar reaction. Preserve data dates, warnings and missing-data states.

No news ingestion, social-media stream, option chain, Greeks, F&O OI chain,
crude/DXY or US Treasury yield feed appeared in either catalog. NSE-listed bond
prices do not constitute a global bond-yield feed. BSE SENSEX quotes are outside
these NSE tools. Some available index names can refer to bonds or USD indices;
they are not substitutes for the requested underlying global feeds.

None of the 36 tools places, modifies or cancels orders, accesses broker accounts,
or manages positions. Automated execution needs a separate broker integration
and separate authorization; **this application remains analytics only**. NSE
states this MCP is not intended for real-time trading. Do not replace broker
quotes or introduce a silent MCP fallback for stale/missing market data.

Most raw stock history, comparison and 52-week tools need corporate-action
checks. `get_stock_vs_index` is a documented exception: supported split/bonus
adjustments are already applied, so do not double adjust; respect errors and
warnings for unsupported actions. Price returns exclude dividends where stated.
An unavailable corporate-action lookup is not an empty event list. Index history
allows 12 months/call, versus three for stock history. Some schemas mark fields
required even where descriptions mention a default: supply explicit values.

No trading-session latency benchmark, uptime SLA or predictive accuracy was
established. Integration is not implemented. The recommended next step, if
requested, is a clearly dated EOD research view, followed by session-time data
health evaluation before considering delayed intraday information. Keep it out
of the fast Telegram news path.

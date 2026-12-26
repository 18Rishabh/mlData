# ChatGPT and NSE/Index Desk MCP setup

Status: local implementation prepared; no cloud deployment or tunnel was
created by this change.

## What is connected

The project exposes one read-only MCP endpoint at `POST /mcp`. It provides:

- `get_market_snapshot` for a fresh NIFTY, BANKNIFTY or SENSEX dashboard snapshot;
- `get_option_chain` for current CE/PE quotes, OI, IV and Greeks;
- `analyze_market` for the existing freshness-aware closed-bar analysis;
- `get_historical_candles` for the latest provider candles; and
- `get_nse_market_context` for the latest cached NSE EOD breadth, India VIX,
  NIFTY/NIFTY BANK returns and index movers.

The endpoint has no order, account-write, token-renewal or credential-return
tool. Missing data stays unavailable. NSE context is read from the existing
bounded cache; a ChatGPT request does not create an extra NSE request.

## ChatGPT connection prerequisites

ChatGPT must be able to reach the endpoint through a trusted public HTTPS URL
or a Secure MCP Tunnel. A localhost URL and the current private Tailscale-only
dashboard URL are not directly reachable by ChatGPT.

Production should keep `MCP_BEARER_TOKEN` configured. For a deliberately
private tunnel test only, `MCP_ALLOW_UNAUTHENTICATED=true` may be used with a
localhost-bound server; do not use that setting on a public endpoint.

In ChatGPT web, use the custom MCP/plugin connection UI, add the HTTPS endpoint
ending in `/mcp`, scan/discover the tools, and enable the connection in a new
chat. Then test with:

```text
Use get_nse_market_context and tell me its as-of date and whether breadth is
complete. Then use get_market_snapshot for NIFTY. Keep NSE EOD context separate
from Dhan intraday/options data and do not give an order instruction.
```

Never paste `DHAN_ACCESS_TOKEN`, a private key, or a token-bearing URL into
ChatGPT. The project MCP token is separate from the Dhan token.

## Direct NSE connection

ChatGPT can also connect directly to NSE's two official remote MCP servers:

- `https://mcp.nseindia.in/bhavcopy/cm/mcp` — historical cash-market data;
- `https://mcp.nseindia.in/cmmkt/mcp` — current cash-market data with delay.

Use the direct NSE connection for broad cash-market research. Use Index Desk
for Dhan-backed index options, freshness gates and the project's closed-bar
analysis. Neither connection places orders.

## Verification checklist

1. Verify ChatGPT discovers exactly the five project tools.
2. Verify `get_nse_market_context` reports an explicit unavailable state when
   no cached NSE snapshot exists.
3. Verify `get_option_chain` returns only the requested symbol and expiry.
4. Verify an invalid bearer token receives HTTP 401.
5. Verify the endpoint is HTTPS-only and not reachable through a broad public
   app port.

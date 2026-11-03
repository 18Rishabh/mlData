# GIFT Nifty availability review ? 22 September 2026

User screenshot and Dhan product announcement confirm display/chart availability:
https://madefortrade.in/t/now-live-gift-nifty-on-charts-with-all-your-favourite-indicators/32470

This does not establish public DhanHQ quote/feed access. No verified security ID,
exchange segment or documented feed mapping was found in this review. Do not guess
an ID, scrape the logged-in ticker, substitute NIFTY spot, or display screenshot
prices as current. API availability remains unverified, not proven unavailable.

If a supported feed is verified, place it in Overview as separately labelled
GIFT Nifty context, with source/session timestamp and delayed/stale status. It must
not overwrite domestic NIFTY prices or silently become an alert/execution input.
Potential premium/discount comparisons need compatible instrument and time bases.


## Verified alternative, 22 September 2026
Upstox officially documents GIFT NIFTY as `GLOBAL_INDEX|SGX NIFTY`, with a
120-second refresh interval in its example, and quote/history API support:
https://upstox.com/developer/api-documentation/announcements/global-instruments/
This is an alternative provider, not evidence of Dhan public API support. Account
access/entitlement and actual returned timestamps still require validation before
integration. Do not change the existing Dhan provider or relabel delayed data live.

# 02 — Speed and freshness

**Status: N/V.** Live measurements were not possible in this pass.

Reason: 01:17 IST on 10 Nov 2026, market closed. No backend is running on 127.0.0.1:8000 (health probe returned nothing). The deployed app is Tailscale-only (handoff: "Tailscale must be connected"). No broker terminal or NSE reference values were available.

## What the code says (Verified by reading)
- Quote older than 15 s → `stale=True` and the assessment is withheld. (analysis_engine.py:24-26)
- Option chain receipt older than 15 s → stale. (analysis_engine.py:27-29)
- Latest closed 1-min candle older than 180 s → stale. (analysis_engine.py:42-44)
- Unknown quote source timestamp → issue raised, "freshness cannot be verified". (analysis_engine.py:20-21)
- Chain freshness uses *receipt* time, not exchange time ("Option-chain age measures receipt age"). (analysis_engine.py:14)
- Setup Watch returns UNAVAILABLE when inputs are not fresh. (dashboard.py:82)
- Buying watch requires chain receipt and source ≤ 15 s. (buying_watch.py, the `fresh(...,15)` checks)
- Analysis reads only candles that have closed and belong to today's session. (analysis_engine.py:33-34)
- Monitor cadence: every 30 s, weekdays 09:15–15:35 IST. (handoff, Delivered features)
- Pulse news: 30 s on weekdays 08:30–16:00 IST, 60 s otherwise. (README:24)

## Gaps (Inferred from code; confirm live)
- Freshness of index quotes depends on a source timestamp. README says indices "may not supply a usable last-trade timestamp". When it is missing, the app withholds the assessment, which is safe, but the user may see a "stale" state during normal hours.
- No exchange holiday calendar (README:211-212). On holidays the closed-candle gate fires, which is conservative, but the label may read as a feed fault.
- No stored value of "age displayed on screen vs actual age" was taken, so the comparison in step 2 is N/V.

## Measurements not taken (N/V)
| Item | Needed to verify |
|---|---|
| App load to first useful screen | Running app during market hours (or mock mode on a local port) plus a stopwatch or browser trace |
| Recommendation render time | Same |
| Median and worst-case delay vs NSE/broker (10+ samples) | Market hours, broker terminal screenshots at matching timestamps |
| Displayed "last updated" vs actual age | Browser session with stall injected |
| Behaviour when the feed disconnects | Stall test: block Dhan host for 60 s and observe UI |

## Provisional (not scored)
Code design is strong on freshness gating (explicit thresholds, withholding, unknown-as-unknown). Whether the UI shows age and stale warnings is unverified. Provisional category score 6/10 for design only; it counts 0 in the total per the rubric.

# 06 — UI and usability

**Status: mostly N/V.** No browser session or screenshots were taken. This review is from frontend source only.

## What I could verify from source
- Build: passes. Single main JS chunk is **746 kB (228 kB gzip)** and Vite warns about size (dist build output). On a phone, this is the first-load cost; measure in N/V.
- Language: much of the copy is plain and explicit about limits, for example "Use the Overview chart for the actual setup condition and invalidation. This is context, not a buy, sell or hold instruction." (DecisionSupport.jsx:12). Good for a beginner.
- Limits are stated in-line, not only in docs: "Missing values are not replaced with zero" (OptionsLab.jsx:46), "Unavailable is not zero" (NewsGuide.jsx:12).
- Stale/unknown states have text, not colour only: "Stale or incomplete inputs", "Historical context", "Cached / feed unavailable" (MarketPulse.jsx:49).
- Accessibility hooks: aria-labels on panels (OptionsLab.jsx:46, :66), `jumpTarget` for keyboard focus (DecisionSupport.jsx:12), `aria-pressed` on toggles (IndicatorSignals.jsx:21), `role="alert"` on errors.
- Density and jargon: the CE/PE lab and Options pages use terms such as Greeks, GEX, Black-76, OI buildup, ADX, DI, Supertrend, Bollinger, DEMA, EMA, ATR without inline glossary on every screen. A "Learn" page and PageGuide exist (README:40). Beginner accessibility is therefore partial.
- Component size: several components are very long single-line JSX (OptionsLab.jsx:66 is one line of about 2,000 characters). Hard to maintain, and a sign that the UI is dense.
- Navigation: 8+ top-level sections plus "More" and "Stocks & paper". Depth to reach a key task is likely 3+ taps on a phone. Measured: N/V.

## Not verified (N/V)
| Task | Why N/V | What to verify |
|---|---|---|
| Time to see decision, reason and risk (10 s) | no screenshot | desktop and 390 px phone screenshots of Overview |
| Find today's recommendation | no run | timed walkthrough |
| Find stop and target | no stop/target exists in the reviewed output | confirm by screenshot |
| Log a paper trade | no run | timed walkthrough of Paper page |
| Colour meaning and dark/light contrast | no render | WCAG contrast check on rendered page |
| Chart legibility on mobile | no render | screenshots of Clear Chart at 390 px |
| Text scaling, keyboard, screen-reader labels | no render | axe or Lighthouse run on live page |
| Telegram clarity | message content checked only through tests | sample rendered messages, including the 4157-character case |

## Provisional (not scored)
Source-level clarity and honesty copy is good. Density, jargon and phone performance are unverified and may be weak.

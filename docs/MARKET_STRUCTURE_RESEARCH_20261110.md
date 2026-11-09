# Market structure, flow and options-positioning research for CE / PE support

Researched 2026-11-10. Research only: no code, alert or deployment change. Companion to
INDICATOR_RESEARCH_20261110.md. Decision support only; no order execution.

Asked about: break of structure (BOS), change of character (CHoCH), volume profile, order flow, VWAP,
market profile, gamma exposure (GEX), heatmap, delta. Also searched: intraday momentum, opening range
breakout, expiry pinning, put/call ratio and OI, India VIX.

## Short answer

Ranked by evidence strength and whether we have the data:

| Rank | Tool | Evidence | Our data | Use |
|---|---|---|---|---|
| 1 | GEX regime + intraday momentum | Strong (peer-reviewed, 60+ futures markets; an Indian equity-futures study finds the same) | GEX exists; index candles exist | Late-day continuation context; test first |
| 2 | Expiry pinning near large-OI strikes | Strong (JFE 2005, RFS 2021), on expiry days only | Strike OI exists | Warning for option buyers on expiry day |
| 3 | Option delta / greeks | Mechanics, not prediction | Exists | Strike choice and premium sensitivity |
| 4 | PCR and OI change | Older Indian studies: PCR contrarian; put OI build-up precedes weak returns | PCR exists; OI change from recorder | Context; test |
| 5 | India VIX | Long-run predictor, not short-run | Not wired | Premium cost / regime, not direction |
| 6 | Order flow imbalance | Strong, but horizon is seconds to minutes | Options: 5-level depth in memory only; index has no book | Liquidity check on the chosen option, not direction |
| 7 | Cumulative delta (CVD) | Depends on order flow; ours would be a tick-rule approximation | Option volume in memory; no futures | After futures feed; label APPROXIMATE |
| 8 | VWAP | Benchmark role documented; support/resistance claims anecdotal | Option VWAP exists; index has no volume | Futures VWAP after futures feed |
| 9 | Opening range breakout | Promising on US stocks; index replication reported net zero after costs | Candles exist | Already in research plan; test |
| 10 | Volume / market profile | No rigorous test found; descriptive | TPO and volume profile modules exist | Context levels only |
| 11 | BOS / CHoCH | No independent evidence found | BOS exists | Plain-language structure labels, never a signal alone |
| 12 | Order-book heatmap | No evidence; visible size can be pulled (spoofing) | Would need 20-level depth stream and storage | Skip (cost too high for the 1 GB server) |

Confidence does not come from many indicators agreeing (they share the same price data). It comes from
showing how often the same setup worked before, on our own data, after costs.

## Evidence

1. Gamma hedging and intraday momentum. Baltussen, Da, Lammers and Martens: across 60+ futures
   (1974-2020), the rest-of-day return predicts the last 30 minutes; in S&P 500 the effect is
   concentrated on days when option dealers are net short gamma. An Indian equity-futures study reports
   the same last-30-minutes predictability, tied to short-gamma hedging. A Chinese commodity study finds
   the opposite sign, so the direction must be tested here.
   https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3760365
   https://www.researchgate.net/publication/383567351_Hedging_Demand_and_Intraday_Momentum_within_the_Indian_Stock_Market
   https://www.sciencedirect.com/science/article/abs/pii/S0304405X18301351 (Gao, Han, Li, Zhou: first half-hour predicts last half-hour, US)
2. Expiry pinning. Ni, Pearson and Poteshman (JFE 2005): optioned stocks cluster at strikes on
   expiration days, linked to hedging when dealers are net long options. Pearson, Poteshman and White
   (RFS 2021): compelling evidence of price impact is limited to expiration dates.
   https://ideas.repec.org/a/eee/jfinec/v78y2005i1p49-87.html
   https://ou.edu/dam/price/Finance/CFS/paper/pdf/pearsonPoteshmanWhite.pdf
3. Order flow imbalance. Cont, Kukanov and Stoikov (J. Financial Econometrics 2014): short-interval price
   changes are mostly explained by best bid/ask order-flow imbalance, with impact inversely
   proportional to depth; it explains moves better than trade imbalance. Horizon: seconds to minutes.
   https://arxiv.org/pdf/1011.6402
4. PCR, OI and VIX in India. A 2001-2013 NSE study finds OI information useful for short-term
   prediction; a Nifty study finds index PCR contrarian and cites put OI build-up preceding poor returns;
   India VIX predicts Nifty in the long run but not the short run (2010-2014). No post-2020 out-of-sample
   test found.
   https://www.researchgate.net/publication/344962171_Put-Call_Ratio_Volume_vs_Open_Interest_in_Predicting_Market_Return_A_Frequency_Domain_Rolling_Causality_Analysis
   https://www.academia.edu/21094585/A_STUDY_ON_RELATION_BETWEEN_INDIA_VIX_AND_NIFTY_RETURNS
5. Opening range breakout. Zarattini and Aziz report strong 5-minute ORB results on QQQ and US
   "stocks in play" (authors have commercial ties). An informal replication on five index CFDs reports
   the gross edge reproduced but net zero after costs.
   https://concretumgroup.com/a-profitable-day-trading-strategy-for-the-u-s-equity-market/
   https://www.mql5.com/en/blogs/post/776235
6. VWAP: institutional execution benchmark (documented); support/resistance only anecdotal; one
   independent VWAP+RSI study found no robust signal.
   https://international.schwab.com/story/how-to-use-volume-weighted-indicators-trading
   https://reigraph-blog.pages.dev/vwap-rsi-quadrant-study
7. Volume and market profile: definitions agree (POC, 70% value area); no controlled predictive test
   found; one practitioner source says profile describes the auction rather than predicting it.
   https://nexusfi.com/a/strategies/market-profile-tpo-charts
8. BOS and CHoCH: no peer-reviewed or independent test found; material is vendor or script content.
   https://backtrex.com/en/blog/what-is-smart-money-concepts-trading
9. Heatmaps: a time view of resting limit orders. Practitioner sources warn visible size is often
   pulled before price arrives; no peer-reviewed evidence that heatmaps predict price.
   https://bookmap.com/blog/why-traders-misread-dom-signals-what-the-ladder-shows-what-it-hides-and-how-to-read-it-better/
10. Dhan provides 20-level depth for NSE equity and derivatives (up to 50 instruments per connection)
    and 200-level depth (1 instrument per connection). https://dhanhq.co/docs/v2/20-market-depth
11. Context: SEBI found 93% of individual equity F&O traders lost money over FY22-FY24.

## Data gaps that matter

- Index spot has no trades or volume. VWAP, volume profile, CVD, MFI and order flow on the index are not
  meaningful. One addition fixes most of this: stream and record the current-month NIFTY / BANKNIFTY /
  SENSEX futures (price, volume, 5-level depth). This is roadmap item 1.3.
- The stream already receives option volume and 5-level depth but keeps them in memory only. Recording
  a small per-minute summary (volume delta, bid/ask size, spread) for ATM options enables flow and
  liquidity checks without storing a full book.
- 20/200-level depth and heatmaps would need a separate connection and heavy storage; not worth it on
  the current server.

## Proposed order of work

1. Study on existing data: intraday momentum (open to 15:00 return vs 15:00 to 15:30) on cached index
   candles, split by GEX sign on days with recorded chains. Also test the expiry-day pin (distance of
   close to the largest-OI strike). Uses existing validation modules.
2. Expiry-day pin warning on the Options page (OI-based, plain language, buyer risk).
3. Futures feed and recording (roadmap 1.3), then futures VWAP, volume profile and approximate CVD.
4. CHoCH label next to BOS (first opposite break after a trend), shown as structure description.
5. A "setup history" line in alerts: how often this setup moved in its direction before, with sample
   size, instead of counting agreeing indicators.

## First study run (2026-11-10, local recorder copy 21 Sep to 12 Oct 2026)

Module: backend/app/services/intraday_momentum_study.py (`python -m app.services.intraday_momentum_study <history.sqlite3>`).
13 usable days per index (18 and 21 Sep lack a previous close; 13 Oct lacks 15:00/15:29). Sample status TOO_FEW_DAYS.
29 Sep follows 25 Sep because 28 Sep has no rows, so its "rest of day" spans two sessions.

| Index | Last-30-min followed earlier direction | Best constant guess | Mean follow (bp) | t |
|---|---|---|---|---|
| NIFTY | 53.8% | 53.8% | +1.1 | 0.39 |
| BANKNIFTY | 46.2% | 53.8% | -1.4 | -0.45 |
| SENSEX | 46.2% | 53.8% | -0.6 | -0.15 |

No edge visible; GEX splits have 2 to 9 days each and say nothing yet. Expiry pin: NIFTY 3 expiry days
(closes 0.3, 1.4, 2.4 strike gaps from the 09:30 largest-OI strike), BANKNIFTY 1, SENSEX 3 (5.8 to 10.4 gaps,
no pin). Rerun on the production store (keeps all snapshots since 8 Nov) once about 60 days exist.

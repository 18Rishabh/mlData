# Indicator research: which extra indicators help CE / PE decisions

Researched 2026-11-10. Research only: no code, alert, or deployment change. Decision support for
NIFTY / BANKNIFTY / SENSEX index options; no order execution.

Candidates asked about: Money Flow Index (MFI), Balance of Power (BOP), Awesome Oscillator (AO),
standard pivot points, auto Fibonacci, Ultimate Oscillator (UO), Relative Vigor Index (RVI),
True Strength Index (TSI), TRIX, Rate of Change (ROC), WaveTrend with cross, EMA.

## Short answer

Most of these measure the same thing the app already measures: recent price momentum from closing
prices. Adding them makes the chart look more "confirmed" without adding information. The
evidence that any single oscillator rule predicts index direction after costs is weak and market-
specific. Our own data already shows alerts at 57.3% directional hit rate versus 58.3% for a plain
"same direction as the last 5 minutes" baseline (ALERT_RETROSPECTIVE_OHLC_20261002.md).

So: do not add twelve indicators as signals. Add at most two or three that carry different
information, show them as context, and promote one to a signal only after it beats a simple
baseline on our own recorded data.

## What the evidence says

1. Technical rules in general: Park and Irwin reviewed 95 modern studies; 56 found profits, 20 did
   not, 19 mixed. They warn that many positive results suffer from data snooping, rules picked after
   the fact, and poor handling of risk and costs; tests that control for these find profits falling
   sharply and declining over time.
   https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-6419.2007.00519.x
   https://farmdoc.illinois.edu/assets/marketing/agmas/AgMAS05_04.pdf
2. MACD and RSI specifically: Chong, Ng and Liew (2014) found some MACD and RSI rules profitable in
   some indices (Milan, Toronto, Dow for RSI 14 30/70) but "not robust to market choice"; they advise
   testing in your own market first. https://www.mdpi.com/1911-8074/7/1/1
3. No peer-reviewed, out-of-sample, cost-adjusted study of these oscillators on NIFTY intraday data
   was found. Indian papers found are daily or descriptive.
4. Redundancy: John Bollinger's rule is to avoid multicollinearity, for example four indicators all
   derived from the same closing prices "confirming" each other. Two momentum indicators agreeing is
   not two pieces of evidence. https://chartschool.stockcharts.com/table-of-contents/overview/multicollinearity
5. Pivot points: practitioner tests on 1-minute data report standard pivots "working" 51 to 60% of
   the time (Bulkowski); an index-futures study over about 630 days found pivot bands only marginally
   better than random levels. Useful as reference levels, not as signals.
   https://thepatternsite.com/PivotPoints.html  https://www.mypivots.com/articles/articles.aspx?artnum=35
6. Fibonacci retracements: tests across markets find no clustering of reversals at 38.2 / 50 / 61.8%
   (G10 FX 1-minute 2003-2016; S&P 500 pullbacks since 1950). Any effect is at best self-fulfilling.
   https://forexop.com/strategy/fibonacci-fact-or-fiction/
   https://schaeffersresearch.com/content/analysis/2020/05/13/fibonacci-levels-and-a-silver-lining-for-stocks
   https://en.wikipedia.org/wiki/Fibonacci_retracement
7. WaveTrend: no independent test found. Script authors themselves report many false crosses and
   optimistic backtest fills (bar-close fills, no slippage).
   https://in.tradingview.com/script/Ht8lKN0V-WaveTrend-LazyBear-Backtestable
   https://kr.tradingview.com/script/0rGWkv97-Undertow-Backtest/
8. Context for option buyers: SEBI found 93% of individual equity F&O traders lost money over
   FY22-FY24 (average about Rs 2 lakh including costs). A correct index direction call is not enough;
   the move must beat premium decay, spread and costs.
   https://www.sebi.gov.in/media-and-notifications/press-releases/sep-2024/updated-sebi-study-reveals-93-of-individual-traders-incurred-losses-in-equity-fando-between-fy22-and-fy24-aggregate-losses-exceed-1-8-lakh-crores-over-three-years_86906.html

## Indicator by indicator

The app already has: EMA 20/30/50, SMA 22/33, DEMA, RSI 14, MACD 12/26/9, ADX/DI 14,
Supertrend 10x3, Bollinger 20/2, ATR, daily pivots, option VWAP, FVG/BOS (INDICATOR_SIGNALS.md).

| Indicator | What it measures | Overlaps with | Problem for our data | Verdict |
|---|---|---|---|---|
| EMA | Trend direction | Already have 20/30/50 | None | KEEP (exists) |
| Pivot points (standard) | Prior-day H/L/C levels | Already have daily pivots | Weak edge vs random levels | KEEP as levels; maybe add weekly; no signal |
| ROC | % change over N bars | RSI, MACD | None | ADD as a number: "how stretched is the move" (feeds the existing "extended move" WAIT rule) |
| Balance of Power | Where the close sits inside the bar's range, smoothed | Partly new: intrabar pressure | Noisy on 5m unless smoothed | CANDIDATE (pick this or RVI, not both) |
| Relative Vigor Index | Close-open vs high-low, smoothed, with signal line | Same idea as BOP | Same | CANDIDATE alternative to BOP |
| WaveTrend + cross | Channel-normalised EMA oscillator (CCI/stochastic-like) | RSI, MACD | Many false crosses; no independent test | OPTIONAL chart display only, if you like reading it |
| Money Flow Index | RSI weighted by volume | RSI | Index spot has no real volume (our cached index volume is implausible) | SKIP on index; revisit only with NIFTY futures volume |
| Awesome Oscillator | SMA5 minus SMA34 of median price | MACD (almost the same formula with SMAs) | Duplicate | SKIP |
| Ultimate Oscillator | Weighted 7/14/28 buying pressure | RSI | Duplicate | SKIP |
| TSI | Double-smoothed momentum | MACD, RSI | Duplicate | SKIP |
| TRIX | Rate of change of triple EMA | MACD | Duplicate | SKIP |
| Auto Fibonacci | Ratios between auto-picked swing high/low | Levels | No statistical support; swing choice changes as new bars arrive | SKIP (or display-only, never a signal) |

## What actually helps a CE / PE buyer more than another oscillator

- Expected move vs breakeven: does ATR or IV-implied move over the holding time exceed premium +
  spread + costs? (cost model and greeks already exist.)
- Volatility regime: ADX plus Bollinger width already split trend vs range; IV rank (iv_stats.py)
  says whether options are cheap or expensive.
- Time of day and expiry: theta and gamma change sharply near expiry; existing rules already exclude
  same-day expiry in the research version.
- Option-specific data: option VWAP, OI change, put/call OI shifts and GEX already exist.

## Recommended next step: test before trusting

Use the modules already built (backtest_engine, validation_splits, deflated_sharpe,
validation_report) to run one study:
1. Data: several months of 1-minute index candles (Dhan intraday history) for all three indices.
2. For each candidate (ROC, BOP or RVI, WaveTrend cross, and the existing RSI / MACD / EMA crosses),
   compute on closed 5-minute bars only and record the index move 15 and 30 minutes later.
3. Compare each against the baseline (previous 5-minute direction) with walk-forward folds and a
   held-out period; count every variant tried, so deflated Sharpe accounts for the search.
4. Promote an indicator to the alert rules only if it beats the baseline out of sample. Otherwise
   keep it as chart context.
5. Later, once enough recorder days exist, rerun on option P&L with the backtest engine (premium,
   spread, costs), not just index direction.

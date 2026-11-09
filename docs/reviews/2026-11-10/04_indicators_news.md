# 04 — Indicator, volume, OI and news quality (analyst lens)

## Trend, momentum and the "bias" score
- Score = price-vs-EMA20 (±40) + RSI14 zone (±20: >55 bullish, <45 bearish). Regime: BULLISH ≥ +25, BEARISH ≤ −25, else NEUTRAL. (analysis_engine.py:51-57)
- Verified consequence: a price above EMA20 gives +40 on its own, and that already exceeds the BULLISH threshold of +25. RSI in 45–55 adds nothing. So in practice the regime follows price-vs-EMA20, with RSI only able to move it into NEUTRAL when it is strongly against the price.
- Both inputs are derived from the same closed 1-minute price series, so they are correlated. Presenting them as two independent confirmations would double-count. The app does not claim them as independent, but the UI copy should say so.
- The price side uses the **live quote** against an EMA of **closed** bars (analysis_engine.py:53 uses `quote.spot`). That mixes a live tick with a closed-bar average. It is documented as "experimental rule score", not a probability.
- Bias is flagged: "Experimental rule score, not a probability." (analysis_engine.py:15, MarketSnapshot notes). Good.

## Volatility
- ATR/ADX/DI are computed (README:73). Used for the buying-watch "typical move" in the uncommitted change (buying_watch.py). Not re-verified numerically (N/V).
- India VIX via Dhan id 21 (handoff). No VIX-percentile context found in code (N/V for UI copy).

## Volume and VWAP
- Index VWAP is unavailable, by design (analysis_engine.py:12, :71). Disclosed. This is correct: index spot has no traded volume.
- No futures-volume VWAP is wired in. The app therefore has **no volume confirmation** in the bias score. A trader would expect futures volume or option volume to confirm a move.

## Support/resistance and OI
- "Support" and "resistance" are the strikes with the highest put and call OI (analysis_engine.py:72). The README and notes describe them as candidate levels, not guaranteed S/R (README:83). **The field name still says support/resistance.** Misleading label, P1.
- OI change is versus previous-day OI (analysis_engine.py:14, note). The app correctly says OI increase is not proof of writing (README:83, note line 14). Good.
- PCR is OI-based and is shown with "across the returned expiry" (analysis_engine.py:88). It does not reveal buyers vs writers. The app's copy is careful about this (MarketSnapshot.jsx:38: "OI cannot identify buyers or writers").
- Max pain: not implemented (M).
- Depth: no executed-volume claim found. README says Dhan depth is not implemented in streaming; REST book timestamps are unverified (CE/PE lab copy, OptionsLab.jsx:66 notes). Good.

## FII/DII and breadth
- FII/DII flows: not found in the code (M).
- Market breadth and sector strength: EOD only from NSE (README:25-26), with a "dated EOD" label. Not intraday. Acceptable if labelled; the label is present in MarketSnapshot copy.

## News and sentiment
- Each news item carries source, publisher, publish time, precision flag (`date_only` shown as "time unavailable"), link, and "Older than 24h" tag (MarketPulse.jsx:49). Good.
- Stale or old items get "Historical context" tag and no fresh score (MarketPulse.jsx:48-49, NewsAssessment.jsx:14). Good.
- Sentiment: rule-based headline reading, explicitly "not a probability or trading signal" (news_assessment.py:1, NewsGuide.jsx:12). Good.
- Missing: explicit calendar for RBI, CPI, Fed, budget, results. Pulse links to external calendars only (README:24). A trader would expect an event-day warning on the decision screen. **Not shown.**
- News contradicting technicals: not handled as a conflict in the decision output (N/V in scenario test).

## Double-counting and conflicts
- Regime and buying-watch both use EMA/RSI/ADX, so the buying watch can look more confident than the independent evidence supports. Not measured; flagged Inferred.
- The app does show conflicts in setup text ("WAIT / CONFLICTING DIRECTIONS", "WAIT / SHORT-TERM CONFLICT" labels). Good.

## Probability and accuracy claims
- `probability: None` is set in decision and option outputs (decision_workspace.py:82, options_decision.py:24, options_simulation.py:311). Every reviewed output says "not a probability" or "no validated win rate" (candle_patterns.py:46, pattern_watch.py:38, IndicatorSignals.jsx:21). **No unvalidated probability is shown as fact.** Honesty cap not applied.
- Deflated-Sharpe module exists (deflated_sharpe.py) for backtests, not for live calls.

## Interpretation summary
| Input | Computed right? | Context shown? | Interpreted soundly? |
|---|---|---|---|
| EMA/RSI | Yes | Yes | Partly: correlated, price-only |
| VWAP | Unavailable (disclosed) | Disclosed | Yes |
| ATR/ADX | Yes (code) | N/V | N/V |
| PCR | Yes | Yes | Yes (copy careful) |
| Max-OI S/R | Yes | Labelled support/resistance | **No**: label overstates |
| OI change | Yes | Yes | Yes |
| Depth | N/V | N/V | N/V |
| FII/DII | Missing | — | — |
| News | Yes | Yes, dated | Yes (headline-only, disclosed) |

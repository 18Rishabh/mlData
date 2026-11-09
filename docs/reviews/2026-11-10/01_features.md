# 01 — Feature inventory

Status key: **W** working (code + tests), **P** partial, **B** broken, **M** missing, **N/V** not verified live.

| Feature | UI location | Data source | Update | Status | Evidence |
|---|---|---|---|---|---|
| NIFTY/BANKNIFTY/SENSEX quotes | Overview | Dhan quote batch | poll, freshness gate 15 s | W (code), N/V live | analysis_engine.py:17-29 |
| Index VWAP | Overview | none | — | M (disclosed) | analysis_engine.py:71 `vwap=None`, note line 12 |
| EMA20 / RSI14 (1-min closed bars) | Overview score | Dhan 1-min candles | per poll | W (formula) | indicators.py:5-26 |
| EMA/RSI "bias" score | Overview | derived | per poll | P — experimental, see 04 | analysis_engine.py:51-57 |
| EMA20/50, ATR, ADX, DI, 1/5/15-min bars | Overview, Research chart | Dhan candles | per poll | W (code) | README:72-73 |
| Previous-day levels, opening range, pivot zones | Overview, Liquidity | Dhan candles | per poll | W (code) | technical_context.py:138 |
| DEMA 10/20/50 + S/R watch | DEMA & S/R | Dhan candles | per poll | W (code) | README:16-19 |
| Setup Watch (WATCHING/CANDIDATE/CONFIRMED/INVALIDATED) | Overview | candles | per poll | W (code) | README:"Setup Watch" in handoff |
| CE/PE WATCH and WAIT signal (buying watch) | Options / decision | combined | per poll | P — uncommitted change breaks 2 tests | buying_watch.py; see 05 |
| Option chain, OI, OI change, IV, Greeks | Options | Dhan option chain | per poll | W (code) | market_data.py:83-99 |
| PCR (OI-based) | Options, Overview | chain total OI | per poll | W; withheld if OI incomplete | market_data.py:96 |
| Max call/put OI "support/resistance" | Overview | chain | per poll | P — labelled S/R but is max-OI strike | analysis_engine.py:72 |
| Max pain | — | — | — | M (not found in code) | grep: no max-pain implementation |
| IV percentile | Options | history | per poll | P (module exists) | iv_stats.py:40 |
| India VIX | Market context | Dhan id 21 | per poll | W (code) | handoff "India VIX" |
| FII/DII flows | — | — | — | M (not found in code) | grep: none |
| Market breadth / sector ranking | Market context | NSE EOD | daily | P — EOD only, not intraday | README:25-26 |
| News + sentiment | Pulse | RSS, official feeds, Marketaux | 30 s / 60 s | W (code), N/V live | README:23-24 |
| Events calendar | Pulse | external links | — | P — links only, not a calendar | README:24 |
| Option risk scenarios, lot totals | Options | lot table | on demand | P — lot table unverified vs circulars | options_contract_terms.py:8-10 |
| Break-even vs typical move check | Options (buying watch) | entry_risk.py | per poll | P — uncommitted | buying_watch.py diff |
| Alerts + Telegram | Alerts, Telegram | state transitions | 30 s monitor | W (code); one message over Telegram limit in test | test_greek_review.py:86 |
| Paper trading | Paper | sampled fills, costs | per run | W (code) | README:36 |
| Journal / setup history | History | SQLite | — | W | handoff "History" |
| Watchlist | Overview tabs | fixed 3 indices + stock lab | — | P — no user-defined watchlist | README |
| Multi-timeframe | Overview | 1/5/15 min | — | W | README:72 |
| Expiry explorer | Options | chain | on demand | W (code) | README:29 |
| Learn / glossary | Learn | static | — | W (code) | README:40 |
| Market-closed / holiday state | all | none | — | P — no holiday calendar; stale gate used instead | README:211-212 |

Trader expectations not met: FII/DII flows, max pain, user watchlist, economic-event calendar, user-set alerts beyond fixed families.

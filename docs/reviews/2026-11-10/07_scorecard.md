# 07 — Scorecard (provisional; N/V counts as 0 per rubric)

Run date: 2026-11-10 (market closed). Commit: HEAD `2fe6dc0` plus uncommitted `buying_watch.py` and `entry_risk.py`.

| Category | Weight | Score /10 | Points | Evidence | Note |
|---|---|---|---|---|---|
| Speed and data freshness | 14 | N/V (0) | 0.0 | 02_speed_freshness.md; analysis_engine.py:19-44 | Gating is good; no live measurement |
| Numerical accuracy of data and indicators | 14 | 6 | 8.4 | indicators.py:5-36; 03_accuracy.md (lot table unverified, A2) | No numerical recompute vs live |
| Quality of indicator, volume, OI and news interpretation | 14 | 6 | 8.4 | 04_indicators_news.md; analysis_engine.py:72 (S/R label) | Correlated inputs, no volume, no FII/DII |
| Recommendation clarity and risk/reward completeness | 14 | 4 | 5.6 | decision_workspace.py:80-82 (stop/target None) | Clear WAIT default; no stop/target |
| Risk protection and discipline features | 12 | 4 (capped) | 4.8 | 05_recommendation_risk.md | Cap applied: directional CE/PE WATCH without stop/target. Raw would be 5 |
| UI clarity and speed of understanding | 10 | N/V (0) | 0.0 | 06_ui_usability.md | Screenshots not taken |
| Beginner accessibility and onboarding | 6 | N/V (0) | 0.0 | 06_ui_usability.md | Learn page exists; not used |
| Chart quality and data presentation | 6 | N/V (0) | 0.0 | 06_ui_usability.md | Bundle 746 kB; no render |
| Honesty of claims (no fake certainty) | 6 | 8 | 4.8 | probability: None (decision_workspace.py:82); "not a probability" in 10+ files | Not 0: no unvalidated probability shown. Deduction for "support/resistance" label |
| Feature completeness vs trader needs | 4 | 7 | 2.8 | 01_features.md | No FII/DII, max pain, user watchlist, event calendar |
| **Total** | **100** | | **34.8 → 35** | | |

## Sub-scores
| Sub-score | Value | Basis |
|---|---|---|
| SPEED /100 | **0 (N/V)** | Speed category not measured |
| ACCURACY /100 | **60** | Accuracy category 6/10 |
| USABILITY /100 | **N/V (0 counted)** | UI, beginner, chart categories all N/V |
| SAFETY /100 | **40** | Risk-protection category capped at 4/10 |

## Hard caps
| Cap | Triggered? | Note |
|---|---|---|
| Stale data shown as live → Speed max 4 | Not established | N/V |
| Wrong core figure (price, OI, PCR, lot size) → Accuracy max 5 | **Not applied** | Lot table is unverified (A2), but no wrong figure was shown. If the lot table is found wrong on NSE circulars, this cap applies |
| Recommendation without stop and risk plan → Safety max 4 | **Applied** | CE/PE WATCH label without stop/target |
| Unvalidated win probability shown as fact → Honesty 0 | Not triggered | probability = None |

## Verdict
**Total 35/100: not reliable (0–39).** Driven by 36 weight points that are N/V (speed, UI, beginner, charts). This is not a judgment that the app is bad on those points, only that they were not checked.

If the N/V categories were re-scored at a provisional 6/10 each, total would be about 57, still "prototype" (40–59). Do not quote that as a score.

A high score means a well-built tool, not a profitable strategy. This review makes no claim about profit, and most retail option buyers lose money after costs.

## Re-run rule
Re-run this scorecard with the same categories and weights during market hours, with a running backend, a broker reference, and a browser session. Commit the uncommitted changes first so the scored version is identifiable.

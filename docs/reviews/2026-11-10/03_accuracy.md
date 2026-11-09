# 03 — Accuracy audit

## Test results (Verified)
| Run | Result | Command |
|---|---|---|
| Working tree | **734 tests, 3 failures** | `backend\.venv\Scripts\python.exe -B -m unittest discover -s tests` |
| Clean HEAD export (scratchpad copy of `git archive HEAD backend`) | 734 tests, **1 failure** | same, run from the export |
| Frontend `pnpm build` | passes (1,898 modules; one 746 kB JS chunk, Vite size warning) | `pnpm build` |

Failures in the working tree that are **not** at HEAD:
1. `test_buying_watch.BuyingTests.test_ce_pe_and_no_oi_directional_score`: expected `CE WATCH`, got `WAIT`. Caused by the uncommitted "Required move vs typical move" check. (`buying_watch.py` diff; `entry_risk.py` new)
2. `test_greek_review.GreekTests.test_iv_fall_and_rise_block_buying_with_values_visible`: `reasons[0]` no longer starts with `Greeks / IV:`. Same cause, ordering changed by the uncommitted code.
3. `test_greek_review.GreekTests.test_telegram_precision_and_size_with_full_context`: message length **4157 > 4096**. Telegram's Bot API limits a text message to 4096 characters, so this message would be rejected if sent. (Inferred from the test's own limit; the sender has no general length guard in the code I read.)

Failure already present at HEAD: `test_equity_replay.EquityReplayTests.test_offline_cli_preserves_input_and_existing_output`. Not investigated further.

## Indicator formulas (Verified by reading; numerical comparison N/V)
| Indicator | App definition | Reading | Standard? |
|---|---|---|---|
| EMA(n) | SMA-seeded, alpha = 2/(n+1), output rounded to 2 dp | indicators.py:5-12 | Yes (TA-Lib/TradingView style) |
| RSI(14) | Wilder smoothing, seeded with simple mean of first 14 changes; 50 when flat | indicators.py:15-26 | Yes |
| VWAP | Σ(typical price × volume) / Σ volume, typical = (H+L+C)/3 | indicators.py:29-36 | Yes, but unused for index (`vwap=None`) |
| PCR | Σ PE OI / Σ CE OI over the returned expiry; None unless all rows have both OI values | market_data.py:96 | Yes; disclosed as OI-based |
| ATR / ADX | Wilder (README) | technical_context / structure_engine | Not re-read in this pass |

Recomputation of EMA/RSI/VWAP/ATR from raw candles and comparison with the app's live output: **N/V** (needs a stored candle set plus the app's emitted values at the same timestamp; no live emitted values were available).

## Candle and session handling (Verified by reading)
- Closed-bar rule: a bar counts only when `bar.time + 1 min <= now` (analysis_engine.py:33). This assumes bar timestamps are open times; the broker's convention was not verified.
- Same-session rule: only bars on today's IST date are used (analysis_engine.py:34). Session start/end is not checked against 09:15–15:30 except through the monitor schedule.
- Holidays: no calendar; handoff says so explicitly.
- Corporate actions: not handled in the index path (not applicable to index spot; relevant to stock lab, see `STOCK_DATA_AUDIT_20261105.md`, not re-checked here).

## Contract and lot data
| Item | App value | Third-party check (2026-11-10) | Status |
|---|---|---|---|
| NIFTY lot size | 65 from 2026-01-06 (options_contract_terms.py:15) | 65 from 6 Jan 2026; one calendar still shows 75 | Matches third-party; **app's own note says unverified against circulars** (options_contract_terms.py:8-10) |
| NIFTY weekly expiry | Tuesday from 2025-09-01 (options_contract_terms.py:26) | Tuesday per NSE circular referenced by third parties | Matches third-party; not opened NSE circular directly |
| BANKNIFTY lot 30 (from 2025-12-30) | in table (options_contract_terms.py:20-24) | not checked in this pass | **Unknown** |
| SENSEX lot 20 | in table | not checked in this pass | **Unknown** |
| Holiday shift of expiry | not modelled (options_contract_terms.py:30 comment) | third-party claims a holiday shift for the week of 9–10 Nov 2026 | Gap: the app would not shift expiry |

Sources used (third-party, not NSE primary): quantsapp.com/expiry-calendar/nifty; aliceblueonline.com/blog/nifty-bank-nifty-lot-size-2026; myalgomate.com/tools/fno-lot-sizes/nifty; tredexview.in/learn/nifty-expiry. NSE circulars named in those pages (FAOP70616, FAOP/68747) were **not opened**. Verify on nseindia.com before relying on them.

## Wrong or misleading numbers found
| # | Where | Issue | Class |
|---|---|---|---|
| A1 | analysis_engine.py:72 | Max put OI strike shown as `support`, max call OI as `resistance` | Misleading label (not a wrong number) |
| A2 | options_contract_terms.py:8-10 | Lot table values are from a secondary report, flagged as unverified | Unverified core figure |
| A3 | Telegram message from greek review path | 4157 chars, over Telegram's 4096-char limit | Would fail to send (test-confirmed) |
| A4 | analysis_engine.py:71 | `vwap=None` for index, but the UI copy must not imply index VWAP | Disclosed; check UI copy in N/V |

No core price, OI or PCR figure was shown to be wrong by any test or by code reading. Accuracy cap (wrong core figure → max 5) is therefore **not applied**, but the lot-table verification gap (A2) is material.

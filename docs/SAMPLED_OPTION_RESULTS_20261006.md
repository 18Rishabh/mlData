# NIFTY / SENSEX sampled option study - 6 October 2026

**This study does not establish a reliable option-buying advantage.**

Read-only study of retained Telegram-delivered confirmed setups. This is historical
price observation, not a backtest of the new CE/PE planner or its risk limits.
No trading thresholds were tuned and no live behavior was changed.

## Primary 15-minute observation

| Population | Events | Measured | Median bid-minus-ask per unit | After hypothetical extra INR2/unit |
| --- | ---: | ---: | ---: | ---: |
| NIFTY | 20 | 15 | -0.85 | -2.85 |
| SENSEX | 20 | 15 | 4.20 | 2.20 |
| Combined | 40 | 30 | 1.52 | -0.48 |
| 30-minute-spaced alerts, combined | 27 | 20 | -4.50 | -6.50 |

Values are rupees per option unit, NOT per lot, trade profits or account returns.
Spread is included by comparing initial ask against later bid. Additional cost
allowances are arbitrary sensitivity inputs, not broker fee/tax estimates.
Positive endpoint percentages are not trade win rates and are not promoted here.

## Coverage and secondary horizons

40 events:20per index, across six represented sessions Sep25,29,30,Oct1,5,6.
At15m,30measured;9excluded same-day/expired contracts;1session-censored.
Represented sessions do not prove complete monitoring or unbiased event selection.

| Horizon | Measured combined | Median per unit | After extra INR2/unit |
| --- | ---: | ---: | ---: |
| 5 minutes | 31 | 0.90 | -1.10 |
| 15 minutes | 30 | 1.52 | -0.48 |
| 30 minutes | 29 | 0.80 | -1.20 |

## Interpretation

The primary combined median is only +1.525/unit before extra costs and -0.475
after an illustrative2/unit allowance. The30-minute-spaced sensitivity gives
20measurable15m observations with median -4.50 before extra costs. Spacing is
chosen by event time before checking outcomes; it reduces repeated alerts but does
not establish statistical independence or perfectly nonoverlapping quote windows.

SENSEX30m has positive observations in this small sample, but selecting it after
seeing outcomes would be exploratory, not an independently validated strategy.
Pooling contracts with different premiums/scales is descriptive, not account sizing.
No comparison against a matched option baseline or untouched holdout was performed.
Neither these medians nor this small sample establish positive/negative expected
profit for the new strategy. Six correlated sessions are not sufficient evidence.

## Reproduction and limits

Protocol fixed before first run: SAMPLED_OPTION_PROTOCOL_20261006.md.
Implementation: research/paper/sampled_options.py.
Read-only cloud orchestration: .verification/run_sampled_options.py.
Detailed local results: .verification/sampled-options-20261006.json.
JSON SHA256: 62eefda109913d2372bddc57dbdc56ce723b1adb150b7faf16228965d02692e7.

Archive changes/retention may change later reruns. Persist this result and protocol.
Exact selected contract IDs and receipt timestamps are in the local result rows.
Creation timestamps proxy signal availability; exact Telegram receipt is not used.
ATM selection uses the first post-event snapshot within90s, not the eventual outcome.
Expiry/strike/side/security ID must match at each later endpoint. No substitute
contract, previous quote, next session or fabricated fill is used. The observation
horizons start at the initial quote receipt, not the candle time.

No quote-source timestamp, intraminute path, stop/target ordering, guaranteed fills,
dated lot-size validation, tax computation, overnight analysis or risk-size simulation.
Underlying setup events span old rules and are not the full new retest strategy.
No market evidence was inserted into production and no real orders were placed.

## Next research step

Keep deployed WATCH/WAIT and budget tools as observations. Freeze the exact new
setup/retest/exit rules, then record their decisions prospectively with rule version,
contract and original availability times. Reserve separate future sessions for
evaluation. Record cost/slippage sensitivity and missing exits; do not choose a
strike, horizon or indicator only because this sample happened to favor it.
Overnight direction remains WAIT pending separate research.

Validation:47offline paper-research tests passed, including new exact-contract,
timestamp, expiry, quote validity and endpoint-cost checks.

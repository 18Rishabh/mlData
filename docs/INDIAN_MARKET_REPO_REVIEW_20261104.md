# Indian-market integration and GitHub review

Reviewed: 4 November 2026. Research and proposed integration only; no third-party
code installed, executed or deployed. Repository documentation describes intended
capabilities, not independently verified data quality or strategy performance.

Implementation follow-up: the first offline index-outcome stage and report-viewer
support are now implemented locally; see [usage and validation](INDEX_STUDY.md).
This research comparison remains a record of the prior review. Automatic data
collection, option studies and Monte Carlo scenarios remain pending.

## Recommendation

Adapt selected concepts from day-trader-skill into Index Desk's existing offline
research tools. Keep Dhan data adapters, cloud-only renewal ownership and the
analytics-only boundary. Start with historical index setup outcomes; add option
return studies only when exact-contract data supports them. Monte Carlo scenarios
can be an optional research output, explicitly separate from historical results.

Installing agent instructions alone does not add dashboard features, obtain data
entitlements or make a strategy valid for NSE/BSE.

## Existing implementation verified locally

- [Paper research](../research/paper/README.md) already describes offline replay,
  provenance checks, a ledger and the browser-local report viewer.
- [Opening-range replay](../research/paper/strategy_replay.py) currently supports
  NIFTY only. It uses the first 15 completed one-minute bars and two consecutive
  closes, supplied dated contracts, explicit research capital/costs and subsequent
  valid quote evaluation. This is distinct from the production setup engine and
  from the upstream skill's first-five-minute-close trigger.
- [Sampled option study](../research/paper/sampled_options.py) compares matching
  contracts at recorded receipt-time endpoints. It explicitly does not establish
  fills, stop/target outcomes or trade win rates.
- Existing documentation records missing documented book timestamps and no strict
  recorded-data replay readiness. No new archive audit or production check was
  performed in this review.

## Repository shortlist

| Repository | Observed capability | Fit and limitations |
| --- | --- | --- |
| [Jakeschincariol/day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill) | Eleven skills, standard-library Python, US chart scans, closed-bar entry checks, exit planning, historical ORB replay and time-slot candle resampling | Useful replay/reporting ideas; requires Indian sessions, instruments and providers. Broker execution and US political-disclosure workflows are outside scope. MIT license file verified. |
| [dhan-oss/dhanhq-skills](https://github.com/dhan-oss/dhanhq-skills) | Official Indian-market agent skill; market-data, instrument, option-chain and backtesting references; also order workflows | Closest broker-specific reference for our stack. Select data/reference concepts only; unrestricted installation brings capabilities beyond the project's scope. Repository lists MIT. Data APIs require an active data plan according to its README; this review did not verify account entitlement. |
| [dhan-oss/DhanHQ-py](https://github.com/dhan-oss/DhanHQ-py) | Official Python SDK with historical candles, quotes, option chains and feeds, plus execution features | Use as protocol/reference cross-check. No need to replace our async provider or renewal manager. MIT. No SDK installed or authenticated endpoint tested. |
| [marketcalls/vectorbt-backtesting-skills](https://github.com/marketcalls/vectorbt-backtesting-skills) | India-oriented templates, benchmark reporting, cost examples, walk-forward and robustness guidance | Good research/reporting reference. Inspected backtest skill loads root environment, defaults to OpenAlgo and hardcodes lot/fee examples; these must not become production defaults. README states MIT; standalone LICENSE URL returned 404, so pin and retain complete attribution/permission text before copying substantial code. |
| [marketcalls/openalgo](https://github.com/marketcalls/openalgo) | Broad broker integration and trading platform | Potential future broker-abstraction reference; adding another running platform is unnecessary for current Dhan analytics. Repository identifies AGPL-3.0; examine applicable terms before code reuse. Not selected as a dependency. |
| [jugaad-py/jugaad-data](https://github.com/jugaad-py/jugaad-data) | NSE stocks, indices, F&O bhavcopies and RBI data with caching | Candidate for offline/EOD data experiments, subject to endpoint and coverage testing. Does not establish intraday book history. Inspected package metadata declares the nonstandard license string `YOLO`; permissions need clarification before copying code. |
| [BarathGB007/nse-options-data-collector](https://github.com/BarathGB007/nse-options-data-collector) | Upstox-based forward collection of chains/Greeks/OI to Parquet at 15-minute intervals | Useful storage/collection reference. Requires a different provider connection, is forward collection rather than a historical archive, and 15-minute sampling cannot resolve intrabar fills. Repository lists MIT. |
| [VaibhavYDev/NSE-Options-Backtester](https://github.com/VaibhavYDev/NSE-Options-Backtester) | Streamlit options research with bhavcopy import and strategy/metric examples | UI/reference candidate only. Daily bhavcopy cannot establish intraday event order, executable quotes or intraday VWAP. Repository advertises flat brokerage examples; not a verified complete cost model. MIT listed; only two commits displayed at review, with no independent correctness audit performed. |

No maintenance ranking is established: displayed commit counts are a point-in-time
size signal, not proof of recency or correctness. This review inspected selected
README/source/metadata pages; it did not run upstream test suites or perform a
complete security audit.

## What changes for India

1. **Sessions:** Asia/Kolkata, exchange-specific dated sessions, holidays and special
   sessions. Avoid copying the US 09:30-16:00 calendar or assuming every weekday is
   a normal trading session.
2. **Contract identity:** dated exchange/security ID, exact expiry, strike, side,
   lot and tick metadata. Do not hardcode current lots or a weekly expiry weekday
   across historical dates. SENSEX needs BSE coverage checks separately from NSE.
3. **Signal semantics:** preserve existing production confirmation and freshness
   rules. Give every research variant its own version and compare it explicitly;
   the upstream first-close ORB must not silently replace our two-close rules.
4. **Costs:** dated, configurable brokerage, applicable statutory/exchange charges,
   slippage and spread sensitivity. Verify authoritative schedules at implementation
   time rather than adopt a repository's percentage or flat-fee example.
5. **Evidence:** keep signal outcomes in index points separate from option returns,
   historical results separate from resampling scenarios, and assumed fills separate
   from documented executable-book evidence. Missing observations remain missing.

## Historical options limitation

[Dhan's official expired-options documentation](https://dhanhq.co/docs/v2/expired-options-data/)
describes minute-level rolling ATM-relative data, up to five years, with at most
30 days per request. Documented fields include OHLC, IV, OI, volume, strike and spot;
the response does not supply historical bid/ask books. Coverage and subscription
access were not tested here.

Inference: an ATM-relative series can change strike. Concatenating it and calling
the result one held option's return would be invalid. Exact contract continuity,
expiry identity and data gaps need validation; do not synthesize book timestamps
or inject OHLC into the strict quote replay as if it were executable liquidity.
OHLC-only studies can still be useful under a separate, explicit fill model.

## Proposed implementation sequence

1. Add a bounded offline index-outcome report for completed-bar setups, with a
   versioned rule, dated session input, coverage/skip counts, index-point movement
   and excursion statistics. Report simultaneous stop/target touches as ambiguous
   or under an explicit conservative assumption. No index-unit account P&L.
2. Add read-only historical-data import/cache validation with hashes, download
   provenance, session coverage, duplicate/gap checks and explicit historical
   availability assumptions. Historical download time is not original live bar
   availability. Reuse approved adapters; do not start another renewal owner.
3. Extend the existing report viewer with a distinct index-study schema, before
   presenting results in Overview or Telegram. Keep strategy experiments offline.
4. Evaluate exact-contract option OHLC research separately, with dated lots/costs
   and a disclosed fill model; retain the strict recorded-book engine unchanged.
5. Optionally add seeded Monte Carlo sensitivity and chronological out-of-sample
   comparisons. More simulated paths do not create more independent observations
   or calibrated probabilities; never label them validated live win odds.

Meaningful checks before release: incomplete sessions, missing bars, forming bars,
contract changes, holiday/special-session inputs, zero versus missing values,
intrabar ambiguity, no lookahead, deterministic seeds, chronological holdouts and
mobile report rendering. Deployment requires a new explicit request.

## Additional source inspected

- [Upstream simulation implementation](https://github.com/Jakeschincariol/day-trader-skill/blob/main/trader-timemachine/timemachine.py)
- [Upstream entry rules](https://github.com/Jakeschincariol/day-trader-skill/blob/main/trader-entry/SKILL.md)
- [India-oriented backtest instructions](https://github.com/marketcalls/vectorbt-backtesting-skills/blob/master/.claude/skills/backtest/SKILL.md)
- [jugaad-data package metadata](https://github.com/jugaad-py/jugaad-data/blob/master/pyproject.toml)

No application tests were rerun for this documentation-only review. No credentials,
environment, dependencies, cloud process, delivery owner or production data changed.

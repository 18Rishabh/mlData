# CE/PE decision workspace: research and implementation plan

Research date: 7 November 2026. Status: proposed design; no production strategy, paper account, alert rule or broker execution was changed for this research. The companion preview uses fabricated values. It is not a current market assessment.

Revision: the source-checked review in section 12 adds a collector-first sequence, explicit behavioral controls, a trial registry and empirical score reporting. It takes precedence over the original phase ordering where they differ. Collection itself has not been activated.

## 1. Confidence and scope

Engineering confidence is high for an explainable, testable research terminal and separate options paper account. A profitable edge and trustworthy trade probabilities are not established. No percentage confidence in future profits is justified by the current project evidence.

Start with **NIFTY intraday long CE/PE**, one versioned breakout/retest setup, non-expiry-day contracts and no overnight carry. Expand BANKNIFTY/SENSEX only after instrument-specific qualification. Overnight, expiry-day buying, option selling and broker order placement are outside v1. A sell action in the proposed paper account only closes an existing long option.

The desired sequence is: trustworthy data → explainable watch → conditional paper entry → exact-contract outcomes → independently tested probability. An attractive interface must never make uncertain data appear executable.

## 2. What the project already has

Reviewed the session handoff, README, source and existing research records. Historical deployment notes describe earlier versions; no live market/account/entitlement inspection was performed in this planning turn.

| Existing foundation | Reuse | Remaining work |
| --- | --- | --- |
| [Buying watch](../backend/app/services/buying_watch.py) | Closed 5m/15m DEMA alignment, RSI/ADX/ATR, confirmed setup, room-to-reference and option/Greek checks | Family-level explanation, immutable decisions, validated ranking; current WATCH is not a probability |
| [Option watch](../backend/app/services/option_watch.py), [Greek review](../backend/app/services/greek_review.py) | Exact ATM contract screen, bid/ask, IV/Greeks and matching-strike comparisons | Multi-contract ranking, historical calibration and qualified source timestamps |
| [Contract metadata](../backend/app/services/contract_metadata.py) | Matched expiry/strike/side/security ID/lot metadata | Point-in-time historical metadata and tick-size validation |
| [Paper-plan observations](../backend/app/services/paper_plans.py) | Frozen setup/contract identity, prospective observations, restart baselines | This is not an options account: no fills, capital reservation or account P&L |
| [Dhan diagnostic stream](../backend/app/services/dhan_stream.py) | Binary decoding, OI/five-level depth and feed diagnostics | It explicitly does not supply signal candles/alerts; promotion requires separate parity/freshness/recovery qualification |
| [Clear chart](../frontend/src/ClearChart.jsx) and Telegram chart | Lightweight Charts, synchronized panels, clean presets, candle inspector, Mini App SDK | Dedicated decision workspace, option premium and immutable decision replay |
| Stock paper account and paper Telegram bot | Operational patterns, owner lock, audit/dedup, read-only Mini App | Separate options schema/ledger and clearly separated account selector; do not reinterpret stock positions as option lots |
| News assessment/context | Dated sources, relevance and cached/unavailable states | Point-in-time news features, corrected-story handling and independently tested incremental value |

The [earlier sampled-option study](SAMPLED_OPTION_RESULTS_20261006.md) explicitly found no reliable buying advantage. Its combined 15-minute median was +1.52 per unit before an illustrative extra ₹2 cost allowance and −0.48 afterward. This was a small, correlated, incomplete endpoint study, not a strategy backtest or probability calibration. It is a warning against relabelling existing WATCH checks as validated recommendations.

## 3. Research findings and data decisions

### Documented provider capabilities

**Chain:** Dhan documents all-strike OI, IV, Greeks, volume, best bid/ask, quantities and IDs, plus expiry discovery. Its documented chain cadence is one unique request per three seconds; it also notes OI updates more slowly than price. Reuse the shared broker pacing/cache rather than having every page/bot poll independently. [Dhan option chain](https://dhanhq.co/docs/v2/option-chain/).

**Expired history:** Dhan documents rolling minute-level expired-option OHLC, OI, IV, strike and spot, up to five years, in requests spanning at most 30 days. Relative-strike coverage differs by contract category. This documents a potential source, not our entitlement, actual completeness, or historical bid/ask. Critically, ATM-relative data is not automatically a continuously held fixed-strike contract. [Dhan expired options](https://dhanhq.co/docs/v2/expired-options-data/).

**Live feeds:** Dhan documents a binary WebSocket price feed and a separate depth service. The depth documentation supports NSE equity/derivatives, with 20-level subscriptions and a one-instrument-per-connection limit for 200 levels. Begin with a small instrument set and five-level data; qualify 20 levels only if useful and entitled. Do not promise BSE depth parity from this NSE-specific contract. [Live market feed](https://dhanhq.co/docs/v2/live-market-feed/), [full depth](https://dhanhq.co/docs/v2/full-market-depth/).

### Distinctions the UI and model must preserve

- **OI is position inventory, not aggressor flow.** OI changes depend on both counterparties opening/closing. A rise does not prove call writing, put buying or bullish support. Label price/OI combinations as hypotheses, and retain their measurement window. The OIC explanation establishes this accounting distinction; its US clearing cadence is not assumed to describe NSE intraday updates. [OIC open-interest explanation](https://www.optionseducation.org/referencelibrary/faq/general-information).
- **Resting book depth is not executed volume.** Show depth imbalance as displayed liquidity, with persistence and cancellation/replenishment observations when supported. Do not call a large bid wall guaranteed demand, spoofing, or institutional buying.
- **Footprints require executed volume by price and a defensible trade-side classification.** GoCharting's footprint documentation describes bid/ask traded volume within candles. A sampled chain or ordinary OHLC bar cannot reproduce that. Our available retail-feed semantics must be audited for dropped/coalesced trades and cumulative volume before claiming such a product. If classification is inferred, label it estimated; if inputs are inadequate, keep footprint/CVD unavailable. [GoCharting footprint](https://docs.gocharting.com/docs/charting/chart-types/cluster-aka-footprint-chart).
- **Index spot has no directly traded volume/order book.** Use a separately identified near-month future for traded volume/VWAP/depth context. Show basis and contract roll; do not place futures-price volume levels on a spot-price axis without an explicit, qualified transformation.
- **Option premium depends on more than direction.** IV and time affect long-option value. Greeks are local sensitivities, not a validated future premium forecast. Verify units, especially theta, before timed scenario arithmetic. [OIC long-call mechanics](https://prd-web.optionseducation.org/strategies/all-strategies/long-call).

### Acquisition/quality checklist before making entry eligibility available

1. Verify available broker history/feed/depth permissions using bounded read-only requests; no paid subscription changes as part of this plan.
2. Select sample normal, gap, volatile and expiry-adjacent sessions. Audit bar completeness, exact identity, strike/expiry changes, lot/tick changes, OI/volume units and IV/Greek ranges.
3. Store exchange event time when supplied, source timestamp semantics, receive time, knowledge/availability time, original payload hash, feed generation and gaps separately. Last-trade time is not automatically order-book time. Do not silently convert a missing timestamp into zero age.
4. Validate clocks independently per feed; the existing diagnostic stream's clock convention is not authority to shift other feeds. Reconcile REST/stream spot and option books during real sessions.
5. Classify data as exact-contract bars, qualified quote observations, full trade prints, displayed depth or approximations. Never merge those evidence tiers into one accuracy claim.
6. Archive a small near-ATM contract universe prospectively. Preserve selected contracts until positions/plans terminate, even if ATM moves. Apply storage quotas/retention with export-before-prune for research evidence.

## 4. Decision model: gates before score

Every decision has separate **eligibility**, **setup score**, **evidence coverage** and **probability**. A high score cannot override a hard blocker. CE and PE are evaluated separately; they need not sum to 100 and both can be unattractive.

Hard gates include supported session/calendar, exact contract/lot/tick identity, completed signal candle, required warmup, fresh coherent input times, usable non-crossed two-sided book, maximum spread, pilot expiry policy, known risk budget and capacity, no active duplicate/overlapping exposure, event policy, valid trigger/invalidation and sufficient room to the next opposing level. Unknown mandatory input means DATA BLOCKED, not a pass. Optional missing inputs remain visible and do not silently change the denominator or promote eligibility.

### Initial explainable score specification (research hypothesis)

| Family | Maximum points | Candidate evidence | Opposing evidence |
| --- | ---: | --- | --- |
| Structure and location | 25 | Confirmed break/retest, higher-timeframe level, usable target room | Failed break, nearby opposing zone, extended entry |
| Trend/regime | 20 | Completed 5m/15m alignment, slope and directional persistence | Mixed frames, sideways regime |
| Momentum | 10 | ADX/DI context, restrained RSI, candle displacement | Exhaustion/divergence or weak strength |
| Traded participation | 10 | Time-of-day relative volume, qualified futures VWAP context | Thin participation; missing volume unknown |
| Chain positioning context | 10 | Matching-contract OI/price/volume changes and strike distribution | Opposing concentration/changes; never automatic writer labels |
| Option suitability | 15 | Spread-adjusted premium response, DTE, delta/IV sensitivity | IV shock/crush exposure, excessive decay or poor premium response |
| Quote/execution suitability | 10 | Fresh coherent book, affordable whole lots and realistic displayed capacity | Wide spread, thin/disappearing quantity, delayed data |

These weights total 100 and are **proposed, unvalidated constants**. Freeze a version before testing. DEMA/EMA/MACD agreement belongs inside related families, not three independent votes. RSI and MACD do not become independent evidence merely by adding points. Do not include an indicator unless an ablation test and cost-adjusted holdout support its incremental usefulness.

Each matrix row exposes value/unit, timeframe, source/availability time, supported/opposing/mixed/unavailable, family contribution, reason and whether it is a hard block. Use four states rather than “everything else is bearish.” Display fixed-denominator points and weighted coverage; do not rescale 5 available checks into a misleading 100/100. A missing mandatory input withholds the decision score from the headline; diagnostics may still be inspected.

News is a separate relevance/event-risk panel initially, not free bullish/bearish score points. Deduplicate syndication; preserve first-seen/publication times and later corrections. Date-only historical items cannot act as minute-level predictors. Scheduled high-impact events use a predeclared buffer; unscheduled/missing coverage is explicit. Test whether sentiment adds value beyond price/volatility before letting it change direction or probability. Language-model summaries can explain attributed facts offline/asynchronously, but cannot invent levels, probabilities or entry gates.

## 5. Candle selection and lifecycle

Initial hypothesis: higher-timeframe alignment plus a buffered break of a pre-existing level, followed by a completed held retest. V1 supports this one family symmetrically for CE/PE; rejection/reversal and opening-range variants are separate experiments later.

Lifecycle: **DATA BLOCKED → WAIT → WATCH → TRIGGER CONFIRMED → PAPER ELIGIBLE → PENDING VIRTUAL FILL → OPEN → EXIT PENDING → CLOSED / UNRESOLVED**. Cancellation/expiry can terminate watch/pending states. A no-trade choice is a useful outcome.

The chart distinguishes setup candle, confirmation candle, decision availability and later virtual fill. A pivot becomes available only after its confirmation bars. No marker is backdated as if the level or signal were known earlier. Tap any candle to see the decision as known then, including opposing evidence. Live forming candles are explicitly provisional and cannot finalize entry qualification.

Freeze setup ID/version, source snapshot IDs, original level/stop/target rules, exact option, first eligible quote, validity window, score decomposition and risk model. Do not switch a plan into the new ATM contract or move its invalidation to improve retrospective outcomes. A newly qualified signal can notify immediately; a 15-minute summary schedule must not delay it.

## 6. Risk/reward and the separate options account

Keep underlying structure and option-premium risk in separate, clearly labelled units. An underlying target is not an option target, and underlying R:R is not premium R:R.

Let A be assumed option entry premium including entry slippage, S the intended executable stop-side premium after assumed stop slippage, T the intended target bid after target slippage, L the verified contract lot size, and C all additional round-trip costs per lot. Then:

- Planned risk per lot = (A − S) × L + C, provided A > S.
- Planned reward per lot = (T − A) × L − C, provided the result is positive.
- Planned premium R:R = planned reward / planned risk.
- Lots are floored by the minimum of affordable premium debit, available per-trade/day/open-risk budget and tested liquidity capacity. If one lot does not fit, show **NO SIZE AVAILABLE**.

Do not double-count slippage/spread inside C. Reserve daily/open risk atomically across relevant accounts/index exposures, with an explicit scope. Display planned stop risk **and full premium debit at risk**; stop fills and stated R:R are not guaranteed. Revalue existing longs using qualified bid observations, not LTP/midpoint. Missing bids produce unknown marks; do not assume zero or liquidation.

The project previously recorded a ₹100,000 / ₹3,000 per-trade / ₹5,000 shared-day profile. Show it as saved context and require review of current balances, costs, losses and open risk before starting; do not assume those historical limits remain the user's preference or are synchronized with real holdings.

Underlying invalidation, premium protection, time stop, session cutoff, volatility/event controls and maximum exposure are frozen per strategy. If a trigger occurs but no qualifying subsequent quote exists, record unfilled/unresolved. Persist intended exits through source gaps/restarts and fill only on a qualifying later observation; do not fabricate an exit at the trigger price. Book snapshots cannot prove exchange fills, queue priority or complete liquidity. Partial-fill/depth-consumption assumptions must be versioned, or restrict v1 to a conservative capacity-capped sampled-fill model with explicit limitations.

## 7. Historical validation and probabilities

### Three evidence lanes

1. **Synthetic:** deterministic scenarios test arithmetic, lifecycle, colors, risk and notifications. Always SYNTHETIC; never mixed into market training or performance metrics.
2. **Historical:** reconstruct features only from data available at the decision time. Exact held contract and dated metadata are mandatory for a contract-return study. Never splice rolling ATM premium bars into one position. If rolling history cannot reconstruct fixed identity, restrict it to feature exploration and obtain a suitable dataset or collect prospectively. Candle-only outcomes cannot validate depth/footprint/quote-fill filters; missing intrabar order remains unresolved or a separately labelled conservative assumption.
3. **Prospective paper:** record all decisions, eligible/unfilled/blocked cases and exact books after launch. Compare the same frozen policy with historical assumptions. Never backfill a missed decision using later knowledge.

Use chronological expanding/rolling development folds with a separate calibration period, then a final untouched future block. Purge overlapping label horizons across boundaries and use a time embargo appropriate to the holding horizon. Group dependent signals/contracts by session; random candle splitting is unsuitable. Scikit-learn documents time-ordered splits and a gap, but its gap parameter alone is not an implementation of event-level purging. [TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html).

Compare a simple fixed breakout baseline and the existing watch rule under identical opportunity, timing and cost assumptions. Add feature families one at a time, retain failed experiments, and correct for repeated search/selection. Repeatedly inspecting the same holdout compromises it; research on backtest overfitting explains why an impressive selected backtest is insufficient. [Bailey et al., Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf).

Report filled/unfilled coverage, unresolved labels, net expectancy, return distribution, maximum drawdown, consecutive losses, adverse/favorable excursion, spread/slippage sensitivity, holding time, opportunity count and clustered uncertainty. Separate CE/PE, regime, time of day, DTE and index. Costs include current validated brokerage/statutory assumptions; run at least baseline and adverse cost/latency cases. No preferred strategy is selected from win rate alone.

### Probability contract

Initially show **Probability unavailable — validation pending**, even for a high setup score. A future model estimates a precisely defined event, for example:

> Probability of positive net paper P&L for this exact selected option under the frozen stop/target/time-exit policy, conditional on a qualified virtual fill.

Show fill eligibility/probability separately if modeled. Target-before-stop within a fixed horizon is a different event; do not substitute it for net profitability. Time exits, no-fills and unresolved outcomes must not be silently dropped or relabelled as losses/wins. Define censoring and show missingness sensitivity; selective usable-label coverage can bias results.

Begin with a simple regularized baseline model. Fit preprocessing and calibration only on earlier training/calibration data, never final evaluation. Evaluate reliability curves, Brier score, log loss, calibration slope/intercept and discrimination; Brier alone does not isolate calibration. Expose version, target event, horizon, applicable regime, effective session/trade counts, period and uncertainty alongside probability. [Scikit-learn calibration](https://scikit-learn.org/stable/modules/calibration.html).

Predeclare tolerable uncertainty/calibration deterioration and evidence coverage before testing. Do not use an arbitrary “100 trades” or “20 days” rule as proof of reliability. Suppress probabilities for sparse regimes, drift, missing mandatory features, changed costs/contract definitions or expired calibration. Estimated net value must use the full observed gain/loss/time-exit distribution; a binary p×target−(1−p)×stop shortcut only applies to a genuinely binary payoff model.

## 8. UI: accessible decision first, advanced evidence on demand

### Navigation

Add a top-level **CE/PE** destination, not buried in More. On mobile use Overview / CE-PE / Paper / News / More, subject to an explicit whole-nav review. Overview gets one compact deep-link card. Paper has separate Stocks and Options tabs and SIMULATED / MARKET PAPER badges. Opening a page never starts a run.

### Desktop and phone layouts

- **Decision header:** side or WAIT, exact contract, time/age, strategy mode and eligibility. Separate score, coverage and probability. One primary action: inspect or add to a paper watch; no broker buy button.
- **One-minute read:** why this setup, strongest supporting evidence, strongest objection, what must happen next, expiry/validity and available risk size. Avoid a wall of 20 indicators.
- **Clean chart:** price, two nearest supports/two nearest resistances, one relevant demand/supply zone per side and only setup/confirmation/fill markers. Merge near-identical levels by a declared tick/ATR tolerance; preserve provenance. Show “next” versus “major” and distance/room explicitly.
- **Technical preset:** optional DEMA10/20/50 or EMA family, with RSI/ADX in separate synchronized panes. Default excludes long marker text and redundant overlays. Clicking a marker opens a candle drawer, rather than printing paragraphs across candles.
- **Paired premium chart:** same selected time, exact option identity, bid/ask when available, proposed premium stop/target and observed virtual fills. Never overlay index and premium values on one unlabeled axis. Desktop can use synchronized columns; phone switches between them while retaining time/zoom.
- **Evidence matrix:** Supporting / Opposing / Unknown groups, expandable numeric details and a “changes since last decision” view. No green pass for missing data.
- **Risk drawer:** planned loss, full debit exposure, net premium R:R, lot size, assumed costs and sensitivity to spread/IV/time. No infeasible lot suggestion.
- **Order-flow workspace:** separate underlying-future depth ladder, persistence heatmap and historical depth only for actually recorded periods. True footprint, delta and CVD stay unavailable until trade semantics qualify. Data tier is visible beside the title. This is inspired by useful order-flow interactions, not a copied GoCharting product or a claim of feature equivalence.

Use teal/check for supported, coral/cross for opposing/invalidation, amber/clock for wait/mixed, grey/question for unavailable and blue for selected/observed. CE and PE have explicit text/arrow badges; red must not mean both “bearish PE opportunity” and “error” without context. Preserve label/shape cues, contrast, screen-reader names, keyboard access, reduced motion and 44px mobile controls. Text adjustment 14–22px; test phone widths 320/390 and desktop. A read-only historical cursor must clearly say AS KNOWN THEN rather than LOOKING LIVE.

### Telegram

Keep image + **Open CE/PE chart** Mini App button. A photo itself cannot provide interactive candles; the Mini App supplies pinch/zoom/pan, the same evidence and adjustable text inside Telegram. Telegram officially supports JavaScript Mini Apps launched from bot buttons/menu. Existing Tailnet access remains; do not silently make the dashboard public. [Telegram Mini Apps](https://core.telegram.org/bots/webapps).

Alert format: PAPER/WATCH mode → state/side and exact contract → reason and objection → underlying condition → premium plan with units → risk/R:R and assumed costs → score vs probability → source/decision/expiry times. Show **DEMO** persistently for simulation messages. Buttons: Chart, Why/risks, Paper account. Proposed commands: /options, /watch, /why, /optionspositions, /optionsreport, /demo. These commands are not implemented by this plan.

Send event-driven newly eligible/invalidated/virtual-fill/exit/data-block updates with durable deduplication; retain 15-minute active-session summaries separately. Group repeated stale warnings; recovery establishes a baseline, not a replay of old entries. Add bot account/scope preferences deliberately so existing stock/chart alerts are not silently changed.

## 9. Fast and reliable implementation

Single data collectors normalize spot/future/options/news into bounded timestamped caches and an append-only evidence stream. A deterministic feature/decision engine produces immutable versioned decisions. UI and Telegram consume that same decision ID, avoiding different calculations. An options paper engine consumes eligible decisions and later qualified quotes; it has a separate persistent ledger and no broker order dependency.

Proposed components: option data normalizer/recorder; feature families; score/gates; lifecycle; premium-risk module; options account/replay; evaluation/calibration jobs; decision workspace and Mini App adapter. Use existing FastAPI/React/Lightweight Charts where suitable. Prototype custom depth/footprint rendering behind capability flags; assess licensing and extension support before committing to an additional chart package.

Keep calculations incremental: price/book updates refresh risk/validity, completed candles finalize structural signals, slower OI/news update their own families. Never block a price update waiting for an LLM/news fetch. Batch broker requests, single-flight chains and share pacing with existing services. Publish UI deltas over a bounded push stream with visible-only polling fallback; do not redraw complete chart histories on every quote.

Initial measurable targets, not observed guarantees: p95 feature/decision processing under 100ms for the bounded v1 universe, accepted-event-to-visible-decision under 500ms on the private network, cached navigation under one second and chart input response under 100ms. Measure provider delay, candle availability, internal compute, browser delivery and Telegram API acceptance separately. Telegram/network/exchange latency is outside a local SLA; no millisecond scalping promise. Benchmark before declaring targets met.

Use a durable decision/outbox transaction, idempotent lifecycle IDs, ordered per-account ledger, restart reconciliation, queue limits and crash-safe reservations. Backpressure must emit a gap marker and block new entries rather than silently drop trading-relevant data. Record rejection/timeout/unknown delivery without automatic uncertain retries. Separate CPU-heavy backtests and image rendering from the live event loop. Preserve cloud token renewal ownership, secret overlays and persistent databases. Structured metrics omit credentials/token-bearing URLs.

## 10. Delivery phases and acceptance criteria

| Phase | Deliverable | Acceptance gate |
| --- | --- | --- |
| A. Data audit | Capability report, dated identities, exact-contract/history samples and recorder design | Gaps, units, clocks, permissions and rolling-strike behavior understood; unavailable features explicit |
| B. Simulation first | Isolated options demo ledger, deterministic scenario playback and read-only UI | CE/PE success/failure, wide spread, missing book, IV shock, stale clock, expiry, gap, restart and unaffordable lot tested; no production account writes or automatic synthetic messages |
| C. Explainable watch | Versioned gates/score/matrix plus candle-linked chart | No lookahead/repainting; score does not override blockers; mobile interaction and coherent decision IDs verified |
| D. Options paper | Exact-contract long-only account, reservations, assumed later-quote fills and Telegram | Atomic risk limits, no accidental real orders, crash/restart exits, unknown marks and event dedup tested; account start remains explicit |
| E. Historical review | Frozen-rule replay, baselines, costs, out-of-time evaluation | Entire opportunity population and unresolved coverage reported; no rolling-ATM trade substitution or historical news leakage |
| F. Probabilities | Held-out calibration and monitoring | Defined target/horizon, reliable coverage and uncertainty acceptable under predeclared gates; otherwise probability stays unavailable |
| G. Operational qualification | Prospective paper evidence and failure drills | Real source delays, recovery, expiry transition, backup/restore, alert/device delivery and drift reviewed; no automatic graduation to live execution |

Planning effort for A–D is measured in several implementation/review cycles, not a one-step deployment. Historical entitlement/identity findings may change scope. Probability qualification also requires independent market observations over time; elapsed trading sessions cannot be compressed by coding faster.

Tests must cover prefix invariance (future data cannot change earlier decisions), point-in-time level confirmation, source skew, missing OI/news/depth, no upward score renormalization, fixed-contract replay, tick/lot/cost arithmetic, stop gaps, pending/partial assumptions, concurrent risk reservation, restarts and storage failures. UI/Telegram test stale/blocked/unknown states, marker selection, zoom, mobile text, account separation and no unintended mutations. Synthetic profitability tests only exercise code. Production checks must distinguish health/API acceptance from human receipt and market-hours behavior.

## 11. Recommended first implementation

Build **data audit + isolated options simulation + clean decision UI** first. This lets the user practise CE/PE entries, understand supporting/opposing evidence and inspect premium risk during off-hours without contaminating the existing stock account or market research. Then qualify the source and enable explicitly configured market paper. Probability is the last evidence product, not an early decorative percentage.

No orders, bot messages, account activation, broker subscription or production deployment were performed for this research plan.

## 12. Source-checked response to the subsequent review

### What changes and what was already covered

Adopt the review's collector-first priority, explicit trade caps/cooldowns, trial registry, point-in-time contract transition tests and descriptive out-of-sample score buckets. Exact-contract identity, OI limitations, historical quote limitations, event-first news, prospective recording, purged/embargoed chronological splits and probability withholding were already specified above; strengthen their acceptance tests rather than treating them as newly solved issues.

### Claim checks and qualifications

**Population outcomes:** SEBI's indexed FY25–FY26 profitability report supports 87.7% loss-making individuals, aggregate net loss of ₹91,685 crore and options accounting for 92% of aggregate individual losses. These are annual population findings, not this strategy's per-trade base probability. Use the dated source in risk education, not as a prior mechanically assigned to each signal. The profitability and trading-behavior studies are separate August 2026 publications. [SEBI profitability study](https://www.sebi.gov.in/reports-and-statistics/research/aug-2026/study-profitability-of-individual-traders-in-the-equity-derivatives-segment-fy25-fy26-_103835.html), [indexed primary report](https://www.sebi.gov.in/web/?file=https://www.sebi.gov.in/sebi_data/attachdocs/aug-2026/1787233506209.pdf), [behavior study](https://www.sebi.gov.in/reports-and-statistics/research/aug-2026/study-trading-behaviour-of-individual-traders-in-the-equity-derivatives-segment-fy25-fy26-_103836.html).

Direct full-PDF retrieval failed during this review; the public report page and indexed primary report summary were accessible. The additional 82.1% pre-cost loss incidence, 59% expiry-day turnover and five-year 0.5% profitability figures were not independently checked against their original tables/denominators here. Do not publish them as fully audited UI facts until that table-level check is complete. In particular, an aggregate turnover share must not be relabelled an individual-only share without checking the population, and five-year persistence is a different endpoint from one-year profit. No inference that selling options is safer or suitable follows from a lower seller loss-maker frequency; loss magnitude and tail exposure also matter.

**Expiry and lots:** NSE specifies Tuesday weekly/last-Tuesday monthly NIFTY option expiry, moved to the preceding trading day when the usual expiry is a holiday. Its 3 October 2025 circular documents 75→65 units, first revised weekly expiry 6 January 2026 and monthly expiry 27 January 2026, with existing quarterly/half-yearly contracts revised on 30 December 2025 EOD. This is more nuanced than applying a universal January trade-date switch. Use the dated contract record and effective transitions, not hard-coded weekdays or 65 for all history. [NSE specifications](https://www.nseindia.com/static/products-services/equity-derivatives-nifty50), [NSE/FAOP/70616](https://nsearchives.nseindia.com/content/circulars/FAOP70616.pdf).

**Statistical methods:** The existing stop/target/time policy is a triple-barrier structure; name and version it explicitly, with actual option-premium observation and cost semantics. Meta-labeling is a candidate take/skip layer over a fixed side rule, not a mandatory recipe or guaranteed source of edge. Compare it with no filter and a simple threshold on identical opportunities, using nested/out-of-fold primary predictions where learned primary models exist. [Research authors' meta-labeling code/papers](https://github.com/hudson-and-thames/meta-labeling/blob/master/README.md).

**Multiple trials:** Add Deflated Sharpe Ratio as an auxiliary selection-bias diagnostic when its inputs/assumptions are defensible. It depends on trial multiplicity, return moments and sampling assumptions; raw trial count is not automatically the number of independent trials. Use fixed-frequency account returns including idle periods, and report uncertainty/serial dependence. A favorable DSR cannot repair leakage, bad fills, missing contracts or false source times. [Bailey and López de Prado, Deflated Sharpe Ratio](https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf).

**Execution regulation:** NSE's FAQ distinguishes client-direct static-IP hosting from broker/provider hosting and says client API orders require tagging, including standardized tags within the 10-orders/second threshold. Therefore “every API user needs a separately exchange-registered strategy/Algo ID” is too broad. Verify current exchange circulars and the broker's actual implementation before any future order adapter. A manual click that submits through our API would still be an API order; calling it manual does not avoid that question. No order adapter is proposed here, and no blanket exemption from other obligations is claimed. [NSE retail-algo FAQ](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/FAQ_Retail%20Algo_03112025_NSE.pdf), [current NSE process page](https://betanseapi.nseindia.com/static/trade/platform-services-non-neat-decision-support-tools-algorithm-trading).

### Revised implementation order

1. **Phase 0 — recorder and capability audit together:** prepare a bounded NIFTY spot/future/chain/exact-option collector immediately; activate only after read-only feed/identity/retention checks. No strategy is needed to record evidence. Continue audit while collecting; do not wait for a model or polished UI. Existing archives are reused only after inspecting their coverage/schema, not assumed to contain complete depth/trades.
2. **Phase 1 — deterministic simulation and costs:** isolated options account, reproducible premium scenarios, date-versioned costs/contracts and a visible cost-hurdle panel. Exercise failures outside market hours without inserting demo data into market archives.
3. **Phase 2 — frozen rule and paper ledger:** lock breakout/retest/entry/exit rules, log the trial, expose supporting/opposing matrices and conditional paper eligibility. Run explicitly configured prospective paper while history is assessed; collecting outcomes must precede probability fitting.
4. **Phase 3 — empirical score evaluation:** report frozen score buckets on untouched later data, with uncertainty, completeness and net payoff statistics. Retain an independent future period after inspecting any bucket chart.
5. **Phase 4 — optional meta-model and calibrated probability:** add only if it improves net outcomes under matched baselines and survives prospective paper. Otherwise retain rules/scores and show probability unavailable.
6. **Phase 5 — operational qualification and extensions:** failure drills, market-hours/device delivery, stable contract transitions and drift monitoring; other indices/expiry-day/overnight remain separate policies. UI and read-only Telegram evolve alongside phases 1–3, not after a probability product is built.

### Phase 0 collector design

The collector is a separately supervised read-only worker, sharing the existing broker client/pacing and cloud-owned authentication. It cannot configure accounts or place orders. Start with one underlying, one identified near-month future, monitored expiry chains and a bounded near-ATM option universe. Pin every watched/held contract through termination; changing ATM does not unsubscribe it. Future rolls create a new instrument series, with basis/roll flags rather than a continuous unmarked splice.

Proposed append-only records:

| Record | Required content |
| --- | --- |
| Instrument versions | Exchange/segment/ID, underlying, strike/side, expiry, lot/tick, source hash, valid-from/to and when that version became known |
| Chain snapshot | Exact expiry, original payload hash, observed OI/IV/Greeks/volume/books, receive/knowledge time, genuine source times when supplied |
| Quote/depth event | Exact instrument, raw/corrected source fields and documented clock convention, receive time, local ingest sequence, connection generation, bid/ask/quantities/levels, quality flags |
| Trade event | Actual supplied trade ID/time/price/quantity and aggressor classification/method if available; distinct from cumulative-volume quote updates |
| Gap/health event | Disconnect, missing packet/unsupported format, reset, backpressure, missing side, clock anomaly and recovery baseline |
| Capture manifest | Schema/normalizer version, session and policy, feed capability, counts, sequence/time ranges, completeness flags, checksums and retention class |

Never manufacture per-field exchange timestamps when the provider supplies only a packet/receipt time. Keep absent book time null; a recent last trade cannot prove a fresh book. A local ingest sequence proves local ordering, not exchange completeness. Capture available raw evidence before deriving features, subject to provider usage rights, with credentials stripped; wire/URL logs must never contain tokens. Bid/ask depth sides require their own freshness/coherence handling. Preserve broker sequence fields when available but do not assume a documented ignored sequence is a guaranteed loss detector.

Use bounded in-memory queues and append-only daily compressed segments with transactional manifest/index updates. Existing application SQLite can hold metadata/decisions; avoid sending all high-frequency depth writes through the stock ledger. Rotate at bounded sizes, enforce disk quotas and export-before-prune. Measure actual bytes/instrument/hour during the audit before selecting retention or 20/200-depth scope. Report a durable gap and block affected features if storage/queue limits are reached. Bootstrap/resubscribe after renewal/reconnect without competing token renewal or retrospective signal replay.

Initial acceptance: deterministic decode/replay, exact-contract retention through ATM movement, instrument-change boundaries, duplicate/reordered events, missing side, provider-reset cumulative volume, clock/skew errors, full disk/queue overflow, restart and gap manifests. Test no market-data writes from demo mode and no capture credentials. Live collector activation and real market-hours record quality are still pending.

### Cost hurdle and behavioral controls

Add a dated cost breakdown for brokerage, applicable exchange/regulatory charges, taxes, spread and assumed slippage, with rounding/per-order rules and uncertainty. Do not treat theta as another statutory transaction fee: it belongs in premium evolution over the holding horizon. If a repricing scenario already includes elapsed time/IV changes, do not subtract those effects again as costs.

Show an indicative break-even underlying move under explicit horizon/IV scenarios, not a single guaranteed move calculated from delta alone. Scenario repricing needs verified Greek/time/IV units; uncertainty or missing required inputs withholds scenario-derived eligibility. The primary feasibility hurdle remains premium net reward/risk after costs and realistic observed spread/capacity. Eligibility requires predeclared conservative assumptions; “plausibly enough move” cannot be an unlogged discretionary override.

Persist per-session maximum entries, maximum concurrent positions, daily loss/open-risk limits and a post-loss cooldown. Entry count, cooldown, realized costs/losses and reservations survive restart and are shared across applicable index/account risk scope. No martingale, automatic size escalation or resetting losses to unlock another entry. Configure these explicitly before paper starts; changing them creates an auditable version, not a bypass. Show remaining budget and cooldown in the decision banner, with a persistent paper-result record including unresolved positions and costs. Extra caution is an operational policy, not evidence that a particular cap or cooldown improves returns; evaluate its opportunity/cost effects too.

### Empirical score buckets and UI refinements

Use predeclared intervals, such as [60,70), [70,80), [80,90), [90,100], without fitting bucket boundaries to attractive results. For each, show period, strategy/score/cost versions, opportunity/fill counts, distinct sessions, complete/unresolved outcomes, positive-net share, mean net payoff and loss tail. Use session/block-clustered uncertainty when observations overlap; suppress sparse or biased estimates rather than rendering a precise-looking percentage.

An observed hit rate is still an estimate of a conditional frequency. It is not magically free of probability interpretation because it sits under a score. Label it “observed in held-out sample,” never “your chance,” and keep calibrated model probabilities separate. Unknown/unfilled cases remain in the coverage accounting. Add the dated population-risk explanation in Learn/risk help; keep the decision header focused on current evidence and constraints.

Adopt the trust strip, marker shapes and decision-ID deep links. Major-versus-nearby S/R includes known-at time and provenance; repeated touches can be correlated and are not independent confirmations. Keep event-driven state alerts plus optional active-session summaries and actual virtual fill/exit/risk events. “State changes only” should not accidentally suppress a new contract/decision with the same WATCH label. Preserve noise coalescing with IDs and validity windows. Existing simulation UI is a design preview; these refinements have not been deployed.

### Trial registry

Record each attempted strategy/threshold/feature/cost/model variant, including failed/abandoned trials: immutable ID, parent hypothesis, reason for change, source/config/dataset hashes, feature availability, barrier policy, splits/embargo, model/calibration pipeline, seed, opportunity population, results, time and who/what evaluated it. Mark a holdout as inspected when results become visible. Do not erase failures or pretend a newly chosen period was untouched. Keep a final future/prospective block outside all selection, with no promotion based on DSR or score buckets alone.

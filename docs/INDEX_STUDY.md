# Indian index outcome study

Implemented on 4 November 2026. The report viewer is now deployed; the study
generator remains an offline local command. This is the first stage of the
[repository integration plan](INDIAN_MARKET_REPO_REVIEW_20261104.md).

The offline [study command](../research/paper/index_study.py) supports NIFTY/NSE,
BANKNIFTY/NSE and SENSEX/BSE. It measures subsequent index movement; it does not
simulate an option position, set a trading budget or send orders/alerts. It uses
original project code informed by the upstream replay concept, with no upstream
package installation or code vendoring.

## Try the synthetic example

From the repository root, create a report at a new filename:

```powershell
backend/.venv/Scripts/python.exe -B research/paper/index_study.py research/paper/index-study.synthetic.json --output .verification/my-index-study.json
```

Open **More > Paper Trading**, then choose the output in **Report file**.
The checked-in [synthetic report](../research/paper/index-study.synthetic.report.json)
can also be opened directly. Its prices and one-hour session are fabricated test
inputs, not actual index prices or an exchange session schedule.

The file remains in browser memory; it is not uploaded. Existing paper-account
reports still work. The command never overwrites an existing output; use another
filename. Omitting `--output` prints JSON to stdout. The command does not load an
environment file, fetch prices, access a broker, renew a token or send Telegram.

## Rule and interpretation

Rule version: `index-orb-15m-two-closes-v1`.

1. The first 15 completed one-minute candles from the supplied session opening
   define the opening high and low. Every one of those candles must exist.
2. The first two consecutive completed closes strictly above the high or below
   the low produce one UP or DOWN observation per session. An inside/equal close
   or a switch of direction resets confirmation. The reference price is the
   second candle's close and its completion time is the signal time.
3. A gap before confirmation withholds that session's signal. Gaps after a valid
   signal withhold only the affected outcome windows. No gaps are filled.
4. For 5, 15 and 30 minutes after confirmation, the report calculates signed
   directional movement and maximum favourable/adverse excursion in index points.
   Only subsequent candles are used, excluding the confirmation candle's extremes.
5. Later incomplete candles, missing candles and outcomes beyond the session close
   remain separately labelled. No signal, no data, a pending session and zero
   measured movement are different results.

For a DOWN observation, a fall is positive directional movement. Excursions are
nonnegative magnitudes. Summary medians use only measured windows and display
their sample counts, plus missing/pending/censored counts. Session-level records
remain available. There is no win-rate, profit or stop/target-order claim; this
version has no stop/target fill model and cannot determine intrabar event order.
It does not replace production Setup Watch rules or the existing NIFTY option
replay strategy.

## Normalized input

Use schema `index-study-input-v1`, with these required fields. The
[synthetic input](../research/paper/index-study.synthetic.json) is a complete example.

| Field | Meaning |
| --- | --- |
| `symbol`, `exchange` | NIFTY/NSE, BANKNIFTY/NSE or SENSEX/BSE |
| `data_kind` | `SYNTHETIC` or `HISTORICAL_BARS` |
| `as_of` | Explicit timezone-aware study cutoff; only candles ending by this time count |
| `source.name` | Short dataset label; never include credentials or private URLs |
| `source.retrieved_at` | Actual timezone-aware export/download completion time; must not predate any supplied candle's end |
| `source.availability_assumption` | Required `BAR_END_ASSUMED`; original live availability is not established by historical candles |
| `sessions` | Chronological `{date, open_at, close_at}` windows; date is the IST session date |
| `bars` | Chronological `{start_at, open, high, low, close}` one-minute candles |

Supply actual dated session windows, including holidays/special sessions as
appropriate. This command does not infer an exchange calendar. Boundaries must be
whole minutes on the same IST date, 17 to 480 minutes apart. Timestamps may use UTC
or an explicit offset. Candle timestamps are starts, not close times.

Invalid, duplicate, unordered, off-grid, out-of-session, nonfinite or inconsistent
OHLC input is rejected. Missing candles remain missing; do not add flat candles
to bridge gaps. Bounds are 1,000 sessions, 100,000 candles and 16 MiB per input file.
Reports carry a SHA-256 of the input bytes for local traceability, not proof of
exchange provenance. Source identity, bar interval and calendar correctness still
need independent validation. In particular, OHLC alone cannot prove that a source
label or an asserted one-minute interval is genuine.

## Saved Dhan chart import

For an already saved one-minute columnar chart response, supply a metadata JSON
with the same fields above **without `bars`**, plus
`source.timestamp_kind = "BAR_START_EPOCH_SECONDS"`. Declare this only after
checking the export's timestamp meaning; the importer never guesses units.

```powershell
backend/.venv/Scripts/python.exe -B research/paper/index_study.py study-metadata.json --dhan-chart saved-index-chart.json --output .verification/historical-index-study.json
```

The saved response must have equal-length `timestamp`, `open`, `high`, `low` and
`close` arrays, either at its root or in a successful response's `data` object.
Epoch values must be integral seconds. All normal validation still applies; the
importer preserves gaps and rejects malformed arrays. The report also stores a
SHA-256 of the saved chart bytes. The supplied symbol/exchange are declarations:
the array export alone cannot independently authenticate instrument identity.

This is a local importer, not a new data subscription or a downloader. No real
historical dataset was fetched or evaluated during implementation. The existing
cloud token stays private and cloud renewal remains the sole owner.

## Validation and remaining work

Verified: offline paper suite (58 tests), frontend unit suite (51 tests), 89 SSR
cases and production build. Headless Chrome checks passed at 1366, 390 and 320px:
actual file imports, keyboard/pointer expansion, missing-versus-zero display,
escaped source text, invalid-import clearing, no horizontal overflow or runtime
errors. Browser API requests were intercepted; no external/broker requests or
mutating API calls occurred. Mobile screenshot inspected. Build retained the
existing large-chunk warning and used ignored verification output, preserving
the existing generated frontend directory.

Reproduce research checks:

```powershell
backend/.venv/Scripts/python.exe -B -m unittest discover -s research/paper -q
```

Frontend checks from the frontend directory:

```text
node --test tests/*.test.mjs
node tests/render-check.mjs
node tests/index-study-browser.mjs
```

Browser checks require Playwright and Chromium; `PLAYWRIGHT_MODULE` and
`CHROME_PATH` may identify existing installations. The script starts and closes an
isolated loopback Vite server and saves ignored screenshots/results under
`.verification/index-study-browser`.

Pending: approved automatic historical collection/cache workflow, source/calendar
verification against real data, chronological out-of-sample evaluation, separate
exact-contract option OHLC studies and optional seeded resampling scenarios. None
of these are implied by the synthetic demonstration. No third-party agent skill
was installed and no real profitability result has been established.

## Deployment verification - 4 November 2026

User explicitly requested deployment. Published three built frontend files only,
with prior frontend retained under
`/opt/index-desk/releases/index-study-20261104T181703Z`. Immutable assets were
published before atomically replacing the HTML entry; older assets were retained
for open tabs. No backend source, environment, existing SQLite data or service
process was replaced/restarted. Health, news/context workers and sole cloud
renewal ownership remained healthy; persistence pending was false. Source/served
asset hashes were verified. Built JS is `index-Sqin-dyV.js`, CSS remains
`index-DOXWNMAY.css`.

The private production [Paper Trading page](https://index-desk-oracle.tailacb64c.ts.net/?view=paper)
loaded the new viewer. A local synthetic report was selected through the actual
file picker; all three outcome cards rendered, the explanation expanded by click,
and the 390px viewport had no horizontal overflow. This is a functional viewer
check, not a historical-data or profitability validation. No report was uploaded
to the server and no Telegram message was sent. The offline command/importer was
not installed as a cloud worker or API endpoint.

# Verification record

Date: 2026-09-18. This records the first development milestone, not completion of
the entire product roadmap.

## Passed

- **27 backend regression tests** via Python unittest.
- Dhan fixtures cover IDX_I request parameters, sorted active-expiry selection,
  nested quote parsing, columnar OHLC arrays, missing previous OI, and safe errors.
- Concurrent requests share one operation; cancellation of one caller does not
  cancel work needed by another; failed requests share a cooldown.
- Request pacing spaces Dhan data calls; quote requests batch configured indices.
- Analysis tests cover stale/unknown/future timestamps, missing history, gaps,
  non-mutating calculations, Wilder RSI, and suppression of directional output.
- Upstox protobuf fixture preserves quote source time, rejects older replacement
  ticks, and refuses a candle-as-live-quote fallback.
- API tests cover legacy routes sharing a snapshot, 404 for unknown symbols,
  separate liveness/readiness, and provider errors without a mock fallback.
- Vite production build succeeds with installed, now-pinned dependency versions.
  Verification output is in ignored frontend/.verification-dist; existing tracked
  dist artifacts were not overwritten.
- pnpm 11.19.0 regenerated the lockfile and passed its registry-backed policy check.
- Docker Compose configuration validates; git diff whitespace check passes.
- Running local HTTP smoke checks: both mock dashboard endpoints return 200 with
  11 option rows; the frontend returns 200 with the expected document title.

## Performance measured locally

Using httpx ASGITransport in process (no socket/network/broker latency):

- 50 concurrent same-symbol requests: **one snapshot ID, one provider refresh**.
- 1,000 subsequent requests (final run): **0.99 ms median, 2.22 ms p95**.
- Mock response size: **5,919 bytes** in the final run.
- This is a small mock chain. It is not a live-broker latency measurement or a
  large-option-chain/browser rendering benchmark.

Reproduce from backend: `.venv\\Scripts\\python.exe -B -m scripts.benchmark_dashboard`.

## Live checks

The public Dhan segment instrument list was fetched and confirmed:

| Symbol | Security ID | Exchange | Segment |
| --- | --- | --- | --- |
| NIFTY | 13 | NSE | I (API segment IDX_I) |
| BANKNIFTY | 25 | NSE | I (API segment IDX_I) |

The root private .env had NIFTY ID 26000 and expired August dates. Only those
non-secret values were corrected: NIFTY ID 13, both expiry overrides blank.
Credentials and provider selection were preserved.

A first read-only check returned HTTP 401. After the user updated the local token,
the provider check and running dashboard API both succeeded for both indices:

| Symbol | HTTP | Data quality | Selected expiry | Option rows |
| --- | --- | --- | --- | --- |
| NIFTY | 200 | ready; no quality issues | 2026-09-22 | 236 |
| BANKNIFTY | 200 | ready; no quality issues | 2026-09-29 | 364 |

This verifies live REST access and the application's quality checks at the time
of the requests. It is not independent reconciliation against the broker UI or
a full-session soak test. Credentials were not printed or changed by the agent.

## Environment limits

- Docker CLI is available and Compose parses, but the Docker daemon is not running.
  Container image build/startup has not been verified.
- Browser runtime discovery returned no connected browsers. Interactive UI checks,
  responsive screenshots, actual symbol-switch clicks, and browser console checks
  have not been performed. A production build is not a substitute for these checks.
- Upstox live credentials/feed were not exercised.
- No market-session soak test, chart rendering benchmark, or large-chain load test
  has been completed.
- No database persistence, Dhan streaming, or replay was added in this milestone.

## Local preview

The preview at http://127.0.0.1:5178/ now uses live Dhan data through its API on
http://127.0.0.1:8008/. The backend was restarted after the token update; its context
endpoint confirms provider `dhan` and order execution disabled. The frontend HTTP
check returned 200. These are temporary local development processes.

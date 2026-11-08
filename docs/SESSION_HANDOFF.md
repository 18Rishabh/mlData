# Index Desk ? session handoff

Updated: 2026-09-19. This is the entry point for a new coding-assistant session.
Read this, README.md, and relevant source before changing behavior. Older docs
contain historical status; this file supersedes their completion claims.
This is a point-in-time record, not a live health check.

## Product and user

Personal Indian index analysis dashboard for NIFTY, BANKNIFTY and SENSEX.
Explain price action, conditional setups, option positioning and changes in
plain language for a beginner. Desktop and mobile; Telegram alerts when the
dashboard is closed. No order execution, guaranteed predictions, fabricated
order flow or calibrated profitability claims.

Primary use: approximately 09:00?16:00 IST. Low-cost hosting matters.
User prefers action, concise progress updates and simple step-by-step guidance.
Research broker/exchange documentation for new data capabilities. Distinguish
observed evidence from inferred signals. The history preference is SEVEN
COMPLETED TRADING SESSIONS, not seven calendar days; today is excluded.

## Workspace and architecture

Windows PowerShell workspace: D:/mlData/mlData.
React + Vite + TradingView Lightweight Charts frontend.
FastAPI async backend, Pydantic normalized models, HTTPX provider adapters.
Dhan is the active broker; Upstox and simulated providers also exist.
SQLite persists chain snapshots, alerts and setup journal.
Single-process backend, request coalescing/caches/pacing; no Redis or PostgreSQL
service is required by the deployed production path.
Production serves built frontend and API from the same Python container.
Streaming tick ingestion is NOT implemented; quotes are polled.

Key source:
- backend/app/main.py: lifecycle and static frontend serving
- backend/app/core/config.py: environment settings
- backend/app/api/routes.py: API endpoints
- backend/app/services/dashboard.py: cached snapshots, freshness and recorder
- dhan_provider.py, dhan_auth.py: Dhan data, single-owner token renewal
- structure_engine.py, setup_watch.py: completed-bar analysis and setup states
- notifications.py: scheduled monitoring, persistent alerts/journal, Telegram
- history_store.py, history_engine.py, contract_timeline.py: archives/comparisons
- frontend/src/main.jsx: navigation and application composition
- Research.jsx: chart, indicators, historical sessions
- SetupWatch.jsx, RecordedAnalysis.jsx: setup cards, journal, contract changes
- Notifications.jsx, AuthStatus.jsx: alert centre and authentication status
- ReferenceLevels.jsx: informational dropdown
- frontend/src/styles.css: responsive layout
- Dockerfile.production, docker-compose.production.yml: actual deployed stack

## Delivered features

- NIFTY/BANKNIFTY/SENSEX quotes, option chains, expiry resolution and source age.
- 1/5/15-minute closed bars; EMA20/50, RSI, ATR, ADX and directional movement.
- Previous-day levels, first-15-minute opening range, confirmed pivot zones.
- Setup Watch: WATCHING, CANDIDATE, CONFIRMED, INVALIDATED.
  Two consecutive buffered 5-minute closes confirm; inside close invalidates.
  Candidate buffer is 0.15 ATR at the first candidate; missing bars reset
  continuity. Higher-timeframe agreement/conflict is described separately.
- No live setup cards/alerts for stale, incomplete or simulated inputs.
- Seven completed-session history. Historical rolling ATM samples may change
  strike/expiry; they are not the same contract.
- Full-chain SQLite snapshots, at most one per minute per index during recording.
- Options: 5-/15-minute recorded comparisons matched by expiry, strike and side.
  Baseline at or up to two minutes BEFORE requested time, same session.
  No baseline substitution across expiry or day; missing values remain missing.
- History: setup state journal, 30-day retention, latest 100 entries/index.
  Independent of alert cooldown. It records observations, not simulated trades.
- Market alerts: state transitions, strong trend changes, unusually large candles.
  Startup/recovery baselines; persistent 10-minute per-family cooldown.
  Monitoring weekdays 09:15?15:35 IST, every 30 seconds. No exchange holiday
  calendar; freshness gating is critical. Telegram failures are not retried.
- Telegram setup alerts include evidence, concerns and dashboard URL.
- India VIX via Dhan ID 21 in existing quote batch.
  GIFT Nifty/Dow adapters require valid Upstox credentials; currently unavailable.
- Chart overlap fixed by removing sticky chart positioning; explicit responsive
  canvas host and isolation from generic table CSS. Mobile initially 50 candles,
  Fit all control, vertical page scrolling and horizontal chart exploration.

## Actual deployment

Existing DigitalOcean Droplet, Bangalore, Ubuntu 24.04, 1 vCPU / 1 GB RAM /
approximately 25 GB disk, $6/month before taxes/add-ons. Earlier hostname still
mentions 512 MB: do not mistake that for actual memory.
Public IP: 165.232.176.243.
Server path: /opt/index-desk.
SSH user: root; local key: $env:USERPROFILE/.ssh/index_desk.
Never print/read the private key contents. SSH can use it directly.
Host key was user-verified in the DO web console and accepted locally.
Use StrictHostKeyChecking=yes, not a verification bypass.

Private dashboard: https://index-desk.tailacb64c.ts.net/
Tailscale IP: 100.69.210.114. Tailscale must be connected on accessing devices.
Tailscale Serve proxies HTTPS to 127.0.0.1:8000; app port is NOT public.
User opened the dashboard on their phone. No public app login exists; do not
enable Funnel or expose the backend port to the internet.
Docker and tailscaled start automatically; UFW enabled with SSH allowed.
A 1 GB swap file was created for small-server build pressure.

Compose project: index-desk; container: index-desk-app-1.
Image: index-desk:local. Previous release tag: index-desk:previous
(check which release it points to before rollback).
Restart unless-stopped, one worker, non-root app, read-only root filesystem,
700 MB memory cap, limited rotated logs, process health check.
Named volumes: index-desk_desk-data and index-desk_desk-secrets.
Local SQLite history/notifications were migrated using online backups.
Do not run down -v or overwrite live volumes with old local copies.

## Credentials and operation

Server environment: /opt/index-desk/.env.production, private permissions.
Local .env contains development credentials. Never output either file's values,
put secrets into artifacts/commits, or run compose config without suppressing
expanded secrets. No credentials belong in this handoff.

Dhan automatic renewal ENABLED on cloud, local renewal DISABLED.
Cloud owns the renewal lock. Active Dhan Web tokens only; check every minute,
renew within two hours of expiry; failures retry after five minutes.
Rotation invalidates the previous token. Private token store is persisted;
.env seed is not rewritten. Local token can become invalid after cloud rotation.
Do not redeploy local .env over the server environment or start another renewal
owner. Last observed status: enabled/owner true, no error; actual first renewal
had NOT yet been observed. Old expiry timestamps in docs are not current status.

Telegram ENABLED on cloud; local delivery DISABLED.
A replacement token was saved after an earlier token was shared in chat.
Private chat ID was discovered from the user's hello/start update.
One explicitly requested TEST ALERT was sent, Telegram accepted it, and the
USER CONFIRMED RECEIPT ON THEIR PHONE. No further test message is authorized
merely by opening a new session. Do not print tokens or bot API URLs.
Automatic configured alerts are part of the requested application behavior.

Signup $5 credit was confirmed eligible for all products except SaaS Add-Ons.
Last user-reported remaining amount: $4.98, NOT a current balance.
Powered-off bundled CPU Droplets still incur charges; credit is not a budget
cap. Do not create paid services, resize or delete the server without scope.

## Verification and known limits

Latest suite: 59 backend tests passed, frontend production build passed,
7 server-render checks passed. Four frontend helper tests passed earlier.
Latest deployed release contains journal, same-contract timeline and richer alerts.
Cloud container healthy; HTTPS journal and timeline endpoints worked;
renewal owner remained enabled after update. Idle app previously measured ~70 MB,
not a market-hours capacity guarantee.
Full-session soak, browser visual automation and first renewal observation
remain pending. User confirmed mobile access and Telegram receipt only.
No backtest, calibrated win rate or strategy profitability has been established.

Not implemented:
- Replay/backtesting and setup outcome evaluation.
- Seven-session SAME-CONTRACT timeline (existing session history differs).
- Trend-pullback/compression/retest detectors beyond existing breakout logic.
- Futures VWAP/volume/OI confirmation, optional Supertrend.
- Automatic encrypted off-server backups and restore drill.
- Independent downtime monitoring and robust notification retry/outbox.
- Exchange holiday calendar and WebSocket tick ingestion.

## Local commands

From repository root: .\\run.ps1 (builds frontend, serves port 8000).
Do not casually start local monitoring against cloud-owned credentials.
From backend:
  .\\.venv\\Scripts\\python.exe -B -m unittest discover -s tests -q
From frontend, with Node on PATH:
  node --test tests/presentation.test.mjs
  node tests/render-check.mjs
  pnpm build

Node may not be on PATH. Last available binary:
C:/Users/Rishabh Kumar/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe
Vite can run via node frontend/node_modules/vite/bin/vite.js build frontend.
Use VITE_API_BASE empty for same-origin production builds.
Python -B avoids modifying tracked bytecode.
Git may require per-command -c safe.directory=D:/mlData/mlData.
Working tree contains extensive existing changes, including tracked generated
files/node_modules/bytecode. Do not discard, reset or commit everything blindly.
Inspect actual git status and current instructions at the start.

## Deployment workflow

Read-only SSH checks:
  cd /opt/index-desk
  docker compose -f docker-compose.production.yml ps
  curl -fsS http://127.0.0.1:8000/api/v1/health

For authorized releases: test; package ONLY source/build manifests using the
allowlist in .dockerignore; upload archive with scp; retain previous image;
extract into /opt/index-desk; run:
  docker compose -f docker-compose.production.yml up -d --build
Preserve server .env.production and volumes. Verify affected HTTPS endpoints,
container health and auth ownership. New session must distinguish existing
deployment facts from permission for a new release.

Temporary laptop tunnel:
  ssh -N -L 18000:127.0.0.1:8000 -i "$env:USERPROFILE\\.ssh\\index_desk" root@165.232.176.243
Then http://127.0.0.1:18000, laptop only. Tailscale is the phone path.

## Suggested next work

Ask which of the remaining features the user wants if none is specified.
Strong priorities: independent freshness/renewal observation, backups and restore
test, then journal outcome/replay validation and wider same-contract history.
Do not present new trading rules as validated based on feature availability.

At session end update this file with completed changes, tests, deployment state,
known failures and exact next steps. Keep it concise and secret-free.


## Decision support section - 2026-09-20 (not deployed)

Added a separate Decide navigation page with two evidence cards: a conditional
market-context card using the existing verified EMA/RSI and setup state, and a
valuation card that intentionally withholds fair value until dated fundamentals
are available. The page links back to Overview and Pulse and explicitly states
that it is not an order recommendation. Frontend build validation remains
required; deployment was not changed.

## Local Overview update - 2026-09-19 (not deployed)

- Added deterministic Market now summary with 5m/15m evidence, conflicts and
  next setup condition; stale/incomplete inputs withhold current interpretation.
- Combined Setup Watch and additional scenarios into one section after the chart.
  Supply/demand candidates are PRESERVED in an expandable section, including
  ranges, confirmation timestamps and price-pivot basis; stale values labeled
  historical. No setup calculation or alert rules changed.
- Added quote/candle/options-receipt age labels and an in-view What changed feed.
  Feed is not persistent: first snapshot and freshness recovery establish a
  baseline; index changes reset it. Persistent journal remains in History.
- Chart has OHLC/EMA crosshair readout, EMA/level/zone/marker toggles, latest
  candles and available-session view. Refresh preserves the visible range.
  Markers show ONLY each setup's latest transition, not full historical events.
- Numeric indicators are expandable. Mobile order is summary, chart, unified
  setups, timeframe detail. Existing options/history/alerts remain.
- Verified: 6 frontend helper tests, 10 SSR checks (including preserved stale
  supply/demand ranges), production build and scoped diff whitespace check.
  Build output went to the OS temp directory to preserve existing frontend/dist.
- No cloud operations, credential access, token renewal or Telegram changes.
  Backend unchanged; backend tests not rerun. Browser/mobile interactive visual
  verification remains pending. Next: visually check chart/toggles at desktop and
  phone widths, then deploy only if requested; existing cloud release unchanged.


## Overview release deployed - 2026-09-19

User explicitly requested deployment after the local Overview update above.
Uploaded frontend/src only; server backend, manifests, private environment and
persistent volumes were preserved. Docker production build passed, matching
local JS index-B_l68KyB.js and CSS index-0zKVPpX3.css. Container is healthy;
private HTTPS page, JS, CSS, health and NIFTY dashboard returned successfully.
Safe auth status: auto-renew enabled, renewal_owner=true, error=null,
persistence_pending=false. First renewal remains unobserved (last_renewed_at null).
Release checks: 59 backend tests, 6 frontend helper tests and 10 SSR checks passed.
Previous deployed image retained as index-desk:previous; previous frontend source
at /tmp/index-desk-frontend-before-overview.tar.gz on server (temporary backup).
No Telegram test was sent. Interactive browser/mobile visual verification remains
pending; this deployment check verifies HTTP delivery and health, not market-hours
freshness or chart interaction. Refresh the private dashboard to load the update.

## Renewal incident - 2026-09-20
User received renewal failure at 05:32:56 UTC (11:02 IST). Read-only cloud status
at 05:38 UTC still showed the generic failure, renewal owner/enabled true,
last_renewed_at null and persistence_pending false. Recorded expiry remains
07:32:51 UTC (13:02:51 IST). This is scheduling metadata, not proof the broker
still accepts the token. No credential values were displayed or modified.
No manual renewal or second owner was started. Current error handling discards
underlying exception detail; filtered logs supplied no renewal HTTP status.
Official Dhan docs confirm endpoint/header usage and renewal restricted to active
Dhan Web tokens. Asked user how token was generated; answer pending. Next: confirm
origin and diagnose broker rejection with sanitized error detail if unresolved.

## Renewal code review and live retest - 2026-09-20
Reviewed URL /v2/RenewToken and access-token/dhanClientId headers against official
Dhan documentation; request contract matches. Fixed diagnostic loss: typed,
allowlisted failure category, numeric upstream HTTP status, last attempt and
next attempt now exposed via safe auth status. No raw exception/body/header output.
Added tests for required client header, retry recovery, non-JSON/missing-token/
broker-failure responses, timeout/connection failures and secret suppression.
62 backend tests passed. Deployed only dhan_auth.py, broker_http.py, market_data.py;
Docker build passed. Prior image: index-desk:before-auth-diagnostics. Server env,
volumes and frontend preserved. Confirmed persistence_pending=false before restart.
Sole cloud worker retried at 05:46:36 UTC (11:16:36 IST): HTTP 400 from Dhan.
Container healthy; owner/enabled true; no successful renewal or pending persistence.
Next attempt scheduled 05:51:36 UTC; recorded expiry still 07:32:51 UTC.
Root cause remains unresolved: HTTP 400 establishes broker response, not token
origin or exact rejection reason. User confirmation of Dhan Web token origin is
still pending. Do not claim renewal fixed. No second owner/manual raw renewal used.

## Credential rejection isolated - 2026-09-20
Private SHA-256 comparisons confirmed local seed == cloud seed == cloud active
stored credential, and matching client IDs; fingerprints and credentials were not
printed. Local renewal remains disabled. Both tokens encode expiry 07:32:51 UTC.
Read-only /v2/profile requests from cloud and laptop returned HTTP 400 / DH-906.
Laptop errorMessage matched the literal invalid-token phrase; cloud error keywords
were invalid/token. No surrounding response bodies or credentials were displayed.
No whitespace formatting issues; client ID numeric. This isolates current broker
credential rejection beyond renewal and across networks. It does not establish
why Dhan invalidated it (revocation/replacement/provider problem unknown).
User's active-token screenshot cannot be compared to the configured full value.
Next required input: user privately copies current active Dhan Web token into local
.env, then asks to continue. Validate read-only before narrowly updating server
DHAN_ACCESS_TOKEN, preserving all other env/volumes and sole cloud ownership.
No code/deployment/credential changes or manual renewal performed in this turn.

## Credential recovery verified - 2026-09-20
User replaced the local token and authorized continuation. Read-only Dhan profile
validation returned HTTP 200. Securely transferred only DHAN_ACCESS_TOKEN to
/opt/index-desk/.env.production over SSH stdin without credential output; retained
other settings and file permissions/ownership. Recreated app without rebuilding;
volumes preserved. Cloud read-only profile also HTTP 200. HTTPS health OK and
container healthy. Safe auth status: enabled/owner true, error null, no pending
persistence. New expiry 2026-09-21 06:11:51 UTC (11:41:51 IST); local renewal false.
No forced rotation: scheduled renewal should become eligible around 09:41:51 IST
21 September, checked every minute. Successful automatic rotation is STILL not
verified (last_renewed_at null). Old Telegram alert is historical. No test message
sent. Next: observe the first scheduled renewal and persistence before expiry.

## Compact market strip - 2026-09-20
Implemented and deployed a single non-wrapping horizontal market strip: NIFTY,
BANKNIFTY, SENSEX, India VIX, GIFT Nifty and Dow Jones. Index buttons still select
analysis; reference buttons expand a shared informational panel beneath the strip.
Unavailable reference feeds remain explicitly unavailable. Removed tall separate
index cards and standalone VIX dropdown panel; reduced header/navigation/hero gaps.
Touch scrolling, keyboard focus and labeled left/right buttons supported; edge
buttons disable when no further scrolling is available. Reduced-motion respected.
Checks: 6 helper tests, 11 SSR checks, local and cloud production builds passed.
Cloud JS index-BVCRX0cf.js and CSS index-B4z3CG-A.css served HTTP 200; auth owner
and auto renewal true, no error. Previous image index-desk:before-compact-strip.
Uploaded only four frontend files; backend/env/volumes preserved. No available
browser automation session; interactive laptop/mobile visual QA remains pending.
URL unchanged. Token renewal success still requires future observation.

## Market Pulse news section - 2026-09-20
Implemented/deployed Pulse navigation and /api/v1/news. Six public RSS feeds:
ET Markets, Commodities, Economy, Politics; BBC Business and World. Official feed
indexes: https://economictimes.indiatimes.com/rss.cms and
https://support.bbc.co.uk/platform/feeds/NewsFeeds.htm . Private personal RSS use;
headlines with direct original links only, no article scraping or full-text storage.
Backend coalesces/caches requests for 120s. Fetches on demand while Pulse is open,
not a push newswire/background recorder. Dated items <=72h, newest 80 after title
deduplication. Bounded XML, disallowed entities and nonpublisher links rejected.
Partial failures retain last good feed <=24h, explicitly marked cached; per-source
health and publication/fetch timestamps exposed. No broker credentials in requests.
Compact topic/search/high-watch filters; High watch is topic relevance, not
quantified impact. Bullish/bearish context rules ONLY cover explicit crude/oil/Brent
rise/fall headlines, with ambiguity/negation suppression; all other headlines stay
Mixed / unclear. Interpretations are heuristic, not market reaction or probabilities.
Older-than-24h or stale-feed items show Historical context. No Telegram news alerts.
Tests: 65 backend tests, 12 SSR checks, production builds passed; six public feeds
also fetched successfully locally and from deployed HTTPS endpoint (80 headlines).
Cloud auth owner/enabled true, error null. Environment and persistent volumes
preserved. Previous image index-desk:before-market-pulse. Browser interactive QA
still pending; no browser available in session. No paid subscription added.

## India stock news/events research and plan - 2026-09-20
User requested deep research, analysis and a plan for macro calendars, stock news,
earnings/calls, intraday stock options and long-term company research. Report:
docs/MARKET_INTELLIGENCE_PLAN.md. Documentation only; no app changes/deployment,
subscriptions, outbound messages or credential operations this session.
Reviewed official sources for NSE/BSE disclosures, Screener exports, Trendlyne
MCP, Tijori, Forex Factory, calendar widgets/APIs, RBI/MoSPI/Fed/EIA and Dhan.
Key distinction: Screener officially has no API; Premium CSV import is viable.
Trendlyne's official paid MCP is promising for financial/document research but
listed Pro/Max plans use EOD prices and exclude Forecaster/F&O. Vendor rights,
cloud access, actual coverage and latency still need implementation-stage trials.
Recommended free-first India event foundation and calendar before stock reaction/
options tooling. Proposed Pulse subviews: Today, Calendar, Stocks, Results.
Separate importance, inferred direction, source evidence and observed price move;
do not label YoY growth as a consensus beat. No numeric calibrated impact claim.
Current Pulse remains on-demand RSS, not background stock-event collection.
Current provider still needs a security registry to expand beyond three indices.
Working assumptions: index constituents plus small watchlist, free sources first;
budget/universe questions remained unanswered at report time. No application tests
rerun for documentation-only work; production state not independently rechecked.
Next: source access/permission proof, then registry and persistent event ingestion.

## Stock-focused market intelligence foundation - 2026-09-20
Implemented locally; not deployed. Existing work preserved. No broker credentials,
cloud renewal state, private keys or token-bearing URLs were printed or changed.
Added a first market-intelligence foundation for headline stock focus without
assigning any trading direction: relevant index-constituent mentions are extracted
from news titles and grouped by frequency into a compact market_focus list. This is
now surfaced in the Pulse UI as a stock-focus block, with the label that it is an
informational attention signal only and not a bullish/bearish trading call or
valuation model.

Backend changes: added stock mention extraction and aggregation helpers in
backend/app/services/news.py; the news API now returns a market_focus list alongside
items and feed health metadata. The logic intentionally avoids bullish/bearish
classification for stock names and only counts repeated, relevant mentions.
Frontend change: MarketPulse now displays the top stock focus pills before the main
headline list, with a clear informational-only disclaimer.

Validation: backend news suite passed with 8/8 tests via
backend/.venv/Scripts/python.exe -B -m unittest tests.test_news -q.
Frontend production build passed with the repo-local Node runtime and Vite build.
Deployment remains unchanged from the prior Market Pulse release until a separate
release is explicitly requested. Live cloud Dhan renewal and deployment state were
not modified this session. Next: widen the constituent registry and persistent event
storage behind the free-first stock-event foundation.

## Free intelligence sources and visible liquidity/zones - 2026-09-20
Implemented locally at user's request; NOT deployed in this turn. Existing dirty
work preserved. No broker credentials, cloud environment or renewal settings touched.
Pulse now titled Market Intelligence with Today, Results / calls, Official policy
and Calendar / research views. India-first source/topic filtering and company-name
search retained. Added RBI press-release and notification RSS feeds from its official
catalogue https://www.rbi.org.in/Scripts/rss.aspx . RBI offset-less publication times
are interpreted as IST, explicitly disclosed. Other undated/offset-less sources still
rejected. Official releases reserve up to 40 slots alongside 80 publisher headlines;
tests caught and fixed official items being displaced by newer publisher headlines.
Source provenance, banking/earnings topics and earnings-related event labels added.
No constituent mapping or calibrated impact scoring; India-first is source/topic
selection. Earnings view is headline filtering, not a complete results calendar.
Calendar/research source shortcuts cover NSE, Screener, MoSPI, RBI, Forex Factory,
Fed, EIA and Tijori; explicitly external links, NOT imported schedules or financials.
NSE catalogue timed out in direct local access test; did not invent a working feed.
No paid source, subscription, background recorder or news Telegram alert added.

Overview now exposes Liquidity & demand / supply zones outside Setup Watch's hidden
details. Nearest recorded demand and supply candidates show bounds, confirmation
times and signed distance from last completed 5m close; historical/incomplete state
pauses live interpretation. All zones remain expandable. Chart defaults to nearest
demand/supply boundaries with labels; notes warn boundaries weren't known before
confirmation. Removed duplicate zone block inside Setup Watch. Reference highs/lows
and ATM volume/OI are separate expandable observations. No bid/ask/depth is available;
UI explicitly does not claim actual resting orders or guaranteed execution liquidity.

Validation: 68 backend unit tests, 8 frontend helper tests, 14 SSR render checks and
production build passed. Public network smoke test: all 8 RSS feeds fetched, 96
visible items including 16 official releases. No authenticated broker API used.
Interactive browser/mobile visual QA remains pending. Local build JS index-DzPX3Xj3.js,
CSS index-DZcSwZCd.css. Deployment remains the prior Market Pulse release until a
separate deploy. Next: visual QA/deploy when requested, then source-backed structured
company events and dated instrument registry from MARKET_INTELLIGENCE_PLAN.md.

## Resume review and extra features verified - 2026-09-21
Reviewed the current source and preserved existing changes. In addition to free RBI
feeds and visible zones, the workspace contains stock-attention aggregation in Pulse
and a wired Decide page (DecisionSupport.jsx). Stock focus uses a limited alias list
and headline counts, not verified full index membership or trading direction. Decide
shows conditional market context; its valuation card is explicitly a placeholder,
not an implemented valuation model. The prior statement of no constituent mapping
should be read as no complete, dated registry; limited name matching does exist.
Found and fixed three single-alias entries (ITC, WIPRO, NTPC) written as strings
instead of tuples, which could match individual letters. Added regression coverage.
Verification: full backend suite passed 70 tests before the narrow fix; news suite
passed 9 tests after the fix. Eight frontend helper tests, 14 SSR checks and current
production build passed. Decide is included in the build, but has no dedicated SSR
case or interactive visual verification. Built JS index-BaKSA4Zr.js, CSS index-Di2Dmfai.css.
No deployment or live cloud verification in this review. Cloud renewal remains
untouched. Pending: mobile/browser visual QA, complete source/entity mapping,
structured earnings/calendar ingestion and genuine company financial inputs.
Research sources and rationale remain saved in docs/MARKET_INTELLIGENCE_PLAN.md.

## Deployment, fresh token recovery and continued development - 2026-09-21
User requested current code deployed first, then development continued. Pre-deploy
cloud status showed renewal_owner/enabled true, renewal HTTP 400, no successful
rotation and no pending persistence. Broker rejection cause remains unknown.
Fresh local seed passed read-only Dhan profile HTTP 200. Local renewal verified
false. Transferred ONLY DHAN_ACCESS_TOKEN over SSH stdin into cloud environment
using atomic replacement, preserving other settings and permissions. No secrets
printed; no forced broker rotation. Cloud profile HTTP 200 after app recreation.
Auth enabled/owner true, error null, expiry 2026-09-22 04:26:19 UTC (09:56:19 IST).
Automatic successful rotation remains UNVERIFIED; last_renewed_at is null. Scheduled
eligibility approximately 07:56 IST 22 September, with one-minute worker checks.

Deployed existing free intelligence/stock-attention, Decide page and liquidity/zone
UI after 71 backend tests, 8 frontend helper tests, 14 SSR checks and build passed.
Source-only archive uploaded, excluding env/secrets/data/dependencies. Cloud image
built and container recreated; both named volumes and production compose preserved.
Rollback image: index-desk:before-intelligence-20260921. Prior source backup:
/opt/index-desk-source-before-20260921.tar.gz (source only, not environment).
Verified HTTP 200 deployed JS index-BaKSA4Zr.js and CSS index-Di2Dmfai.css, loopback
and private Tailscale HTTPS health. Cloud news returned 96 items; all eight feeds OK.
No interactive mobile visual QA or successful automatic token renewal established.

AFTER deployment, continued locally with stock-news navigation: parsed headlines
now carry matched symbols; stock badges filter headlines, stock dropdown supports
all matched symbols. Current attention excludes unavailable-feed, older-than-24h,
future and undated items; a failed UI refresh hides attention badges. Matching is
still a limited alias list, not a dated security/index membership registry.
These follow-up changes are NOT deployed. Ten news tests, 14 SSR checks and build
passed; local JS index-B1XXmQIC.js. Next: interactive stock-filter/mobile checks,
structured company events and reliable registry; diagnose renewal HTTP 400 with
sanitized evidence if it recurs. Do not run a second renewal owner on the laptop.

## Current code deployed with fresh token - 2026-09-22
User manually updated local .env and requested deployment. Fresh seed validated
via read-only Dhan profile HTTP 200; local renewal verified disabled. Updated ONLY
cloud DHAN_ACCESS_TOKEN using SSH stdin and atomic replacement, preserving remaining
environment and permissions. No secret values printed and no manual rotation.
Pre-deploy cloud renewal had again returned HTTP 400; cause is still unresolved.
After deployment cloud profile HTTP 200; auth owner/enabled true, error null,
persistence pending false, last_renewed_at null. Expiry 2026-09-23 03:19:57 UTC
(08:49:57 IST). Successful automatic renewal remains unverified; eligibility begins
approximately 06:49:57 IST 23 September. Cloud remains the sole renewal owner.

Current source deployed, including clickable stock filters, matched symbols and
freshness-aware stock attention. Image rebuilt; both persistent volumes and existing
production compose preserved. Rollback image index-desk:before-release-20260922;
source backup /opt/index-desk-source-before-20260922.tar.gz excludes private env.
Validation: 72 backend tests passed on isolated rerun. Initial parallel run had one
wall-clock quote-cache assertion fail (2 requests vs 1; cache TTL 1.1 seconds under
load); no code altered to hide it. Eight frontend helper tests, 14 SSR checks and
local/cloud builds passed. Assets index-B1XXmQIC.js and index-Di2Dmfai.css HTTP 200.
Loopback and private HTTPS health OK. News returned 91 items with symbols fields;
all eight feeds fetched. Interactive mobile/browser QA not performed this turn.
No further development changes in this deployment. Local temporary source archive
removed; existing unrelated workspace changes preserved.

## Dhan API and skills capability research - 2026-09-22
User requested detailed review of docs.dhanhq.co and its skills section. Saved
source-linked findings in docs/DHAN_CAPABILITY_REVIEW.md. New documentation routes
returned the same landing content via research tool; detailed facts cross-checked
against official dhanhq.co/docs/v2 and dhan-oss/dhanhq-skills references.
Best near-term addition: retain option-chain bid/ask prices, quantities and security
IDs currently missing from normalized OptionRow, then expose spread/activity cards.
Further candidates: instrument registry/stock watchlist, Dhan WebSocket, stock VWAP/
volume/breadth, optional 20-level NSE book and extended historical options research.
Full-depth 20/200 route is documented for NSE equities/derivatives, not BSE/SENSEX.
Spot-index zones, actual contract depth and OI must remain separate concepts.
ScanX skill reference explicitly says no documented public API; it is website-based
fundamental research, not a confirmed production financial-data endpoint. Skills
and MCP do not grant new data entitlements. Trading API free differs from Data APIs.
RenewToken documented method/headers match our code; HTTP 400 cause remains unknown.
No new feature implementation, package/skill installation, broker request, token
operation or deployment during research. Existing deployment unchanged. No app tests
rerun for documentation-only work. Next recommended task: sanitized auth diagnostics
and option-chain liquidity fields, followed by registry and streaming.

## Option liquidity and renewal diagnostics implemented locally - 2026-09-22
Continued the Dhan capability plan. NOT deployed. No broker requests or credential
changes; cloud-only renewal preserved. OptionRow now retains each leg's security ID,
best bid/ask and displayed quantities from Dhan chain payload. Options view adds a
selectable strike panel with spread, midpoint spread percent, quantities, expiry and
receipt time. Missing/zero-sided/crossed quotes have no calculated spread; locked
quotes explicitly labelled. Stale/unusable data stays historical; received time is
not claimed as verified exchange quote age. Full order-book depth not implemented.
Overview points to Options for bid/ask details. Other providers retain null fields.
Auth errors now carry only DH-NNN formatted broker codes into renewal status, never
raw broker messages. Alerts auth panel shows code, HTTP status, last attempt/retry
and successful rotation time. This is diagnostic visibility, NOT a proven fix for
HTTP 400 renewal failures. BrokerHTTP no longer echoes arbitrary short error strings.
Validation: 74 backend tests, 10 frontend helper tests, 15 SSR checks and production
build passed. Tested field retention, missing legs, invalid spreads and secret-free
renewal errors. Fixed Windows extension-resolution collision using explicit JSX
import. Local JS index-CBFDKhVM.js. No live-market field or interactive mobile QA.
Server remains prior deployment index-B1XXmQIC.js until next authorized deployment.

## Exact market movement, mobile refinement and deployment - 2026-09-22
User requested point/percentage movements, cleaner mobile UI, and final deployment.
Overview API now includes exact market.change; shared PriceChange renders signed
points and percentage (two decimals) in the horizontal tape and main index summary.
India VIX change uses valid previous close; missing baseline remains unavailable.
GIFT/Dow changes remain unknown. No instruments added solely from the screenshot.
Mobile: simpler market tape separators, scrollable touch navigation, compact freshness
strip, two-column news filters and single-column zone/liquidity cards; no auto-scroll.
Also deployed prior option bid/ask/quantities/contract IDs and auth-code diagnostics.
Checks: 75 backend tests, 10 JS helper tests, 19 SSR checks, local/cloud builds passed.
Browser inventory returned no apps/browsers; interactive visual/mobile QA unavailable.
Cloud source-only deployment preserved env and both named volumes; no token changes.
Rollback image index-desk:before-mobile-liquidity-20260922; source-only backup
/opt/index-desk-source-before-mobile-20260922.tar.gz. Deployed JS index-CXv-oWsH.js,
CSS index-BDqrFK7G.css returned HTTP 200; loopback and private HTTPS health OK.
Verified real API movements for three indices and India VIX. NIFTY returned 236
option rows with bid/ask fields, including 96 two-sided calls at verification time.
Auth owner/enabled true, error null; automatic rotation still not yet verified.
Local temporary source archive removed. All requested changes in this release are
now deployed. Preserve cloud-only renewal and inspect diagnostics if HTTP 400 recurs.

## Plan-first continuation: renewal status correctness - 2026-09-22
User requested planning and analysis before implementation; follow this workflow
for subsequent work. Planned a bounded renewal reliability pass before stock work.
Read handoff, AGENTS, README and renewal source/tests; preserved dirty workspace.
Read-only cloud status: renewal enabled/owner true, no error, no attempt or successful
rotation recorded. Expiry remains 2026-09-23 03:19:57 UTC; eligibility approximately
06:49:57 IST. No token transfer, forced rotation or environment change performed.
Implemented LOCALLY: expose renewal_due_at (initial window or scheduled retry), clear
obsolete retry time after success, preserve unusable-expiry warning after recovering
from a token-store write failure. Auth UI now distinguishes loading/unavailable from
disabled and shows the eligibility time in IST. These changes do NOT establish the
cause of earlier HTTP 400 failures or prove automatic renewal works.
Validation: 12 renewal tests (including schedule transitions and persistence recovery),
19 existing SSR checks and production build passed. SSR suite does not specifically
exercise AuthStatus polling; interactive mobile/browser verification remains pending.
Local bundle index-CA9Tg0U-.js. NOT deployed; server remains index-CXv-oWsH.js.
Next: inspect sanitized cloud diagnostics after eligibility; then plan a bounded stock
watchlist with verified instruments, explicit freshness and linked news.

## Renewal status release deployed - 2026-09-22
User authorized deployment. Reviewed saved scope and production procedure; 77
backend tests and 10 frontend helper tests passed. Prior 19 SSR checks and local
build passed; cloud production build passed with matching index-CA9Tg0U-.js.
Uploaded only 53 source/build-input files, excluding credentials and local data.
Preserved production environment and both persistent volumes; no token replacement
or forced renewal. Rollback image index-desk:before-renewal-status-20260922; source
backup /opt/index-desk-source-before-renewal-status-20260922.tar.gz.
Container healthy, loopback and private HTTPS health OK, new JS returned HTTP 200.
Live auth confirms renewal_due_at 2026-09-23 01:19:57 UTC (06:49:57 IST), sole owner
enabled, no errors or pending persistence. No successful rotation yet recorded;
earlier HTTP 400 cause remains unresolved. Interactive mobile QA still pending.
Local release archive removed. Renewal status changes are now deployed.

## Mobile/laptop UI analysis - 2026-09-22
User requested analysis only. Reviewed main layout, CSS, summary, zones, options,
news, history and Decide source. Saved findings and phased plan in
UI_READABILITY_REVIEW.md. Priorities: consistent headings, larger supporting text,
five-item mobile navigation with More, reduced duplicate status, task-first reading
order, inline beginner explanations and simpler chart/news controls. Browser tool
returned no apps/browsers; recommendations are source-based, not rendered visual QA.
No application changes, tests or deployment in this documentation-only review.

## Mobile/laptop readability release - 2026-09-22
Planned from UI_READABILITY_REVIEW.md, inspected components, implemented and deployed
at user's request. Larger section headings/supporting text, consistent News & events,
Market summary, Options overview, Recent sessions and Market context labels. Mobile
navigation now Overview/Options/News/Alerts/More; More preserves History/Learn/Context,
scrolls into view when opened, and indicates secondary-page selection. Desktop keeps
all destinations. Page changes focus workspace. Freshness details consolidated inside
the analysis status banner; banner omitted from News/Learn/History/Alerts. Stale-state
analysis gating unchanged. Current options precede recorded comparisons; session
history precedes journal. Chart overlays/help now inside Chart settings. News headlines
visually lead each card; mobile filters collapse with visible active summary/reset.
Expanded guided options terminology and bid/ask explanation; mobile call/put details
stack for readable values. Existing desktop chart/trend layout retained; no new feeds,
indicators or valuation implementation. Valuation placeholder still accessible in Context.
Tests: 19 SSR checks, 10 frontend helper tests, local/cloud production builds passed.
Backend unchanged (Docker build confirmed backend layer cached); prior 77 tests passed.
Browser inventory unavailable this session: interactive navigation, viewport/zoom and
actual device visual QA remain pending; do not claim these were verified by SSR.
Deployed JS index-BtaBK2Tt.js and CSS index-Dx4i4jp8.css; private HTTPS HTML references
both, assets HTTP 200, container healthy and loopback health OK. Cloud auth owner/enabled
true, no error; eligibility still 06:49:57 IST 23 September, no recorded renewal yet.
Environment and both persistent volumes preserved. Rollback image
index-desk:before-readability-20260922 and source-only backup
/opt/index-desk-source-before-readability-20260922.tar.gz. Local release archive removed.
Next: real phone/laptop visual checks and adjust from observed issues; verify scheduled
renewal separately. No unrequested source resets or commits.

## Screenshot review and Telegram delivery verification - 2026-09-22
User supplied laptop screenshots: readable headings but large summary/trend/setup
cards, crowded chart price labels, and different ticker/hero snapshot prices.
Proposed compact summaries/trend rows/setup cards, clearer directional setup titles,
consistent numbers/times and investigation of quote synchronization. Applies to both
responsive layouts; these follow-up proposals are NOT implemented or deployed.
User requested Telegram check. Cloud notification status enabled and Telegram enabled,
no delivery error or monitor errors; all three indices checked around 10:08 IST.
All 21 recent stored events marked telegram_sent. Sent one clearly labelled SYSTEM /
DELIVERY TEST using existing NotificationMonitor.save/deliver inside cloud container;
Telegram accepted it, stored delivery telegram_sent, no error. No monitoring worker or
Dhan renewal owner started; no credentials printed or altered. Phone receipt/push
visibility still requires user observation; API acceptance alone does not prove it.

## No-market-alert investigation - 2026-09-22, 10:12 IST
User confirmed receipt of earlier Telegram test, then asked whether UI updates changed
signal logic. Read-only cloud audit: notifications and Telegram enabled, all three
indices checked at 10:11:42 IST, no monitor/delivery errors. Current snapshots ready,
fresh inputs and complete 5m history. NIFTY/BANKNIFTY all setups WATCHING; SENSEX
previous-day-high CANDIDATE, other setups WATCHING. Today's stored notifications only
authentication at 07:56 IST and delivery test at 10:08 IST; no stored market alerts.
Today's journal shows WATCHING observations from 09:35 and SENSEX CANDIDATE at 10:05;
no recorded CONFIRMED/INVALIDATED transitions. This does not prove uninterrupted
coverage before/through deployments; baseline resets on startup/recovery can omit
transitions. Notifications/setup_watch source hashes exactly match both pre-readability
and pre-mobile deployment source backups: UI releases did not change these rules.
Rules notify confirmed/invalidated setup transitions, direction changes with ADX>=25,
and large closed candle bodies >=1.5 ATR, subject to freshness, baseline and 10-minute
same-family cooldown. An ongoing uptrend or candidate alone does not notify. Dhan
supplies data; these are app-generated observations, not broker recommendations.
No rule/config/deployment changes or extra Telegram message during this audit.

## Alert explanation and conservative restart continuity - 2026-09-22
Implemented priorities 1/2 after planning: Alerts now shows Why no alert? per index,
last check/candle, candidate count, freshness/baseline/gap/no-change/cooldown reasons.
Corrected Telegram copy: cloud must stay online, laptop may be closed. Confirmation,
trend and large-candle thresholds unchanged; no candidate push or delivery retries added.
New additive SQLite alert_checkpoints table stores detector state after event save/
delivery processing. Version/provider/time validation; restore only <=120-second-old
checkpoints with <=420-second candle age on same IST date. Restored comparisons require
adjacent 300-second candles; gaps rebaseline without replay. Invalid snapshots and fetch
failures remove persisted baselines. Existing persistent event dedup/cooldown retained.
This is bounded continuity, not exactly-once delivery or full outage recovery. Crashes
around send/persistence still have existing delivery limitations; first installation
cannot restore an older version's unsaved baseline. Rule changes need checkpoint version
bump. Storage errors exposed, not secrets.
Tests: 80 backend tests, 19 SSR checks, local/cloud production builds passed. New cases
cover restored adjacent event, duplicate same candle, aged checkpoint rejection, gap,
stale reset/deletion and different-provider rejection. No interactive browser QA.
Deployed JS index-TS8KhH8f.js, CSS unchanged index-Dx4i4jp8.css. Loopback/private HTTPS
health and JS HTTP200; live monitoring reasons returned for all three indices, no errors,
three checkpoint rows persisted. No extra live restart forced during trading; actual
restart recovery validated in tests, not a second production restart. Cloud renewal
owner/enabled unchanged, no token edits or manual rotation. Rollback image
index-desk:before-alert-status-20260922; source backup
/opt/index-desk-source-before-alert-status-20260922.tar.gz. Both persistent volumes and
environment preserved. Local source archive removed. Next: observe live status through
next closed candle/restart; optional early alerts and retry delivery remain future work.

## Telegram layout release - 2026-09-22
Implemented/tested/deployed at user request. New telegram_format.py creates bounded,
HTML-escaped messages with bold sections, IST timestamps, grouped two-decimal prices,
explicit bullish/bearish confirmed labels, neutral invalidated label and no-opposite-
signal clarification. Uses colored emoji rather than custom text color. Includes
reference/trigger/invalidation, evidence and cautions, and HTTPS dashboard button.
Setup events now carry structured display fields; existing plain dashboard messages,
eligibility, thresholds, identity and cooldown unchanged. Legacy/system messages use
safe generic layout. HTML and keyboard based on https://core.telegram.org/bots/api .
83 backend tests passed; initial test command used wrong cwd, corrected to backend.
Cloud build passed (frontend unchanged index-TS8KhH8f.js). Live monitoring status has
no monitor/checkpoint/delivery errors. One explicitly labelled LAYOUT TEST / SAMPLE
DATA preview accepted by Telegram using deployed formatter. Preview was not inserted
as a fabricated market event in dashboard history; phone appearance not yet confirmed.
Rollback image index-desk:before-telegram-layout-20260922; backend-only source backup
/opt/index-desk-source-before-telegram-layout-20260922.tar.gz. Credentials, renewal
ownership settings and both persistent volumes preserved. Local archive removed.

## Final session handoff / user confirmations - 2026-09-22
User requested handoff and reusable next-session prompt. No new deployment or live
server probe for this documentation-only task; status below is last verified.
User explicitly confirmed receipt of both the original delivery test and the new
Telegram layout preview. This supersedes earlier pending phone-receipt notes.
Latest deployment container healthy and private HTTPS health OK after Telegram release.
Frontend remains JS index-TS8KhH8f.js / CSS index-Dx4i4jp8.css; latest backend includes
telegram_format.py and structured setup display fields. Latest full backend suite 83
passing; latest frontend render suite 19 passing. No unsaved planned code changes.
Working tree remains heavily dirty/untracked, including generated files: preserve it;
no reset or blanket commit. Git may need command-scoped safe.directory=D:/mlData/mlData.

Priority next work:
1. Read-only Dhan renewal status check. Last known expiry 23 Sep 2026 08:49:57 IST,
   eligibility 06:49:57 IST; last_renewed_at still null at last check. Earlier HTTP400
   cause unresolved. Do not claim auto-renewal fixed or successful without new evidence.
2. Screenshot-led UI compactness: shorter market summary, compact 1/5/15m trend rows,
   fewer crowded chart-axis labels, simpler setup cards with directional titles,
   consistent price/time formats. Applies to laptop and mobile. PROPOSED, not done.
3. Investigate ticker/main-price snapshot mismatch; don't mask it with invented prices.
4. Browser/device QA still incomplete. User supplied laptop screenshots; no interactive
   browser surface available from tools. Phone navigation/zoom/touch need verification.
5. Optional future work: candidate-alert opt-in, bounded delivery retries, stock watchlist,
   streaming and structured earnings calendar. None implemented in this session.

Preserve alert thresholds/freshness semantics unless explicitly requested otherwise.
Checkpoint recovery is conservative, tested with mocks; no deliberate second live
restart was done for recovery verification. Telegram alerts are app observations using
Dhan data, not broker recommendations; invalidation does not imply opposite confirmation.
User preference: always plan first, analyse relevant source, implement, test, then deploy
when authorized. Never expose credentials; cloud remains sole token-renewal owner.
Resume instructions saved in docs/NEW_CHAT_PROMPT.md. No tests rerun for handoff-only edit.


## Compact Overview and synchronized selected quote - 2026-09-22 (LOCAL ONLY)
Planned, inspected source and dirty tree, implemented and tested locally at user request.
Read-only cloud check at approximately 10:41 IST: container healthy, loopback health OK;
monitor enabled, Telegram enabled, all indices checked at 10:41:49 IST, no monitor,
checkpoint or delivery errors. Recent NIFTY/BANKNIFTY 10:40 confirmations marked
telegram_sent. No Telegram test sent and no cloud mutation/restart performed.
Sanitized auth: enabled/owner true, error/failure fields null, no pending persistence,
last_attempt_at and last_renewed_at null. Due 23 Sep 06:49:57 IST, expiry 08:49:57 IST.
Automatic rotation is STILL UNVERIFIED; earlier failure cause remains unresolved.

Local changes:
- Market summary keeps direction, next condition and caution visible; supporting
  explanation expands. Trend frames use compact rows with expandable meaning/values.
- Setup cards use Bullish breakout / Bearish breakdown, explicit invalidated titles,
  trigger and invalidation prices; rules/evidence/concerns/next reference expand.
- Chart overlay axis labels and marker text are off by default, selectable in Chart
  settings. Reference lines and markers remain; latest candle price stays visible.
- Shared two-decimal price and dated 24-hour IST timestamp formatting across hero,
  selected ticker, setup cards and research readouts; missing/nonfinite prices unknown.
- Mismatch investigation: ticker independently polls every 10 seconds, main dashboard
  every 5 seconds after responses; backend snapshot cache is 3.1 seconds. Different
  request times can legitimately produce different snapshots. Selected ticker now
  consumes the same dashboard price/change/source time/quality as hero, and uses its
  connection error state. During selection/loading it shows unknown instead of an old
  index or independent ticker quote. Other indices retain independent overview polling.
  No invented prices, candle substitution, or freshness threshold changes.

Validation: 13 frontend helper tests, 24 SSR checks and production build passed;
new coverage includes price/time formatting, snapshot selection/loading/missing values,
index changes and directional/invalidated titles. Build output in OS temp directory,
existing frontend/dist preserved. Backend unchanged; backend suite not rerun.
Browser inventory returned no apps/browsers, so laptop/mobile visual, touch, zoom and
chart interaction QA remain UNVERIFIED; SSR does not establish responsive appearance.
No deployment. Production remains JS index-TS8KhH8f.js / CSS index-Dx4i4jp8.css and prior
Telegram-layout backend. Existing work, alert thresholds, freshness logic, cloud-only
renewal ownership, production environment and persistent volumes preserved.
Next: visually inspect local UI when a browser is available; observe scheduled cloud
renewal separately; deploy only after a new explicit user request.


## Advanced Dhan research refresh - 2026-09-22
User requested exploration of Dhan docs/APIs/MCP/skills for advanced trading support.
Reviewed official v2 pages and dhan-oss repository; new docs routes again returned
identical landing content, including MCP tools/install pages. Homepage retrieval
failed. Saved source-linked proposals in DHAN_ADVANCED_ROADMAP.md. Earlier capability
review's missing bid/ask implementation statement is obsolete: those fields now exist.
Recommended options contract/risk comparison, setup outcome lab, futures VWAP/volume/OI,
constituent breadth, bounded streaming and an evidence-grounded read-only assistant.
These are proposals, not proven trading edges or implemented features. ScanX has no
documented public API per official skill reference; depth route is NSE-only; plan and
feed entitlement need verification. No MCP/skill installed or authenticated broker
request, token change, Telegram message or deployment performed. Prior compact UI
remains local. No application tests rerun for documentation-only research.


## Options comparison/risk and compact UI deployed - 2026-09-22
User authorized plan/review, implementation, testing and deployment. Bounded first
roadmap release: five nearest strikes in CURRENT expiry, call/put comparison with
spread%, bid/ask units, volume, OI and delta; sort by strike or valid spread. Long
option simulator exposes per-unit expiry payoff, break-even and maximum loss with
entered costs, plus limited pre-expiry Greek sensitivity estimate. No guessed lot
sizes, order quantities, short/multi-leg positions or extra expiries. These remain
explicit follow-ups, alongside later outcome lab/futures/breadth/streaming phases.
See OPTIONS_RISK_RELEASE.md for formulas, sources, assumptions and validation.

Entry uses current ask; pre-expiry midpoint approximation deducts half the current
spread for hypothetical exit, so unchanged conditions lose full spread plus entered
cost. Zero costs explicitly exclude brokerage/taxes. Greek estimates restricted to
+/-1% index, 0-24 hours and +/-2 IV points, withheld within 24 hours of expiry and for
missing/invalid Greeks/IV, impossible estimated prices, invalid identity/quote or
stale/unusable inputs. Current expiry close assumed 15:30 IST. All currency amounts
are PER UNIT, not per lot. Expiry payoff remains available on expiry morning when
inputs are usable; NIFTY smoke-test expiry was today, so Greek guard is intentional.
Selected contract strike/ID retained through refresh, reset on symbol/expiry; results
recalculate from current snapshots rather than simulating a saved trade.

Also released preceding local compact summary/trend/setup/chart-label improvements
and selected ticker/hero snapshot synchronization. No backend/rule changes. Cloud
source audit showed only expected eight changed frontend files plus two new files.
Tests: 23 helper tests, 83 backend tests, 29 SSR checks and local/cloud builds passed.
Browser inventory empty again; viewport/touch/disclosure/real-device QA remains pending.
Live NIFTY API ready/usable: 236 rows, 96 two-sided calls, Greeks fields on 236 calls.
This confirms input availability, not model accuracy or full browser interaction.

Uploaded only 10 frontend source files. Rollback image:
index-desk:before-options-risk-20260922. Source backup:
/opt/index-desk-frontend-before-options-risk-20260922.tar.gz.
Deployed JS index-DmuFK_F_.js / CSS index-0xAs6uzb.css match local build; private HTTPS
HTML references both and assets/health return HTTP 200. Container healthy. Backend
source hashes, private environment hash and persistent mount configuration identical
before/after. Production env and both volumes preserved; no token edits or Telegram
test. Sole cloud renewal owner/enabled true, error null, persistence_pending false,
last_renewed_at null; due 23 Sep 06:49:57 IST. Automatic renewal STILL UNVERIFIED.
Monitoring checked all indices at approximately 11:29:46 IST with no monitor,
checkpoint or delivery errors. No deliberate additional restart for continuity testing.

Release shell wrapper had a trailing heredoc delimiter error AFTER successful build,
restart and preservation assertions. Independent post-release verification passed;
no second deploy/restart needed. Local source archive removed after verification.
Next: device/browser visual QA; observe scheduled renewal; verified lot metadata and
additional expiry support before claiming lot-based sizing or cross-expiry comparison.


## Expiry explorer and matched lot sizing - 2026-09-22 (LOCAL ONLY)
Continued next-step plan: read-only cloud container healthy and health OK; safe auth
owner/enabled true, no error/pending persistence, last_renewed_at null. Due remains
23 Sep 06:49:57 IST; actual automatic renewal STILL UNVERIFIED. Browser inventory
again empty; device QA cannot be completed in current tool environment.

Implemented locally: separate expiry explorer, four nearest active dates plus any
active configured monitoring expiry; exact-strike cross-expiry snapshot comparison;
public instrument-master contract matching; hypothetical lot totals for long-option
scenarios. Full plan/design/limits/sources in OPTIONS_EXPIRY_LOTS.md. No configured
expiry or alert threshold changes. Dedicated symbol+expiry chain cache shares monitor
requests; metadata uses separate public client without credentials. Metadata failures
withhold lot totals, preserve per-unit calculations and do not affect monitor chains.
Chain copies enriched by exact exchange/underlying/ID/expiry/strike/side matching;
no hard-coded lots. Cached one hour, same IST date; conflicting/invalid/missing lots
remain unknown. UI clears wrong-symbol/expiry data and resets scenario selection when
expiry changes; selected missing strike is never replaced with another strike.

Validation: 93 backend tests, 27 helper tests, 34 SSR checks plus 3 identity assertions,
production build and scoped whitespace check passed. Build in OS temp; frontend/dist
preserved. Local JS index-OjMcq2lr.js / CSS index-BXwiO_t-.css. Public master parsed
9,564 valid identities. Local matcher against existing cloud snapshots matched both
sides on all 236 NIFTY, 364 BANKNIFTY and 196 SENSEX strikes. No local credential use,
local app/monitor/renewal startup, or authenticated new-expiry broker call. New expiry
routing tested with mocks; live alternate-expiry and actual browser QA still pending.

NOT deployed. Production stays index-DmuFK_F_.js / index-0xAs6uzb.css and prior backend.
No Telegram test, manual renewal, production configuration or volume mutation. Keep
existing dirty work. Next: review local UI when available, deploy this backend/frontend
release only when requested, then verify new endpoints with approved live selections.


## Expiry explorer and lot totals deployed - 2026-09-22
User continued the release workflow. Reviewed source and live cloud state; source
hash audit found only expected eight changed files plus two new files. Revalidated
93 backend tests, 27 frontend helper tests, 34 SSR checks plus 3 snapshot-identity
assertions. Prior local build and new cloud build match JS index-OjMcq2lr.js and CSS
index-BXwiO_t-.css. No additional feature changes in this deployment turn.

Uploaded exactly 10 backend/frontend source files; no manifests, environment, data
or generated files. Retained image index-desk:before-expiry-lots-20260922 and source
backup /opt/index-desk-source-before-expiry-lots-20260922.tar.gz. Verified private env
content/permissions/ownership, persistent mounts and all unrelated source identical.
No token change, forced renewal, Telegram test or extra restart. Local release archive
removed. Prior cloud-only auth ownership and alert rules preserved.

Live new-endpoint verification after release:
- NIFTY 22 Sep: 236 strikes; 29 Sep: 268 strikes.
- BANKNIFTY 29 Sep: 364 strikes; 27 Oct: 355 strikes.
- SENSEX 24 Sep: 196 strikes; 1 Oct: 182 strikes.
All calls and puts in these six returned chains matched lot sizes. Metadata fetched
once at 11:50:12 IST and shared for these requests. Exact requested symbol/expiry
confirmed; invalid expiry request returned 400. Default monitoring expiry remained
unchanged for all three indices. This validates real alternate-expiry input and
metadata integration, not prediction accuracy or browser interaction.

Container healthy; loopback/private HTTPS health OK; HTML references matching JS/CSS
and both assets returned 200; HTTPS expiry-list endpoint returned 200. Notifications
and Telegram enabled, no monitor/checkpoint/delivery errors. Safe auth enabled/owner
true, error null, persistence_pending false, last_renewed_at null. Due remains 23 Sep
06:49:57 IST; automatic rotation STILL UNVERIFIED. Device visual/touch/selection QA
remains pending because the prior browser inventory had no available surface.

Expiry explorer and hypothetical lot totals are NOW DEPLOYED. README and
OPTIONS_EXPIRY_LOTS.md updated. Next: device QA and scheduled renewal observation;
then plan the setup outcome lab without changing existing alert eligibility.

## Screenshot technicals review - 2026-09-22
Analysed supplied pivot, moving-average and indicator screenshots against existing
Research/structure/indicator/provider/Learn source. Saved docs/TECHNICALS_UI_PLAN.md:
extend existing trend panel with a shared expandable technical-details area, clear
daily pivot basis and price-distance labels, per-indicator explanations, and staged
long-history support. Existing EMA/RSI/ADX/ATR can be reused; 30 calendar days of
daily history cannot support 100/200-day averages. Distinguish formula pivots from
existing swing zones; avoid nondirectional indicator votes and ambiguous distances.
Reviewed official TradingView/Fidelity references. Documentation only: no app code,
tests, cloud checks, deployment, Telegram tests or renewal actions in this review.
Production remains the expiry-explorer release above; automatic renewal is still
unverified. Next implementation: existing-indicator explanations and daily pivots,
then local numerical/freshness/accessibility/responsive tests before release.

Additional screenshots reviewed: indicator selector and FVG/liquidity/BOS/market
structure/order-block concepts. Extended TECHNICALS_UI_PLAN.md with placement across
Overview chart, Options OI distribution, Learn and future opt-in alerts. Defined
data prerequisites, option-chart versus index-chart distinction, no-look-ahead
confirmation and experimental pattern lifecycle validation. VWAP remains blocked
for spot indices without valid traded volume. This addition is planning only;
no application implementation/testing/deployment or live cloud actions performed.

## Technical details first local implementation - 2026-09-22
Implemented display-only Classic daily pivots in technical_context.py and a separate
ResearchView field; no additions to alert reference levels or threshold changes.
Latest returned session before today is explicitly dated. Calendar coverage is not
verified, so current-price distances are withheld. Invalid OHLC returns unavailable.
Overview now has a full-width expandable Technical details section replacing the
wide indicator table, with completed-frame EMA/RSI/ADX/ATR/DI values and paused
interpretation for stale/incomplete inputs. Shared concept disclosures appear there
and in Learn, including Supertrend/Bollinger/MACD/VWAP/OI/BOS/FVG/order blocks with
clear unavailable/educational labels. No new signals or notifications are enabled.

Local validation passed: 95 backend tests including pivot numerical/invalid-input
and partial-session exclusion cases; 37 SSR rendering cases; production build to
temporary directory (JS index-DkI1LI-f.js / CSS index-BpgI8HHK.css). Existing generated
dist and dirty work preserved. Visual/touch QA remains pending; SSR is not browser
interaction verification. Not deployed. No cloud/environment/volume/renewal action
or Telegram test. Automatic renewal remains unverified, not rechecked this turn.
Remaining plan: per-row navigation links, chart pivot toggles, verified session
coverage/distances, longer daily history/SMA, OI distribution and additional computed
indicators; experimental structure detectors/alerts require separate validation.

## Technical explanation navigation and overlays - 2026-09-22
Local frontend continuation: each indicator reading and pivot section now links via
Why? to its shared concept disclosure. Navigation opens enclosing details, focuses
the target summary and scrolls it into view. Chart shortcut opens Technical details.
Optional daily pivot overlays default off; nearest references bracket the selected
frame's last completed close, with a separate all-level option. Source date and
unverified-calendar coverage are explicit; these are reference snapshots extending
across the chart, not historical signals. Existing alert inputs remain untouched.

Passed two focused helper tests (nearest/missing/nonmutation and disclosure/focus
navigation), 37 SSR cases and production build to temp. JS index-8CQ--ji8.js and CSS
index-CbvwPIHD.css. Backend unchanged this turn; prior 95-test result applies to its
unchanged implementation. Browser visual/touch QA still pending. Not deployed;
production, environment, persistent volumes, renewal and Telegram untouched. No
fresh cloud-status assertion. Remaining: session coverage/distances, long-history
averages, OI distribution, computed indicators and validated experimental detectors.

## OI distribution implemented locally - 2026-09-22
Added expandable Options OI-by-strike view using the existing monitored-expiry
snapshot, with nine nearest strikes or all returned strikes. Calls and puts share
the full-chain maximum scale. Reported zero stays zero; missing/invalid OI stays
unavailable. Previous-day changes, symbol/expiry and receipt timestamp are explicit.
Missing spot requires all-strike selection rather than inventing nearby strikes.
Snapshot/freshness wording and interpretation disclosure explain that concentration
does not prove support/resistance or option writing. Separate expiry explorer does
not alter this view; no extra requests, backend changes or new alert eligibility.

Passed two focused OI helper tests, 39 SSR cases and temporary production build:
JS index-iO9u-5jX.js / CSS index-DTf3X-_v.css. Browser/touch QA remains pending.
Not deployed. Existing production/environment/volumes and Telegram untouched;
automatic renewal remains unverified and was not rechecked this turn. Remaining
planned work includes session coverage/distances, longer daily averages, calculated
MACD/Supertrend/Bollinger overlays and separately validated pattern detectors.

## MACD and Bollinger readings implemented locally - 2026-09-22
Added display-only per-frame technical payload: MACD(12,26,9), SMA-seeded EMAs
without intermediate rounding; Bollinger(20,2) using population standard deviation.
Computed from existing completed bars, withheld for detected intraday history gaps.
MACD needs 26 bars, signal/histogram 34, bands 20. Technical details exposes these
through a nested disclosure with linked definitions and existing freshness wording.
No new chart series, alert rules, broker requests or renewal behavior.

Validation: 98 backend tests passed, including constant/linear numeric fixtures,
warm-up/invalid values and gap suppression; 39 SSR cases and production temp build
passed. JS index-c3BnGrJ1.js / CSS index-DTf3X-_v.css. Not deployed; device visual
and interaction QA remains pending. No cloud checks or Telegram tests this turn.
Definitions checked against Fidelity MACD guide and TradingView Bollinger guide:
https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/macd
https://www.tradingview.com/support/solutions/43000501840-bollinger-bands-bb/
Remaining: chart overlays, Supertrend, longer daily history and verified pivot
session coverage; experimental detectors and alerts still require separate work.


## Supertrend readings implemented locally - 2026-09-22
Added display-only Supertrend(10,3) to completed-frame technical readings. Wilder
ATR seed includes first high-low and nine subsequent true ranges; initial down
state, strict close crossings, full-precision band recursion. Explanation documents
parameters/seeding and possible vendor differences. Direction display obeys existing
freshness/history eligibility and is separate from EMA trend. No alert changes.
Validated against TradingView documented band recursion:
https://www.tradingview.com/support/solutions/43000634738-supertrend/
100 backend tests passed (including seed, warm-up, up/down switches, flat/invalid
input), 39 SSR cases and temp production build passed. JS index-Cv3mW29S.js / CSS
index-DTf3X-_v.css. Not deployed; browser/mobile QA and chart series still pending.
No cloud/renewal/Telegram/environment/volume actions. Automatic renewal remains
unverified. Longer daily history and verified pivot coverage remain outstanding.


## Bollinger and Supertrend chart overlays - local, 2026-09-22
Added optional chart settings for Bollinger(20,2) cyan lines and Supertrend(10,3)
pink line, both off by default. Backend sends bounded last-240 completed-bar series
with warm-up from full returned history. Supertrend recursion is shared with its
reading calculation; Bollinger windows share the reading formula. Incomplete frames
withhold series. Historical plots are known at candle close, explicitly labelled.
No alerts, broker calls, production changes or Telegram tests added.
101 backend tests passed, including final-reading equality, timestamp alignment,
bounded history and prefix stability; 39 SSR cases and temp production build passed.
JS index-DALmLiBa.js / CSS index-DTf3X-_v.css. Not deployed. Actual browser/touch
rendering remains unverified; chart interactions require visual QA before release.
MACD lower pane, long daily history, pivot session coverage and experimental pattern
work remain pending. No fresh cloud/renewal verification this turn.


## Technicals release DEPLOYED - 2026-09-22
User explicitly requested development/deployment. Revalidated 101 backend tests,
31 frontend helper tests and 39 SSR cases. Uploaded exactly 11 source files for
technical calculations/schema, Overview chart/details/Learn, Options OI distribution
and styles. Cloud build matches tested JS index-DALmLiBa.js / CSS index-DTf3X-_v.css.
Rollback image index-desk:before-technicals-20260922; source backup at
/opt/index-desk-source-before-technicals-20260922.tar.gz. Existing environment
hash/permissions/ownership, persistent mounts and unrelated app/source files verified
unchanged after replacement. No production config or volume edits; no Telegram test.

Post-deploy: healthy container and health endpoint; private HTTPS HTML and both
assets 200. NIFTY/BANKNIFTY/SENSEX return pivot source 2026-09-21 and Supertrend
series of 240/240/132 points for 1m/5m/15m. Monitoring enabled with no monitor,
checkpoint or delivery errors. Auto renewal enabled and sole owner true, error null,
persistence_pending false, last_renewed_at null; due 23 Sep 06:49:57 IST. Automatic
rotation STILL UNVERIFIED. Local release tar removed. Device visual/touch QA remains
pending; deployment checks do not establish browser interaction quality.

Technical details, shared educational concepts, daily pivots, OI distribution,
MACD/Bollinger/Supertrend readings and optional Bollinger/Supertrend/pivot overlays
are now deployed. No new alert types or threshold changes. Still pending: daily
long-history averages, verified pivot-calendar coverage/distances, MACD lower pane,
and experimental structure detectors with replay validation before alerts.


## Candle inspector clarity - LOCAL, 2026-09-22
User flagged cluttered OHLC/EMA sentence and requested web research. Reviewed official
TradingView mobile OHLC behavior and Lightweight Charts legend/tooltip tutorials.
Replaced sentence with attached fixed inspector: labelled OHLC grid, separate
colour-keyed EMA values, candle-start IST timestamp, selected/latest-completed label.
Falls back to latest completed bar when crosshair is absent, matching EMA by exact
bar time; selected state is guarded by symbol/timeframe. Narrow phones use two
columns. EMA readout follows its visibility toggle. Long chart notes collapsed.
Sources: https://tradingview.github.io/lightweight-charts/tutorials/how_to/legends
https://tradingview.github.io/lightweight-charts/tutorials/how_to/tooltips
https://www.tradingview.com/support/solutions/43000502564-i-can-t-see-ohlc-indicator-values-and-the-crosshair-cursor/
41 SSR cases and local build passed (index-BD4WqU-n.js / index-CPRQxVQX.css).
Not deployed; actual browser/touch QA pending. Production remains technicals release.
No backend, alert, environment, volume or renewal changes.


## Candle inspector DEPLOYED - 2026-09-22
User explicitly requested deployment. Uploaded only Research.jsx, CandleInspector.jsx
and styles.css. Prior local 41 SSR checks/build passed; cloud build matches
index-BD4WqU-n.js / index-CPRQxVQX.css. Rollback image
index-desk:before-inspector-20260922 and source backup
/opt/index-desk-source-before-inspector-20260922.tar.gz retained.
Verified healthy container/health, private HTTPS HTML and matching assets 200;
monitor checks for all three indices with no monitor/checkpoint/delivery errors.
Environment contents/permissions/ownership, mounts and all unrelated app/source
hashes preserved. No backend changes, Telegram tests or manual renewal.
Cloud auto-renew enabled/owner true, error null, last_renewed_at null; due remains
23 Sep 06:49:57 IST. Actual rotation still unverified. Device visual/touch QA remains
pending. Local release archive removed; new candle inspector is now deployed.


## Offline paper research foundation - 2026-09-22
Following Dhan documentation review and user continuation, added isolated
research/paper intention journal. No broker transport/network/auth, no live orders,
no app integration. SQLite event deduplication persists across restart and rejects
conflicting retries. Quantity/price/identifier validation; lot metadata supplied,
not independently verified. RECORDED_ONLY does not represent fills or positions.
Four local tests passed: concurrent retries, restart/canonical price, conflicts and
invalid input. README records outstanding strategy/risk specifications and simulation
requirements. No strategy defaults chosen; runner/fills/risk engine remain unbuilt.
Not deployed; production/alerts/renewal untouched. Automatic renewal not rechecked.


## Offline single-snapshot fill simulator - 2026-09-22
Added research/paper/fills.py: exact-contract top-of-book hypothetical fills with
mandatory latency/freshness/slippage/per-unit cost assumptions; partial whole-lot
fills and explicit unfilled reasons. No broker transport/app integration. Independent
of journal: no persisted fills, positions, shared liquidity consumption, account risk
or session/expiry validation yet; README states limits explicitly. Eight paper tests
passed covering journal plus fill boundaries, stale/missing quotes, identity, limits
and configuration. User strategy/risk specification requested asynchronously, remains
unset. Not deployed; production/alerts/cloud renewal untouched and not rechecked.


## Paper experiment reporting foundation - 2026-09-22
Added offline report.py and labelled example.synthetic.json. Requires explicit paper
provenance and experiment descriptions; computes net supplied-cost closed-trade
accounting, drawdown and loss streaks; rejects overlaps/duplicates/invalid inputs.
Eleven offline tests pass. Synthetic fixture is not a strategy backtest or capital
recommendation. No replay against market data, strategy runner, risk enforcement or
position tracking yet. No production changes/deployment, broker calls or renewal
checks. README documents CLI and limitations. Next: integrate deterministic replay,
contract/session validation and risk/position state before paper operation.


## Persistent offline replay ledger - 2026-09-22
Added research/paper/replay.py joining intention validation and hypothetical fills
with SQLite atomic event/state persistence. Explicit immutable capital/spend cap,
one bought-option position, no averaging/shorting, fee allocation and realized P&L.
Retries deduplicated; changed event requests rejected; chronological evaluation and
conservative consumed-quote tracking; entry pause permits exits. IOC-like remainder
cancellation explicit. Fourteen offline tests pass. No real market replay or live
orders. README documents missing session/contract checks, mark-to-market/daily loss
limits, strategy generation, history scaling and partial-exit report aggregation.
Not deployed; production/alerts/renewal unchanged and not rechecked.


## Offline replay session and loss gates - 2026-09-22
Replay requires explicit dated session windows and daily_loss_limit. All relevant
quote/order/evaluation timestamps must be inside supplied session; expiry checked.
Net realized loss threshold latches per-IST-date entry halt, persists on restart,
and does not block valid exits. Seventeen paper tests passed after fixing a local
variable shadowing contextlib.closing; partial exit followed by remaining exit is
covered under pause/loss halt. Supplied calendar is NOT independently verified;
contract/tick metadata and unrealized-loss controls remain outstanding. No deployment,
production/alert changes, broker calls or renewal checks.


## Contract validation and mark-to-market gates - local, 2026-09-22
Added required point-in-time Contract input for paper process: exact supplied
identity/lot match, validity interval and tick-grid limit/fill validation. Added
fresh-bid mark with estimated exit costs, remaining entry costs, cash equity and
unrealized P&L. Missing/stale marks are unavailable. Combined realized+unrealized
loss breach persists entry halt even on recovery; valid exits remain allowed.
21 paper tests pass including metadata boundaries, mismatch, tick/lot rejection,
fresh/stale valuation and recovery after loss latch. Supplied master not yet verified
against historical Dhan data; overnight daily baseline, market adapter, strategy
replay and paper UI remain unimplemented. No live broker calls/deployment/production
changes. README updated with timestamp and valuation limitations.


## Saved-master importer, paper viewer and GIFT review - 2026-09-22
Added offline Dhan CSV point-in-time master resolver and read-only archive audit.
Exact exchange/security/strike/expiry/side validation; explicit tick-unit divisor;
reject duplicate identities and backdated metadata. No historical masters acquired.
Local Paper Trading navigation/viewer imports offline report JSON in browser memory
(no upload), with synthetic/unverified-recorded labels and no trading controls.
23 paper tests, frontend report validator test, 42 SSR cases and build pass:
index-CYnftGnO.js / index-CPRQxVQX.css. Not deployed; browser/touch QA pending.

Read-only cloud audit sampled 200 latest snapshots for each of NIFTY/BANKNIFTY/
SENSEX: all 600 contained some bid/ask rows; zero had source_at. Window approx
12:10?15:29 IST on 22 Sep. Strict recorded strategy replay remains blocked on
exchange timestamp coverage and authentic historical instrument metadata. Do not
substitute receipt time or today's master. No archive modification or broker calls.

Dhan announcement confirms GIFT Nifty chart display, matching user screenshot;
public API security ID/feed mapping remains unverified. See GIFT_NIFTY_REVIEW.md.
No GIFT price/feed or signal added. Production remains candle-inspector deployment.


## Explicit-event replay and Paper Trading deployment - 2026-09-22
Implemented offline run_experiment.py with required evidence-availability timestamp,
contract/session/fill validation and grouped partial exits by originating position.
Added synthetic input/report fixtures and three tests; 26 paper tests pass. This is
explicit supplied-event replay, NOT recorded-data strategy generation. Real archive
source timestamp/historical metadata blockers remain. Overnight daily opening-equity
baseline and independently validated strategy/option-selection rules remain pending.

Deployed frontend-only Paper Trading viewer (More navigation), browser-local JSON
import, synthetic/unverified-recorded warnings, assumptions, closed-trade metrics and
optional replay cash/realized P&L/open-position warning. Research runner is local only.
32 frontend tests, 42 SSR cases and production build passed. Browser/touch QA could
not run: computer-use inventory had no available browser or app surfaces.

Cloud verified healthy before/after; HTTPS assets return 200:
index-Cfk85sHN.js / index-CPRQxVQX.css.
Rollback image: index-desk:before-paper-20260922.
Source backup: /opt/index-desk-source-before-paper-20260922.tar.gz.
Environment digest/permissions/ownership, persistent mounts and unrelated backend/UI
source hashes preserved. No alert threshold changes or Telegram tests.
Monitoring enabled; stale/incomplete inputs suppressed after close; no checkpoint or
delivery error. Cloud remains renewal owner; auto renewal enabled, no auth error,
last_renewed_at still null. Automatic renewal remains UNVERIFIED; next due
23 September 06:49:57 IST. Do not force local renewal.

GIFT Nifty: Dhan public API mapping still unverified. Official Upstox docs now provide
GLOBAL_INDEX|SGX NIFTY with example refresh interval 120 seconds; documented in
GIFT_NIFTY_REVIEW.md. No provider switch, credentials change or feed integration.
Next work: timestamp-complete recordings/authentic dated masters; deterministic
strategy generation; proper overnight accounting; real replay validation; GIFT feed
entitlement/timestamps; browser mobile QA; observe scheduled cloud renewal.


## Recording, overnight accounting, deterministic strategy and UI - LOCAL, 2026-09-22
User requested these four workstreams; plan -> source/protocol analysis -> implement
-> local tests followed. No deployment in this round. Existing cloud viewer remains
index-Cfk85sHN.js / index-CPRQxVQX.css; environment/volumes/alerts untouched.

Recording:
- Added research/paper/recording.py: opt-in bounded Dhan Full-packet capture,
  exact current-master subscriptions, raw binary + parsed bid/ask/quantities,
  last_trade_at and received_at, SHA-256 dated public-master archive, read-only audit.
  No .env loading, renewal, order calls, scheduler, or reconnect loop. Credentials
  only from process env; transport errors sanitized. Live feed NOT exercised.
- Downloaded public detailed master locally: 35,315,702 bytes, captured
  2026-09-22T13:33:24.698865Z. Stored in ignored
  .verification/paper-recordings.sqlite3. Audit: one master, ZERO quote packets.
- resolve_archived verifies stored hash and uses actual capture time. Explicit tick
  divisor still required; live source units and authentic past validity not verified.
- Official Dhan Full-feed docs specify LAST TRADE time, not a separate depth/book
  timestamp. Collector deliberately sets source_at=null and strict_replay_ready=false.
  Therefore this is prospective raw capture capability, NOT verified replay-ready
  Dhan book evidence. Existing missing timestamps remain unrecoverable.

Accounting:
- Replay accounting_version=2, immutable configuration; old ledgers rejected rather
  than silently migrated. Daily equity baseline uses prior supplied-session settlement
  for carries; flat cash otherwise. Explicit settlement requires fresh close mark
  (or flat cash), at exact supplied close. Overnight gap counted in new day's P&L.
- Missing carried baseline stays null and blocks new entries for that session;
  valid exits allowed. Daily loss halt persists across restart/recovery. Daily result
  includes evaluation time. Partial exit aggregation preserved.

Strategy:
- strategy_replay.py: NIFTY first-15-minute range, two contiguous 1m closes confirm,
  CE/PE long, one entry attempt/day. Nearest non-same-day expiry and closest strike
  from supplied dated contracts; lower strike tie. Explicit lots/capital/cost/limits.
- Exit completed close back inside range, >=15:15 IST, or daily halt seen on a later
  closed bar. Missing exit quotes leave position open; no invented forced fill.
- Limits fixed from pre-signal fresh books; only later source quote after latency
  can fill. Ten-second timeout, conservative consumed quote protection, no future
  metadata/price selection. Gap/duplicate bars reject input. LAST_TRADE_ONLY rejected.
- strategy.synthetic.json/.report.json are fabricated demonstrations, NOT market
  backtests or financial recommendations. No recorded-market profitability evaluated.

UI:
- PaperReport pure renderer; mobile single-column trade cards, wrapping IDs,
  expandable interpretation/assumptions, daily baseline/equity/P&L and missing-baseline
  warning; loading/error announcement; extracted bounded file reader.
- Removed stray question mark on chart Technical details button. Existing OHLC/EMA
  grid and overlay defaults retained. Browser visual/touch/file-picker QA remains
  UNVERIFIED: native node tool could not initialize kernel assets; browser inventory
  returned no surfaces. No substitute claim that SSR proves responsive behavior.

Validation: 37 paper tests, 34 frontend helper tests (including 3 import tests),
45 SSR render cases, production build pass. Latest local assets:
index-CJTAp3R-.js / index-MajQBxYw.css, output in TEMP (not tracked dist).
Tests cover overnight gap vs lifetime P&L, missing/stale close, restart, bullish/PE
paths, expiry/strike tie rules, future-limit prevention, metadata hash/time integrity,
Dhan LTT vs book distinction, malformed/oversized/unreadable report input.
README research documentation rewritten to current state and runnable examples.

Remaining external validation: documented timestamped book source + real captures,
live collector protocol/entitlement validation, source tick units, authentic historical
metadata, real recorded replay assessment and actual laptop/mobile browser QA.
No live execution, deployment, Telegram tests or token renewal attempted. Cloud renewal
was not rechecked this round; previous last_renewed_at null remains unverified.


## Local browser QA completed - 2026-09-22
User explicitly requested local browser checks. Built-in IAB unavailable and native
node tool still fails kernel initialization, but a separate headless Chrome test
runner using the preinstalled Playwright package WORKS. This supersedes the earlier
statement that browser verification was blocked.

Added frontend/tests/browser-fixture.py and browser-check.mjs. Fixture uses the mock
provider with a fixed synthetic 315-minute session to exercise seeded EMA20/50.
Browser intercepts all /api requests: synthetic dashboard, no live broker/backend
access. No mutating requests allowed. No token/renewal/Telegram action or deployment.
No app implementation changes were needed in this QA round.

PASS: Chromium laptop 1366x900, mobile emulation 390x844 and 320x740.
- Real browser rendering with zero page runtime exceptions and no horizontal page
  overflow on chart/loaded report views.
- EMA numeric values, overlay toggles, frame switch resetting selected candle,
  desktop crosshair hover, mobile emulated touch-and-hold candle inspection.
- More navigation, real file-input import of synthetic strategy report, malformed
  and >2MiB file rejection, missing daily baseline warning.
- Keyboard expansion of interpretation details, closed-trade cards and single-column
  mobile layout. No mutating API requests.
- Inspected screenshots for chart label/readout spacing and narrow-screen report
  wrapping. No overlap requiring code changes observed.

Evidence: .verification/browser/results.json and laptop/mobile/small-mobile PNGs
(chart, report, mobile touch). Generated artifacts ignored by Git. This is headless
Chrome and mobile emulation, not physical iOS/Android device certification or live
market-data validation. Vite preview started on http://127.0.0.1:5173 (session 27924);
its normal UI still requires the configured local API for live market views.
Reproduction instructions in docs/LOCAL_BROWSER_QA.md.


## Research report UI DEPLOYED - 2026-09-22
User requested deployment after successful local browser QA. Shipped exactly four
frontend files: PaperTrading.jsx, paperReport.mjs, Research.jsx and styles.css.
Live: mobile trade cards, expandable interpretation, daily-equity/baseline result
rendering, stronger import validation and chart explanation label cleanup.
Offline research recorder, ledger and strategy remain LOCAL, not running cloud jobs.

Cloud built assets matched locally tested assets before container replacement:
index-CJTAp3R-.js / index-MajQBxYw.css. Both served over private HTTPS with HTTP 200.
Container healthy; health status ok. Alerts enabled; no checkpoint/delivery errors.
Environment digest, permissions/ownership, persistent mounts and unrelated source
hashes preserved. No Telegram tests, alert threshold changes or credential output.
Rollback image: index-desk:before-research-ui-20260922.
Source backup: /opt/index-desk-source-before-research-ui-20260922.tar.gz.
Guard record: /opt/index-desk-research-ui-guard.json (server-local).


## Recorded availability validation - 2026-09-22 (LOCAL, not deployed)
Cloud read-only checks: production container healthy; `/api/v1/health` returned
process liveness OK. `/api/v1/notifications` reported monitoring enabled with
recent delivered alert events, no checkpoint or delivery error, and Telegram
enabled. Sanitized auth status showed auto renewal enabled, renewal owner true,
no current error, persistence pending false, expiry 2026-09-23T03:19:57Z and
`last_renewed_at: null`; a successful automatic rotation remains unverified.
The guessed `/api/v1/notifications/status` path was a 404 and was not treated as
a monitoring failure; the actual endpoint is `/api/v1/notifications`.

Local implementation: RECORDED strategy replays now require an explicit
`available_at` on every BAR, and continue to use QUOTE `received_at` as transport
availability while requiring separate BOOK `source_at`. Bars available before
their closed `end_at`, missing availability, stale availability, missing bars,
and last-trade-only quotes remain rejected. RECORDED contracts now also require
dated master hash provenance, an explicit verified tick-unit flag, and a positive
source divisor; units are never inferred from price magnitude. Updated research
documentation and added focused coverage. Paper suite: 38 tests passed. No deployment, credential,
environment, volume, alert-threshold, Telegram, or live-feed changes made.

Remaining blockers are unchanged: live capture entitlement/protocol validation,
documented book timestamps, verified source tick units, authentic dated metadata,
bar availability evidence, and real recorded replay with explicit costs/slippage.

Cloud is sole renewal owner, auto-renew enabled, auth error null. last_renewed_at
still null: automatic renewal remains UNVERIFIED, not claimed successful. Next due
remains 23 September 06:49:57 IST from preflight status. No renewal forced.
Local test evidence: 37 paper tests, 34 frontend tests, 45 SSR render cases,
production build and Chrome laptop/390px/320px browser tests previously passed.
No code changes since browser QA beyond deployment/handoff work.


## Session close / next-chat handoff - 2026-09-22
Updated docs/NEW_CHAT_PROMPT.md to current deployed/local state; removed obsolete
HTTP400 and early test-count claims. No code or deployment changes in this closure.
Cloud status was not rechecked during handoff preparation: last deployment checks
above are point-in-time observations. Read-only recheck is the next session's first task.

User asked how to paper trade in the app. Explained: More -> Paper Trading -> choose
research/paper/strategy.synthetic.report.json -> inspect account/daily result,
interpretation, assumptions and closed trades. Explicitly clarified that this is a
report viewer, not a continuous paper runner, simulated Buy/Sell UI or live portfolio.
Synthetic profit is an accounting example, not proof of strategy performance.

Next objective: validated recorded-data paper research. Outstanding evidence includes
book-timestamp semantics, live feed protocol/entitlement checks, source tick units,
authentic historical metadata and recorded bar-availability times. Do not silently
replace missing book source times with trade or receipt times. No real capital/risk
configuration selected. New work starts locally; new deployment authorization required.
Browser tooling workaround is documented and verified: use headless Playwright with
installed Chrome, not a claim that empty built-in tool inventory makes QA impossible.

## Recording validation and renewal failure — LOCAL, 2026-09-23

Read-only cloud check at 03:09:26 UTC / 08:39:26 IST: container healthy,
health OK. Monitoring and Telegram enabled, no monitor/checkpoint/delivery errors;
last_checked empty and outside schedule, so active market-hours cycles NOT verified.
Cloud remains renewal owner/enabled. Last attempt 03:05:45 UTC returned HTTP 400 /
DH-906; last_renewed_at null, persistence_pending false. Retry due 03:10:45 UTC;
recorded expiry 03:19:57 UTC / 08:49:57 IST. Automatic rotation remains UNVERIFIED
and currently failing. No credential changes, manual renewal or Telegram tests.
Next operational step: recheck sanitized status; if still rejected, investigate
with read-only broker validation and privately supplied current Dhan Web credential
only under user authorization. Do not infer broker access from process health.

Local recording.py audit now checks saved master hashes, aware timestamps,
master-before-packet ordering, orphan references, receipt regressions and raw/parsed
packet consistency. Reports integrity separately from strict replay blockers.
Added tests for read-only operation, empty archive, tampering and malformed evidence.
All 41 research tests pass. Actual archive: one intact master captured after market
close on 22 September, zero packets. No real recorded-data replay can be evaluated.

Official Full and dedicated 20/200-level depth documentation lacks book timestamps;
historical candles lack first-availability times; master docs do not explicitly
establish tick-unit conversion. Findings and prospective collection requirements in
docs/RECORDED_REPLAY_VALIDATION.md. No invented timestamps or inferred tick divisor.
Live capture/entitlement, dated contract coverage, tick units and bar availability
remain external blockers. No real capital/risk configuration selected.

Changes remain local. Deployed analytics/report viewer unchanged; research tools
not deployed. No frontend changes or browser rerun needed. Production environment,
volumes, thresholds and freshness rules untouched; unrelated dirty work preserved.

## Updated token deployed — 2026-09-23

User updated local .env and explicitly requested deployment. Validated new token
with read-only Dhan profile HTTP 200 locally and from cloud before applying it.
Transferred only DHAN_ACCESS_TOKEN over SSH stdin; no credential output. Recreated
existing app with --no-build. Verified identical image and persistent volume mounts,
all unrelated environment contents and environment file permissions/ownership.
Research changes remain local; deployed analytics/viewer code unchanged.

Post-deployment: running container Dhan profile HTTP 200, container healthy,
health OK and private HTTPS health HTTP 200. Monitoring enabled with no errors;
last_checked empty outside market schedule, active-cycle freshness not verified.
Cloud auto-renew enabled/owner true, error null, persistence_pending false.
New recorded expiry 24 September 03:06:29 UTC / 08:36:29 IST; renewal due
24 September 01:06:29 UTC / 06:36:29 IST. last_renewed_at remains null:
credential recovery verified, automatic rotation STILL UNVERIFIED.
No manual renewal, local renewal owner, live orders or Telegram test.

## Indicator events and exact-option charts — LOCAL, 2026-09-23

User requested meaningful chart/UI/Telegram indicator signals and selected the option
for individual option-contract charts as well as underlying indices. Implemented
locally; NO deployment, cloud changes or Telegram tests in this work.

Added independent 5m EMA20/30, SMA22/33, RSI50, MACD signal, DI, ADX regime,
Supertrend and Bollinger events, plus explicitly defined FVG/confirmed swing break/
order-block price candidates. Signal panel shows current context and each new event;
Telegram messages include 5m momentum/strength and 15m context, without requiring
15m agreement. Existing setup confirmation thresholds remain unchanged. Freshness,
mock suppression, baseline/recovery, persistent cooldown/dedup preserved; new
indicator events require adjacent monitored 5m closes. These are experimental
observations, not calibrated trade calls. Full rule/limits: docs/INDICATOR_SIGNALS.md.

Charts add EMA30 and readout, SMA22/33, optional RSI/ADX/DI and MACD panes,
latest-candle indicator marker (grouped to avoid overlapping arrows). Oscillator
series share existing seeds, calculated in one pass. Local 3750-bar benchmark:
0.038s vs initial repeated-history implementation 1.096s; not a cloud load test.

Options expiry explorer adds exact strike/CE/PE chart selection. Current-master
identity matching required; missing/mismatched contract rejected, no nearest
substitution. Uses Dhan OPTIDX minute candles, shared pacing/cache, aborts old
selection requests, refreshes only while opened. Option bullish/bearish refers to
premium, not index direction. Option charts are NOT background Telegram watchlists.
Session VWAP uses typical-price candle volume only with observed session open and
complete bars/volume; index VWAP unavailable. OI distribution remains separate;
ambiguous screenshot AD10 not guessed. Live option candle entitlement unverified.

Validation: 111 backend tests, 34 frontend helper tests, 45 SSR cases and production
build pass. Headless Chrome at 1366/390/320 widths passes existing chart/import
checks plus indicator pane toggles; separate option tests verify CE/PE switching,
no page overflow/runtime errors. Synthetic API interception only, no broker traffic.
Screenshots inspected; artifacts ignored under .verification/browser. Build output
in TEMP/index-desk-indicator-build (index-Daab4yw3.js / index-RP9UHujP.css).
Production remains the prior analytics/report viewer with recovered credential;
last token deployment details above still apply. Automatic renewal not rechecked.

## Indicator review and deployment — 2026-09-23

User explicitly requested review and deployment. Reviewed source against the actual
cloud baseline: only intended indicator and exact-option chart changes. Fixed two
review findings before release: pin default ATM strike on opening an option chart
(no automatic contract switching as spot moves), and continuously age option signal
freshness on screen. Exact response identity is checked before rendering. Added
helper tests for future/stale/incomplete data and mismatched contract responses.

Validation: 111 backend tests, 36 frontend tests, 45 SSR cases, production build,
and exact-option Chrome tests at 1366/390/320 widths passed. Earlier comprehensive
chart/import Chrome checks passed in prior implementation round. Fixed a Windows
case-insensitive helper/module filename collision found by the build; helper is
optionChartState.mjs. No test alerts sent.

DEPLOYED exactly 17 allowlisted backend/frontend source files; no research tooling.
Cloud build matched local assets index-8uMejFlh.js / index-RP9UHujP.css.
Preserved environment contents, permissions/ownership, persistent volume mounts
and every unrelated source/build-manifest hash. Existing token not replaced.
Rollback image: index-desk:before-indicators-20260923.
Source backup: /opt/index-desk-source-before-indicators-20260923.tar.gz.
Server guard: /opt/index-desk-indicators-guard-20260923.json.

Postflight 03:42:44 UTC / 09:12:44 IST: healthy container, health OK, private HTTPS
page/assets/health HTTP 200. NIFTY API returns all 1/5/15m signal frames, EMA30
(240 5m points), RSI pane (120 points). Real read-only NIFTY 29 Sep 23350 CE
chart returned 240 minute bars; premium chart is not a background Telegram watch.
Pre-market usable=false was correctly retained; active market-hours indicator
alert delivery has NOT been observed. Monitoring enabled, no monitor/checkpoint/
delivery errors, last_checked empty before schedule. No Telegram test.

Cloud auto-renew enabled/owner true, error null, persistence_pending false,
last_renewed_at null. Next due 24 Sep 06:36:29 IST; automatic rotation remains
UNVERIFIED. No local renewal owner or production credential changes.

## Crossover evidence analysis reviewed and DEPLOYED — 2026-09-23

User requested detailed Dhan/Chartink source review, plan, review, implementation
and deployment. Read full rendered pages via headless Chrome (web extraction
omitted article/scanner bodies). Findings/explicit plan in docs/CROSSOVER_REVIEW.md:
Dhan EMA/SMA examples differ from its FAQ and make unvalidated efficacy claims;
Chartink is a DAILY CASH-stock scan with EMA200 >= daily open, not a bullish
price-above-EMA200 filter. Did not copy stock-price filters or claim performance.

Added deterministic crossover assessment to UI and Telegram: strong directional
close, RSI50 agreement, EMA50/200 price+slope, EMA distance in ATR, weak ADX,
recent recross count, missing data, next condition and slow-average/confirmed-swing
invalidation references. Rules are explicitly experimental, not calibrated odds or
executable stops; index levels are not option-premium stops. New crosses wait for
a later close. First supporting EMA20/30 follow-through within three contiguous
bars gets a distinct event; repeat supporting candles do not repeat that event.
EMA20/SMA50 is a distinct comparison/event; EMA200 and SMA50 overlays optional.
Missing EMA200 slope requires 201 complete bars; volume is optional/unavailable
for spot indices rather than invented. Existing setups/freshness/cooldowns retained.

Validation: 118 backend tests, 36 frontend helper tests, 45 SSR cases and build pass.
Dedicated Chrome assessment QA at 1366/390/320 passes: evidence/missing EMA200,
next-condition/references, overlay toggles, stale suppression, no overflow/errors.
Inspected 320px screenshot. Tests cover new-cross wait, first follow-through only,
bearish symmetry, countertrend EMA200, whipsaws, gaps/future data, missing warm-up
and volume, and risk-labelled escaped Telegram output. No Telegram test sent.

Deployed nine allowlisted source files. Cloud build exactly matched local assets:
index-l7lHyjUY.js / index-RP9UHujP.css. Environment digest, file permissions/owner,
volume mounts and unrelated source hashes preserved. No credential replacement.
Rollback image: index-desk:before-crossover-20260923.
Source backup: /opt/index-desk-source-before-crossover-20260923.tar.gz.
Guard: /opt/index-desk-crossover-guard-20260923.json.

Postflight 04:12:18 UTC / 09:42:18 IST: container healthy, health OK, private HTTPS
page/assets/health HTTP 200. All three indices usable/READY, EMA200 240 points,
SMA50 120 points. Snapshot grades: NIFTY/SENSEX HIGH WHIPSAW RISK; BANKNIFTY
MIXED / WAIT (point-in-time observations, not permanent conclusions). Monitoring
checked all three at 04:12:14 UTC, no monitor/checkpoint/delivery errors.
Actual delivery of a new graded crossover Telegram alert not yet observed.
Cloud auto-renew owner/enabled true, no error/pending persistence, last_renewed_at
null; due 24 Sep 06:36:29 IST. Successful automatic rotation remains UNVERIFIED.
Research recorder/ledger/strategy remain local; exact options remain chart-only.

## Updated token validated and DEPLOYED â€” 2026-09-24

User explicitly requested test, review and deployment after updating the local
 token. Cloud application sources and build manifests match local files; existing
reviewed code was already deployed. No source replacement or rebuild was needed.
Preserved dirty/untracked work and generated artifacts.

Validation: 118 backend tests, 36 frontend helper tests and 45 SSR cases passed.
Production build passed from frontend/ and reproduced index-l7lHyjUY.js /
index-RP9UHujP.css. Initial build from repository root could not find index.html;
correcting its working directory resolved this without code changes.

Preflight cloud health OK; renewal had HTTP 400 failure, last_renewed_at null.
New token validated with read-only Dhan profile locally and from cloud (HTTP 200).
Updated ONLY production DHAN_ACCESS_TOKEN and recreated app, preserving unrelated
environment settings, permissions/ownership, deployed image and named volumes.

Postflight 01:46:19 UTC / 07:16:19 IST: container healthy; private HTTPS page,
health and both assets HTTP 200; running container Dhan profile HTTP 200.
Cloud renewal enabled/owner true, no failure or pending persistence. New expiry
25 Sep 07:11:11 IST; next renewal eligibility 25 Sep 05:11:11 IST.
last_renewed_at remains null: manual recovery succeeded; automatic rotation still
UNVERIFIED. Monitoring and Telegram enabled, no checkpoint/delivery errors;
last_checked empty after pre-market restart, consistent with 09:15 IST schedule.
Market-hours alert operation not verified today. No Telegram test, order, local
renewal or research deployment. Handoff appended without rewriting its existing
mixed-encoding historical contents.
## Broader market evidence and earlier watches - LOCAL ONLY, 2026-09-24

User requested broader short-term signals with scores, supporting/opposing inputs,
OI, zones, confidence, Telegram and a simple UI. Planned/reviewed then implemented
locally; this turn did not authorize a new deployment. Production stays on
index-l7lHyjUY.js / index-RP9UHujP.css plus the earlier 24 Sep token update.

Read-only preflight: cloud health OK; monitoring and Telegram enabled, no delivery
or checkpoint errors; pre-market last_checked empty. Renewal enabled/owner true,
no failure/pending persistence, last_renewed_at null. Automatic renewal UNVERIFIED.

Implementation: market_view.py builds a fixed 100-point evidence budget for
5/15/30/60m trend, grouped RSI/DI/MACD momentum and existing price structure.
60m uses EMA20+slope (21 bars) because the current 10-day data window cannot
reliably warm 50 hourly bars. Other trend groups retain EMA20/50. Missing data
reduces coverage without inflating remaining points. Strong/moderate/low labels
are evidence confidence, not outcome probabilities. Extension and nearby opposing
zones produce WAIT / RETEST. Daily range and previous-day OI/PCR/peak strikes are
context, not invented live flow. OI has 0 directional score weight. Dhan docs read:
https://dhanhq.co/docs/v2/option-chain/ ; no exchange timestamp fabricated.

New early watches require adjacent observed completed 1m closes; startup/gaps/
stale recovery do not replay signals. New closed-15m indicator events supplement
existing 5m events. All receive the same broader context. Telegram headline shows
broader bias before the individual trigger; retains setup invalidation warnings.
Existing freshness, setup thresholds, schedules and persistent cooldown unchanged.
UI adds color/text evidence cards, contributions, missing inputs, conditions for
5/10/15m review horizons and clearly historical assessments in the alert centre.
No numerical timed forecast, constituent breadth or actual order-flow inference.

Validation: 131 backend tests, 36 frontend helper tests, 47 SSR cases, build pass.
Dedicated Chrome QA at 1366/390/320 passed scores/details, historical alert filter,
stale/future suppression, no overflow/errors. Mobile screenshots inspected.
Build index-CN7VurCN.js / index-D-hVDyg7.css in TEMP; 502kB JS advisory warning
(158kB gzip). Existing generated dist/dirty work preserved. No actual Telegram
send, live orders, production source/env/volume writes or local renewal.
Synthetic tests demonstrate mechanics only, not forecast or trading performance.

Rules/plan/validation: docs/MARKET_ASSESSMENT.md. New source/test files are untracked
alongside prior dirty work; do not blindly commit/reset. Future deployment must
include market_view.py, schemas, dashboard, structure_engine, notifications,
telegram_format plus MarketAssessment.jsx, main.jsx, Notifications.jsx,
presentation.mjs and styles.css. New tests: test_market_view.py and
market-assessment-browser.mjs; render-check.mjs extended. Handoff appended without
rewriting its historical mixed encoding.
## Option-strike learning and NSE daily reports - LOCAL ONLY, 2026-09-24

User requested beginner option-chain explanations, FII/DII/Pro/Client activity,
sector heatmap and possible NSE streaming. Read official NSE reports/FII-DII/
real-time-feed pages. Plan and boundaries documented in docs/NSE_CONTEXT.md.
Preflight cloud health OK; monitor/Telegram enabled, no checkpoint/delivery errors,
pre-market last_checked empty. Cloud renewal remains enabled/sole owner, no failure
or pending persistence, last_renewed_at null (automatic rotation UNVERIFIED).

Implemented a strike selector explaining CE/PE previous-day premium/OI changes,
moneyness and conventional build-up/covering/unwinding labels as heuristics, not
proof of writing or buy/sell instructions. Missing/stale inputs withhold readings.
Participant identities cannot be assigned to a chain strike from these feeds.

New NSE reports page (desktop nav / mobile More) shows participant OI and trading
volume by all four groups and six instrument classes, cash FII/DII bought/sold/net
in Rs crore, and a dated sector-return heatmap. Optional older OI CSV compares
position counts against its exact date; not assumed consecutive sessions or fresh
buy/sell flows. Distinguishes uploaded/unverified source and directly downloaded
NSE content. Imports are page-local, bounded/validated, no formulas executed.
Invalid imports clear affected content; stale async completions are discarded.
No changes to alert scores, Telegram delivery, broker feeds or freshness rules.

Added GET /api/v1/nse-reports with fixed public hosts/paths, per-date 15-minute
cache, size/time bounds and no redirects/access bypass. Client validates exact
report-content dates; date mismatch is withheld. Latest-only cash endpoint cannot
be relabelled as historical. Previous weekday default is NOT a holiday calendar.

IMPORTANT: public NSE archive/current/history/cash requests all TIMED OUT in this
environment. Actual report ingestion and current NSE format compatibility remain
UNVERIFIED. No authentic participant numbers or market returns were obtained here.
CSV imports and mocked downloads work in tests. Direct NSE streaming is NOT
connected; official subscription/authorized vendor information is linked. Existing
option chain remains the configured broker feed. No reports influence live scores.

Validation: 133 backend tests, 44 frontend helper tests, 50 SSR cases, build pass.
Chrome 1366/390/320 checks pass report dates, unavailable data, comparison, invalid
import clearing, upload provenance, heatmap and strike pattern/selection behavior;
no overflow or runtime errors. Mobile screenshots inspected. Synthetic fixtures
validate mechanics only. TEMP build index-72NDHWqk.js / index-DtQ1GEHd.css;
523kB main-chunk advisory (165kB gzip). Generated frontend/dist preserved.

NOT deployed; production remains index-l7lHyjUY.js / index-RP9UHujP.css with the
24 Sep token. No production writes, local renewal, real Telegram tests or orders.
Preserved all previous dirty/untracked work, including pending broader assessment.
New source: backend services/nse_reports.py, frontend NseContext.jsx, StrikeGuide.jsx,
nseReports.mjs, optionMeaning.mjs. Updated main.py/routes.py, main.jsx/Options.jsx/
styles.css. Tests: test_nse_reports.py, nse-reports.test.mjs,
nse-context-browser.mjs and extended render-check.mjs. Update deploy allowlist
with these PLUS the preceding market-assessment change when explicitly authorized.
## Automatic ingestion only - local scope correction, 2026-09-24

User explicitly rejected features needing manual CSV imports or unverified feeds.
Verified public NSE access from the CLOUD server read-only: participant OI CSV,
sector index CSV, FII/DII cash API and allIndices API all timed out. Earlier local
probes also timed out. No new NSE source passed automatic-ingestion verification.
Cloud app health OK, renewal_owner true, last_renewed_at null, no pending
persistence or failure. Automatic renewal remains UNVERIFIED.

Removed NSE report navigation/page, CSV imports, backend /nse-reports endpoint
and service, parser and prototype-specific tests from application source. Archived
only those newly introduced prototype files in .verification/nse-prototype-excluded
before removal. They are excluded from application/deployment; do not reactivate
without successful real automated ingestion. Kept the option strike guide because
it consumes the existing automatically fetched broker chain. Prior broader market
assessment remains intact. Paper Trading's separate offline-report workflow is
outside this NSE instruction and remains unchanged.

Local verification: 131 backend tests, 38 frontend helper tests, 48 SSR cases and
production build pass. Dedicated Chrome checks verify no NSE navigation/requests
or CSV imports on Options, strike explanations from automatic snapshot data, and
stale suppression at desktop/mobile widths. See strike-guide-results.json.
TEMP build index-OfYbk-e6.js / index-DkVYyP6d.css (505kB chunk advisory).
No production changes/deployment, token writes, live orders or Telegram tests.
Handoff/NEW_CHAT_PROMPT/NSE_CONTEXT updated. Earlier NSE prototype deployment
instructions are superseded: ship ONLY StrikeGuide.jsx/optionMeaning.mjs and
Options.jsx/styles/main changes along with the still-pending broader assessment.
## Reviewed two-chart / broader assessment release DEPLOYED - 2026-09-24

User explicitly requested review, implementation and deployment. Added a shared
price/momentum chart: EMA20/50 + SMA50 initially shown; optional EMA30/other lines.
Lower pane defaults MACD/signal with RSI and ADX/DI tabs, common time/zoom/crosshair.
Historical crossover markers use short labels and arrows. Clicking marked candles
or the accessible event selector opens the nearby explanation with contemporaneous
RSI/ADX evidence and close availability time. Rounded plotted-series reconstruction
is labelled as historical, limited to available series, skips gaps and never sends
alerts. Current zones are not retroactively attributed to historical crosses.
EMA20/SMA50 first-supporting follow-through event added under existing evidence
rules; tested initial cross waits and subsequent support does not repeat.

Included previously tested pending broader assessment/early closed-1m watches,
15m indicator alerts, historical alert explanations and automatic option-chain
strike guide. NSE report/CSV prototypes remain excluded. Preserved earlier dirty
work; compared local/cloud source hashes and packaged exactly 19 reviewed files.
No dependency, production environment, token, persistent volume or threshold edits.

Tests: 131 backend, 41 frontend helper, 48 SSR, production build PASS. Dedicated
Chrome two-chart QA PASS at 1366/390/320: historical events, explanation, MACD/RSI/
ADX tabs, timeframe reset, no overflow/runtime errors. Existing full browser checks
also PASS at 1366/390/320. Screenshot inspected. Synthetic data validates mechanics,
not predictive performance. Build warning remains 511kB main JS (161kB gzip).

Deployed assets exactly match tested build: index-BWEu9Wx3.js / index-BH8WHQie.css.
Rollback image: index-desk:before-two-chart-20260924.
Source backup: /opt/index-desk-source-before-two-chart-20260924.tar.gz.
Guard: /opt/index-desk-two-chart-guard-20260924.json.
Environment digest/permissions/ownership, named volume mounts and unrelated source
hashes checked before/after deployment. No Telegram test, order or local renewal.

Postflight 03:10:22 UTC / 08:40:22 IST: container healthy, private HTTPS page,
health and both assets HTTP 200. All three index endpoints respond with
market-evidence-v1, 30/60m context frames and 120 SMA50 chart points. Pre-market
usable=false and view UNAVAILABLE correctly withhold live guidance. Monitor and
Telegram enabled; no monitor/checkpoint/delivery errors; last_checked empty before
schedule. Actual market-hours delivery of the new alerts has not been observed.
Cloud sole renewal owner/enabled true, no failure/pending persistence,
last_renewed_at null. Due 25 Sep 05:11:11 IST; expiry 25 Sep 07:11:11 IST.
Automatic renewal remains UNVERIFIED until successful rotation is observed.
## Signal quality and breakout retest review DEPLOYED - 2026-09-24

User authorized review, implementation and deployment. Reused existing ADX,
broader-trend, extension and opposing-level rules; no score weights, alert
thresholds, cooldowns or freshness checks changed. Added explicit signal-quality
panel with colored WAIT/CAUTION/SUPPORTED labels and strength, broader agreement,
entry-location and retest explanations. Telegram includes quality/retest context
on existing qualifying events; caution/watch messages use amber. No new standalone
retest alert category or notification subscription was introduced.

Setup watch now reconstructs an additional retest status per reference level.
After the existing two-close buffered breakout, a LATER completed 5m candle must
touch the frozen breakout band and close beyond the original buffered trigger.
HELD is historical evidence since that breakout, not a prediction or immediate
entry. A closed return through the reference invalidates it. Candle gaps reset
tracking; unavailable references and future closes cannot establish a retest.
Separate statuses: WAITING_BREAKOUT, AWAITING_RETEST, HELD, FAILED. Market-quality
retest summary requires a currently observed confirmed setup in the matching
broader direction. Existing setup confirmation event rules remain unchanged.

Changed six source files: services/setup_watch.py, market_view.py,
telegram_format.py; frontend MarketAssessment.jsx, SetupWatch.jsx, styles.css.
Preserved unrelated dirty/untracked work and generated frontend/dist.
Validation: 134 backend tests, 41 frontend helper tests, 48 SSR renders, production
build PASS. Chrome 1366/390/320 tests pass quality display, mobile overflow,
historical details and stale/future suppression. Mobile screenshot inspected.
Synthetic tests verify mechanics only; no claimed false-positive reduction,
validated success probability, real-data performance result or live retest test.
Existing approximately 512kB JS build-size advisory remains.

Deployment rollback image: index-desk:before-signal-quality-20260924.
Source backup: /opt/index-desk-source-before-signal-quality-20260924.tar.gz.
Guard: /opt/index-desk-signal-quality-guard-20260924.json.
Assets matched tested build: index-ps-61yq1.js / index-Dlt1GA1J.css.
Production environment digest, permissions, ownership, persistent volume mounts
and unrelated source hashes preserved. No secrets printed, renewal forced,
Telegram tests sent or live orders placed.

Postflight 03:33:45 UTC / 09:03:45 IST: container running/healthy; private HTTPS
page, health and assets HTTP 200. All three dashboards respond; premarket
usable=false, view UNAVAILABLE, zero live setups correctly withhold guidance.
Monitor/Telegram enabled, no errors, last_checked empty before market schedule.
New market-hours behavior/delivery not yet observed. Cloud sole renewal owner,
no pending persistence or failure, last_renewed_at null: automatic rotation is
still UNVERIFIED. Token expiry 25 Sep 07:11:11 IST.
## Continued testing - 2026-09-24 (no application change or deployment)

Expanded regression tests: frozen breakout tolerance despite later ATR expansion,
exact-trigger close not qualifying as held, first-held timestamp persistence,
new breakout requiring a new retest after invalidation, and amber Telegram
formatting for bullish direction with weak ADX. All 138 backend tests PASS.
Added HELD/FAILED UI rendering cases and assertion that stale inputs hide a held
retest: 50 SSR cases plus stale-suppression assertion PASS. Telegram formatter
only; no actual Telegram message sent. Tests remain synthetic mechanics checks.

Read-only cloud verification at 03:41:23 UTC / 09:11:23 IST: container healthy;
private page, health and both deployed assets HTTP 200. Three dashboards correctly
withhold live guidance premarket. Monitoring and Telegram enabled, last_checked
empty before market schedule, no reported errors. Cloud renewal owner true,
last_renewed_at null, no pending persistence/failure. Automatic renewal still
UNVERIFIED. Environment digest and volume mounts verified unchanged. No source
fix was needed; only local test files and this handoff changed. Real market-hours
retest behavior and delivery are still unobserved in this verification.
## Manual token deployment - 2026-09-25

User updated local .env token and explicitly requested deployment. Existing
sanitized helper validated the token with Dhan profile HTTP 200 locally and
from cloud, replaced ONLY DHAN_ACCESS_TOKEN in .env.production and recreated
the app using its existing image. Other environment lines, permissions/ownership,
image and persistent volume mounts verified preserved. No source rebuild,
local renewal, live orders or Telegram test. No credentials printed.

Before replacement: cloud last_renewed_at null, failure_kind http_error; automatic
rotation had not succeeded. Prior-day monitor checks had stale/incomplete inputs
and suppressed alerts; no checkpoint/delivery errors reported. Manual replacement
cleared current auth error, but does NOT demonstrate working automatic renewal.

Postflight 2026-09-25 02:45:02 UTC / 08:15:02 IST: container healthy; private page,
health, existing JS/CSS HTTP 200. All three dashboards respond, correctly withholding
premarket analysis. Monitor/Telegram enabled, no current reported errors. Cloud
sole renewal owner/enabled true, persistence_pending false, last_renewed_at null.
New token expiry 26 Sep 08:12:27 IST; renewal due 26 Sep 06:12:27 IST.
Automatic renewal remains UNVERIFIED after the prior HTTP failure.
Assets remain index-ps-61yq1.js / index-Dlt1GA1J.css. Prior source-release environment
digest guards predate this authorized token change and must not be reused as the
current environment baseline. Volume checks still pass.
## Renewal RCA / persistent diagnostics DEPLOYED - 2026-09-25

User requested RCA, implementation and deployment after manual token replacement.
Interpreted RCA as the repeated Dhan automatic-renewal failure. Read official
Dhan authentication/annexure docs; request method/path/headers match documented
GET RenewToken. Historical HTTP 400 / DH-906 does not establish an authentication
root cause (generic annexure labels this an order error). Token origin question
is still unanswered. Current manual token profile succeeded in prior step.

Confirmed diagnostic defect: in-memory attempt details were lost across restart
and token replacement. Implemented bounded 20-event sanitized durable history in
private token-volume token.audit.json (derived from configured token-store path),
atomic writes/private permissions. Stores only timestamp, outcome, HTTP status
and allowlisted DH-nnn code. No token, client ID, broker body, header or exception
text. Status/UI labels historical records across token changes; no prior failures
fabricated. Audit storage errors do not interrupt renewal. No forced rotation or
Telegram test; token, renewal schedule and all alert rules unchanged.

141 backend tests PASS (audit restart, bounds, sanitization, corruption, disk error
plus existing renewal/locking/persistence suite); 50 SSR cases and production build
PASS. Dedicated Chrome AuthStatus history checks PASS 1366/390/320, no overflow or
runtime errors. Tests use synthetic transport only. Existing ~512kB chunk advisory.

Deployed three files: dhan_auth.py, new renewal_audit.py, AuthStatus.jsx.
Rollback index-desk:before-renewal-audit-20260925; source backup
/opt/index-desk-source-before-renewal-audit-20260925.tar.gz; preservation guard
/opt/index-desk-renewal-audit-guard-20260925.json captures current manual token env.
Assets index-BTu_mmQD.js / index-Dlt1GA1J.css match local tested build. Environment
including manual token, permissions/ownership, volumes and unrelated source hashes
preserved. Local test/docs changes retained; no unrelated dirty work reset.

Postflight 02:50:56 UTC / 08:20:56 IST: healthy container; private HTTPS page,
health/assets HTTP 200; three dashboards correctly withhold premarket guidance.
Monitor/Telegram enabled with no current errors; cloud renewal owner true,
history empty/error null, last_renewed_at null, pending false, failure null.
Due 26 Sep 06:12:27 IST; expiry 26 Sep 08:12:27 IST. Automatic renewal remains
UNVERIFIED. This is a diagnostic fix, NOT a proven repair for broker rejection.
See docs/DHAN_RENEWAL_RCA.md. Next: confirm token origin and inspect the natural
scheduled attempt, without claiming a successful rotation before observing one.
## OI / Greeks / premium alert context - LOCAL ONLY, 2026-09-25

Implemented user's option-chain signal request as an explainable CE/PE/WAIT watch
alongside existing broader-market alerts, not OI-only directional triggers. Added
services/option_watch.py; dashboard attaches it to market_view so existing observed
alerts retain the contemporaneous comparison. Telegram shows relevant ATM side,
expiry, indicative ask/spread, Greeks, IV, prior-day OI change and reasons. Current
and recorded UI assessments show both ATM sides through new OptionWatch.jsx.

Experimental screen: supported broader direction + matching quality, receipt <=15s,
assessment <=90s; valid unexpired date (expiry-day watch withheld); exact contract
ID; positive bid/ask and quantities, non-crossed spread <=3% midpoint; absolute
delta .40-.70 with correct side sign; nonnegative gamma/vega, nonpositive theta;
positive IV and valid previous-day price/OI comparisons. Missing/future/stale data
withholds watch. OI does not establish buying/writing or add score points. Source
book time remains unknown; quotes are indicative. No IV history -> no cheap/fair
premium label. Raw theta units not assumed. No price target, order, lot inference
or claim of predictive accuracy. No standalone option-event subscription added.

147 backend tests PASS, including direction symmetry, stale/future/expiry, missing
and crossed/wide books, Greek validity, zero vs missing OI, Telegram escaping/size.
50 existing SSR cases PASS; dedicated Chrome 1366/390/320 current and historical
alert comparison/stale suppression PASS; mobile screenshot inspected. Production
build PASS: local index-C_ct7tB5.js / index-Dlt1GA1J.css, ~514kB advisory. Synthetic
mechanics only, no real option-buying signal accuracy test.

NOT DEPLOYED: latest request did not explicitly authorize a new deployment.
Cloud remains renewal-audit release index-BTu_mmQD.js / index-Dlt1GA1J.css.
No production writes, token changes, Telegram sends or live orders. Dirty work
preserved. Deployment allowlist: backend services/option_watch.py, dashboard.py,
telegram_format.py; frontend OptionWatch.jsx, MarketAssessment.jsx.
See docs/OPTION_BUYING_WATCH.md for rules and verified field/Greek references.
## Options buying watch DEPLOYED - 2026-09-25

User explicitly authorized deployment. Shipped five previously tested files:
backend option_watch.py, dashboard.py, telegram_format.py; frontend OptionWatch.jsx
and MarketAssessment.jsx. Production build assets match tested local output:
index-C_ct7tB5.js / index-Dlt1GA1J.css. No source changes since tested work other
than the already-tested matching quality-tone condition. No additional unrelated
work shipped. Environment/token, permissions/ownership, persistent mounts and
unrelated source hashes verified preserved.

Rollback: index-desk:before-option-watch-20260925.
Source backup: /opt/index-desk-source-before-option-watch-20260925.tar.gz.
Guard: /opt/index-desk-option-watch-guard-20260925.json.
Postflight 04:22:39 UTC / 09:52:39 IST: container healthy, private page/health/assets
HTTP 200. All three dashboards usable=true, market_view READY, option_watch WAIT,
and four setup entries with retest fields each. Actual market-hours monitor checks
were observed on all three indices, with no monitor/checkpoint/delivery errors.
No claim of delivered options alerts: no Telegram test sent or specific qualifying
new event delivery observed. WAIT is a valid outcome, not a fabricated buy signal.

Cloud remains sole renewal owner; token unchanged, current failure null, pending
false, history empty, last_renewed_at null. Automatic renewal still UNVERIFIED;
next due 26 Sep 06:12:27 IST, expiry 08:12:27 IST. No live orders. Previous local-only
status for this feature is superseded by this deployment record. Synthetic tests
remain mechanics evidence only, not option-buying performance validation.
## Token reviewed and deployed - 2026-09-29

User authorized access-token update, review and deployment. Compared all local
backend Python, frontend source and production build/compose manifests against
cloud hashes: no differences. No code rebuild or source release was required.
Validated local .env token with Dhan profile HTTP 200 locally and from cloud;
replaced ONLY DHAN_ACCESS_TOKEN and recreated app using existing image. Other
environment settings, permissions/ownership, image and persistent mounts preserved.
No credentials printed, local renewal, Telegram test or live orders.

Natural renewal history now confirms repeated HTTP 400 / DH-906 on 26 Sep,
with last_renewed_at null and old token expired. Manual update clears current
failure but does not repair or demonstrate successful automatic renewal.
Durable historical failure records preserved. Cloud remains sole renewal owner.
New expiry: 30 Sep 2026 08:48:39 IST; renewal due 06:48:39 IST that day.

Postflight 29 Sep 03:21:58 UTC / 08:51:58 IST: container healthy; private HTTPS
page, health and deployed JS/CSS HTTP 200. All three dashboards respond and
correctly withhold premarket guidance (UNAVAILABLE/WAIT). Monitoring/Telegram
enabled, no reported checkpoint/delivery errors; market-hours behavior not tested.
No pending token persistence or current auth failure. Existing assets unchanged:
index-C_ct7tB5.js / index-Dlt1GA1J.css. No application source changed; verification
used broker profile checks, source comparison and live deployment smoke checks.
Prior environment digest guards predate this authorized token update; do not use
them as the current environment baseline. Existing dirty work preserved.

## Token reviewed and deployed - 2026-09-30

User authorized token update, review and deployment. Inspected dirty tree and
compared local backend Python, frontend source and production manifests against
cloud: no source differences. Validated local .env token via Dhan profile HTTP
200 locally and from cloud, replaced ONLY DHAN_ACCESS_TOKEN, and recreated the
existing image. Other environment settings, permissions/ownership, image and
persistent mounts preserved. No source rebuild, local renewal, Telegram test,
live order or credential output. Existing dirty work preserved.

New natural renewal evidence: 30 Sep 01:18:52 UTC attempt recorded missing_token,
then repeated HTTP 400 / DH-906. This does not establish why the response lacked
a usable token or prove a successful rotation. Historical audit preserved;
last_renewed_at remains null. Automatic renewal remains unresolved.
New token expires 1 Oct 2026 07:30:31 IST; renewal due 05:30:31 IST that day.

Postflight 30 Sep 02:01:49 UTC / 07:31:49 IST: container running/healthy; private
HTTPS page, health and deployed assets HTTP 200. All three dashboards respond
with premarket UNAVAILABLE/WAIT and no live setups. Monitor/Telegram enabled;
no current auth, checkpoint, delivery or audit error; persistence_pending false.
Cloud remains sole renewal owner. Market-hours freshness/delivery not tested.
Assets unchanged: index-C_ct7tB5.js / index-Dlt1GA1J.css. Verification consisted
of live broker validation, source hash comparison and deployment smoke checks;
application tests not rerun because application source was unchanged.
Prior environment digest guards predate this authorized token update.

## Factual intraday option observations - LOCAL ONLY, 2026-09-30

User requested only reliable observations of what changed, excluding inferred
long/short buildup, covering or unwinding labels. Added measured same-contract
OI absolute/percentage, premium per-unit and IV percentage-point changes to
existing option-watch context, current/recorded assessment UI and Telegram
formatting. No new event category, directional score or alert threshold change.

Uses current chain receipt and prior stored snapshot at or before five minutes
ago with maximum 60-second extra tolerance; actual start/end and elapsed seconds
shown. Requires fresh current receipt, usable non-mock inputs, same session,
expiry, strike, side and nonempty matching security ID. Missing/invalid values
stay unknown; zero OI is retained and zero baseline has no percentage. Missing
baseline/storage failure suppresses the optional observation without breaking
existing alerts. OI/trade source update times remain unverified; observations
are broker snapshot differences, not proof of participant intent or fresh trades.
No extra broker requests. Existing previous-day OI context remains distinct.

Validation: 152 backend tests pass; focused five observation tests rerun after
expiry validation and worst-case Telegram length checks, all pass. 52 SSR cases
and production build pass. Existing >500kB main-chunk advisory remains. Built
into temporary folder, preserving frontend/dist. No browser visual QA or live
market-hours observation performed; tests validate mechanics only.
NOT deployed; production/token/volumes unchanged and no Telegram test sent.
Source allowlist for later deployment: backend services/option_observations.py,
history_store.py, dashboard.py, telegram_format.py; frontend/src/OptionWatch.jsx.
New backend test_option_observations.py and frontend render-check cases included
locally; unrelated dirty work preserved.

## Factual option observations DEPLOYED - 2026-09-30

User explicitly authorized deployment. Shipped exactly the five source files
listed above; cloud production build passed and assets match tested local build:
index-Dx-Tlddy.js / index-Dlt1GA1J.css. Existing token/environment digest,
permissions/ownership, persistent mounts and unrelated source hashes preserved.
Rollback image: index-desk:before-observations-20260930.
Source backup: /opt/index-desk-source-before-observations-20260930.tar.gz.
Preservation guard: /opt/index-desk-observations-guard-20260930.json.

Postflight 30 Sep 02:37 UTC / 08:07 IST: container healthy; private HTTPS page,
health and both assets HTTP 200. All three dashboards include observations;
premarket UNAVAILABLE correctly withholds comparisons. Monitor/Telegram enabled,
no current auth/checkpoint/delivery error; cloud sole renewal owner, pending false.
Automatic renewal remains unresolved; prior failure audit preserved. No Telegram
test, forced token rotation or live order. Actual market-hours observations and
alert delivery remain unobserved. Previous local-only status is superseded.

## Token deployment blocked by validation - 2026-10-01

User reported updated local token and requested review/deploy. Source hash review
found no local/cloud application differences. Cloud prior token expired; renewal
history records repeated HTTP 400 / DH-906 today, last_renewed_at null, sole owner
true, persistence_pending false. Local .env token profile validation returned
HTTP 401, so deployment helper stopped BEFORE any production write. Local token
has no outer whitespace; unverified JWT expiry metadata is 1 Oct 02:00:31 UTC /
07:30:31 IST, already expired. No credentials printed. Cloud environment, image,
source and volumes unchanged. Need user to save a fresh valid token to local .env
before validation and deployment can proceed. Automatic renewal still unresolved.

## Token retry succeeded and DEPLOYED - 2026-10-01

User saved replacement and requested recheck, continuing authorized deployment.
Dhan profile returned HTTP 200 locally and from cloud. Replaced only cloud
DHAN_ACCESS_TOKEN and recreated existing image; other environment lines,
permissions/ownership, image and persistent mounts preserved. No source rebuild,
local renewal, credential output, Telegram test or orders. Prior blocked status
superseded. New expiry 2 Oct 07:57:01 IST; renewal due 05:57:01 IST.
Postflight 1 Oct 02:41:45 UTC / 08:11:45 IST: container healthy; private page,
health and existing JS/CSS HTTP 200; all three dashboards respond and correctly
withhold premarket analysis/observations. Cloud sole renewal owner; current
failure null, pending false, last_renewed_at null. Automatic renewal unresolved;
manual update does not prove repair. Historical audit retained. No market-hours
data/delivery verification. Old environment digest guards predate this token
update. Existing application source and unrelated dirty work unchanged.

## Alert direction/wording review - LOCAL ONLY, 2026-10-01

User reported bearish Telegram alerts followed by bullish moves and requested
review. Read-only inspection of latest 24 stored notifications confirmed delivered
30 Sep 14:55 IST NIFTY/SENSEX INDICATOR UP events carrying broader DOWN / WAIT /
RETEST context. Existing formatter replaced the event heading with broader BEARISH.
SENSEX stored reference prices: 72393.56 at 14:45, 72527.56 at 14:55 (+134 points).
These sparse observations show a rebound while broader context remained down;
not a full bar replay or signal accuracy/performance evaluation. Asked for user's
specific index/time; no answer received during review.

Fixed locally: Telegram leads with observed event and WAIT/conflict or setup
invalidation, instead of an opposing broader direction. Unsupported phases lead
with OBSERVATION / phase; supported context labelled ALIGNED TREND OBSERVED.
Explicit closed-bar/non-forecast wording and immediate conflict explanation.
market_view exposes closed-1m direction/time and conflict with broader direction;
adds caution and WAIT quality label when opposed. Also corrected misleading
EARLY WATCH quality label for phase WAIT. Score weights, confirmation rules,
existing alert subscriptions/cooldowns and OI observations unchanged.

156 backend tests PASS, including both conflict directions, WAIT/invalidation
headlines, unchanged score under 1m conflict and worst-case Telegram length with
OI observations. No frontend source change, production write, token operation,
Telegram test or deployment. Live production retains prior wording until deployed.
Files for release: backend/app/services/market_view.py and telegram_format.py.
New regression file: backend/tests/test_alert_clarity.py. Unrelated dirty work
preserved. Exact reported incident and future-return accuracy remain unverified;
this repairs interpretation/communication, not predictive performance.

## Refreshed token and alert clarity DEPLOYED - 2026-10-02

User authorized refreshed-token deployment and pending alert clarity release.
Dhan profile validation HTTP 200 locally and from cloud; replaced only token,
recreated existing app, preserving settings/image/volumes. New expiry 3 Oct
08:03:52 IST, renewal due 06:03:52 IST. Automatic renewal remains unresolved.
Source review found exactly the two pending market_view.py/telegram_format.py
changes. 156 backend tests PASS. Deployed those two files; production build passed,
existing frontend assets match index-Dx-Tlddy.js / index-Dlt1GA1J.css. Refreshed
environment digest, permissions/ownership, volumes and unrelated source preserved.
Rollback image index-desk:before-alert-clarity-20261002; source backup and guard
/opt/index-desk-source-before-alert-clarity-20261002.tar.gz and
/opt/index-desk-alert-clarity-guard-20261002.json.

Postflight 02:37:23 UTC / 08:07:23 IST: healthy container; private HTTPS page,
health and assets HTTP 200. BUT all three dashboard endpoints return HTTP 502,
with sanitized broker error indicating upstream HTTP 401. Same failure observed
before release finished, after token update, and after deployment. Profile success
therefore does not establish working market-data authorization. Cause unresolved;
no claim of full dashboard readiness. Current auth renewal failure null, pending
false, cloud sole owner; monitor no checks before schedule. No Telegram test or
live orders. Alert wording live in deployed source; actual delivery unverified.
Next: diagnose Dhan market-data access/rejection without exposing credentials.

## Researched pattern watches and Telegram presentation - LOCAL ONLY, 2026-10-02

User requested researched individual/combined indicator observations, named chart
markers, distinct alert UI and clearer existing Telegram messages. Reviewed John
Bollinger's rules and Fidelity RSI/MACD/ADX education. No source establishes that
RSI<24 + below-lower-band predicts reversal most of the time. Implemented as
experimental observations, not buy/sell or profitability claims. Research, exact
rules and limits: docs/PATTERN_WATCHES.md.

New pattern_watch.py uses existing Wilder RSI/technical series on closed 5m/15m
bars: RSI<24/lower-band and symmetric >76/upper-band stretches; later inside-band
recovery with RSI >30/<70 and prior high/low break within 3 bars; individual RSI
30/70 recovery; new MACD cross with agreeing DI and ADX>=25. Patterns are separate
PATTERN WATCH events with purple cards/square named markers, stage, evidence,
next check and invalidation/limit. History and alerts share backend computation;
historical markers never replay into notifications. Gap/session reset, warmup,
freshness, baseline and existing persistent cooldown/dedup retained. No score
changes. Three-bar window and 24/76 thresholds experimental, not optimized.

Telegram pattern layout is distinct; normal messages shortened/reordered around
actual event, timeframe, context, caution, invalidation and next check. Existing
factual OI/premium/IV observations retained. No new provider requests or feeds.

Validation: 164 backend tests PASS; 4 chart helper tests, 55 SSR cases and production
build PASS. Headless Chrome desktop 1366 and mobile 390/320 PASS named chart
selection, distinct recorded alert/filter, stale suppression and no overflow or
runtime errors. Mobile chart/alert screenshots inspected. Browser/test inputs
synthetic; no live market-hours pattern or delivered Telegram verification.
Build index-B-bma3lA.js / index-BSV21hMR.css in TEMP; tracked dist preserved.
Existing ~518kB main chunk advisory remains.

NOT DEPLOYED. No production/token/volume changes, Telegram tests or orders.
Existing cloud release alert-clarity remains; prior broker market-data 401 cause
unresolved, holiday alone does not prove its cause. Local deployment source list:
backend services/pattern_watch.py, indicator_signals.py, notifications.py,
telegram_format.py; frontend src/chartEvents.mjs, Research.jsx,
ChartEventDetails.jsx, IndicatorSignals.jsx, Notifications.jsx, presentation.mjs,
styles.css. Tests/docs also updated locally. Unrelated dirty work preserved.

### Candlestick observations and timeframe policy - LOCAL ONLY, 2026-10-02

Follow-up request: research meaningful intervals, named candle patterns, forming
candle context and clearer reliable alerts. Multiple primary educational sources
reviewed: CME, Zerodha, Schwab, John Bollinger and Fidelity. Sources describe
patterns but do not validate exact intraday win rates or a universally best
interval. Full sources/rules/limits: docs/CANDLE_PATTERNS.md.

Implemented candle_patterns.py: hammer/shooting star with prior local trend;
bullish/bearish engulfing; neutral doji chart context. Closed formation and later
range-break events retain original levels/timestamps. Follow-through within two
adjacent same-session candles; gap/expiry/opposite closing breach resets pending.
No score/order changes. PATTERN WATCH now alerts on 15m only; CANDLE WATCH only
15m FOLLOW_THROUGH. 5m forms remain chart context; existing other alerts preserved.

Added separate developing_candles schema/dashboard field: partial 5m/15m OHLC
from contiguous completed 1m bars, usable non-mock inputs, session and 90s age
guards. Not tick-live. Never feeds closed indicators or Telegram. Amber chart
preview with completion/source/close times; browser also hides stale/expired.
Cyan named candle markers/cards, distinct Telegram header, original pattern close,
later range break, context/next/invalidation. Indicator cards default15m with5/15
selector. Doji and formation-only observations remain chart context.

Validation: 172 backend tests PASS; 5 chart helper tests and55 SSR cases PASS;
production build PASS. Candle browser QA at1366/390/320 PASS, named event selection,
partial preview, alert category/filter, stale suppression, no overflow/runtime
errors. Existing pattern browser QA at same widths PASS. Mobile screenshots
inspected (synthetic fixtures, not live market evidence). Build in TEMP:
index-BljV8Lj6.js / index-CMXyeYt4.css. Existing >500kB chunk advisory remains.
No actual Telegram send or live-market performance test. Tests validate mechanics,
not predictive reliability. No deployment, token or production volume changes.

New source: backend/app/services/candle_patterns.py. Modified additional sources:
backend/app/models/schemas.py, services/dashboard.py, indicator_signals.py,
notifications.py, telegram_format.py; frontend/src/Research.jsx,
CandleInspector.jsx, chartEvents.mjs, ChartEventDetails.jsx, IndicatorSignals.jsx,
Notifications.jsx, presentation.mjs, styles.css. Tests/docs updated. Preserve all
unrelated dirty work and tracked dist; latest production state remains prior
alert-clarity deployment. Backend tests require cwd backend (or PYTHONPATH).


## Pattern/candle release reviewed and DEPLOYED - 2026-10-02

User explicitly requested review/development/deployment, then a plan for historical
Telegram-versus-market retrospective before acting on findings. Reviewed 15 release
files against live source; fixed a 5m MACD regression: a chart-only MACD+ADX pattern
must not suppress the ordinary 5m MACD alert. Duplicate suppression now only15m.
Added regression test. 173 backend tests PASS;5 chart helper tests,55 SSR cases and
production build PASS. Prior desktop/mobile browser validation still applies to
unchanged frontend source. Build assets index-BljV8Lj6.js / index-CMXyeYt4.css.
Existing >500kB chunk advisory remains; no generated dist committed/reset.

Deployed only listed source files using guarded release archive. Cloud build PASS;
asset names match local tested build, all15 deployed source SHA256 values match.
Rollback image index-desk:before-candles-20261002, source backup
/opt/index-desk-source-before-candles-20261002.tar.gz, preservation guard
/opt/index-desk-candles-guard-20261002.json. Environment digest/permissions/ownership,
persistent volume identities and unrelated source verified unchanged. Cloud remains
sole token renewal owner; no token write, volume replacement or Telegram test send.

Postflight 03:09:11 UTC /08:39:11 IST: container healthy; private HTTPS root, health,
JS andCSS all200. HOWEVER all three dashboards still502 with upstream Dhan401,
also present before deployment. Application deployment succeeded; fresh data/live
analysis NOT verified or available. Token expiry3Oct08:03:52IST, due06:03:52IST;
renewal owner true/persistence_pending false/failure null at check, which does not
prove market-data authorization. Broker issue remains unresolved.

Retrospective is PLANNED, not scored. docs/ALERT_RETROSPECTIVE_PLAN.md defines
coverage, event intent versus context, fixed5/15/30/60m outcomes, no lookahead,
session/gap censoring, grouped episodes, baselines, uncertainty and holdout before
rule changes. No accuracy/win rate claimed; no automatic alert tuning performed.
Inspected full cloud database and preserved consistent600-mode SQLite snapshot:
/opt/index-desk-retrospective-notifications-20261002.sqlite3.
1363 records markedtelegram_sent;1356 market records withcontext/reference prices,
7authentication/system. Sep25-Oct2 retained coverage,320 setup journal rows.
Exact delivery timestamps and exact rendered historical Telegram text not stored.
Notification retention7days, API list50; use preserved DB rather than UI sample.
History has onlychain_snapshots:3008 perindex Sep18-Oct1, not complete indexOHLC.
Get verified historical candles before full excursions/barrier outcomes; sampled
spot snapshots can support separately labelled coarse analysis only. New pattern/
candle alerts have no historical delivered sample; replay is separate. Next task
should execute the documented retrospective and propose changes for review, not
silently tune rules. Credentials/private environment never printed.


## Durable alert audit/reporting DEPLOYED; retrospective completed to feasible scope ? 2026-10-02

User requested continued retrospective plus future exact delivery/context recording
and daily/weekly review. Implemented and deployed six runtime files:
backend/app/services/alert_audit.py, alert_performance.py, notifications.py,
backend/app/api/routes.py, frontend/src/AlertPerformance.jsx, Notifications.jsx.
No signal thresholds/confidence rules or alert families changed in this release.

Additive SQLite tables in existing notification volume: alert_archive (accepted
and cooldown-suppressed candidates, retained without automatic pruning),
alert_rule_versions (source hash manifest), alert_deliveries (exact outgoing
payload without chat ID/token/URL; attempt start, API ack, accepted/rejected/unknown,
Telegram server date/message ID), alert_candles (immutable first-observed valid
closed1m OHLC), alert_monitor_minutes (last minute usability/fetch-failure status).
Startup migrates retained legacy notifications with unknown version/timing, never
fabricated message text or timestamps. Original 7-day/latest50 feed unchanged.
Before-send audit failure withholds send; timeouts/crash attempts remain uncertain;
no automatic retry. Daily/weekly reports are on-demand UI/API, no new report sends.
Full semantics/retention/limitations: docs/ALERT_AUDIT.md.

Alerts > Open performance review: day/week grouping,1/7/31-day windows, ending IST
date; fixed5/15/30/60m forward index diagnostics with complete-session candle
coverage, primary15m, first minute open at/after API ack. Missing/legacy timing,
pending and session-censored outcomes separate/null. Reliability explicitly
Not established; no profit/win-probability claim. Overlap/baseline/holdout limits
shown. New archival candle data starts with fresh usable monitoring; no synthetic
history inserted into production exact-timing metrics.

Validation:187 backend tests PASS (includes offline retrospective tests added
after deployment; deployed runtime unchanged),57 SSR cases PASS,production build
PASS. Browser desktop1366/mobile390/320 PASS daily/weekly selector, unknown-not-zero
outcomes,no overflow/runtime errors; mobile screenshot inspected. Real Telegram
send not tested (no unsolicited test message); delivery success/failure/unknown
and pre-send persistence tested using mock transport.

Release guard/backup: /opt/index-desk-alert-audit-guard-20261002.json,
/opt/index-desk-source-before-alert-audit-20261002.tar.gz; rollback image
index-desk:before-alert-audit-20261002. Production build matched local assets
index-BnacvP4z.js / index-CMXyeYt4.css,all six source hashes match reviewed files.
Environment digest/permissions/ownership,volumes,unrelated source preserved.
Existing >500kB bundle advisory remains. No token write or renewal ownership change.

Postflight03:27:52UTC /08:57:52IST: healthy container; HTTPS root/health/assets200.
IMPORTANT update to earlier401 finding: all three dashboard endpoints NOW RETURN
snapshots, usable=false/view UNAVAILABLE, option observations UNAVAILABLE, setups0.
Do not describe current state as persistent502; neither assume full live readiness
nor claim underlying broker issue definitively fixed. Historical charts/intraday
read-only probes using existing cloud credential succeeded:2999 valid1m bars per
index,Sep22-Oct1. No renewal started by probe. Latest token owner true/pendingfalse,
expiry3Oct08:03:52IST,renewal due06:03:52IST. Auth settings untouched.

Post-deploy daily/week performance endpoints verified200 over31-day window:
1363 archived/sent legacy records,0exact acknowledgements,101daily/53weekly groups,
null measured rates as expected. Archive1363,ruleversions1,deliveries0,candles0,
monitor-minutes0 (before monitoring hours at check),audit_error null. Seven-day
window correctly excludesSep25; use31days to check fullmigration. Source hashes
verified; no test records inserted into production.

Retrospective: first sampled-spot pilot completed, then stronger historicalOHLC
follow-up when chart endpoint unexpectedly worked. PRIMARY report:
docs/ALERT_RETROSPECTIVE_OHLC_20261002.md. Earlier sampled report preserved separately
in ALERT_RETROSPECTIVE_20261002.md (different clocks/endpoints =>differentresults).
Scripts backend/scripts/retrospective_sampled.py and retrospective_ohlc.py;
private raw exports/JSON/CSV under.verification,not committed.187 tests include
future-leakage baseline prevention,clock/gap/censoring and duplicate-candle checks.
No exact old Telegram text/delivery time is invented; historical experiment uses
explicit creation-time proxy and retrospectively retrieved brokerOHLC.

1356market events over FOUR represented sessions Sep25,29,30,Oct1.888explicit
directional events;15m863measured/25session-censored;468unclassified/contextual.
FullOHLC15m directional-positive57.8%,median+0.0163%;same-times past5min momentum
baseline57.0%.Nonoverlapping-per-symbol218observations57.3% versus58.3%baseline.
5m43.8%,30m55.0%,60m50.3%.Four correlatedsessions are insufficient for reliability.
Broader MARKET VIEW context-only diagnostic336measured43.5% aligned15m,not entry
accuracy. Old confidence labels not calibrated;only14 STRONG-context directional
records. Many overlapping messages:772symbol/timestampgroups,285multi-alertgroups,
up to10same-time messages. Proposed consolidation/clearcontext and further setup
path/regime/holdout studies;no automaticrule changes. Baseline uses closes already
complete BEFOREcreation,referenceuses nextfullminuteopen;no trade/optionP&Lclaim.

Remaining research: original setup invalidation/target path evaluation,matched
non-alert times/regimes,independent holdout and prospective confidence calibration.
Historical retrieval has provider-revision caveat;legacy delivery unknown. New
pattern/candle rules absent from retaineddelivered sample;evaluate forward,not
combined with old results. User said act afterretrospective; recommendations are
reviewable proposals only. Updated plan records this progress.


## Moneycontrol/CNBC publisher news DEPLOYED ? 2026-10-02

User requested Moneycontrol and CNBC Awaaz real-time news. Verified official
Moneycontrol Hindi RSS directory https://hindi.moneycontrol.com/rss and its
markets/economy XML feeds. Current XML works. Legacy English Moneycontrol
/rss/latestnews.xml and /rss/marketreports.xml both returned April2024 items;
not integrated. CNBC TV18 English market RSS works at
https://www.cnbctv18.com/commonfeeds/v1/cne/rss/market.xml. This is NOT CNBC Awaaz.
Awaaz Hindi home was reachable but had no discovered RSS links; /rss/404. No
verified public real-time Awaaz text feed/API established. Official live-TV page
https://hindi.moneycontrol.com/tv/ added as external shortcut in Calendar/research.
No transcription, video scraping or broadcast rebroadcast implemented.

Three-file release: backend/app/services/news.py; frontend/src/MarketPulse.jsx,
IntelligenceSources.jsx. Added Moneycontrol Hindi Markets/Economy and explicitly
labelled CNBC TV18 Markets(English). New hosts allowlisted exactly; India scope;
Hindi/Devanagari headlines not direction-scored by English regex rules. RSS only
headlines/links/timestamps, no imported full articles. Existing120s polling/cache
while view active,72h dated-item limit,dedup,stale fallback and display cap kept.
Feed health now shows recent-item count/newest publication separate from fetch
success. UI distinguishes publisher delays from guaranteed real-time news.
No new Telegram sends or news-driven trading signal changes.

189 backend tests PASS,57SSR cases PASS,production build PASS. Actual reader and
production API verified:MC Hindi Markets30recent,Economy1recent,CNBC English100
parsed (reader caps first100 of200feeditems);35items fromnew sources in combined
capped display. Latest publications at verification:MCMarkets2Oct08:33:22IST,
MCEconomy1Oct13:10:14IST,CNBC1Oct23:36:10IST; fetched2Oct09:23:42IST. This explicitly
does not demonstrate instantaneous publisher updates. Local/public/cloud fetches
all tested. No new browser screenshot session; existing layout unchanged andSSR
validated. HTTPS root/health/assets200,containerhealthy,all3sourcehashesmatch.
Assets index-BoToxSeL.js / index-CMXyeYt4.css. >500kB advisory remains.

Rollback image index-desk:before-publisher-news-20261002; guard
/opt/index-desk-publisher-news-guard-20261002.json; sourcebackup
/opt/index-desk-source-before-publisher-news-20261002.tar.gz. Environment/token,
permissions,volumeidentities,unrelatedsource preserved. No broker/token changes.


## Separate Telegram news bot DEPLOYED - 2026-10-02

User authorized an independent news bot with sentiment/possible market effect.
New token and unique private destination were provided through local .env and
verified with Telegram getMe/getChat without printing credentials. Production
received ONLY NEWS_TELEGRAM_ENABLED=true, NEWS_TELEGRAM_BOT_TOKEN and
NEWS_TELEGRAM_CHAT_ID. Local enable remains default false to avoid duplicate
workers. Existing cloud credentials (including Dhan/market bot), permissions,
volumes and unrelated source hashes preserved. No local .env was uploaded.

Six-file runtime release: core/config.py, main.py, api/routes.py, services/news.py,
new services/news_notifications.py, frontend/src/MarketPulse.jsx.
NewsMonitor runs independently of market hours/dashboard. Default DB under the
existing persistent data volume: news_notifications.sqlite3. Stores original
news/context, first_seen/publication, persistent per-source baselines, duplicate
suppression, request text, attempt/ack times and allowlisted Telegram metadata.
No tokens/chat IDs in audit; no auto-pruning. Separate bot ID enforced, including
rotated tokens sharing the same bot ID. Status GET /api/v1/news-notifications;
Pulse displays worker/counts/recent delivery history.

First successful fetch per source is baseline, not delivered. Later fresh unseen
headlines age <=60min eligible. Stale/future suppressed; identical title and URL
persistently deduplicated. Poll120s plus bounded send time (50items/cycle,1.1s
spacing); excess queues expire at60min. All parsed items beyond UI cap considered,
but existing100items/source reader cap remains. Not every publisher article is
guaranteed delivered. No retry on rejected/uncertain sends; crash attempt_started
means unknown outcome. Different headlines about same event may repeat.

Every message includes source/link/pubtimeIST, topics/known stock mentions,
headline sentiment, possible effect and timing/stock-direction uncertainty.
Only existing narrow English crude rules assign bull/bear context. Hindi and
other unsupported direction remain mixed/unclear, no invented stock forecasts.
No LLM integration or new trade signals. See docs/NEWS_TELEGRAM.md for limits.
Market-performance retrospective does not yet evaluate news or stock prices.

194 backend tests PASS;57SSR cases PASS;Vitebuild PASS. Encoding correction then
5focused news tests +finalbuild PASS. No new browser screenshot validation.
Final assets index-DDS6yl7H.js / index-CMXyeYt4.css; existing bundle-size warning.
Postflight 2026-10-02 04:14UTC: healthy container, HTTPS root/health/assets200,
worker enabled/configured/running, checked_at04:14:02UTC, error null,317baseline,
0actual send acknowledgements yet. Do NOT claim end-to-end live message delivery
verified: waiting for next eligible new headline. No synthetic news/test message
was sent. Dhan renewal_owner true,persistence_pending false.

Rollback image index-desk:before-news-telegram-20261002; source backup
/opt/index-desk-source-before-news-telegram-20261002.tar.gz; guard
/opt/index-desk-news-telegram-guard-20261002.json. Guard baseline includes the
intentional three news env additions, whose unrelated-line preservation was
separately asserted before release. .verification contains selective release,
configuration (no embedded secrets), review and verification scripts. Docs/tests
remain local; runtime source hashes verified on server.


## Dhan token-only deployment - 2026-10-05

User updated local credential and requested review/deploy. Previous cloud token
expired Oct3; renewal owner true but prior renewal failure_kind http_error. New
token validated via Dhan profile HTTP200 locally and on cloud; client identity
matched existing cloud configuration. Replaced ONLY DHAN_ACCESS_TOKEN and
recreated existing image without rebuild. Image, volumes, environment metadata
and all unrelated settings preserved; persistent token store untouched.
New expiry Oct6 08:49:26IST; scheduled renewal Oct6 06:49:26IST. Renewal enabled,
owner true,persistence_pending false,error null after restart.
Postflight Oct5 ~08:57IST: container healthy,HTTPS200,all three Dhan dashboard
endpoints return snapshots. Analysis currently unusable: requires20closed1m
candles from current session (pre-market check), not an authentication failure.
Market monitor enabled,Telegram enabled,no delivery/errors. News worker running,
no error;323APIaccepted deliveries,317baseline,2duplicate,8expired records.
No source deployment or synthetic messages; no new tests required for credential
only change. Script .verification/apply_token_20261005.py contains no credentials.


## Dhan token-only deployment - 2026-10-06

User requested updated local token review/deployment. Reused reviewed
.verification/apply_token_20261005.py: profile HTTP200 locally and server-side,
client identity match, no pending cloud token persistence before replacement.
Only DHAN_ACCESS_TOKEN changed; existing image, volumes, permissions and other
environment entries preserved. App recreated without source build. Renewal
enabled/owner true,error null,persistence_pending false. New expiry Oct7
08:54:54IST; renewal due Oct7 06:54:54IST.
Postflight: healthy container,HTTPS200,all3dashboard endpoints returned; analysis
not yet usable because each requires20closed1m session candles. Both Telegram
workers active without reported errors. News audit580accepted,317baseline,
6duplicate,59expired. No synthetic messages or source deployment.

## Quieter planning alerts - 2026-10-06 (LOCAL, not deployed)

User reports excessive, conflicting Telegram observations and dense presentation.
Market pushes now allow confirmed setups with finite numeric trigger/invalidation
only; indicators, 1m market-view changes, patterns and volatility remain dashboard
observations and audit records. System/auth alerts retained; news bot unchanged.
Persistent 30-minute per-index new-setup cooldown uses accepted/uncertain attempts
across setup keys/directions and restarts. Same-session cancellation of a previously
pushed setup bypasses push and feed cooldown; unpushed setup cancellations suppressed.
No delayed queue/replay. Setup detection thresholds and freshness gates unchanged.
Compact Telegram setup card: reference, trigger, invalidation, next reference,
watch/cancel condition, one evidence/caution; conflicting context retains WAIT.
Greeks and option snapshot details remain in dashboard. Alerts page explains policy.
195 backend tests, 57 SSR checks and production build PASS. No real Telegram send,
cloud deployment, credentials or volume changes. Production still uses old rules.
Build output is in OS temp; existing tracked dist and unrelated dirty work preserved.
Changed runtime: notifications.py, telegram_format.py, frontend/src/Notifications.jsx.
Tests: test_push_policy.py, delivery fixtures in test_alert_audit.py/test_notifications.py.
This is notification consolidation, not validated improvement in trading outcomes.

## Quieter planning alerts DEPLOYED - 2026-10-06

User explicitly requested deployment. Reviewed live-source diff and deployed only
backend/app/services/notifications.py, backend/app/services/telegram_format.py and
frontend/src/Notifications.jsx. Cloud build passed; JS index-D6bTazQ-.js and CSS
index-CMXyeYt4.css match the locally tested build. Host source hashes and running
backend source hashes verified. Container healthy; private HTTPS root, health and
both assets HTTP200. Market monitor/Telegram enabled; audit_error, delivery_error
and checkpoint_error null at postflight. Cloud auto-renew enabled/owner true and
persistence_pending false. Environment digest, permissions/ownership, persistent
volume identities and all unrelated guarded sources verified unchanged.
Rollback image index-desk:before-planning-alerts-20261006; source backup
/opt/index-desk-source-before-planning-alerts-20261006.tar.gz; preservation guard
/opt/index-desk-planning-alerts-guard-20261006.json. Local release scripts and exact
three-file archive under .verification. No synthetic Telegram message sent; next
eligible automatic setup delivery and market-hours behavior remain to be observed.
Earlier 195 backend tests, 57 SSR checks and production build cover this release.
News bot source/settings unchanged. No credential writes or history replacement.

## Authorized Telegram simulation preview - 2026-10-06

User explicitly requested simulated real-time alert test data. Sent two messages
through the existing cloud market bot using the deployed telegram_payload formatter:
SENSEX simulated bullish setup, then invalidation. Both labelled SIMULATION TEST
ONLY / SAMPLE DATA NOT A LIVE SIGNAL; invented levels and simulated candle time
explicitly identified. Telegram API accepted both (message IDs 2524 and 2525).
User receipt/visual confirmation not yet obtained. Direct preview sends do not
insert fake market events into production audit/performance or consume live setup
cooldowns. Safe acknowledgement record and credential-free scripts under
.verification/planning-alert-simulation-result.txt and planning_alert_simulation.py.
No source, environment, credentials, renewal or production history changes.

## News market-relevance filter DEPLOYED - 2026-10-06

User requested news alerts only for events that can influence markets. Added a
conservative English/Hindi headline gate in news_notifications.py; requires concrete
supported policy/data/energy/geopolitical/major-company catalysts. Tips, explainers,
personal finance, forecasts and unsupported stories filtered; dashboard unchanged.
Adds Why it matters to message; records relevance reason/version news-impact-v2 and
filtered_low_impact disposition. Existing queued items rechecked before network send.
No price-direction guarantee; keyword coverage limited, false positives/negatives
possible and differently worded stories can repeat. See docs/NEWS_TELEGRAM.md.
197 backend tests PASS, including bilingual examples and old-queue suppression.
One-file reviewed release; cloud build PASS, unchanged frontend assets verified.
Host and running source hashes match. Container healthy, private HTTPS root/health/
assets200. News worker enabled/configured/running/error null, new policy API verified.
Postflight counts735accepted/317baseline/7duplicate/105expired are cumulative, not
proof of new-policy delivery. No synthetic news send or observed fresh filtered row.
Market monitor errors null; cloud auto-renew enabled/owner true, pendingfalse.
Environment digest/metadata, volume identities and unrelated sources preserved.
Rollback image index-desk:before-news-impact-20261006; guard
/opt/index-desk-news-impact-guard-20261006.json; source backup
/opt/index-desk-source-before-news-impact-20261006.tar.gz. Scripts under.verification.

## Authorized single news simulation - 2026-10-06

User requested one simulation after news-filter deployment. Sent exactly one
clearly labelled TEST ONLY simulated Brent supply-disruption headline via the
existing news bot and deployed formatter/filter. No real event or publisher was
claimed; no source-link button; timestamp labelled test time. Telegram accepted
message738. User receipt not yet confirmed. No production news audit insertion,
source/configuration changes or automatic retries. Safe result under.verification/
news-alert-simulation-result.txt; credential-free scripts alongside it.

## NIFTY CE/PE research plan - 2026-10-06 (proposal only)

User requested internet research and a plan for NIFTY option-buying advice.
Read official NSE NIFTY contract rules, Dhan option-chain/instrument documentation,
and Zerodha Greek explanations; reviewed local option_watch and historical alert
study. Saved docs/NIFTY_CE_PE_RESEARCH_PLAN.md with sources, provisional intraday
CE/PE/WAIT rules, stable plan lifecycle, risk/contract screens and exact-option
cost-aware holdout/paper validation requirements. Source mechanics do not validate
strategy profitability. No live quote retrieval, CE/PE recommendation, runtime
changes, deployment or orders. Asked holding period and per-trade rupee loss budget;
answer pending at documentation time. Existing market/news bot settings preserved.
User subsequently replied "intraday or holding bot", interpreted as both intraday
and overnight holding. Added separate-mode requirements to the plan; risk budgets
and capital still pending. No actual trade or runtime changes.

## NIFTY personal planning first layer - 2026-10-06 (LOCAL, not deployed)

User confirmed INR100000 capital, INR3000 per-trade planned loss, INR5000 daily
loss limit and requested continuation. Added frontend NiftyPlan CE/PE WATCH or WAIT
card using existing fresh option screens, completed15m agreement and fresh confirmed
setup numeric levels. No new predictive engine/proven strategy. Overnight direction
remains WAIT without separate daily/hourly and event evaluation.
Added TradeBudget.jsx/tradeBudget.mjs in OptionRisk's NIFTY contract scenarios:
manual explicit daily losses, reserved risk, available capital and cost allowance;
intraday premium stop vs overnight full-premium risk. Whole-lot sizing requires
fresh valid matched contract metadata, quotes, ask quantity and remaining budget.
Blank inputs block; user verification required; contract/IST-day changes reset.
No account synchronization, automatic budget reservation or orders. Hypothetical
ceiling only; real stop losses can exceed estimates. Full details and confirmed
preferences appended to docs/NIFTY_CE_PE_RESEARCH_PLAN.md.
18 risk tests PASS,59 SSR cases and CE/PE/freshness assertions PASS,production build
PASS. Assets index-Dy2AuvHZ.js/index-CMXyeYt4.css in OS temp. Existing bundle advisory
remains. Interactive desktop/mobile browser QA not performed. Backend unchanged.
No deployment, Telegram behavior change, credential or volume operations. Remaining:
visual interaction QA, full persistent plan lifecycle and exact-option cost-aware
holdout/paper testing before claiming actionable reliability; overnight research.

## NIFTY/SENSEX planning review and deployment - 2026-10-06

User requested review/deployment and SENSEX support. Reviewed prior local layer;
fixed CE/PE watch quote-age gap: chain receipt must be <=15s in addition to existing
view/setup/15m freshness. Budget calculator rejects stale/invalid known exchange
source timestamps. Extended card and risk panel to SENSEX using symbol-specific
chain and matched lot metadata; no hardcoded lot size or expiry weekday. Shared
INR100000 capital /3000 per trade /5000 daily, explicitly across both indices.
Manual inputs are NOT account-linked or synchronized between panels; both must use
combined losses/reserved risk. Overnight guidance remains WAIT, calculator only.
19 risk tests PASS;61 SSR cases plus CE/PE/stale helper assertions PASS;build PASS.
Interactive desktop/mobile browser QA still not performed. No backend changes.

Reviewed cloud diff then deployed five frontend files: NiftyPlan.jsx,TradeBudget.jsx,
tradeBudget.mjs,Options.jsx,OptionRisk.jsx. Cloud build and exact served JS hash match
local tested release: index-Rc030imc.js /index-CMXyeYt4.css. All5sourcehashes verified.
Container healthy;privateHTTPSroot/health/assets200;market monitor and news worker
active/errornull. News cumulative filtered_low_impact8 now observed;735accepted.
Cloud renewal enabled/ownertrue,pendingfalse. Environment digest/metadata,volumes
and unrelated source preserved. No test message or credential changes.
Rollback image index-desk:before-index-budget-20261006;guard
/opt/index-desk-index-budget-guard-20261006.json;sourcebackup
/opt/index-desk-source-before-index-budget-20261006.tar.gz. Release scripts under
.verification. Source tests/docs remain local. No reliable trading-edge claim;
stateful plan lifecycle and exact-option cost-aware validation remain next work.

## NIFTY/SENSEX validation continued - 2026-10-06

Read-only live cloud archive audit:3758snapshots each NIFTY/SENSEX,3370each with
bid/ask fields and paired contract IDs,0source_at,0undecodable. Sep18-Oct6 range;
not complete-session proof. Latest receipts15:29IST Oct6. Safe aggregate JSON at
.verification/planning-archive-audit-20261006.json. No production DB writes.
Verified current Dhan chain/live-feed docs: no separately documented book timestamp
in reviewed chain/Full packet schemas; do not substitute receipt/last-trade time.
Strict fills remain unvalidated; sampled-price diagnostic is possible only with
explicit assumptions and no intraminute execution claims. Report and staged next
steps:docs/NIFTY_SENSEX_REPLAY_READINESS_20261006.md.
Improved local research/paper/archive_audit.py for same-leg positive quotes/quantity,
identity, integer lot size and IST session counts;42offline paper tests PASS.
New extended fields were NOT rerun over cloud archive; original aggregate counts
above came from presence-only audit. No strategy profit result or live recommendation.
No deployment, credential/renewal change, market send, source or volume changes.
Next:freeze sampled-price study costs/exit rules and prospectively record exact
plan/contract evidence. Overnight remains WAIT pending independent validation.

## Same-contract sampled option study completed - 2026-10-06

User asked to continue. Fixed protocol before first run in
SAMPLED_OPTION_PROTOCOL_20261006.md; implemented research/paper/sampled_options.py
and test_sampled_options.py;47paper tests PASS. Cloud reads only via docker exec,
no source/DB/environment changes. Results .verification/sampled-options-20261006.json;
report docs/SAMPLED_OPTION_RESULTS_20261006.md includes result hash and limitations.
40delivered confirmed setup events across6sessions,20each NIFTY/SENSEX. Primary15m:
30measured,9expiry-day exclusions,1session-censored. Ask-to-later-bid median/unit:
NIFTY -0.85,SENSEX +4.20,combined+1.525;combined -0.475 after arbitrary2/unit cost.
30min-spaced event sensitivity:20measured15m,median -4.50 before extra costs.
Not fills,trade win rates,net account P&L or proof of new planner performance.
Exact same expiry/strike/side/security ID,first later receipts<=90s,no fabricated
missing data; no dated lot metadata/source quote timestamp/intraminute path.
No strategy tuning or deployment. New planner and overnight still unvalidated.
Next:freeze complete setup/retest/exit rules and prospectively record immutable
plan decisions for separate future evaluation; no automatic buy advice justified.

## Prospective paper-plan journal DEPLOYED - 2026-10-06

User agreed to continue automatic journal/daily review implementation. Implemented
held-retest-observation-v1 for NIFTY/SENSEX: fresh confirmed5m breakout+held retest,
aligned15m/SUPPORTED option screen, original ATM contract/levels frozen, no expiry-day
starts, no starts>=14:45, one active observation/index. Persistent startup/recovery
baseline; no old-signal replay. Append same-contract bid/ask observations. End on
frozen-level closed5m invalidation,30min,15:15IST,quote loss or data/monitoring gap.
Original payload includes profile and source hashes. Additive paper_plans,samples,
baselines tables in notification DB. No Telegram messages or orders from this feature.
Risk profile recorded but NO lots/fills/costs/account state: budget limits NOT enforced
by journal; manual calculator remains separate. No simulated P&L/profitability claim.
Details:docs/PAPER_PLAN_JOURNAL.md. Existing offline report importer retained.
New GET/api/v1/paper-plans with date selector UI under More>Paper Trading.
206backend tests,63SSR cases,production build PASS. Fixed new background SQLite
shutdown race by draining pending paper thread work. Browser/mobile visual QA and
first real market-hours plan not verified. Backend/format tests do not establish edge.

Reviewed/deployed5files:services/paper_plans.py,notifications.py,api/routes.py,
frontend/PaperPlans.jsx,PaperTrading.jsx. Production build matches tested JS
index-ox7Vy0Bf.js/CSSindex-CMXyeYt4.css. All5host source hashes and served JS digest
verified. Container healthy;HTTPSroot/health/assets200. Journal enabled/versionv1,
items0,errornull after evening release. Market/news errorsnull;newsfiltered20.
Cloud renewal owner/enabledtrue,pendingfalse. Environment digest/metadata,volume
identities and unrelated source preserved. No seed data or real test alert sent.
Rollback image index-desk:before-paper-journal-20261006;sourcebackup
/opt/index-desk-source-before-paper-journal-20261006.tar.gz;guard
/opt/index-desk-paper-journal-guard-20261006.json. Scripts in.verification.
Next:observe fresh baseline/first held-retest plan and independent daily review;
validate forward outcomes separately; full risk-sized paper ledger still pending.

## Token deployment blocked by validation - 2026-10-07

User requested token refresh/deploy. Reviewed/reused token-only script; local Dhan
profile returnedHTTP401, so script stopped BEFORE cloud writes. No token update,
container recreation or source deployment occurred. Read-only cloud check:healthOK,
renewal enabled/ownertrue,last_renewed_atnull,persistence_pendingfalse,
failure_kindhttp_error;recorded expiryOct7 08:54:54IST. NIFTY/SENSEX dashboardHTTP502.
No claim of working renewal or fresh market data. Need user to place a freshly
valid Dhan token in local.env, then retry validation/deployment. Credentials and
raw broker responses never displayed. Safe cloud checker:
.verification/check_token_20261007.py. Existing production volumes/settings intact.

## Token-only recovery deployed - 2026-10-07

User manually replaced local.env token and requested deployment. Reviewed token-only
script succeeded:local Dhan profileHTTP200,server-side profile validation passed,
client identity matched. Replaced ONLY DHAN_ACCESS_TOKEN; existing image,volumes,
environment metadata and unrelated settings preserved; app recreated without build.
HealthOK;cloud renewal enabled/ownertrue,persistence_pendingfalse,error/failure null.
New expiry8Oct08:25:27IST;scheduled renewal8Oct06:25:27IST;last_renewed_atnull means
successful automatic renewal remains unverified. NIFTY/SENSEX dashboardHTTP200,
qualitydegraded/usablefalse/candle_atnull;sanitized issues indicate20closed session
candles required. Credential access recovered;fresh analysis not yet established.
No source deployment,synthetic alerts or local renewal owner. Safe checker
.verification/check_token_quality_20261007.py;credentials/rawresponses never printed.

## Token-only deployment - 2026-10-08

User manually changed local token and requested deployment. Default command runner
failed setup before execution; approved escalated runner succeeded. Existing reviewed
apply_token_20261005.py validated local profileHTTP200 and server-side profile;
replaced ONLY DHAN_ACCESS_TOKEN. Existing image,volume identities,environment
metadata and unrelated settings preserved; app recreated without build.
HealthOK,renewal enabled/ownertrue,pendingfalse,error/failure null,last_renewed_atnull.
Expiry9Oct08:33:40IST;renewal due9Oct06:33:40IST. Automatic renewal success still
unverified. IMPORTANT:NIFTY/SENSEX dashboard bothHTTP502 on two postflight checks.
Sanitized detail matching yielded no broker codes or known error category; underlying
cause unresolved. Token deployment succeeded but market-data recovery NOT verified.
No source changes,test messages,manual renewal or local renewal owner started.


## DEMA / support-resistance watch implemented locally - 2026-10-08

User requested research, plan and implementation of separate DEMA10/20 chart,
main averages/support-resistance, and Telegram crosses/rejections/failed breaks.
Research and exact definitions: docs/DEMA_LEVEL_WATCH.md. Assumed Double
Exponential MA (periods count selected candles); clarification was offered but
no reply received. No claim that these rules improve trading returns.

New backend level_watch.py computes unrounded SMA-seeded nested EMA series,
DEMA10/20 and EMA50/200, latest closed 5m/15m events, and nearest two reference
prices below/above close. Prior-day high/low and complete opening-range levels
only; require reference available before comparison candles. Prior ATR buffer
0.15, three adjacent same-session candles; no gaps/stale/mock event interpretation.
ResearchView.level_watch additive; dashboard quality gates event exposure.

Notification detector combines same-close 5m/15m events, attaches them to an
existing setup message when present, otherwise emits LEVEL WATCH. New level
pushes share persistent 30-minute per-index cooldown with confirmed setups.
Existing pushed-setup cancellation exemption preserved. Each new level-event
candle remains recorded (no ten-minute save suppression for LEVEL WATCH), with
delivery suppression audited. No delayed replay. Rule hash includes new service.
Compact Telegram cards include event reference prices, DEMA10/20, support and
resistance; setup messages also include support/resistance and coalesced events.

Frontend LevelWatch.jsx is a separate Overview 5m/15m chart with optional
EMA50/200, crosshair values, current reference segments starting only at their
availability, numeric reference cards and latest event explanations. Alert Centre
copy/filter/reference cards updated. No news or execution changes.

Validation:211 backend tests passed;67 SSR cases passed;Vite temp-dir production
build passed (bundle-size warning). Headless Chrome synthetic preview passed at
1440/390px, timeframe/overlay controls, no overflow or page errors; screenshots
visually inspected. .verification/level-watch-browser.mjs and screenshots are
ignored local verification artifacts. No real messages sent. No deployment,
token edit or cloud state change; prior live 502 issue has NOT been rechecked.
Default command runner still fails setup; approved escalated runs used for
reads/tests; apply_patch edits work. Existing dirty/untracked work preserved.


## Buying-watch and alert refinement implemented locally - 2026-10-08

User asked about alert timing, multiple S/R levels, OI, DEMA10/20/50, CE/PE buying
conditions and increasing volume; authorized research/review then implementation.
Research and rules appended to docs/DEMA_LEVEL_WATCH.md with TradingView, OIC and
Dhan sources. 15-minute shared per-index event cooldown now replaces 30 minutes;
not periodic messages. New closed 5m evaluations, coalesced 15m. Existing confirmed
setup cancellation bypass preserved and extended to plans sent in LEVEL WATCH.

Added actual DEMA50 (99-bar warm-up), buying_watch.py and ResearchView.buying_watch.
Experimental CE/PE watch requires aligned 5m/15m close/DEMA10/20/50, fresh history,
ADX>=20, nonextended directional RSI, <=1.5 ATR extension, fresh confirmed setup,
trigger still held and >=1.5x underlying invalidation distance to next reference,
plus existing broader/ATM quote/Greeks/IV/expiry checks. Missing/conflicts =>WAIT.
OI/volume contextual only; not buyer/writer intent or independent direction votes.
Same final assessment used in option-watch, personal plan and separate level card.
New qualifying combination can emit LEVEL WATCH even without a new line cross.
Other condition changes still obey cooldown; only specified setup invalidations
bypass it. No guarantee every combination weakening immediately pushes a message.

Telegram compact combined cards: DEMA10/20/50 with explanation, ADX/RSI/ATR,
up to two S/R references each, top two returned-chain OI strikes per CE/PE side,
ATM quote when eligible, and recent matched-contract OI/premium/IV/volume changes.
Volume compares two adjacent 300-360s receipt intervals using day-volume deltas
normalized by elapsed time. Same symbol/session/expiry/strike/security ID; counter
resets, stale source times and missing baselines remain unavailable. Zero prior
activity has no ratio. >1.2x increasing/<0.8x decreasing else similar; experimental
descriptive band. Option activity in provider units, NOT spot-index volume.
Second baseline from existing SQLite history, no additional broker requests.

BuyingWatch.jsx added, chart includes DEMA50 and expandable OI/volume evidence.
Paper-plan intake inherits stricter final option-watch gate; VERSION now
held-retest-dema-combination-v2 and provenance includes new source dependencies.
Historical journal entries preserved. Rule hash includes buying_watch.py.

Validation:217 backend tests passed;70 SSR cases;production temp-dir build passed
with existing bundle-size warning;390/1440 browser interaction/overflow and OI
details passed, screenshots inspected. Additional paper-plan9 tests passed after
provenance update. No Telegram messages sent, no deployment or token edits.
Prior cloud502 issue NOT rechecked. Existing dirty tree preserved; mixed-encoding
handoff appended as ASCII bytes to preserve original contents.


## Greek / IV impact integrated locally - 2026-10-08

User asked for current Greek/IV values, explanations and IV increases/falls/crush
impact to participate in alert decisions. Researched OIC and Dhan official docs;
details in docs/DEMA_LEVEL_WATCH.md. Added greek_review.py with exact contract,
expiry, receipt/window matching and fresh valid Greek/IV inputs. Missing IV
comparison now withholds CE/PE watch; unknown is not stable.

Experimental gates: >=1 IV percentage point OR >=10% relative change within
300-360 seconds = rapid rise/fall (both WAIT); abs(current vega * observed IV
change) >=5% of ask = material IV sensitivity (WAIT). This is a local sensitivity
scenario, not premium attribution/profit prediction. Theta displayed raw with
unverified time unit; never presented as verified daily/5-minute rupee decay.
Rho unavailable. Existing other trend/setup/option-quality gates preserved.

Telegram shows current ATM CE/PE delta,gamma,theta,vega,IV,receipt time,IV change
and explanation; six decimals preserve small gamma. New GreekReview.jsx shows
per-contract +/-1 underlying/IV point sensitivities, reasons and caution rules.
Used in BuyingWatch and historical Alert Centre, where recorded status is labelled.
Rapid IV-state transitions on exact same contracts can produce coalesced LEVEL
WATCH without a price cross, at new adjacent 5m close. Remains under 15-minute
cooldown; not immediate risk alarm or position monitoring. No startup/gap replay.

Paper-plan provenance held-retest-dema-iv-combination-v3, hashes include new service.
No journal rewrite. Tests:223 backend,72 SSR cases;production build and browser
desktop/mobile expanded Greek-panel checks passed. Greek text length rechecked
after receipt-time addition; six focused tests passed. Existing bundle warning.
Synthetic screenshots only, no messages sent. Local implementation NOT deployed;
no token/cloud changes or live market recommendation. Prior cloud502 not rechecked.


## Reviewed DEMA / Greeks release DEPLOYED - 2026-10-08

User explicitly requested review,fix/optimize then deploy. Compared explicit
19-file allowlist with production; NO unrelated local/cloud build-input differences.
Review fixes: freeze full first closed-candle baseline on repeated/older snapshots;
every non-adjacent 5m close (including10min gap) rebaselines all alert families;
reject non-finite derived Greek sensitivity; reuse support/resistance chart series
instead of recreating each refresh; clear selection for empty symbol/timeframe.

Final validation:226 backend tests;72 SSR cases;production build;desktop/mobile
browser controls and no-overflow passed. Existing bundle-size warning remains.
Guarded release deployed19 source files only. Frontend assets now:
index-C_zBwN7z.js / index-DOXWNMAY.css. Cloud build ALL asset hashes matched local;
private HTTPS index/assets matched by SHA256 after deployment. Container healthy.
Environment content/metadata, named data/secrets volume identities, cloud renewal
owner/enabled/persistence guard and unrelated source hashes preserved. No token
edit, synthetic Telegram message or news-policy changes. Existing journal preserved.

Live postflight around09:35IST: NIFTY,SENSEX,BANKNIFTY HTTP200,qualityready,usabletrue,
candle_at2026-10-08T04:04:00Z; both5m/15m level_watchREADY and DEMA50 available;
two Greek contracts/two matched IV comparisons each. Final combinationWAIT on all
three at verification (a point-in-time observation, not a live trade instruction).
Telegram monitoring enabled;delivery/audit/checkpoint/paper errorsfalse;news running.
Paper journalAPIenabled/versionheld-retest-dema-iv-combination-v3/errorfalse.
This supersedes earlier local-only notes and unresolved HTTP502 observations.
Cloud last_renewed_at was null preflight; no new proof of automatic renewal success.

Release tools (ignored): .verification/review_level_release.py,
deploy_level_remote.py,run_level_release.py,verify_level_release.py;
level-release-files.json/meta.json/baseline.json/review.diff/postflight.txt.
Server rollback image index-desk:before-level-review-20261008 and protected stage
/opt/index-desk-level-review-20261008-r1 containing guard,release manifest,source
backup and build logs. Script rolls source/image back on deployment-check failure;
no rollback was needed. Explicit allowlist19 files includes new level_watch,
buying_watch,greek_review and frontend LevelWatch,BuyingWatch,GreekReview.
Local tests/docs/scripts not bulk-committed or blindly deployed. Dirty tree preserved.


### 2026-10-08 - Requested full-feature Telegram preview
- Sent exactly one NIFTY synthetic CE WATCH layout preview using the deployed telegram_payload formatter and configured market bot. Telegram API accepted message 2545 (2619 characters). Clearly marked SAMPLE DATA, NOT A LIVE SIGNAL; all prices and indicator values invented.
- Includes DEMA10/20/50, ADX/RSI/ATR, held retest/cross, trigger/invalidation, two support and resistance references, CE/PE Greeks and IV sensitivity explanations, ATM quote/spread, OI leaders and matched-window OI/premium/IV/volume examples.
- Direct preview send only: no live monitor/archive/paper-journal mutation or deployment. Sender in .verification/full_feature_preview.py; run_full_feature_preview.py records a single-attempt guard to prevent duplicate retries.


### 2026-10-09 - Refreshed token deployed
User requested deployment after manually refreshing local token. Validated local Dhan profile HTTP200; existing guarded apply_token_20261005.py validated from cloud and replaced only DHAN_ACCESS_TOKEN in production environment, recreating app without rebuild. Same image, persistent volume identities, file permissions/owner, unrelated environment preserved. No unrelated dirty-tree deployment.
Postflight 09:15:43 IST: container healthy; health ok; private HTTPS200; NIFTY/SENSEX/BANKNIFTY dashboards succeed, WAIT because at least20 closed current-session one-minute candles required (market-opening warmup). Not yet analysis-ready. Telegram enabled and delivery/checkpoint/audit errors false. Cloud renewal enabled/owner true, persistence_pending false, auth error null; expiry2026-10-10 09:06:29IST, renewal due07:06:29IST. last_renewed_at null: automatic renewal success not yet demonstrated. No test message sent.


### 2026-10-09 - Beginner Telegram layout deployed
User asked to explain mixed 12:15 SENSEX alert and simplify with colours/clear action. Presentation-only telegram_format.py release: yellow WAIT explicitly neither new CE nor PE qualifies; green CE WATCH / red PE WATCH remain review candidates, never BUY NOW. HOLD/EXIT explicitly unassessed because actual position/stop unknown. Main screen includes plain-English blockers and reference levels; DEMA/Greeks/IV/OI/volume retained in Telegram expandable blockquote. HELD TEST BELOW translated accurately as support test dipped to line and closed above; rejected/failed breaks translated too. No signal gate/cooldown changes or extra test message.
Validated229 backend tests including new beginner decision, missing-IV, invalidation and length cases. Official Telegram HTML expandable quotation docs and OIC Greek definitions reviewed: https://core.telegram.org/bots/api#html-style ; https://www.optionseducation.org/advancedconcepts/understanding-options-greeks . Client visual appearance not directly inspected.
Guarded one-source-file release via .verification/deploy_beginner_alert.py. Stage /opt/index-desk-beginner-alert-20261009-r1; rollback image index-desk:before-beginner-alert-20261009. Production frontend asset hashes unchanged, running formatter hash matches tested source, container healthy/privateHTTPS200. NIFTY/SENSEX/BANKNIFTY usabletrue at postflight, WAIT; Telegram enabled delivery/audit/checkpoint errorsfalse. Environment/token/renewal owner, data/secrets volumes and unrelated source hashes preserved.


### 2026-10-12 - Refreshed token deployed
Validated refreshed local Dhan token with profile HTTP200 locally and from cloud; replaced only production DHAN_ACCESS_TOKEN and recreated current app without rebuild using reviewed apply_token_20261005.py. Current image, data/secrets volumes, environment metadata and all other settings preserved; unrelated dirty tree untouched.
Postflight08:26:18IST: container healthy, privateHTTPS200, all three index dashboardsHTTP200; WAIT/unusable because20 closed current-session one-minute candles required (before market open). Telegram monitoring enabled with no delivery/checkpoint/audit errors. Cloud renewal enabled/ownertrue, persistence_pendingfalse, auth errornull. Token expiry2026-10-13 08:24:32IST, renewal due06:24:32IST. last_renewed_at null; automatic renewal success not established. No test alert sent.


### 2026-10-12 - Telegram paired sections and price map deployed
User requested data followed by explanation for each subsection, plus current support/resistance graphic. Added per-topic expandable blocks for trend, level tests, Greeks/IV, IV-effect estimates, ATM comparison when applicable, OI and recent option activity. Each block has data then Meaning. Trend interpretation distinguishes price above all DEMA lines from fully ordered bullish alignment.
Embedded monospace price ladder shows latest completed5m close plus up to2 known support/resistance levels sorted by price, names retained. Explicitly not to scale/not live tick; absent resistance never implies unlimited upside. No image attachment or extra Telegram message. Underlying gates/cooldown unchanged. Removed obsolete detail-building path.
231 backend tests passed including topic order, price-map order/missing resistance, precision, escaping and full-message size. One-file guarded deployment via .verification/deploy_section_alert.py. Stage /opt/index-desk-section-alert-20261012-r1; rollback image index-desk:before-section-alert-20261012. Running formatter hash verified; healthy container/HTTPS200/Telegram enabled, no delivery/audit/checkpoint errors. Frontend assets, token/environment, renewal owner, volumes and unrelated source preserved. No Telegram client visual inspection or synthetic message sent.


### 2026-10-12 - Dhan API research only
Reviewed four user-linked APIs via official per-page Markdown exports (HTML routes returned homepage). Findings and phased plan in docs/DHAN_API_ALERT_RESEARCH_20261012.md. Depth20/200 NSE only; CAS closing-auction feed marked Pro Traders Plan; Market Movers rankings are not full breadth; Technical Data uses closed candles and includes pivots but no listed DEMA. Recommend capability probes then technical reconciliation/context,20-depth liquidity shadow mode,CAS later. No application changes/authenticated probes/plan purchase/deployment.


### 2026-10-12 - Current API utilisation audit (read-only)
Audited option chain,rolling expired options,historical data,live feed and full depth; six reviewed source hashes match production. Findings in docs/DHAN_CURRENT_USAGE_AUDIT_20261012.md. Chain extensively used; rolling history partial ATM5m30day subset; repeated10day intraday downloads every60s are an efficiency opportunity; Dhan WebSocket and dedicated depth not implemented. Recommend incremental persisted candles,request budget telemetry,standard live-feed5depth before dedicated20depth,expanded historical research. No traffic measurements,account probes,code changes or deployment.


### 2026-10-12 - Ingestion reliability phase deployed
Implemented and deployed five files: candle_archive.py,dhan_provider.py,dashboard.py,option_observations.py,telegram_format.py. Completed-session candle cache in separate dhan-candles.sqlite3 on existing data volume; ten-day first/hourly refresh, current-session-only requests between refreshes, existing60s TTL. Current response authoritative, no stale success on request failure. Validated persisted data, day/instrument isolation, corruption fallback. Diagnostics add process-lifetime request/failure/latency and cache counters; no secrets/account-wide quota claims. Telegram now gives specific unavailable observation reasons.
237 backend tests pass. Guarded stage /opt/index-desk-ingestion-20261012-r1; rollback image index-desk:before-ingestion-20261012; runner .verification/deploy_ingestion.py. Five running source hashes verified, frontend assets/environment/renewal/volumes/unrelated sources preserved. Container healthy/HTTPS200/Telegram enabled no delivery,audit,checkpoint errors. Initial broker requests nofailures;08:43:24IST cachehits2/refills3/storageerrors0 demonstrates live reuse. All three indices correctly WAIT, require20 closed current-session1m candles before analysis (premarket). No test messages or orders.
Details docs/INGESTION_RELIABILITY_20261012.md. Live streaming,account-wide quota enforcement,payload measurement and deeper historical evaluation remain future phases; no signal thresholds/cooldown changes or claimed profitability gain.


### 2026-10-12 - Dhan shadow stream deployed; live validation pending
Added dhan_stream.py and wired main.py/dhan_provider.py. Production renewal owner opens one socket for3index tickers and6ATM CE/PE Full subscriptions. Decoder boundaries,stale/future/out-of-order handling,generation reset,token-rotation reconnect,ping/pong,cancellation,redacted errors and bounded retry. Stream does NOT supply alert/candle/paper inputs. REST still authoritative; stream backfill/candle building not implemented.
245 tests passed. Initial live connection received160messages then encountered unexpected documented packet length. r2/r3 guards now exclude unknown variants without reconnect loops and record onlytype:length. Subsequent handshakeHTTP429; worker backs off120s,final recheck still429. Do NOT claim healthy live streaming or better signal accuracy. No extra probes until rate limit clears. REST dashboard accessible (premarket degraded),Telegram enabled no delivery/audit/checkpoint errors.
Lateststage /opt/index-desk-stream-20261012-r3; run scripts .verification/deploy_stream.py/deploy_stream_r2.py/deploy_stream_r3.py. Clean REST rollback image index-desk:before-stream-20261012; laterrollbacktags are intermediate shadow builds. Environment/token/renewal/volumes/frontend preserved by guarded releases. No orders or synthetic Telegram alerts. docs/DHAN_STREAM_SHADOW_20261012.md details scope and next validation. Next task inspect diagnostics only after cooldown,verify live packet format coverage and normal-session freshness before promoting any stream data.


### 2026-10-12 - Requested five-minute stream follow-up
Waited at least five minutes, then read existing diagnostics only; no extra WebSocket. At09:17:29IST: stream connectedtrue,9received instruments/9subscriptions,345messages,but0fresh instruments,39connections and38invalid packets since restart. HTTP429 no longer current; connection recovery does NOT mean healthy feed. Decoder/framing failures and reconnect churn require investigation before promotion. REST all3dashboardsHTTP200,WAIT because20 current-session closed1m bars required. Container healthy,Telegram enabled/no delivery,audit,checkpoint errors; renewal owner/enabled true,no persistence pending. No deployment or test alert. Safe result saved .verification/stream-five-minute-check.txt.


### 2026-10-12 - Stream faults fixed and live recovery verified
User requested fix. r4 removed malformed-frame reconnect storm: invalidate cached quotes/count bounded reasons and frame shape,continue same socket; actual broker disconnect still backs off. r5 normalizes observed19800s IST-wall feed epoch to UTC while retaining raw_trade_epoch,uses unsigned depth quantities/order counts matching official SDK,and resets reconnect backoff only after sustained connection. No dynamic timestamp guessing. All9 instruments previously showed future age about-19799s.
248 tests passed including clock/raw retention,unsigned counts,malformed-then-good frame recovery on one connection. Deployed guarded r4/r5; latest /opt/index-desk-stream-20261012-r5,manifest .verification/stream-r5-release-meta.json. Source hashes inside running container verified; environments/token/renewal/volumes/frontend preserved.09:31:13IST final live check: connectedtrue,9/9fresh andreceived,1connection,1678messages,0invalid packets,0unsupported formats,errornull; normalizedtradeages0.1-1.1s. No new sockets opened for diagnosis. This supersedes429/reconnect failures noted above but is a short validation window,not long-run reliability proof.
REST all3dashboardsHTTP200,premarket-warmup requirement20 current-session1m candles still WAIT at09:31;Telegram enabled/no delivery,audit,checkpoint errors;containerhealthy. Stream remains shadow_only/used_for_alertsfalse. Full details docs/DHAN_STREAM_SHADOW_20261012.md and .verification/stream-fix-final-check.txt. No test Telegram messages/orders.


### 2026-10-12 - Persistent shadow-session quality recording deployed
Added stream_quality.py;provider lifecycle and GET/api/v1/stream-quality endpoint. Samples existing stream every30seconds during configured weekday09:15-15:30IST,retains30days in separate stream-quality.sqlite3 on data volume. Report separates elapsed scheduled coverage/missing slots from sampled connected/fresh percentages,records process IDs/reconnect and packet counters,fresh deduplicated REST comparisons. Explicit partial-day/holiday/sampling limits;promotion NOT ASSESSED;no automatic signal promotion. Tests253passed including restart persistence,gaps,secret whitelist,corruption isolation;fixed DB handle leak on initialization failure.
Guarded stage /opt/index-desk-stream-quality-20261012-r1,rollbackimage index-desk:before-stream-quality-20261012,runner .verification/deploy_stream_quality.py;3running hashes verified,privateHTTPSreport200. Environment/renewal/volumes/frontend preserved. Postflight streamconnected9/9fresh,1connection,0invalid,errornull;all3RESTdashboardsusabletrue,WAIT;Telegram no delivery/audit/checkpoint errors. Recorder running/storageerrornull. First sample captured startup disconnected state honestly;earlier slots before deployment missing. No extra WebSocket/testTelegram/order. docs/STREAM_SESSION_QUALITY.md explains private JSON report;no frontend changes. Full-session evidence still needs elapsed collection time.


## 2026-10-13: latest-session alert audit (read-only)
User requested today alert usefulness versus market. Cloud clock 00:07 IST; Oct13 had no events/candles, so reviewed Oct12 completed session. Exported 492 archive events, 51 API-accepted messages (all final WAIT), 1125 one-minute index candles. Report docs/ALERT_REVIEW_20261012.md and full horizon CSV beside it. Findings: 48 level maps omit opening-range references; dependent checks mislabel no-selected-side as Greek unavailable; strict combination never qualified; repeated WAIT and countertrend fast-line crosses reduce clarity. Delivery median20.4s, first usable monitor09:36. No source changes, sends or deployment. Root cause of intermittent reference availability still requires investigation; do not assume later archive completeness proves live availability. Raw safe exports in ignored .verification/alerts-review-20261012-*.json.


## 2026-10-13: alert-quality fixes deployed
User continued audit improvements. Five backend files deployed: dhan_provider.py,buying_watch.py,telegram_format.py,notifications.py,core/config.py. Date-only index candle start plus next-day exclusive end fixes demonstrated historical-boundary defect: Oct12 timestamp-same-day request0bars, date-onlyOct12-Oct13 returned375including09:15; old10dayrange excludedOct12. Live-session OR coverage still requires next-session confirmation; do not claim fully observed live recovery yet.
Fresh15m market_direction separate from WAIT; mixed5m side no longer generates false Greek-missing failure and records dependent not_assessed checks. Routine push default30min perindex(config notification_routine_minutes,effective15-120), material reference/rapidIV events and qualifiedwatch changes bypass;90scoalescing and cancellation safety remain. Added watch-to-WAIT change detection withoutcross. This is NOT a combined or guaranteed periodic digest. Thresholds and20currentminute warmup unchanged.
256backend tests passed. Offline same-candidate policy replay32messages vs51old; not recomputed market inputs or P&L. Guarded stage/opt/index-desk-alert-quality-20261013-r1; rollbackindex-desk:before-alert-quality-20261013; runner.verification/deploy_alert_quality.py; manifest.verification/alert-quality-release-meta.json. Five running hashes match; healthok; Telegramenabled delivery/audit/checkpoint errorsnull; renewalowner/enabledtrue,persistencependingfalse. Environment,volumes,frontend hashes preserved. No synthetic Telegram messages/orders. docs/ALERT_QUALITY_FIXES_20261013.md details. Follow-up: liveopeningrange persistence and cadence, combineddigest remainsfuturework.


## 2026-10-13: user-refreshed token deployed
Validated local .env Dhan credential with broker profile HTTP200, then securely replaced only cloud DHAN_ACCESS_TOKEN and recreated app using existing image. Existing volumes, environment settings and metadata preserved. No credential output. Healthok; renewalowner/enabledtrue,persistencependingfalse,errornull; expires2026-10-14T00:54:41Z. NIFTY/SENSEX dashboardHTTP200; analysisdegraded because current-session20closed-minute warmup not met, not authentication failure. Used reviewed .verification/apply_token_20261005.py and check_token_quality_20261007.py. Latest alert-quality source deployment unchanged.


## 2026-10-13 10:01 IST: requested live alert review
Read-only archive through10:01: three market Telegram alerts (NIFTY/SENSEX09:40,BANKNIFTY09:45), all SETUPCONFIRMED finalWAIT, plus two earlier authentication warnings06:24/08:24IST. Opening-range references present in all three delivered market maps; initial live verification of fix, not full-day validation. NIFTY post-ack next-full-minute15m+44.10points,SENSEX+173.22;BANKNIFTY5m+26.95,15mnotyetcomplete. Mixed15m/extension/momentum/option screen blocked entry; NIFTY also matchedIVmissing. Currentauthfailurekindnull,renewalowner/enabledtrue,persistencependingfalse;Telegramdelivery/audit/checkpointnull. Safe archive.verification/alerts-review-20261013-input.json. No code/deployment/send.


## 2026-10-13: migrated operation from DigitalOcean to local PC
User explicitly requested local operation and will close DigitalOcean. Cloud app index-desk-app-1 stopped, not deleted; image/volumes retained. Copied five cloud SQLite files (~464MB) into separate backend/data/cloud-migration-20261013, preserved old localdata. Effective cloud Dhan token and Telegram/news settings transferred privately into ignored.env; no secrets printed. Windows dotenv repeated replace permission failure after data copy recovered with one settings write. Local APP_ENVproduction,Dhanrenewaltrue,Telegram/newsworkersenabled,DBpaths migrated directory,private tokenstore backend/secrets/local-owner-token.json. Cloud no longer renewalowner; local verified ownertrue/persistencependingfalse/failurekindnull.
Built unchanged frontend assets; hidden single uvicorn process bound127.0.0.1:8000,PIDfile.verification/local-app.pid(stdout/stderr nearby). HTTP200UI/healthok; all3index dashboards usabletrue; market/newsTelegramenabled/no delivery,audit,checkpoint errors. User must keep PC awake/online; no startupservice installed. Restartinstructions docs/LOCAL_OPERATION.md and run.ps1; avoid duplicatebackend or restartingoldcloud. Local now owns renewal, superseding prior cloud-owner operating assumption for this migration.


## 2026-10-13: Oracle Micro deployment and ownership handover
User created Oracle instance and supplied key folder. Instance129.225.81.114 Ubuntu24.04 x86_64 E2.1Micro1GB, not A1. OriginalOneDrivekeySSHpermissions rejected; protected copy backend/secrets/oracle-deploy.key owner-onlyACL, originaluntouched; knownhosts.verification/oracle-known-hosts TOFU thenstrict. Deployed localbackend/app and builtfrontend matchingpreviousassets; nativePythonvenv singleworker systemdindex-desk,localhost8000,2GBswap,MemoryMax750M/SwapMax1G,bootenabled/autorestart. Runtime/DB/privateenv under/opt/index-desk,serviceuserdesk.
Stagingdisabledalerts/renewal;initialHTTPerrors recovered; subsequentall3freshusable1.4-1.5s,memory89MB,no restarts. Stopped actual localbackendPID7104(afterverifyinguvicorn and no pendingtokenpersistence); oldPIDfile20464 was stale. ConsistentSQLitebackup5DBs then~396MBcompressedupload; productionstartedwithlatest effectivelocaltoken and Telegram/newssettings. Local.env APP_ENVdevelopment and allnotifications/Telegram/news/renewalflagsfalse; Oracle nowsoleowner. DigitalOceanpreviouslystopped unchanged.
Productionhealthok,all3dashboardsusabletrue,Telegram/newsenabled/no delivery,audit,checkpoint errors;authrenewalownertrue/enabledtrue/persistencependingfalse/failurekindnull. DashboardprivateSSHtunnelhttp://localhost:8080,hiddenPID.verification/oracle-tunnel.pid; reconnectrun-oracle.ps1. PCcanoffalertscontinue;dashboardneeds tunnel. docs/ORACLE_OPERATION.md. No manualtestalerts/orders. Micro CPU sustainedsessionreliability stillrequiresobservation. Data/source originals preserved; scripts.verification/oracle_stage_config.py,oracle_handover.py.


## 2026-10-13: Oracle mobile access setup pending account login
Installed Tailscale from official Ubuntu noble repository;tailscaled enabled. Initiated tailscaleup hostnameindex-desk-oracle accept-dnsfalse. Opened device-login URL privately in userbrowser via os.startfile; URL not printed/saved. LaststatusNeedsLogin; userasked to signin samephoneaccount and approveOracle. Existingindex-deskservice and SSHtunnel unchanged. Next afterapproved: tailscale serve --bg http://127.0.0.1:8000, verifyprivateHTTPShealth/mobileDNS, optionally update frontend_origin to newprivateURL soTelegramlinkswork. Do not enable Funnel or expose unauthenticated publicapp. Accountapproval required, not yet mobile-ready.


## 2026-10-13: private Tailscale mobile/laptop access completed
Usercouldnotseeloginpage,butOraclestatusRunning confirmedalreadyapproved. Enabled tailscale serve --bg http://127.0.0.1:8000 (HTTPS443 privateonly,noFunnel). NewURLhttps://index-desk-oracle.tailacb64c.ts.net. UpdatedOracleFRONTEND_ORIGINtoURL andrestartedindex-desk. LaptopHTTPSrootandhealthHTTP200;TailscaleserviceRunning. Phone mustuse sameaccount/Tailscaleconnected;notphysicallytestedphone. SSHtunnelstilloptional;normalprivateURLrequiresno laptop forphoneaccess. OldDigitalOceanhostnameindex-desk.tailacb64c.ts.net remainsold;useOraclehostname.


## 2026-10-13: news-impact-v3 deployed to Oracle
Audited today: CNBC FM LTCG/STT report published14:50:07IST firstseen14:53:03IST was filtered_low_impact; Hindi report and conditional rupee comments also missed. Added explicit policy-comment/action/clarification/consultation rules, currency/derivatives regulation, immaterial/opinion filtering, conservative1h story grouping and changed-title IDs. Added CNBC economy + SEBI official feeds (13total); SEBI date-only time disclosed. Poll60s weekday08:30-16:00IST/180sotherwise, sharedcache30s, HTTPvalidators, healthyduplicate preference. New NewsCatalysts UI mobile390/laptop1366 verified. NewsReaction reads dashboard.news_bars (existing current-session candles; no extra broker requests), complete1m before5/after5/15 windows around firstseen minute, no causality/PECE claim. Durable news_followups table, one15mfollowup when complete data, no ambiguous retry. No historical replay to Telegram. 269backendtests (32news),75SSRcases,productionbuild pass. Scoped9files deployed backup /opt/index-desk/releases/news-20261013T182043Z; hashes verified health200 newsworker runningerrornull all13feedsok rulev3 renewaltrue persistencefalse NRestarts0 RAM103MB. Preserved.env/token/databases; additive newsDB schema. Retrospective NIFTY around14:53: pre5+30.55pts,post5+10.35,post15-3.05; not causal/profit evidence. docs/NEWS_REVIEW_20261013.md details. Next-session live latency/followup remains unverified after-hours release. Private Tailscale URL unchanged.
Final subsequent-cycle check: checked_at18:23:48UTC, newsworker running/errornull, newfrontendserved,13sourcebaselines,0newTelegram sends since release,serviceactive/NRestarts0. No historical catch-up flood observed.


## 2026-10-14 IST: free-only news expansion deployed
User requires no paid news APIs. Researched publisher RSS and verified from Oracle. Added Mint Markets/Companies/News and NDTV Profit (17 total). Bloomberg current locally but HTTP failure on Oracle, excluded; MC English returned 2017/2024, FE HTML/410, BS Hindi old2025, PIB empty, no verified separate CNBC Awaaz feed. General-feed prefilter now retains STT/LTCG/SEBI/FM terms for existing impact assessment; sports filtered, dedup/baselines preserved. Feed health distinguishes recent/quiet/date_only/empty; date-only delay null. 272 backendtests,75 SSRchecks,build passed; final35news tests passed. Scoped4files deployed backup /opt/index-desk/releases/news-free-20261013T183738Z, hashes/health200 verified. 17/17 live feeds fetched,17baselines,newsenabled/no last_error,serviceactive/NRestarts0,renewaltrue/persistencefalse. No env/key/data replacement or manual Telegram test. Frontend index-Nw2fH2-n.js. docs/FREE_NEWS_SOURCES_20261014.md records research/evidence. Live daytime latency/followup still requires session observation; free RSS not instant/exhaustive.


## 2026-10-14: manually refreshed token deployed to Oracle
User requested token deployment. Local and Oracle read-only Dhan profile validation both HTTP200. Updated only Oracle /opt/index-desk/.env DHAN_ACCESS_TOKEN over SSH stdin and restarted systemd index-desk; existing source/data, other environment settings and file ownership/permissions preserved. Service active, health ok, auto-renew enabled/owner true, persistence_pending false. Token expiry 2026-10-14T22:54:42Z (15 October 04:24:42 IST). No credentials printed, no synthetic Telegram messages, no local/old DigitalOcean owner started. Runner .verification/apply_oracle_token_20261014.py. This verifies credential acceptance and service health, not market-session data freshness or future automatic renewal.


## 2026-10-14: automatic renewal checked and auth redeployed to Oracle
User requested automatic token refresh check and redeployment. Live Oracle owner/enabled true, current failure null, persistence pending false. Current replacement token has last_renewed_at null; expiry 2026-10-14T22:54:42Z, automatic renewal due 20:54:42Z (15 October 02:24:42 IST). Previous-token audit has repeated HTTP400/DH-906 through 14 October00:49UTC; successful automatic renewal is NOT established. No forced rotation or seed replacement performed.
15 relevant auth/audit tests passed. Redeployed existing tested dhan_auth.py and renewal_audit.py with no behavior changes; source bytes verified, environment hash unchanged, persistent data preserved. Backup /opt/index-desk/releases/auth-20261014T175313Z; runner .verification/redeploy_auth_oracle_20261014.py. Systemd active, health ok, owner/enabled true, no pending persistence after restart. Oracle remains sole owner. Next: inspect scheduled attempt outcome after 15 October02:25IST; current healthy scheduling is not proof of future broker acceptance. No synthetic Telegram messages/orders.

## 2026-10-14: user-requested immediate live renewal FAILED
User explicitly requested a real renewal now. Added keyword-only force=False to DhanAuth.tick; force bypasses only early scheduling and requires exclusive owner lock; expiry/disabled/retry/persistence guards remain. 13 auth tests passed including operator guard/persistence test. Deployed auth files backup /opt/index-desk/releases/auth-20261014T182527Z. Stopped normal service, ran single desk-account owner using real auth implementation, then restarted service. Renewal returned HTTP400/DH-906; read-only profile with same effective credential also HTTP400. No replacement token obtained, no pending persistence. Current credential broker rejection is established; reason for invalidation remains unknown. Configured future expiry is scheduling metadata, NOT proof credential works.
Post-restart health ok and owner/enabled true. In-memory failure_kind resets on restart, but persistent renewal audit retains failure; do not interpret null post-restart failure as recovered credentials. Runner .verification/test_oracle_renew_now.py. Environment/data preserved, no extra Telegram test. Next requires fresh Dhan Web token privately provided via local .env, then validated and narrowly installed on Oracle; do not claim automatic renewal fixed.

## 2026-10-15 IST: continuation blocked on accepted fresh credential
Rechecked local .env token via Dhan profile: HTTP400. Guarded apply runner stopped before SSH or any cloud mutation. Oracle status still owner/enabled true, no successful renewal and no pending persistence; audit retains immediate-test HTTP400/DH-906. No redeployment/restart/rotation this turn. Need user to save freshly generated Dhan Web token privately in local .env before immediate validation/deployment/renewal test can proceed. No secrets printed.

## 2026-10-15 IST: fresh-token test isolates renewal response parser gap
User updated local.env. Both local and Oracle profile HTTP200, seed installed narrowly, then explicit single-owner renewal test returned missing_token (successful HTTP JSON response, missing expected accessToken). Subsequent profile HTTP400. This is consistent with rotation followed by discarded replacement, not initial credential rejection. Response was not retained, so exact live response schema and recovery of replacement are unavailable. Previous claims implying only broker rejection were incomplete.
Found primary community implementation showing RenewToken returns token: https://madefortrade.in/t/guide-automatically-renew-your-dhan-api-access-token-google-apps-script/57788 . Added explicit token fallback alongside accessToken; JWT scheduling expiry fallback already exists. No arbitrary response-field scanning. Regression test verifies token response persistence/reload and secret suppression. 14 auth plus3 audit tests pass. Scoped deployment backup /opt/index-desk/releases/auth-20261014T185827Z, source bytes verified, servicehealthok, ownertrue, environment/data unchanged. This is a deployed parser correction, NOT successful live renewal verification. Current token rejected; fresh Dhan Web credential needed once more to validate corrected path. No synthetic messages/orders.

## 2026-10-15 IST: corrected renewal SUCCESS and restart persistence verified
User supplied fresh local.env token. Profile HTTP200 locally and Oracle; narrowly installed seed with original environment metadata/settings preserved. Explicit single-owner renewal using corrected token/accessToken parser succeeded at2026-10-14T19:08:39Z (15October00:38:39IST). Replacement profileHTTP200, persistencependingfalse. Restarted normal Oracle service; last_renewed_at and replacement expiry reloaded, owner/enabledtrue, healthok. Independent read-only check loading saved replacement after restart also profileHTTP200 (.verification/check_oracle_saved_auth.py); no additional renewal or extra owner started.
New expiry2026-10-15T19:08:39.592Z (16October00:38:39IST), next scheduled renewal2026-10-15T17:08:39.592Z (15October22:38:39IST). This establishes real renewal + saved replacement + restart recovery, superseding previous missing_token failure. Next natural scheduled rotation still requires observation; no guarantee of indefinite unattended reliability. Local.env seed is now superseded by cloud saved credential: do not redeploy it as an active token or enable local renewal. Existing data preserved, no synthetic Telegram messages/orders. No further application source changes this turn.

## 2026-10-15 IST: one-minute scheduled renewal test completed
User explicitly requested one-time automatic renewal in60seconds. Created transient Oracle systemd timer index-desk-renew-test-20261014193341 with on-active60s/accuracy1s; no recurring one-minute schedule. Timer invoked reviewed single-owner operator test, briefly stopping app then restarting. Renewal succeeded2026-10-14T19:34:44.559686Z (15October01:04:44IST); replacement profileHTTP200, pendingfalse. Independent saved-token reload/profileHTTP200 and apphealthok after completion; transient service inactive/Resultsuccess. Expiry2026-10-15T19:34:44.894Z (16October01:04:44IST), normal renewal due15October23:04:44IST. This verifies timed unattended operator renewal, not yet a natural expiry-window tick. No env/data overwrite or extra Telegram tests. Runner.verification/schedule_oracle_renew_test.py; server script/opt/index-desk/releases/renewal-test-once.py contains code only/no credentials. Normal renewal remains enabled on Oracle.

## 2026-10-15 IST: second timed renewal test (30 seconds) succeeded
User requested another one-time test after30seconds. Oracle transient timer index-desk-renew-test-30sec-20261015 ran existing exclusive-owner test script. Renewal succeeded2026-10-14T19:39:35.909442Z (15October01:09:35IST), replacement profileHTTP200, persistencependingfalse. Post-restart same renewed timestamp reloaded, owner/enabledtrue, healthok; test service inactive/Resultsuccess. New expiry2026-10-15T19:39:36.076Z (16October01:09:36IST); regular renewal due15October23:09:36IST. No recurring30second timer, no environment/data replacement, no synthetic Telegram test. This verifies another timed operator renewal; natural expiry-window tick remains to be observed.

## 2026-10-15 IST: two-minute one-time renewal test succeeded
User requested another test after120seconds and explanation of changes. Added only transient Oracle timer index-desk-renew-test-2min-20261015 invoking existing exclusive-owner operator script. No appsource/environment/normal interval changes; explained brief service stop, exclusive lock, real renewal, private persistence, restart, and distinction from natural expiry-window trigger. Renewal succeeded2026-10-14T19:43:42.966949Z (15October01:13:42IST), replacement profileHTTP200, pendingfalse. Restart reloaded same renewal metadata, owner/enabledtrue, healthok; test inactive/Resultsuccess. Independent saved-token profile also HTTP200. Expiry16October01:13:43IST; next normal due15October23:13:43IST. No recurring two-minute schedule or synthetic Telegram test; data preserved. Natural expiry-window trigger still requires observation.


## 2026-11-03: live-news provider research
User requested fastest India index-relevant media/social news plus impact scoring. Researched official vendor pages online: LSEG Reuters MRN, Bloomberg Event-Driven Feeds, Informist/NSE Cogencis, Newsquawk, TrueData, SwiftCog, RavenPack, Dataminr, Benzinga, X streams and aggregator limits. Findings and proposed benchmark/scoring architecture: docs/LIVE_NEWS_RESEARCH_20261103.md. No independently established universal speed winner; vendor packet speed is not original-event latency. Prior free-only preference preserved; no purchases/integration/deployment. Verified local source has 17 RSS feeds, 60s weekday daytime/180s otherwise and relevance gate rather than predictive score; Oracle runtime not inspected. Git initially clean. Only research documentation changed; no app tests required or run. Environment, renewal ownership and data untouched.


## 2026-11-03: second live-news research pass
Retained first-pass findings and researched user-provided Drishti comparison, NewsAPI India page and Finnhub executive link, plus exact requested search phrase and official provider docs/pricing. Chrome unavailable through connected UI; used web search and integrated browser for rendered Finnhub docs. New findings: Drishti paid streams symbol-restricted on Starter/Pro, no server replay; Global Datafeeds general news/webhooks documented at one-minute update frequency; Marketaux free100/day/3articles restrictive; Finnhub company news NorthAmerica, sentimentUS; GNews/Finlight/NewsData free delays; AlphaVantage NEWS_SENTIMENT currently premium. Corrected NewsAPI caching qualification: X-No-Cache bypass exists. Finlight pricing vs streaming-page entitlement conflict noted. Full research docs/LIVE_NEWS_RESEARCH_FOLLOWUP_20261103.md linked from original report. No independent latency benchmark or audited Indian trader usage ranking established. No subscriptions/accounts/integration/tests/deployment; existing free-only preference, credentials, renewal ownership and data preserved.


## 2026-11-03: free news implementation completed locally (not deployed)
Added NSE announcements/circulars (19 RSS sources), issuer-specific matching using limited existing aliases, full bounded NSE feed scan before issuer filter, description-based headlines, disclosed IST parsing and date-only circular handling. PIB retried empty after redirect; Income Tax newestDec2025, so neither enabled. Poll target30s weekdays08:30-16:00IST/60s otherwise; cache15s and validators retained. New news-attention-v1 score separates urgency, source confidence, uncertain index direction and observed reaction; stale/old/future/date-only/unsupported numeric scores withheld. UI and Telegram formatting updated; news-impact-v4 includes global yields/dollar, selected US tech, supply-chain and material official company filings. Baselines/dedup/expiry/no-retry and closed-bar reaction behavior preserved.
Optional MarketauxFree adapter wired through config, disabled without private key; no key inspected/configured or live authenticated provider test. Dedicated persistent quota DB reserves before HTTP, at most90UTCday/oneper1000s across restart/midnight, failclosed on store failure, no paid fallback/pagination; source failures isolated from RSS. Source metadata excludes keys and sensitive query parameters; source attribution retained. Backend294tests and frontend79SSRcases pass, productionbuildpass(existingchunkwarning); mobile390/desktop1366staticcomponentpreview nooverflow/expansionworks. Read-only local19feedfetch alltransportok (coverage distinguishesquiet/empty/dateonly); no productionfreshness claim. docs/FREE_NEWS_IMPLEMENTATION_20261103.md has setup/limits/results; scripts.check_news_sources is read-only and keyless. Frontend built index-CXuBjEsv.js. No cloudaccess/deploy/restart, broker/token/environment/data changes, liveTelegramsend or commit. Prior research docs/dirty changes preserved. Oracle still last-verified olderrelease; deploy separately after scoped review.


## 2026-11-03: detailed Telegram news deployed; NSE MCP reviewed
User requested richer Telegram news with description, sentiment and actual-source link. Added bounded publisher RSS/API excerpts (no article scraping/model factual summary), conditional category transmission/what-to-check explanations, explicit index sentiment and confidence, attention/source confidence and inline plus button links; NSE originals labelled filings/circulars. HTML escaped, complete-section 4000 renderedUTF16 bound, sourcefooter retained. Formatter news-telegram-v2. Previous free-news update included (19RSS,30sday/60sotherwise,news-impact-v4,news-attention-v1,optionalMarketauxdisabled). 301backendtests including62news pass,buildpass; prior79SSR/mobilechecks retained.
Read-only Oraclepreflight older17feedshealthy1124accepted/76followups. First deploy stoppedbeforeupload for LF/CRLF-only baseline mismatch; verified Gitcontent equivalence, correctedguard keeping rawremotehashpins. Scoped9Python+3builtfrontend deployed backup/opt/index-desk/releases/news-telegram-20261103T182404Z. Envbytes/permissions,unrelatedsourcehashes,existingSQLiteidentities preserved; no credentialcopy or extraowner. Postflight18:27:10UTC healthok workernewformatrunning/errornull,19/19RSSfetched19baselines,hashesmatch,NRestarts0atdeploy,accepted1124/followups76unchanged (nohistoricalflood),Marketauxdisabled,renewalowner/enabledtrue/persistencefalse/failurekindnull. No synthetic Telegramsend or forcedbrokercheck. Next genuine qualifying news needed to observephoneendtoendformat. Runners .verification/preflight_news_telegram_20261103.py,deploy_news_telegram_20261103.py,postflight_news_telegram_20261103.py; saferesultsnearby. docs/TELEGRAM_NEWS_UPDATE_20261103.md recordsrelease; no commit.
Reviewed https://www.nseindia.com/nse-mcp and terms; public initialize/toolslist returned21bhavcopy+15cashmarkettools,nonews. Free/noapikey but stated1-3mindelayed/EOD informationaldata,notinstantnews or realtime-tradingfeed; marketmood isbreadth/volume notnewssentiment. No marketdatatoolscalled/no connector installed/noMCPintegration. docs/NSE_MCP_REVIEW_20261103.md. Supersedes previouslocal-onlydeploymentstatus.

## 2026-11-04 IST: Marketaux activated and all 36 NSE MCP tools reviewed
User supplied Marketaux key and authorized env connection. Saved only MARKETAUX_API_KEY in ignored local .env; no secret printed or tracked. Scoped SSH stdin runner .verification/connect_marketaux_20261104.py stopped service, backed up cloud env privately, changed only Marketaux setting, preserved other settings/owner/mode, restarted Oracle. First production fetch 2026-11-03T18:31:43Z succeeded with 2 eligible articles. Read-only postflight verified health ok, source ok, saved quota 1 attempt on UTC2026-11-03, Marketaux source baseline true, formatter news-telegram-v2, worker running/error null, broker renewal owner/enabled true and persistence false. No forced broker request, local owner, source deployment, synthetic Telegram message or order. Next genuine new qualifying story can alert; phone delivery not observed. Free adapter remains 90 attempts/day and 1000s spacing; not instant/exhaustive. docs/TELEGRAM_NEWS_UPDATE_20261103.md updated.
Expanded docs/NSE_MCP_REVIEW_20261103.md with actual descriptions/input schemas for 21 bhavcopy +15 cash-market tools. Read-only samples: market mood resolves Nov4 request to Nov3 effective date; movers cache 5min, allstocks cache 1min; index movers returned sector/index rankings, contradicting stock-contribution marketing example. NIFTY index quote sample HTTP404; catalog presence is not availability proof. No connector/app integration. Useful proposed role: separate dated EOD/delayed breadth/VIX/sector/valuation/history research. No news stream, options chain or broker order execution tools; no automatic execution added. Raw stock history/comparisons need corporate-action checks; stock_vs_index already adjusts supported splits/bonuses. Existing dirty work preserved. No source changes this activation; verified live connection/persistent quota instead of repeating unchanged application tests.
## 2026-11-04 IST: NSE EOD context and Telegram briefings implemented and deployed
User requested implementation and asked whether a separate bot is needed. Reused the existing NEWS bot (technical/price bot unchanged). Added bounded read-only nse_mcp.py and persistent market_context.py worker, cache-only GET /api/v1/market-context, lifecycle/config flags and Pulse component. Three distinct tools/four queries per refresh: market mood, index movers, NIFTY and BANKNIFTY performance. EOD-first phase; no intraday fallback, arbitrary tools, LLM calls or order execution. Effective-date matching, exact index identities, period base dates, finite/count validation, missing-not-zero and source warnings preserved. Actual NSE notification404/session errors handled with one validating read-only call and at most one reinitialization on tool404; per-tool25s/600KB bounds.
Cloud enables NSE_CONTEXT_ENABLED and NSE_BRIEFINGS_ENABLED only. Both defaultfalse locally; do not enable another delivery owner. Weekday morning08:45-09:10 IST uses prior published session retrieved that day, at most7calendar days old; weekday holiday morning can still describe prior session, without asserting today is trading. Closing16:30-20:00 requires same-day effective EOD. Collection windows08:30-09:10 and16:30-20:30, durable15min spacing/max24bundles daily; cold outside-window fetch once/day. UI reads shared persisted cache without network collection. Briefing record committed before Telegram send, unique per day/slot, no retry or historical catch-up, unknown outcomes retained. Same news token/chat, no new bot credentials.
315 backend tests and83 SSR checks passed, productionbuild passed(existing chunk warning), final14 context tests passed after index-identity/API-cache assertions. Mobile390px anddesktop1366px static preview had no horizontal overflow; native details toggled programmatically in browser, pointer-click validation timed out in hidden browser surface. Local live adapter returned all sections. No synthetic Telegram send or broker request.
Scoped8files deployed backup /opt/index-desk/releases/market-context-20261103T190005Z. Other env settings/owner/mode, unrelated source and existing SQLite identities preserved; hashes all verified. Postflight healthok, context enabled/running/briefingsenabled, saved newSQLite snapshot matchesAPI, newsworker running/errornull, renewal owner/enabledtrue/persistencefalse. Snapshot effective2026-11-03 retrieved2026-11-03T19:00:10Z has breadth,VIX,bothindexperformance; movers unavailable on initial cloud fetch, explicitly partial. Next collection window retries; no invented sectors. Zero briefing attempts at activation outside send windows. Next morning window4November08:45IST; first actual phone delivery not yet observed. Postflight runner corrected to read root-private manifest asroot, without changing permissions. Docs/MARKET_CONTEXT.md, README and NEWS_TELEGRAM updated; no commit. Delivery and collection audit use separate backend/data/market_context.sqlite3; broker/news history preserved.
## 2026-11-04 IST: beginner-friendly Telegram index alerts deployed
User supplied dense SENSEX WAIT example and requested clearer layout, icons/colours, explanations and interaction. Added telegram_index.py formatter index-beginner-v2 and routed combined LEVEL WATCH/SETUP CONFIRMED/SETUP INVALIDATED alerts with buying_watch through it. Status/reason first, 15m direction separate, rapid IV changes visible, next step, nearest correctly sided support/resistance with point distances, position/HOLD-EXIT limits, one expandable technical panel. No trading eligibility, alert throttle, freshness or retry changes; no orders. Safe finite values, explicit missing/zero, signed changes, escaped HTML and complete-block rendered UTF16 budget<=4000. Supplied sample3064units. Audit manifest now includes new module.
Three URL buttons: index chart, options/risk, explain alert. Added allowlisted symbol/view initial navigation and a seven-topic expandable AlertGuide on Learn. URLs select exact index; latest dashboard is separate from historical alert snapshot. No callback/update poller or new bot token. Telegram native primary button style verified in current official docs; client controls native appearance. Local browser mock collapsed/expanded and390/1366px no overflow; programmatic details toggle. 321backendtests,85SSRcases,productionbuildpass(existingchunkwarning);15Telegramtests and9audittests passed. Updated legacy wording assertions to semantic new layout/rendered-unit bound. No synthetic Telegramsend, key/env edit or broker rotation.
Scoped6files deployed backup /opt/index-desk/releases/index-alerts-20261103T191947Z. Hashes verified; environment bytes/owner/mode, unrelated source and existing SQLite identities preserved. Healthok, news/contextworkersrunning, renewalownertrue/persistencefalse. Server offline formattercheck versioncorrect/3064units/3buttons/auditmanifestincludesformatter. Actual deployed private dashboard URLs checked in browser: SENSEX selected for Learn guide and Options, proper page active, guide present,390px nooverflow. First phone receipt not observed; new eligible alerts use format, old messages not rewritten. Docs/TELEGRAM_INDEX_LAYOUT.md and README updated. Ignored .verification/index-alert-preview.html is offline browser approximation; deploy runner/results nearby. Previous dirty work preserved; no commit.
## 2026-11-04 IST: expanded Telegram index details upgraded to native tables
User requested analysis-first cleanup and tabular view of the dense expanded Trend/Greeks/OI/activity section. Identified repeated Call/Put labels, mixed metrics/definitions and difficult comparisons. Added telegram_index_tables.py (index-tables-v1): four numbered sections, six compact tables (max3columns), Call/Put comparisons, nested advanced Greeks details, plain explanations, explicit expiry/strike/window and readable durations. Missing em dash distinct from zero; signed values/precision preserved; duplicate-side contracts not silently joined; complete rows/sections retained. Top decision, risk warning, reference levels and buttons unchanged.
Verified current official Telegram rich API tables/details support and entity-nesting limits. Cloud empty POST sendRichMessage with no chat/message returned400 recognised method; impossible to deliver. Combined-index alerts now use telegram_request -> sendRichMessage with rich_message.html, skip_entity_detection and existing reply markup. Other events stay sendMessage. Exact payload persisted before I/O, whitelisted acknowledgement metadata, no retry/fallback on uncertain outcomes. Rich budget30KB HTML/12000renderedUTF16, suppliedsample6378bytes/6tables. Plain legacy formatter remains for historical tooling with4000limit. Audit manifest includes new module.
326backendtests pass, includingnewrichschema/HTML/tablewidth/missingzero/escape/duplicatecontract/legacytransport checks and real NotificationMonitor audit-before-send timeout test. No frontendasset changes/rebuild; prior85SSRcases retained. Offline .verification/index-tables-preview.html uses exact rich HTML, expandedforreview; advancedcollapse/expanded tested360/390/1366px no horizontal/tableoverflow. Nativephoneclient not observed. No synthetic alert sent.
Backendonly4files deployed backup/opt/index-desk/releases/index-tables-20261103T193406Z. Guarded baseline from priorindexreleasezip plusHEADnotifications; existingenv/source/data invariants preserved. Healthok; news/contextworkersrunning; renewalownertrue/persistencefalse. Cloudofflinecheck versionindex-tables-v1/methodsendRichMessage/6tables/6378bytes/auditmanifest correct. Deployrunner .verification/deploy_index_tables_20261104.py parses only olddeployer CODEliteral to reuse reviewed preservation/rollback guards; never imports/executes previous deployer. Docs/TELEGRAM_INDEX_LAYOUT.md updated with latest transport/layout and priorrelease history retained. New eligible combined index messages use native tables; no actual phone receipt verified. Existing dirty work preserved, no commit.

## Update 2026-11-08: Phase 7 risk score and Phase 0 daily report (local only)

Local implementation, not deployed. No secrets, no runtime or database changes.

- Added `backend/app/services/risk_score.py`: separate risk score, required move to
  break even (half spread + round-trip cost + theta over the holding window, divided by
  |delta|, first-order) against typical move (IV-implied, else ATR-scaled). Missing inputs
  return INSUFFICIENT DATA with no score. Penalties: spread, theta, IV percentile, expiry-day
  afternoon far-OTM, event window, strike distance in ATR. Optional lot flag
  "Minimum lot exceeds risk budget". Exposed read-only at GET /api/v1/risk/assess (ad1fcb5); no UI yet.
- Added `backend/tests/test_risk_score.py` (9 tests, pass).
- Added `backend/scripts/recorder_daily_report.py` (read-only): per-index snapshots,
  distinct minutes, expiries, feed gaps over 150 s, longest gap, latest bid/ask null rate.
  Run from backend/: `python -B -m scripts.recorder_daily_report [--day YYYY-MM-DD] [--json]`.
  Reads the configured SNAPSHOT_DB_PATH; the local history.sqlite3 was last written
  19 Sep, so it shows no recent days. The live recorder runs in the cloud.
- Added `backend/tests/test_recorder_daily_report.py` (2 tests, pass).
- Full offline suite: 548 tests OK.

Not yet done: wiring the risk score into the options UI; Phase 0 Monday check on
live cloud data (run the report there after the 9 Nov session); IV percentile and
event-flag inputs are not yet sourced from live data.

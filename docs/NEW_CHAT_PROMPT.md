# Copy into a new coding-assistant chat

Continue Index Desk in D:/mlData/mlData.

Read docs/SESSION_HANDOFF.md first (latest entries supersede older milestones), then AGENTS.md, README.md and relevant source. Inspect live Git state before changing anything.

Current checkpoint: 4 November 2026 IST

- Personal NIFTY/BANKNIFTY/SENSEX analytics only; no order execution.
- Oracle production: /opt/index-desk, systemd index-desk, private UI https://index-desk-oracle.tailacb64c.ts.net/. Latest backend release backup: /opt/index-desk/releases/index-tables-20261103T193406Z.
- Deployed: 19 free RSS feeds, richer news Telegram explanations/source links, quota-limited Marketaux supplement, cached NSE EOD context and scheduled briefings in the existing NEWS bot, beginner index alerts with chart/options/guide buttons, and native expandable Telegram tables (index-tables-v1, sendRichMessage). Technical/price bot remains separate from news/context.
- Marketaux is enabled privately. Free adapter uses at most 90 attempts per UTC day with 1000-second spacing; it is not an instant or exhaustive feed. Never print or copy credentials.
- NSE context uses three read-only tools/four queries, with dated EOD breadth/VIX/index and sector context. It is not live news, an options-chain feed or order execution. Initial cloud snapshot was explicitly partial because movers were unavailable. See docs/MARKET_CONTEXT.md and docs/NSE_MCP_REVIEW_20261103.md.
- Latest deploy checks: health OK, news/context workers running, renewal owner true, persistence pending false, source hashes verified and existing environment/data preserved. Native table offline check: six tables, 6378 UTF-8 bytes. This is prior verification, not a fresh check at the next session.
- Last validation: 326 backend tests; prior 85 frontend SSR/render cases and production build passed (existing large-chunk warning). Latest table release was backend-only. Deployed frontend assets remain index-Bs3l11V5.js and index-DOXWNMAY.css.
- Actual Telegram phone rendering/delivery of the new tables and first scheduled context briefing remain unobserved. No synthetic alerts were sent. Observe genuine eligible events and their persisted acknowledgements; do not force test messages. Browser previews are approximations of native Telegram rendering.
- Local commit c0cab86: Add market news, NSE briefings and clearer Telegram index alerts (48 files). Push to origin main FAILED because terminal GitHub authentication is unavailable. Remote is https://github.com/18Rishabh/mlData.git. gh is absent and the connected app could not access the repo. Do not claim pushed or repeatedly retry until authentication changes. After sign-in with repository access, fetch/review remote state and perform a normal push; do not force-push or amend.
- Before this handoff edit, only tracked frontend/dist/index.html remained modified; it was intentionally excluded because generated assets are ignored. This handoff and prompt update are also uncommitted. Inspect and preserve these boundaries; do not blindly stage generated files.
- Git requires per-command -c safe.directory=D:/mlData/mlData in this environment. Do not change global configuration. rg is unavailable; use PowerShell search tools.

First actions: inspect Git status and latest handoff, then verify production health/monitoring/sanitized renewal status read-only if needed. Resume the user's next request. The immediate outstanding publication task is the authenticated GitHub push. Delivery observations remain pending proper market/briefing windows; do not infer them from offline checks.

Cloud is the sole Dhan renewal owner. Real renewal and saved-token restart recovery succeeded on 15 October, including timed operator tests; old September notes claiming renewal was never verified are superseded. Current scheduling health is not proof of future broker acceptance. The local Dhan seed is stale relative to the cloud saved replacement: never overwrite production with it or start a local renewal owner. Preserve the cloud environment and all persistent SQLite data.

Never expose .env contents, private keys or token-bearing URLs. Keep closed-bar, freshness-aware analysis; missing data is not zero. Preserve unrelated work, eligibility rules and alert throttles. Keep the UI beginner-friendly and mobile-friendly. Research/paper trading remains offline research/report viewing, not a live portfolio or evidence of profitability.

Relevant docs: docs/TELEGRAM_INDEX_LAYOUT.md, docs/NEWS_TELEGRAM.md, docs/TELEGRAM_NEWS_UPDATE_20261103.md, docs/MARKET_CONTEXT.md, docs/NSE_MCP_REVIEW_20261103.md, docs/LIVE_NEWS_RESEARCH_20261103.md and docs/LIVE_NEWS_RESEARCH_FOLLOWUP_20261103.md.

Implement and test locally first. Deploy only on a new explicit deployment request, not historical authorization. Distinguish local, tested and deployed behavior. Update docs/SESSION_HANDOFF.md after material work without secrets.

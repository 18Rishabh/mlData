# Project working context

Read docs/SESSION_HANDOFF.md first, then README.md and relevant source.
The handoff is a point-in-time record; verify live state when the task requires it.

- Personal NIFTY/BANKNIFTY/SENSEX analytics; no order execution.
- Never print credentials, .env contents, private keys or token-bearing URLs.
- Cloud owns Dhan token renewal. Preserve its environment and persistent volumes.
- Inspect the dirty working tree; do not reset unrelated work or commit generated files blindly.
- Use closed-bar, freshness-aware analysis; missing data is not zero.
- Keep UI beginner-friendly and usable on mobile.
- Test relevant changes; distinguish local implementation from deployed behavior.
- Update docs/SESSION_HANDOFF.md after material work, without secrets.

Use docs/NEW_CHAT_PROMPT.md when starting a session manually in another assistant.
Keep in context: docs/CONTEXT_AND_USAGE_BEST_PRACTICES.md (usage) and docs/AGENT_INSTRUCTION_ARCHITECTURE.md (instruction layout).
Recorder work follows docs/RECORDER_PHASE0_SPEC.md.

# Agent instruction architecture

How instructions for coding assistants are layered in this project. Keep this in context
when changing `AGENTS.md`, `CLAUDE.md`, skills, hooks or subagents.
Sources: community Claude Code guides, e.g.
https://github.com/shanraisshan/claude-code-best-practice and
https://smartscope.blog/en/generative-ai/claude/claude-code-best-practices-advanced-2026/ (community consensus, not official docs).

## Put each rule in the right mechanism
| If the rule is... | Use | Why |
|---|---|---|
| Must never be broken (secrets, no order placement, no scraping) | Hooks or permissions | Deterministic; CLAUDE.md compliance is advisory |
| Contextual procedure (how to deploy, how to add a Telegram alert) | Skill (`SKILL.md`) | Loads only when relevant; keeps base context small |
| Delegation boundary (what a sub-agent may touch) | Subagent definition | Isolates context and tools |
| Short always-on project facts | `AGENTS.md` / `CLAUDE.md` | Loaded every session, so keep it short |
| Current state and history | `docs/SESSION_HANDOFF.md` | Point-in-time; read by grep, not in full |

## Layers in this repo
1. `AGENTS.md` (root): short, always-on rules and the reading order. Must stay small.
2. `docs/SESSION_HANDOFF.md`: state, deployment facts, what is verified vs not. Append a dated section after material work; never put secrets in it.
3. `docs/NEW_CHAT_PROMPT.md`: paste-in starter for another assistant.
4. `docs/CONTEXT_AND_USAGE_BEST_PRACTICES.md`: how to spend context and usage.
5. Topic docs (`docs/*.md`, `research/`): detail, loaded on demand by name.

## Rules for editing instructions
- Keep always-on files short. Move procedures into skills or topic docs.
- One fact, one home. Link instead of copying.
- Every rule states why, so it can be judged when it conflicts.
- Verify a referenced file, function or flag still exists before relying on it.
- Remove stale instructions when a decision changes; note the change in the handoff.
- Never store credentials, tokens, private keys or token-bearing URLs in any instruction file.

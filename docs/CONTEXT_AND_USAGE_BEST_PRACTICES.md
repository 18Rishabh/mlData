# Context and usage best practices

Keep this file in context when planning a session. Source: Claude usage-limit guidance
(https://support.claude.com/en/articles/9797557-usage-limit-best-practices), summarized
and adapted for this project. Limits change; check Settings > Usage for live numbers.

## Plan before you prompt
- Decide what you need before starting. Combine related questions into one message.
- Give background up front. Be specific: vague prompts cause clarifying round-trips.
- Batch similar tasks into one message. Review the message once before sending.

## Conversation length
- Long conversations consume more usage. Refer back to earlier results instead of repeating them.
- Start a new session when a topic is finished. Carry state via `docs/SESSION_HANDOFF.md`,
  not by re-pasting history.
- Keep tool output small: search with narrow patterns, read line ranges, avoid dumping large
  logs (the handoff alone is ~395 KB; never read it whole — grep its headings and read the last section).

## Prompt and attachment size
- Message length and attachment size both count. Paste only the relevant excerpt, not whole files.
- For coding, give the environment and the exact failing snippet once, in one message.

## Files and reuse
- Reusable documents belong in the repo (`docs/`) or a project, not re-attached each session.
- Cached content that is reused counts less; returning after long inactivity counts it in full.

## Model, effort and tools
- Use the smallest model and effort that fits the task. Use high effort only for design
  or risky changes (for example, recorder schema, risk-score logic).
- Web search, browser and multi-step runs cost more. Use them only when the answer needs fresh data.

## Monitoring
- Check Settings > Usage for the five-hour and weekly bars before starting long work.
- Stop and checkpoint (write the handoff) before a limit is reached, not after.

## Use-case rules for this project
- Coding: state the file, the function and the failing test; avoid whole-repo reads.
- Research: define the question and the source list first; prefer repo docs over web search.
- Ops: never paste secrets or token-bearing URLs (see `AGENTS.md`).

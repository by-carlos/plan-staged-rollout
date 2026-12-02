# work-issue fixtures

Fetched tickets, in the shape an adapter's `fetch` returns, for exercising
`work-issue` and `scripts/work_core.py` without a tracker. Every repo, key,
site and person is a placeholder.

| File | What it exercises |
|---|---|
| `github-act.json` | A GitHub issue with an AI prompt (a block quote ending on how to verify) and board fields. `assess` returns `act`; the base is the repo's default branch. |
| `github-guide.json` | The same issue with no AI prompt. `assess` returns `guide`: an interpretation and a step plan, no branch and no writes. |
| `jira-act.json` | A Jira ticket whose AI prompt names the repository and base branch on labelled lines. `assess` returns `act` with both read from the prompt. |
| `jira-ask.json` | A Jira ticket whose AI prompt names neither. `assess` returns `ask` with `needs_user` listing both; the skill asks before branching. |
| `github-long-thread.json` | A GitHub issue with an AI prompt and an eleven-comment thread holding two decisions, one open question, an answered question and an attachment, for the thread digest. |
| `github-long-thread.digest.json` | A Sonnet subagent's real digest of that thread, made from `tickets/references/thread-digest.md`. `thread-check` passes it. |
| `github-objection.json` | A GitHub issue whose thread holds a settled answer, an unsettled objection that ends on a question and goes against the AI prompt, and an unanswered question. |
| `github-objection.digest.json` | A Sonnet subagent's real digest of that thread: the objection is one `proposals` entry with `against_prompt: true`, not a decision. |
| `status-routed.toml` | A GitHub template with a routed board, a Status field, `[work].status` and a stricter merge command, for `status` and `merge-command`. |
| `status-jira.toml` | A Jira template with `[work].status` and no routing, for `stage-status` (a staged-rollout stage's linked ticket). |

# S<N> — <Stage name>

Issue: <#N, owner/repo#N or an issue URL — or delete this line>

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. The `Issue:` line above is not a flag — it only
records which issue this stage came from (a Jira ticket by its URL). `/stage-run`
prints it and, when the ticket template sets `[work].status`, moves the ticket
when the stage starts and when its PR opens. `/plan-close` writes `Closes <ref>`
(or `Refs`, always `Refs` for Jira) for it into the final PR body. It is
optional; a stage without it runs unchanged. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage <N>`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> <List any extra docs to read for THIS stage, or delete this line.>

## Goal

<One or two sentences: what this stage produces and why the plan needs it.
State the outcome, not the steps. If the outcome is only a finding,
verification or document, name the later stage that consumes it — no
consumer means this stage should not exist on its own.>

## Steps

- [ ] <First concrete step.>
- [ ] <Next step.>
- [ ] <...>

<!-- Checkboxes are the resume mechanism: a session that stops mid-stage marks
the row `doing`, ticks the boxes it finished, and writes a handoff note in the
ledger. Re-running the stage resumes from the first unticked box. -->

## Acceptance

<Checks that prove the stage is done. Each must produce **pasteable evidence**
(a command + its real output, a query result, a screenshot path) that lands in
the ledger notes — "done" means the check ran, not that the model said so.>

- <Check 1 — e.g. `<command>` shows <expected result>.>
- <Check 2.>
- <A pass threshold (a count, a percentage, a time limit) says why that number and whether the check can detect the difference.>

<!-- Optional — a stage that has a cheap check worth running between steps may
add a `Quick check:` line above these checks and label them `Full check:`:

Quick check: `<fast command>` — run after each step; seconds, not minutes.

Full check:

- <The checks above, unchanged.>

Only the Full check is evidence: its output is what lands in the ledger and
what the stage's Acceptance means. A Quick check is a working aid — run it as
often as useful, never paste it into the ledger, never count it as passing the
stage. Delete this comment when the stage has no quick check: the checks stay
unlabeled and the stage behaves exactly as before. -->

## Artifacts

<The files/config/state this stage creates or changes. Note any secrets that
must NOT be committed.>

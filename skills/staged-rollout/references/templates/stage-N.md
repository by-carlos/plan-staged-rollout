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
> decisions, What this plan needs from you, Operating protocol) and this
> stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage <N>`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> <List any extra docs to read for THIS stage, or delete this line.>

## Goal

<One or two sentences: what this stage produces and why the plan needs it.
State the outcome, not the steps. If the outcome is only a finding,
verification or document, name the later stage that consumes it — no
consumer means this stage should not exist on its own.>

Works against: <the fake or test copy this stage uses in place of the live system, and how to start it | no live system | the real system — why no stand-in can exist, and the decision that allows it>

<!-- Keep the line above only in a plan that has a `gate: live` stage, on every
stage before it; delete it otherwise. The `live` stage itself deletes it too:
its Steps name the real system, and the step before the first change to it
asks for the user's yes, even though planning recorded the approval. -->

## Steps

- [ ] <First concrete step.>
- [ ] <Next step.>
- [ ] <...>

<!-- Checkboxes are the resume mechanism: a session that stops mid-stage marks
the row `doing`, ticks the boxes it finished, and writes a handoff note in the
ledger. Re-running the stage resumes from the first unticked box. -->

<!-- Keep the section below only in a plan whose flags line reads
`run: to-end`; delete it otherwise. -->

## Defaults and side-by-sides

Under `run: to-end`, a question the frozen decisions do not settle may take a
default instead of blocking. **Never default** a question on a frozen decision
(or a decision in force), a risk path or a shared contract: that is a block.
Build two variants only when all three hold: the choice is decided by looking,
both fit behind one switch or as two previews, and the cap allows it
(`python3 <plugin>/skills/staged-rollout/scripts/run_review.py cap --plan-dir
.plan`; exit 3 means take a default instead).

Record them in `.plan/defaults/S<N>.md`, written once, never appended to, and
committed with the stage. One heading per decision, every field on one line:

```markdown
## Default: <what was decided>
- Taken: <the default>
- Alternatives: <the other choices>
- Touches: none
- Where to look: <path, command or link>

## Side by side: <what is being chosen>
- A: <short name of the first variant>
- B: <short name of the second>
- Touches: none
- Where to look A: <path, command or link>
- Where to look B: <path, command or link>
- A changes: <what keeping A means>
- B changes: <what keeping B means>
- Recommendation: <which, and why>
- How to answer: <what the operator says or does>
- After the pick: <the follow-up that removes the other variant and the switch>
```

For each side-by-side, also list its `After the pick` follow-up under this
stage's `#### Parked` heading, so it is not lost when `.plan/` is deleted.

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

# run-to-the-end — build ledger

Statuses: `todo → doing → done`, plus `blocked` (waiting on a human or an
external gate — the stage becomes a runbook) and `skipped` (decided against,
one-line reason). Partial completion is a normal, resumable state.

Keep table rows to **ONE line** — detail goes in the notes block below, never
in a table cell. Sessions read the status table plus only the notes blocks of
the stages they `depend` on (the final review stage reads all of it). Update
your stage's row and notes block at the end of every session (Operating
protocol, finish protocol).

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Opt-in flag contract and starting state | blocked | no | 2026-12-19 | preflight: clone has untracked files — see notes |
| S1 Driver continues past blockers | todo | — | — | — |
| S2 Critical class, frozen list and diff check | todo | — | — | — |
| S3 Allow-list launch and queued posts | todo | — | — | — |
| S4 Run-to-end default and whole-run handoff | todo | — | — | — |
| S5 Partial close | todo | — | — | — |
| S6 Issue batches become a plan | todo | — | — | — |
| S7 Tensei run-mode wording | todo | — | — | — |
| S9 WOW critical patterns and final-ask wording | todo | — | — | — |
| S8 Run review file and single final ask | todo | — | — | — |
| S10 Defaults files and side-by-side decision cards | todo | — | — | — |
| S11 Review and one fix round | todo | — | — | — |
| S12 Carry decisions out of .plan/ | todo | — | — | — |
| SF Plan review | todo | — | — | — |

## Stage locations

One row per stage that lives in another repository (PLAN.md's
`## Repositories`), written when the stage starts; `—` in PR means the
stage is in flight. A stage in this repository has no row.

| Stage | Repo | Branch | PR |
|---|---|---|---|

<!-- Keep this section only when PLAN.md has a `## Repositories` table;
delete it from a single-repository plan. Its own `##` section, never under
`## Status`: the status readers stop at the next `##`.

  Stage  — the stage ID alone (`S0`), no name.
  Repo   — a row of `## Repositories`, the same as the stage's `repo` cell.
  Branch — `plan-<slug>-s<N>`, or `plan-<slug>-s<N>-redo-<K>` for a redo
           (the row is updated in place, one row per stage).
  PR     — the stage PR's URL in that repository, into its `plan-<slug>`,
           added when the PR opens; `—` until then.

  Written only by `scripts/multi_repo.py` (`start` adds the row,
  `record-pr` adds the link) and committed on the home `plan-<slug>`.
  Every reader validates a row before using it, and a row that fails is a
  stop, never a guess. -->

## Notes

As-built notes, acceptance evidence, gotchas, handoff notes, parked work. One
block per stage; sessions read only the blocks of their `depends` stages.

### S0 Opt-in flag contract and starting state

**Blocked (2026-12-19, unattended local run, preflight step 0.3).** The main
clone is not clean: seven untracked items sit at the repo root
(`docs/superpowers/` and six loose `*.md` notes — issue reviews, usage
analyses, prompts, `run-to-the-end-options.md`). Preflight never stashes, and
a dirty clone would block the `done` write.

Runbook: move those files out of the clone, commit the ones that belong in
the repo on their own branch, or add them to `.git/info/exclude`; then set
this row back to `todo` (or delete this note) and relaunch S0. Nothing else
was touched; no stage branch or worktree exists.

#### Starting state
_(recorded by S0 before its first change)_

### S1 Driver continues past blockers
_(empty)_

### S2 Critical class, frozen list and diff check
_(empty)_

### S3 Allow-list launch and queued posts
_(empty)_

### S4 Run-to-end default and whole-run handoff
_(empty)_

### S5 Partial close
_(empty)_

### S6 Issue batches become a plan
_(empty)_

### S7 Tensei run-mode wording
_(empty)_

### S9 WOW critical patterns and final-ask wording
_(empty)_

### S8 Run review file and single final ask
_(empty)_

### S10 Defaults files and side-by-side decision cards
_(empty)_

### S11 Review and one fix round
_(empty)_

### S12 Carry decisions out of .plan/
_(empty)_

<!-- One ### S<N> block per stage. Templates for the states you'll hit:

  done      — paste the real acceptance output, then the as-built summary and
              any gotchas the next stage needs to know.
  actuals   — every session on the stage, whatever its outcome, adds one
              `Actuals:` line (`scripts/effortlog.py usage`, its `line` as is);
              `/plan-close` sums them against the estimates. A stage is
              recorded `done` only once `scripts/estimates.py check` passes;
              where `usage` cannot run, an `Actuals waived: <reason>` line
              stands in for the `Actuals:` line.
  artifacts — the finish protocol adds one `Artifacts check:` line
              (`scripts/artifacts_check.py`, its line as is); a record, never
              a gate — the final review judges each `outside` line.
  starting  — only in a plan that changes existing code (Frozen decisions ›
              Starting state): S0's block holds a `#### Starting state`
              heading, filled before S0's first change, never in the status
              table. One `Commit: <sha>` line, then one bullet per check
              command, `` `<command>` — pass | fail | skip ``, each followed
              by the real output tail in a code block (a skip says why it did
              not run). Later stages read it as a record of what already
              failed (PLAN.md, finish protocol); nothing in it is fixed by S0.
              A plan with a `## Repositories` table repeats the block once
              per repository a stage changes, home first, each with its own
              `Commit:` line (PLAN.md, *A stage in another repository*).
  doing     — tick the completed Steps checkboxes in the stage file; write a
              handoff note here (what's left, where to resume).
  blocked   — record exactly what human/external action unblocks it, as a
              runbook the human can follow; no faked progress. Where that row
              and runbook get committed depends on whether the stage branch
              exists yet — see PLAN.md, Operating protocol, "Recording a
              block". A mid-stage block lands on the stage branch, so this
              file's copy on the plan branch keeps reading `doing` and the
              block is recorded in BLOCKED.md instead. Discovered mid-run that
              the stage needs a resource only the local machine has? Use the
              literal reason `needs-local` in the Result cell (or the
              BLOCKED.md section) instead of a generic note — see PLAN.md,
              "Recording a block", "The discovered case".
  skipped   — one-line reason; if this stage owned acceptance/verification
              work nothing else covers, say so here too, so SF sees it.
  parked    — work spotted here that this plan will not do (a shortcut, a
              scope-creep item, a stage left out): one line each under a
              `#### Parked` heading. The finish step adds each as a
              self-contained entry in PARKED.md with `.plan/parked.py
              append`, where the final review sees it (PLAN.md, "Scope
              discipline" and finish step 5). No stage files an issue.
  added     — a stage added after the scaffold opens its notes block with its
              `Added by` line and the scope referee's verdict (PLAN.md,
              "Adding a stage").
-->

### SF Plan review
_(empty)_

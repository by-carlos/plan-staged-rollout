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
| S0 Opt-in flag contract and starting state | done | yes | 2026-12-19 | run flag parsed by run_to_end(); starting state recorded, all pass |
| S1 Driver continues past blockers | doing | yes | 2026-12-19 | to-end runs past blockers; dependents skipped; final state, plan open |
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

#### Starting state

##### home (plan-staged-rollout)

Commit: 124bf899ce1bf269f580022e51e9c6f0c66da421

- `python3 scripts/validate_plugin.py` — pass

  ```
  validate-plugin: OK
  ```

- `python3 -m unittest discover -s scripts/tests` — pass

  ```
  .......
  ----------------------------------------------------------------------
  Ran 7 tests in 0.131s
  
  OK
  ```

- `python3 -m unittest discover -s skills/staged-rollout/tests` — pass

  ```
  .....................................................................multi-repo: STOP · this plan lists other repositories in PLAN.md's `## Repositories`, and /plan-run-cloud does not run multi-repository plans: a cloud session holds one repository only. Run it on this machine with /plan-run-local, or stage by stage with /stage-run.
  ...........................................................................................................................................................................................................................................................................................................................................................................................
  ----------------------------------------------------------------------
  Ran 495 tests in 58.310s
  
  OK
  ```

- `python3 -m unittest discover -s tickets/scripts/tests` — pass

  ```
  .......................................................................................................
  ----------------------------------------------------------------------
  Ran 103 tests in 0.648s
  
  OK
  ```

- `python3 -m unittest discover -s tickets/tests` — pass

  ```
  .................................................................................................................................................................................................................................................
  ----------------------------------------------------------------------
  Ran 241 tests in 1.615s
  
  OK
  ```

- `python3 scripts/check_changelog.py` — pass

  ```
  check-changelog: changelog matches the change
  ```

##### tensei

Commit: b7e4c5688f986c0c2274df1b119315cedbdf3813

- `claude plugin validate .` — pass

  ```
  ℹ Advice (does not change the verdict):
  
    ❯ <worktree>/README.md: This README has no line that installs "tensei" from a marketplace. Add the install line, which works in one step on Claude Code 2.1.275 or later. Validate the folder that holds its marketplace.json to have <owner>/<repo> filled in, and the name its marketplace lists it under.
        /plugin install tensei --marketplace <owner>/<repo>
  
  ✔ Validation passed with warnings
  ```

- `claude plugin test .` — pass

  ```
  (pass) the gate's turn state > counts agent launches per turn, not workflows [0.37ms]
  (pass) the gate's turn state > an answer after a refusal lets launches through until that turn ends [0.43ms]
  
   62 pass
   0 fail
  Ran 62 tests across 5 files. [0.08s]
  ```

- `python tests/check-plugin.py` — pass

  ```
  check-plugin: all invariants hold
  ```

- `python tests/check-changelog.py` — pass

  ```
  check-changelog: changelog matches the change
  ```

- `python tests/check-vendored.py` — pass

  ```
  check-vendored: 2 pinned file(s) match (local copies).
  ```

##### claude-lab

Commit: 9f6f5d1fdaeeebc7175616ef65a29b9c8d59c5ba

- `python3 scripts/validate_plugins.py` — pass

  ```
  validate-plugins: OK
  ```

#### Acceptance evidence

Starting state above lists every command for home, tensei and claude-lab, each with a result and an output tail.

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_run_flag*.py' -v` — pass

  ```
  test_absent_is_off (test_run_flag.RunFlagTest.test_absent_is_off) ... ok
  test_existing_fixtures_unchanged (test_run_flag.RunFlagTest.test_existing_fixtures_unchanged)
  Every fixture plan scaffolded before the flag reads as off and parses as before. ... ok
  test_parse_plan_flags (test_run_flag.RunFlagTest.test_parse_plan_flags) ... ok
  test_to_end_with_merge_auto_is_on (test_run_flag.RunFlagTest.test_to_end_with_merge_auto_is_on) ... ok
  test_to_end_with_merge_manual_is_refused (test_run_flag.RunFlagTest.test_to_end_with_merge_manual_is_refused) ... ok
  test_to_end_without_merge_is_refused (test_run_flag.RunFlagTest.test_to_end_without_merge_is_refused) ... ok
  test_unknown_value_is_refused_and_named (test_run_flag.RunFlagTest.test_unknown_value_is_refused_and_named) ... ok
  test_watch_is_off (test_run_flag.RunFlagTest.test_watch_is_off) ... ok
  
  ----------------------------------------------------------------------
  Ran 8 tests in 0.001s
  
  OK
  ```

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_run_local.py'` — pass

  ```
  ............................................................................................................................................................
  ----------------------------------------------------------------------
  Ran 156 tests in 47.421s
  
  OK
  ```

- `python3 scripts/validate_plugin.py` — pass

  ```
  validate-plugin: OK
  ```

- `python3 scripts/check_changelog.py` — pass

  ```
  check-changelog: changelog matches the change
  ```

- Whole skill suite (not required): `python3 -m unittest discover -s skills/staged-rollout/tests` — pass, 503 tests (495 at the starting state + 8 new).

#### As built

- `plan_run_local.py`: `RUN_VALUES`, `parse_plan_flags(text)` (the `Plan flags:` line as a lower-cased dict; no line = `{}`) and `run_to_end(plan_text) -> bool`. Absent / `run: watch` → `False`; `run: to-end` + `merge: auto` → `True`; `to-end` with any other or no `merge` → `PlanError` naming the missing `merge: auto`; an unknown value → `PlanError` naming it and the valid values.
- Not wired into the driver loop yet: the driver had no plan-flags parsing before this stage, and a new stop status would need `commands/plan-run-local.md` and `docs/reference.md`, outside this stage's Artifacts. S1 (and S2–S4) call `run_to_end(source.read("PLAN.md") or "")` where they need it and turn a `PlanError` into their own stop.
- Docs: `SKILL.md` › Unattended mode gets a *The `run` flag* paragraph; the plan template's flags paragraph defines `run` (absent = `watch`, today's behaviour). The template's example flags line is unchanged: writing `run: to-end` on new plans is S4's.
- `DECISIONS.md` › Running stages: one entry (D-3 / D-13); `CHANGELOG.md`: a new `## [Unreleased]` › Added line.
- Starting state for tensei and claude-lab ran in throwaway detached worktrees of each `origin/plan-run-to-end` (removed after); both clones were on `main`, which differs from the plan branch.

Actuals: 2026-12-19T10:20:40.452Z → 2026-12-19T10:28:04.513Z · 7 min · tokens in=94 out=24813 cache_read=5906993 cache_write=156758 · subagents=0
Artifacts check: match


### S1 Driver continues past blockers

#### Acceptance evidence

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_run_continue*.py' -v` — pass (with the flag the independent stages S2, S4 run after the blocker S0 and the dependents S1, S3 are not started: `RunToEnd.test_the_independent_stages_run_and_the_dependents_do_not`; the no-flag run stops at the blocker: `WithoutTheFlag.test_the_run_stops_at_the_blocker`; the in-flight stage is classed on `--resume`: `ResumeInFlight.test_resume_sets_the_in_flight_stage_aside`)

  ```
  test_a_block_recorded_before_the_run_counts_as_blocked (test_run_continue.Helpers...) ... ok
  test_dependents_reach_through_other_stages (test_run_continue.Helpers...) ... ok
  test_final_state_lists_done_blocked_and_not_run (test_run_continue.Helpers...) ... ok
  test_next_carries_the_notice (test_run_continue.NextReportsTheFlag...) ... ok
  test_next_without_the_flag_has_none (test_run_continue.NextReportsTheFlag...) ... ok
  test_a_branch_at_the_plan_tip_is_not_in_flight (test_run_continue.ResumeInFlight...) ... ok
  test_a_run_without_resume_does_not_class_it (test_run_continue.ResumeInFlight...) ... ok
  test_a_stage_named_by_resume_runs_as_asked (test_run_continue.ResumeInFlight...) ... ok
  test_resume_sets_the_in_flight_stage_aside (test_run_continue.ResumeInFlight...) ... ok
  test_a_bad_run_value_stops_before_any_stage (test_run_continue.RunToEnd...) ... ok
  test_no_blocker_ends_as_before (test_run_continue.RunToEnd...) ... ok
  test_the_independent_stages_run_and_the_dependents_do_not (test_run_continue.RunToEnd...) ... ok
  test_the_start_notice_says_to_keep_the_machine_awake (test_run_continue.RunToEnd...) ... ok
  test_the_run_stops_at_the_blocker (test_run_continue.WithoutTheFlag...) ... ok

  ----------------------------------------------------------------------
  Ran 14 tests in 4.003s

  OK
  ```

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_run_local.py'` — pass

  ```
  ----------------------------------------------------------------------
  Ran 156 tests in 47.436s

  OK
  ```

- `python3 scripts/validate_plugin.py` — pass

  ```
  validate-plugin: OK
  ```

- `python3 scripts/check_changelog.py` — pass

  ```
  check-changelog: changelog matches the change
  ```

- Wider (not required): whole skill suite 517 tests OK (503 after S0 + 14 new); `scripts/tests` OK.

#### As built

- `plan_run_local.py`: `BLOCKER_OUTCOMES`, `AWAKE_NOTICE`, `dependents(stages, ids)` (transitive), `final_state(stages, ledger, blocked, blockers)` → `{"done", "blocked", "not_run", "plan_open": True}` and `final_text(final)`. The driver reads `run_to_end()` once after the repo check (`PlanError` → `STATUS: bad-plan-flag`, nothing started).
- Under the flag, `Driver.stop_stage()` routes `stage-blocked`, `stage-stopped`, `stage-dead` and `stage-location` to `Driver.block()` (status file `blockers`, events line `S<N> set aside (<outcome>)…`) instead of `halt()`; the loop skips `dependents()` of every blocker. `launch-mismatch`, limit stops, `git-timeout`, `bad-index`, `branch-changed` and the usage gate stay stops in both modes.
- End: with blockers the run ends `STATUS: run-blocked · … done: …; blocked: …; not run: S1 (waits on S0), …; the plan stays open. … (`driver run --resume`) to carry on`. Every to-end finish writes `final` to the status file (S5 and S8 read it); a stop that ends a run with blockers appends the same summary. No blockers: `plan-complete` / `gated` / `waiting` as before, plus `final`.
- `--resume` may now be given bare (`nargs="?"`). Under the flag, any `--resume` first runs `class_in_flight()`: every unfinished stage whose stage branch's sha differs from the plan branch tip, and that `--resume` does not name, becomes an `in-flight` blocker. No `gh` call: an open PR always has its branch.
- `next` gains `run_to_end` and `notice` (the keep-the-machine-awake line); the run writes the notice to `events.log` and the status file.
- Concurrency untouched (`next_to_start`, ramp-up, room check, live-sibling rule).
- `DECISIONS.md` › Running stages still says "when a stage needs a person nothing more starts" without the to-end exception; D-6 here is the authority and the decision-carry stage (S12) carries it.

Actuals: 2026-12-19T10:31:04.139Z → 2026-12-19T10:39:01.017Z · 8 min · tokens in=86 out=36356 cache_read=5648571 cache_write=174625 · subagents=0
Artifacts check: match

#### Parked

- `commands/plan-run-local.md` and `docs/reference.md` do not yet name the new `run-blocked` and `bad-plan-flag` STATUS values, the status file's `final`/`blockers`, `next`'s `notice`, or bare `driver run --resume`; no stage of this plan has those files in its Artifacts.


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

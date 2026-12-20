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
| S1 Driver continues past blockers | done | yes | 2026-12-19 | to-end runs past blockers; dependents skipped; final state, plan open |
| S2 Critical class, frozen list and diff check | done | yes | 2026-12-19 | critical list frozen and diff-checked; driver merges stage PRs under run: to-end |
| S3 Allow-list launch and queued posts | done | yes | 2026-12-20 | to-end sessions launch on an allow list; adapter writes queued, own targets only |
| S4 Run-to-end default and whole-run handoff | done | yes | 2026-12-20 | creation question writes run flag; to-end handoffs offer plan-run-local; no-run wording unchanged |
| S5 Partial close | done | yes | 2026-12-20 | explicit /plan-close closes a stopped run-to-end plan partially; carried rows parked |
| S6 Issue batches become a plan | done | yes | 2026-12-20 | issue references become one run-to-end plan; maintainer-only, blocks order, prompt snapshots hashed |
| S7 Tensei run-mode wording | done | yes | 2026-12-20 | run-mode bullet in Tensei's output style: queued actions asked once at run end; critical units still stop |
| S9 WOW critical patterns and final-ask wording | done | yes | 2026-12-20 | claude-lab PR 437 merged: `Critical:` line and the run's final-ask wording in the wow reference docs |
| S8 Run review file and single final ask | done | yes | 2026-12-20 | run review regenerated per unit; driver runs closeout; one Merge? per repository; queue after yes |
| S10 Defaults files and side-by-side decision cards | done | yes | 2026-12-20 | defaults files and side-by-side decision cards in the run review; build-both cap; cold-read SF step |
| S11 Review and one fix round | done | yes | 2026-12-20 | findings sorted; one fix round capped at 5; second review raises only; SF texts scoped to run: to-end |
| S12 Carry decisions out of .plan/ | done | yes | 2026-12-20 | run-to-end decisions carried into DECISIONS.md; 21-row decision map in ledger notes |
| SF Plan review | done | yes | 2026-12-20 | loose ends sorted; 14-issue parked set proposed; decisions confirmed; README run-to-end section |

## Stage locations

One row per stage that lives in another repository (PLAN.md's
`## Repositories`), written when the stage starts; `—` in PR means the
stage is in flight. A stage in this repository has no row.

| Stage | Repo | Branch | PR |
|---|---|---|---|
| S7 | tensei | plan-run-to-end-s7 | https://github.com/by-carlos/tensei/pull/41 |
| S9 | claude-lab | plan-run-to-end-s9 | https://github.com/by-carlos/claude-lab/pull/437 |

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

## Closeout PRs

One row per other repository whose plan branch has a PR into its default
branch, written by `/plan-close`. The home repository's PR is the one from
this branch and has no row.

| Repo | PR |
|---|---|
| tensei | https://github.com/by-carlos/tensei/pull/44 |
| claude-lab | https://github.com/by-carlos/claude-lab/pull/439 |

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

#### Acceptance

Commit: ab226db89427d49f70cc0ff1ec050c0f56b12679 (after the re-sync with S1; replaces the first run's evidence)

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_critical_class*.py'` — pass

  ```
  ..........................
  ----------------------------------------------------------------------
  Ran 26 tests in 0.936s

  OK
  ```

  Covers: a critical stage (gate `live`) is never started; an unclear stage (gate `auto`, Artifacts on `.github/workflows/ci.yml`) is named in the start notice, in `next`'s `critical` key and not started; a diff touching a frozen path (`billing/` from a repository `Critical:` line) is not merged, its PR stays open and the stage is parked with one result line naming the path; a clean diff is squash-merged by the driver with `--match-head-commit`; red checks leave the PR unmerged; the list ignores a moved default branch and `--resume` rebuilds it from the anchor (a fresh run re-anchors); a rename out of, a delete of and a symlink replacing a critical file each match (`D`, `D`, `T`), and a mode change (`M`); agent-control paths match; a plan without `run: to-end` makes no `gh` call and no anchor.

- `python3 -m unittest discover -s skills/staged-rollout/tests` — pass

  ```
  Ran 543 tests in 64.541s

  OK
  ```

  503 at S0's finish + S1's 14 + 26 new.

- `python3 scripts/validate_plugin.py` — pass

  ```
  validate-plugin: OK
  ```

- `python3 scripts/check_changelog.py` — pass

  ```
  check-changelog: changelog matches the change
  ```

#### As built

- `critical_paths.py` (new, standard library): `parse_risk_paths()` reads the backticked patterns of `risk-paths.md`'s *The areas* (risk), *Agent control* (agent) and the *Never a risk path* bullet (exclusions, applied to risk areas only); `critical_lines()` / `line_patterns()` read `Critical:` lines; `anchor()` records the default branch's commit plus the plugin's, the plan's and the owner's sources as text; `rebuild()` builds the list from that record, reading the repository's root `CLAUDE.md` at the anchored commit; `classify(gate, paths, frozen)` → `standard` / `critical` / `unclear`; `check_diff()` runs `git diff --no-renames --name-status -z <merge-base> <head>`.
- `Critical:` line sources: the plan's `PLAN.md`, the repository's root `CLAUDE.md` on the default branch, the owner's user-level `CLAUDE.md` (`$CLAUDE_CONFIG_DIR/CLAUDE.md`, else `~/.claude/CLAUDE.md`). Format in `risk-paths.md` › *The critical list of a run*. **S9:** the owner's patterns reach a run only from a `Critical:` line in the user-level `CLAUDE.md`; a line only in `approval-policy.md` is documentation, not read.
- `plan_run_local.py` under `run: to-end` only: `freeze()` at start (anchor `critical.json` beside the status file; reused on `--resume`, new on a fresh run) writes the start notice as an events line and `state["critical"]`; `screen()` drops non-standard candidates each loop (start-notice ones join `gated` as `human`, ones unclear mid-run are parked); `land()` after a `stage-stopped` + pushed outcome finds the open stage PR (`gh pr list --head`), checks the head equals the pushed tip, rebuilds the list from the anchor, runs the diff check, waits for required checks (`gh pr view` `mergeStateStatus`, up to 30 min) and runs `gh pr merge <N> --squash --match-head-commit <sha>`. Merged stages read `done` to the scheduler in memory; the row itself is recorded by the next preflight's self-healing (no driver ledger write). `next` gains a `critical` key and drops unclear stages from `runnable`. New stop statuses: `bad-plan-flag`, `critical-list`.
- Without the flag, the loop is untouched (no `gh` call, no anchor); the existing driver tests pass unchanged.
- After the re-sync with S1, a stage file that cannot be read declares no paths, so its gate alone classes it (S1's fixture plans have no stage files; D-4 classes by gate, and the diff check still guards the merge).

#### Handoff notes for later stages

- **S3:** until S3's allow list lands, nothing stops a `run: to-end` session from merging its own stage PR as `merge: auto` tells it; such a stage ends `done` and the driver never diff-checks it. S3's denial of the merge command is what makes "the session never merges" hold.
- **S1 (merged first; re-synced here):** a diff-check match, and a unit found unclear mid-run, is parked *and* set aside as an S1 blocker (status `parked`), so its dependents never start and S1's final state lists it; a refused or failed driver merge is set aside through `stop_stage()` (a blocker under `run: to-end`). The freeze runs before S1's awake notice and `--resume` in-flight classing.
- **S5 / S8:** the critical-row state lives in the status file: `state["critical"]` (anchor, commit, unclear list, notice), `state["parked"]` (`id`, `why`, and for a diff match `pr` and `path`), and each stage record's `diff_check` line and `outcome` (`merged`, `parked`).
- **S6 / S11:** `critical_paths.classify(gate, paths, frozen)` and `check_diff()` are the entry points; build `frozen` with `rebuild(repo, load_anchor(<state dir>/critical.json))`.
- The start notice is not yet shown by `/plan-run-local`'s orchestrator wording (`commands/plan-run-local.md` is outside this stage): it is in `next`'s output and the events file.

Actuals: 2026-12-19T10:32:05.321Z → 2026-12-19T10:49:42.307Z · 18 min · tokens in=152 out=85236 cache_read=13060259 cache_write=233657 · subagents=0
Artifacts check: match

#### Parked

- A stage in another repository under `run: to-end` is not diff-checked or merged by the driver; it halts `stage-stopped` as today. Extending `land()` to the sibling clone and its `Critical:` sources needs its own change.
- A redo branch (`plan-<slug>-s<N>-redo-<K>`) is not looked up by `land()`; a redo under `run: to-end` halts `stage-stopped` instead of being merged.
- `/plan-run-local`'s orchestrator does not yet print the start notice's unclear units before the start yes; `commands/plan-run-local.md` needs a line reading `next`'s `critical` key.

### S3 Allow-list launch and queued posts

#### Acceptance evidence

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_allow_list*.py'` — pass

  ```
  ..................
  ----------------------------------------------------------------------
  Ran 18 tests in 0.022s

  OK

  under run: to-end: --permission-mode dontAsk --setting-sources  --plugin-dir <plugin root> --allowedTools Read Edit Write Glob Grep NotebookEdit TodoWrite Skill Agent Bash(git *) Bash(python3 *) Bash(python *) Bash(gh pr view *) Bash(gh pr list *) Bash(gh pr checks *) Bash(gh pr diff *) Bash(gh issue view *) Bash(gh issue list *) Bash(gh auth status *) Bash(gh repo view *) Bash(ls *) Bash(cat *) Bash(head *) Bash(tail *) Bash(wc *) Bash(grep *) Bash(sort *) Bash(diff *) Bash(mkdir *) --strict-mcp-config --mcp-config {"mcpServers":{}}

  without the flag: --permission-mode auto
  ```

  (`--setting-sources` is followed by an empty argument; the plugin root path is redacted.)

- Headless denied-post check — pass: a `dontAsk` session launched with the
  driver's to-end arguments was refused both `gh issue comment` and a
  `gh api` POST comment (two permission denials, confirmed in the session's
  stream). The first attempt, with the three D-5 flags only, failed: a
  user-level allow rule let `gh issue comment` run; fixed by loading no
  settings file (D-5 amendment). A follow-up run confirmed `git`, `python3`
  and `gh pr list` still run under the list.
- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_run_local.py'` — pass

  ```
  ----------------------------------------------------------------------
  Ran 156 tests in 49.009s

  OK
  ```

- `python3 -m unittest discover -s tickets/scripts/tests` — pass

  ```
  ----------------------------------------------------------------------
  Ran 103 tests in 0.674s

  OK
  ```

- `python3 scripts/validate_plugin.py` — pass: `validate-plugin: OK`
- `python3 scripts/check_changelog.py` — pass: `check-changelog: changelog matches the change`
- Whole skill suite (regression, not an Acceptance line) — pass: `Ran 572 tests`, `OK`.
- Evidence above is from the result after merging the partial close stage (S5) into this branch.

Token-format scan (D-16) — `token-scan: pass · 3 files, no token format found` (this notes block, the PR body, the stage diff). This stage produced no queue to scan.

Actuals: 2026-12-19T14:41:01.968Z → 2026-12-19T14:54:40.831Z · 14 min · tokens in=150 out=63092 cache_read=11969435 cache_write=219628 · subagents=0

Artifacts check: outside: commands/stage-run.md

`commands/stage-run.md` gained `--moment <on_start|on_pr>` on its two GitHub
adapter calls, so the `on_start` pair is sent under the run marker and the
`on_pr` pair queued; without it every status write would queue.

#### For later stages

- S8: the queue is `queue.jsonl` in the driver's state folder (the status
  file's folder); each line has `unit`, `target`, `op`, `text`, `moment`,
  `argv`, `files`, `queued`. Refused items are in the status file's
  `queue_refused` and the events file. `queue_entry()` refuses any item with
  no existing issue or PR number, so closeout's parked-issue filing (D-5)
  needs its own route into the queue.
- S6: sessions launched by the driver under `run: to-end` already get the
  allow list; nothing to add for the launch itself.

#### Parked

- The allow list names only `git`, `python3` and read-only `gh` and shell
  commands; a repository whose checks need another tool (npm, dotnet, make)
  cannot run them in a to-end session, and there is no way to add one.
- `Bash(python3 *)` and `Bash(git *)` can start any program (a script, a git
  alias), so the list is not airtight against a session that tries; the
  adapters' queue is what holds for ticket writes.

### S4 Run-to-end default and whole-run handoff

#### Acceptance evidence

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_whole_run_handoff*.py' -v` — pass

  ```
  test_creation_question_is_asked_once_in_the_batch (test_whole_run_handoff.BootstrapTest.test_creation_question_is_asked_once_in_the_batch) ... ok
  test_example_flags_line_runs_to_the_end (test_whole_run_handoff.BootstrapTest.test_example_flags_line_runs_to_the_end) ... ok
  test_no_run_entry_keeps_todays_wording (test_whole_run_handoff.BootstrapTest.test_no_run_entry_keeps_todays_wording) ... ok
  test_to_end_announcement_offers_the_whole_run (test_whole_run_handoff.BootstrapTest.test_to_end_announcement_offers_the_whole_run) ... ok
  test_documented (test_whole_run_handoff.SkillTest.test_documented) ... ok
  test_to_end_announcement_offers_the_whole_run (test_whole_run_handoff.StageEndTest.test_to_end_announcement_offers_the_whole_run) ... ok
  test_without_the_flag_nothing_else_names_the_whole_run (test_whole_run_handoff.StageEndTest.test_without_the_flag_nothing_else_names_the_whole_run) ... ok

  ----------------------------------------------------------------------
  Ran 7 tests in 0.005s

  OK
  ```

- `python3 -m unittest discover -s skills/staged-rollout/tests` — pass

  ```
  ----------------------------------------------------------------------
  Ran 550 tests in 65.727s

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

#### As built

- `commands/plan-stages.md`: step 3 asks *"Watch each stage, or run to the end (default)?"* in the one batch (unanswered = `to-end`); step 5 writes `run: to-end` (always with `merge: auto`) or `run: watch` first on the flags line; the example line now reads `` `run: to-end` · `merge: auto` · … ``; step 6's scaffold list names `run`.
- `commands/plan-stages.md` step 11: two bullets. `run: to-end` — `/plan-staged-rollout:plan-run-local` printed and as one more card (title "Run plan-<slug> to the end", model/effort from `plan-run-local.md`'s *Launch hint*), first and starting the run right away when wave 0 has no `human`/`live` stage, else after that stage's card; the cloud runner is not offered. No `run` entry or `run: watch` — the old sentence, word for word.
- `commands/stage-run.md` step 7: a new bullet, *The whole run, in a `run: to-end` plan*, adds the printed command and a card next to the next-stage chips; nothing under `--unattended` (the runner goes on by itself); no offer without the flag.
- `SKILL.md` › Unattended mode: paragraph *A new plan runs to the end unless its author chooses to watch.* `CHANGELOG.md`: one `[Unreleased]` › Added line.
- `tests/test_whole_run_handoff.py`: checks the wording per section (step bodies located by heading), feeds the example flags line to `run_to_end()`, and pins today's bootstrap sentence verbatim.
- Not changed: the PLAN.md template's example flags line (`references/templates/PLAN.md`, outside this stage's Artifacts) still lacks `run`; bootstrap writes the line from step 5, so new plans get it regardless.

#### Resumed 2026-12-20

- The first run (local driver, `--unattended --runner local`) opened PR #451 with green checks and left the merge to the driver, as S2's docs describe for `run: to-end`. The driver that ran was the installed plugin 0.26.0, which has no `land()` merge step, so it recorded `stage-stopped` and exited the run. S3 and S5 merged meanwhile and the PR went `CONFLICTING`.
- Resumed attended: merged `origin/plan-run-to-end` into the stage branch; conflicts in `CHANGELOG.md`, `SKILL.md` and this ledger were additive and kept both sides. Re-ran all four acceptance commands on the merged tree: all pass (full suite: 579 tests, OK).

Actuals: 2026-12-19T14:42:03.054Z → 2026-12-19T14:46:46.878Z · 5 min · tokens in=102 out=22307 cache_read=5311251 cache_write=111935 · subagents=0
Artifacts check: match
Actuals: 2026-12-19T21:41:35.051Z → 2026-12-19T21:45:18.149Z · 4 min · tokens in=54 out=13555 cache_read=2646768 cache_write=124244 · subagents=0

#### Parked

- Whole-run handoff for VS Code (D-17): the desktop-app card has no VS Code counterpart; a route (for example a mod that offers `/plan-staged-rollout:plan-run-local` at a stage's end) is unverified and was not built. Parked by S4 as follow-up work, not a stage of this plan.

### S5 Partial close

#### Acceptance evidence

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_partial_close*.py' -v` — pass (the stopped run stays open: `StoppedRunStaysOpen.test_the_stopped_run_is_not_closed`; the explicit close of the flagged fixture plan with one blocked stage closes partially and its blocked row is a parked entry: `ExplicitClose.test_the_blocked_row_becomes_a_parked_entry_and_the_plan_closes_partially`; the unflagged plan is refused: `Gate.test_the_unflagged_plan_is_refused_as_today`, `ExplicitClose.test_the_unflagged_plan_is_refused`)

  ```
  test_a_refused_append_writes_nothing ... ok
  test_the_blocked_row_becomes_a_parked_entry_and_the_plan_closes_partially ... ok
  test_the_unflagged_plan_is_refused ... ok
  test_a_blocked_md_section_counts_as_blocked ... ok
  test_a_critical_stage_is_carried_over ... ok
  test_a_finished_plan_closes_in_full ... ok
  test_a_runnable_stage_is_refused ... ok
  test_the_flagged_plan_with_one_blocked_stage_closes_partially ... ok
  test_the_unflagged_plan_is_refused_as_today ... ok
  test_a_finished_run_says_it_is_ready ... ok
  test_the_stopped_run_is_not_closed ... ok

  ----------------------------------------------------------------------
  Ran 11 tests in 1.353s

  OK
  ```

- `python3 -m unittest discover -s skills/staged-rollout/tests` — pass

  ```
  Ran 554 tests in 66.830s

  OK
  ```

  543 at S2's finish + 11 new.

- `python3 scripts/validate_plugin.py` — pass

  ```
  validate-plugin: OK
  ```

- `python3 scripts/check_changelog.py` — pass

  ```
  check-changelog: changelog matches the change
  ```

#### As built

- `plan_run_local.py`: `close_gate(plan_text, ledger_text, blocked_text)` → `verdict` `close` / `partial` / `refused`, plus `partial`, `carried` (`id`, `name`, `status`, `why`), `pending`, `to_carry`. Under `run: to-end`, roots are `blocked` rows or BLOCKED.md sections, and `todo` rows whose gate is not `auto`/`local` (critical); `dependents()` of those (never `SF`) are carried too. Order: blocked, critical, then the not-run ones (`why`: `blocked: …`, `critical: gate …`, `not run: waits on …`). A stage still runnable or `doing` with no block → `refused`; only `SF` left → `refused` (run it). No flag → `refused` as today.
- `close-gate --repo . [--apply] [--date]` subcommand (exit 0 close/partial, 1 refused, 2 failure). `--apply` writes the parked entries through `parked.py append` (the plan's `.plan/parked.py`, else the sibling script; a refusal writes nothing), then `carry_rows()` records each row `skipped` · `no` · date · `carried over (<why>)`. After `SF` runs, the gate reads `close` with `partial: true` from those Result cells — that is the plan's partial state.
- Stopped state for S8: `final_state()` adds `close`: `CLOSE_EXPLICIT` when anything is blocked or not run, else `ready`; the `run-blocked` STATUS line also names the explicit partial close. The driver never starts closeout (unchanged).
- `commands/plan-close.md` step 2: *Partial close* (attended only; `--unattended` is a hard stop), ask once with carried rows first, `--apply`, commit, then `SF` over the done subset, then `/plan-close` again; carried rows' BLOCKED.md section, open PR and pushed unmerged worktree are named, not gate failures. `SKILL.md`: Closeout paragraph and an *Unattended mode* table row.

#### Handoff notes for later stages

- **S8:** read `state["final"]["close"]` for the stopped-run state; the close gate's JSON (`carried` first, `partial`) is what the run review's blocker list and the final PR body can reuse. `commands/plan-close.md` says the PR body, end announcement and parked set name the plan "partially closed" with carried rows first; the wording of that PR body section is S8's.
- **S12:** `DECISIONS.md` › Planning flow still says closeout refuses until every row is `done`/`skipped`; D-6 here is the authority for the partial-close exception.

Actuals: 2026-12-19T14:43:04.250Z → 2026-12-19T14:49:41.569Z · 7 min · tokens in=100 out=36548 cache_read=6603320 cache_write=160901 · subagents=0
Artifacts check: match

### S6 Issue batches become a plan

#### Acceptance evidence

Commit: c9c36183552a36b53e99862debe0c7f32331f4f8

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_issue_batch*.py'` — pass. The five cases: three issues become three stages in blocks order (`ThreeIssuesInBlocksOrder.test_three_issues_become_three_stages_in_blocks_order`); a foreign-authored issue is skipped (`ForeignAuthorSkipped.test_a_foreign_authored_issue_is_skipped_with_the_reason`); a changed snapshot hash is parked (`ChangedIssueParked.test_an_issue_whose_snapshot_hash_changed_is_parked`); `Issue:` lines give three `Closes` lines (`ClosesLines.test_issue_lines_give_three_closes_lines`); a `squash-rule` repository gets squash (`FinalMerge.test_a_squash_rule_repository_gets_squash`). Plus Jira refusal, cycle refusal, critical-path gating and the `ask` stop.

  ```
  ----------------------------------------------------------------------
  Ran 18 tests in 0.006s

  OK
  ```

- `python3 -m unittest discover -s tickets/scripts/tests` — pass

  ```
  Ran 103 tests in 0.607s

  OK
  ```

- `python3 -m unittest discover -s tickets/tests` — pass

  ```
  Ran 241 tests in 1.512s

  OK
  ```

- `python3 scripts/validate_plugin.py` — pass: `validate-plugin: OK`
- `python3 scripts/check_changelog.py` — pass: `check-changelog: changelog matches the change`
- Whole skill suite (regression, not an Acceptance line) — pass: `Ran 597 tests`, `OK` (579 after S4 + 18 new).
- Read-only smoke run of `build` against three real issues of this repository — pass: one kept, one skipped for having no AI prompt section (confirmed by reading its headings), one skipped as authored by another account; `final-merge: merge`.

#### As built

- `skills/staged-rollout/scripts/issue_batch.py` (new, standard library plus the plugin's own modules). `build --repo --issue ... --out <scratch>` reads each issue through `github_adapter.py fetch`, keeps issues whose author is the maintainer (`--maintainer`, default the signed-in `gh` login) and that are open with an AI prompt; others go to `skipped` with the reason. Order: blocks links (inward `blocks` = blocker), stable on the given order, cycle refused; blockers outside the batch are reported, not stages. Each stage file carries `Issue: owner/repo#N`, the AI prompt verbatim inside a tilde fence longer than any tilde run in it, and `Snapshot: sha256 <hash> · issue updated <updatedAt> · taken <time>`; its quote block says to work from the snapshot and never fetch issue text. Model/effort from the prompt's `Proposed model/effort:` line (`work_core.prompt_tier`), else sonnet/medium; estimate `—`.
- Class: `critical_paths.classify("auto", <backticked paths in the prompt>, frozen)`, frozen built by `anchor()` + `rebuild()` on `--clone`; `unclear` or `critical` is written as gate `human`.
- `final-merge`: `final_merge.decide(settings, rules)` verbatim (`--repo-json`/`--rules-json`, else two `gh api` calls); `ask` exits 3. Flags line: `run: to-end` · `merge: auto` · `plan-dir: delete` · `final-merge: <word>`. Outputs: stage files, `index.md` (rows + flags line), `batch.json`.
- `check --plan-dir .plan [--park]`: re-fetches each snapshotted stage's issue, compares hashes, reports `parked`; `--park` appends a PARKED entry through `parked.cmd_append`; exit 1 when any changed.
- Non-GitHub references: a Jira key or `/browse/` URL is refused naming Jira as out of scope; another repository's issue is refused (one batch, one repository).
- `github_adapter.py fetch` now asks for `updatedAt` and returns `updated_at`; `tickets/references/adapter-contract.md` says so (outside this stage's Artifacts: the contract names every field `fetch` returns).
- Docs: `commands/plan-stages.md` gains *Issue batches* above the steps (what changes in steps 2–6 and the pre-run check); `SKILL.md` gains *Issue batches* after *Linking a stage to its issue*; `CHANGELOG.md` one `[Unreleased]` › Added line.

Actuals: 2026-12-19T21:59:46.496Z → 2026-12-19T22:08:04.385Z · 8 min · tokens in=108 out=44011 cache_read=7369886 cache_write=147636 · subagents=0
Artifacts check: outside: tickets/references/adapter-contract.md

#### Parked

- The local driver (`plan_run_local.py`) does not run `issue_batch.py check` itself before a run starts or resumes; parking a changed issue relies on the orchestrator running it as `commands/plan-stages.md` says. A driver step would make it hold for a run nobody watches.
- An issue batch covers one repository; issues from several repositories in one batch (a multi-repository plan) are refused rather than built.

### S7 Tensei run-mode wording

#### Acceptance evidence

Commit (tensei): a6e60b85e3d83915f8e0d4f0a49c5758baefc467 · PR https://github.com/by-carlos/tensei/pull/41

- `python tests/check-plugin.py` — pass: `check-plugin: all invariants hold`
- `python tests/check-changelog.py` — pass: `check-changelog: changelog matches the change`
- `python tests/check-vendored.py` — pass: `check-vendored: 2 pinned file(s) match (local copies).`
- `claude plugin validate .` — pass: `✔ Validation passed with warnings` (CLAUDE.md at root, no icon; not from this change)
- `claude plugin test .` — pass: `62 pass · 0 fail · Ran 62 tests across 5 files`
- `git diff origin/plan-run-to-end -- output-styles/tensei.md` — pass: 7 added lines (the run-mode bullet), nothing else changed
- `grep -n "run" DECISIONS.md` — pass: new "Runs" entry at line 134

Actuals: 2026-12-19T21:56:59.310Z → 2026-12-19T21:58:37.746Z · 2 min · tokens in=46 out=11775 cache_read=2441885 cache_write=98232 · subagents=0
Artifacts check: match

### S9 WOW critical patterns and final-ask wording

#### Acceptance

claude-lab, branch `plan-run-to-end-s9`, PR https://github.com/by-carlos/claude-lab/pull/437

- `python3 scripts/validate_plugins.py` — pass: `validate-plugins: OK`
- `git diff origin/plan-run-to-end --stat` — pass, the three artifacts and no hook file:

  ```
   CHANGELOG.md                                    |  7 +++++++
   plugins/carlos/wow/reference/approval-policy.md | 21 +++++++++++++++++++++
   plugins/carlos/wow/reference/git-workflow.md    | 23 +++++++++++++++++++++++
   3 files changed, 51 insertions(+)
  ```

- `grep -n "Critical:" …/approval-policy.md` — pass: line 283 is the owner's pattern line
- `grep -n "post as listed" …/git-workflow.md` — pass: line 374
- changelog rule — pass: `CHANGELOG.md` gains 7 lines in the diff. No PR checks ran (the workflows trigger on PRs into `main`).
- `critical_paths.line_patterns` reads all 15 patterns from the line.

Actuals: 2026-12-20T01:21:05.150Z → 2026-12-20T01:22:30.636Z · 1 min · tokens in=34 out=11034 cache_read=1643475 cache_write=122336 · subagents=0
Artifacts check: match

#### Parked

- The new `Critical:` line sits in claude-lab's `approval-policy.md`, which no run reads: until it is also in the wow payload's user-level `CLAUDE.md` (or a repository's or plan's), Carlos's own patterns do not apply to a run.
- The wow payload's `CLAUDE.md` digest says no `Merge?` dialog comes before the guard's prompt; a run's final ask is an `AskUserQuestion` (D-7), now stated in `git-workflow.md` as the exception but not in the digest.

### S8 Run review file and single final ask

#### Acceptance evidence

`python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_run_review*.py' -v`

```
test_a_process_killed_mid_write_leaves_the_previous_file (AtomicWrite) ... ok
test_a_stopped_run_starts_no_closeout (CloseoutRunsByItself) ... ok
test_closeout_runs_once_after_the_final_review (CloseoutRunsByItself) ... ok
test_the_hint_comes_from_plan_close (CloseoutRunsByItself) ... ok
test_a_watch_plan_writes_no_review (DriverReview) ... ok
test_blockers_come_first_and_a_stopped_run_offers_no_merge (DriverReview) ... ok
test_regenerated_after_every_unit (DriverReview) ... ok
test_exactly_one_merge_ask_per_repository (OneAskPerRepository) ... ok
test_queued_posts_go_with_their_repository_in_full (OneAskPerRepository) ... ok
test_a_sibling_push_in_between_is_built_on (Publish) ... ok
test_commit_and_push_without_touching_the_clone (Publish) ... ok
test_asks_command_reads_the_final_state (QueueExecutor) ... ok
test_queue_survives_closeout_and_posts_only_after_the_yes (QueueExecutor) ... ok
test_the_command_refuses_to_post_without_a_yes (QueueExecutor) ... ok
test_a_later_section_registers_without_editing_others (Render) ... ok
test_blockers_first_with_where_to_look_and_resume (Render) ... ok
test_header_and_d7_order (Render) ... ok
test_not_verified_and_queued_full_text (Render) ... ok
Ran 18 tests in 3.465s
OK
```

`python3 -m unittest discover -s skills/staged-rollout/tests`

```
Ran 615 tests in 69.099s
OK
```

`python3 scripts/validate_plugin.py` / `python3 scripts/check_changelog.py`

```
validate-plugin: OK
check-changelog: changelog matches the change
```

#### As built

- `run_review.py` (new, standard library): `ORDER` holds D-7's seven section keys; `@section(key)` registers one function per section, and `render()` writes the `RUN:` / `UPDATED` header, then each registered section in `ORDER`. S8 registers `blockers` (each with a where-to-look line, then the resume command and the partial-close route), `built`, `not_verified` and `queued_posts` (full text). `write_atomic()` is temp file + fsync + rename. `publish()` commits the file onto `origin/<plan branch>` with a private index (`read-tree`, `update-index`, `write-tree`, `commit-tree`) and pushes; a rejected push is rebuilt on the new tip, 3 tries; `unchanged` when the blob is already there. `final_asks()` gives one `Merge?` per repository (`## Repositories` rows, `home` last) on a complete run, none on a stopped one; `post_queue()` / `post` is the queue executor.
- `plan_run_local.py`: `parse_ledger` rows gain `verified`. Under `run: to-end`, `Driver.review()` runs after every unit (in `conclude`) and at `finish`: the state-folder file, the token scan (`token_hits`), then `publish` (no remote: written, not pushed). `final["asks"]` is set at every to-end finish. A complete to-end run publishes the last review, saves `PLAN.md` into the state folder, then `Driver.closeout()` launches `/plan-close --unattended` headless at `plan-close.md`'s launch hint (`closeout_stage()`), on the allow list with run marker `closeout`, drains its queue, and the STATUS line asks for one `Merge?` per repository.
- `commands/plan-close.md`: the review copied verbatim under `## Run review` after a token scan; the `## Partially closed` section S5 left to S8; *The run's final ask* (asked by the orchestrator, never by closeout). `commands/plan-run-local.md`: the `plan-complete` row points there under `run: to-end` (outside this stage's Artifacts, see below).
- `DECISIONS.md`: the "stops at plan completion instead of running closeout" entry amended for `run: to-end`; a new Running stages entry for the review, the driver-run closeout and the final ask.

#### Handoff notes for later stages

- **S10 / S11:** add a section with `@rr.section("defaults")`, `("side_by_side")` or `("findings")`; `ORDER` already places them. Each gets `facts` (`stages`, `ledger`, `final`, `records`, `parked`, `queue`, `refused`, `resume`, `run`, `updated`); add a key to `facts()` when a section needs more.
- **S9:** the final-ask wording is in `plan-close.md` › *The run's final ask*: header `Merge?`, answers `merge and post as listed` / `don't merge`, every queued post shown in full first.
- `/plan-close` is a typed-only command, so the orchestrator cannot invoke it; the driver runs closeout headless and the orchestrator asks. That is why `commands/plan-run-local.md` changed (Artifacts check `outside`).

Actuals: 2026-12-19T22:19:00.764Z → 2026-12-19T22:34:01.391Z · 15 min · tokens in=156 out=67675 cache_read=13720526 cache_write=253533 · subagents=0
Artifacts check: outside: commands/plan-run-local.md

#### Parked

- The headless closeout runs on the stage allow list; if a repository's closeout needs a command the list lacks (S3's parked item), it ends `not ok` and the person runs `/plan-close` by hand. Not tested against a real closeout session.
- `commands/plan-run-local.md` has no `run-blocked` row in its status table; the orchestrator reaches it through "anything else". A row naming the run review and the resume command would read better.

### S10 Defaults files and side-by-side decision cards

#### Acceptance evidence

(re-run after merging the sibling's plan-branch commit)

`python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_decision_cards*.py' -v`

```
test_a_blocker_without_where_to_look_is_rejected_on_the_fixture (test_decision_cards.Cards.test_a_blocker_without_where_to_look_is_rejected_on_the_fixture) ... ok
test_a_card_missing_where_to_look_is_rejected (test_decision_cards.Cards.test_a_card_missing_where_to_look_is_rejected) ... ok
test_a_file_without_a_card_is_not_silently_dropped (test_decision_cards.Cards.test_a_file_without_a_card_is_not_silently_dropped) ... ok
test_a_hard_stop_question_is_never_defaulted (test_decision_cards.Cards.test_a_hard_stop_question_is_never_defaulted) ... ok
test_an_empty_value_is_a_missing_one (test_decision_cards.Cards.test_an_empty_value_is_a_missing_one) ... ok
test_check_command_reads_sources_and_review (test_decision_cards.Cards.test_check_command_reads_sources_and_review) ... ok
test_the_driver_reads_each_stage_defaults_file (test_decision_cards.Cards.test_the_driver_reads_each_stage_defaults_file) ... ok
test_the_fixture_review_passes_the_card_rule (test_decision_cards.Cards.test_the_fixture_review_passes_the_card_rule) ... ok
test_the_stage_template_format_parses (test_decision_cards.Cards.test_the_stage_template_format_parses) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.009s

OK
```

`python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_build_both_cap*.py' -v`

```
test_the_command_allows_within_the_cap_and_blocks_beyond (test_build_both_cap.Cap.test_the_command_allows_within_the_cap_and_blocks_beyond) ... ok
test_the_formula_below_and_above_the_floor (test_build_both_cap.Cap.test_the_formula_below_and_above_the_floor) ... ok
test_the_review_marks_only_the_card_beyond_the_cap (test_build_both_cap.Cap.test_the_review_marks_only_the_card_beyond_the_cap) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.010s

OK
```

`grep -n "cold-read: decision cards" skills/staged-rollout/references/templates/stage-f-review.md`

```
129:- [ ] **`cold-read: decision cards`** — only when `.plan/RUN-REVIEW.md`
```

`python3 -m unittest discover -s skills/staged-rollout/tests`

```
----------------------------------------------------------------------
Ran 627 tests in 73.011s

OK
```

`python3 scripts/validate_plugin.py`

```
validate-plugin: OK
```

Notes: the hard stop rests on the session declaring `Touches:` honestly; the script rejects a declared hard stop, it cannot detect an undeclared one. One sentence was added to the plan template and one entry to `DECISIONS.md`, both outside the listed artifacts.

Actuals: 2026-12-20T01:22:06.301Z → 2026-12-20T01:27:30.736Z · 5 min · tokens in=34 out=27578 cache_read=1965210 cache_write=147239 · subagents=0
Artifacts check: outside: DECISIONS.md, skills/staged-rollout/references/templates/PLAN.md

### S11 Review and one fix round

#### Acceptance evidence

`python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_fix_round*.py' -v`

```
test_fix_check_refuses_a_frozen_path_and_a_file_outside_the_run ... ok
test_fix_round_at_and_above_the_limit ... ok
test_fix_round_puts_a_pre_existing_issue_under_raise ... ok
test_fix_round_without_the_flag_is_refused ... ok
test_the_second_review_never_edits ... ok
test_a_fix_outside_the_run_voids_the_round ... ok
test_a_fix_touching_a_frozen_path_is_refused ... ok
test_above_the_limit_no_fix_is_made_and_needs_rework_is_raised ... ok
test_at_the_limit_every_fix_goes_to_the_round ... ok
test_raise_only_findings_do_not_count_against_the_limit ... ok
test_the_limit_is_d10s_value ... ok
test_only_the_findings_file_may_change ... ok
test_no_findings_file_says_so ... ok
test_the_review_lists_fixed_then_raised ... ok
test_a_clear_defect_in_the_runs_own_file_is_fixable ... ok
test_a_file_outside_the_run_and_a_critical_area_are_raise_only ... ok
test_a_pre_existing_issue_is_raise_only ... ok
test_an_incomplete_finding_and_a_second_review_finding_are_raise_only ... ok
test_design_taste_and_defaults_are_raise_only ... ok
test_a_plan_without_run_to_end_keeps_todays_refusal ... ok
Ran 20 tests
OK
```

Rework-limit tests: `test_at_the_limit_every_fix_goes_to_the_round` (5 fixes → round runs), `test_above_the_limit_no_fix_is_made_and_needs_rework_is_raised` (6 → none, "needs rework"), and the same pair through the command (`test_fix_round_at_and_above_the_limit`).

`grep -n "unattended" DECISIONS.md` (the amended lines)

```
86:  instead runs one fix round, unattended included, and adds no stage: it
509:- **An unattended session never adds a stage, whichever command or runner
513:  2026-12-20, plan `run-to-end` D-11) An unattended final review in a `run: to-end` plan still adds
515:  above; every other unattended session is unchanged. Revisit: if the
```

`git diff -- skills/staged-rollout/SKILL.md`: the final review section gains the *Under `run: to-end` — one fix round* bullet, and its "stops and asks", "never implements" and clean-pass lines are scoped to plans without `run: to-end`.

`python3 -m unittest discover -s skills/staged-rollout/tests`

```
Ran 647 tests in 71.926s
OK
```

`python3 scripts/validate_plugin.py` / `python3 scripts/check_changelog.py`

```
validate-plugin: OK
check-changelog: changelog matches the change
```

#### As built

- `run_review.py`: `parse_findings()` reads `.plan/findings.md` (`## Finding:` + `Kind`, `Paths`, `Introduced`, `Where to look`, optional `Round: second`, `Outcome:`). `sort_finding()` is D-11's sort; `plan_fix_round()` returns `fix` / `none` / `rework` (over `REWORK_LIMIT` = 5, D-10) / `refused` (no `run: to-end`); `check_fix_diff()` voids the round on a path outside the run's files or on the frozen list; `second_review_edits()` refuses any change but the findings file. Subcommands `fix-round`, `fix-check --since`, `second-review --since` (JSON, exit 3 = no fix may stand). The frozen list is rebuilt from the driver's anchor (`PSR_CRITICAL_FILE`, or `--critical`), else anchored now. The `findings` section renders Fixed then Raised, each with a where-to-look line.
- `plan_run_local.py`: a to-end session gets `PSR_CRITICAL_FILE` (the run's `critical.json`); `review()` passes `.plan/findings.md` into the facts.
- `SKILL.md` and `stage-f-review.md`: the fix round as SF's step under `run: to-end` (findings → sort → one cheaper-model subagent round → fix-check → second review → outcomes); cold-read misses are findings in that round; no `Fix:` stage is added, and the documentation steps run in the same pass. A plan without the flag keeps the `Fix:` rule and the unattended stop.
- `DECISIONS.md`: the SF `Fix:` entry and the unattended stage-adding entry amended for `run: to-end` (dated, D-11).
- One pre-existing lint point in the side-by-side section (implicit string concatenation in a list) was wrapped in parentheses; no behaviour change.

#### Handoff notes for later stages

- **S12:** D-11 and D-10's rework limit now live in `DECISIONS.md` (the SF entry) and in `run_review.py` (`REWORK_LIMIT`); nothing in `.plan/` is the only home of the fix-round rule.
- **SF of this plan:** this plan itself runs `run: to-end`, so its own SF follows the new template step if its stage file is regenerated from the template; the scaffolded `.plan/stage-f-review.md` predates it.

Actuals: 2026-12-20T01:36:29.210Z → 2026-12-20T01:44:19.784Z · 8 min · tokens in=114 out=40694 cache_read=7240503 cache_write=177080 · subagents=0
Artifacts check: match

#### Parked

- The fix round is driven by SF's own session (one subagent round, one second-review subagent); the driver does not launch it as separate sessions, so the "cheaper model" is whatever SF's subagent is given. A driver-launched fix session would enforce the tier mechanically.
- `.plan/stage-f-review.md` of a plan scaffolded before this change has no fix-round step; such a plan's SF under `run: to-end` reads the rule only from `SKILL.md`.

### S12 Carry decisions out of .plan/
#### Decision map

Applied as proposed (unattended); merging the plan→main PR is the approval. No ADR.

- D-1 Programme — drop — sequencing of this programme; the follow-up plan is SF's to catalog
- D-2 Measurement — drop — only mattered while the plan ran
- D-3 Run mode — entry — DECISIONS.md (existing opt-in entry, default-at-creation sentence added)
- D-4 Critical class — entry — DECISIONS.md (existing)
- D-5 Outward actions — entry — DECISIONS.md (existing)
- D-6 Blockers — entry — DECISIONS.md (new)
- D-7 Run review — entry — DECISIONS.md (existing)
- D-8 Decision cards — entry — DECISIONS.md (new)
- D-9 Defaults and side-by-sides — entry — DECISIONS.md (existing)
- D-10 Cap and limit values — entry — DECISIONS.md (existing: cap in the defaults entry, rework limit in the SF entry)
- D-11 Review and one fix round — entry — DECISIONS.md (existing SF entry)
- D-12 Issue batches — entry — DECISIONS.md (new)
- D-13 Decisions record — drop — only says where this plan's decisions are recorded
- D-14 Starting state — drop — this plan's own checks
- D-15 Plan folder — drop — this plan's `plan-dir` flag
- D-16 Public repo hygiene — drop — `CLAUDE.md` already holds the public-repo scrub rule; the token scan is in the code and the queue and review entries
- D-17 Whole-run handoff — entry — DECISIONS.md (new)
- Starting state entry — drop — fixed protocol entry, this plan only
- Git strategy — drop — fixed protocol entry (the plugin's templates hold it)
- Worktree strategy — drop — fixed protocol entry (the plugin's templates hold it)
- Final review stage — drop — fixed protocol entry; its fix-round change is D-11's

The S0 note that the Running stages entry lacked the `run: to-end` exception is fixed in place. The partial-close note for Planning flow needed no edit: no entry there states the closeout refusal, so the D-6 entry records the exception. `Paths:` lines gained `issue_batch.py`, `run_review.py` and `critical_paths.py`.

#### Acceptance evidence

Map: 21 rows, one outcome each. Targets found (line numbers):

```
DECISIONS.md:665: A plan opts in to running to the end
DECISIONS.md:680: squash-merges a stage PR into
DECISIONS.md:700: stage session is launched on an allow list
DECISIONS.md:753: keeps starting every stage that does
DECISIONS.md:722: keeps `.plan/RUN-REVIEW.md` current
DECISIONS.md:762: Every side-by-side in a run review
DECISIONS.md:744: a stage may take a default on a question
DECISIONS.md:747: max(2, 15% of its stages)
DECISIONS.md:81: one fix round replaces the `Fix:`
DECISIONS.md:293: A batch of issues becomes one plan
DECISIONS.md:770: In a `run: to-end` plan, the end of bootstrap
```

`python3 scripts/check_changelog.py`: check-changelog: changelog matches the change

`validate_plugin.py`: validate-plugin: OK. `SF`'s triage and the closeout steps: unchanged (only `DECISIONS.md`, `CHANGELOG.md`, the ledger).

Actuals: 2026-12-20T01:48:28.362Z → 2026-12-20T01:49:58.614Z · 2 min · tokens in=32 out=13410 cache_read=1369624 cache_write=123915 · subagents=0
Artifacts check: match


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

First pass, run unattended (`--unattended --runner local`). Clean pass: no fix added, so the decision triage, parked-work analysis, README and cold-reader steps ran.

#### Coverage

Read at: d7d0396

- S0 — 3 loose ends found
- S1 — 2 loose ends found
- S2 — 2 loose ends found
- S3 — 2 loose ends found
- S4 — 2 loose ends found
- S5 — 1 loose end found
- S6 — 1 loose end found
- S7 — 1 loose end found
- S8 — 1 loose end found
- S9 — 1 loose end found
- S10 — 2 loose ends found
- S11 — 1 loose end found
- S12 — none
- PLAN.md (Requirements › Out of scope, frozen decisions) — 2 loose ends found

#### Loose ends and outcomes

Parked entries already in `.plan/PARKED.md` from S1, S2, S3, S4, S6, S8, S9 and S11 are recorded, so they are not listed again; the analysis below reads them.

- S0 — `run_to_end()` not yet wired into the driver loop — accepted, won't fix: S1 wired it (`STATUS: bad-plan-flag`).
- S0 / S4 — the plan template's example flags line has no `run` entry — parked (SF entry *Show the run flag on the plan template's example flags line*).
- S0 / S7 — tensei's `claude plugin validate` advice (README has no install line) and warnings (root `CLAUDE.md`, no icon) — accepted, won't fix: present at the starting state, advisory, and in another repository's own files, not this plan's.
- S1 / S5 — `DECISIONS.md` lacked the run-to-end exceptions for blockers and partial close — accepted, won't fix: S12 carried both (D-6 entry).
- S2 — until the allow list landed, a session could self-merge — accepted, won't fix: S3's allow list removes the merge command from run sessions.
- S3 — Artifacts check `outside: commands/stage-run.md` — accepted, won't fix: routine; the `--moment` flag on its two adapter calls is what lets the stage's adapter queue send `on_start` and queue `on_pr`.
- S3 — `queue_entry()` refuses items with no existing issue or PR, so closeout's parked-issue filing (D-5) has no route into the queue — parked (SF entry *File the plan's parked issues through the run's queue after the merge yes*).
- S4 — this plan's own run used the installed 0.26.0 driver, so no real run exercised the new driver end to end — accepted, won't fix as a separate item: covered by the S8 entry (real headless closeout on a sample plan) and the S4 entry (driver tells sessions who merges).
- S6 — Artifacts check `outside: tickets/references/adapter-contract.md` — accepted, won't fix: routine; the contract lists every field `fetch` returns and S6 added `updated_at`.
- S8 — Artifacts check `outside: commands/plan-run-local.md` — accepted, won't fix: routine; `/plan-close` is typed-only, so the orchestrator's `plan-complete` row had to point at the final ask.
- S9 / S7 — tensei's and claude-lab's CI run only on PRs into `main`, so Done check 8's CI part did not run on the stage PRs — accepted, won't fix: local validators passed (S0 starting state, S7, S9), and closeout's plan→main PRs run that CI before the merge ask.
- S10 — the hard-stop rule rests on the session declaring `Touches:` honestly — accepted, won't fix: the driver's frozen-list diff check still guards every critical path at merge, whatever a session declares.
- S10 — Artifacts check `outside: DECISIONS.md, skills/staged-rollout/references/templates/PLAN.md` — accepted, won't fix: routine; one decisions entry (the repository's rule) and one template sentence for the defaults rule.
- S11 — this plan's scaffolded SF stage file predates the fix-round step — accepted, won't fix: this pass found nothing to fix, so the old and new rules give the same result; the cross-plan case is S11's parked entry.
- PLAN.md D-1 / `PROGRAMME.md` — the programme's next plan, the per-unit tier ladder — parked (SF entry *Build the per-unit tier ladder (the programme's next plan)*), later plan `plan-tier-ladder`.
- PLAN.md D-10 — cap and rework limit are defaults to revisit after real runs — accepted, won't fix: the revisit is recorded in `DECISIONS.md` (the defaults entry and the SF entry).
- Out of scope holds no dated follow-up (no wait measured in days).

Every loose end above maps to exactly one outcome, and every stage notes block has a coverage line.

#### Risk evidence

No stage's `## Artifacts` paths match a risk path (`references/risk-paths.md` areas, checked mechanically with `critical_paths.parse_risk_paths()` and `matches()`; `PLAN.md` has no `Risk paths:` line). No entry.

#### Fixes

- none

#### Kept decisions

Target: `DECISIONS.md` at the repository root (D-13); no ADR folder. The entries were written by S12; this pass confirmed each exists.

- D-1 Programme — drop — sequencing of this programme; `PROGRAMME.md` and the SF tier-ladder entry carry it
- D-2 Measurement — drop — only mattered while the plan ran
- D-3 Run mode — entry — DECISIONS.md (Running stages)
- D-4 Critical class — entry — DECISIONS.md (Running stages)
- D-5 Outward actions — entry — DECISIONS.md (Running stages)
- D-6 Blockers — entry — DECISIONS.md (Running stages)
- D-7 Run review — entry — DECISIONS.md (Running stages)
- D-8 Decision cards — entry — DECISIONS.md (Running stages)
- D-9 Defaults and side-by-sides — entry — DECISIONS.md (Running stages)
- D-10 Cap and limit values — entry — DECISIONS.md (defaults entry and the SF entry)
- D-11 Review and one fix round — entry — DECISIONS.md (Planning flow, SF entry)
- D-12 Issue batches — entry — DECISIONS.md (Planning flow)
- D-13 Decisions record — drop — only says where this plan's decisions are recorded
- D-14 Starting state — drop — this plan's own checks
- D-15 Plan folder — drop — this plan's `plan-dir` flag
- D-16 Public repo hygiene — drop — `CLAUDE.md` holds the public-repo scrub rule; the token scan is in the code and the queue and review entries
- D-17 Whole-run handoff — entry — DECISIONS.md (Running stages)

Applied unattended — merging the plan→main PR approves it.

#### Parked work analysis

One subagent (opus / high) on `.plan/parked-analysis.md` rewrote `## Proposed issue set`: 14 proposed issues (one parent, one tracking issue for the tier-ladder plan) over 19 entries; 1 not proposed (older plans' SF file: the fix round and `run: to-end` ship in the same release). Five Lessons lines.

#### README and pointer line

- `README.md`: new *Run to the end (the default for new plans)* section (creation question, critical gates, past blockers, queued posts, run review, issue batches, where the parts live and how they are tested) and one paragraph under *Try it*. `CHANGELOG.md`: one `[Unreleased]` › Changed line.
- Pointer line: skipped — `CLAUDE.md` already carries "Decisions in force live in `DECISIONS.md`".

#### Cold-reader check

A fresh subagent (sonnet), told never to open `.plan/`, answered from the repository alone:

1. How do I run the tests for the run-to-end driver? — `python3 -m unittest discover -s skills/staged-rollout/tests` (CONTRIBUTING.md, README) — correct.
2. Where is the critical decision and the stage-PR merge? — `critical_paths.py` (`classify`, `check_diff`); `plan_run_local.py` merge with `--squash --match-head-commit` after the checks wait — correct.
3. Why an allow list and no settings file? — a refused call beats a request, allow lists fail safe, `--allowedTools` adds to settings allow rules (DECISIONS.md, D-5 entry) — correct.
4. Why does a run with blockers stay open? — closing with work undone is the person's call; partial close is explicit and attended (DECISIONS.md, D-6 entry) — correct.
5. What does a plan made before the `run` choice do? — behaves as before, read as `run: watch` — correct.
6. Where does the operator read the run, and how many questions? — `.plan/RUN-REVIEW.md`, copied into the final PR body; one `Merge?` per repository — correct.

No misses on the first pass; nothing fixed.

#### Acceptance evidence

Commit: d9e4ce8 (stage branch `plan-run-to-end-sf`)

- Loose ends: the list above, each with one outcome; no issue filed; `#### Fixes` none.
- `.plan/PARKED.md` › `## Proposed issue set` rewritten by this pass (P1–P14, `### Not proposed`, `### For the closeout Lessons`).
- Kept decisions: every entry on the list found in `DECISIONS.md` (`grep -nF`: lines 665, 680, 700, 722, 744, 747, 753, 762, 770, 81, 293).
- README describes what the plan built; pointer line present in `CLAUDE.md`.
- Cold-reader check: six questions, no misses.
- Regression run on the plan branch tip (Done check 8, home part):

  ```
  python3 scripts/validate_plugin.py                         validate-plugin: OK
  python3 -m unittest discover -s scripts/tests              Ran 7 tests — OK
  python3 -m unittest discover -s skills/staged-rollout/tests  Ran 647 tests in 70.015s — OK
  python3 -m unittest discover -s tickets/scripts/tests      Ran 103 tests — OK
  python3 -m unittest discover -s tickets/tests              Ran 241 tests — OK
  python3 scripts/check_changelog.py                         check-changelog: changelog matches the change
  ```

Actuals: 2026-12-20T01:52:32.735Z → 2026-12-20T02:00:25.146Z · 8 min · tokens in=146 out=49355 cache_read=7611953 cache_write=254724 · subagents=2
Artifacts check: match

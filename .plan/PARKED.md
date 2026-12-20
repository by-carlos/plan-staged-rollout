# Parked work — run-to-end

<!-- `.plan/PARKED.md`: one list for the work this plan found and will not
do. Nobody files an issue from it while the plan runs: no stage session files
one, the final review (SF) included.

- Stages add entries under "## Entries", at the finish step, in the same
  direct commit on the plan branch that records the stage `done` (PLAN.md,
  finish step 5). A rejected push is replayed, never force-pushed.
- Add them with `python3 .plan/parked.py append --file <entry.md>`, never by
  hand: text added at the end of this file lands under "## Proposed issue
  set", which SF rewrites from scratch.
- An entry is self-contained: a reader who never opens the ledger can act on
  it. A stage never edits another stage's entry. A suspected duplicate is a
  new entry with a `Duplicates:` line naming the other entry's title.
- SF, on its clean pass only, rewrites "## Proposed issue set" from scratch
  (`.plan/parked-analysis.md`).
- `/plan-close` presents that set, files it in one batch after a person's
  yes, and fills each entry's `Went to:` line before the final PR body is
  written, so a re-run never files twice. Unattended, it files nothing.

Findings are not issues: 100 entries may become 2 issues or 200. -->

## Entries

<!-- `.plan/parked.py append` adds below; never reorder or rewrite. One block
per entry:

### <title: the work, in plain words>
- **From:** <stage id> · <YYYY-MM-DD>
- **What:** <the work, what it touches and why it matters, enough to act on
  without the ledger>
- **Why parked:** <why this stage did not do it: out of scope, a different
  plan, a wait measured in days, ...>
- **Duplicates:** <title of an earlier entry> (only when suspected)
- **Dated:** <date> · check: <exact check> · pass: <condition, with the basis
  for its threshold> · on failure: <action> (only for a wait measured in days)
- **Went to:** <filled by /plan-close: an issue link | later plan: <plan> |
  dropped because <reason>>
-->

### Name the run-to-end driver statuses in the run-local command and reference docs
- **From:** S1 · 2026-12-19
- **What:** The local driver (`skills/staged-rollout/scripts/plan_run_local.py`) now ends a `run: to-end` run with `STATUS: run-blocked` and refuses a bad `run` value with `STATUS: bad-plan-flag`; its status file carries `final` (done / blocked / not run, plan open) and `blockers`; `next` reports `run_to_end` and a keep-the-machine-awake `notice`; and `driver run --resume` may be given bare. `commands/plan-run-local.md` (what the orchestrator does with each STATUS value, and the start notice it shows) and `docs/reference.md` (the status list) name none of these, so an orchestrator session meets them unexplained.
- **Why parked:** Outside S1's Artifacts, and no stage of this plan has either file in its Artifacts.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/462

### Diff-check and merge stages in another repository under run: to-end
- **From:** S2 · 2026-12-19
- **What:** Under `run: to-end`, the local driver (`skills/staged-rollout/scripts/plan_run_local.py`, `Driver.land()`) checks a stage's pushed diff against the frozen critical list and merges its stage PR only for stages in the home repository. A stage whose `repo` cell names another repository is not checked or merged; it ends `stage-stopped` and is set aside as a blocker. Extending `land()` to the sibling clone needs that repository's default-branch anchor, its own `Critical:` lines and its PR lookup through `multi_repo.py`.
- **Why parked:** out of S2's scope (home-repository driver merge only); a multi-repository run-to-end merge is its own change.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/466

### Let the driver merge a redo branch under run: to-end
- **From:** S2 · 2026-12-19
- **What:** `Driver.land()` in `plan_run_local.py` looks up the stage PR by the branch `plan-<slug>-s<N>` only. A redo pushes `plan-<slug>-s<N>-redo-<K>`, so under `run: to-end` a redo is never diff-checked or merged by the driver and ends set aside as a blocker. The lookup should take the newest redo branch for the stage.
- **Why parked:** redo under an unattended run is a hard stop today, so the case is rare; S2 did not cover it.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/465

### Show the start notice's unclear stages before the run's start yes
- **From:** S2 · 2026-12-19
- **What:** Under `run: to-end`, `plan_run_local.py next` now returns a `critical` key listing every unclear stage (left for a person and never started), and the driver writes the same list as the start notice in its events file. `commands/plan-run-local.md` does not yet read that key, so the operator does not see the unclear stages before saying yes to the start. Add a step that prints `next`'s `critical.unclear` entries, each stage named in words with its reason, in the start question.
- **Why parked:** `commands/plan-run-local.md` is outside S2's Artifacts.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/462

### Let a run-to-end plan add commands to the stage sessions' allow list
- **From:** S3 · 2026-12-20
- **What:** Under `run: to-end` the local driver launches stage sessions with a fixed `--allowedTools` list (`ALLOWED_TOOLS` in `skills/staged-rollout/scripts/plan_run_local.py`): file tools, `git`, `python3`, read-only `gh` and a few read-only shell commands. A repository whose checks need another tool (npm, dotnet, make, cargo) cannot run them in a to-end session, so its stages fail their Acceptance or block. Add a way for a plan or repository to name extra allowed commands (a plan flag, a `CLAUDE_STAGE_*` setting, or a line beside the `Critical:` list), validated so that no outward-posting command (`gh` writes, `gh api`, a shell wrapper) can be added.
- **Why parked:** out of scope for the allow-list stage, which only had to make the launch exclusive; no stage of this plan adds a setting for it.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/473

### Close the interpreter gap in the run-to-end allow list
- **From:** S3 · 2026-12-20
- **What:** The run-to-end allow list allows `Bash(python3 *)` and `Bash(git *)`, and either can start any program (a script calling `gh`, a git alias with `!`), so a session that tries can still post outside the queue; only the ticket adapters' own queueing under the run marker holds for ticket writes. Options: a sandboxed launch, a `gh` shim on the session's PATH that refuses writes under the marker, or narrower git patterns. Measure each against a headless check like the stage's denied-post check (a session that tries to post through a Python one-liner must be refused).
- **Why parked:** a hardening beyond the stage's allow-list contract (D-5 accepts that adapter subprocess calls match no `gh` pattern); needs its own design.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/467

### Offer the whole run at a stage's end in VS Code
- **From:** S4 · 2026-12-20
- **What:** In a `run: to-end` plan, bootstrap's and every stage's end announcement offer `/plan-staged-rollout:plan-run-local` as a desktop-app card beside the next-stage cards (`commands/plan-stages.md` step 11, `commands/stage-run.md` step 7). VS Code has no such card, so there the whole run is offered only as the printed command. A route there (for example a mod that offers the command at a stage's end) is unverified and was not built (D-17).
- **Why parked:** a VS Code surface is follow-up work outside this plan's stages.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/470

### Tell a stage session who merges from the driver that is running, not from the repo's source
- **From:** S4 · 2026-12-20
- **What:** Under `run: to-end`, a stage session decides whether to merge its own stage PR. In this plan the repository is the plugin's own source, so the stage worktree holds the driver being built: S2 added `Driver.land()` (driver merges stage PRs) to `skills/staged-rollout/scripts/plan_run_local.py` and the matching `SKILL.md` wording. The S4 session read those files, left PR #451 unmerged for the driver, and the driver that actually ran (installed plugin 0.26.0, no `land()`) recorded `stage-stopped` and ended the run. Fix: the driver tells each session whether it merges, for example an environment variable set at launch beside `PSR_RUN_MARKER` (such as `PSR_DRIVER_MERGES=1`), and `PLAN.md` / `stage-run.md` say to merge under `merge: auto` unless that marker is set, never inferring it from repository files. Until then, restarting `/plan-run-local` on this plan can stall the same way.
- **Why parked:** found while resuming S4; no stage of this plan has the driver launch contract in its Artifacts, and it is a fix to the driver/session handoff rather than S4's handoff wording.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/464

### The local driver does not check issue snapshots before a run

- **From:** S6 (issue batches become a plan)
- **What:** `plan_run_local.py` does not run `issue_batch.py check --park` when a run of an issue-batch plan starts or resumes. Parking an issue whose AI prompt changed after its snapshot relies on the orchestrator running the check, as `commands/plan-stages.md` › *Issue batches* says. Add a driver step that runs the check before the first stage and on `--resume`, and sets a parked stage aside as a blocker.
- **Why parked:** `plan_run_local.py` is outside this stage's Artifacts; the check itself is built and tested.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/474

### Issue batches cover one repository only

- **From:** S6 (issue batches become a plan)
- **What:** `issue_batch.py build` refuses issue references from more than one repository, so a batch cannot become a multi-repository plan (`## Repositories` rows, `repo` cells). Supporting it means one stage per issue in the issue's own repository and a `final-merge` lookup per repository.
- **Why parked:** not asked for by this plan (D-12 covers one integration branch); a separate change if a cross-repository batch is ever needed.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/472

### Test the driver-started headless closeout against a real closeout session
- **From:** S8 · 2026-12-20
- **What:** At the end of a complete `run: to-end` run, the local driver (`Driver.closeout()` in `skills/staged-rollout/scripts/plan_run_local.py`) launches `/plan-staged-rollout:plan-close --unattended` headless on the stage sessions' fixed allow list, with run marker `closeout`. If a repository's closeout needs a command that list lacks (the S3 entry on adding commands to the allow list), the closeout ends `not ok` and the person must run `/plan-close` by hand. The unit tests stub the launch; no real closeout session has run under the driver. Run one on a small sample plan and confirm the closeout finishes, the run review is copied into the final PR body, and the queue is left for the merge yes.
- **Why parked:** a real headless closeout needs a live sample plan and repository, outside S8's acceptance, which is unit-tested only.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/468

### Add a run-blocked row to the run-local command's status table
- **From:** S8 · 2026-12-20
- **What:** `commands/plan-run-local.md` has no row for `STATUS: run-blocked` in its table of what the orchestrator does with each driver status; the orchestrator reaches it only through the "anything else" row. A row should tell the orchestrator to point the person at the run review (`.plan/RUN-REVIEW.md`, which opens with the blockers, where to look and the resume command) and to offer no merge for a stopped run.
- **Why parked:** S8 touched that file only for the `plan-complete` row; the wider status wording is the S1 parked entry on naming the run-to-end driver statuses.
- **Duplicates:** Name the run-to-end driver statuses in the run-local command and reference docs
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/462

### Put the owner's critical patterns where a run reads them
- **From:** S9 · 2026-12-20
- **What:** A run to the end reads `Critical:` lines only from the plan's `PLAN.md`, the repository's root `CLAUDE.md` on the default branch and the owner's user-level `CLAUDE.md`. The owner's patterns were added to the `wow` plugin's `approval-policy.md` reference (claude-lab repository), which no run reads, so they do not apply to any run yet. Copy the line into the user-level `CLAUDE.md` that the `wow` payload ships (or into a repository's or plan's).
- **Why parked:** the stage's files were the two reference docs and the changelog only.
- **Went to:** https://github.com/by-carlos/claude-lab/issues/438

### Name the run's final ask as an exception in the wow merge digest
- **From:** S9 · 2026-12-20
- **What:** The `wow` payload's user-level `CLAUDE.md` (claude-lab repository) says no `Merge?` dialog comes before the merge guard's prompt. The final ask of a run to the end is such a dialog; `git-workflow.md` § The merge ask now states the exception, the digest does not.
- **Why parked:** the digest file was outside the stage's files.
- **Went to:** https://github.com/by-carlos/claude-lab/issues/438

### Launch the final review's fix round as driver sessions on a cheaper model
- **From:** S11 · 2026-12-20
- **What:** Under `run: to-end`, the final review (SF) runs its one fix round and its second review as subagents of its own session, so the "cheaper model builds" rule depends on which model SF gives its subagent. Having the local driver (`plan_run_local.py`) launch the fix round and the second review as separate sessions with their own model flags would enforce the tier mechanically, the same way stage sessions are.
- **Why parked:** outside S11's scope (the fix-round sort, limit and diff checks); it changes the driver's launch model, which is the next plan's tier-ladder territory.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/471

### Older plans' final-review stage file has no fix-round step
- **From:** S11 · 2026-12-20
- **What:** A plan scaffolded before the fix round existed has a `.plan/stage-f-review.md` without the `run: to-end` fix-round step, so its SF reads the rule only from the skill's `SKILL.md`. A small check (in preflight or at SF start) could note a stale SF stage file under `run: to-end` and point at the template step, or SF could be told to regenerate that section from the template.
- **Why parked:** the template and `SKILL.md` carry the rule; updating in-flight plans' stage files is a separate, cross-plan concern.
- **Went to:** dropped because run: to-end and the fix round ship in the same release, so no released plan needs it

### Build the per-unit tier ladder (the programme's next plan)
- **From:** SF · 2026-12-20
- **What:** The second plan of the "run non-critical work to the end" programme (`PROGRAMME.md` at the repository root, item 2, `plan-tier-ladder`): in a run to the end, each unit first runs on the cheapest allowed model, retries against script checks, and climbs to the stage's booked tier only when the checks fail, with an outcome log recording which tier finished each unit. It builds on the local driver (`skills/staged-rollout/scripts/plan_run_local.py`) and its run-to-end launch. The S11 entry on launching the final review's fix round as driver sessions on a cheaper model belongs to the same territory.
- **Why parked:** a separate plan by design: the programme split it out of `run-to-end` so it is released on its own.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/471

### File the plan's parked issues through the run's queue after the merge yes
- **From:** SF · 2026-12-20
- **What:** In a run to the end, closeout runs headless and unattended, so it files no parked issue: the final PR body shows the proposed issue set as "proposed, not applied". The run's design meant that filing to join the run's queue of outward posts, executed only after the person's `merge and post as listed` answer. The queue cannot hold it today: `queue_entry()` in `skills/staged-rollout/scripts/plan_run_local.py` refuses any item that names no existing issue or PR number, because only the plan's own issues and PRs may be targeted. So after a complete run the proposed issues are filed by nobody unless the person runs the filing by hand. Add a queue item kind for "create the issues of the proposed set" (target: the plan's own repository, text: each proposed issue's full body, shown in the final ask), executed by `run_review.py post` after the merge, filling each entry's `Went to:` line.
- **Why parked:** found by the final review; no stage built this route (the queue stage noted the refusal, the run-review stage built the executor for existing targets only), and it is new work, not a fix to a failing check.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/469

### Show the run flag on the plan template's example flags line
- **From:** SF · 2026-12-20
- **What:** New plans run to the end unless their author chooses to watch, and bootstrap (`commands/plan-stages.md` step 5) writes `run: to-end` with `merge: auto`, or `run: watch`, first on the plan flags line. The plan template (`skills/staged-rollout/references/templates/PLAN.md`) defines the `run` flag in its flags paragraph, but its example `Plan flags:` line still reads `merge: manual` · `plan-dir: delete` · `final-merge: …` with no `run` entry. A reader of the template sees an example that contradicts the default. Put `run: to-end` · `merge: auto` on the example line (matching `plan-stages.md`'s example) and check the template tests still pass.
- **Why parked:** the template's example line was outside the flag stage's and the handoff stage's files; both noted it.
- **Went to:** https://github.com/by-carlos/plan-staged-rollout/issues/462

## Proposed issue set

### P1 — Document run-to-end in the run-local command, the reference and the plan template
- **Kind:** issue
- **Absorbs:** Name the run-to-end driver statuses in the run-local command and reference docs; Add a run-blocked row to the run-local command's status table; Show the start notice's unclear stages before the run's start yes; Show the run flag on the plan template's example flags line
- **Shared cause:** the run-to-end driver changes (statuses, status-file fields, `next` keys, the `run` flag) landed in stages whose Artifacts held the driver and the skill but not the files that describe them to a reader: `commands/plan-run-local.md`, `docs/reference.md` and the plan template's example flags line belonged to no stage. The run-blocked entry is the same work as the statuses entry it duplicates.
- **Links:** none
- **Body:** The local driver (`skills/staged-rollout/scripts/plan_run_local.py`) gained run-to-end behaviour that the user-facing files do not describe. Bring them in line in one change:
  1. `commands/plan-run-local.md`, status table: add a row for `STATUS: run-blocked` (point the person at the run review, `.plan/RUN-REVIEW.md`, which opens with the blockers, where to look and the resume command; offer no merge for a stopped run) and a row for `STATUS: bad-plan-flag` (a bad `run` value was refused; name the flag and stop). Today both reach only the "anything else" row.
  2. `commands/plan-run-local.md`, start notice: read `next`'s `run_to_end`, `notice` (the keep-the-machine-awake notice) and `critical.unclear` keys, and print each unclear stage (left for a person and never started) by name in words with its reason in the start question, so the operator sees them before saying yes. State that `driver run --resume` may be given bare.
  3. `docs/reference.md`, status list: add `run-blocked` and `bad-plan-flag`, and the status file's `final` (done / blocked / not run, plan open) and `blockers` fields.
  4. `skills/staged-rollout/references/templates/PLAN.md`: the example `Plan flags:` line reads `merge: manual` · `plan-dir: delete` · `final-merge: …` with no `run` entry, which contradicts the default (new plans run to the end, and bootstrap in `commands/plan-stages.md` step 5 writes `run: to-end` with `merge: auto` first). Put `run: to-end` · `merge: auto` on the example line, matching `plan-stages.md`'s example, and confirm the template tests still pass.
  Verify with `python3 scripts/validate_plugin.py` and the unit-test suites.

### P2 — The driver owns stage-PR merges under run: to-end: close the gaps
- **Kind:** parent
- **Absorbs:** none directly (its children absorb the entries)
- **Shared cause:** `Driver.land()` was built for the common case only (a home-repository stage on its first branch), and the stage session's side of the contract (whether it merges) was left to inference from repository files instead of being passed at launch. So the driver sets aside as blockers stages it could land, and a session can leave a PR for a driver that will not merge it. The plan itself has stages in two other repositories, so the home-only scope was a gap in its own shape.
- **Links:** none
- **Body:** Under `run: to-end` (which requires `merge: auto`), the local driver, not the stage session, lands each stage: after a stage session pushes, `Driver.land()` in `skills/staged-rollout/scripts/plan_run_local.py` finds the stage PR, checks the pushed diff against the frozen critical list (the `Critical:` lines read from the plan's `PLAN.md`, the repository's root `CLAUDE.md` on the default branch and the owner's user-level `CLAUDE.md`), and merges the PR into the plan branch only when no critical path is touched. A stage it cannot land ends `stage-stopped` and is set aside as a blocker in the run review. The design this parent fixes in place:
  - **The driver tells the session who merges.** The session never infers it from repository files (they may describe a different driver version from the one running). A launch-time environment variable beside `PSR_RUN_MARKER` carries it.
  - **`land()` covers every branch a stage can push:** the first branch `plan-<slug>-s<N>` and any redo branch `plan-<slug>-s<N>-redo-<K>`, taking the newest.
  - **`land()` covers every repository a stage can change:** a stage whose `repo` cell names a row of `## Repositories` is diff-checked against that repository's own `Critical:` lines and default-branch anchor, and merged through its PR there.
  - A stage `land()` still cannot handle stays a blocker, never a silent skip.
  Children: who merges (P3), redo branches (P4), other repositories (P5).

### P3 — Tell each stage session whether the driver merges, at launch
- **Kind:** issue
- **Absorbs:** Tell a stage session who merges from the driver that is running, not from the repo's source
- **Shared cause:** the driver/session launch contract belonged to no stage, and in a repository that is the plugin's own source the stage worktree holds a newer driver than the one running, so reading repository files gave the wrong answer.
- **Links:** sub-issue of P2
- **Body:** Under `run: to-end` the driver lands stage PRs (P2's design), but a stage session decides whether to merge its own PR by reading `SKILL.md` and the driver source in its worktree. When those describe a different driver from the one actually running (for example, working on the plugin's own repository, where the worktree has `Driver.land()` and the installed driver does not), the session leaves its PR for a driver that never merges it, the stage ends `stage-stopped` and the run stalls; restarting the run stalls the same way. Fix: the driver sets an environment variable at launch beside `PSR_RUN_MARKER` (such as `PSR_DRIVER_MERGES=1`) when it will land the stage, and the plan template's operating protocol and `commands/stage-run.md` say: under `merge: auto`, merge your own stage PR unless that variable is set; never infer it from repository files. Add a launch-args unit test for the variable.

### P4 — Let the driver land a redo branch under run: to-end
- **Kind:** issue
- **Absorbs:** Let the driver merge a redo branch under run: to-end
- **Shared cause:** `land()` was scoped to a stage's first branch (P2).
- **Links:** sub-issue of P2
- **Body:** Under `run: to-end` the driver lands stage PRs (P2's design). `Driver.land()` in `skills/staged-rollout/scripts/plan_run_local.py` looks up the stage PR by the branch `plan-<slug>-s<N>` only. A redo pushes `plan-<slug>-s<N>-redo-<K>`, so a redo is never diff-checked or merged by the driver and ends set aside as a blocker. Make the lookup take the newest redo branch for the stage when one exists (the module already matches the `-redo-<K>` suffix when listing a stage's branches), with a unit test over a fixture that has a redo branch.

### P5 — Diff-check and land stages in another repository under run: to-end
- **Kind:** issue
- **Absorbs:** Diff-check and merge stages in another repository under run: to-end
- **Shared cause:** `land()` was scoped to the home repository (P2), though multi-repository plans, this one included, are supported.
- **Links:** sub-issue of P2
- **Body:** Under `run: to-end` the driver lands stage PRs (P2's design), but `Driver.land()` in `skills/staged-rollout/scripts/plan_run_local.py` checks and merges only stages in the home repository. A stage whose `repo` cell names another repository is neither checked nor merged; it ends `stage-stopped` and is set aside as a blocker. Extend `land()` to the sibling clone: resolve that repository's default-branch anchor, read its own `Critical:` lines (its root `CLAUDE.md` on the default branch, plus the plan's and the owner's), diff-check the stage's pushed diff against them, and find and merge the stage PR there through `multi_repo.py`. Unit-test with a two-repository fixture plan: a clean sibling stage is landed, one touching a critical path is not.

### P6 — Run the issue snapshot check when a driver run starts or resumes
- **Kind:** issue
- **Absorbs:** The local driver does not check issue snapshots before a run
- **Shared cause:** the issue-batch stage built and tested the check but could not wire it into the driver, which was outside its Artifacts.
- **Links:** relates to P7
- **Body:** A plan built from a batch of GitHub issues snapshots each issue's AI prompt; `issue_batch.py check --park` parks a stage whose issue's prompt changed after its snapshot. The local driver (`skills/staged-rollout/scripts/plan_run_local.py`) never runs it, so parking relies on the orchestrator running the check as `commands/plan-stages.md` › *Issue batches* says, and an unattended run can build from a stale prompt. Add a driver step that, for an issue-batch plan, runs the check before the first stage and on `--resume`, and sets each parked stage aside as a blocker in the run review. Unit-test with a fixture whose snapshot differs from the issue.

### P7 — Let an issue batch span more than one repository
- **Kind:** issue
- **Absorbs:** Issue batches cover one repository only
- **Shared cause:** the plan scoped issue batches to one integration branch in one repository; a cross-repository batch was never asked for.
- **Links:** relates to P5; relates to P6
- **Body:** `issue_batch.py build` refuses issue references from more than one repository, so a batch cannot become a multi-repository plan (`## Repositories` rows, `repo` cells). Supporting it means one stage per issue in that issue's own repository, a `final-merge` lookup per repository, and a final PR per repository carrying that repository's `Closes #` lines. Under `run: to-end` this needs the driver to land stages in other repositories first (P5). Low priority until a cross-repository batch is actually needed.

### P8 — Let a run-to-end plan add commands to the stage sessions' allow list
- **Kind:** issue
- **Absorbs:** Let a run-to-end plan add commands to the stage sessions' allow list
- **Shared cause:** the allow-list stage only had to make the launch exclusive; no stage owned extending it per repository.
- **Links:** relates to P9; relates to P10
- **Body:** Under `run: to-end` the local driver launches stage sessions (and the headless closeout) with a fixed `--allowedTools` list (`ALLOWED_TOOLS` in `skills/staged-rollout/scripts/plan_run_local.py`): file tools, `git`, `python3`, read-only `gh` and a few read-only shell commands. A repository whose checks need another tool (npm, dotnet, make, cargo) cannot run them in a to-end session, so its stages fail their Acceptance or block, and its closeout ends `not ok`. Add a way for a plan or repository to name extra allowed commands (a plan flag, a `CLAUDE_STAGE_*` setting, or a line beside the `Critical:` list), validated so that no outward-posting command (`gh` writes, `gh api`, a shell wrapper) can be added, and unit-test the validation.

### P9 — Close the interpreter gap in the run-to-end allow list
- **Kind:** issue
- **Absorbs:** Close the interpreter gap in the run-to-end allow list
- **Shared cause:** the allow-list contract accepted that subprocess calls match no `gh` pattern; hardening beyond it needs its own design.
- **Links:** relates to P8
- **Body:** The run-to-end allow list allows `Bash(python3 *)` and `Bash(git *)`, and either can start any program (a script calling `gh`, a git alias with `!`), so a session that tries can still post outside the run's queue; only the ticket adapters' own queueing under the run marker holds for ticket writes. Design and pick one of: a sandboxed launch, a `gh` shim on the session's PATH that refuses writes while the run marker is set, or narrower git and python patterns. Measure each against a headless check like the existing denied-post check: a session that tries to post through a Python one-liner must be refused. The choice affects what P8's validation must refuse.

### P10 — Run a driver-started headless closeout against a real sample plan
- **Kind:** issue
- **Absorbs:** Test the driver-started headless closeout against a real closeout session
- **Shared cause:** the closeout stage's acceptance was unit tests with the launch stubbed; a live run needs a sample plan and repository.
- **Links:** relates to P8
- **Body:** At the end of a complete `run: to-end` run, the local driver (`Driver.closeout()` in `skills/staged-rollout/scripts/plan_run_local.py`) launches `/plan-staged-rollout:plan-close --unattended` headless on the stage sessions' fixed allow list, with run marker `closeout`. The unit tests stub that launch; no real closeout has run under the driver. Run one on a small sample plan and confirm: the closeout finishes, the run review is copied into the final PR body, and the queue of outward posts is left for the merge yes. If it ends `not ok` because the closeout needs a command the list lacks, record which and feed it to P8.

### P11 — File a run's proposed issue set through the run's queue after the merge yes
- **Kind:** issue
- **Absorbs:** File the plan's parked issues through the run's queue after the merge yes
- **Shared cause:** the design meant parked-issue filing to join the run's queue, but the queue stage built only items that target existing issues and PRs and the run-review stage built the executor for those only; no stage owned creating new issues, so a scoped-wrong stage left the route missing.
- **Links:** none
- **Body:** In a run to the end, closeout runs headless and unattended, so it files no parked issue: the final PR body shows the proposed issue set as "proposed, not applied", and after a complete run nobody files those issues unless a person does it by hand. The queue cannot hold them today: `queue_entry()` in `skills/staged-rollout/scripts/plan_run_local.py` refuses any item that names no existing issue or PR number, because only the plan's own issues and PRs may be targeted. Add a queue item kind "create the issues of the proposed set" (target: the plan's own repository only; text: each proposed issue's full title and body, shown in full in the final ask), executed by `run_review.py post` only after the person answers `merge and post as listed`, filling each parked entry's `Went to:` line so a re-run never files twice. Unit-test that the item is refused for any other repository and that nothing is posted before the merge answer.

### P12 — Put the run-to-end rules where the wow payload's runs read them
- **Kind:** issue
- **Absorbs:** Put the owner's critical patterns where a run reads them; Name the run's final ask as an exception in the wow merge digest
- **Shared cause:** the stage for the `wow` payload (claude-lab repository) listed the reference docs as its files but not the user-level `CLAUDE.md` digest, which is the file a run actually reads and the one readers see first.
- **Links:** none (file in the claude-lab repository)
- **Body:** Two edits to the user-level `CLAUDE.md` that the `wow` payload ships:
  1. A run to the end reads `Critical:` lines only from the plan's `PLAN.md`, the repository's root `CLAUDE.md` on the default branch and the owner's user-level `CLAUDE.md`. The owner's critical patterns were added to the payload's `approval-policy.md` reference, which no run reads, so they apply to no run yet. Copy the `Critical:` line into the shipped user-level `CLAUDE.md`.
  2. That digest says no `Merge?` dialog comes before the merge guard's prompt. The final ask of a run to the end is such a dialog; `git-workflow.md` § The merge ask already states the exception, the digest does not. Add the exception to the digest so the two agree.

### P13 — Offer the whole run at a stage's end in VS Code
- **Kind:** issue
- **Absorbs:** Offer the whole run at a stage's end in VS Code
- **Shared cause:** the handoff stage built the desktop-app card only; a VS Code route is unverified and was decided out (D-17).
- **Links:** none
- **Body:** In a `run: to-end` plan, bootstrap's and every stage's end announcement offer `/plan-staged-rollout:plan-run-local` as a desktop-app card beside the next-stage cards (`commands/plan-stages.md` step 11, `commands/stage-run.md` step 7). VS Code has no such card, so there the whole run is offered only as a printed command. Find out whether VS Code offers a route (for example a mod that offers the command at a stage's end); if one works, wire it in beside the desktop card, and if none does, close this with the finding. Low priority: the printed command works.

### P14 — Plan the per-unit tier ladder
- **Kind:** tracking issue for a later plan
- **Absorbs:** Build the per-unit tier ladder (the programme's next plan); Launch the final review's fix round as driver sessions on a cheaper model
- **Shared cause:** a separate plan by design: the programme split the tier ladder out of `run-to-end` (Out of scope, D-1) so it is released on its own; enforcing the model tier for the final review's fix round is the same launch-model work.
- **Links:** none
- **Plan outcome:** in a run to the end, each unit first runs on the cheapest allowed model, retries against script checks, and climbs to the stage's booked tier only when the checks fail, with an outcome log recording which tier finished each unit; the final review's fix round and second review run as driver-launched sessions under the same ladder.
- **Body:** The second plan of the "run non-critical work to the end" programme (`PROGRAMME.md`, item 2, `plan-tier-ladder`). It builds on the local driver (`skills/staged-rollout/scripts/plan_run_local.py`) and its run-to-end launch. Scope: per-unit model selection starting at the cheapest allowed tier, retries against script checks, climbing to the stage's booked tier only on failure, and an outcome log of which tier finished each unit. Include the final review (SF): under `run: to-end` it runs its one fix round and its second review as subagents of its own session, so the "cheaper model builds, a stronger model reviews" rule depends on which model SF picks for the subagent. Having the driver launch the fix round and the second review as separate sessions with their own model flags enforces the tier mechanically, as it already does for stage sessions. Start it with `/plan-stages` and the outcome above.

### Not proposed
- Older plans' final-review stage file has no fix-round step — not worth tracking: `run: to-end` and the fix round ship in the same release (both are still under `## [Unreleased]`), so no plan scaffolded by a released version has `run: to-end` without the fix-round step, and `SKILL.md` carries the rule for any plan that does.

### For the closeout Lessons
- Driver stages were scoped without the files that describe the driver to a reader: `commands/plan-run-local.md`, `docs/reference.md` and the plan template's example line belonged to no stage — Name the run-to-end driver statuses in the run-local command and reference docs; Add a run-blocked row to the run-local command's status table; Show the start notice's unclear stages before the run's start yes; Show the run flag on the plan template's example flags line
- The driver/session launch contract (who merges) belonged to no stage, and the plan builds the driver it runs on, so a session read the newer source instead of the running driver — Tell a stage session who merges from the driver that is running, not from the repo's source
- The driver-merge stage was scoped to the home repository in a plan that itself has stages in two other repositories — Diff-check and merge stages in another repository under run: to-end
- The queue and run-review stages were scoped to existing targets, though the design routed parked-issue filing through the queue; no stage owned creating new issues — File the plan's parked issues through the run's queue after the merge yes
- The `wow` stage listed the reference docs but not the user-level digest a run actually reads — Put the owner's critical patterns where a run reads them; Name the run's final ask as an exception in the wow merge digest

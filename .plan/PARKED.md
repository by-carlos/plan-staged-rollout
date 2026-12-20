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
- **Went to:**

### Diff-check and merge stages in another repository under run: to-end
- **From:** S2 · 2026-12-19
- **What:** Under `run: to-end`, the local driver (`skills/staged-rollout/scripts/plan_run_local.py`, `Driver.land()`) checks a stage's pushed diff against the frozen critical list and merges its stage PR only for stages in the home repository. A stage whose `repo` cell names another repository is not checked or merged; it ends `stage-stopped` and is set aside as a blocker. Extending `land()` to the sibling clone needs that repository's default-branch anchor, its own `Critical:` lines and its PR lookup through `multi_repo.py`.
- **Why parked:** out of S2's scope (home-repository driver merge only); a multi-repository run-to-end merge is its own change.
- **Went to:**

### Let the driver merge a redo branch under run: to-end
- **From:** S2 · 2026-12-19
- **What:** `Driver.land()` in `plan_run_local.py` looks up the stage PR by the branch `plan-<slug>-s<N>` only. A redo pushes `plan-<slug>-s<N>-redo-<K>`, so under `run: to-end` a redo is never diff-checked or merged by the driver and ends set aside as a blocker. The lookup should take the newest redo branch for the stage.
- **Why parked:** redo under an unattended run is a hard stop today, so the case is rare; S2 did not cover it.
- **Went to:**

### Show the start notice's unclear stages before the run's start yes
- **From:** S2 · 2026-12-19
- **What:** Under `run: to-end`, `plan_run_local.py next` now returns a `critical` key listing every unclear stage (left for a person and never started), and the driver writes the same list as the start notice in its events file. `commands/plan-run-local.md` does not yet read that key, so the operator does not see the unclear stages before saying yes to the start. Add a step that prints `next`'s `critical.unclear` entries, each stage named in words with its reason, in the start question.
- **Why parked:** `commands/plan-run-local.md` is outside S2's Artifacts.
- **Went to:**

### Let a run-to-end plan add commands to the stage sessions' allow list
- **From:** S3 · 2026-12-20
- **What:** Under `run: to-end` the local driver launches stage sessions with a fixed `--allowedTools` list (`ALLOWED_TOOLS` in `skills/staged-rollout/scripts/plan_run_local.py`): file tools, `git`, `python3`, read-only `gh` and a few read-only shell commands. A repository whose checks need another tool (npm, dotnet, make, cargo) cannot run them in a to-end session, so its stages fail their Acceptance or block. Add a way for a plan or repository to name extra allowed commands (a plan flag, a `CLAUDE_STAGE_*` setting, or a line beside the `Critical:` list), validated so that no outward-posting command (`gh` writes, `gh api`, a shell wrapper) can be added.
- **Why parked:** out of scope for the allow-list stage, which only had to make the launch exclusive; no stage of this plan adds a setting for it.

### Close the interpreter gap in the run-to-end allow list
- **From:** S3 · 2026-12-20
- **What:** The run-to-end allow list allows `Bash(python3 *)` and `Bash(git *)`, and either can start any program (a script calling `gh`, a git alias with `!`), so a session that tries can still post outside the queue; only the ticket adapters' own queueing under the run marker holds for ticket writes. Options: a sandboxed launch, a `gh` shim on the session's PATH that refuses writes under the marker, or narrower git patterns. Measure each against a headless check like the stage's denied-post check (a session that tries to post through a Python one-liner must be refused).
- **Why parked:** a hardening beyond the stage's allow-list contract (D-5 accepts that adapter subprocess calls match no `gh` pattern); needs its own design.

### Offer the whole run at a stage's end in VS Code
- **From:** S4 · 2026-12-20
- **What:** In a `run: to-end` plan, bootstrap's and every stage's end announcement offer `/plan-staged-rollout:plan-run-local` as a desktop-app card beside the next-stage cards (`commands/plan-stages.md` step 11, `commands/stage-run.md` step 7). VS Code has no such card, so there the whole run is offered only as the printed command. A route there (for example a mod that offers the command at a stage's end) is unverified and was not built (D-17).
- **Why parked:** a VS Code surface is follow-up work outside this plan's stages.
- **Went to:**

### Tell a stage session who merges from the driver that is running, not from the repo's source
- **From:** S4 · 2026-12-20
- **What:** Under `run: to-end`, a stage session decides whether to merge its own stage PR. In this plan the repository is the plugin's own source, so the stage worktree holds the driver being built: S2 added `Driver.land()` (driver merges stage PRs) to `skills/staged-rollout/scripts/plan_run_local.py` and the matching `SKILL.md` wording. The S4 session read those files, left PR #451 unmerged for the driver, and the driver that actually ran (installed plugin 0.26.0, no `land()`) recorded `stage-stopped` and ended the run. Fix: the driver tells each session whether it merges, for example an environment variable set at launch beside `PSR_RUN_MARKER` (such as `PSR_DRIVER_MERGES=1`), and `PLAN.md` / `stage-run.md` say to merge under `merge: auto` unless that marker is set, never inferring it from repository files. Until then, restarting `/plan-run-local` on this plan can stall the same way.
- **Why parked:** found while resuming S4; no stage of this plan has the driver launch contract in its Artifacts, and it is a fix to the driver/session handoff rather than S4's handoff wording.
- **Went to:**

### The local driver does not check issue snapshots before a run

- **From:** S6 (issue batches become a plan)
- **What:** `plan_run_local.py` does not run `issue_batch.py check --park` when a run of an issue-batch plan starts or resumes. Parking an issue whose AI prompt changed after its snapshot relies on the orchestrator running the check, as `commands/plan-stages.md` › *Issue batches* says. Add a driver step that runs the check before the first stage and on `--resume`, and sets a parked stage aside as a blocker.
- **Why parked:** `plan_run_local.py` is outside this stage's Artifacts; the check itself is built and tested.

### Issue batches cover one repository only

- **From:** S6 (issue batches become a plan)
- **What:** `issue_batch.py build` refuses issue references from more than one repository, so a batch cannot become a multi-repository plan (`## Repositories` rows, `repo` cells). Supporting it means one stage per issue in the issue's own repository and a `final-merge` lookup per repository.
- **Why parked:** not asked for by this plan (D-12 covers one integration branch); a separate change if a cross-repository batch is ever needed.

### Test the driver-started headless closeout against a real closeout session
- **From:** S8 · 2026-12-20
- **What:** At the end of a complete `run: to-end` run, the local driver (`Driver.closeout()` in `skills/staged-rollout/scripts/plan_run_local.py`) launches `/plan-staged-rollout:plan-close --unattended` headless on the stage sessions' fixed allow list, with run marker `closeout`. If a repository's closeout needs a command that list lacks (the S3 entry on adding commands to the allow list), the closeout ends `not ok` and the person must run `/plan-close` by hand. The unit tests stub the launch; no real closeout session has run under the driver. Run one on a small sample plan and confirm the closeout finishes, the run review is copied into the final PR body, and the queue is left for the merge yes.
- **Why parked:** a real headless closeout needs a live sample plan and repository, outside S8's acceptance, which is unit-tested only.
- **Went to:**

### Add a run-blocked row to the run-local command's status table
- **From:** S8 · 2026-12-20
- **What:** `commands/plan-run-local.md` has no row for `STATUS: run-blocked` in its table of what the orchestrator does with each driver status; the orchestrator reaches it only through the "anything else" row. A row should tell the orchestrator to point the person at the run review (`.plan/RUN-REVIEW.md`, which opens with the blockers, where to look and the resume command) and to offer no merge for a stopped run.
- **Why parked:** S8 touched that file only for the `plan-complete` row; the wider status wording is the S1 parked entry on naming the run-to-end driver statuses.
- **Duplicates:** Name the run-to-end driver statuses in the run-local command and reference docs
- **Went to:**

### Put the owner's critical patterns where a run reads them
- **From:** S9 · 2026-12-20
- **What:** A run to the end reads `Critical:` lines only from the plan's `PLAN.md`, the repository's root `CLAUDE.md` on the default branch and the owner's user-level `CLAUDE.md`. The owner's patterns were added to the `wow` plugin's `approval-policy.md` reference (claude-lab repository), which no run reads, so they do not apply to any run yet. Copy the line into the user-level `CLAUDE.md` that the `wow` payload ships (or into a repository's or plan's).
- **Why parked:** the stage's files were the two reference docs and the changelog only.
- **Went to:**

### Name the run's final ask as an exception in the wow merge digest
- **From:** S9 · 2026-12-20
- **What:** The `wow` payload's user-level `CLAUDE.md` (claude-lab repository) says no `Merge?` dialog comes before the merge guard's prompt. The final ask of a run to the end is such a dialog; `git-workflow.md` § The merge ask now states the exception, the digest does not.
- **Why parked:** the digest file was outside the stage's files.
- **Went to:**

### Launch the final review's fix round as driver sessions on a cheaper model
- **From:** S11 · 2026-12-20
- **What:** Under `run: to-end`, the final review (SF) runs its one fix round and its second review as subagents of its own session, so the "cheaper model builds" rule depends on which model SF gives its subagent. Having the local driver (`plan_run_local.py`) launch the fix round and the second review as separate sessions with their own model flags would enforce the tier mechanically, the same way stage sessions are.
- **Why parked:** outside S11's scope (the fix-round sort, limit and diff checks); it changes the driver's launch model, which is the next plan's tier-ladder territory.

### Older plans' final-review stage file has no fix-round step
- **From:** S11 · 2026-12-20
- **What:** A plan scaffolded before the fix round existed has a `.plan/stage-f-review.md` without the `run: to-end` fix-round step, so its SF reads the rule only from the skill's `SKILL.md`. A small check (in preflight or at SF start) could note a stale SF stage file under `run: to-end` and point at the template step, or SF could be told to regenerate that section from the template.
- **Why parked:** the template and `SKILL.md` carry the rule; updating in-flight plans' stage files is a separate, cross-plan concern.

### Build the per-unit tier ladder (the programme's next plan)
- **From:** SF · 2026-12-20
- **What:** The second plan of the "run non-critical work to the end" programme (`PROGRAMME.md` at the repository root, item 2, `plan-tier-ladder`): in a run to the end, each unit first runs on the cheapest allowed model, retries against script checks, and climbs to the stage's booked tier only when the checks fail, with an outcome log recording which tier finished each unit. It builds on the local driver (`skills/staged-rollout/scripts/plan_run_local.py`) and its run-to-end launch. The S11 entry on launching the final review's fix round as driver sessions on a cheaper model belongs to the same territory.
- **Why parked:** a separate plan by design: the programme split it out of `run-to-end` so it is released on its own.
- **Went to:**

### File the plan's parked issues through the run's queue after the merge yes
- **From:** SF · 2026-12-20
- **What:** In a run to the end, closeout runs headless and unattended, so it files no parked issue: the final PR body shows the proposed issue set as "proposed, not applied". The run's design meant that filing to join the run's queue of outward posts, executed only after the person's `merge and post as listed` answer. The queue cannot hold it today: `queue_entry()` in `skills/staged-rollout/scripts/plan_run_local.py` refuses any item that names no existing issue or PR number, because only the plan's own issues and PRs may be targeted. So after a complete run the proposed issues are filed by nobody unless the person runs the filing by hand. Add a queue item kind for "create the issues of the proposed set" (target: the plan's own repository, text: each proposed issue's full body, shown in the final ask), executed by `run_review.py post` after the merge, filling each entry's `Went to:` line.
- **Why parked:** found by the final review; no stage built this route (the queue stage noted the refusal, the run-review stage built the executor for existing targets only), and it is new work, not a fix to a failing check.
- **Went to:**

### Show the run flag on the plan template's example flags line
- **From:** SF · 2026-12-20
- **What:** New plans run to the end unless their author chooses to watch, and bootstrap (`commands/plan-stages.md` step 5) writes `run: to-end` with `merge: auto`, or `run: watch`, first on the plan flags line. The plan template (`skills/staged-rollout/references/templates/PLAN.md`) defines the `run` flag in its flags paragraph, but its example `Plan flags:` line still reads `merge: manual` · `plan-dir: delete` · `final-merge: …` with no `run` entry. A reader of the template sees an example that contradicts the default. Put `run: to-end` · `merge: auto` on the example line (matching `plan-stages.md`'s example) and check the template tests still pass.
- **Why parked:** the template's example line was outside the flag stage's and the handoff stage's files; both noted it.
- **Went to:**

## Proposed issue set

<!-- Written by SF on its clean pass and rewritten from scratch each time; empty
until then. A plan whose SF left this section empty is walked flat at
closeout, one issue per entry. -->

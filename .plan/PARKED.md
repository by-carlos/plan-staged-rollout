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

## Proposed issue set

<!-- Written by SF on its clean pass and rewritten from scratch each time; empty
until then. A plan whose SF left this section empty is walked flat at
closeout, one issue per entry. -->

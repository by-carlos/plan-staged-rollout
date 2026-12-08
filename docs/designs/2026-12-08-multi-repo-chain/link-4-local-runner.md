# S4 — Multi-repository support in the local runner

> First read `README.md` in this folder (Chain rules, Requirements, Frozen
> decisions) and the Progress log notes of every earlier link. This is one
> link of a chain of sessions, not a staged-rollout plan: no `.plan/` drives
> this work, and the plugin's plan commands are what it changes, not how it
> runs. Work on `feat/multi-repo`; this link ends
> when its Acceptance passes and the finish steps in Chain rules are done.
> Also read the S1 notes in `README.md` › Progress log for `multi_repo.py` and the record format.

## Goal

Make the local runner (`/plan-run-local`) launch a stage in the repository it
belongs to through the shared `multi_repo.py` start, tell the person which
repository each stage ran in, and bind to the right plan when several plan
branches exist (D-4, D-8, D-17).

## Steps

- [ ] `plan_run_local.py`: before launching anything, check every `repo` row
  of the plan — clone present, a git repository, `origin` URL matching the
  row, `origin/plan-<slug>` present — and report all problems at once; a
  failing check blocks the stage and names the path.
- [ ] `plan_run_local.py`: launch a stage whose `repo` is X by calling the
  `multi_repo.py` start (worktree from the sibling clone, branch, ledger
  record), and pass the sibling paths to the stage session (for example
  `--add-dir`) so it can write there.
- [ ] `plan_run_local.py`: the events line, the status row and the halt text
  carry the repo (and branch or PR) for a stage outside home.
- [ ] `plan_run_local.py`: bind to the checked-out plan branch, and stop
  naming the branches when several `plan-*` branches exist and none is
  checked out.
- [ ] `commands/plan-run-local.md` documents all of it.
- [ ] Tests in `skills/staged-rollout/tests/test_plan_run_local.py`: the
  X-repo launch, the launched command carrying the sibling paths, the
  start-time check reporting several problems at once, the repo text in
  events, status and halts, and the several-branches stop.
- [ ] Add the `CHANGELOG.md` entry under `## [Unreleased]`; no version bump.

## Acceptance

Full check: `python3 scripts/validate_plugin.py` and `python3 -m pytest
skills/staged-rollout/tests -q` pass, plus:

- Tests show the X-repo launch, the launched command with the sibling paths,
  the all-at-once start check, the repo text and the several-branches stop.
- The existing `test_plan_run_local.py` cases pass unedited.
- Existing single-repository fixtures and tests pass unedited:
  `git diff main -- skills/staged-rollout/tests/fixtures` shows no change to
  existing fixture files.

## Artifacts

- `skills/staged-rollout/scripts/plan_run_local.py`
- `commands/plan-run-local.md`
- `skills/staged-rollout/tests/test_plan_run_local.py`
- `CHANGELOG.md`

`plan_run_local.py` was also edited by S1; S4 depends on S1. `CHANGELOG.md`
is shared with S2 and S3 (same wave); all append under Unreleased, and the
order does not matter. No secrets are involved.

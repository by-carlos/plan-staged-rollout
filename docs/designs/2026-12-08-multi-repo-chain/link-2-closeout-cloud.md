# S2 — Per-repository closeout, cloud refusal and `--plan`

> First read `README.md` in this folder (Chain rules, Requirements, Frozen
> decisions) and the Progress log notes of every earlier link. This is one
> link of a chain of sessions, not a staged-rollout plan: no `.plan/` drives
> this work, and the plugin's plan commands are what it changes, not how it
> runs. Work on `feat/multi-repo`; this link ends
> when its Acceptance passes and the finish steps in Chain rules are done.
> Also read the S1 notes in `README.md` › Progress log for the ledger record and `multi_repo.py`.

## Goal

Make closeout and the cloud runner multi-repository aware: `/plan-close`
opens one plan→`main` PR per touched repository and merges none, can be
re-run after a partial result, and `/plan-run-cloud` refuses a plan with a
non-empty `repos` table and gains `--plan <slug>` (D-7, D-8, D-9).

## Steps

- [ ] Put the decidable logic in a testable function in
  `skills/staged-rollout/scripts/multi_repo_close.py`: which repositories
  were touched (X's `plan-<slug>` ahead of its default branch; the others
  reported "no changes, no PR"), their order (`repos` row order, home last),
  and the cloud refusal check. It reads the repos table and the ledger record
  through `multi_repo.py`.
- [ ] `commands/plan-close.md`: one plan→`main` PR per touched repository in
  `repos` order, home last; each merge its own yes using that repository's
  `final-merge` type; the `origin` of each sibling clone is compared with its
  row URL before anything is pushed or opened; the open-PR gate reads the
  ledger record per repository; a partial state named in the report. It
  never merges.
- [ ] Make closeout re-runnable: skip a repository whose PR is merged, reuse
  one that is open, record each PR link in the home ledger, and end the
  report with the next command and the forward-only rule.
- [ ] `commands/plan-run-cloud.md` and
  `skills/staged-rollout/references/remote-driver.md`: refuse a non-empty
  `repos` table with a clear message; add `--plan <slug>` (one `plan-*`
  branch is used; several is a hard stop without `--plan`).
- [ ] Tests in `skills/staged-rollout/tests/test_multi_repo_close.py`: touched
  versus untouched repositories, the order, the refusal, a re-run after one
  repository merged and another failed, an `origin` mismatch, and an open
  stage PR in X blocking closeout.
- [ ] Add the `CHANGELOG.md` entry under `## [Unreleased]`; no version bump.

## Acceptance

Full check: `python3 scripts/validate_plugin.py` and `python3 -m pytest
skills/staged-rollout/tests -q` pass, plus:

- A test shows the cloud refusal logic rejecting a plan whose `repos` table
  is not empty (Done check 3).
- A test shows the closeout logic producing one plan→`main` PR per touched
  repository, in `repos` row order with home last, and merging none of them
  (Done check 4).
- Tests show the re-run (skip merged, reuse open, links in the home ledger)
  and the "no changes, no PR" report for an untouched repository.
- Existing single-repository fixtures and tests pass unedited:
  `git diff main -- skills/staged-rollout/tests/fixtures` shows no change to
  existing fixture files.

## Artifacts

- `commands/plan-close.md`
- `commands/plan-run-cloud.md`
- `skills/staged-rollout/references/remote-driver.md`
- `skills/staged-rollout/scripts/multi_repo_close.py`
- `skills/staged-rollout/tests/test_multi_repo_close.py`
- `CHANGELOG.md`

`CHANGELOG.md` is shared with S3 and S4 (same wave); all append under
Unreleased, and the order does not matter. No secrets are involved.

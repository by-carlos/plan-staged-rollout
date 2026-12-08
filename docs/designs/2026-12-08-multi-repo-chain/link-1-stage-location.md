# S1 — Ledger record of where a stage lives, and the checks that read it

> First read `README.md` in this folder (Chain rules, Requirements, Frozen
> decisions) and the Progress log notes of every earlier link. This is one
> link of a chain of sessions, not a staged-rollout plan: no `.plan/` drives
> this work, and the plugin's plan commands are what it changes, not how it
> runs. Work on `feat/multi-repo`; this link ends
> when its Acceptance passes and the finish steps in Chain rules are done.
> Also read the S0 notes in `README.md` › Progress log for the parser part of `multi_repo.py`.

## Goal

Let a stage that lives in another repository be found, and start it in one
shared place. This stage chooses and documents the ledger's "where a stage
lives" record (D-14), makes the checks that look for stage branches in the
home repository read it (D-5), and adds the shared X-stage start to
`multi_repo.py` (D-17). S2, S3 and S4 consume it.

## Steps

- [ ] Choose the record's wording (D-14) and document it in
  `skills/staged-rollout/references/templates/LEDGER.md` as its own `##`
  section, never under `## Status`, leaving the ledger table's existing
  columns unchanged and unordered.
- [ ] Extend `skills/staged-rollout/scripts/multi_repo.py` (S0 created its
  parser part) with the record reader and its validation (D-5): the repo is a
  `repos` row; the branch matches `plan-<slug>-s<N>(-redo-<K>)?`; the PR's
  owner, repo, base and head match; refs reach git as `refs/heads/<branch>` or
  after `--`.
- [ ] With no record and a non-empty `repo`, the reader looks for the branch
  in `../<name>` (local and origin) and resumes it. A PR lookup that is
  unreachable or unauthorised is a stop naming repo and call — never read as
  merged or not merged.
- [ ] Add the X-stage start to `multi_repo.py`: fetch X; check `../<name>`
  exists, is a git repository and has an `origin` matching the row URL;
  create the worktree `../<name>-<slug>-s<N>` and branch `plan-<slug>-s<N>`
  from `origin/plan-<slug>` (stop on divergence); write the ledger record
  (repo and branch) to the home ledger. S3's protocol and `/stage-run` and
  S4's runner call it.
- [ ] Make `plan_run_local.py`'s stage-head lookup and `renumber_stages.py`'s
  live-stage check (`branch_stage_ids`) read the record when present, falling
  back to today's home-branch search when absent. Where the preflight heal of
  a merged stage to `done`, the dependency gate and teardown are scripted,
  they read it too; where they are prose only in `templates/PLAN.md`, the
  prose change is S3's and this stage only provides the reader.
- [ ] Check the record section against all four ledger readers —
  `hooks/session-start`, `plan_run_local.py`, `renumber_stages.py` and
  `skills/staged-rollout/scripts/ledger_slice.py` — and fix any that
  misreads it.
- [ ] Tests in `skills/staged-rollout/tests/test_stage_location.py`: each
  check finds a stage in another repository from the record; no record
  behaves as today; a forged branch, a foreign PR and a repo that is not a
  row are rejected; no record with the branch present in `../<name>` resumes;
  a failing PR lookup stops naming repo and call; the X-stage start (with a
  mismatched `origin`, a diverged local branch and a missing clone);
  all four ledger readers over a ledger carrying the record section.
- [ ] Add the `CHANGELOG.md` entry under `## [Unreleased]`; no version bump.

## Acceptance

Full check: `python3 scripts/validate_plugin.py` and `python3 -m pytest
skills/staged-rollout/tests -q` pass, plus:

- Tests show each check finds a stage living in another repository from the
  record, and behaves as today when there is no record.
- Tests show the record validation, the resume with no record, the
  unreachable-lookup stop, the X-stage start and the four ledger readers, as
  listed in Steps.
- Existing single-repository fixtures and tests pass unedited:
  `git diff main -- skills/staged-rollout/tests/fixtures` shows no change to
  existing fixture files.

## Artifacts

- `skills/staged-rollout/references/templates/LEDGER.md`
- `skills/staged-rollout/scripts/multi_repo.py`
- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/scripts/renumber_stages.py`
- `skills/staged-rollout/scripts/ledger_slice.py`
- `hooks/session-start`
- `skills/staged-rollout/tests/test_stage_location.py`
- `CHANGELOG.md`

`CHANGELOG.md` is shared with every other stage; each appends under
Unreleased. `multi_repo.py` was created by S0; S1 depends on S0. No secrets
are involved.

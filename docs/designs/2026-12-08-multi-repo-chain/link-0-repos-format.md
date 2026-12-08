# S0 — Format, validator and bootstrap for `repos`

> First read `README.md` in this folder (Chain rules, Requirements, Frozen
> decisions) and the Progress log notes of every earlier link. This is one
> link of a chain of sessions, not a staged-rollout plan: no `.plan/` drives
> this work, and the plugin's plan commands are what it changes, not how it
> runs. Work on `feat/multi-repo`; this link ends
> when its Acceptance passes and the finish steps in Chain rules are done.
> Also read `docs/designs/2026-12-08-kept-plans-and-multi-repo.md`, Decisions 2 and 3.

## Goal

Give the plan format its multi-repository vocabulary — the `repos` table and
the trailing `repo` stage-index column — and make the validator, the
positional readers and `/plan-stages` bootstrap agree on it. The `repos`
table parser and validator live in one shared module, which every later
reader uses (D-2, D-17). Every later stage builds on this format (protocol
text is S3's; the `DECISIONS.md` entries are S5's).

## Steps

- [ ] Record the starting state: before changing anything, run each command in Frozen decisions › Starting state (D-15) on the `feat/multi-repo` commit this link starts from, and add a *Starting state* block to `README.md` › Progress log with the commit, each command's result (pass, fail or skip) and the real output tail. Fix nothing that fails here.
- [ ] Add the `repos` table and the trailing `repo` stage-index column (added
  last, after `estimate`) to
  `skills/staged-rollout/references/templates/PLAN.md` — format only; the
  protocol text is S3's.
- [ ] Create the parser part of `skills/staged-rollout/scripts/multi_repo.py`
  (S1 extends it): read the `repos` table; strict name regex (one safe path
  segment — no `/`, `\`, `:`, `..`, leading `-` or `.`); the child-of-parent
  path check; a `repo` cell must name a row; a URL with userinfo is rejected.
- [ ] Teach `scripts/validate_plugin.py` (and any index parser it uses) to
  call that module, so the validator and every runtime reader share one
  check.
- [ ] Confirm the positional readers (`renumber_stages.py` `parse_index`,
  `plan_run_local.py`, `hooks/session-start`) tolerate the extra trailing
  column, with tests in `skills/staged-rollout/tests/test_multi_repo_format.py`.
- [ ] Extend `commands/plan-stages.md` so bootstrap fills `repos` (name, URL,
  `final-merge` via `scripts/final_merge.py` per repository), strips userinfo
  from any URL it reads from `origin`, compares the sibling clone's `origin`
  with the row URL (stopping on a mismatch), and creates and pushes
  `plan-<slug>` in each listed repository's sibling clone, after the same
  commit OK. Bootstrap is the only place that creates X's `plan-<slug>`.
- [ ] Add one multi-repository example under `examples/multi-repo/`: a home
  plan with a `repos` table naming one other repository by a placeholder URL
  (no real host, no userinfo).
- [ ] Add the `CHANGELOG.md` entry under `## [Unreleased]`; no version bump.

## Acceptance

Full check: `python3 scripts/validate_plugin.py` and `python3 -m pytest
skills/staged-rollout/tests -q` pass, plus:

- The validator accepts the `examples/multi-repo/` plan and rejects a `repo`
  naming no `repos` row, an unsafe name (including Windows-style names such
  as `..\x` and `C:\x`, and a leading `-`) and a URL with userinfo; a test
  shows bootstrap's userinfo stripping (tests in `test_multi_repo_format.py`).
- The index readers parse a 10-column index (test).
- Existing single-repository fixtures and tests pass unedited:
  `git diff main -- skills/staged-rollout/tests/fixtures` shows no change to
  existing fixture files.
- The *Starting state* block lists every command with a result.

## Artifacts

- `skills/staged-rollout/references/templates/PLAN.md`
- `skills/staged-rollout/scripts/multi_repo.py`
- `scripts/validate_plugin.py`
- `commands/plan-stages.md`
- `examples/multi-repo/`
- `skills/staged-rollout/tests/test_multi_repo_format.py`
- `CHANGELOG.md`

No secrets are involved.

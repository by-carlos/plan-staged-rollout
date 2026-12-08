# S3 — Multi-repository stage protocol and `/stage-run`

> First read `README.md` in this folder (Chain rules, Requirements, Frozen
> decisions) and the Progress log notes of every earlier link. This is one
> link of a chain of sessions, not a staged-rollout plan: no `.plan/` drives
> this work, and the plugin's plan commands are what it changes, not how it
> runs. Work on `feat/multi-repo`; this link ends
> when its Acceptance passes and the finish steps in Chain rules are done.
> Also read the S1 notes in `README.md` › Progress log for the ledger record format and the shared `multi_repo.py` start S1 built.

## Goal

Write the multi-repository rules into the protocol every runner follows, make
`/stage-run` implement them by calling the shared `multi_repo.py` start, and
prove them end to end with a scripted two-repository test (D-4, D-5, D-6,
D-8, D-17).

## Steps

- [ ] `skills/staged-rollout/references/templates/PLAN.md` (operating
  protocol, preflight, finish) and `templates/RUNNER.md`: the multi-repository
  rules — sibling clone, stage start through `multi_repo.py` (fetch X, cut
  from `origin/plan-<slug>`, stop on divergence), stage branch and PR in
  repository X, every ledger write for the stage on the home plan branch,
  worktree `../<name>-<slug>-s<N>`. A single-repository plan's protocol text
  path stays unchanged.
- [ ] Per-repository protocol details: the Artifacts check runs with the home
  stage file and `--base` X's `origin/plan-<slug>`; decisions in force reads
  X's `DECISIONS.md` when it exists; the Starting state is recorded per
  repository.
- [ ] Preflight's reconcile, heal-to-done, dependency gate and teardown read
  the ledger record (S1's reader) where the protocol is prose.
- [ ] `commands/stage-run.md` implements the rules, calls `multi_repo.py` for
  the start, and the plan choice of D-8: it asks when several `plan-*`
  branches exist and none is checked out.
- [ ] `skills/staged-rollout/SKILL.md`: the Git model gains a short
  multi-repository paragraph pointing at PLAN.md.
- [ ] The scripted end-to-end test `test_multi_repo_e2e.py`: two temp
  repositories with local bare remotes and a stubbed `gh`/PR creation,
  running two stages of the `examples/multi-repo/` plan in X through
  `multi_repo.py` itself (not a replay of its git commands).
- [ ] Add the `CHANGELOG.md` entry under `## [Unreleased]`; no version bump.

## Acceptance

Full check: `python3 scripts/validate_plugin.py` and `python3 -m pytest
skills/staged-rollout/tests -q` pass, plus:

- The end-to-end test passes and shows: the stage worktree comes from the
  sibling clone `../<name>` at `../<name>-<slug>-s<N>`; its branch
  `plan-<slug>-s<N>` is cut from that repository's `origin/plan-<slug>`; the
  home ledger records repository, branch and PR link; the stage evidence is
  committed on the home `plan-<slug>` (Done check 5); the second stage in X
  starts from the first stage's merged work.
- The Artifacts check for an X stage runs with the home stage file and X's
  base, and reports `match` for a stage that stayed in its list.
- A single-repository plan's protocol text path is unchanged.
- Existing single-repository fixtures and tests pass unedited:
  `git diff main -- skills/staged-rollout/tests/fixtures` shows no change to
  existing fixture files.

## Artifacts

- `skills/staged-rollout/references/templates/PLAN.md`
- `skills/staged-rollout/references/templates/RUNNER.md`
- `commands/stage-run.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_multi_repo_e2e.py`
- `CHANGELOG.md`

`CHANGELOG.md` is shared with S2 and S4 (same wave); all append under
Unreleased, and the order does not matter. `templates/PLAN.md` was also
edited by S0; S3 depends on S0 and S1. No secrets are involved.

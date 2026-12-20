# S11 — Review and one fix round

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 11`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read the ledger notes of S2 (classing against the frozen list), S8
> (review sections) and S10 (the cold-read marker), and the SF section of `SKILL.md` plus the `DECISIONS.md`
> entries it amends.

## Goal

Let a `run: to-end` run review its own work, fix clear defects once with a cheaper
model, and raise everything else (D-11). It amends the texts that forbid
unattended fixes today, and its findings are sections in S8's review.

## Steps

- [x] Specify the findings sort as D-11 states it: fixable (a clear defect
  inside the run's own files) versus raise-only; write it as a function the
  tests can call.
- [x] Add the fix round: one round by the cheaper model; each fix classed
  against the frozen list from S2; more than the limit in D-10, or any file
  outside the run, means no fixes and a "needs rework" raise.
- [x] Add the second review: it reads the fixes plus the code they touch while
  scripts re-run every check, and it only raises; it never fixes.
- [x] Add the findings section to the run review (fixed and raised).
- [x] Amend the plugin texts D-11 names: the `DECISIONS.md` entries on
  unattended stage adding and on SF fixes, and the SF section of `SKILL.md` and
  its template, scoped to `run: to-end` so a plan without it is unchanged;
  cold-read misses found by SF are classed as fixes under D-11.
- [x] Add unit tests: the sort puts a pre-existing issue under raise-only; a
  fix touching a frozen path is refused; the rework limit stops the round (one
  test at the limit and one above it); the second review never edits; a plan
  without the flag keeps today's refusal.
- [x] Add a `CHANGELOG.md` line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_fix_round*.py'`
  passes, including the rework-limit tests (paste the output).
- `grep -n "unattended" DECISIONS.md` shows the amended entries and
  `git diff -- skills/staged-rollout/SKILL.md` shows the SF section change.
- `python3 -m unittest discover -s skills/staged-rollout/tests` passes in full,
  and `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `skills/staged-rollout/scripts/run_review.py`
- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/references/templates/stage-f-review.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_fix_round.py` (new)
- `DECISIONS.md`
- `CHANGELOG.md`

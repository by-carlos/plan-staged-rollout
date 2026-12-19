# S1 — Driver continues past blockers

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 1`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read S0's ledger notes for the flag function this stage calls.

## Goal

Under `run: to-end`, make the local driver keep starting every stage that does
not depend on a blocked one and stop only when nothing is runnable or a limit is
hit (D-6). S5 consumes the blocked-continue state this stage defines; S6 reuses
the driver loop.

## Steps

- [x] Read the driver's scheduler in `plan_run_local.py` and note where it stops
  on a blocked or failed stage today.
- [x] Under the flag only, on a blocked or failed stage: record it as blocked,
  mark every stage that depends on it (directly or transitively) as not
  runnable, and continue with the remaining runnable set. Without the flag the
  loop is untouched.
- [x] Stop only when the runnable set is empty or an existing limit is reached;
  end the run with a final state that lists done, blocked and not-run stages,
  and the plan left open (D-6).
- [x] Make `--resume` class every in-flight stage (commits or an open PR) into
  the blockers, and have the start notice tell the operator to keep the
  machine awake (D-6).
- [x] Keep the existing concurrency rules (live-sibling refusal, wave limits)
  exactly as they are.
- [x] Add a fixture plan (one stage blocked, one dependent, one independent)
  and unit tests: the independent stage runs, the dependent does not, the run
  ends with the expected state; the same fixture without the flag stops at the
  blocker as today; a fixture with an in-flight stage (commits, an open PR) is
  classed as a blocker on `--resume`.
- [x] Document the behaviour in `SKILL.md`'s unattended section; add a
  `CHANGELOG.md` line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_run_continue*.py'`
  passes: with the flag, the independent stage runs after the blocker and the
  dependent stage is not started (paste the output).
- The same test file shows the no-flag run stopping at the blocker, and
  `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_run_local.py'`
  still passes.
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_run_continue.py` (new)
- `skills/staged-rollout/tests/fixtures/run-to-end-blocked-plan/` (new)
- `CHANGELOG.md`

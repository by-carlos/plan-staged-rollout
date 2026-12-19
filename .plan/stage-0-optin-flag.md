# S0 — Opt-in flag contract and starting state

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 0`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read `skills/staged-rollout/SKILL.md` (the unattended section) and the
> plan-flags parsing in `skills/staged-rollout/scripts/plan_run_local.py`.

## Goal

Define the one opt-in switch that every later stage reads, and record what the
checks look like before the plan changes anything. The flag and its parsing are
consumed by S1, S2, S3 and S4; a plan that does not set it must behave exactly as
today.

## Steps

- [ ] Record the starting state: before changing anything, run each command in Frozen decisions › Starting state on the commit this stage branch starts from, and fill LEDGER.md › S0 › Starting state with the commit, each command's result (pass, fail or skip) and the real output tail. Fix nothing that fails here. Record one block per repository a stage changes, home first, each from that repository's `origin/plan-run-to-end` and run in its clone.
- [ ] Confirm D-3 is answered in `PLAN.md`. If it is still pending, record a
  block through the plan's *Recording a block* path and stop: this stage and
  every stage that reads the flag wait on it.
- [ ] Add a parser for the opt-in flag on the plan flags line, spelled as D-3
  records it, to `plan_run_local.py`: absent reads as off, as does the watch value D-3
  names; the run value reads as on; an unknown value is refused and named. On with a `merge` flag
  other than `auto` is refused with a message saying which flag is missing.
- [ ] Expose one function that later stages call to ask "is this run opted in",
  so no stage re-parses the line.
- [ ] Document the flag in `SKILL.md` (unattended section) and in the plan
  template's flags paragraph, stating that absent means today's behaviour.
- [ ] Add unit tests: absent = off; on with `merge: auto` = on; on with
  `merge: manual` refused; unknown value refused; the existing fixtures
  behave unchanged.
- [ ] Add an entry to `DECISIONS.md` for the flag (D-13) and a line under
  `## [Unreleased]` in `CHANGELOG.md`.

## Acceptance

- The Starting state block in `.plan/LEDGER.md` › S0 lists every command from
  Frozen decisions › Starting state, for each repository a stage changes, with
  a result (pass, fail or skip) and an output tail.
- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_run_flag*.py'`
  passes and covers the five cases above (paste the real output).
- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_run_local.py'`
  passes unchanged (a plan that does not opt in behaves as today).
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/references/templates/PLAN.md`
- `skills/staged-rollout/tests/test_run_flag.py` (new)
- `DECISIONS.md`
- `CHANGELOG.md`

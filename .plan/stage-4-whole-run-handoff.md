# S4 — Run-to-end default and whole-run handoff

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 4`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read S0's ledger notes for the flag parsing, and the end-of-bootstrap
> step in `commands/plan-stages.md` and the end announcement in
> `commands/stage-run.md`.

## Goal

Make run-to-the-end the default for a new plan and let every end announcement
offer the whole run, not only the next stage (D-3, D-17). A plan with no `run`
entry keeps today's wording.

## Steps

- [ ] In `commands/plan-stages.md`, add the one creation question D-3 words and
  write `run: to-end` (with `merge: auto`) or `run: watch` on the plan flags
  line from the answer.
- [ ] In `commands/plan-stages.md` step 11 and `commands/stage-run.md` step 7,
  make the end announcement of a `run: to-end` plan offer the whole run
  (`/plan-staged-rollout:plan-run-local`) as the desktop-app card and the
  printed command next to the next-stage chip; bootstrap's card starts the
  whole run when wave 0 has no `human` or `live` stage (D-17).
- [ ] Leave a plan with no `run` entry on today's wording, unchanged.
- [ ] Park the VS Code route (D-17) as follow-up work in `PARKED.md` through
  `parked.py append`, never by hand.
- [ ] Document it in `SKILL.md`; add a `CHANGELOG.md` line under
  `## [Unreleased]`.
- [ ] Add `tests/test_whole_run_handoff.py`: a `run: to-end` plan's end
  announcement names `plan-run-local`; a plan with no `run` entry keeps
  today's wording.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_whole_run_handoff*.py'`
  passes (paste the output), or an equivalent grep shows both wordings.
- `python3 -m unittest discover -s skills/staged-rollout/tests` passes in full.
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `commands/plan-stages.md`
- `commands/stage-run.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_whole_run_handoff.py` (new)
- `CHANGELOG.md`

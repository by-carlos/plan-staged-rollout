# S5 — Partial close

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 5`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read S1's ledger notes for the blocked-continue state, S2's for the
> critical-row state, and `commands/plan-close.md`.

## Goal

Let a run that stopped with blocked or critical stages still be closed, but only
by an explicit `/plan-close` (D-6): the final review runs over the finished
stages, `/plan-close` accepts the unfinished rows, lists them first, and carries
them over as parked work. Nothing is closed or deleted automatically. S8 builds
the run review on this state.

## Steps

- [ ] Read the closeout gates in `commands/plan-close.md` that refuse a plan
  with non-`done` rows today.
- [ ] Under the flag, make an explicit `/plan-close` accept `blocked` and
  critical rows: the final review stage runs over the done subset, and each
  unfinished row becomes a parked-work entry (through `parked.py append`, never
  by hand) so it carries over to the next plan or to tickets.
- [ ] Make sure a stopped run never starts closeout by itself: it leaves the plan
  open and records the stopped state S8 reads.
- [ ] Mark the plan state as partial when any row is unfinished; without the
  flag the refusal stays.
- [ ] Add unit tests over the S1 fixture plan: the stopped run is not closed
  automatically; an explicit close of the plan with one blocked stage reaches a
  partial close; a plan without the flag is refused as today.
- [ ] Document the partial close in `commands/plan-close.md` and `SKILL.md`; add
  a `CHANGELOG.md` line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_partial_close*.py'`
  passes: the stopped run stays open, the explicit close of the flagged fixture
  plan with one blocked stage closes partially, its blocked row is a parked
  entry, and the unflagged plan is refused (paste the output).
- `python3 -m unittest discover -s skills/staged-rollout/tests` passes in full.
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `commands/plan-close.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/tests/test_partial_close.py` (new)
- `CHANGELOG.md`

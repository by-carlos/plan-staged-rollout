# S8 — Run review file and single final ask

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 9`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read the ledger notes of S2 (diff-check result lines), S3 (queued
> posts and the queue file) and S5 (stopped-run and partial-close state).

## Goal

Make a run end with one readable review and one merge ask per repository (D-7),
and keep that review readable while the run is still going. S10 and S11 add
sections to the generator this stage builds, so it is written as a list of
sections, not as one block of text.

## Steps

- [x] Add a generator that writes `.plan/RUN-REVIEW.md` from the ledger, the
  queue, the diff-check lines and the stopped-run state, with the `UPDATED`
  line and the `RUN:` header, in the section order D-7 gives. Each section is
  its own function so later stages add sections without editing others.
- [x] Driver: regenerate the file after every unit, written atomically (temp
  file + rename), then committed and pushed; run the token scan (D-16) first.
- [x] `/plan-close`: copy the file into the final PR body.
- [x] Complete run: closeout runs by itself with its declared defaults, then
  exactly one `Merge?` ask per repository with the two answers D-7 names.
  Stopped run: no merge offer, only the resume command and the blockers.
- [x] Name the queue executor: it runs the queue (S3's file) only after the
  merge yes, and the ask shows each item's full text (D-5).
- [x] Add unit tests: the file regenerates after each unit; a process killed
  mid-write leaves the previous complete file; the blocker section comes
  first; a complete all-`auto` run asks exactly one question per repository
  (an N-repository fixture; count asks and status lines in the driver test);
  a stopped run offers no merge; queued items survive closeout and post only
  after the merge yes.
- [x] Document it in `SKILL.md` and `commands/plan-close.md`; add a
  `CHANGELOG.md` line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_run_review*.py'`
  passes, including the one-question-per-repository test, the kill-mid-write
  test, the queue-survival test and the blockers-first test (paste the
  output).
- `python3 -m unittest discover -s skills/staged-rollout/tests` passes in full.
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `skills/staged-rollout/scripts/run_review.py` (new)
- `skills/staged-rollout/scripts/plan_run_local.py`
- `commands/plan-close.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_run_review.py` (new)
- `DECISIONS.md`
- `CHANGELOG.md`

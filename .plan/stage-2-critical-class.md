# S2 — Critical class, frozen list and diff check

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 2`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read `skills/staged-rollout/references/risk-paths.md` and S0's ledger
> notes.

## Goal

Make a run never start a critical unit and never merge a unit whose diff touches
a frozen critical path (D-4); the driver, not the session, does the merge after
the check. S5 consumes the critical-row state, S6 classes each issue with this,
S9 supplies an owner's own patterns in the format this stage defines, S8 shows
the diff-check result lines, and S11 classes each fix against the frozen list.

## Steps

- [ ] Define the critical list as D-4 states it: the plugin's risk paths, the
  agent-control class and a plan/repo `Critical:` line. Document the line's
  format in `references/risk-paths.md` (generic mechanism only, no owner
  patterns).
- [ ] Add a helper that builds the list, anchors it to the default-branch commit
  recorded at the start yes, and rebuilds it from that commit on every check and
  on `--resume`; and a classifier that maps each unit to standard or
  critical-or-unclear using its `gate` field.
- [ ] Driver: show unclear units in the start notice, default them to `human`
  (not started); a unit found unclear mid-run is parked, not started.
- [ ] Driver: after each unit, check the pushed branch with the diff D-4 names
  (renames and deletes visible, file-mode changes included) against the frozen
  list. On a match leave the stage PR open, park the unit and write one result
  line naming the matching path. On no match and green required checks, the
  driver merges the stage PR into the plan branch; the session never does.
- [ ] Record the lifted driver contract line (stage PRs into the plan branch
  under `run: to-end` only) in `DECISIONS.md`.
- [ ] Add unit tests: a critical stage is never started; an unclear unit is
  listed in the start notice; a diff touching a frozen path is not merged and
  its PR stays open; the list does not change when the default branch moves
  after the start and is rebuilt from the anchor on `--resume`; a rename out of,
  a delete of and a symlink replacing a critical file each match; an
  agent-control path matches.
- [ ] Document the contract in `SKILL.md`'s unattended section; add a
  `CHANGELOG.md` line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_critical_class*.py'`
  passes and covers the cases above (paste the output).
- `python3 -m unittest discover -s skills/staged-rollout/tests` passes in full.
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/scripts/critical_paths.py` (new)
- `skills/staged-rollout/references/risk-paths.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_critical_class.py` (new)
- `DECISIONS.md`
- `CHANGELOG.md`

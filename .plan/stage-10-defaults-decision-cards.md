# S10 — Defaults files and side-by-side decision cards

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 10`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read S8's ledger notes for the run-review section format.

## Goal

Let a run take a default instead of stopping, and build two variants side by
side when that is cheaper than asking, always reported as a decision card the
operator can act on without context (D-8, D-9). The cards are sections in S8's
review.

## Steps

- [ ] Define the defaults file `.plan/defaults/S<N>.md`, one per stage, written
  once by that stage and never appended to; document its fields in the runner
  and stage templates (the default taken, the alternatives, where to look).
- [ ] Keep the hard stops: a question on a frozen decision, a risk path or a
  shared contract is never defaulted.
- [ ] Add the side-by-side rule exactly as D-9 states its three conditions; add
  the cap check using the formula in D-10, implemented as one function with
  the values read from one place.
- [ ] Add the decision-card section to the run review: each side-by-side uses
  the sentence shape from D-8, then where to look for each variant, what each
  changes, the recommendation and how to answer; every blocker and default
  gets the same where-to-look line.
- [ ] Add the follow-up record that removes the other variant and its switch
  after the pick.
- [ ] Add a cold-read step to the final-review stage template under the marker
  `cold-read: decision cards`, so it binds future runs' SF (D-8): a fresh reader checks the run
  review against the card rule and any miss is fixed at its source, never in
  the generated review.
- [ ] Add unit tests: a card missing its where-to-look line is rejected (also run on S1's
  fixture); the
  build-both cap blocks the extra side-by-side beyond the limit and passes
  within it; a hard-stop question is never defaulted.
- [ ] Add a `CHANGELOG.md` line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_decision_cards*.py'`
  and `-p 'test_build_both_cap*.py'` pass (paste the output; the cap test
  covers a run below and above the floor for the limit in D-10).
- `grep -n "cold-read: decision cards" skills/staged-rollout/references/templates/stage-f-review.md`
  shows the new step (the existing `cold-read` text does not match this
  marker).
- `python3 -m unittest discover -s skills/staged-rollout/tests` passes in full,
  and `python3 scripts/validate_plugin.py` passes.

## Artifacts

- `skills/staged-rollout/scripts/run_review.py`
- `skills/staged-rollout/scripts/plan_run_local.py`
- `skills/staged-rollout/references/templates/RUNNER.md`
- `skills/staged-rollout/references/templates/stage-N.md`
- `skills/staged-rollout/references/templates/stage-f-review.md`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_decision_cards.py` (new)
- `skills/staged-rollout/tests/test_build_both_cap.py` (new)
- `CHANGELOG.md`

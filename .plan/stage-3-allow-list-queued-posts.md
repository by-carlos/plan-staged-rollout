# S3 — Allow-list launch and queued posts

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 3`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> Also read S0's ledger notes, the launch-argument code in
> `plan_run_local.py` and the adapter entry points in
> `tickets/scripts/github_adapter.py`.

## Goal

Under `run: to-end`, make outward actions impossible from a run session and
queue them instead (D-5), enforced by permissions rather than by instruction.
S6 launches its sessions this way, S7 and S9 word what is queued, and S8 shows
and executes the queue.

## Steps

- [ ] Replace the launch arguments under the flag with the allow list D-5
  names: the permission mode, the explicit tool list and the empty strict MCP
  configuration. Without the flag the launch arguments are untouched.
- [ ] Set a run marker for the session; under it, make the ticket adapters queue
  every write except `on_start` instead of posting (add the adapter entry points
  that need the marker).
- [ ] Add the driver-owned queue file outside `.plan/`, written by the driver
  from session results, one item per write tagged with its unit, target, text;
  targets limited to the plan's own issues and PRs.
- [ ] Add unit tests on the launch arguments: the allow list is present under
  the flag and absent without it; an `on_pr` write is queued, not sent; an
  item targeting something outside the plan's own issues and PRs is refused.
- [ ] Run the headless denied-post check on this machine: a session attempts to
  post an issue comment and is refused. It is mandatory; there is no skip or
  park branch, so a missing login blocks the stage.
- [ ] Run the token-format scan D-16 names over the queue and any text this
  stage records; the ledger keeps only the check's pass/fail line.
- [ ] Document the allow list and the queue in `SKILL.md`; add a `CHANGELOG.md`
  line under `## [Unreleased]`.

## Acceptance

- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_allow_list*.py'`
  passes, showing the allow list under the flag and none without it (paste the
  output).
- The headless denied-post check's pass/fail line is recorded.
- `python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_run_local.py'`
  still passes, and `python3 -m unittest discover -s tickets/scripts/tests`
  passes.
- `python3 scripts/validate_plugin.py` and `python3 scripts/check_changelog.py`
  pass.

## Artifacts

- `skills/staged-rollout/scripts/plan_run_local.py`
- `tickets/scripts/github_adapter.py`
- `skills/staged-rollout/SKILL.md`
- `skills/staged-rollout/tests/test_allow_list.py` (new)
- `DECISIONS.md`
- `CHANGELOG.md`

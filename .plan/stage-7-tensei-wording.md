# S7 — Tensei run-mode wording

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 7`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> This stage's code lives in the `tensei` repository (its row in
> `## Repositories`): paths below are relative to that repository's clone.
> Also read S3's ledger notes for what a run queues, and the repository's
> own `CLAUDE.md` before editing.

## Goal

Make Tensei's output style say what a session does in a run: outward actions
(posts, comments, status moves) are queued for the end-of-run ask rather than
asked for one by one, while critical work keeps its gates (D-4, D-5). The
wording consumes S3's queue; plan-flag behaviour stays in the plugin that owns
it.

## Steps

- [ ] Read the explicit-yes and outward-action wording in `output-styles/tensei.md`
  and find where a run-mode session's behaviour belongs.
- [ ] Add a short run-mode passage: under a run that queues outward actions, the
  session lists each queued item in the end-of-run ask instead of asking at the
  moment; a critical unit still stops for the operator. No change to the rule
  for a session that is not in a run.
- [ ] Record the decision in Tensei's `DECISIONS.md` (D-13), in that file's own
  format.
- [ ] Add a line under `## [Unreleased]` in Tensei's `CHANGELOG.md`.

## Acceptance

- `python tests/check-plugin.py` and `python tests/check-changelog.py` pass
  (paste the output).
- `python tests/check-vendored.py` passes, and `claude plugin validate .` and
  `claude plugin test .` pass where the CLI is available (otherwise record a
  skip with the reason).
- `git diff origin/plan-run-to-end -- output-styles/tensei.md` shows only the
  run-mode passage added, and `grep -n "run" DECISIONS.md` shows the new entry.

## Artifacts

- `output-styles/tensei.md`
- `DECISIONS.md`
- `CHANGELOG.md`

# S8 — WOW critical patterns and final-ask wording

<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->

> First read `.plan/PLAN.md` (Requirements › Outcome and Out of scope, Frozen
> decisions, Operating protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage 8`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> This stage's code lives in the `claude-lab` repository (its row in
> `## Repositories`): paths below are relative to that repository's clone.
> Read its `CLAUDE.md` and `CHANGELOG.md` header first (its changelog uses
> calendar-month sections, not `## [Unreleased]`). Also read the ledger notes
> of S2 (the `Critical:` line format) and S3 (the allow list) and S9 (the ask wording).

## Goal

Give the owner's own critical patterns to the plugin's generic `Critical:`
mechanism (D-4) and word the merge ask for a run so it carries the run review
and the queued posts (D-5, D-7). The merge guard hook itself is not touched.

## Steps

- [ ] Read `plugins/carlos/wow/reference/git-workflow.md` § The merge ask and
  `plugins/carlos/wow/reference/approval-policy.md`.
- [ ] In the approval policy, add the owner's critical patterns in the format S2
  defined for the `Critical:` line (live systems, a project's ledger, money,
  security/auth/secrets) and say that a run never starts a unit that matches.
- [ ] In the git-workflow reference, word the final ask of a run: the change
  description plus the run review, with the two answers "merge and post as
  listed" and "don't merge", each queued post named. Leave the guard hook's
  behaviour and the existing ask's other rules unchanged.
- [ ] Record the decision in the reference docs (D-13), and add the entry for it
  in the current month's section of the repository's `CHANGELOG.md`.

## Acceptance

- `python3 scripts/validate_plugins.py` passes (paste the output).
- `git diff origin/plan-run-to-end --stat` lists only the three artifact paths
  below, and no hook file.
- `grep -n "Critical:" plugins/carlos/wow/reference/approval-policy.md` shows
  the owner's patterns, and `grep -n "post as listed" plugins/carlos/wow/reference/git-workflow.md`
  shows the final-ask wording.
- The repository's changelog check (`.github/workflows/changelog.yml` rule) is
  satisfied: the entry is present in the diff.

## Artifacts

- `plugins/carlos/wow/reference/git-workflow.md`
- `plugins/carlos/wow/reference/approval-policy.md`
- `CHANGELOG.md`

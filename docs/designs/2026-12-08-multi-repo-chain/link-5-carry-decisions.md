# S5 — Carry decisions into `DECISIONS.md`

> First read `README.md` in this folder (Chain rules, Frozen decisions) and the
> Progress log notes of every earlier link, then the `DECISIONS.md` format
> spec at `skills/staged-rollout/references/decisions-format.md`. The spec
> defines the keep rule and the entry shape; this file does not restate them.
> Work on `feat/multi-repo`; this link ends when its Acceptance passes and the
> finish steps in Chain rules are done.

## Goal

The final link deletes this folder before the pull request into `main`, and
the frozen decisions in `README.md` live nowhere else. Move the ones still in
force into `DECISIONS.md` at the repository root (D-10), now that every build
link has landed.

## Steps

- [ ] List every frozen decision in `README.md`, including any an earlier
  link amended (read the Progress log notes for amendments).
- [ ] Write the decision map into this link's Progress log notes, one row per
  decision: `<decision> — drop | entry — DECISIONS.md`. Apply the spec's keep
  rule; "drop" needs a one-line reason.
- [ ] Apply the map without asking (D-16): merging the pull request into
  `main` is the approval, and the final link shows the map to the operator.
- [ ] Write each `entry` to `DECISIONS.md` under the area that covers its
  paths, in that file's own format. Each entry carries its `Paths:` and
  `Source: #382`, and the entries include the evidence-at-home exception
  (D-6: stage evidence and every ledger write for a stage in another
  repository are committed on the home `plan-<slug>`, not on the stage
  branch).

## Acceptance

- Every frozen decision in `README.md` appears once in the map, with exactly
  one outcome.
- Each `entry` is in `DECISIONS.md` (`grep -n "<decision title>" DECISIONS.md`
  shows it).
- `python3 scripts/validate_plugin.py` passes.

## Artifacts

- `DECISIONS.md`
- `docs/designs/2026-12-08-multi-repo-chain/README.md` (Progress log only)

# SF — Final review and pull request into `main`

> First read `README.md` in this folder (Chain rules, Requirements, Frozen
> decisions) and the whole Progress log. Work on `feat/multi-repo`. This is
> the only link where the operator is asked anything (D-16): collect every
> question into one batch.

## Goal

Check that the chain delivered what issue #382 asked for, close the loose
ends, and open one pull request from `feat/multi-repo` into `main`. Merging
it needs the operator's yes.

## Steps

- [ ] Run every check in Requirements › Done, as checks, and record each
  result in the Progress log. A failing check is fixed here only when the fix
  repairs that check (never a new feature). Anything larger becomes a
  proposed issue.
- [ ] Run one real smoke run of the `examples/multi-repo` plan with two local
  sibling clones, as a check the operator may repeat. It is not a gate.
  Record what it showed.
- [ ] Check that each repository's final PR would merge on its own: the
  closeout logic opens one per touched repository, in `repos` row order with
  home last, and merges none of them.
- [ ] List the loose ends from the Progress log notes: every open item, every
  "left for the final link", and every decision amended after S5 ran. Each
  one becomes a proposed issue or an explicit "accepted, won't fix" with a
  reason.
- [ ] Show the operator one batch: the Done check results, the decision map
  S5 wrote, the loose ends with their proposed outcome, and any issue body to
  file (this repo is public: scrub it and file only after an explicit OK).
- [ ] Delete this folder (`docs/designs/2026-12-08-multi-repo-chain/`) in its
  own commit. Its decisions are in `DECISIONS.md` (S5), and the design
  narrative stays in `docs/designs/2026-12-08-kept-plans-and-multi-repo.md`.
- [ ] Open the PR `feat/multi-repo` → `main` (squash merge, the repo default),
  with a body that closes #382. Run the repo's pre-merge checks, then ask for
  the merge. Never merge without the operator's yes.

## Acceptance

- Every Done check has a recorded result, and each one passes or has an
  operator-accepted outcome.
- Every loose end has an outcome.
- The PR is open, CI is green, and the merge was asked for.

## Artifacts

- `docs/designs/2026-12-08-multi-repo-chain/` (deleted)
- Whatever a Done-check fix touches, named in the Progress log

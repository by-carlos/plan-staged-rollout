# Kept plans and plans that span several repositories

Agreed 2026-12-08, from the discussion on #354. A dated snapshot: it is never
updated afterwards. The decisions in force live in [`DECISIONS.md`](../../DECISIONS.md).

## The problem

A user keeps plans in a coordination repository (for example a documentation
repo), one plan per ticket, and each plan's stages change code in several other
repositories. Three things get in the way today:

- The plugin reads `.plan/` only at the repository root — about 310 references
  across 33 files in commands, scripts, the skill and the session-start hook.
- `/plan-close` offers `plan-dir: keep`. A kept `.plan/` lands on `main`, and
  the next plan branched from `main` inherits it at the same path.
- The driver assumes one repository, one plan branch and one worktree per
  stage.

## Constraints

| Constraint | Kind |
|---|---|
| `.plan/` sits at the root of the plan branch | Setting — our choice, expensive to change |
| One plan per `plan-<slug>` branch; stage PRs squash in; the final PR is a normal merge | Fact of the merge model |
| Worktree per stage; the clone stays on `plan-<slug>` — so **one clone per active plan** | Fact (`PLAN.md` template) |
| `/plan-close` never merges on its own; every merge into `main` needs a person's yes | Fact |
| The session-start hook reads the stage index **by column position** | Fact (`hooks/session-start`, `parse_index`) |
| In a cloud run, paths outside the primary clone do not persist between tool calls | Fact (`references/remote-driver.md`) |
| Merges across repositories cannot be atomic | Fact |

## Decision 1 — a kept plan moves to `.plans/<slug>/`

On `plan-dir: keep`, `/plan-close` moves `.plan/` to `.plans/<slug>/` as a
commit in the final PR. Every reader ignores `.plans/`. The active plan stays at
`.plan/` on its own branch, so nothing else changes.

There is no migration path for a flat `.plan/` already on `main` from before
this change: `/plan-stages` stops and tells the operator to move it with
`git mv`, and the changelog says the same.

Rejected:

1. **`.plan/<slug>/` for every plan.** Fixes the collision and lets one branch
   hold several active plans, which nobody needs. It touches all ~310
   references, and kept and active plans side by side need a new "which plan is
   live" marker.
2. **Any path given on the command line.** As costly as option 1, and the
   session-start hook and `/plan-close` have no argument to read the path from.
3. **A configurable base folder per repository** (e.g. `specs/<slug>/`). Cheap
   only on top of option 1; dropped with it.

## Decision 2 — the plan lives in a home repository; each other repository gets its own plan branch

- The plan, its ledger and every `.plan/` write live in the **home repository**
  on `plan-<slug>`.
- `PLAN.md` gains a `repos` table: name, remote URL, and that repository's
  `final-merge` type.
- The stage index gains a `repo` column, added **last** (after `estimate`) so
  the hook's positional reader keeps working. Empty means the home repository.
- A stage in repository X makes its worktree from the clone of X at the sibling
  path `../<name>` — one rule; if it is missing, the stage stops and names the
  path. Its branch `plan-<slug>-s<N>` comes off X's `plan-<slug>`, and its PR
  targets X's `plan-<slug>`.
- **Every stage starts from the home repository.** When a stage starts, it
  records in the home ledger where its branch and PR live (repository, branch,
  PR link). Later checks — a stage stopped right after its merge, healing a
  merged stage to `done`, the renumber script skipping live stages — read that
  row and follow the link instead of searching other repositories.
- **A stage's evidence is committed in the home repository**, directly on
  `plan-<slug>`: notes, actual hours, the artifacts check, blocked-stage
  entries. The home clone already sits on that branch and the `done` write
  already goes there. This is a recorded exception to "evidence is committed on
  the stage branch".
- **Closeout** opens one plan→`main` PR per touched repository and lists them in
  dependency order, home last. Each merge is its own yes, using that
  repository's `final-merge` type. A partial state — some merged, some not — is
  named in the report. The review stage checks that each PR merges on its own.
- **Cloud runs are out of the first cut.** `/plan-run-cloud` refuses a plan
  whose `repos` table is not empty, with a clear message.

Rejected:

1. **One plan per repository, linked by a programme.** Works today, but a
   programme runs plans one after another; stages that alternate between
   repositories do not fit.
2. **Stage PRs straight into each repository's `main`.** Breaks "nothing reaches
   `main` before the final merge" and forward-only rollback.
3. **A paired stage branch in the home repository for the evidence.** Keeps the
   current rule, but every cross-repository stage needs two PRs.
4. **A per-machine map of clone paths, with cloning as a fallback.** Two lookup
   rules and a new state file for a path problem; the sibling rule is enough
   until it proves too rigid.

## Decision 3 — which plan a run uses

One plan per clone, chosen by the checked-out branch. Several plans run at once
only from separate clones.

| Command | Behaviour |
|---|---|
| `/stage-run` | On a `plan-<slug>` branch, that is the plan. Otherwise one `plan-*` branch is offered; several are asked about. |
| `/plan-run-local` | Binds to the checked-out plan branch. Unattended, so with no match it stops and names the branches. |
| `/plan-run-cloud` | One `plan-*` branch is used; several is a hard stop. Gains `--plan <slug>` to name the plan, since a cloud run has no checkout to infer it from. |

The session-start hook keeps its behaviour from #304: several plan branches are
named and no stage is announced.

## How it is built

1. **Kept plans** — one issue, one PR: Decision 1.
2. **Multi-repository plans** — a staged-rollout plan in this repository:
   - S1: `PLAN.md` template (`repos` table, `repo` column last), validator,
     `DECISIONS.md` entries, `/plan-stages` bootstrap of `repos` and per-repo
     plan branches, one multi-repo example.
   - S2 (after S1): the ledger row for where a stage lives, and the checks that
     read it (`plan_run_local.py` stage heads, preflight heal to `done`,
     `renumber_stages.py`).
   - S3 (after S1, S2): protocol in `templates/PLAN.md` and `RUNNER.md`, and
     `/stage-run` — worktree and PR per target repository, evidence in the home
     repository.
   - S4 (after S2): the `plan_run_local.py` driver.
   - S5 (after S1): `/plan-close` per-repository PRs and ordered merge asks;
     the cloud refusal and `--plan <slug>`.
   - SF: review.

Rejected ways to build it: one plan or a programme for everything (ceremony for
a one-PR change); a run of ad-hoc sessions (no ledger, no resume); sessions
nested by hand (`/plan-run-local` without the ledger).

## Reviewed

Simplicity and architecture lenses, 2026-12-08. Eleven findings, no unsound
verdict; all folded in above.

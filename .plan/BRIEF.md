Generated from PLAN.md @ 912f7e7e9081 — do not edit
# run-to-the-end — plan brief

> One page to check this plan against what you expect. Feedback goes in chat
> (or as comments on the artifact): it is applied to `PLAN.md`, and this brief
> is regenerated from it.

## Outcome

*From `PLAN.md` › Requirements › Outcome.*

For non-critical work, a run goes from one start yes to one end-of-run review
and one merge ask per repository, continuing stage to stage and issue to issue
and past blockers. Critical work (deploys and running systems, live data such
as a project's ledger, money, security/auth/secrets) keeps today's gates.

## Day to day

*From `PLAN.md` › Requirements › Day to day.*

```mermaid
flowchart LR
  A[Operator starts a run in the desktop app on their own machine] --> B[Orchestrator session stays open, machine stays awake]
  B --> C[Stages and issues run for hours while the operator is away]
  C --> D[Operator reads one run review, from a phone if needed]
  D --> E[One merge ask per repository]
```

## Constraints and out of scope

*From `PLAN.md` › Requirements › Constraints and Out of scope.*

**Constraints, ranked:**

1. Critical work never runs unattended, and nothing merges into the default
   branch without the operator's yes.
2. Plans already in flight behave exactly as today, and a new plan runs to the
   end unless its author chooses to watch when it is created (the plugin is
   published and used by others).
3. Reuse the existing local driver and unattended contract, no second engine.
4. Cheaper models build, a stronger model reviews.

**Out of scope:** the cloud runner; any automatic merge into the default
branch; loosening the WOW guard hook; Jira issue batches (GitHub only); the
per-unit tier ladder with retries (the next plan, D-1); an attended
measurement run (dropped, D-2).

## Decisions

*From `PLAN.md` › Frozen decisions and Plan review.*

| ID | Decision | Group | Status |
|---|---|---|---|
| D-1 | Two plans: this one, then the per-unit tier ladder | Needs you | answered |
| D-2 | No attended measurement run; the hook-fire check is dropped, the one headless check is S3's denied post | Needs you | answered, amended |
| D-3 | Run mode: `run: to-end` is the default for new plans, asked once at creation; no `run` entry behaves as today | Needs you | answered, amended |
| D-4 | Critical class reuses the stage `gate` field; the driver checks the pushed branch against an anchored frozen list, then merges the stage PR | Decided | amended |
| D-5 | Outward actions queued, enforced by an allow list; driver-owned queue outside `.plan/` | Decided | amended |
| D-6 | Continue past blockers; a stopped run keeps the plan open, partial close is an explicit `/plan-close` | Decided | amended |
| D-7 | Run review file written atomically and pushed with a live/stopped header; one `Merge?` per repository on a complete run | Decided | amended |
| D-8 | Every side-by-side, blocker and default is a decision card naming where to look; the cold-read check lives in the SF template | Decided | user requirement, amended |
| D-9 | One defaults file per stage; build both only when decided by looking | Decided | frozen/risk/contract questions stay hard stops |
| D-10 | Build-both cap `max(2, 15%)`; rework limit 5 fixes | Default for now | revisit after the first real runs |
| D-11 | Top-tier review, one cheaper fix round, a second review that only raises; cold-read misses are fixes under it | Needs you | answered, amended |
| D-12 | Issue batches: maintainer-authored issues only, prompts snapshotted verbatim with a hash; merge method from `final_merge.py decide` | Decided | amended |
| D-13 | Decisions record: home `DECISIONS.md`, Tensei `DECISIONS.md`, claude-lab WOW docs | Decided | existing records |
| D-14 | Starting-state checks recorded before the first change | Decided | existing code with checks |
| D-15 | `plan-dir: delete` with the decision-carry stage | Decided | the usual process |
| D-16 | Plan text in this public repo stays generic; token scan before any commit, post or PR copy | Decided | public repository, amended |
| D-17 | Whole-run handoff: end announcements offer `plan-run-local`, not only the next stage | Decided | operator requirement |

**Plan review lenses** (2026-12-19): Simplicity (always); Architect — three
components, a new plan flag, new files, the closeout contract; Security —
permissions, the deny list, untrusted issue input; Operator — the driver runs
unattended for hours. One Unsound verdict (Security: the stage session merged
its own PR before the diff check), resolved by the driver merging after its
check (D-4); 18 findings, all changed.

## Done when

*From `PLAN.md` › Requirements › Done.*

- [ ] A test plan with `run: to-end` and one blocked stage stops with the plan
      open, an explicit `/plan-close` reaches a partial close, and the blocker
      is listed first in the run review (unit test).
- [ ] A `run: to-end` run of all-`auto` stages ends with exactly one question
      per repository, the merge (driver test).
- [ ] The runner never starts a critical unit, and a unit whose diff touches a
      frozen critical path is not merged (unit tests).
- [ ] A run session's attempt to post an issue comment is denied (launch-args
      test plus one headless check on this machine).
- [ ] Three GitHub issues become one plan on one integration branch; the final
      PR body carries `Closes #` lines and the merge method from `final-merge`.
- [ ] The build-both cap and the rework limit each have a unit test.
- [ ] Every side-by-side, blocker and default in the run review is a decision
      card naming where to look; the final review runs a cold-read check.
- [ ] `validate_plugin.py` and all four unit-test suites pass; Tensei's and
      claude-lab's CI checks pass.

## Stage map

*From `PLAN.md` › Stage index & dependencies.*

```mermaid
flowchart LR
  S0[S0 run flag contract] --> S1[S1 continue past blockers]
  S0 --> S2[S2 critical class]
  S0 --> S3[S3 allow list and queued posts · local]
  S0 --> S4[S4 run-to-end default and whole-run handoff]
  S1 --> S5[S5 partial close]
  S2 --> S5
  S1 --> S6[S6 issue batches]
  S2 --> S6
  S3 --> S6
  S4 --> S6
  S3 --> S7[S7 Tensei wording · tensei]
  S2 --> S9[S9 WOW wording · claude-lab]
  S3 --> S9
  S8 --> S9
  S2 --> S8[S8 run review and final ask]
  S3 --> S8
  S5 --> S8
  S8 --> S10[S10 defaults and decision cards]
  S2 --> S11[S11 review and fix round]
  S8 --> S11
  S10 --> S11
  S0 --> S12[S12 carry decisions]
  S1 --> S12
  S2 --> S12
  S3 --> S12
  S4 --> S12
  S5 --> S12
  S6 --> S12
  S7 --> S12
  S9 --> S12
  S8 --> S12
  S10 --> S12
  S11 --> S12
  S12 --> SF[SF Plan review]
```

**Plan flags:** `run: to-end` · `merge: auto` · `plan-dir: delete` ·
`final-merge: squash-rule` · **Estimate:** summed 14–24.8h, elapsed 8.4–14.4h.

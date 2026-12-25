# Adding a stage — the scope referee

Part of this plan's operating protocol. Read it before a stage is added after
the scaffold commit. The rules bind exactly as `PLAN.md`'s own do; the steps
and sections named here without a file are `PLAN.md`'s, and `<slug>` is this
plan's slug (the plan branch is `plan-<slug>`).

A plan may grow; it should not quietly become a different plan. Every stage
added after the scaffold commit — by a stage session, by the final review's
`Fix:` stages, or by hand mid-plan — passes the **scope referee** first.
Nothing else triggers it: amending a decision, rewording a stage or skipping
one never does, so most sessions never meet it.

1. **Ask the referee before writing the new row.** Dispatch a fresh subagent
   (Sonnet-class) with exactly these inputs and nothing from this session's
   conversation — its value is that it has no stake in the work so far:
   - `## Requirements` › **Outcome** and **Out of scope**, verbatim;
   - the stage being added: its name, and one line on why it is needed;
   - every `Added by` line already in `LEDGER.md`'s notes blocks.

   With no subagent tool, judge it in this session against the same inputs
   only, and say so. The referee returns one verdict and one line of reason:
   - **grows** — the stage serves the Outcome. Add it.
   - **losing shape** — it serves the Outcome, but together with the earlier
     additions it reads as unplanned growth: several additions chasing one
     problem, or additions with no common thread. Add it, and tell the user
     in one line, naming the pattern and suggesting a re-plan of the
     remaining stages. Nothing waits for an answer.
   - **different plan** — it no longer serves the Outcome, or crosses Out of
     scope: a review that starts implementing, a proof of concept turning
     into the production build, a change in what is being built. **Stop
     before writing anything** and show the Outcome, the stage, the reason
     and these two lines, which you write yourself after the verdict is in:
     - `Impact:` the first of these that applies, with its reason —
       **Required** (a later stage or a Done check cannot be completed
       without it; name which), **Worthwhile now** (nothing depends on it,
       but doing it later would cost clearly more; say why) or **Can be
       deferred** (neither).
     - `Cost:` the top of the stage's estimate range, judged the same way as
       any stage estimate, and that undoing it later is extra.

     Both lines are for the user only: never give them to the referee, and
     never write the impact label into `LEDGER.md`, which the referee reads
     from. Then offer four choices. The user decides.
     - **carry on** — add it as asked: its row in the stage index, its row in
       `LEDGER.md`, its stage file and its record line (step 2).
     - **re-plan** — amend `## Requirements` to the new direction with the
       user, then add it as above and renumber.
     - **close this plan** as a milestone — add no stage here: mark the
       remaining stages `skipped` in `LEDGER.md` with the reason, run `SF`
       and closeout, and bootstrap a new plan for the new direction.
     - **leave it out** — add no stage: record the work as parked work
       (*Scope discipline*, step 6) for the stage that asked for it, or for
       `SF` when a person was adding it by hand; it reaches `.plan/PARKED.md`
       at that stage's finish.
2. **Record each added stage** as the first line of its notes block in
   `LEDGER.md`: `Added by <S<N> | hand> — <why> — referee: <verdict>`, plus
   ` → <choice>` after a **different plan** answer. A recorded line settles
   that stage: it is never refereed again, including on a redo.
3. **Unattended, no stage is added.** The work is recorded as parked work
   (*Scope discipline*, step 6), which reaches `.plan/PARKED.md` where the
   final review finds it; the referee runs when a person later adds it.

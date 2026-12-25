# Preflight and finish by hand

Part of this plan's operating protocol. Read it in two cases only: **no copy of
`preflight.py` or `finish.py` will run**, or **the stage's `repo` cell names
another repository**, whose finish the script refuses
(`.plan/protocol-other-repository.md` says what changes there; its preflight
still runs as the script). It holds only the steps those two scripts run.
`PLAN.md` holds the rest — what to do about each thing found, the evidence, the
merge question, the teardown — and binds here too. The numbers are `PLAN.md`'s
own steps 0 and 7; `<slug>` is this plan's slug (the plan branch is
`plan-<slug>`), `<skill>` the `staged-rollout` skill's folder and `<plugin>`
the plugin's root. Use `python` where that is the interpreter's name.

## Preflight by hand (step 0)

Run the checks in order. A failed check stops the stage, as `PLAN.md`'s
*Report, don't repair* says. Each class named in **`bold code`** below is acted
on as `PLAN.md` step 0 says for that class.

0. **Verify the plan is real git, not a loose directory.** Two checks,
   both hard gates — the whole protocol rests on them:
   - **`.plan/` is tracked:** `git ls-files --error-unmatch .plan/PLAN.md`.
     If it fails, `.plan/` is untracked or ignored — stop. An untracked
     plan produces no committable content, so stages that only amend
     `PLAN.md`/`LEDGER.md` can never open a PR, which makes every
     downstream dependency gate unsatisfiable; and the entire decision
     record dies with the working directory. Fix by removing the ignore
     rule (`git check-ignore -v .plan/PLAN.md` names it) and committing
     `.plan/` on the plan branch before running any stage.
   - **The plan branch has an upstream:**
     `git rev-parse --abbrev-ref plan-<slug>@{upstream}`. If it fails, the
     branch is local-only — the fetch and fast-forward below would succeed
     while doing nothing, forever. Push it (`git push -u origin
     plan-<slug>`) and run the preflight again; pushing a feature branch
     needs no approval.
1. **Fetch:** `git fetch origin`.
2. **Sync the plan branch:** fast-forward local `plan-<slug>` to
   `origin/plan-<slug>` — `git merge --ff-only origin/plan-<slug>` in the
   tree that has it checked out (normally the clone), `git fetch origin
   plan-<slug>:plan-<slug>` when no tree has.
   This holds under both remote squash-merge and merge-commit: either way
   the remote plan branch only moves forward. If it won't fast-forward, the
   branch has diverged — stop and report. Then **check the branch is not
   ahead**, whichever command ran: `git rev-list --count
   origin/plan-<slug>..plan-<slug>`. The check is needed because
   `git merge --ff-only` (unlike the fetch form, which refuses)
   prints `Already up to date.` and exits 0 when the local branch holds
   commits the remote lacks. If the count is non-zero,
   stop and report that many unpushed commits on `plan-<slug>`, with the two
   ways out: push the plan branch, or discard the commits. Never push or
   reset on its own — unpushed commits flow into every stage worktree cut
   from this branch and into the remote squash merge, and publishing or
   destroying them is the user's call.
3. **Verify the trees:** a clean working tree is required in *this* tree
   **and** in the main clone. The clone matters even when the stage runs
   elsewhere: the `done` write (finish step 5) is a commit there, so a
   dirty clone blocks the stage from ever closing. If either is dirty,
   stop and list exactly what is uncommitted — never auto-stash.
4. **Verify position (the two-tree rule):** the clone is parked on
   `plan-<slug>`; stage branches live only in sibling worktrees. Establish
   which tree this session is in — inside a worktree `git rev-parse
   --git-dir` and `--git-common-dir` differ; in the clone they match —
   then check:
   - **The clone's HEAD must be `plan-<slug>`.** A stage branch checked
     out there is drift: stop and report. The fix is to check the plan
     branch back out in the clone and give that stage its own worktree —
     never run the stage in the clone.
   - **A fresh stage starts in the clone**, which is where `PLAN.md` step 4 creates
     its worktree.
   - **A resumed stage must run inside that stage's worktree.** If the
     worktree exists but this session is in the clone, print its path and
     enter it (`PLAN.md` step 4's provisioning rule) — do not check the branch out.
   - Detached HEAD anywhere, or a worktree whose HEAD is not its own stage
     branch → stop and report.
5. **Reconcile ledger vs reality:** cross-check the plan branch's `LEDGER.md`
   status table, as the sync left it, against actual branch and PR state
   (`gh pr list --base plan-<slug> --state all`, `git branch -a --no-merged
   plan-<slug>`). Classify each mismatch by *whose* stage it belongs to — the
   stage this session is about to run, or another one:
   - A `doing` row whose stage PR is already merged is **`self-healing`**.
   - **Drift — report and stop:** a `done` row with an open or unmerged
     stage PR; an open stage PR based on `main` instead of `plan-<slug>`; and
     **this session's own stage** showing a `todo` row while its stage branch
     already exists with commits (a crashed earlier attempt at the very stage
     you are starting — resume it or discard it, don't run over it). A
     session already inside that stage's own worktree is the **`resume`**
     (check 4), not drift.
   - *Another* stage's `todo` row with an existing stage branch that has
     commits is a **`live sibling`**. Halting would stop every parallel
     session. Detection is re-aimed, not weakened: the same signature with no
     session behind it is a crashed stage, and the final review stage sees it
     too.

   Then reconcile **worktrees** by the same rule, from `git worktree list
   --porcelain`, only those whose branch matches `plan-<slug>-s*`. One
   belonging to *this* session's stage that this session did not create is the
   crashed-attempt case — stop, resume or discard it, don't run over it. One
   for *another* `todo`/`doing` stage is a **`live sibling`**. One whose stage
   branch is already merged or gone is an **`orphan worktree`**.

   A stage whose `repo` cell names a row of `## Repositories` is **`other
   repository`**. Every `blocked` row, and every `### S<N>` section of
   `.plan/BLOCKED.md`, is a **`block`**. Finally, print the **ledger slice**
   (`PLAN.md` step 1) — after the sync, so it shows the plan branch as it now
   stands.
6. **Check the brief is current:** if `.plan/BRIEF.md` exists, compare its
   line-1 stamp with the first 12 hex characters of `git hash-object
   .plan/PLAN.md`, both read in the clone on the freshly synced plan branch. A
   match needs nothing. A mismatch is a **`stale brief`**: two sibling stages
   that each amended `PLAN.md` and regenerated leave a merged file matching
   neither. No `.plan/BRIEF.md` means this check does nothing.

## Finish by hand (step 7)

Do `PLAN.md`'s finish sub-steps in order, adding what follows. Before the merge
question, from the stage worktree:

1. **The two lines.** After the Acceptance evidence, add to the stage's notes
   block:
   - the **`Actuals:` line**: run `python3 <skill>/scripts/effortlog.py usage`
     and paste its `line` as is;
   - the **`Artifacts check:` line**: run `python3
     <skill>/scripts/artifacts_check.py --stage-file .plan/<this stage's file>
     --base origin/plan-<slug>` and paste its line as is — `match`,
     `undeclared` (no paths in `## Artifacts`) or `outside: <paths>`. Test
     files, and files another stage's `## Artifacts` lists, are never
     `outside`.
2. **The row.** Update the stage's table row: absolute date, verified yes/no,
   one-line result. The status stays `doing`.
3. Nothing to add to `PLAN.md`'s sub-step 3.
4. **Commit, push, PR, re-sync check.** Commit the plan folder on the stage
   branch and push the branch. Open the PR with the adapter command in
   `PLAN.md`'s sub-step 4 (the `gh-body-guard` denial message prints the
   adapter's full path). Run it without `--confirm` first to see the payload;
   nothing is posted. It reads the body file as UTF-8, posts it as
   ASCII-escaped JSON — `gh pr create --body-file` corrupts non-ASCII text on
   native Windows and the guard denies it — and reads the title, base, head and
   body back. Then `git fetch origin` and check whether `origin/plan-<slug>`
   has moved past this stage branch's merge base. If it has, `PLAN.md`'s *Merge
   order with a sibling in flight* applies.

Then the merge question, as `PLAN.md`'s sub-step 4 says. Once the PR has
merged:

5. **Record `done`.** Return to the main clone — it is already on
   `plan-<slug>`, so there is no checkout to do — and fast-forward it
   (`git fetch origin` + `git merge --ff-only origin/plan-<slug>`).
   - **Estimates check:** run `python3 <skill>/scripts/estimates.py check
     --plan-dir .plan --stage <ID>`. If it exits non-zero, **stop: do not
     record the row `done`** — the notes block has no `Actuals:` line. Add the
     line (`effortlog.py usage`) when this session is the one that worked the
     stage; when `usage` cannot run (it exits 2), or a later session is
     recording a stage it did not work, add `Actuals waived: <reason>` instead.
     Commit the line with the `done` row and run the check again.
   - **Parked entries:** add the scratch file `PLAN.md`'s sub-step 5 describes
     with `python3 .plan/parked.py append --file <that file>` (`--file -` reads
     stdin), which places them at the end of `## Entries`. Exit 2 means nothing
     was written: fix what it names and run it again. Only when no Python can
     run it, edit by hand, just above the `## Proposed issue set` heading.
   - **The row:** with the check passing, flip the stage's row to `done`, in
     one commit with the parked entries, directly on the plan branch, and push,
     under `PLAN.md`'s sub-step 5 rule for a direct commit there.

   Then the teardown and the announcement, as `PLAN.md` says.

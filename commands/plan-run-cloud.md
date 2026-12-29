---
description: Drive every remaining stage of a staged-rollout .plan/ to completion, firing each one as a cloud session. Typed command only.
disable-model-invocation: true
argument-hint: "[--plan <slug>] — drives the plan's current runnable set, and keeps going"
---

# /plan-run-cloud — drive the whole plan remotely

**This is not the single-stage command.** `/plan-run-cloud` fires **every remaining
stage** of the plan, one after another, as cloud sessions on Anthropic's
infrastructure — not in this session, and not just the next one. If you want
to run one stage yourself, in this session, use **`/stage-run <N>`** instead;
to run every stage as fresh sessions on this machine, use
**`/plan-run-local`**.

Before doing anything else, run step 1's repo-root check on `.plan/PLAN.md`
and its multi-repository refusal, and stop there if either fails: the notice
below is shown only for a plan that can run. Then show this notice and stop for a yes/no answer:

> **This drives all remaining stages of the plan on the cloud, one cloud
> session per stage, until nothing runnable is left or a gate stops it.** It
> does not run any stage in this session. For a single local stage, use
> `/stage-run <N>` instead; to run them all on this machine, `/plan-run-local`.
>
> - **Cloud sessions don't have what this machine has.** Each stage runs in a
>   fresh sandbox holding only a clone of the repository: no local files
>   outside it, no LAN hosts, no local services, no locally installed tools,
>   and no secrets that aren't committed or configured in the cloud
>   environment. Stages marked `gate: local` are skipped for that reason, and
>   so are `gate: human` and `gate: live` stages (a person present, or a running
>   system to change) and any stage whose `gate` is not `auto`: only `auto` and
>   absent are fired.
> - **Cloud sessions may use additional credits.** Each fired stage is a
>   separate Claude Code session on Anthropic's infrastructure, drawing on
>   your plan's usage and possibly on usage credits beyond it. See
>   [Claude Code on the web](https://code.claude.com/docs/en/claude-code-on-the-web)
>   before running a long plan.
>
> Continue?

Proceed only on an explicit yes. On no, or anything short of a clear yes, stop
here — nothing has been touched yet.

This command is a **thin wrapper** around the orchestrator contract in
[`references/remote-driver.md`](../skills/staged-rollout/references/remote-driver.md):
that file is the authority on the `RemoteTrigger` fire shape, the poll cadence,
the dead-run definition, and every refusal. Don't restate or duplicate it here
— locate the plan, drive it stage by stage per that contract, and add only the
loop and reporting below.

Work through these steps **in order**, after the notice above is confirmed (step 1's root check has already run
once, ahead of the notice):

**Session title.** As soon as the plan and its remaining stages are
known, name this session as `${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/references/session-title.md`
says.

1. **Locate `.plan/`.** Find the `.plan/` directory at the repo root. If it is
   absent from the working tree, do **not** conclude there is no plan — you may
   simply be on `main` while the plan lives on its branch. Run
   `git fetch origin`, then look for `plan-*` branches: local first, then
   remote. If exactly one exists, offer to check it out (that makes `.plan/`
   appear) and continue from there — the clone then **stays** on the plan
   branch for the rest of this run, exactly as `/stage-run` requires. Two or
   more matches is a hard stop without `--plan`: there is no way to guess
   which plan was meant, so name them all and say to re-run with
   `--plan <slug>`. If none exists anywhere, stop and tell the user to
   bootstrap one with the typed command
   `/plan-staged-rollout:plan-stages <idea>`.

   **`--plan <slug>`** in `$ARGUMENTS` names the plan: its branch
   `plan-<slug>` (local or remote) is used whatever else exists, and a name
   that matches no branch is a hard stop naming the branches there are.
   When the clone is on another branch, offer to check `plan-<slug>` out, as
   for a single match. The choice is
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/multi_repo_close.py" pick-plan [--plan <slug>] <branch>...`,
   given every local and `origin/` branch name: it prints the branch, or a
   `multi-repo: STOP ·` line to report as it stands.
   After `.plan/` or the single `plan-*` branch is found, check that
   `.plan/PLAN.md` exists at the repo root of that branch: in the working
   tree, or with `git show origin/<branch>:.plan/PLAN.md` when the branch is
   only remote. If it does not, stop before any notice or stage work and say
   which branch and path were checked, that the plan folder must be at the
   repo root by design, and to bootstrap one with
   `/plan-staged-rollout:plan-stages <idea>`. If the user passed a path to a
   `PLAN.md` elsewhere, say that location is not supported.

   **Refuse a multi-repository plan.** Run
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/multi_repo_close.py" cloud-check .plan/PLAN.md`
   (on a remote-only branch, write `git show origin/<branch>:.plan/PLAN.md`
   to a scratch file and check that). Exit 1 means `PLAN.md` lists other
   repositories under `## Repositories`: stop before the notice and print
   its message as it stands — a cloud session holds one repository only, so
   the plan runs on this machine with `/plan-run-local` or stage by stage
   with `/stage-run`. This refusal has no override.

2. **Refuse a protected branch.** If the checked-out branch is `main`,
   `master`, `release`, `trunk`, `develop`, or the repository's default, stop —
   this command drives from the plan branch, never from one it would push
   stage or merge work into by accident.

3. **Confirm the plan branch is pushed, and back-fill or refresh `RUNNER.md`.**
   A cloud-fired stage reads `.plan/RUNNER.md` cold, with no plugin
   loaded — nothing here helps it. If the plan branch has unpushed commits,
   push them first. If `.plan/RUNNER.md` is absent (a plan scaffolded before it
   existed), generate it from the plugin's
   `skills/staged-rollout/references/templates/RUNNER.md`, fill its
   placeholders and version marker, commit it on the plan branch, and push —
   before firing anything. If it is present, compare it with that template
   (placeholders and version marker filled in): where anything but the version
   marker differs, the copy predates a change to the template, such as the
   `live` and unknown-gate refusals, so regenerate it by the refresh rule in
   its own header — never edit the two out of step — commit it
   (`chore(plan): refresh RUNNER.md`) and push, before firing anything. A copy
   that matches is left alone.

4. **Compute the runnable set.** Read `.plan/PLAN.md`'s stage index and
   `.plan/LEDGER.md`, and derive every `todo` stage whose `depends` are all
   `done` or `skipped`, per `PLAN.md`'s *Runnable set & waves*. If nothing is
   runnable because every stage is `done`/`skipped`, skip straight to step 8.
   If nothing is runnable because everything left is blocked on a `doing` or
   `blocked` row, report that and stop — there is nothing this command can
   fire.

5. **Fire the runnable set, one stage at a time.** For each stage in the
   runnable set, in index order:
   - **Any `gate` other than `auto` (an absent column reads as `auto`)** —
     never fire it: `human`, `local`, `live` and any unknown value alike. Report
     the stage and why (a person needs to be present; the stage needs a resource
     only the local machine has, which `/plan-run-local` or `/stage-run <N>` on
     that machine provides; the stage changes a running system, which a
     driver never fires; or the value is not one this command knows), name the
     value as written, and move on to the next stage in the set without firing
     this one. Naming it here is the point: a person reading this
     session picks it up with `/stage-run <N>` themselves.
   - **`gate: auto`, or no `gate`** — fire it per `remote-driver.md`'s *Firing one stage*:
     read the stage's `model` and `effort` from the index and print one line
     before firing — `S<N> <slug> — model: <model>, effort: <effort>` — so
     the values booked are visible in this session; build the stage prompt
     naming the plan branch, stage id and effort, **with the plan-branch
     checkout spelled out in it** (a cloud clone starts on the default
     branch, where `.plan/RUNNER.md` does not exist), create the
     run-once routine carrying the stage's `model`, record the stage's remote
     branches (`remote-driver.md`'s *Firing one stage*, step 3), fire it with
     the `run` action, and surface the returned session id and its claude.ai link
     immediately. The `effort` value is restated in the prompt, not booked
     (#125): the one confirmation at the top covers the whole run, there is
     no per-stage pause.
   - Fire stages in the runnable set **sequentially, not concurrently** — one
     `run` call, watched to settlement, before the next. `remote-driver.md`'s
     poll cadence and dead-run rules exist per fired session; running several
     at once multiplies what this command would need to track with nothing in
     the contract that says it's safe to.

6. **Watch each fired stage to settlement**, per `remote-driver.md`'s *When a
   fired run doesn't settle*: poll `list_runs` and re-read `.plan/LEDGER.md`
   together every 3–5 minutes; the moment `list_runs` reports the run ended
   (`worker_status: idle` — `status` stays `active`),
   re-read the ledger immediately, and if the row hasn't moved, wait a further
   10 minutes before re-reading once more. A row that settles `done` moves this
   loop to the next stage in the set. A row that settles `blocked` is reported
   — name the stage, quote its `.plan/BLOCKED.md` section, and continue with
   the rest of the runnable set; a blocked stage does not stop stages that
   don't depend on it. A blocked `SF` whose section describes a fix is the
   unattended final review stopping to ask (`remote-driver.md`, *What the
   orchestrator refuses*): say so, and leave the fix to the user — run
   `/stage-run SF` attended, never add a `Fix:` stage or re-fire `SF` from here.

   **A run whose row never moved but whose stage branch was pushed during the
   run** (compared with the branches recorded at fire time; one left from an
   earlier run does not count) **is a stop with a merge pending, not a dead
   run** — most often a merge the stage could not make under `merge: manual`
   or a refusing rule. Look for the stage's open pull request into the plan
   branch (`gh pr list --base <plan branch> --state open`). If there is one,
   show it and ask (`AskUserQuestion`, header `Merge?`, naming the stage in words before its code); on yes, run
   `gh pr merge <N> --squash --delete-branch` as its own command, where the
   user's own rule prompts them, then **fire the stage again** per step 5:
   the merged `doing` row is on the plan branch now, and the fresh session's
   preflight records `done`. Carry on with the loop when the row reads `done`.
   If the merge is refused (red or missing checks, a protection rule), report
   the refusal as it is and stop as for a dead run. On no, or with no open
   PR, report the stage with the branch found and stop, as for a dead run.
   Where the stage also left a `.plan/BLOCKED.md` section, tell the user to
   delete it once the row reads `done`: this command never writes that file,
   and `plan-close` refuses while it is there.

   A run that stays dead past the grace period (no new push) is reported
   exactly as `remote-driver.md` prescribes — session id, link, what
   `get_run_log` showed, and what was actually left behind — and this command
   stops entirely: it never writes to the repository or guesses at the
   outcome on the stage's behalf.

7. **Loop.** Once every stage fired this round has settled, check whether
   this round fired anything: if every stage in the runnable set was
   gated (`human`, `local`, `live` or an unknown value) and none was fired, stop here and go straight
   to step 8 — recomputing the runnable set would produce the identical set
   forever, since a gated stage that is never fired never leaves `todo`.
   Otherwise recompute the runnable set (step 4) — a stage that just went
   `done` may have unblocked others — and repeat from step 5. Keep going
   until either nothing remains runnable, a round fires nothing, or a step
   above has stopped the command outright.

8. **End announcement.** When the loop ends, state explicitly:
   - Every stage this run fired and its outcome (`done`, `blocked`, a stop
     with a merge left pending, or a dead run), and every stage it found and skipped over for a `gate` other than
     `auto` (`human`, `local`, `live` or an unknown value, named as written),
     each with the `/stage-run <N>` a person needs to run.
   - If every stage is now `done` or `skipped`, say so and point at closeout —
     the typed command **`/plan-staged-rollout:plan-close`** — with
     the launch hint `plan-close.md` defines (*Launch hint*: recommended model
     and effort).
   - Otherwise, exactly what is left runnable, blocked, or gated, so a rerun of
     `/plan-run-cloud` — or a person picking one stage up with `/stage-run <N>` — has
     something concrete to act on.
   Then stop. This command never opens or merges the plan→main pull request in
   any case — that stays a person's action, always.

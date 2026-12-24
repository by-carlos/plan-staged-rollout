# <Project name> — plan & protocol

<One-paragraph statement of what this project builds and why. If a longer
design narrative exists, point at it here and keep this file as the executable
spec.> This file is the **single source of truth** for durable decisions: the
architecture, the frozen decisions, the stage index, and the operating
protocol every stage session follows. Decisions live here and are *referenced,
never copied* — a decision that exists in one place cannot diverge.

## Architecture (what we're building)

```
<Sketch the target layout / components here — the shape the finished work
takes. Keep it current; amend it when a stage changes the design.>
```

## Requirements

Captured first, before any decision, and played back to the user in plain
language for confirmation. The brief's Outcome, Day to day, Constraints and
Done sections are generated from here.

- **Outcome:** <what the user needs, in their own words.>
- **Day to day:** <how they will use it — where they are, which device, what
  happens while they are away.>
- **Constraints, ranked:** (1) <the one that wins a conflict>; (2) <…>.
- **Out of scope:** <what this plan will not do, with any issue it belongs to.>
- **Done, as checks:** <checks a script or a person can run.>

## Frozen decisions

Change these in THIS file only — never restate them in stage files or the
ledger. If a stage changes a decision, amend it here as the last step of that
stage (Operating protocol, finish step 3). Each decision carries its triage
group: **Decided** (reversible and low impact — settled with its reason, not
asked), **Needs you** (taste, irreversible, cost, security or anything
external — asked in the one bootstrap batch, and the answer recorded) or
**Default for now** (a working default no later stage uses, flagged to
revisit). A **Needs you**
decision still waiting for its answer names the stages that wait on it;
only those stages are blocked. A default a later stage builds on is settled in
S0, tagged `S0 settles it` until S0 rewrites the entry as **Decided**.

A value that an earlier stage may still settle or change and a later stage
uses (a version, a name, a path) is a decision too: it gets its own entry
here, and stage files point to that entry ("the version in D-5") instead of
writing the value. `## Artifacts` still writes its paths out.

`.plan/BRIEF.md` is the one-page brief generated from this file (stamp line
first, never edited by hand). Whoever edits this file regenerates it in the
same commit; feedback on the brief is applied here, never to the brief.

- **D-1 — <decision>** *(Decided)*. <The decision, then its reason.>
- **D-2 — <decision>** *(Needs you — answered)*. <The answer, then what was
  rejected and why.>
- **D-3 — <decision>** *(Needs you — pending; blocks S2)*. <The question and
  the recommended answer.>
- **D-4 — <decision>** *(Default for now — revisit at <stage or condition>)*.
  <The default and what would change it.>
- **D-5 — <decision>** *(Default for now — S0 settles it)*. <The default, how
  S0 settles it, and the stages that use it.>
- **Git strategy:** branch-per-stage (fixed — the only supported model).
  `.plan/` is **tracked** on the plan branch and the plan branch has an
  **upstream** — both are load-bearing, not housekeeping (preflight step 0.0).
  `main` → `plan-<slug>` (the plan branch; `.plan/` lives here) → one branch
  per stage `plan-<slug>-s<N>` (flat names — git refs can't nest a branch
  under an existing branch), each landing as a **squash-merged** PR into
  `plan-<slug>`; final PR `plan-<slug>` → `main` at closeout is a **normal
  (non-squash) merge** so each stage keeps its own commit on `main` —
  <or, when bootstrap found no merge commit allowed on the default branch,
  replace this clause with: a **squash merge**, so the stage history stays in
  the merged stage PRs; or, when a branch rule restricts the default branch to
  squash although the settings allow a merge commit: a **squash merge by the
  branch rule**, where a normal merge needs the rule's bypass; or, when the
  lookup failed: a normal merge, **not
  checked** against the repository's allowed methods>. The recorded method is
  the `final-merge` entry on the plan flags line; closeout words the final PR
  from it. Commits on a stage branch are compulsory
  and incremental (logical units as the stage progresses, not one commit at
  the end). The agent creates and pushes stage and plan branches without
  asking, and **opens** the stage PR as a compulsory part of finishing a
  stage — never merging without your OK, never pushing to `main`. The one
  carve-out is the plan-level `merge: auto` flag (Stage index, plan flags
  line): it gives that OK in advance for **stage PRs only**, so the session
  squash-merges its own stage PR once checks are green; the plan→main PR is
  manual in every mode. A stage
  cannot be marked `done` until its PR is merged into the plan branch; the
  `done` edit itself is committed on the plan branch *after* the merge
  (Operating protocol, finish step 5), never on the stage branch.
- **Worktree strategy:** worktree-per-stage (fixed — the only supported
  model). *The clone holds the plan; worktrees hold the work.* The main clone
  stays parked on `plan-<slug>` for the life of the plan — that is the only
  branch ever checked out there, which is what keeps `.plan/` readable and the
  `done` write committable at any moment without disturbing an in-flight
  stage. Each stage branch is checked out **only** in its own sibling
  worktree, `../<repo-dirname>-s<N>` (`-redo-<K>` for a redo), created from
  the plan branch tip. Provisioning prefers the harness's native worktree
  mechanism, but only when it honors this convention's exact branch and path
  names, and falls back to `git worktree add` otherwise; it never degrades
  to checking a stage branch out in the clone (Operating protocol, step 4).
  Teardown is part of finishing: a clean, fully-pushed worktree is removed
  with its merged branch, and anything else is left alone and reported
  (finish step 5).
- Decisions document: `<path from the repository's root>`
  <Only when an existing document was adopted; leave the entry out for
  `DECISIONS.md`. Keep the opening words: a run to the end reads this line as
  it starts, and lets the final review point agents at no other document.>
- **Final review stage:** the last stage (`SF`) is a standing plan review and
  stays last. It catalogs loose ends — each becomes an issue, a later plan (the
  programme), or an explicit "accepted, won't fix" — and NEVER implements and
  never adds a stage, except a **fix**: one that names the requirement, failing
  Done check or regression it repairs (never a feature), with the user present
  and saying yes, at most 3 per plan (a fourth is a hard stop in every mode).
  Unattended, `SF` stops and asks instead of adding a fix.

## What this plan needs from you

Everything a person must provide, collected once the stages were final and
asked in one message: decisions, programs to install, logins, and approvals
for a live system. An open item blocks only the stages it names (Operating
protocol, step 3). Never write a password or token here: name the login only.

| Item | Kind | Stages | State |
|---|---|---|---|
| <the decision in words> (D-2) | decision | S1, S3 | settled |
| <the decision in words> (D-3) | decision | S2 | open — blocks S2 |
| <program> | install | S1 | settled |
| <which login, for which account or service> | login | S2 | open — blocks S2 |
| <which live system, and the change> | live approval | S4 | agreed |

`Stages` = every stage the item serves. `State` = `settled`, `agreed` (a live
approval only) or `open — blocks S<N>`. An install or login is settled for
the machine the plan was made on; a stage run elsewhere checks it there. A
decision's answer stays in Frozen decisions; its row changes in the same edit. `agreed` settles access and
agreement that the stage may run: the `live` stage still asks for its yes
right before it changes the live system. A plan that needs nothing says
`Nothing.` in place of the table.

## Plan review

Run by bootstrap before the scaffold is committed — lenses, digest and
outcomes are defined in the `staged-rollout` skill's
`references/plan-review.md`.

- **Date:** <YYYY-MM-DD> · **Lenses:** Simplicity (always); <Lens> — <trigger
  that fired>.
- **Unsound** (<Lens>; only when a lens raised one): <verdict, one line> →
  <the user's answer>.
- <Where> — <finding, one line> → **changed** <what> | **follow-up** <issue> |
  **accepted** — <reason>.

## Repositories

<Only for a plan whose stages change more than one repository; leave this
section out otherwise. The plan lives in this (home) repository; each row
names one OTHER repository a stage changes. Home is never listed here — its
`final-merge` stays on the plan flags line.>

| repo | url | final-merge |
|---|---|---|
| <name> | <remote URL, no `user:token@`> | <merge \| squash \| squash-rule \| unchecked> |

`repo` = the folder name of that repository's clone beside the home clone
(`../<name>`): one safe path segment — letters, digits, `.`, `_` and `-`,
not starting with `-` or `.`, never `/`, `\`, `:` or `..`. `url` identifies
the repository (compared with the clone's `origin`); it is never a push target
on its own, and a URL carrying userinfo is rejected. `final-merge` is that
repository's own lookup, with the same values as the plan flag. Row order is
the closing order; home always closes last. An empty or absent table is a
single-repository plan. The shared parser and validator is the `staged-rollout`
skill's `scripts/multi_repo.py`.

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate | repo |
|---|---|---|---|---|---|---|---|---|---|
| S0 <keystone stage — the piece everything needs> | `stage-0-<slug>.md` | — | direct | inline | <model> | <effort> | auto | <lo>–<hi>h | |
| S1 <stage name> | `stage-1-<slug>.md` | S0 | direct | inline | <model> | <effort> | auto | <lo>–<hi>h | <name, or empty for home> |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| SF Plan review | `stage-f-review.md` | <last impl stage> | direct | inline | <model> | <effort> | auto | 0.2–0.4h | |

Plan flags: `run: to-end` · `merge: auto` · `plan-dir: delete` · `final-merge: <merge | squash | squash-rule | unchecked>`

Plan estimate: summed <lo>–<hi>h · elapsed <lo>–<hi>h

Estimate scale: <the number every range above was multiplied by, 1 when none was>

This table is the **single authoritative home** for every stage's `depends` /
`mode` / `exec` / `model` / `effort` / `gate` / `estimate`, and the **plan
flags** line under it is the home of the plan-level `run`, `merge`, `plan-dir`
and `final-merge` flags. The **plan estimate** line is computed from the `estimate` column by
the `staged-rollout` skill's `scripts/estimates.py plan`, never added up by
hand, and recomputed whenever a row's estimate or `depends` changes. The
**estimate scale** line never changes after bootstrap: a stage added or
re-estimated later is multiplied by the same number. Stage
files never restate them (a copy is what drifts), and the tooling reads them
from here: `/stage-run`'s weight check reads `model`/`effort` from this index,
the runnable-set logic (below) reads `depends` from it, an unattended runner
reads `gate` and `merge`, and `/plan-close` reads `plan-dir` and
`final-merge`. A stage that
isn't in this table is invisible to all of them — so adding a new stage
(including one the final review spawns) means passing the scope referee
(*Adding a stage*, below), then adding its row here first, in
running order, then running the `staged-rollout` skill's
`scripts/renumber_stages.py --slug <slug>`, which renumbers only the unstarted
stages (index, file names, ledger, `depends`, `BLOCKED.md`, `S<N>` references);
regenerate `.plan/BRIEF.md` in the same commit.

`merge` and `plan-dir` are this plan's **declared defaults**: the answers a
session applies when there is nobody to ask (`--unattended`). `final-merge`
is not a default but a lookup bootstrap made. An interactive
session still asks, taking the declared value as its recommendation. See the
`staged-rollout` skill, *Unattended mode*, for the full classification of
which questions have a default and which are hard stops in every mode.

Flag values: `mode` = `direct` \| `brainstorm`; `exec` = `inline` \|
`subagent(<model>)`; `model`/`effort` = launch hints (checked, not faked),
filled by the skill's tier rubric (*Flag heuristics*), whose risk paths are
defined only in the skill's `references/risk-paths.md` — each rubric move is
named on a `Tier raised:` line under the index, and a plan's own extra risk
paths on a `Risk paths:` line there, both prose and both left out when empty;
`gate` = `auto` \| `human` \| `local` \| `live` (may the stage be launched with
nobody watching? `human` means never — a person's judgment or presence is part
of the stage itself; `local` means never *by a driver that could be running
anywhere but the local machine* — the stage needs a resource only that
machine has: local hardware, a LAN-only host, a secret not committed anywhere
reachable, or a locally-installed toolchain; `live` means never by a driver
either — the stage deploys or changes a running system, so a person chooses
when it fires. Same refusal, different reason — an unattended runner stops in
front of any of the three exactly the same way. Runners fire a stage only when
its `gate` is `auto` or absent — and the local runner, `/plan-run-local`, also
`local`, since it runs on the local machine; any other value, unknown ones
included, is refused and named. Every stage that is not `live` is a build stage, and the
files it may touch are its `## Artifacts` list. Two `live` stages never run at
once: `/stage-run` preflight refuses to start a `live` stage while another
`live` stage's row is `todo` with a stage branch that has commits (preflight
step 0.5's live-sibling signature), and the session-start hook only notes it);
`estimate` = a range in hours such as `1–2h`, or `—` for none (a rough guess
at the stage's own session time, leaving out waits and blockers; the method
is the skill's `references/estimates.md`);
`merge` = `manual` \| `auto` (does the session merge its own stage PR into the plan
branch once checks are green, or offer it for your OK?); `run` = `to-end` \|
`watch` (does a run go on to the end — continuing past blockers to one
end-of-run review — or stop at the first stage that needs a person? `to-end`
needs `merge: auto`, and a plan with `to-end` and any other `merge` is
refused; an unknown value is refused and named; **absent reads as `watch`,
today's behaviour**, so a plan scaffolded before the flag runs exactly as it
always has); `plan-dir` =
`delete` \| `keep` (at closeout, is `.plan/` removed as the last commit on the
plan branch, or moved to `docs/plans/<slug>/` because the plan doubles as
documentation?);
`final-merge` = `merge` \| `squash` \| `squash-rule` \| `unchecked` (how the final plan→main PR
is merged: a normal merge so each stage keeps its commit, a squash where the
settings allow no merge commit, a squash by a branch rule where the settings
allow one (a normal merge needs the rule's bypass), or a normal merge whose allowed methods
bootstrap could not check; absent reads as `unchecked`);
`repo` = the repository the stage changes — empty (or `—`) for home, else a
row of `## Repositories`. It is the LAST column because readers find the
earlier columns by position; a plan without it is a single-repository plan.
Defaults stay cheap where cheap is safe, and preserve the fully-manual flow — `direct`,
`inline`, a model sized to finish the stage, `gate: auto`, `merge: manual`,
`plan-dir: delete`; a missing `gate` column, a missing plan-flags line, or a
missing entry on it means those defaults. Escalate only where a stage has
genuine open design questions (`brainstorm`, which also makes it
`gate: human`), needs a resource only the local machine has (`gate: local`),
deploys or changes a running system (`gate: live`), or has heavy iteration
churn (`subagent`). `merge` governs stage PRs only —
the plan→main PR at closeout is manual in every mode.

**Stage IDs** are plain numbers (`S0`, `S1`, `S2`, …) plus `SF` for the final
review. Numbering follows running order: stages that can run side by side get
consecutive numbers, and a stage never has a lower number than anything it
`depends` on. A suffixed ID (`S12b`) is never created — not at scaffold time
and not when a stage is inserted — but an existing one is still read, because
a started stage keeps its ID and plans already in flight keep running.

### Runnable set & waves (derived, never stored)

The `Depends` column is a full dependency graph, so everything about execution
order is **derived from it** — waves and parallelism are never written down as
their own column. A stored copy is what drifts; the graph is the truth.

- **Runnable set:** every stage whose `LEDGER.md` status is `todo` and whose
  `depends` are all `done` or `skipped` — a skip is a settled outcome, not an
  unmet dependency, so it must not deadlock a dependent — plus any `doing`
  stage (resumable). This is a
  *set*, not a single stage. When it holds more than one, those stages have no
  dependency on each other and can be run **concurrently, one per fresh
  session**.
- **Waves:** wave 0 is every stage with no `depends`; wave *k* is every stage
  whose deepest prerequisite sits in wave *k−1*. The number of waves is the
  fewest rounds the plan can take, and the **critical path** — the longest
  chain of `depends` edges — is the floor on elapsed time that no amount of
  parallelism removes.
- **`depends` means "cannot safely start until", not "written after".** List
  only genuine prerequisites. Chaining `S0 → S1 → S2 → S3` when the real graph
  is `S0 → {S1, S2, S3}` costs three rounds instead of two and hides the cost,
  because the index still looks correct.
- **Concurrency is an operator action.** Nothing here launches sessions:
  running a wave in parallel means opening one session per stage yourself —
  or leaving it to an unattended runner outside any session, which launches
  only `gate: auto` stages (or stages with no `gate` column; the local runner
  also `local` ones) and stops in front of any other value — `human`, `live`,
  and `local` for a cloud runner. What
  the protocol owes you is that doing so is safe — see *Concurrent stages*
  below.

### Concurrent stages (when the set fans out)

Running two stages at once changes nothing about the git model: still one
branch per stage, one PR per branch, one stage per session. It adds one
structural fact and four rules about timing.

- **Separate working trees are what make concurrency physical.** Each stage
  runs in its own worktree, so two sessions never contend for `HEAD` and
  neither can see the other's uncommitted work. The rules below are about
  what happens when their *branches* meet at the plan branch.
- **A sibling's stage branch is expected state, not drift.** Two stage
  branches cut from the same plan-branch tip is exactly what a fan-out looks
  like. Preflight step 0.5 classifies by whose stage the mismatch belongs to:
  drift on the stage *this* session is about to run still stops it, while
  another stage's in-flight branch is reported and stepped over.
- **The plan branch is the serialization point.** Parallel stage PRs merge
  **one at a time, first come first served** — there is no queue to manage.
  Whoever merges second re-syncs first (finish step 4): merge the plan branch
  *into* the stage branch, resolve there, and re-run the acceptance checks. A
  PR GitHub calls "mergeable" only means no textual conflict — not that this
  stage still passes after the sibling's change landed.
- **Shared write territory is a `depends` edge.** Two stages with no logical
  relationship can still write the same files, and `Depends` is the only place
  that can express it — so express it there and let the wave structure narrow
  accordingly. There is deliberately **no** separate "territory" field: a
  second place to record the same constraint is a second thing to drift. If
  the overlap is small and genuinely order-independent, leaving both stages in
  one wave is a legitimate choice, and the re-sync-and-re-verify rule above is
  the net that catches it.
- **The `done` ledger write can race.** It is a direct commit on the plan
  branch (finish step 5), so two sessions finishing minutes apart collide
  there. Finish step 5 says how: edit after the fast-forward, replay on
  rejection, never force-push the plan branch.

### Adding a stage — the scope referee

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

## Operating protocol (every stage session)

A stage whose `repo` cell names a row of `## Repositories` runs these steps
with the changes in *A stage in another repository*, below. Every other stage
— and every stage of a plan without that section — follows them as written.

0. **Preflight & sync (required):** run this before reading any status or
   touching any branch. The ledger is canonical but may only be trusted
   *after* it passes — git state inherited from a previous session, a remote
   merge, or a crash is verified here, never assumed.

   **Run it as one call, and act on its verdict.** From the tree the session
   starts in (the clone, or a resumed stage's worktree), run `python3
   .plan/preflight.py --slug <slug> --stage <id>` (`python` where that is
   the interpreter's name). It runs checks 0.0 to 0.6 below, in order, and
   prints one verdict first:
   - **`OK`** — every check passed. The ledger slice (step 1) follows.
   - **`REPORT: <n> item(s) …`** — nothing stops the stage. Each line under
     it opens with its class — `self-healing`, `live sibling`, `orphan
     worktree`, `block`, `resume`, `stale brief`, `other repository` — and
     goes in the preflight report; act on it as its check below says. The
     ledger slice follows.
   - **`STOP: <reason>`** — a hard gate failed or the ledger has drifted.
     The lines under it say what was found and what would fix it, then any
     report lines. Report it as it stands and stop (check 0.7).

   It exits `0` on `OK` and `REPORT`, `1` on `STOP`, and `2` when the stage
   is not in the stage index. The script writes only what the checks' own
   commands write, the fetch and the fast-forward: every action a verdict
   line names (recording a self-healed `done`, entering a worktree,
   regenerating the brief, pushing the plan branch) is this session's, and
   the rules below decide it. If `.plan/preflight.py` is missing (a plan
   scaffolded before it existed), run the `staged-rollout` skill's
   `scripts/preflight.py` with `--plan-dir .plan` added. Where no copy will
   run, run the checks below by hand, in order: they are what the script
   checks.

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
      - **A fresh stage starts in the clone**, which is where step 4 creates
        its worktree.
      - **A resumed stage must run inside that stage's worktree.** If the
        worktree exists but this session is in the clone, print its path and
        enter it (step 4's provisioning rule) — do not check the branch out.
      - Detached HEAD anywhere, or a worktree whose HEAD is not its own stage
        branch → stop and report.
   5. **Reconcile ledger vs reality:** cross-check the `LEDGER.md` status
      table against actual branch and PR state (`gh pr list --base
      plan-<slug> --state all`, `git branch -a --no-merged plan-<slug>`).
      Classify each mismatch by *whose* stage it belongs to — the stage this
      session is about to run, or another one:
      - **Self-healing:** a `doing` row whose stage PR is already merged
        means the merge happened remotely — complete the finish protocol's
        post-merge bookkeeping (finish step 5) by recording that row `done`
        on the plan branch. If that row is the stage *this* session was
        launched to run, the stage is finished: skip to finish step 6 (the
        announcement) — it is neither a resume nor a redo, in any mode.
      - **Drift — report and stop:** a `done` row with an open or unmerged
        stage PR; an open stage PR based on `main` instead of
        `plan-<slug>`; and **this session's own stage** showing a `todo` row
        while its stage branch already exists with commits (a crashed
        earlier attempt at the very stage you are starting — resume it or
        discard it, don't run over it). A session already inside that
        stage's own worktree is the resume (step 0.4), not drift: the script
        reports it as `resume`.
      - **Report and continue:** *another* stage's `todo` row with an
        existing stage branch that has commits. Under concurrent execution
        that is the ordinary signature of a **live sibling** — a session
        working that stage right now, whose `doing` flip and evidence are
        still on its own unmerged branch and therefore invisible from here.
        Halting would stop every parallel session, so list each one in the
        preflight report (stage id, branch, whether it has an open PR) and
        carry on. Detection is re-aimed, not weakened: the same signature
        with no session behind it is a crashed stage, it reappears in every
        later preflight report, the final review stage sees it, and closeout
        still refuses to run while any stage PR is open or unmerged.

      Then reconcile **worktrees** by the same rule, from `git worktree list
      --porcelain` — but only worktrees whose branch matches
      `plan-<slug>-s*`. An operator's unrelated worktree (any other branch)
      is none of this plan's business: it is ignored entirely, never
      classified into any bucket below and never offered for removal. A
      worktree belonging to *this* session's stage that this session did not
      create is the crashed-attempt case — stop, resume or discard it, don't
      run over it. A worktree for *another* `todo`/`doing` stage is the
      ordinary live sibling — list it and carry on. A worktree whose stage
      branch is already merged or gone is an **orphan** from an interrupted
      teardown — report its path and offer removal; never remove it unasked,
      and never assume it is empty.

      The rows reconciled are the plan branch's, as the sync left them. A
      stage whose `repo` cell names a row of `## Repositories` is
      reconciled as *A stage in another repository* (below) says; the
      script's `other repository` line names each one.

      Finally, print the **ledger slice** (step 1) — after this sync, so it
      shows the plan branch as it now stands; the script prints it after its
      verdict — and read its block section
      first. That section names every block on this stage or a stage it
      `depends` on, from either place a block is recorded: a `blocked` row,
      or a `### S<N>` section of `.plan/BLOCKED.md`; the slice's plan-wide
      part lists the other stages' sections. (No slice — see step 1 — means
      reading `.plan/BLOCKED.md` itself, if it exists.) A section there
      records a stage a previous session or an unattended runner marked
      `blocked` while its `LEDGER.md` row still reads `todo` or `doing` — so
      the row alone will not tell you. List each one in the preflight report,
      and where the section belongs to **this session's own stage**, state what
      it was waiting on before starting, so the stage is not walked straight
      back into the same gate. Relaunching by hand is itself the operator's
      answer, so this does not stop the session; deleting the section is theirs
      to do, not yours (*Recording a block*, below).
   6. **Check the brief is current:** if `.plan/BRIEF.md` exists, compare
      its line-1 stamp (`Generated from PLAN.md @ <hash> — do not edit`)
      with the first 12 hex characters of `git hash-object .plan/PLAN.md`,
      both read in the clone on the freshly synced plan branch. A match needs
      nothing. A mismatch means the brief is stale — two sibling stages that
      each amended `PLAN.md` and regenerated leave a merged file matching
      neither — so regenerate it before anything reads it: rebuild each
      section from the `PLAN.md` section its italic *From `PLAN.md` › …* line
      names, keeping the headings and their order, write the new stamp, and
      carry nothing over that `PLAN.md` no longer holds. Commit it directly
      on the plan branch (`chore(plan): regenerate brief`) and push, with the
      `done` write's race handling (finish step 5): edit after the
      fast-forward, replay on a rejected push, never force-push. The file is
      the brief; an artifact render of it, if one was published, is not
      republished here. No `.plan/BRIEF.md` — a plan scaffolded before briefs
      existed — means this step does nothing.
   7. **Report, don't repair:** on anything preflight can't fast-forward or
      reconcile, stop with an accurate report of the state and what would fix
      it — no auto-stash, no reset, no branch deletion, no `git worktree
      remove --force`, and no automatic `git worktree prune`. A lookup that
      fails (the fetch, or `gh` not signed in) is a stop too: state that
      cannot be read is never taken as clean.
1. **Read only:** this file + the target stage file + the **ledger slice**
   (below), in place of `LEDGER.md` + any docs the stage file names + the
   **decisions in force** covering this stage's files (below). Do NOT scan the
   rest of the repo. (Exception: the final review stage reads the *entire*
   ledger on its first pass — its slice prints the blocks and then the whole
   ledger; a redo after a fix reads only what the stage file's header lists.
   The decision-carry stage, when the plan has one, also reads the whole
   `LEDGER.md`, because amendments to frozen decisions can sit in any stage's
   notes.)

   **Ledger slice.** From the repository root, run `python3
   .plan/ledger_slice.py --stage <id>` (`python` where that is the
   interpreter's name). It prints the part of `LEDGER.md` this stage needs,
   verbatim: first, every block on this stage or a stage it `depends` on;
   then the whole status table; this stage's notes block and those of the
   stages it `depends` on; and everything plan-wide — the ledger's own text
   and guidance, any other `##` section, S0's *Starting state*, every
   `Added by` line, and the other stages' `.plan/BLOCKED.md` sections. Its
   last line names the notes blocks it left out. It only reads: every ledger
   write still edits `LEDGER.md`, and the slice prints the line numbers of
   this stage's row and notes heading so that edit needs no whole-file read.
   If `.plan/ledger_slice.py` is missing (a plan scaffolded before it
   existed) or will not run, read the `LEDGER.md` status table, the notes
   blocks of the stages this one `depends` on, and `.plan/BLOCKED.md` from
   the files instead. If the stage turns out to need an entry the slice left
   out, read that entry from `LEDGER.md` and say so in the stage's notes
   block.

   **Decisions in force.** The repository's decisions document is the one
   the Frozen decisions above record as adopted (bootstrap records it as a
   **Decided** item — an existing current-decisions document, or
   `DECISIONS.md`); with none recorded, it is `DECISIONS.md` at the
   repository root. If it exists, match each path in the stage file's
   `## Artifacts` section against each area's `Paths:` line — an area covers
   an artifact when either path lies under the other (a trailing `/` is a
   subtree, `*` and `**` are globs, `.` is the whole repository) — and read
   too every `DECISIONS.md` in an artifact's parent folders and any file an
   area's `Moved:` line names. Show the covering areas' entries, verbatim
   under their area headings, before implementing. They bind the stage as
   frozen decisions do: work that would contradict one is settled only by a
   frozen decision here that says so — otherwise it is a question for the
   user, and unattended it is a block (*Recording a block*). An adopted
   document with no `Paths:` lines cannot be matched: name it in one line so
   the stage reads what applies. No decisions document, or no `## Artifacts`
   section, means nothing to show and nothing else changes.
2. **Weight check:** compare the session's model against the stage's `model`
   flag (your system prompt states your model), checked mechanically against
   the `staged-rollout` skill's **Model weight tiers** rubric — not a guess
   about your own weight; state the `effort` actually set, read from
   `CLAUDE_EFFORT`, next to the stage's `effort` flag (`med` = `medium`), and
   say it could not be read if that variable is absent rather than assuming
   it matched — an unreadable effort is not a mismatch and neither asks nor
   blocks. If the session is lighter than recommended, or the effort set
   differs from the flag (higher or lower — both are misaligned), **stop**
   before doing anything: name the mismatch and the model and effort to
   relaunch with. There is no continue option; nothing is written and the
   row stays `todo`. A heavier model alone is not a mismatch. Attended, first
   load `mcp__ccd_session_mgmt__set_session_model` and
   `mcp__ccd_session_mgmt__set_session_effort` with one `ToolSearch`
   (`select:` both); if they load, ask no question of your own: say in one
   plain line what will switch and why (the app may ask to approve each
   switch), then call, in one message and with `session_id: "self"`, only
   the one(s) whose value differs, model first, then effort, and re-run
   this check (the switch applies mid-turn; `CLAUDE_EFFORT`
   follows it). No tools, a denied prompt, or a still-failing check: end
   the stop with one plain line the operator can act on in place — *"switch
   the model and effort in this session's model menu to \<model> /
   \<effort>, then type **go** (or just **.**)"* — and treat a **go** or
   **.** as the next message as a fresh start of this same stage, re-reading
   the model and `CLAUDE_EFFORT`: it re-checks, it never overrides. If the
   disclosed model doesn't recognizably match a tier in the rubric, don't
   guess — state the exact model ID/name and ask the user which tier applies.
   **Unattended?** If this session was launched with nobody to answer it (an
   unattended runner, or `/stage-run`'s `--unattended` argument), check the
   stage's `gate` first: a stage whose `gate` is anything but `auto` — `human`,
   `local`, `live`, or a value not in that list — is never
   started unattended; report that and stop here. The one exception is
   `local` in a session `/plan-run-local` launched (`/stage-run`'s
   `--runner local`): that driver runs on the local machine, so it starts. For a stage that starts, every offer or
   question in this step and the ones below either has a **declared default**
   on the plan flags line or is a **hard stop** — there is no third option
   and nothing waits for an answer (see the `staged-rollout` skill,
   *Unattended mode*, for the full classification). Nothing in this step has a
   declared default, so a lighter-than-recommended model, a readable effort
   that differs from the flag, or an unrecognised tier marks the row `blocked` with the mismatch as the runbook, commits it
   per *Recording a block* below — this step runs before step 4, so that is a
   direct commit on the plan branch — and stops.
   Unattended, never end the turn while a command this session started in the
   background is still running: that can end the session and leave the stage
   with no outcome. Wait for test runs, gates and PR checks in the foreground,
   in pieces of at most 9 minutes when a wait outlasts one command's 10-minute
   limit, before merging, writing the ledger or recording a block. A
   usage-limit reset is never waited out: push, leave the row `doing` with a
   handoff note, and end.
   One exception to "no third option", only when the plan flags line reads
   `run: to-end`: a later question these decisions do not settle may take a
   default under the stage file's *Defaults and side-by-sides* section.
3. **Dependency gate:** for every `depends` stage, confirm it is `done` or
   `skipped` in `LEDGER.md` **AND its stage branch/PR is merged into the plan
   branch** (`git fetch` first — the merge may be remote and not yet local).
   Both must hold, for a `skipped` dependency exactly as for a `done` one: a
   skip still commits its ledger row and opens a PR (nothing here exempts it
   from the git strategy above), and a dependent branched before that PR is
   merged would silently miss the decision. A `done`/`skipped` ledger row
   alone is not enough: a stage branched off the plan branch before a
   prerequisite's PR is merged will silently lack that prerequisite's work. If
   either isn't true, stop and say so. This gate is always satisfiable:
   **every** stage has repo artifacts, because `.plan/` is tracked and every
   stage edits the ledger — a documentation- or decision-only stage, and a
   skipped one, still commits its `PLAN.md`/`LEDGER.md` changes and still
   opens a PR. A depends-stage with no PR means preflight step 0.0 was
   skipped, not that the stage was exempt.

   **Open items.** Then read *What this plan needs from you*. A row still
   `open` that names this stage stops it, and a row that names only other
   stages never does. Attended, ask for that item now; once it is settled,
   update the row (and the frozen decision it points to) on this stage's
   branch, regenerate the brief, and go on. Unattended, record a block
   (*Recording a block*) naming the item. A plan without that section has
   nothing to check here.
4. **Branch & worktree:** the stage runs in its own sibling worktree and the
   clone stays on the plan branch (frozen decision above). Create branch and
   worktree together from the plan branch, which preflight step 2 already
   brought up to date — or use them as-is if the human already made them:
   - **Prefer the harness's native mechanism** where there is one (Claude
     Code's `EnterWorktree`, or the `superpowers:using-git-worktrees` skill
     when installed) — but only if it honors this protocol's naming
     convention (branch `plan-<slug>-s<N>`, path `../<repo-dirname>-s<N>`).
     A mechanism that picks its own path or branch name breaks the ledger's
     path references, the teardown command, and the next session's resume
     lookup — none of them can find a worktree under any name but this one.
     If it can't be pointed at this exact name and path, don't use it.
   - **Otherwise:** `git worktree add ../<repo-dirname>-s<N> -b
     plan-<slug>-s<N> plan-<slug>`, then work there by absolute path for the
     rest of the stage.
   - **If the harness refuses to work outside its starting directory:** stop,
     print the worktree path, and tell the operator to relaunch this stage
     with that path as the working directory. **Never** fall back to checking
     the stage branch out in the clone — that closes the ledger window and
     breaks every concurrent session.
   - **A fresh worktree holds only tracked files.** Untracked local setup the
     stage needs — `.env`, local config, build caches, dependency directories
     — is not there. Copy what it needs and record in the ledger notes what
     you copied, because the next session starts from the same blank slate.
   **Redo:** re-running a `done` stage cuts a fresh
   `plan-<slug>-s<N>-redo-<K>` branch in its **own** worktree
   (`../<repo-dirname>-s<N>-redo-<K>`) from the current plan branch tip —
   never reuse a merged stage branch or its worktree.
5. **Honor `mode` / `exec`:**
   - `mode: direct` → state a one-line plan, then implement.
   - `mode: brainstorm` → run a design pass scoped to THIS stage first,
     treating frozen decisions as settled; land outcomes as frozen decisions
     here, not in a second spec.
   - `exec: inline` → implement in this session.
   - `exec: subagent(<model>)` → act as orchestrator and dispatch the
     implementation to a subagent so the churn stays out of this context.
6. **Scope discipline:** do only this stage. Work belonging to another stage →
   note it in the ledger notes and leave it untouched. It may become a new
   stage, through the scope referee (*Adding a stage*, above).
   **Acceptance is the stop line.** Once this stage's Acceptance checks pass,
   the stage is finished. More of the same work — a proof of concept
   hardened into the production build, one more feature in the same files —
   is a new stage however natural the next step looks, and it is handled
   exactly as above: a note, then the scope referee when attended, parked
   work when unattended. Work that crosses `## Requirements` ›
   **Outcome** or **Out of scope** is handled the same way before Acceptance
   passes too.
   **Parked work** is work this stage found and will not do, and that no
   stage of this plan will: a follow-up, a stage left out, a shortcut that
   needs its own ticket. List each under a `#### Parked` heading in this
   stage's notes block as you find it, one line each; finish step 5 writes
   them to `.plan/PARKED.md`. **No stage session files an issue, the final
   review (`SF`) included**: the final review proposes the issue set, and
   `/plan-close` files it after a person's yes.
7. **Finish protocol (required):**

   **Run the bookkeeping as two calls, one on each side of the merge
   question, and act on each verdict.** The sub-steps below are the rules;
   `.plan/finish.py` runs their mechanical part. First, this session runs
   the stage's Acceptance checks and pastes the output into the notes block
   (sub-step 1), makes any frozen-decision amendment (sub-step 3), commits
   the stage's own work, and writes the PR body to a file outside the
   repository. Then, from the stage worktree, run `python3 .plan/finish.py
   pre-merge --slug <slug> --stage <id> --verified <yes|no> --result "<the
   row's one-line result>" --title "<PR title>" --body-file <file>
   --plugin-root <plugin>` (`python` where that is the interpreter's name).
   It writes the `Actuals:` and `Artifacts check:` lines and the row's date,
   verified mark and result (sub-steps 1–2), commits the plan folder, pushes
   the stage branch, opens the PR — the adapter's dry run, then `pr-create`,
   reusing a PR already open — and runs the sibling re-sync check (sub-step
   4); its `PR:` line is the PR's URL. The merge question stays this
   session's: the offer, or the merge itself under `merge: auto` (sub-step
   4). Once the PR has merged, run `python3 .plan/finish.py after-merge
   --slug <slug> --stage <id> [--parked-file <file>] --plugin-root <plugin>`
   from the clone or the stage worktree. It fast-forwards the clone, runs
   the estimates check, appends the parked entries this session wrote to
   `--parked-file` through `parked.py append`, flips the row to `done`, and
   commits and pushes, replaying its commit (up to twice) past a sibling that pushed
   first (sub-step 5). Its `Teardown:` lines say which stage worktree looks
   safe to remove; the removal is this session's. A later session recording
   `done` for a merged stage it did not work (a preflight `self-healing`
   line) runs `after-merge` the same way.

   Each call prints one verdict first:
   - **`OK`** — every step ran; the `Done:` line says what was written.
   - **`REPORT: <n> item(s) …`** — the steps ran. Each line under it goes in
     the stage's report and is acted on by its class: `re-sync` (merge the
     plan branch in, re-run Acceptance, replace the evidence, and run
     `pre-merge` again before the merge question), `actuals waived`,
     `artifacts check not run`, `PR not opened` (open it as sub-step 4 says;
     a cloud session uses the GitHub MCP server), `parked file ignored`,
     `no PARKED.md`.
   - **`STOP: <reason>`** — a step failed or a gate held. The lines under it
     say what was found and the fix, and `Done before the stop:` what had
     been written. Fix it and run the same call again: a re-run replaces its
     own lines rather than adding them. After a `STOP` from `after-merge` the
     row still reads `doing`.

   Both exit `0` on `OK` and `REPORT`, `1` on `STOP`, and `2` on a usage
   error. `<plugin>` is the plugin's root, where `effortlog.py`,
   `artifacts_check.py`, `estimates.py` and the GitHub adapter live; where
   none is found, a step whose script is missing is reported and the rest
   still run. The script never merges, removes a worktree, force-pushes, or
   rebases a stage branch. If `.plan/finish.py` is missing (a plan scaffolded
   before it existed), run the `staged-rollout` skill's `scripts/finish.py`
   with `--plan-dir .plan` added. Where no copy will run, follow the
   sub-steps by hand. A stage in another repository finishes by hand, as *A
   stage in another repository* below says: the script refuses it.

   1. Run the stage's **Acceptance** checks; paste the real output into the
      stage's notes block in `LEDGER.md`. When S0's notes block holds a
      *Starting state*, compare every failing check against it: one that
      failed the same way there is noted `pre-existing (starting state)` and
      does not count against this stage, and any other failure does. Then
      add this session's
      **`Actuals:` line** to the same block: run the skill's
      `scripts/effortlog.py usage` and paste its `line` as is (`pre-merge`
      writes it, and the Artifacts line below; by hand, run each script and
      paste its line). Every session
      that worked on the stage adds one, including one that stops `doing` or
      `blocked` (with its handoff note or runbook). Then add the
      **`Artifacts check:` line**, from the stage worktree: run the skill's
      `scripts/artifacts_check.py --stage-file .plan/<this stage's file>
      --base origin/plan-<slug>` and paste its line as is — `match`,
      `undeclared` (no paths in `## Artifacts`) or `outside: <paths>`. Test
      files, and files another stage's `## Artifacts` lists, are never
      `outside`. It is a record, never a gate: nothing stops on it, and the
      final review judges each `outside` line.
   2. Update the stage's table row: absolute date, verified yes/no, one-line
      result (`pre-merge` writes them, the result from its `--result`) —
      but the status stays `doing` here. `done` is recorded only
      after the PR merges (step 5 below), so a `done` row is always visible
      from a synced plan branch. Detail goes in the notes block, never the
      table. A stage stopping `blocked` instead of finishing never reaches
      step 5 at all — *Recording a block* below says where its row and runbook
      are committed, and it still opens its PR at step 4.
   3. If a decision changed or was added, amend **Frozen decisions in this
      file** — nowhere else — and, when `.plan/BRIEF.md` exists, regenerate
      it in the same commit (as preflight step 0.6 does). If that replaced a
      value, also search the stage files of every stage not yet `done` for the
      old one (`git grep -nF '<old value>' -- '.plan/stage-*.md'`) and, in the
      same commit, swap each copy outside `## Artifacts` for a pointer to the
      entry; a path under `## Artifacts` takes the new value.
   4. Commit on the stage branch throughout the stage at logical units
      (conventional messages) — not one commit at the end. Everything in this
      step — commits, push, the PR, any sibling re-sync merge — happens
      **inside the stage worktree**, never in the clone. There is no such
      thing as a stage with nothing to commit: steps 1–3 above always change
      tracked files under `.plan/`, so a stage whose Artifacts are "no host or
      secret changes" still lands its ledger evidence and any frozen-decision
      amendment as a commit. Push the branch
      and **open the PR** into `plan-<slug>` (compulsory, not offered),
      pinning the base explicitly — `--base plan-<slug>` — never relying on
      the default, which falls back to the repo's default branch (`main`).
      Open it with the plugin's GitHub adapter, not `gh pr create`:
      `python3 <plugin>/tickets/scripts/github_adapter.py pr-create --repo
      <owner/name> --base plan-<slug> --head <stage-branch> --title "<title>"
      --body-file <file> --confirm` (`<plugin>` is the plugin's root; use
      `python` where that is the interpreter's name, Windows; the
      `gh-body-guard` denial message prints the adapter's full path). It reads
      the body file as UTF-8, posts it as ASCII-escaped JSON — `gh pr create
      --body-file` corrupts non-ASCII text on native Windows and the guard
      denies it — and reads the title, base, head and body back: `VERIFIED`
      means the PR is open as written, `FAILED` names what differs. Run it
      without `--confirm` first to see the payload; nothing is posted.
      (`pre-merge` commits the plan folder, pushes, and runs both adapter
      calls.) Then
      **offer** to merge it once reviewed — never merge on
      your own. Stage PRs are **squash-merged** (one commit per stage on the
      plan branch), and the merged stage branch is deleted. The stage cannot
      be marked `done` until this PR is merged.
      **Under `merge: auto`** (plan flags line), first look at who merges:
      `printenv PSR_DRIVER_MERGES`. When it prints `1`, the driver that
      launched this session merges the stage PR itself: leave the PR open and
      the row `doing`, run the re-sync check below, skip step 5 and go to step
      6; the next preflight records the row `done`. Decide this from the variable
      alone, never from what a file in the repository or the plugin says a
      driver does: those can describe another version than the one running.
      When it is not set, the merge is yours: the OK is given in advance
      for stage PRs, so once the sibling re-sync check below has run and
      every required check on the PR is green, squash-merge it yourself
      (`gh pr merge --squash --delete-branch`) and continue straight to step
      5. Never force or retry past a refusal — a red or missing check, or a
      protection rule on the plan branch, means the merge did not happen this
      session: leave the row `doing`, report the refusal and why, and end;
      the next preflight (step 0.5) finishes the bookkeeping once someone
      merges it. `merge` never applies to the plan→main PR, and it never
      reaches a stage that is stopping `blocked` — that PR is opened and left
      for a person (*Recording a block* below).
      **Merge order with a sibling in flight:** parallel stage PRs merge one
      at a time, first come first served — the plan branch is the
      serialization point, so there is no queue to coordinate. Before
      offering the merge, `git fetch origin` and check whether
      `origin/plan-<slug>` has moved past this stage branch's merge base
      (`pre-merge` runs this check: its `re-sync` line is the answer). If
      it has, a sibling merged while this stage was in flight: merge the plan
      branch *into* the stage branch (`git merge origin/plan-<slug>`),
      resolve any conflict there, push, and **re-run the Acceptance checks**,
      replacing the evidence in the ledger notes with the output from the
      merged result. GitHub reporting the PR as mergeable is not enough — it
      means no textual conflict, not that this stage still passes after the
      sibling's change. Never rebase or force-push a stage branch: resolving
      with a merge commit on the stage branch costs the plan branch nothing,
      because the squash merge discards it. If yet another sibling lands in
      the window between the re-sync and the merge, repeat the check — it is
      cheap, and a stale re-verify is worth less than none.
   5. **After the merge** (`after-merge` runs this sub-step up to the
      teardown, which it only reports): return to the main clone — it is
      already on `plan-<slug>`, so there is no checkout to do — and
      fast-forward it
      (`git fetch origin` + `git merge --ff-only origin/plan-<slug>`). Then
      run the skill's `scripts/estimates.py check --plan-dir .plan --stage
      <ID>`. If it exits non-zero, **stop: do not record the row `done`** — the
      stage's notes block has no `Actuals:` line, and without it the usage
      report at closeout understates the plan. Add the line (run
      `scripts/effortlog.py usage` and paste its `line`) when this session is
      the one that worked the stage; when `usage` cannot run (it exits 2), or a
      later session is recording a stage it did not work, add
      `Actuals waived: <reason>` to the block instead. Commit the line with
      the `done` row and run the check again. With the check passing, flip the
      stage's row to `done` as a direct commit on the plan branch and push. The `done` edit lives on the plan branch, after the merge —
      never on the stage branch.
      **Parked work goes in the same commit.** For each line under the
      stage's `#### Parked` heading (step 6), write one entry, in the shape
      `.plan/PARKED.md`'s comment gives: self-contained, so a reader who
      never opens the ledger can act on it, and carrying a wait's date,
      check, pass condition and action on failure when it is one. Put the
      entries in a scratch file outside the repository and add them with
      `python3 .plan/parked.py append --file <that file>` (`python` where
      that is the name; `--file -` reads stdin), which places them at the end
      of `## Entries`. **Never type them into `PARKED.md` yourself**: text
      added at the end of the file lands under `## Proposed issue set`, which
      the final review rewrites from scratch. Exit 2 means nothing was
      written: fix what it names and run it again. Only when no Python can
      run it, edit by hand, just above the `## Proposed issue set` heading.
      Never edit another stage's entry: a suspected duplicate is a new entry
      with its own title and a `- **Duplicates:** <title>` line. A plan with
      no `PARKED.md` (scaffolded before it existed) keeps the list in the
      notes block, as before. A later session finishing this bookkeeping for
      a stage it did not work writes the entries from that list. `SF` is the
      exception: it writes its entries on its own branch, before its
      analysis (`stage-f-review.md`), so its finish appends none. If the merge doesn't happen this session,
      leave the row `doing` and end anyway; the next session's preflight
      (step 0.5) completes this bookkeeping when it finds the merged PR.
      **If a sibling stage is running, this write races.** Both sessions
      commit directly on the plan branch, so: make the edit *after* the
      fast-forward (never before), touch only your own row and append only
      your own `PARKED.md` entries, and push immediately. If the clone is dirty on arrival and the change isn't
      yours — a sibling's session is mid-edit in this same clone — wait and
      retry rather than committing on top of it or folding it into your own
      commit; that is the one case the push-race handling below doesn't cover,
      because it happens before either side has pushed. If the push is
      rejected as non-fast-forward, the sibling won the race by seconds —
      fetch and replay your single ledger commit on top (`git pull --rebase
      origin plan-<slug>`), then push again. **Never
      force-push the plan branch**: last-writer-wins would erase the
      sibling's `done` row. If the replay conflicts, both rows are wanted —
      the two edits touch adjacent lines of the same table, or append to the
      end of the same `PARKED.md` list, so resolve by keeping **both**.

      **Then tear the worktree down, from the clone.** If the stage worktree
      is clean and fully pushed, remove it and delete the merged stage branch:
      `git worktree remove ../<repo-dirname>-s<N>`, then `git branch -D
      plan-<slug>-s<N>`. Use `-D`, not `-d` — the stage PR was squash-merged,
      so git's own merge-tracking never sees this branch as merged into
      `plan-<slug>` and `-d` refuses with "not fully merged" even though the
      squash commit already carries the work safely onto the plan branch,
      which is exactly what makes `-D` safe here. If the worktree holds
      anything uncommitted, unpushed, or stashed, **leave it** and report its
      path and what is in it — a worktree is a real directory and its
      contents are not
      recoverable from git. Never `--force`, never `prune` to tidy up; an
      orphan left behind is reported by every later preflight and gates
      closeout, which is the safe failure. **The two thresholds differ on
      purpose:** a stage leaves anything it is unsure about, and closeout
      sweeps up whichever of those turn out to be merged with nothing
      unpushed. Erring towards leaving costs a line in a report; erring
      towards removing costs a directory git cannot give back. If the merge did not happen this
      session, the worktree stays — teardown belongs with the `done` write.

      End the session in the clone, on the plan branch.
   6. Announce: this stage is **finished**, then the **complete runnable
      set** — *every* `todo` stage whose `depends` are now all `done` or
      `skipped`, not just the first (see *Runnable set & waves* above). For
      each one, give
      the exact prompt/command to run it, its recommended `model`/`effort`
      and its `gate` from the stage index — a `gate: human` stage needs a
      person at the keyboard, a `gate: local` stage needs a machine that
      has what it needs, and a `gate: live` stage changes a running system (no
      two at once), so an unattended runner reading this stops in front
      of each. If the set holds more than one stage, say so
      plainly: they are independent and can be launched **concurrently, one
      per fresh session**. If it is empty, say which it is — every stage
      `done`/`skipped` (ready for closeout) or stalled on `blocked` rows and
      unmet dependencies. For closeout, give the command and the launch hint
      `/plan-close` defines (`commands/plan-close.md`, *Launch hint*) — closeout
      has no row in the stage index. Then stop.

### A stage in another repository

Only for a stage whose `repo` cell names a row of `## Repositories` —
repository X below, its clone `../<name>` beside this (home) clone. The steps
above apply except where this section changes them. `multi_repo.py` is the
`staged-rollout` skill's `scripts/multi_repo.py`; every call runs from the
home clone with `--home . --slug <slug> --stage <id>`, prints JSON, and on a
problem exits 1 with a `multi-repo: STOP · <reason>` line. A STOP is a stop:
report the line as it stands. Unattended, record it as a block (below).

- **What lives where.** The plan, the ledger and every `.plan/` write stay in
  the home clone on `plan-<slug>`. The stage's code lives in X: its branch
  `plan-<slug>-s<N>` (`-redo-<K>` for a redo) is cut from X's
  `origin/plan-<slug>`, its worktree is `../<name>-<slug>-s<N>` made from
  `../<name>`, and its PR targets X's `plan-<slug>`. Only bootstrap creates
  X's `plan-<slug>` or adds a `## Repositories` row; a stage never does
  either. The `## Stage locations` section of `LEDGER.md` records, for each
  such stage, its repository, branch and PR (`—` while in flight); only
  `multi_repo.py` writes it.
- **The session stays in the home clone.** It works in X's worktree by
  absolute path (`git -C <worktree> …`) and makes its ledger writes in the
  home clone. Preflight step 0.4's rule that a resumed stage runs inside its
  worktree does not apply to this stage.
- **Every ledger write is a direct commit on the home `plan-<slug>`**,
  pushed at once with the `done` write's race handling (finish step 5): the
  start record, the PR link, the Acceptance evidence, `Actuals:` and
  `Artifacts check:` lines, the row update, any frozen-decision amendment,
  `done`, and blocks. The stage branch in X carries only X's code; nothing in
  X's history touches `.plan/`.
- **Preflight step 0.5 (reconcile).** For each stage in another repository,
  `multi_repo.py pr-state` gives its location and, when a PR is recorded, the
  PR's `state` and `merged` after checking it is X's PR from the stage branch
  into X's `plan-<slug>`. Read the buckets from that: a `doing` row whose PR
  is `merged` heals to `done`; a `done` row whose PR is not merged is drift;
  this session's own `todo` stage with a branch already (a record, or
  `pr-state` naming a branch) is the crashed-attempt case; another stage's
  branch with no merged PR is a live sibling. A STOP — no clone, a mismatched
  `origin`, a PR on another base, or a PR lookup that failed — is drift: it
  is never read as merged or not merged. Reconcile X's worktrees from
  `git -C ../<name> worktree list --porcelain`, only branches matching
  `plan-<slug>-s*`, by the same rule.
- **Step 1 (read scope).** The stage file's `## Artifacts` paths are paths in
  X. *Decisions in force* reads X's `DECISIONS.md` (at X's root, and in an
  artifact's parent folders in X) when it exists. Home's decisions document
  covers only home paths.
- **Step 3 (dependency gate).** A `depends` stage in another repository is
  merged when `multi_repo.py pr-state --stage <its id>` reports
  `merged: true`; no recorded PR, or a STOP, fails the gate. A home
  dependency is checked as written. Because the stage branch is cut from X's
  freshly fetched `origin/plan-<slug>`, a dependency merged there is in it.
- **Step 4 (branch and worktree).** Run `multi_repo.py start` (`--redo <K>`
  for a redo) — never `git worktree add` by hand or the harness's own
  mechanism, so the record and the worktree cannot disagree. It checks the
  clone is there, is a git repository and has an `origin` matching the row's
  `url`; fetches X; stops when X's local `plan-<slug>` has diverged from
  `origin/plan-<slug>`; cuts the branch (or resumes the one the stage
  already has, local or on origin, with its worktree); and writes the stage's
  `## Stage locations` row. Its JSON names `worktree`, `branch` and `base`.
  Commit `.plan/LEDGER.md` on the home `plan-<slug>`
  (`chore(plan): S<N> starts in <name>`) and push.
- **Finish steps 1–3.** Run the Acceptance checks in X's worktree. When S0's
  *Starting state* has a block for X, compare against that block. Run the
  Artifacts check from X's worktree with the home stage file:
  `python3 <skill>/scripts/artifacts_check.py --stage-file <home
  clone>/.plan/<stage file> --base origin/plan-<slug>`, where `<skill>` is
  the `staged-rollout` skill's folder; the base is X's. Write the evidence,
  the row update and any frozen-decision amendment in the home clone, and
  commit them there; step 3's search for an old value runs there too.
- **Finish step 4.** Commit and push X's code from X's worktree. Open the PR
  into X's `plan-<slug>` with the adapter's `--repo <owner/name>` taken from
  the row's `url`. Then run `multi_repo.py record-pr --pr <url>`, and commit
  and push the ledger at home. The merge offer, `merge: auto` and the sibling
  re-sync check all run in X, against X's `origin/plan-<slug>`; when
  `PSR_DRIVER_MERGES` is set, the driver merges X's PR too, and only the one
  the ledger records. A stage with
  nothing to commit in X has no PR to open. It stops: attended, ask whether
  its `repo` cell is right; unattended, record a block.
- **Finish step 5.** The fast-forward, the estimates check and the `done`
  write happen in the home clone, as written. Teardown runs on X:
  `git -C ../<name> worktree remove ../<name>-<slug>-s<N>`, then
  `git -C ../<name> branch -D plan-<slug>-s<N>`, under the same
  leave-anything-unsure rule. The `## Stage locations` row stays.
- **Recording a block.** Use the before-the-stage-branch-exists case even
  when X's stage branch exists. The row and runbook go directly on the home
  `plan-<slug>`, because no stage branch ever edits the home ledger.
  `.plan/BLOCKED.md` is not needed for such a stage. A stage PR already open
  in X stays open and unmerged.
- **Starting state.** In a plan that changes existing code, S0's *Starting
  state* holds one block per repository a stage changes, home first. Each
  block has its own `Commit:` line, from that repository's
  `origin/plan-<slug>`, and is run in that repository's clone.

### Recording a block (wherever it happens)

A `blocked` record is only worth writing if the next reader — a person, or an
unattended runner — can find it **without waiting for a merge**. Where the
session commits it depends on one thing and nothing else: whether this stage's
branch exists yet.

- **Before the stage branch exists** — preflight, the weight check (step 2),
  the `gate: human` backstop, the dependency gate (step 3). This session is in
  the clone, on the plan branch, and no stage branch can be holding unmerged
  edits to this stage's row. Set the row `blocked` in `LEDGER.md`, write the
  runbook in its notes block, and commit that **directly on the plan branch,
  then push** — the same write as the `done` edit of finish step 5, with the
  same race handling: edit after the fast-forward, touch only your own row,
  replay on a rejected push, never force-push.
- **After the stage branch exists** — any block from step 4 onwards, including
  a mid-stage question the frozen decisions don't settle. The row and its notes
  may already carry this stage's own committed evidence on the stage branch, so
  the plan branch must not be edited into conflict with it. Two writes, in this
  order:
  1. **In the worktree, on the stage branch:** set the row `blocked`, write the
     full runbook in the stage's notes block, commit, push, and **open the
     stage PR** into `plan-<slug>` (compulsory at finish step 4 in every case)
     so the runbook is reviewable there. Never merge it — a blocked stage is
     not a finished one, and `merge: auto` does not reach it.
  2. **In the clone, on the plan branch:** append a `### S<N>` section to
     `.plan/BLOCKED.md` — **never** the ledger row — carrying one line on what
     is being waited for, the stage branch name, and the stage PR's URL. Commit
     and push it. Point at the PR for the detail rather than restating the
     runbook: a copy is what drifts.

  Leave the plan branch's ledger row reading `doing`. It becomes `blocked`
  there only once the stage PR is merged, and that is a person's call.

**The discovered case — `needs-local`.** `gate: local` (Stage index &
dependencies, above) covers a local-resource need known at authoring time. A
stage can also discover this *mid-run*, with nothing declared up front — a
credential that turns out to live only on this machine, a host only reachable
from a LAN this session isn't on, a locally-installed toolchain the session
doesn't have. Record it exactly like any other block above — same two cases
by whether the stage branch exists yet, same commit points — but write the
one-line reason as the literal token `needs-local`: in the row's `Result`
cell for the before-the-branch case, or as the first line of the
`.plan/BLOCKED.md` section's body for the after-the-branch case. That literal
token is what lets an unattended runner's report say "re-run this stage
locally" instead of a bare failure the next reader has to diagnose from
scratch. The full runbook — what exactly is missing and how to get it — still
goes in the notes block or the stage PR, same as any other block; `needs-local`
is a machine-readable tag, not a substitute for it.

**Not every unattended stop is a block.** A stage that did its work and stopped
only because `merge: manual` withheld the merge — or because a required check
was red — is not `blocked`: it leaves the row `doing` with its PR open, exactly
as finish step 4 says, and writes nothing here. This record is for a question
or a gate the stage cannot get past at all.

**Why the sibling file and not the row.** `.plan/BLOCKED.md` is the one file no
stage branch ever edits, so a write to it on the plan branch cannot contend
with the stage branch's own ledger edits. Writing the block into `LEDGER.md` on
the plan branch instead would diverge from the stage branch's unmerged commit
and leave that stage's own PR unmergeable — the runbook would be naming a merge
its own write had just made impossible.

**Both readers see it.** Preflight step 0.5 reads `.plan/BLOCKED.md` alongside
the ledger, and an unattended runner treats any stage id with a `### S<N>`
section there as `blocked` and never retries it, whatever the `LEDGER.md` row
still reads. Nothing clears a section automatically: delete that stage's
section by hand once the stage is resolved — its PR merged, or its row `done`.

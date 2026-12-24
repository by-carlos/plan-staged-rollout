# How a staged rollout works

[Home](../README.md) · [Install](install.md) · **How it works** · [Brainstorming](superpowers-brainstorming.md) · [One or many sessions](single-vs-multi-session.md) · [Cloud runs](ON-THE-RUN.md) · [Tickets](tickets.md) · [Ticket template](ticket-templates.md) · [FAQ](faq.md) · [Reference](reference.md) · [Why](why.md)

**In short:** plan once, run each stage in its own fresh session, review,
close. Every stage ends with a merged PR into the plan branch and proof in
the ledger; `plan-close` proposes the one PR into `main`, and you merge it.

[![How a plan runs: four phases — brainstorm, plan, build, close — showing what you say, what the plugin does, and what lands in your repo at each one, with the rework loop that turns a finding into a new stage, a new plan, or a ticket.](diagrams/how-it-works.svg)](diagrams/how-it-works.svg)

The same four steps again below, with the two things the picture leaves out:
what happens when a stage needs a person (it becomes a runbook for you), and
the cap of three review fixes per plan.

```mermaid
flowchart TD
    idea([Project idea]) --> plan["<b>1. Plan</b> — plan-stages<br/>design questions, split into stages,<br/>commit and push .plan/"]
    plan --> next{"Which stages<br/>can run now?"}
    next -->|"one or more"| run["<b>2. Run a stage</b> — stage-run N<br/>fresh session, own branch"]
    run -->|"check passed:<br/>PR merged, ledger says done"| next
    run -->|"needs a person"| blocked["blocked:<br/>a runbook of exact steps for you"]
    blocked -->|"you do the steps,<br/>then run it again"| run
    next -->|"only the review<br/>stage is left"| review["<b>3. Review</b> — the last stage<br/>reads the whole ledger"]
    review -->|"a fix it found<br/>(at most 3 per plan)"| next
    review --> close["<b>4. Close</b> — plan-close<br/>final PR to main"]
    close --> you([You merge it])
```

| Step | Command | How often | What happens |
|---|---|---|---|
| 1. Plan | `plan-stages <idea>` | once | Settles the design, splits the work into stages, commits and pushes `.plan/`. Runs no stage. |
| 2. Run stages | `stage-run <N>` | once per stage, each in a new session | Does one stage, runs its acceptance check, records the output, opens its PR. |
| | `plan-run-local` | once, and again after each stop | Instead of `stage-run`: runs every remaining stage as a fresh session on this machine, from this one session. See [Running every stage on this machine](#running-every-stage-on-this-machine). |
| | `plan-run-cloud` | once, and again after each stop | The same in the cloud. The plan needs `merge: auto`. See [Running a plan in the cloud](ON-THE-RUN.md). |
| 3. Review | `stage-run f` (f for final: stage `SF`) | once, last | Reads every note in the ledger and turns each loose end into a stage or a decision. |
| 4. Close | `plan-close` | once | Writes the final PR from the plan, cleans up and proposes the PR into `main`. |

Commands are shown by their short names; type them as
`/plan-staged-rollout:<name>`.

**On this page:** [What's in `.plan/`](#whats-in-plan) ·
[1. Plan](#1-plan--plan-stages-project-idea) ·
[2. Run a stage](#2-run-a-stage--stage-run-n) ·
[Starting the next stage](#starting-the-next-stage) ·
[3. Review](#3-review--the-last-stage) ·
[4. Close](#4-close--plan-close) ·
[Branches and worktrees](#branches-and-worktrees) ·
[Running stages in parallel](#running-stages-in-parallel)

## What's in `.plan/`

```
<repo>/.plan/
  README.md          # entry point + how to run a stage
  PLAN.md            # architecture, frozen decisions (below), stage index,
                     #   operating protocol  ← single source of truth
  BRIEF.md           # one-page brief, generated from PLAN.md
  LEDGER.md          # status table + per-stage as-built notes
  stage-N-<slug>.md  # one thin, self-contained stage each
```

**Frozen decisions** are the design choices settled during planning. They
live only in `PLAN.md`, and every stage reads them instead of re-deciding.
The full file list, including `RUNNER.md` and `BLOCKED.md`, is in the
[Reference](reference.md#plan-files).

The operating protocol lives *inside the scaffolded `PLAN.md`*, so a `.plan/`
folder is fully portable: anyone can run a stage with the one-line prompt
"Follow the instructions in `.plan/stage-N-<slug>.md`", even without this
plugin installed. The commands make it easier; they are not a dependency.

To see a filled-in plan first, [`examples/`](../examples/) holds a complete
`.plan/` for a small project captured mid-rollout: a `done` stage with real
acceptance output in the ledger, a `doing` stage with ticked checkboxes and a
handoff note, and a tour of what to notice.

## 1. Plan — `plan-stages <project idea>`

Runs once. It first checks the session's weight, then captures what you need
before it decides how to build it. The outcome lands directly in `PLAN.md`,
not in a separate spec that would become a second source of truth.

**Small work skips most of this.** A plan is for work of about 10 or more
sessions with a solution design and something only a plan gives (parallel
waves, risky writes, a review worth its cost). `plan-stages` first asks what
can be dropped or deferred, then whether linked issues (a parent with
children, or a chain) cover the work. Work that fits one issue is small: its acceptance criteria are the
spec, and it gets no brief and no plan review. `plan-stages` says so and
offers to stop; [`work-issue`](tickets.md) or a single session fits better.
For a few dependent sessions,
[`handoff`](tickets.md#pass-work-to-a-fresh-session--handoff) carries each one
into the next.
An idea too vague to say what finished looks like, whose finish line names
nothing anyone could observe, or whose outcome has no edge ("exhaustive",
"etc." with no list of what is in) becomes a **discovery plan** by default:
its outcome is a decision, and its out of scope says the build is the next
plan. Building anyway is your call; it takes one sentence of why, kept with
the plan's decisions. A prototype
built on the way to that decision is **evidence for it, not the start of the
build** — a discovery plan that starts building is exactly what the scope
referee stops.
How deep a plan goes after that depends on what it touches, not on how many
stages it has.

In order, it:

- **checks the session's weight first** (weight = model plus effort level).
  Planning is the session that matters most, so it requires at least an
  Opus-class model (read from the session) and recommends medium or higher
  effort (read from `CLAUDE_EFFORT`). It offers to stop so you can relaunch
  with the right settings;
- **captures requirements and plays them back.** It draws out the outcome you
  want, your day to day (which device, what happens while you are away), the
  constraints ranked, what is out of scope, and the done checks. It reads them
  back in plain language and waits for your confirmation or correction before
  any decision is made. They become `PLAN.md`'s `## Requirements` section. It
  also looks for a decision record the repo already keeps (an ADR folder or a
  current-decisions document), so the plan adopts it instead of starting a
  second list;
- **triages the decisions and asks once.** Each decision the build needs is
  **Decided** (reversible and low impact, settled with its reason),
  **Needs you** (taste, cost, security, anything irreversible or external) or
  **Default for now** (a working default that no later stage uses, with when
  to revisit; one that a later stage builds on is asked now or settled in the
  first stage). Every
  **Needs you** decision, with the options weighed and a recommendation, goes
  to you in one batch, along with the list of plan-review lenses. Before you
  see them, a small subagent that knows nothing else reads the questions, and
  any it cannot follow is rewritten. You can
  promote any other item to a question in the same reply. An unanswered one
  stays pending and blocks only the stages that need it;
- **proposes a programme when the work has several milestones.** When the
  requirements hold two or more outcomes that could each merge into `main` on
  their own, it asks whether to make one plan per outcome. Say yes and it
  scaffolds the first plan only and writes `PROGRAMME.md` at the repo root:
  the plans in running order, one line each, pointing at its plan branch.
  Each `plan-close` removes its own line and offers to plan the next one;
- **splits the work** into the smallest sensible stages with explicit
  `depends`, putting the keystone (the piece everything needs) first as S0.
  Stages are numbered in the order they run, with plain numbers (`S3`, never
  `S12b`). A stage is too big when a run of it would need more than 4 of your
  messages or more than an hour of active time; aim for about 0.4 hours. A
  wait measured in days (a soak period, a vendor's reply) is never a stage:
  it is recorded as a dated follow-up in the plan's parked work, and closeout
  files it as an issue after your yes. A stage that deploys or changes a running system is marked
  `gate: live`: no driver fires it, and only one runs at a time. It comes
  last, just before the review stage, and every stage before it names the fake
  or test copy it works against, or says why there is none;
- **adds the review stage**, `SF`, as the last stage (see
  [Review](#3-review--the-last-stage));
- **prints the waves and the critical path** worked out from `depends`. A
  wave is a set of stages that can run side by side; the critical path is the
  longest chain of stages that depend on each other. You see before you start
  how much can run in parallel, and whether the plan was accidentally split
  into one long chain;
- **records the git and worktree model** (a branch per stage, and locally a
  worktree per stage, [below](#branches-and-worktrees)). It is fixed, not a
  choice you are asked to make;
- **generates the brief** (see [The brief](#the-brief));
- **reviews the plan before anything is committed** (see
  [Plan review](#plan-review));
- **collects what the plan needs from you, in one list.** Once the stages are
  final it gathers every decision, program to install, login and approval for
  a live system into `PLAN.md` › *What this plan needs from you*, shows it in
  one message and asks only for what is still open. Installs you approve and
  logins are done right then. Anything left open blocks only the stages it
  names. Agreeing to a live change here does not make it: that stage still
  asks for your yes when it runs;
- **commits `.plan/` (after your OK) and pushes the plan branch.** **No
  stage runs during planning.** It ends by saying so and telling you exactly what to run next:
  the first stage's command and its recommended model and effort. In the
  desktop app it also offers one card per stage that can start now; the
  printed command stays for every other surface.

### The brief

`.plan/BRIEF.md` is a one-page summary of the plan for you to check it
against: the outcome, a diagram of your day to day, the constraints and what
is out of scope, a table of the decisions with their triage group, the done
checks and a map of the stages. It is **generated from `PLAN.md`**, never a
second copy. Each section names the `PLAN.md` section it came from, and line 1
is a stamp, `Generated from PLAN.md @ <hash> — do not edit`.

- **The file is the brief.** Where the Artifact tool exists, the same content
  is also published as an artifact for easier reading; in the cloud, a
  terminal or on a phone the file alone is the brief.
- **Give feedback in chat, or as comments on the artifact.** The session edits
  `PLAN.md` and regenerates the brief. A hand edit to `BRIEF.md` is
  overwritten at the next regeneration, by design.
- **A stage notices a stale brief.** Its preflight compares the stamp with the
  current `PLAN.md` and regenerates the file on a mismatch. This is a backstop
  for a `PLAN.md` edit made by hand; it rebuilds the file, not a published
  artifact.

### Plan review

Before the scaffold is committed, subagents read it and look for problems,
one subagent per lens:

| Lens | On when |
|---|---|
| **Simplicity** | Always |
| **Architect** | The plan touches two or more components, or changes an interface |
| **Security / red team** | It touches authentication, input handling, secrets, the network or dependencies |
| **Operator** | The *product* runs unattended or pages someone (not just the plan's own stages) |

The brief lists each lens with the reason it is on, and you can add or drop
lenses when you answer the batch. At most four run. The session reads one
merged digest of at most about 40 lines, never the lens files, and a finding
is dropped unless it names a plan location, a concrete consequence (what
breaks, leaks, costs or is wasted) and a proposed change. A Security finding
must also name who could exploit the gap and how; checklist hygiene with no
such path is dropped. A lens that finds the plan genuinely broken can say so
in one blunt **Unsound:** line, which heads the digest and always comes to
you. A quiet review is a normal result for a sound plan. Every finding ends
as one of three things: **change the plan**, **file a follow-up**, or
**accept with a reason**. Findings that would change a **Needs you** decision
come to you in one ask, together with the brief. The record lands in
`PLAN.md` under `## Plan review`, and nothing is committed until the review is
done, so it happens before stage 1 by construction.

## 2. Run a stage — `stage-run <N>`

Run each stage in a **new session**. The session follows the operating
protocol in `PLAN.md`:

```mermaid
flowchart TD
    start(["stage-run N, in a new session"]) --> w["Checks model and effort"]
    w -->|mismatch| sw["Offers to switch in place,<br/>or stops: switch, then type go"]
    w --> d["Checks its dependencies<br/>are done and merged"]
    d -->|not yet| st["Stops: names the blocker"]
    d --> work["Works in its own worktree,<br/>runs the acceptance check,<br/>records the output"]
    work --> pr["Opens the PR into the plan branch"]
    pr --> m["Merges it: on your yes,<br/>or by itself under merge: auto"]
    pr -->|not merged yet| wait["PR stays open; the next run<br/>records done once it merges"]
    m --> done["Marks the stage done,<br/>removes its worktree"]
    done --> next(["Names the stages that can run now"])
    wait --> next
```

What the picture leaves out:

- **Preflight comes first.** Before anything else the session checks the git
  state (branches, worktrees, open PRs, `.plan/BLOCKED.md`) and stops on
  anything it can't explain, such as a crashed earlier attempt at this stage.
- **The weight check is strict.** On a mismatch there is no "continue
  anyway". A heavier model alone is not a mismatch, and an unset
  `CLAUDE_EFFORT` is reported, not treated as one. In the desktop app it
  offers to switch the session for you (one question, then the app asks you
  to confirm); elsewhere you switch and type **go**. Why it can't do more:
  [Reference](reference.md#why-model-and-effort-are-hints-not-automation).
- **A linked issue is printed first.** If the stage file has an `Issue:`
  line, the session names that issue before anything else.
- **The linked ticket's status follows the stage.** When your ticket
  template sets `[work].status` (the `on_start` and `on_pr` statuses
  `work-issue` uses), the session moves the ticket to `on_start` when the
  stage starts fresh and to `on_pr` when the stage PR opens, with a short
  comment naming the stage and the plan. It never moves a ticket to a done
  status, and a write that fails is one line in the session, never a stop.
  Unattended runs make these writes too, and skip and report any that would
  need a question. In a run to the end only the status at the start is written
  at once; the rest waits for your final yes. No `Issue:` line, or no `[work].status`: nothing happens.
  A cloud session never touches the ticket.
- **The brief stamp is checked.** If `.plan/BRIEF.md` exists and its stamp no
  longer matches `PLAN.md`, the session regenerates it and commits that on the
  plan branch before going on. No brief, or a matching stamp: nothing happens.
- **Decisions in force are shown.** If the repo keeps a decisions document
  (`DECISIONS.md`, or the one the plan adopted), the session lists the entries
  whose paths overlap the files its stage will touch, and treats them as
  settled. This is how a decision kept from an earlier plan reaches a stage
  that would otherwise not know it exists, including in a cloud session that
  has only the repo and `RUNNER.md`. No such file: the stage runs as it
  always has.
- **It reads only what's needed:** `PLAN.md`, its stage file, the ledger
  table and the notes of the stages it depends on. It never scans the repo.
- **`mode`:** `direct` means a one-line plan, then implement. `brainstorm`
  means a design pass scoped to this stage first, treating frozen decisions
  as settled.
- **`exec`:** `inline` means implement in this session. `subagent(<model>)`
  means this session coordinates and hands the implementation to a subagent,
  so the churn stays out of its context.
- **It stays in scope.** Work spotted for another stage is noted in the
  ledger and left alone; it may become a new stage. Adding one goes through
  the **scope referee**: a fresh subagent that checks the new stage against
  the plan's Outcome and stops only when the plan is turning into a different
  plan, such as a review that starts implementing or a proof of concept that
  becomes the build. See [How do I add a stage?](faq.md#how-do-i-add-a-stage).
- **At the end** it updates the ledger row and notes on its stage branch,
  changes a frozen decision in `PLAN.md` (and nowhere else) if one changed,
  and opens the stage PR. It **offers** the merge and merges only on your
  yes, or by itself under `merge: auto` once checks are green. After the
  merge it marks the stage `done` on the plan branch and removes its
  worktree. When it names the stages that can run now, it gives each one's
  exact command, its recommended model and effort, and whether they can run
  at the same time. Then it stops.

All flags are in the [Reference](reference.md#stage-flags).

### Stopping halfway

Stage steps are checkboxes. If a session has to stop mid-stage (context
getting long, or you interrupt it), it leaves the stage `doing` on its stage
branch, ticks the completed boxes and writes a handoff note. A blocked stage
records `blocked` instead ([below](#where-a-blocked-record-lands)).

**To pick it up again**, run `stage-run <N>` (or ask to "run stage \<N> of the
plan"). Its preflight check finds the stage branch and worktree it didn't
create, tells you what it found, and asks: **resume** (it carries on in that
worktree from the unticked boxes and the handoff note) or **discard** that
attempt. A crashed session looks the same and gets the same question. It
never runs over an earlier attempt on its own.

**Statuses:** `todo → doing → done`, plus `blocked` (waiting on a person or
an outside gate: the stage becomes a **runbook**, exact steps for you to
follow) and `skipped` (decided against, with a one-line reason). A stage left
half done is a normal, resumable state, not a failure. All statuses:
[Reference](reference.md#statuses).

### Where a `blocked` record lands

The plan's own `PLAN.md` states the rule (*Operating protocol → Recording a
block*). It depends on whether the stage's branch exists yet:

| The block happens | The record goes |
|---|---|
| **Before the stage branch exists**, in a run nobody is watching (`--unattended` or a cloud stage): a weight-check mismatch, a redo request (re-running a stage that already merged), or a `gate: human`/`gate: local`/`gate: live` refusal | Straight onto the plan branch: the ledger row reads `blocked` and the runbook is in the stage's notes. (Attended, these just stop and tell you; nothing is written.) |
| **Mid-stage** | The full runbook goes on the stage branch, in the stage PR (never merged while blocked). A `### S<N>` section in `.plan/BLOCKED.md` on the plan branch points at that PR, so the block is visible without waiting for a merge. |

**Clearing a mid-stage block:** nothing removes a `.plan/BLOCKED.md` section
automatically. Delete it by hand once the stage is resolved; until you do,
both runners treat the stage as `blocked` and never fire it, and
`plan-close` refuses to run.

## Starting the next stage

You don't have to remember where you were. Two things hand you the next
stage.

### Session-start nudge

The real friction of a multi-day rollout isn't typing a long command. It's
that a fresh session doesn't know a rollout exists. A `SessionStart` hook
closes that gap. When the repo has a `.plan/` folder, every new session
starts already knowing every stage that can run: any `doing` stage to
resume, plus every `todo` stage whose `depends` are all `done` or `skipped`.
It shows each one's recommended model and effort and its exact command.
When more than one stage can run it says so. Resuming becomes "open a
session and say yes".

It is deliberately narrow:

- **Silent elsewhere.** No `.plan/` at the repo root and no plan branch → the
  hook prints nothing.
- **It reads the plan branch.** With exactly one `plan-*` branch (local or
  `origin/plan-*`), the hook reads the ledger and stage index from that
  branch, so a stale `.plan/` copy on `main` is never announced. With none it
  reads the working-tree folder; with several it names them and announces no
  stage.
- **It offers, never runs.** Running still goes through the weight check, the
  dependency check and your go-ahead.
- **Fails silent.** A malformed ledger, missing bash or an ambiguous parse
  means no output and exit 0. A session-start hook must never degrade a
  session.
- **Needs `bash`.** The hook runs through a cmd/bash wrapper on Linux, macOS
  and Windows (via Git Bash). Without bash there is no nudge; run
  `stage-run <N>` yourself.

### From a chip in the desktop app

In the **Claude desktop app**, a finished stage also offers each next stage
as a **suggestion chip**, so you click instead of pasting the command into a
new session. Click the chip (top right of the window) and choose **Start
locally**:

| Launch mode | Use it? |
|---|---|
| **Start locally** | **Yes.** Runs in your clone, which the stage leaves on the plan branch while it works in its own worktree. |
| Start with worktree | Works, but the app's worktree is based on the default branch, so the stage ignores it and makes its own; the app's one is left behind unused. |
| Send to cloud | Works for a plan with `.plan/RUNNER.md`, but **may use additional credits**, and refuses a `gate: local` stage. For cloud runs, use [`plan-run-cloud`](ON-THE-RUN.md). |
| Fix in this session | **No.** It lands in the finished stage's session instead of a fresh one; the stage refuses to start there. |

- **The chip usually starts on the finishing session's model and effort**,
  not the stage's. A `spawn_task` chip can't set them, and a `start_session`
  card can only set them *at or below* the finishing session's. If the next
  stage needs something else, it stops before any work and offers to switch
  the session for you; without that offer, switch in the model menu and type
  **go**.
- **Two chip tools exist, and a session may have only one.** Some desktop
  sessions offer `spawn_task`, others `start_session`; the stage uses
  whichever is there. A `start_session` card starts with a click, or by
  telling Claude "start it".
- **No chip on a phone, in a terminal or in VS Code.** Paste the printed
  command into a fresh session instead. The printed command is always there;
  the chip is an addition, never a replacement.

### A button in VS Code

In the **VS Code extension**, the end of planning and of each stage in a
`run: to-end` plan also puts a **Run to the end** button above the prompt box,
with **Dismiss** beside it. Stages get no button of their own.

- **It runs `plan-run-local` in the conversation you press it in.** That
  conversation becomes the orchestrator: it keeps its model and effort, and
  carries what it has already read. To start fresh, open a new conversation and
  paste the printed command.
- **The command keeps its own gate.** It shows its notice and waits for your
  yes before any stage starts.
- **It needs the extension at 2.1.299 or later** (2.1.304 on Amazon Bedrock and
  other setups that don't fetch feature flags) and mods not turned off. Without
  that, only the printed command appears.

### Running every stage on this machine

`plan-run-local` runs the rest of the plan for you, each stage as its own
fresh session on your machine, and stages that don't depend on each other
side by side, so stages keep everything this
machine has: local tools, files, networks and logins. The session you run it
from becomes the **orchestrator**. It starts a small driver script in the
background and then waits; it does not run any stage itself, and it never
reads a stage's output, so it stays cheap all plan long (the command's launch
hint names the model and effort to start it on).

[![How plan-run-local runs a plan: this session starts a background driver, which runs each runnable stage as a fresh local session at its own model and effort, reads the ledger after each, wakes the session to pass on each progress ping, and again when a person is needed.](diagrams/plan-run-local.svg)](diagrams/plan-run-local.svg)

- **What it runs:** stages whose `gate` is `auto`, absent or `local`, each at
  the model and effort its stage index row books. `human`, `live` and unknown
  gates are skipped and named for you.
- **Side by side, ramping up.** It starts two runnable stages at once, a
  minute apart, and adds more only once the stages it has run show how much
  of the 5-hour and weekly usage limits one stage of each model takes and
  there is room for another. When usage runs short it starts nothing new,
  tells running stages to wrap themselves up (commit, push, hand off), and
  waits for the limit to reset, then runs those stages again from where they
  stopped. A reset further off than `CLAUDE_STAGE_MAX_WAIT_HOURS` stops the
  run for you instead. A weekly share of 85% or more is passed on as a
  warning. Details in the [reference](reference.md).
- **When it stops:** only when a person is needed: a stage blocked, stopped
  or died; only gated stages are left; or the plan is done. Stages already
  running finish first, and every stage that needs you is named. You hear
  about it at the desk or, with Remote Control on, on your phone.
- **A merge your permission rules ask about.** A stage session runs with
  nobody to answer, so a rule that asks before `gh pr merge` denies its
  `merge: auto` merge. The orchestrator then offers you that merge in its own
  session, where your rule asks you as usual, and carries on.
- **Progress pings.** A short notification as each stage starts, as it
  finishes with its outcome, and when the run starts waiting for a usage
  reset; on your phone when Remote Control is on.
- **Ask how it is going at any time.** The orchestrator answers from the
  driver's status file.
- **What you need:** Claude Code 2.1.268 or later, Python 3, and the
  `claude` command logged in for the sessions it starts. A session does not
  pass its login to the commands it runs, so the driver checks first. If
  your organisation has turned off auto mode, stage sessions would start in
  Manual with nobody to approve anything; the driver stops each one before
  any work and says so.

Settings, statuses and where the logs live:
[Reference, the local runner](reference.md#the-local-runner).

## 3. Review — the last stage

Planning always adds `SF: plan review` (run it with `stage-run f`, or ask to
"run the review stage"). It is always the **last** stage: nothing is ever
numbered after it, and it adds no stages of its own beyond a capped fix (below). It is the one stage
allowed to read the *entire* ledger: every note, gotcha, shortcut and known gap
from every stage. **It lists; it never implements product code, and it files
no issue.** Its first job is the loose ends: each becomes exactly one of two
things:

```mermaid
flowchart LR
    finding([A loose end<br/>in the ledger]) --> parked["<b>Parked</b><br/>an entry in PARKED.md,<br/>a dated follow-up for a long wait"]
    finding --> wontfix["<b>Accepted, won't fix</b><br/>with a one-line reason"]
```

- **Parked**, for work that belongs in its own ticket or a later plan of the
  programme. It joins what earlier stages parked in `.plan/PARKED.md`; no
  stage files an issue. A wait measured in days is a **dated follow-up**: its
  entry states the date, the exact check, the pass condition (with the reason
  for its threshold) and what to do if it fails. Nothing is scheduled.
- **Accepted, won't fix**, with a one-line reason, so the gap is a decision
  instead of a surprise.

On a clean pass, SF then reads the whole parked list and **proposes the issue
set**: which entries each issue absorbs, why that work piled up, how the
issues link (a parent with its children, or related), and which clusters are a
plan's worth of work, filed as a tracking issue for a later plan. Findings are
not issues: a hundred entries may become two issues or two hundred. Closeout
shows you that set once and files it in one batch after your yes; unattended,
nothing is filed and the final PR shows the set as proposed. After a run to the
end, the final `Merge?` question lists the new issues in full, and answering
`merge and post as listed` files them.

**One exception: a fix.** Never a feature. When SF finds a requirement, a Done
check or a regression that fails, it can add a `Fix: …` stage before itself,
but only with you present and saying yes. At most three per plan; a fourth
stops the plan in every mode. An unattended SF that finds a fix stops and asks
instead of adding one. The review then runs again from the top, and only a
clean pass writes the decision triage and the README update.

Its acceptance check: every loose end in the notes is either parked, a fix or
explicitly closed.

### Which decisions outlive the plan

`.plan/` is usually deleted at close, and the frozen decisions go with it. The
review stage decides which of them should survive. It gives each frozen
decision one outcome:

- **Drop**: it only mattered while the plan ran, or the code already makes it
  plain. Git keeps the history.
- **An entry in `DECISIONS.md`**: the default for anything kept, one short
  entry (the rule, why, when to revisit, source) under an area heading that
  lists the paths it covers.
- **An ADR**: only for a big decision that is hard to reverse, had real
  alternatives and has nowhere else to keep its reasoning.

A decision is kept if someone could undo it without knowing it was decided, if
it took real alternatives to settle, or if the code does not make it obvious.
If the repo already has an ADR folder or a current-decisions document, the
review stage writes into that, in its format, and never starts a second list.
`DECISIONS.md` is created, to the
[portable format](../skills/staged-rollout/references/decisions-format.md),
only when the repo has none.

Attended, you approve the whole list in one batch. Unattended, the stage
applies its own proposals and `plan-close` lists them in the final PR, so
merging that PR is the approval. The stage records the list under
`#### Kept decisions` in its ledger notes.

It then updates the README (or the module's own doc), adds one line to
`CLAUDE.md` or `AGENTS.md` so agents read `DECISIONS.md` before changing a
covered path (the one change to those files that a plan running to the end
merges without you), and runs a **cold-reader check**: a subagent that sees only the repo, never
`.plan/`, tries to answer how to test it, where something lives and why it
was built that way. Every miss is fixed and asked again.

## 4. Close — `plan-close`

It refuses to run until every ledger row is `done` or `skipped` (including
the stages the review added), and `.plan/BLOCKED.md` holds no leftover
`### S<N>` section from a stage later resolved by hand. Nothing clears that
file automatically, so `plan-close` checks it instead of trusting the ledger
alone. Then it:

1. turns `PLAN.md` and the ledger into the final PR body, so the *why* and
   the as-built story survive on `main`. The body includes a **Kept
   decisions** section copied from the review stage's list; if that list was
   applied unattended, the section says that merging the PR approves it.
   Each GitHub issue the stages link to gets a `Closes` line, so merging the
   PR closes it. One the review stage found only partly delivered gets `Refs`
   instead, and so does every issue while the programme index still lists
   another plan. A Jira ticket always gets `Refs`, because only GitHub closes
   an issue from a pull request: you move it to done after the merge;
2. offers to remove the stage worktrees that are finished (branch merged,
   nothing unpushed), and stops on any that still holds work git cannot
   recover. It also lists the issues the stages link to, if any, without
   commenting on them or changing their status;
3. offers to delete `.plan/` as the last commit on the plan branch,
   recommending what the `plan-dir` flag says (`delete` by default), and
   commits only after your OK. Nothing is lost: the full plan history stays
   in git. Keep the folder (`plan-dir: keep`) for a project where the plan
   doubles as documentation: it is moved to `docs/plans/<slug>/`, where no later
   plan picks it up;
4. proposes the PR from `plan-<slug>` to `main`. You review and merge it;
5. prints **lessons**: three to six blunt one-liners, *For you, next time*
   and *For the plugin*, each backed by what the plan files show — stages
   added or skipped, blocks, fixes, stages that ran far over their
   estimate. They are also in the PR body, and the
   next `plan-stages` in the repository reads them back while it captures
   the new plan's requirements. Each plugin lesson is offered as an issue,
   filed only on your yes.

It runs unattended too: `plan-close --unattended` applies the plan flags
instead of asking. Neither runner fires it; you run it. **Merging that final
PR is always yours.**

## After it closes

Two months later someone asks for a change, and the plan is gone: `.plan/`
was deleted at close and the sessions that did the work ended long ago.
Nothing is lost, and nobody has to read the plan to work on the project
again. What a later change reads instead:

- **The code, and the docs next to it.** Before the plan closes, the review
  stage updates the README or the module's own doc, and a cold-reader
  subagent that sees only the repo — never `.plan/` — tries to answer how to
  test it, where things live and why they were built that way. Every miss it
  found was fixed.
- **`DECISIONS.md`.** The frozen decisions worth keeping, as short entries
  under area headings that list the paths they cover, plus a line in
  `CLAUDE.md` telling agents to read it before changing a covered path. See
  [Which decisions outlive the plan](#which-decisions-outlive-the-plan).
- **The commits on `main`.** One per stage, because the final PR is a normal
  merge rather than a squash — so `git log` and `git blame` lead from a line
  of code to the stage that wrote it and the PR that reviewed it.
- **The final PR body.** `PLAN.md` and the ledger turned into the *why* and
  the as-built story, carrying the kept decisions and the plan's lessons.

Then route the change by its size, exactly as you would without a plan: a fix
or a small piece of work is a ticket (`create-issue`, then `work-issue`);
something with parts that depend on each other is a new plan of its own. The
closed plan is not reopened and not edited — it is finished. See
[Should this be a ticket or a plan?](faq.md#should-this-be-a-ticket-or-a-plan).

## Branches and worktrees

Every plan uses the same fixed model: a plan branch off `main`, and one branch
per stage off the plan branch.

```mermaid
%%{init: {"gitGraph": {"rotateCommitLabel": false}}}%%
gitGraph
    commit id: "main"
    branch plan-uptime
    commit id: ".plan/"
    branch plan-uptime-s0
    commit id: "S0 work"
    checkout plan-uptime
    merge plan-uptime-s0 id: "S0"
    commit id: "S0 done"
    branch plan-uptime-s1
    commit id: "S1 work"
    checkout plan-uptime
    merge plan-uptime-s1 id: "S1"
    commit id: "S1 done"
    commit id: "rm .plan/ (if delete)"
    checkout main
    merge plan-uptime id: "final PR"
```

The picture shows which branch feeds which. Mermaid draws each squash as a
merge, but each stage PR is actually **squash-merged** into the plan branch
(one commit) and its branch deleted; a small `done` commit for the
ledger follows it. The final PR into `main` is a real **merge commit**, so
each stage lands on `main` as its own commit, while
`git log --first-parent main` still shows one merge per project.

Locally, that means your clone plus one sibling folder per running stage:

```
~/src/
  myrepo/        ← your clone, always on plan-<slug>, holds .plan/
  myrepo-s1/     ← worktree, branch plan-<slug>-s1
  myrepo-s3/     ← worktree, branch plan-<slug>-s3   (running at the same time)
```

**Set once per repo, before your first plan:**

| Setting | Value | Why |
|---|---|---|
| Allowed merge types | Both squash merging and merge commits | Stage PRs are squashed; the final PR is a merge commit. A repository that allows only squash merging still works: `/plan-stages` records `final-merge: squash`, and the stage history then stays in the merged stage PRs. Where the settings allow merge commits but a branch rule restricts the default branch to squash, it records `final-merge: squash-rule`: the final PR says so and shows `gh pr merge <PR> --merge --delete-branch --admin` as a command a person holding the rule's bypass can try. |
| **Default merge button** | **"Create a merge commit"** | No session performs the final merge, so nothing else stops a default "Squash and merge" from collapsing every stage into one commit on `main`. Easiest to hit from a phone, where the dropdown is never opened. |
| Squash message | "Pull request title and commit details" | |
| Merge-commit message | "Pull request title and description" | The final PR body lands in the merge commit on `main`. |

`plan-close` also writes the required merge type into the final PR body, but
that is a reminder, not a control.

The rules:

- **One branch and one PR per stage, no exceptions.** Each unit stays
  reviewable on its own, and "one small commit" can't quietly become twenty
  commits of fixes bleeding into shared history.
- **Branch names are flat** (`plan-<slug>-s3`, not `plan/<slug>/s3`) because
  git can't nest a branch under an existing branch name.
- **Branches are automatic; merges are not.** The agent creates and pushes
  the stage branches without asking (the plan branch after you OK the
  scaffold commit), and opens the stage PR as part of finishing a stage. It **offers** each merge and merges only on your OK,
  and it never pushes to `main`. A stage can't be marked `done` until its PR
  is merged.
- **The one exception is `merge: auto`** (see [Plan
  flags](reference.md#plan-flags)): your OK given in advance, for **stage PRs
  only**. The session squash-merges its own stage PR once checks are green.
  The PR into `main` stays yours whatever the plan flags.
- **The clone never leaves the plan branch.** *The clone holds the plan;
  worktrees hold the work.* Each stage branch is checked out only in its own
  sibling worktree (`../<repo>-s<N>`), created from the plan branch tip when
  the stage starts and removed after its PR merges. So `.plan/` is always
  readable in the clone.
- **Unfinished worktrees are kept.** A stage worktree with uncommitted or
  unpushed work is left alone and reported; every later stage flags it and
  `plan-close` stops on it. A worktree that is merely left over (branch
  merged, nothing unpushed) is offered for removal by `plan-close`.
- **A fresh worktree has only tracked files.** Untracked local setup a stage
  needs (`.env`, local config, caches, dependency folders) is copied in by the
  stage, which records what it copied in the ledger.
- **This is the only supported model for local runs**, recorded as frozen
  decisions during planning, not offered as a choice. A
  [cloud run](ON-THE-RUN.md#known-limits) keeps the branch per stage but uses
  no worktrees.

## Running stages in parallel

`depends` is a real dependency graph, so several stages can often run at the
same time. In this plan, S1, S2 and S3 form one wave: three sessions at once.

```mermaid
flowchart LR
    S0 --> S1 & S2 & S3
    S1 & S2 & S3 --> S4 --> SF
```

Everything that answers "what's next" reports the whole **runnable set**
(every `todo` stage whose dependencies are met), never just the first:

```
3 stages are runnable right now — none depends on another, so they can be
run concurrently, one per fresh session:

- S1 — Parser       /plan-staged-rollout:stage-run 1   (model sonnet, effort low)
- S2 — Renderer     /plan-staged-rollout:stage-run 2   (model sonnet, effort med)
- S3 — CLI flags    /plan-staged-rollout:stage-run 3   (model haiku,  effort low)
```

The number of waves is the fewest rounds the plan can take, and the critical
path is the minimum elapsed time that no amount of parallel work removes.

Two deliberate limits:

- **Waves are worked out, never stored.** There is no `wave` column in the
  stage index. Waves are a view of `depends`, and a stored copy of a single
  source of truth is exactly what this method exists to prevent.
- **Launching is yours, or the local runner's.** One session per stage: one
  [chip](#from-a-chip-in-the-desktop-app) click each in the desktop app, or
  one terminal each elsewhere. The plugin tells you what *can* overlap;
  whether to is your call.
  [`plan-run-local`](#running-every-stage-on-this-machine) launches a wave
  for you, side by side, as fast as your usage limit allows. A
  [cloud run](ON-THE-RUN.md) runs a wave one stage at a time.

Running side by side is safe because each session works in its own worktree
on its own branch. Four more rules keep the branches from colliding at the
plan branch:

| Rule | Why |
|---|---|
| **Stage PRs merge one at a time**, first come first served. Whoever merges second merges the plan branch *into* the stage branch, resolves there, and **runs the acceptance check again**. | "Mergeable" means no text conflict, not that the stage still passes after the other stage's change. Squash merging makes this free, so stage branches are never rebased or force-pushed. |
| **Another stage's branch is not drift.** A stage's preflight check treats an unexplained stage branch as a crashed session only when it is *its own* stage; another stage's branch is reported and stepped over. | Otherwise parallel sessions would stop each other. |
| **Writing the same files is a `depends` edge.** Planning checks for the overlap and adds the edge. | Two stages that write the same files are not independent, whatever the feature graph says. A separate field would be a second record of one constraint, and a second thing to drift. |
| **The `done` ledger write can race.** Both sessions commit it directly on the plan branch: edit after the fast-forward, replay with a rebase if the push is rejected, keep both rows on conflict. | The plan branch is never force-pushed. |

**Subagents are not a substitute.** Running a whole wave from one session via
`exec: subagent(<model>)` avoids git concurrency, but it collapses N stages
into one branch, one PR, one ledger row and one acceptance check. The
coordinating session also collects every subagent's result, so its cost stops
being flat, and flat cost per session is what this whole method rests on. Use
subagents *within* a stage for churn. If a wave really is one unit of work,
merge those stages when you split the plan instead.

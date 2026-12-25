---
name: staged-rollout
description: Run a large build as many small, resumable sessions by decomposing it into a `.plan/` folder of dependency-ordered stages with an evidence ledger, then executing one stage per fresh session. Use when the user says "this is too big for one session", "plan a staged rollout", or describes a multi-day build that needs cross-session progress tracking.
---

# Staged rollout

Run a large build as **many small sessions, not one huge one.** Decompose the
work once into dependency-ordered stages in a `.plan/` folder, then execute one
stage per fresh session. Context can't accumulate across stages because sessions
don't share it; the plan can't drift because every decision lives in exactly one
place; progress is a glanceable ledger, not a transcript.

The file formats are in `references/templates/` (`PLAN.md`, `LEDGER.md`,
`stage-N.md`, `stage-f-review.md`, `stage-decision-carry.md`, `README.md`, `RUNNER.md`,
`BRIEF.md`, `PARKED.md`, `parked-analysis.md`, and the four `protocol-*.md`
files `PLAN.md` sends a stage to only when it needs them) — copy those
verbatim for structure, then fill every `<placeholder>` when scaffolding.
`RUNNER.md` is the stage-runner contract scaffolded into each plan so any
session — cloud included, where this plugin does not load — can run a stage
cold from a one-line instruction pointing at `.plan/RUNNER.md`. This file is the
*method*: when to use it, how to decompose, how to set flags. Don't restate
the templates here.

## When to use it

All of these true: the work spans multiple sessions (hours/days, 10 or more
sessions of work by the estimate below); it decomposes into ordered units
with dependencies; you want to stop and resume freely; you care about keeping per-session token cost flat;
the design is settle-able (there are decisions worth freezing); and it
needs something only a plan gives (parallel waves, risky writes needing the
evidence ledger, a review worth its cost).

## When NOT to use it

- **Work under 10 sessions, or that needs nothing only a plan gives**
  (parallel waves, risky writes needing the evidence ledger, a review worth
  its cost). The scaffold has a floor cost; below that line, use the
  cheapest shape in the table below that fits. The sessions figure is an
  estimate made before decomposing: hours of session time judged against the
  anchors in `references/estimates.md`, corrected by `estimates.py calibrate`
  when it reports a ratio, divided by 0.4 hours per session (from measured
  stage sessions), as a range. A range
  whose low end is 10 or more passes; one that straddles 10 is borderline
  and counts as below, so a plan goes ahead only on the user's explicit yes;
  one whose high end is under 10 is below. The full procedure is
  `/plan-stages` step 2.
- **A prescription does not skip the check.** When a ticket's AI prompt or a
  design document says to set up a plan, the size check still runs and may
  recommend a cheaper shape against it; only the user's explicit yes, after
  seeing the estimate, scaffolds work below the line.
- **Exploratory work with no settle-able design.** If every session would
  legitimately rewrite the frozen decisions, there's nothing to freeze yet.
- **Work that can't be decomposed.** One giant inseparable step gains nothing
  from a ledger around it.

Shapes, cheapest first — pick the first that fits:

| Shape | When it fits |
|---|---|
| Single session | One deliverable that fits one context window: a sessions estimate of 1. `work-issue` when it has a ticket. |
| Chain of sessions with handoffs | Dependent steps, each one session, run one after another; nothing to run in parallel and nothing worth tracking apart. Each session ends with `/plan-staged-rollout:handoff`, typed by the user: it writes a record scoped to the exact next step and prints the prompt that starts the next session. |
| Side sessions started from one session | Independent pieces that each end in something of their own (a branch, a pull request), started in parallel from one session that keeps the shared context and checks each result. |
| Subagents inside one session | One change whose wide reading, independent checks or parallel parts can each come back as a digest, so the finished work still fits one session. |
| Chain of linked issues | Pieces worth tracking apart — worked by different people or on different days, or each needing its own review — linked as child issues, "blocked by" or related links (the link table in `/plan-stages` step 2), each worked as its own session, usually through `work-issue`. |
| Staged-rollout plan | Above the plan line: 10 or more sessions, a solution design, and something only a plan gives. |

Two honest limits even when it fits: decomposition quality gates everything (bad
stage boundaries cause cross-stage churn no protocol fixes — the final review
stage catches what leaks, but it can't un-tangle a bad split); and fresh
sessions only know what was written down (note discipline replaces the tacit
context a long session would carry).

## Core principles

1. **Single source of truth, referenced not copied.** All durable decisions live
   in `PLAN.md` as *frozen decisions*. Stage files and prompts point at it; they
   never restate it. Copies are what drift — a decision that exists in one place
   cannot diverge.
2. **Session-per-stage = free context control.** The primary token-control
   mechanism isn't subagents or clever prompting — it's that each stage is small
   and runs in its own fresh session. Cost per stage is flat
   (`O(PLAN.md + stage file + ledger slice)`), no matter how many stages came
   before. `PLAN.md` holds only what every stage needs; the rules for recording
   a block, adding a stage, working in another repository and running the
   preflight and finish by hand sit in `.plan/protocol-*.md` files, read only by the stage that meets the
   condition. No compaction spiral.
3. **The ledger is the resume point *and* the memory.** `LEDGER.md` holds
   per-stage status plus as-built notes, so "where were we?" is a 10-line table,
   and a later stage can catch a regression an earlier one introduced because the
   earlier stage's assumptions were written down.
4. **Verify before done.** A stage is done when its acceptance check *ran* and
   the real output is pasted into the ledger — not when the model claims success.
   Evidence, not assertion.
5. **Stages are named in words to the user.** Every question, dialog and
   report gives the stage's name from its stage-index cell first and the code
   after it — "the login form stage (S3)", never a bare `S3`. Ledger rows,
   branch names and file names keep the bare code.

## Requirements and decisions, before decomposing

Bootstrap settles *what* before *how*, and the plan is checked before any
stage runs. All of it happens inside `/plan-stages`, before the scaffold
commit — there is no extra stage.

- **Requirements step.** Capture the requirements first, before any decision:
  outcome, day to day, constraints ranked, out of scope, and done as checks
  (`PLAN.md` › Requirements). Play them back to the user in plain language and
  get a confirmation before going on. The same step looks for an existing ADR
  folder or current-decisions document and records the path as a decision, so
  a plan adopts what the repo already has instead of starting a parallel list.
- **Decision triage.** Every decision the plan needs goes into one of three
  groups: **Decided** (reversible and low impact — settled with its reason),
  **Needs you** (taste, irreversible, cost, security or anything external) or
  **Default for now** (a working default no later stage uses, flagged to
  revisit). Only **Needs
  you** reaches the user, in **one batch**, each question with a recommended
  answer. A **Needs you** decision still pending blocks only the stages that
  name it, not the plan. A default that a later stage builds on is asked in
  the batch, or settled in S0, which the stages using it `depend` on.
- **What the plan needs from the user.** Once the stage files are final,
  bootstrap collects everything a person must provide (decisions, installs,
  logins, approvals for a live system) into one list, `PLAN.md` › What this
  plan needs from you, shows it in one message and asks once for what is
  still open. Approved installs and logins are done right then. An item left
  open blocks only the stages it names. An approval there is agreement that
  the `live` stage may run; that stage still asks for its yes when it runs.
- **The brief.** After decomposition, generate `.plan/BRIEF.md` from
  `PLAN.md` — a one-page view to check the plan against, never a second
  source. Feedback on it is applied to `PLAN.md` and the brief regenerated.
  Shape and stamp: [`templates/BRIEF.md`](references/templates/BRIEF.md).
- **Plan review.** Lens subagents read the uncommitted scaffold; their
  findings are applied, and only then is the scaffold committed, so the plan
  is reviewed before stage 1 by construction. Lenses, triggers and outcomes:
  [`plan-review.md`](references/plan-review.md).

**Depth by size.** No new size metric: the line is the one *When NOT to use
it* already draws. Work that warrants a plan (10 or more sessions) is
big and gets all of the above. Work handled as a single issue is small — its
acceptance criteria are the spec, with no brief and no plan review; tiny work
has no ticket at all. Within a plan, depth scales by what the plan touches —
the review lenses' triggers — never by how many stages it has.

## Decomposing the work

- **Smallest sensible stage.** If a unit has two genuinely different mechanisms,
  or a design-heavy part plus mechanical parts, split it.
- **Size a stage by time, not context.** Measured over 46 past stage sessions
  (no compaction in any of them), the more a stage ran, the more the person had
  to step in; how full the context got made no difference. A stage is **too big
  when a run of it needs more than 4 interventions (messages from you after the
  one that launched it) or more than 1 hour of active time** (gaps over 10
  minutes dropped); about one stage session in five did either. Aim for a stage
  that fits in about 0.4 hours, and split it into smaller stages rather than
  adding checkpoints inside one. The ticked-checkbox resume stays for a stage
  that cannot be split. The count includes approvals the protocol asks for, so
  it slightly overstates size.
- **Group by effort, not just by feature.** Several near-identical mechanical
  units can be one stage; a single design-heavy unit deserves its own.
- **Keystone as S0.** Identify the piece with no prerequisites that everything
  else needs, make it S0, and gate the rest behind it.
- **`depends` is a graph, not a queue.** An edge means "cannot safely start
  until", not "written after". Serialising by habit — writing
  `S0 → S1 → S2 → S3` where the truth is `S0 → {S1, S2, S3}` — is the most
  expensive decomposition mistake available here, because the index still
  reads as correct while the plan takes three rounds instead of two. For every
  edge, name the artifact the dependent stage consumes; if you can't name one,
  drop the edge.
- **Every stage changes something or feeds a stage that does.** A stage whose
  only output is a finding, a verification or documentation — "confirm X",
  "investigate Y", "record Z" — earns its place only when a later stage lists
  it in `depends` and names what it consumes from it. No consumer: fold the
  investigation into the stage that would act on it, or drop it. A finding
  that nothing downstream uses spends a session and changes nothing. The
  standing review stage is the one exception, because its outcomes are
  themselves actions.
- **Group by gate.** Alongside "group by effort": put the `gate: human`
  stages (frozen decisions get settled or amended, or acceptance needs a
  person) at the **front** of the dependency graph, as far as the
  dependencies allow, and the `gate: live` stages (the stage changes a running
  system) **last**, just before the review stage; keep the middle
  mechanical, `gate: auto` and (when the plan opts in) `merge: auto`. Never
  interleave a human gate between two auto stages unless a dependency
  edge genuinely forces it: an unattended runner stops at every `human` and
  `live` stage, so one in the middle of an auto run cuts the run in two for no
  reason. A `live` stage goes at the front only when a later stage cannot be
  built without what it creates and no stand-in can take its place, and
  `PLAN.md` says why. Decisions that only
  surface mid-build still go through `blocked` (see *Statuses and human-gated
  stages*) — the rule shapes the graph, it doesn't forbid surprises.
- **Build against a stand-in, change the live system once.** In a plan with a
  `live` stage, every earlier stage names what it works against on its
  `Works against:` line: a fake or a test copy of the live system, or `no live
  system`. When none can exist, the line says why and the user decides, in
  planning. The `live` stage `depends` on every stage before it, so its
  wait for a person holds up only the review.
- **Number in running order, with plain IDs.** Stages are `S0`, `S1`, … plus
  `SF`, numbered in the order they run: stages that can run side by side get
  consecutive numbers, and no stage is numbered below anything it `depends`
  on. A suffixed ID (`S12b`) is rejected at scaffold time and when a stage is
  inserted — renumber instead; an existing one is still read.
- **A wait measured in days is not a stage.** A soak period or a vendor's
  reply would hold a session, a branch and a worktree open for nothing. Leave
  it out of the index and record it as a dated follow-up (the date, the exact
  check, the pass condition and what to do if it fails); the review stage parks
  it and closeout files it after the user's yes. A wait of hours stays in its stage.
- **Several independent outcomes make a programme, not one long plan.** When
  the requirements hold two or more outcomes that can each merge into `main`
  on their own, bootstrap proposes a **programme**: one plan per outcome, each
  closing into `main` through its own final PR, tied together by a root
  `PROGRAMME.md` ([format](references/programme-format.md)). The trigger is a
  count of outcomes, never of stages.
- **Standing final review stage.** Always append `SF: plan review` as the last
  stage (see below), scaffolded from `stage-f-review.md`. Bootstrap adds it;
  it's not optional.
- **Decision-carry stage when `plan-dir: delete`.** A plan whose flags line says
  `plan-dir: delete` loses its frozen decisions with the folder, so bootstrap
  also adds one stage, scaffolded from `stage-decision-carry.md`, numbered just
  below `SF` (below the closing `live` stages, when the plan has them) and
  `depends` on every other stage before it. It maps each frozen decision
  to a drop, a `DECISIONS.md` entry or an ADR with a target path, and writes
  them. A plan with `plan-dir: keep` gets no such stage. It changes neither
  closeout nor the review stage's triage: decisions amended after it ran are
  still `SF`'s to catch.

## Flag heuristics

Each stage declares `depends` / `mode` / `exec` / `model` / `effort` / `gate`
/ `estimate` in the **PLAN.md stage index** — the single authoritative home
for these flags, read by `/stage-run`'s weight check and the runnable-set
logic both commands share. `estimate` is a range in hours, judged at
bootstrap and measured against at finish; the method, including how later
plans calibrate from earlier actuals, is
[`references/estimates.md`](references/estimates.md). The plan as
a whole declares three more, `merge`, `plan-dir` and `final-merge`, on the
**plan flags** line directly under that index — `merge` and `plan-dir` are the
plan's *declared defaults*, the answers an unattended session applies where an
interactive one would ask (see *Unattended mode*); `final-merge` is a fact
bootstrap looked up (how the final PR into the default branch is merged), not a
default. Stage files never restate any of them. The **process**
defaults are deliberately cheap — escalate `mode`, `exec` and `gate` only
where a stage genuinely warrants it. `model`/`effort` are not among them:
those are sized to finish the stage, not to be minimised (see below).

**Linking a stage to its issue.** A stage file may carry one optional
`Issue:` line directly under its title, naming the issue the stage came from:
`#123`, `owner/repo#123` or an issue URL. It is a pointer, not a flag — it
changes nothing about how the stage's work runs, which is why it lives in the
stage file and not in the stage index. Commands read it as follows: the first line
of the stage file that starts with `Issue:`, above the first `##` heading,
whose value is one of those three forms. No such line, a blank value or an
unfilled template placeholder all read as "no linked issue", silently, so a
plan without the field behaves exactly as before. A Jira issue is linked by
its URL (`https://<site>/browse/KEY-123`), which carries the site.

It has two effects, a status sync and a closing line.

**Status sync while the stage runs.** When the ticket template resolved for
the issue's tracker sets `[work].status` (the same keys `work-issue` uses),
`/stage-run` moves the ticket to `on_start` when the stage starts fresh and
to `on_pr` when its pull request opens, each with one short comment naming
the stage and the plan (the second also links the pull request). It reuses
`work-issue`'s adapter calls and their read-back: Jira `transition` and
`comment`, GitHub `set-fields` and `comment`. `tickets/scripts/work_core.py
stage-status` decides what to do, so the rules below hold in every run. A
ticket is **never moved to a done status**: a done name, or a Jira status in
the done category, is refused and reported. A result that is not
`VERIFIED` is one line and the stage carries on; a status write never stops
a stage. The template declaring the status is the authority for the write
and its fixed-text comment, so an `--unattended` run makes them too; a
write that would need a question (a GitHub board number for an unrouted
repo) is skipped and reported instead. A template with no `[work].status`,
or no linked issue, means no write, no comment and no output. A cloud
session following `RUNNER.md` never touches issues, so it does not sync.

**The closing line at closeout.** `/plan-close` writes a `Closes <ref>`
line for each linked GitHub issue into the final PR body, so the issue
closes when a person merges that PR (`Refs` instead when the plan only
partly delivers it; `/plan-close` step 3 has the rule). A Jira issue always
gets `Refs <url>`, because only GitHub closes an issue from a pull request:
a person moves the Jira ticket to done.

**Issue batches.** `/plan-stages` given only GitHub issue references builds
a plan with one stage per issue: `scripts/issue_batch.py build` keeps the
issues the maintainer authored (others are listed as skipped, with the
reason, as are closed issues, issues with no AI prompt and titles that open
with `[Decide]` or `[Spike]`), orders the stages by the issues' blocks links, classes each one with
the critical-class rules, and snapshots each issue's AI prompt verbatim into
its stage file with a sha256. The plan writes `run: to-end`, `merge: auto`
and the `final-merge` word `final_merge.py decide` returns, and lives on one
integration branch, the plan branch. Issues of several repositories make one
multi-repository plan: each issue is a stage of its own repository, held to
that repository's critical list, and each repository has its own
`final-merge` lookup and its own final PR, which closes its issues. A run-to-end stage session works from
the snapshot and fetches no issue text. The local driver compares every
unfinished stage's snapshot with its issue before the first stage and on
`--resume`, and parks a stage whose issue changed since; when an issue cannot
be read, it starts nothing. Other ways of running a batch's stages call
`issue_batch.py check --park` first. Jira references are refused: batches are
GitHub only.

- `mode: direct` by default (state a one-line plan, implement). Use `brainstorm`
  only where the stage has real open design choices. A full brainstorm on a
  mechanical one-liner is pure ceremony.
- `exec: inline` by default. Session-per-stage already isolates context, so
  reserve `subagent(<model>)` for churn-heavy stages (lots of iteration, config,
  debugging) where dispatching keeps the churn out of the orchestrator's context.
- `model`/`effort` are **launch hints**, not switches the agent can flip
  mid-session. Both are verifiable: the model from the session itself, and the
  effort level from `CLAUDE_EFFORT` in the environment — so state what is
  actually set rather than restating the flag as a reminder. When that variable
  is absent, say the effort could not be read instead of assuming it matched.
  Pick the tier that would
  carry the stage to its **exit criteria without the session having to
  escalate** — not the cheapest tier that could plausibly start it. A stage
  that stalls and gets re-run costs more than the tier it saved, and because
  the re-run happens in a fresh session the plan never records that it
  happened. **Where two tiers are arguable, take the higher one.** Reserve the
  top model for the keystone and the one or two design-heavy stages; much
  staged work still lands at `low`/`med` effort, but that is an observation
  about past plans, not a target this one should hit.

  **The tier rubric: what makes two tiers arguable.** First pick the tier the
  stage would get on its own. Then move it **up one tier** when any one of
  these holds (one is enough, and several still move it only one tier):

  1. it spans several modules or systems;
  2. the root cause or the design is not known yet;
  3. it changes a shared contract: authentication, a data schema, a public
     API, shared configuration;
  4. a wrong result is costly or hard to reverse: data, migrations, security;
  5. its `## Artifacts` name a **risk path**, as defined once in
     [`references/risk-paths.md`](references/risk-paths.md) (plus any the
     plan adds on its own `Risk paths:` line).

  One tier up means the next model tier in *Model weight tiers* (Haiku-class
  to Sonnet-class, Sonnet-class to Opus-class), with the same effort. When the
  model is already top tier, raise `effort` one level instead (`low`,
  `medium`, `high`, `xhigh`, `max`, in that order). At the top model and maximum effort, nothing
  changes. The rubric only ever moves a stage up: there is no matching rule
  that moves a lookup down to the lightest tier, because that brings back the
  stall-and-rerun cost this rule exists to avoid. The result is written in the
  stage index's `model`/`effort` cells, as any other value, and the trigger is
  named on one `Tier raised:` line under the index (for example
  `Tier raised: S2 sonnet → opus — trigger 5, deploy/ in its Artifacts`), so
  a reader can tell a rubric move from a judgement call. That line is prose,
  not a flag: no tool reads it, and stage files still never restate the
  flags.
- `gate: auto` by default. `gate` says whether a stage may be **launched
  unattended** — by an orchestrator session that fires stages back-to-back
  with nobody watching them run (see `references/remote-driver.md`); this flag
  is the contract it reads. A `gate: human`, `gate: local` or `gate: live`
  stage is never launched unattended: the orchestrator stops in front of it
  and reports rather than firing, and a session
  that finds itself running one unattended (see *Statuses and human-gated
  stages*) reports and stops rather than starting it. A runner fires a stage
  only when its `gate` is `auto` or absent; any other value, unknown ones
  included, is refused and named. Mark `human` where a
  person must be present for the stage to get anywhere: every
  `mode: brainstorm` stage (a design pass is a conversation), and any stage
  whose acceptance needs a human's eyes or hands (a visual check, a GUI-only
  action, a credential). Mark `local` where the stage needs a resource only
  the local machine has, known at authoring time — local hardware, a
  LAN-only host, a secret not committed anywhere reachable, or a
  locally-installed toolchain. Mark `live` where the stage deploys or changes
  a running system — a service, a host, a database, anything outside the
  repository that people or other systems depend on; every stage that is not
  `live` is a build stage that touches only its `## Artifacts` files. The
  three gates are independent: the driver refuses any of them exactly the same
  way, but for a different reason — `human` because nobody is watching,
  `local` because the driver could be running anywhere but the machine the
  stage needs, `live` because a person chooses when a running system changes.
  A stage that only discovers this
  mid-run, with nothing declared up front, uses the `needs-local` blocked
  reason instead (*Statuses and human-gated stages*, below). **Why `auto` is
  the default and not `human`:** the flag changes nothing until something
  runs stages unattended — today, and for any plan that never adopts a
  driver, `merge: manual` already stops at every merge whatever `gate` says,
  so an `auto` default costs existing plans nothing and keeps a fresh plan
  closest to today's fully-manual experience. The conservative alternative
  (`human` by default, opt stages *into* unattended) would make bootstrap
  upgrade every mechanical stage by hand instead of downgrading the few that
  need a person; it was considered and is the right call only if unattended
  runs turn out to misfire on stages that looked mechanical at decomposition.
  An **absent** `gate` column reads as `auto` — plans written before the flag
  existed need no edit.
- `merge: manual` by default — **plan-level, not per-stage.** `merge` says
  what happens to a stage PR once it is open: under `manual` the session
  offers the merge and waits for your OK (today's behaviour, unchanged);
  under `auto` it merges the stage PR into the plan branch itself — still a
  squash, still only after the sibling re-sync check, and only once every
  required check is green — then carries straight on to the `done` write and
  teardown. `auto` is opt-in because any other default would silently change
  the merge behaviour of every plan that predates the flag, and it governs
  **stage PRs only**: the plan→main PR is manual in every mode, with no
  override (see *Git model*). An **absent** plan-flags line reads as
  `merge: manual`.
- `plan-dir: delete` by default — **plan-level, and read only at closeout.**
  `plan-dir` says what happens to `.plan/` when the plan is closed: under
  `delete` it goes as the last commit on the plan branch (nothing is lost —
  the full plan history stays in git, and the final PR shows the removal);
  under `keep` it moves to `docs/plans/<slug>/` in its own commit, for a project
  where the plan doubles as its documentation. Nothing reads `docs/plans/`, so the
  next plan does not inherit it. This is the answer `/plan-close` already calls its default,
  written down in advance so an unattended closeout has it — an interactive
  closeout still asks, with this value as the recommendation. An **absent**
  `plan-dir` entry reads as `delete`, so nothing changes for a plan that
  predates the flag.

## Model weight tiers

Every weight check (bootstrap's gate, a stage's `model` comparison) needs a
mechanical rule for "is this session heavy enough" — not the model's own guess
about itself. Maintain this tier list as model families evolve, and place a new
family by its capability and price, not by where its name sorts:

- **Top tier ("Opus-class"):** the Opus generation (e.g. `claude-opus-*`), plus
  any frontier family positioned at or above it (e.g. `claude-fable-*`).
- **Mid tier ("Sonnet-class"):** the Sonnet generation (e.g. `claude-sonnet-*`).
- **Light tier ("Haiku-class"):** the Haiku generation (e.g. `claude-haiku-*`).

**Fail-safe:** if the session's disclosed model ID or name doesn't recognizably
match a tier above — an unfamiliar family, a third-party model, a future rename —
do not guess which tier it belongs to. State the exact model ID/name from the
system prompt and ask the user which tier applies, rather than silently passing
or failing the gate.

## Parallel stages

`depends` is a real dependency graph, so more than one stage is often runnable
at once. Three rules keep that an advantage rather than a source of confusion
(and one limit: no two `gate: live` stages ever run at once, however the
graph looks — `/stage-run` preflight refuses the second at start):

- **Derive, never store.** The runnable set, the waves, and the critical path
  are *views* of the `depends` column, computed on demand — by bootstrap's
  post-decomposition summary and by every stage's end announcement. Do **not**
  add a `wave` or `parallel-group` column to the stage index: that would be a
  second copy of the graph, and principle 1 exists precisely because copies
  drift. Stage IDs are plain numbers in running order, so stages that can run
  side by side carry consecutive numbers; a suffixed ID is read but never
  created.
- **Report the set; only a runner launches it.** The deliverable is
  telling the operator what *can* overlap — every `todo` stage whose
  `depends` are all `done` or `skipped`, each
  with its command, recommended model/effort and `gate`. Starting them is the
  operator's action, one session per stage — or an orchestrator's, honouring
  `gate`: the cloud runner fires the set one stage at a time, and the local
  runner (`/plan-run-local`) is the one that launches it side by side, one
  fresh session per stage on this machine. It starts two before anything is
  measured and adds more only while the usage limit's measured headroom
  allows (`scripts/usage_limits.py` defines the arithmetic); every rule below
  still binds it. A stage never launches the set itself. In the desktop app a stage can *offer*
  each one as a suggestion chip, but the click is still the operator's: the
  chip cannot pick its launch mode and can set model and effort only downward
  (if at all, depending on which chip tool the session has), and it exists nowhere
  else (not on a phone, not in a terminal), so the printed command stays the
  handoff every surface can use.
- **Separate working trees are what make it physical.** The semantics below
  make concurrent sessions *safe*; worktree-per-stage (see *Git model*) makes
  them *possible*. Two sessions sharing one working tree fight over `HEAD`
  whatever the merge rules say.

Four semantics are what make concurrent sessions safe rather than merely
possible. They are specified in full in the template `PLAN.md`, which owns the
operating protocol; the reasoning behind them is the method:

- **The plan branch is the serialization point.** Parallel stage PRs merge one
  at a time, first come first served. The second merger syncs the plan branch
  *into* its stage branch and re-runs the acceptance check — "mergeable" means
  no textual conflict, not that the stage still passes. Squash merge makes
  that free (the merge commit is discarded), which is why a stage branch is
  never rebased or force-pushed.
- **A sibling's stage branch is not drift.** Preflight classifies by *whose*
  stage a mismatch belongs to instead of halting on any `todo` row with a
  committed branch — otherwise every parallel session stops the moment a
  second one starts. Real drift on the stage you are running still stops you,
  and a genuinely crashed stage stays visible in every later preflight report
  and in closeout's gate.
- **Shared write territory is a `depends` edge, not a new field.** Two stages
  that write the same files are not independent, whatever the feature graph
  says, and `depends` is the only place that can say so. A dedicated
  "territory" field would be a second record of one constraint — a second
  thing to drift.
- **The `done` ledger write races.** It is a direct commit on the plan branch,
  so two sessions finishing together collide there: replay the commit on
  rejection, keep both rows on conflict, never force-push the plan branch.

**Is `exec: subagent(<model>)` fan-out an alternative to parallel sessions?**
Only *inside* a stage — never as a substitute for them. Dispatching a whole
wave from one orchestrator does sidestep git concurrency, but it collapses N
stages into one: a single branch, PR, ledger row, and acceptance check
covering work the decomposition deliberately kept separate (git semantics 1
and 3) — and the orchestrator accumulates every subagent's return, so
per-session cost stops being flat and principle 2, the mechanism the whole
method rests on, goes with it. For a wave of cheap mechanical stages the
honest options are therefore: run them as N sessions (the supported answer),
or decide at **decomposition** time that they were really one stage, merge
them, and let `exec: subagent(<model>)` absorb the churn within it. That is a
decomposition decision, not an execution one — "group by effort, not just by
feature" already points at it.

## Statuses and human-gated stages

Statuses are `todo → doing → done`, plus `blocked` and `skipped` (full lifecycle
and the checkbox resume mechanism are in the templates). Two are worth calling
out as method, not just vocabulary:

- **`blocked`** is a first-class state, not a failure. A stage that hits a gate
  only a human or an external system can clear (a GUI-only action, a credential,
  an approval) is best written as a **runbook**: produce exact step-by-step
  instructions plus the verification check, mark the stage `blocked`/`doing`, and
  let the human complete it. Never fake progress past a gate. **Where that
  record is committed** is settled once, in the template
  `protocol-block.md`, which `PLAN.md`'s *Recording a block* points to — on the plan branch directly when the
  block predates the stage branch, and on the stage branch plus a
  `.plan/BLOCKED.md` section on the plan branch once it exists. That is the
  single source of truth for the rule. Neither this skill nor `/stage-run`
  restates it — they only name which side of it a given decision point falls
  on. **`needs-local`** is the reason value for one specific case: a stage
  that discovers *mid-run* — nothing declared as `gate: local` up front —
  that it needs a resource only the local machine has. Same `blocked` state,
  same commit rule, but the one-line reason is the literal token
  `needs-local` rather than free text, so an orchestrator's report can
  say "re-run this stage locally" instead of a generic failure
  (`protocol-block.md`, "The discovered case").
- **Unattended, a stage question that has no declared default becomes
  `blocked`.** A `gate: human`, `gate: local` or `gate: live` stage found
  running unattended is the plainest case: it is not started. Mark the stage `blocked` with a runbook stating the question
  and what would unblock it, commit that where *Recording a block* says, and
  stop. This is the existing
  state and the existing mechanism, not new machinery; the only rule
  unattended mode adds is that waiting on an answer is not an option, because
  there is nobody to give one. The human answers later by amending the frozen
  decisions or the ledger and relaunching the stage. Which questions have a
  declared default and which are hard stops is the table in *Unattended
  mode*, below.
- **`skipped`** records a one-line reason for work decided against, so the gap is
  a decision, not a silent hole. It satisfies a dependent's `depends` exactly
  like `done` — the runnable set never deadlocks on a stage that was
  deliberately dropped. If the skipped stage owned acceptance or verification
  work (a check nothing else covers), say so in the same note: that coverage
  is now unowned, and the final review stage (`SF`) is where it gets
  reassigned or explicitly accepted as a gap — never silently lost.

Track known gaps and latent hazards explicitly in the ledger notes (things not
under version control, footguns, "this script would delete X if run") — writing
them down is what stops them becoming surprises, and it's what lets the final
review stage catch them.

## Unattended mode

**One mode, one rule, honoured at every decision point.** A session is
unattended when nobody can answer it: a command was told so explicitly with its
`--unattended` argument, or its opening prompt says so in plain words. That
last path is how a **cloud** session enters this mode: plugins do not load in
cloud containers, so there is no command and no argument to carry the flag —
the orchestrator that fired the stage (see `references/remote-driver.md`)
states it in the prompt instead. However a session
learns it, the contract below is identical. That argument is a single switch selecting **declared
default over ask** — never "proceed anyway". Interactive sessions keep asking
exactly as they always have, and one body of skill text serves both modes. A
fork into interactive and unattended copies is the anti-pattern this contract
exists to prevent: two bodies means every protocol change made twice, and the
seams between the modes are subtle enough that the second copy would be the
one that rots.

**An unattended session never ends its turn while a command it started in the
background is still running.** Ending the turn can end the session, and then
the command is killed and the work has no recorded outcome. It waits in the
foreground, in pieces of at most 9 minutes when a wait outlasts one command's
10-minute limit, and it never waits out a usage-limit reset: it pushes, leaves
the row `doing` and ends. `/stage-run` gives the commands. An attended session
keeps its background commands and is woken when they end.

Every question the protocol can put to a person is classified once, as one of
two kinds:

- **Declared default.** The answer is fixed ahead of the run — written on
  `PLAN.md`'s **plan flags** line (`merge`, `plan-dir`), or a mechanical rule
  that needs no answer at all. An unattended session applies it and carries
  on; an interactive one still asks, with the declared value as the
  recommendation.
- **Hard stop.** There is no defensible default, so an unattended session
  does not invent one. It records the question where the next session will
  find it — the stage row marked `blocked` with a runbook, committed where
  *Recording a block* says so it is readable without waiting for a merge, or,
  where no stage row owns the question, a report naming the exact state and the
  command that clears it — and ends. Nothing is faked past a gate and nothing
  is retried.

| Decision point | Interactive | Unattended |
|---|---|---|
| A `gate: human` stage | announced — the person at the keyboard *is* the gate | **hard stop**, never started |
| A `gate: local` stage | announced — running it here means this session already has what it needs | **hard stop**, never started — except by `/plan-run-local`, whose driver runs on this machine |
| A `gate: live` stage | announced — the person at the keyboard chooses when the running system changes | **hard stop**, never started |
| A `gate` value that is not `auto`, `human`, `local` or `live` | refused and named | **hard stop**, never started |
| Weight check: lighter model than recommended, or a readable effort that differs from the flag | **hard stop** — relaunch named, nothing written | **hard stop** — `blocked` + runbook |
| Weight check: an unrecognised tier | asked which tier applies | **hard stop** — `blocked` + runbook |
| A mid-stage question the frozen decisions don't settle | asked | **hard stop** — `blocked` + runbook; under `run: to-end`, a default recorded as a decision card, unless it touches a frozen decision, a risk path or a shared contract |
| Redo of a `done` stage | confirmed first | **hard stop** — `blocked` + runbook |
| A stage PR's merge | `merge` flag — `auto` merges it, `manual` offers it | `merge` flag — `auto` merges it, `manual` is a **hard stop** |
| Checking out the plan branch to reach `.plan/` | offered | default: check it out when exactly one plan branch matches; two or more is a **hard stop** |
| A stage worktree still present at closeout | offered for removal when its branch is merged and nothing is unpushed | removed on that same condition; anything else is a **hard stop** |
| The final review stage's kept-decisions list | asked in one batch | the stage applies its own proposals, and merging the plan→main PR approves them; an ambiguous decisions target is a **hard stop** for that step only |
| Deleting `.plan/` at closeout | asked | `plan-dir` flag |
| A partial close of a `run: to-end` plan that stopped on blocked or critical rows | asked once, the carried-over rows listed first | **hard stop** — a stopped run never closes itself |
| Closeout of a `run: to-end` run that completed | — | the driver starts `/plan-close --unattended` itself, once, after the last review |
| Merging the plan→main PR | the PR is proposed; you merge it | the PR is opened; you merge it — **no session merges it without a person's yes**: after a completed `run: to-end` run the orchestrator asks one `Merge?` per repository and merges only on `merge and post as listed` |

Every **`blocked` + runbook** cell above means the record *Recording a block*
defines. The weight-check and redo hard stops fire before the stage branch
exists, so they commit straight onto the plan branch; a mid-stage question
fires after it does, so it lands on the stage branch and is announced on the
plan branch through `.plan/BLOCKED.md`. The distinction matters more unattended
than anywhere else: a runbook left on an unmerged branch with nothing on the
plan branch pointing at it is one the next pass never reads.

**The `run` flag: run to the end, or watch.** The plan flags line may carry
`run: to-end` or `run: watch`. `to-end` opts the plan's runs in to going on
to the end — continuing past blockers to one end-of-run review — and needs
`merge: auto` beside it; `watch` keeps today's behaviour, where a run stops
at the first stage that needs a person.
**A plan with no `run` entry reads as `watch` and behaves exactly as today**,
which is every plan scaffolded before the flag. A `run: to-end` plan without
`merge: auto` is refused with a message naming the missing flag, and an
unknown value is refused and named. The flag is read in one place,
`run_to_end()` in `scripts/plan_run_local.py`; every behaviour a `to-end` run
changes asks that function and never re-parses the line. It selects how far a
run goes, never what a run may do: everything below still holds.

**Past a blocker, a `to-end` run carries on.** When a stage ends short of
`done` — blocked, stopped, dead, or unable to start in its repository —
`/plan-run-local`'s driver sets it aside as a blocker, leaves unstarted every
stage that depends on it (directly or through another stage), and keeps
starting the rest of the runnable set. It stops only when nothing more is
runnable or a limit or another stop is reached, and ends `run-blocked` with a
final state naming the stages done, blocked and not run, each with what it
waits on. **The plan is left open**: nothing is closed or deleted. If the
driver itself dies, `driver run --resume` (bare, or naming the stages to pick
up) first sets aside every unfinished stage whose stage branch holds commits
— an open PR has one — rather than running over it. The start notice tells
the operator to keep the machine awake until the run ends. The concurrency
rules (the ramp-up, the room check, never two `live` stages) do not change.

**Critical work under `run: to-end`.** A run to the end never starts a
critical unit and never merges a stage whose diff touches a critical path.
The class comes from the stage's `gate`: `auto` and `local` are standard,
`live` and `human` critical, anything else unclear. The local driver freezes
a critical list at the run's start — the plugin's risk paths, an
agent-control class (`.claude/`, `.mcp.json`, hook folders, `CLAUDE.md` and
`AGENTS.md` in any folder, the run's approved command list) and `Critical:` lines from the plan, the repository and the
owner; [`references/risk-paths.md`](references/risk-paths.md) is the format
and the only list. It is anchored to the default branch's commit at the start
and rebuilt from that anchor on every check and on `--resume`, so nothing a
stage edits mid-run changes it. A standard-gated stage whose `## Artifacts`
name a critical path is **unclear**: the start notice names it, it defaults
to `human` and is not started, and one found unclear mid-run is parked.
Under `run: to-end` a stage session opens its stage PR and leaves it — **the
driver merges, the session never does**: after the session ends, the driver
checks the pushed branch with `git diff --no-renames --name-status
<merge-base>..<head>` (a rename is a delete plus an add; mode and type
changes are listed) against the frozen list. One change to a listed file is
no match: `SF` adding the decisions pointer line, as
`scripts/critical_paths.py pointer` writes it and as that file's whole change,
to a `CLAUDE.md` or an `AGENTS.md`. A match leaves the PR open and
parks the stage with one result line naming the path; no match and every
check on the PR green, required or not, and the driver squash-merges the stage PR into the plan
branch, pinned to the head it checked. The `done` row then follows from the
next preflight, as for any PR merged outside a session. A stage in another
repository is checked and merged there the same way, against that
repository's own list: its root `CLAUDE.md` at its own default branch, with
the plan's and the owner's lines, never home's. When that list cannot be
read, the stage is set aside as a blocker and not started. The driver says at
launch that it merges: it sets `PSR_DRIVER_MERGES=1` in the session's
environment exactly when it will land that stage. Under `merge: auto` a session merges its own stage PR unless
the variable is set, and never infers the answer from repository files.

**A new plan runs to the end unless its author chooses to watch.**
`/plan-stages` asks once, in its one batch of questions: *"Watch each stage,
or run to the end (default)?"*, and writes `run: to-end` (with
`merge: auto`) or `run: watch` on the plan flags line. In a `run: to-end`
plan, bootstrap's end announcement and every stage's end announcement offer
the **whole run** — `/plan-staged-rollout:plan-run-local`, as the printed
command and, in the desktop app, as a card next to the next-stage cards —
not only the next stage; bootstrap's whole-run card comes first and starts
the run right away when wave 0 holds no `human` or `live` stage. A plan with
no `run` entry, or `run: watch`, keeps today's announcement word for word.

**Outward actions under `run: to-end`: allowed by list, queued, never
posted by a session.** The local driver launches each stage session in
`dontAsk` mode with an explicit `--allowedTools` list (`ALLOWED_TOOLS` in
`scripts/plan_run_local.py`: the file tools, `Skill`, `Agent`, and `git`,
`python3`, one `printenv` for the variable above, and read-only `gh` and
shell commands), `--strict-mcp-config` with
no servers, and `--setting-sources ""` with the plugin loaded by
`--plugin-dir`. `--allowedTools` adds to the settings files' allow rules
rather than replacing them, so a user-level rule would otherwise let an
issue comment through. Anything not listed is refused: no issue or PR
comment, no `gh api`, and the PR-landing command is the driver's (above).
**A plan that needs other commands names them in `.plan/RUN-TOOLS.md`**, and a
person approves exactly that list, installs included, in a turn of its own:
at bootstrap, or at the start of a run on a machine that has no approval yet.
The driver reads the approved list once at the start, keeps it in memory, and
refuses to start or resume on a list that no longer matches
(`tools-unapproved`). `gh`, shells, wrappers, network clients and publishing
commands are refused even when approved. An allowed build tool can still run
any script in the project, which the approval text says. A stage that finds
it needs a command not on the list records itself as blocked and names it.
[`references/run-tools.md`](references/run-tools.md) is the format, the
refusals and the steps (`scripts/run_tools.py`).

The allow list alone does not hold a post back, because `git` and `python3` can
start any program, `gh` included. So the session has no GitHub login either:
it gets a dummy one, and its `gh` is a stand-in that asks the driver
(`scripts/gh_proxy.py`), which runs reads, this stage's own pull request and
its own issue's status fields, and refuses anything else with a line saying
so. Git over HTTPS keeps its login. This is not a sandbox: a session that sets
out to recover the stored login still can.
The session gets a run marker (`PSR_RUN_MARKER`) and a spool file
(`PSR_QUEUE_SPOOL`); under the marker the GitHub ticket adapter queues every
write except `pr-create` and a `--moment on_start` status write (an
`on_start` comment is queued too), appending
the item to the spool and printing `QUEUED`. When the session ends, the
driver moves each item into the run's queue file, `queue.jsonl` beside the
status file in the clone's git directory (outside `.plan/`, so it survives
closeout), tagged with the unit that queued it, its target and its full
text. An item whose target is not one of the plan's own issues (stage
`Issue:` lines) or PRs (from or into the plan branch), or that carries a
token format, is refused and named in the events file.
`plan_run_local.py scan <files>` runs the same token-format scan over any
text and prints one pass/fail line. Jira writes need an MCP relay, which a
to-end session does not load. The queue is run only after the final merge
yes, by the executor below.

**The run review and the one final ask under `run: to-end` (D-7).** The
driver regenerates `.plan/RUN-REVIEW.md` after every unit and once as the run
ends (`scripts/run_review.py`): written atomically (a temp file and a rename)
in its state folder, scanned for token formats, then committed onto the plan
branch and pushed with git plumbing, so the clone's tree is never touched and
a stage's preflight fast-forwards over it like any sibling's commit. It opens
with `RUN: running` or `RUN: stopped:<status>` and an `UPDATED` line, so a
phone reader can tell a live run from a dead one, then its sections in a
fixed order: blockers (each with where to look, then the resume command),
what was built, what was not verified, defaults taken, side-by-side
decisions, queued posts (in full), review findings. Each section is its own
function registered under its key; one with no function yet is left out.
A **stopped** run offers no merge: the review shows its blockers and the
resume command. A **complete** run publishes the review a last time, then
the driver runs closeout itself as one more headless session
(`/plan-close --unattended`, at that command's launch hint, on the same
allow list and run marker), which copies the review into the final PR body
and opens the PRs; the `/plan-run-local` orchestrator then asks exactly one
`Merge?` per repository — the `## Repositories` rows in order, this one
last — with the answers `merge and post as listed` and `don't merge`, each
showing the full text of that repository's queued posts and naming every
`CLAUDE.md` and `AGENTS.md` its PR changes. On a yes it merges
that PR by its `final-merge` method and runs the queue executor
(`run_review.py post --yes <repo> --confirm`), which posts each queued item
once, without the run marker, and records it beside the queue; a `don't
merge` posts nothing (`commands/plan-close.md`, *The run's final ask*).

**Defaults and side-by-sides under `run: to-end` (D-8, D-9).** A question
that touches no frozen decision, risk path or shared contract may take a
default. Two variants are built only when the choice is decided by looking,
both fit behind one switch or as two previews, and the run is within the
build-both cap, `max(2, 15% of the run's stages)` (`build_both_cap()` in
`scripts/run_review.py`). Each stage writes its choices once to
`.plan/defaults/S<N>.md` (format: the stage template), and the run review
shows them as decision cards: "I built A and B. You need to decide which to
keep.", where to look for each, what each changes, the recommendation and how
to answer. A card with a field missing, or one that defaulted a hard stop, is
shown as rejected. After the pick a follow-up removes the other variant and
its switch; the stage records it as parked work. The final review runs a
cold-read check of the review against this rule and fixes misses at their
source.

**What no mode loosens.** The plan→main PR is opened by closeout and merged
only on a person's yes, always: by the person, or by the orchestrator on
their answer to the run's `Merge?` ask. A `gate: human` stage is never launched unattended, and
neither is a `gate: live` one, nor a `gate: local` one by any runner but
`/plan-run-local` — same refusal, different reason. A
worktree holding real uncommitted or unpushed work is never removed, and never
with `--force`. A merge the platform refuses is never forced or retried.

**Bootstrap has no unattended mode, deliberately.** `/plan-stages` is design
work — decomposition, frozen decisions, the `merge` question — and those have
no defensible defaults to declare. A plan decomposed badly costs far more than
the session it would have saved. Where a plan genuinely needs to be bootstrapped
headless, a fully-specified brief that says to make every decision and ask
nothing does the job as an ordinary prompt; that route needs no contract behind
it.

## Git model

**Branch-per-stage in a worktree-per-stage is the only supported model** —
it's the model this plugin was built with, and there is no alternative to
choose at bootstrap:

```
main
 └── plan-<slug>                      ← plan branch; .plan/ lives here
      ├── plan-<slug>-s0 → PR → plan-<slug>   (squash merge)
      ├── plan-<slug>-s1 → PR → plan-<slug>   (squash merge)
      └── ...
plan-<slug> → final PR → main         ← at closeout (normal merge; squash if the repo settings or a branch rule allow no merge commit)
```

**`.plan/` must be tracked, and the plan branch must have an upstream.** Both
are load-bearing invariants, not tidiness. An untracked (or `.gitignore`d)
`.plan/` breaks the model in two ways at once: a stage whose only artifacts are
decisions or documentation produces nothing to commit, so it can never open the
PR that semantics 3–4 below require, and every stage depending on it deadlocks
on an unsatisfiable gate; and the whole decision record lives only in a working
directory that a `git clean` or a deleted worktree takes with it. A local-only
plan branch is the quieter version of the same failure — the preflight's fetch
and fast-forward both succeed and do nothing, forever. Bootstrap refuses to
scaffold into an ignored path and pushes the plan branch with an upstream;
every stage preflight re-checks both.

Seven frozen semantics:

1. **One branch per stage**, cut from the plan branch (`plan-<slug>`) — no
   exceptions. Uniformity keeps each unit reviewable in isolation and contains
   the classic failure where "one small commit" quietly becomes twenty commits
   of fixes bleeding into shared history.
2. **Commits are compulsory and incremental** — commit at logical units as the
   stage progresses, not a single commit at stage end. Every stage has
   something to commit: the ledger evidence and any frozen-decision amendment
   are tracked files, so even a decision-only stage lands a real commit and a
   real PR.
3. **A stage PR into the plan branch is compulsory** — the finish protocol
   creates it; it is never "offered" as optional.
4. **A stage cannot be closed (marked `done`) until its PR is merged** into
   the plan branch.
5. **After the merge, return to the clone and fast-forward** the plan branch
   before the session ends — the clone is already on it, so there is no
   checkout — and record the stage `done` in the ledger there: the `done`
   edit is committed on the plan branch after the merge, never on the stage
   branch, so a `done` row is always visible from a synced plan branch.
   A stage session runs this bookkeeping as two calls of
   `scripts/finish.py` (copied into each plan as `.plan/finish.py`):
   `pre-merge` before the merge question, `after-merge` once the PR has
   merged. Each prints one verdict — `OK`, `REPORT` or `STOP` — and the
   merge question, the merge and the teardown stay with the session.
6. **Merge type is fixed by position:** each stage PR is **squash-merged** into
   the plan branch (one clean commit per stage, no intra-stage churn on the plan
   branch); the final PR from the plan branch into `main` is a **normal
   (non-squash) merge**, so every stage lands on `main` as its own distinct
   commit and the as-built history survives — **when the repository allows a
   merge commit**. Bootstrap reads that from the repository's settings and
   branch rules (`scripts/final_merge.py`) and records it as the plan flag
   `final-merge: merge` \| `squash` \| `squash-rule` \| `unchecked`: `squash` where the
   settings allow no merge commit (the stage history then stays in the merged
   stage PRs), `squash-rule` where the settings allow one but a branch rule
   restricts the default branch to squash (a normal merge needs the rule's
   bypass),
   `unchecked` where the lookup failed (today's wording, with a note that the
   method was not checked). A repository allowing only rebase merges, or none,
   is a stop: bootstrap asks the person rather than guessing. Closeout words
   the final PR body's merge line from the recorded flag and never from a fixed
   rule. **Under `merge`, this is the one rule the plan
   cannot enforce**, because it is the one merge no session performs: the
   person merging gets the repo's default merge button, and a default of
   "Squash and merge" collapses every stage into one commit on `main` while
   still looking like a clean, successful merge. Set the repo's default to
   "Create a merge commit" when the plan is set up — that is the only real
   control; closeout naming the merge type in the PR body is a reminder.
7. **One worktree per stage, and the clone never leaves the plan branch.** A
   stage branch is checked out only in its own sibling worktree
   (`../<repo>-s<N>`); the main clone stays parked on `plan-<slug>` for the
   life of the plan. See *Worktree-per-stage* below.

Also: **flat branch names** (`plan-<slug>-s3`, not `plan/<slug>/s3`) — git
refs can't nest a branch under an existing branch name. And **push freely,
offer merges**: stage and plan branches are feature branches — the agent
creates and **pushes** them without asking, and **opens** the stage PR into
the plan branch as part of the compulsory finish protocol, but **offers** the
merge for your OK — it never merges without your OK, never pushes to `main`,
and the final PR to `main` is always yours to merge.

**The one carve-out: `merge: auto`.** A plan that sets `merge: auto` on its
plan-flags line (see *Flag heuristics*) has given that OK **in advance, for
stage PRs only** — so under `auto` the session squash-merges its own stage PR
into the plan branch once the sibling re-sync check has run and every required
check is green, and continues to the `done` write and teardown without
stopping. Nothing else loosens: the merge is still a squash, the re-sync rule
still applies, and a merge that GitHub refuses (a red or missing check, a
branch-protection rule the plan branch carries) is **not** retried or forced —
the session leaves the row `doing`, reports the refusal and why, and ends; the
next preflight completes the bookkeeping once a person merges it, exactly as
when a merge is declined today. **The plan→main PR is manual in every mode.**
`merge` is never read at closeout, and no value of it — nor any future flag —
creates a path that merges into `main` without a person's explicit OK. That is
the one human gate that survives even a fully unattended plan.

**A plan that changes several repositories** keeps the same model in each
one. The plan and its ledger live in the home repository. Each other
repository has a `## Repositories` row in `PLAN.md`, its own `plan-<slug>`
(made only by bootstrap) and its clone beside the home clone as
`../<name>`. A stage whose `repo` cell names that row gets its branch from
that repository's `origin/plan-<slug>`, its worktree at
`../<name>-<slug>-s<N>` and its PR into that repository's plan branch. Its
ledger writes are committed directly on the home `plan-<slug>`, and the home
ledger's `## Stage locations` records where it lives. The shared
`scripts/multi_repo.py` does the start and keeps that record. The template
`protocol-other-repository.md` has the full rule, and
`/plan-close` opens one plan→default PR per repository it touched, home last.

### Worktree-per-stage

**The clone holds the plan; worktrees hold the work.** The main clone is
permanently parked on `plan-<slug>` — that is the only branch ever checked out
there. Every stage branch lives in its own sibling worktree, created from the
plan branch tip:

```
~/src/
  hive/        ← main clone, always on plan-<slug>, holds .plan/
  hive-s1/     ← worktree, branch plan-<slug>-s1
  hive-s3/     ← worktree, branch plan-<slug>-s3   (concurrent)
```

This is fixed, not a choice — the same register as branch-per-stage. Three
things follow from it, and they are why it is worth a frozen semantic rather
than a suggestion:

- **The ledger is always readable and always writable.** Because the clone
  never moves off the plan branch, `.plan/` there is the synced plan-branch
  copy at every moment. The `done` write (finish step 5) is a commit in the
  clone that needs no checkout and cannot disturb an in-flight stage.
- **Concurrency stops contending for `HEAD`.** *Parallel stages* above makes
  concurrent sessions semantically safe; separate working trees are what make
  them physically possible. Two sessions in one directory fight over the
  checkout no matter how correct the merge rules are.
- **Provisioning prefers the harness, falls back to git.** Use the harness's
  native worktree mechanism when there is one (Claude Code's `EnterWorktree`,
  or `superpowers:using-git-worktrees` when installed) — but only when it
  honors the exact branch and path names above (the template `PLAN.md` owns
  the full rule); otherwise `git worktree add`. What it must **never** do is
  degrade to checking the
  stage branch out in the clone — if the harness refuses to work outside its
  original directory, the honest move is to stop and hand the operator the
  path to relaunch in.

Two honest costs, named where they bite rather than discovered later. A fresh
worktree contains only tracked files, so untracked local setup a stage needs
(`.env`, local config, build caches, `node_modules`) is not there — copy what
the stage needs and note it in the ledger. And a worktree is a real directory
that outlives a crashed session, so teardown is part of the protocol: after
the merge, a clean and fully-pushed worktree is removed along with its merged
branch, while anything uncommitted, unpushed, or stashed is left alone and
reported. Preflight reports orphans; closeout gates on any that survive —
removing the ones that are merged and fully pushed, and refusing to close
while one holds work git cannot recover (see *Closeout*).

**Preflight & sync — verify git state before trusting the ledger.** The
ledger is canonical, but only after it's proven fresh: every stage session
and the closeout start with a preflight block, defined once in the template
`PLAN.md`'s operating protocol — confirm `.plan/` is tracked and the plan
branch has an upstream, fetch, fast-forward the plan branch (holds
under both squash-merge and merge-commit remotes), require a clean tree in
both the clone and this worktree, apply the **two-tree rule** to HEAD (the
clone on the plan branch, the stage on its own worktree), and reconcile the
ledger rows against actual branch, PR, and worktree state. One state is
self-healing (a `doing` row whose PR merged remotely gets its `done`
recorded); one is expected under concurrency (another
stage's in-flight branch — reported, not fatal, see *Parallel stages*);
everything else is drift, and the preflight **reports and stops** — it never
auto-stashes, resets, or deletes branches. A stage session runs it as one
call, `scripts/preflight.py` (copied into each plan as `.plan/preflight.py`),
which prints one verdict — `OK`, `REPORT` or `STOP` — and then the ledger
slice; acting on the verdict stays with the session.

**Decisions in force.** At the start of each stage the session is shown the
decisions-document entries whose `Paths:` overlap the stage file's
`## Artifacts`, and `BRIEF.md`'s stamp is checked against `PLAN.md`; the
template `PLAN.md`'s protocol defines both.

## Drift — the scope referee

Plans drift, and some drift is the plan doing its job: a stage finds work
nobody could have planned. What hurts is a plan that becomes a different
plan one reasonable step at a time — a review that starts implementing, a
proof of concept that turns into the production build, a direction change
carried on under the old Outcome. The check is about **kind, not amount**:
there is no threshold and no count.

It fires at one moment only: **when a stage is added** after the scaffold
commit, by anyone. A fresh-context subagent — the **scope referee** — sees the
plan's Outcome and Out of scope, the new stage with its reason, and the
earlier additions, and nothing of the session that wants the stage, so it has
no stake in the work so far. Its verdicts: **grows** (add it, silently),
**losing shape** (add it, one line to the user suggesting a re-plan), or
**different plan** (stop and offer: carry on, re-plan, close this plan as
a milestone and start a new one, or leave the stage out and record the work
as parked work). Before that choice the session shows the stage's `Impact:`
(Required, Worthwhile now or Can be deferred) and `Cost:` (the top of its
estimate range; undoing it later is extra). Both are for the user and never
reach the referee. The user always decides; a session running unattended
never adds a stage at all. The template `protocol-add-stage.md` defines
the inputs, the record line in the ledger and each verdict's handling, and
the session-start hook points every session of a plan that carries that
section at it.

**Inside a running stage** the referee sees nothing, because a stage that
keeps going adds no stage — the proof of concept that becomes the production
build. Two things cover it. A stage's **Acceptance is its stop line**: once
its checks pass, more of the same work is a new stage, through the referee
like any other, and every stage file has the session read the Outcome and
Out of scope before it starts. After the fact, the finish protocol records an
**`Artifacts check:` line** — `scripts/artifacts_check.py` compares the files
the stage changed with the paths its `## Artifacts` names, leaving out test
files and files another stage of the plan names — and the final
review judges each `outside` line. It is a record, never a gate: touching an
unlisted file is routine, and a proof of concept can become production inside
its declared files. Both live in the templates, so a plan scaffolded before
them carries neither.

**Only the full check is evidence.** A stage's `## Acceptance` may carry an
optional `Quick check:` line — a fast command to run after each step — above
its checks labeled `Full check:`. The ledger records the full check's output
alone, a quick check never counts as passing the stage, and the final review
ignores quick checks. A stage with no quick check keeps its checks unlabeled
and behaves exactly as before.

The cheapest drift is the one prevented at bootstrap: an idea too vague to
state its Done checks, whose checks name nothing observable, or whose
Outcome has no edge ("exhaustive", "etc." with no list of what is in) is
scaffolded as a **discovery plan** by default — its Outcome a decision, its
Out of scope `Building <subject> — that is the next plan.`, so the referee
has a written boundary to judge by. A build plan from such requirements is
never refused, but it needs the user's reason, recorded as a frozen
decision with the drift risk (`/plan-stages`, step 2).

**Stages park work; no stage files an issue.** Work a stage finds and will
not do — a follow-up, a stage left out, a shortcut that needs its own ticket
— goes in one list, `.plan/PARKED.md`. Each stage adds self-contained
entries with `.plan/parked.py` (never by hand, so none lands under the
proposed issue set) in the same plan-branch commit that records it `done`,
never editing another stage's entry (a suspected duplicate is a new entry marked
`Duplicates:`), so stages running side by side never conflict. The final
review proposes the issue set from the whole list, and closeout files it in
one batch after a person's yes. A `run: to-end` run queues that set for
its final ask, and the merge yes files it (above). The template `PLAN.md`'s
*Scope discipline* and finish step 5 define the mechanics; a plan scaffolded before
`PARKED.md` keeps follow-ups in its notes blocks, as before.

## The final review stage

`SF` is the one stage exempt from the read-scope rule: on its first pass it
reads the *entire* ledger — every note, gotcha, shortcut, and known gap — and
`PLAN.md` › Requirements › Out of scope, and sweeps for stragglers. A redo
after a fix reads only the plan file, the first pass's loose-end list with
outcomes, the notes of the `Fix:` stages added since, and any stage whose notes
are missing from the first pass's coverage record or changed since the commit
it records (`git diff` of the ledger against it). Crucially, **it
catalogs; it never implements, and it never adds a stage** — bar one capped
exception below, and the one fix round of a `run: to-end` plan. It also lists every stage whose `## Artifacts` name a risk
path ([`risk-paths.md`](references/risk-paths.md)) and checks that its ledger
evidence includes a command and output aimed at that risk; a stage with none is
a loose end, read on a redo by the same rule as above. Each finding becomes
exactly one outcome:

- **Parked** — work that belongs in its own ticket or a later plan of the
  programme (the programme index `PROGRAMME.md` names it): `SF` appends it to
  `.plan/PARKED.md` as a self-contained entry, beside what earlier stages
  parked. A wait measured in days (never a stage) is a **dated follow-up**,
  parked the same way: its entry states the date, the exact check, the pass
  condition (with the basis for its threshold) and the action on failure.
  Nothing is scheduled, and `SF` files nothing in any mode.
- **An explicit "accepted, won't fix"** — with a one-line reason, so the gap is a
  decision instead of a surprise.
- **Exception — a fix.** Never a feature: a fix names the requirement, failing
  Done check or regression it repairs, and needs the user present and saying
  yes, with its own verification. Fix stages are titled `Fix: …`, and `SF`'s
  ledger notes keep a `#### Fixes` list, the durable count. At most 3 per plan;
  a fourth fix is a hard stop in every mode. How it runs: `SF`'s PR lands what it
  found — the `Fix:` stage's index row placed before `SF` (via
  `scripts/renumber_stages.py`, so `SF` stays last), `SF`'s `depends` extended to
  it, and `SF`'s row set back to `todo` — so the catalogue of loose ends is
  kept. The fix runs as an ordinary stage, then `SF` re-runs from the top as a
  redo. Unattended, `SF` stops and asks: it records a block through *Recording a
  block* instead of adding the fix — except in a `run: to-end` plan, below.
- **Under `run: to-end` — one fix round.** A plan whose flags line carries
  `run: to-end` replaces the `Fix:` exception with one fix round, unattended
  included. `SF` reviews the whole diff and writes each finding to
  `.plan/findings.md`; `run_review.py fix-round` sorts them: **fixable** (a
  clear defect inside the run's own files) or **raise-only** (anything
  predating the plan, design or taste, a changed default, a critical area, a
  file the run did not change). The fixable ones go to one round by a cheaper
  model; more of them than the rework limit (5) means no fix at all and a
  "needs rework" raise. After the round, `run_review.py fix-check` voids it —
  revert it and raise "needs rework" — when its diff touches a file outside
  the run or a frozen critical path. A second review then reads the fixes and
  the code they touch while the scripts re-run every check; it only raises, and
  `run_review.py second-review` refuses it if it changed anything but
  `.plan/findings.md`. Each finding ends with an `Outcome:` line, `fixed` or
  `raised`, and the run review's findings section lists them. Cold-read misses
  `SF` finds in the run review are fixes in this same round, counted against
  the same limit. No `Fix:` stage is added, and a plan without `run: to-end` is
  unchanged.

Its acceptance check: every loose end in the notes has exactly one of these
outcomes (a finding fixed in the round counts as resolved).

**It also owns what outlives `.plan/`.** Closeout deletes the plan, so `SF`
decides what survives it:

- **Decision triage at close.** For every frozen decision, propose one
  outcome — drop it, a `DECISIONS.md` entry, or an ADR — and write the
  approved ones, into the repo's existing decisions document or ADR folder
  when it has one. The keep rule, entry shape and ADR shape are in
  [`decisions-format.md`](references/decisions-format.md). Attended, the
  whole list is approved in one batch. Unattended, `SF` applies its own
  proposals and `/plan-close` lists them in the plan→main PR body, so merging
  that PR is the approval.
- **Parked work analysis.** One subagent, on `SF`'s own model and effort,
  reads every `.plan/PARKED.md` entry and rewrites the file's proposed issue
  set from scratch: each proposed issue lists the entries it absorbs, their
  shared cause and its links (parent and sub-issue, or relates); a parent
  carries its design in full; a cluster that is a plan's worth of work
  becomes a tracking issue for a later plan, with its draft `/plan-stages`
  outcome line; and a cause in the plan's own shape goes to the closeout
  Lessons. Findings are not issues: 100 entries may become 2 issues or 200.
- **Docs and pointer.** Update the README (or the changed module's own doc)
  and add the pointer line to the decisions file in the repo's `CLAUDE.md` or
  `AGENTS.md`, by script under `run: to-end`.
- **Cold-reader check.** Read the updated docs as someone who never saw the
  plan, and fix what they could not follow.

All four are written **only on a clean pass**: a run that adds a fix writes none
of them, and the redo does. The `run: to-end` fix round adds no stage, so its
pass writes them after the second review. These are documentation writes, not product code, so
"catalogs, never implements" still holds, bar the `run: to-end` fix round. `SF`
stays `gate: auto` by default, though an unattended run stops and asks when it
finds a fix, unless the plan runs to the end.

## Closeout

Closeout refuses to run until every ledger row is `done` or `skipped` (including
stages the review spawned) **and** no stage PR into the plan branch remains
open or unmerged — a `done` row alone is not enough; the preflight's
reconcile runs first and treats that mismatch as a gate failure. Then it:
presents the final review's proposed issue set once and, with a person
present, files it in one `create-issue` batch after their yes, recording
where each `PARKED.md` entry went (unattended, it files nothing and the PR
body shows the set as proposed, not applied); distills `PLAN.md` + the ledger into the
final PR body so the *why* and the as-built story survive on `main`; deletes
`.plan/` as the last commit on the plan branch (nothing is lost — the full plan
history remains in git; `plan-dir: keep` instead moves it to `docs/plans/<slug>/`,
for a plan that doubles as documentation); and proposes the PR from `plan-<slug>` to
`main` for the human to review and merge.

**Partial close (`run: to-end` only).** A run to the end that stops on blocked
or critical rows leaves the plan open: the local driver's status file records
that only an explicit `/plan-close` closes it, and nothing starts closeout by
itself. That explicit, attended `/plan-close` may close the plan partially.
Its gate (`plan_run_local.py close-gate`) carries over each `blocked` row or
`.plan/BLOCKED.md` section, each `human`, `live` or unknown gate, and every
stage that waits on one: listed first, each becomes a `PARKED.md` entry
through `parked.py append` and its row is recorded `skipped` with a Result
starting `carried over`. The final review then runs over the done subset,
and closeout goes on as above, naming the plan partially closed and the
carried-over rows first. A stage still runnable or in flight is refused, and
a plan without `run: to-end` keeps the refusal above (`commands/plan-close.md`,
step 2).

When the plan belongs to a programme, closeout also removes the plan's own line
from `PROGRAMME.md` (the last plan removes the file), so the final PR carries
it and the next plan is always the first line left; it then offers to plan that
next plan, to be bootstrapped from `main` after the merge.

### Lessons at close

A retro written as a record is read by nobody. Closeout's lessons exist to
change the **next** plan, so they are short, blunt, and fed forward.

- **What.** Three to six one-line lessons in two groups, in this fixed
  layout, printed in the chat and copied as a `## Lessons` section into the
  final PR body:

  ```markdown
  ### Lessons from this plan

  🧭 **For you, next time**
  - <what happened, with its number> — <what to do differently>

  🔧 **For the plugin**
  - <what the plugin got wrong or lacked> — <what it should do>
  ```

  A group with nothing actionable reads `- nothing this time`.
- **Evidence only.** Each line comes from the plan's own record: the
  scaffold's `PLAN.md` against the final one (stages, requirements, frozen
  decisions), the `Added by` lines and their referee verdicts, skipped stages
  and their reasons, blocks and what they waited on, rows not verified,
  `SF`'s fixes, and closeout's usage report — estimates against actuals: a
  stage that ran far outside its range, or a plan total far off its
  estimate, is a lesson about sizing ("S3 took 6h against 1–2h — split a
  stage whose Steps name two components"). A plan with no estimates has no
  such line. A lesson with no evidence behind it is not written.
- **Tone rule.** Blunt, whatever register the user's assistant normally uses:
  no praise, no pleasantries, no "went well" lines, no softening. Each line
  names what happened and what to do differently; a line that is not an
  action is dropped. A flattering retro teaches nothing.
- **Fed forward.** The next `/plan-stages` in the same repository reads the
  last merged plan's `## Lessons` and checks the new requirements against the
  *For you* lines during the playback — that is where a lesson can still
  change something. Each *For the plugin* line is offered, attended and after
  the user's yes, as an issue in the plugin's repository, scrubbed of
  project detail. Lessons are for plans only: work done as a single ticket
  gets none.

**Stage worktrees are part of closeout's gate, under one rule in both modes.**
A surviving worktree whose branch matches `plan-<slug>-s*` means some stage
never finished its teardown. If that worktree's branch is merged into the plan
branch and it holds nothing unpushed, it is finished work and removal is safe:
interactive closeout offers to remove it, unattended closeout removes it.
Anything else — unpushed commits, an unmerged branch, work that is not
recoverable from git — stops closeout in both modes, with the path and what it
holds reported. An operator's unrelated worktree (any other branch) is none of
the plan's business and never blocks.

**Closeout runs unattended too** (`/plan-close --unattended`), and an
orchestrator can fire it once every stage is `done` or `skipped`, so a plan can go from
bootstrap to an open plan→main PR with exactly two human gates: a `gate: human`
stage, and the final merge. See *Unattended mode*.

## Anti-patterns this exists to prevent

- Restating decisions in prompts or stage files — copies drift; point at
  `PLAN.md`.
- One giant stage — blows context, can't resume; split it.
- Brainstorming everything — design ceremony on mechanical work; `direct` is the
  default.
- Subagents everywhere — session-per-stage already isolates context; reserve them
  for churn.
- Claiming done without evidence — the acceptance output must actually land in
  the ledger.
- Silent scope creep — "while I'm here…"; note it, spin a stage, move on.
- Editing decisions in two places — frozen decisions change in `PLAN.md` only.
- Skipping the dependency gate — building on an unbuilt prerequisite.
- Checking a stage branch out in the main clone — the clone is the plan's
  window; moving it hides the ledger and breaks every concurrent session.

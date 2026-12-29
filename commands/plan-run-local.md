---
description: Drive every remaining stage of a staged-rollout .plan/ to completion, running each one as a fresh session on this machine. Typed command only.
disable-model-invocation: true
argument-hint: (no arguments — drives the plan's runnable stages until a person is needed)
---

# /plan-run-local — drive the whole plan on this machine

**This is not the single-stage command.** `/plan-run-local` runs **every
remaining stage** of the plan, several side by side where `depends` allows,
each as its own fresh headless Claude Code session on this machine — not in
this session. This
session is the **orchestrator**: it starts a driver script in the background,
passes on its progress pings, and acts when the driver needs a person: it
offers each stage that needs one as a card, waits while they run it, and
carries on once the stage is done. To run
one stage yourself,
in this session, use **`/stage-run <N>`**; to run them in the cloud instead,
**`/plan-run-cloud`**.

## Launch hint

The orchestrator's recommended launch is defined **here, once**; the notice
below names the model and effort from this section (read it; do not
substitute a tier of your own):

> **model `sonnet`, effort `low`** — Sonnet-class at low effort.

The orchestrator starts a script, waits, passes on its progress lines, reads
one status line when it exits and asks about merges, so it needs no more than
that. Haiku was tried and is not
recommended: in an attended trial on a real plan it skipped the usage-limit
step without saying so (the driver started with no usage flags and the user
was not told the first stage ran unchecked), and the trial did not reach the
end announcement, so that step is untested on Haiku. See `DECISIONS.md`
(*Running stages*). This is a launch hint, not a gate: a session on anything
else may still run the plan, but in the desktop app the notice's question
offers to switch it first (see the paragraph after the notice).

Before doing anything else, run step 1's repo-root check on `.plan/PLAN.md`
and stop there if it fails: the notice below is shown only for a plan that
can run. Then run `driver next` (named after the notice; it starts nothing)
for the plan's own part of the notice, as *A plan that runs to the end* below
says, show this notice and stop for a yes/no answer:

> **This runs all remaining stages of the plan on this machine, one fresh
> session per stage, until nothing runnable is left or a stage needs you.**
> No stage runs in this session; this session waits, and answers you while
> it does.
>
> - **What it runs.** Stages whose `gate` is `auto`, absent or `local`, each
>   at the model and effort its stage index row books. A `human` or `live`
>   stage is never run by this session: once the automatic stages are done,
>   it offers each as a card (one `live` stage at a time) for you to run in
>   its own session, waits while you do, and carries on with whatever that
>   unlocks. A stage with an unknown gate is named, with no card. A plan with
>   `merge: manual` stops at every stage's merge; `merge: auto` runs
>   hands-off.
> - **Side by side.** Stages that do not depend on each other run at the
>   same time, each in its own worktree: two at first, and more only once
>   the stages already run show there is room in the usage limit. When one
>   stage needs you, nothing more starts, and the stages already running
>   finish before the run stops.
> - **Keep this session open and the machine awake.** The driver is a
>   background command of this session. You can ask how the plan is going at
>   any time, here or from your phone through Remote Control.
> - **Stopping early.** Say so here at any time: the stages already running
>   finish and merge as usual, nothing new starts, and the run ends.
> - **Progress pings.** On by default: a short notification as each stage
>   starts and finishes, and when the run waits for a usage reset (on your
>   phone when Remote Control is on); each wakes this session briefly.
> - **Stage sessions need their own login.** A session does not hand its
>   login to the commands it runs, so the driver checks
>   `claude auth status` first and stops if stage sessions would not be
>   logged in. On Windows, when a long-lived token is saved at user scope and
>   this session did not pass it on, the driver reads it from there for the
>   stage sessions only; it never prints or writes it.
>   `CLAUDE_STAGE_LAUNCHER` can name a wrapper that supplies a login instead.
> - **Permissions.** Stage sessions run in `auto` permission mode with
>   nobody to answer a prompt. If your organisation has turned auto mode
>   off, the driver stops each stage before it does any work and says so.
> - **Usage.** Every stage is a full session on your plan's usage; this
>   session costs little, so Sonnet at low effort is enough for it (the
>   *Launch hint* above names it). If this session is on something else,
>   the question below offers to switch it for you; without that option,
>   switch before you answer yes (`/model` in a terminal).
>   Stages side by side spend the usage limit faster. Before each stage the
>   driver checks the 5-hour and the weekly usage limits and holds a stage
>   that would likely run past one until it resets; a stage that gets close
>   to a limit while running wraps itself up (commit, push, handoff note) and
>   is run again after the reset. Waits of up to 6 hours happen on their
>   own, so they need the machine awake too.
> - **This machine's room.** Each stage is a full session with its own copy
>   of the code. The driver starts another stage beside running ones only
>   while there is free memory for it and fewer than half your cores' worth
>   are running; `CLAUDE_STAGE_MAX_PARALLEL` sets that cap (`1` runs stages
>   one at a time). A held start waits for a stage to end.
>
> Continue?

Proceed only on an explicit yes. On no, or anything short of a clear yes,
stop here — nothing has been touched yet.

**When this session is not on the Launch hint's model and effort** — heavier
or lighter, either one — and the switch tools of
[`references/self-switch.md`](../skills/staged-rollout/references/self-switch.md)
load, the yes/no is asked as that file's question instead (header `Switch`),
with three options: "Switch to Sonnet / low and run (Recommended)", "Run on
\<current model> / \<effort>", "Stop". The first switches as that file says
and then counts as the yes; the second is a yes as it stands; "Stop" is a
no. Name the current model and effort in the question so the mismatch is
not missed. When the session matches, or the tools do not load, the plain
yes/no stands.

**A plan that runs to the end** (`run: to-end` on its plan flags line) goes
past a stage that needs a person instead of stopping there, so the notice
alone is not the whole story. `driver next` reads the checked-out plan
branch: when the clone is not on it yet, offer step 1's checkout first. Use
four of its keys:

- **`run_to_end`** — `false`: show the notice as it is and skip the rest of
  this list. `true`: add under the notice that a blocked stage is set aside
  while the stages that do not depend on it carry on, that the driver merges
  the stage PRs itself once their checks pass, and that the run ends with one
  review page, `.plan/RUN-REVIEW.md`.
- **`notice`** — relay it as it is.
- **`critical.unclear`** — the stages the driver will not start, because it
  cannot tell that they are safe to run unattended. Name every one in the
  question itself, in words before its code and with its `why`, as left for a
  person: "The billing webhook stage (S4) is left for you: <why>. Continue?"
  An empty list adds nothing.
- **`tools`** — the commands the plan adds to the run's fixed list. With
  `problem` empty and `commands` not, name them in the notice, as approved
  earlier: every stage session may run them. With a `problem`, the list was
  never approved on this machine, or it changed since: relay the problem, and
  **before** the notice's question get it approved, in a turn of its own,
  exactly as
  [`references/run-tools.md`](../skills/staged-rollout/references/run-tools.md)
  says. When commands were added since the last approval, say which. Never
  approve it yourself, and never edit the list to make the problem go away.
  Without the approval the driver starts nothing.

When `driver next` refuses the plan flags instead (exit 2, naming the flag),
there is no question to ask: handle it as the `bad-plan-flag` row in step 6.

The driver is `${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/plan_run_local.py`,
called `driver` below (`python`, or `python3` where that is the
interpreter's name). It holds the loop, the refusals of
[`references/remote-driver.md`](../skills/staged-rollout/references/remote-driver.md)
that apply on this machine, the dead-run rule, and its settings; its
docstring is the authority on them. This command adds the orchestration
only. Work through these steps **in order**:

**Session title.** As soon as the plan and its remaining stages are
known, name this session as `${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/references/session-title.md`
says.

1. **Locate `.plan/`.** Find the `.plan/` directory at the repo root. If it
   is absent from the working tree, you may simply be on `main` while the
   plan lives on its branch: run `git fetch origin`, then look for `plan-*`
   branches, local first, then remote. Exactly one: offer to check it out,
   and the clone **stays** on it for the whole run. Two or more is a hard
   stop. None: tell the user to bootstrap one with
   `/plan-staged-rollout:plan-stages <idea>`.
   After `.plan/` or the single `plan-*` branch is found, check that
   `.plan/PLAN.md` exists at the repo root of that branch: in the working
   tree, or with `git show origin/<branch>:.plan/PLAN.md` when the branch is
   only remote. If it does not, stop before any notice or stage work and say
   which branch and path were checked, that the plan folder must be at the
   repo root by design, and to bootstrap one with
   `/plan-staged-rollout:plan-stages <idea>`. If the user passed a path to a
   `PLAN.md` elsewhere, say that location is not supported.

2. **Refuse a protected branch.** If the checked-out branch is `main`,
   `master`, `release`, `trunk`, `develop`, or the repository's default, stop.
   The driver refuses it too; saying so here costs nothing. The plan is the
   checked-out plan branch, never one picked from a list: on a protected
   branch the driver names the single `plan-*` branch to check out
   (`protected-branch`), or, when the clone holds several, stops and names
   them all (`several-plans`; `driver next` exits 2 with the same text).
   A stage branch (`plan-<slug>-s<N>`) never counts as a plan of its own.

3. **Push the plan branch.** The driver reads the ledger as pushed
   (`origin/<plan branch>`), because a stage's own push is the only
   completion signal. If the plan branch has unpushed commits, push them
   first. A working tree with uncommitted changes to `.plan/` is a hard stop:
   list them; never stash.

4. **Read the usage limit.** In the desktop app, call `get_usage`
   (`mcp__ccd_session_mgmt__get_usage`, deferred: load it with `ToolSearch`
   first). When its `plan.status` is `ok`, take the window labelled
   `5-hour limit` and the weekly window covering all models, and pass them
   to the driver, here and in step 5, as `--usage-percent <percentUsed>
   --usage-resets-at <resetsAt> --usage-weekly-percent <percentUsed>
   --usage-weekly-resets-at <resetsAt>`. This seeds the gate for the first
   stage only: after that, the driver reads both limits from each stage
   session's own output. A missing window leaves its pair of flags out. Any
   other status, or no such tool (a terminal), leaves all of them out; say so
   in one line, and the first stage starts unchecked. Never estimate the share from tokens. Read it again
   each time this command starts the driver.

   **Show what will run first:** `driver next` (with the usage flags). Name
   the stages in its `start_together` (the ones `run` starts side by side
   first), each with its model, effort and gate from its `runnable` row,
   the rest of `runnable` as starting once there is room, any gated stages
   it lists, and its `usage_gate.line` as it is: the shares, the reset and
   whether the first stage starts now or waits for the reset. When it gives a
   `usage_warning` (the weekly limit is high), relay it as it is, once; it
   never holds anything by itself. If it reports `complete`, skip to step 8.
   A `runnable` row with a `repo` value is a stage in another repository
   (a multi-repository plan): name it with that repository. The `command`
   that `next` shows for it lacks the `--add-dir`
   pair, which `run` adds once the stage's worktree exists.

   **A plan with other repositories.** When `.plan/PLAN.md` has a
   `## Repositories` table, `driver run` first checks every row: the sibling
   clone at `../<name>` is there and is a git repository, its `origin` URL
   matches the row, and it has `origin/plan-<slug>` after a fetch. It reports
   every problem in one `repo-check` stop and starts nothing. Each stage
   whose `repo` cell names a row is started through `multi_repo.py start`:
   the driver fast-forwards the home clone to `origin/<plan branch>`, lets
   `start` cut or resume the stage's branch and worktree in that clone
   (`../<name>-<slug>-s<N>`), commits the stage's `## Stage locations` row on
   the plan branch and pushes it, and only then launches the session — in
   the home clone, with `--add-dir <sibling clone> --add-dir <worktree>` so it
   can work there. The events line, the `driver status` row and any halt
   message name the repository and branch (`S0 started (sonnet, medium) in
   notify-client on plan-notify-hub-s0`), and a halt adds the stage's PR and
   its state as `gh` reports it, or says it could not be read.

5. **Start the driver** with the Bash tool, `run_in_background: true`:
   `driver run` with the usage flags from step 4 (or `driver run --resume
   S<N>[,S<M>…]`, step 6, with the usage read afresh). Never start a second
   driver while one runs; the driver refuses that too (`already-running`).

   **Bare `--resume`, only under `run: to-end`.** `driver run --resume` may
   be given with no stage: use it when an earlier driver of this run died or
   the run ended `run-blocked` and the user has cleared the blockers. Every
   unfinished stage whose stage branch holds commits is then set aside as a
   blocker rather than run over, unless a pull request into the plan branch
   has already landed that exact branch tip; name the stages the user wants picked up
   (`--resume S3`) to run those instead.

   **Override: `--ignore-usage-gate`.** Add it to `driver run` only when the
   user asks to start stages the usage gate would hold (most often after a
   `usage-held` stop, or a wait they judge too cautious), never on your own.
   The driver then starts those stages instead of waiting for the reset, and
   no stage of that run is told to wrap up near a limit; the machine's room
   still applies, and a stage that hits the limit is still waited out. The
   final STATUS line names once the stages it started past the gate; relay that part as it is.

   **Progress pings.** The driver appends one line per event to the file
   `driver next` names as `events_file` (step 4): a stage started, a stage
   finished, a wait for a usage reset. Earlier runs' lines stay in it, so
   **before** starting the driver count the lines it holds (`wc -l`; 0 when
   it does not exist yet) and keep `K`, that count plus 1: the first line
   not yet sent. After starting the driver, arm the `Monitor` tool
   (deferred: load it and `PushNotification` with `ToolSearch` first) with
   `timeout_ms: 1800000` on
   `tail -n +<K> -F "<events_file>"`.

   - **Each event:** send each line as it is, one `PushNotification` per
     line, and add the number of lines received to `K`. Do nothing else on
     that wake: no `driver status`, no other file. A ping reported as not
     sent is expected; say nothing about it.
   - **The monitor expires** while the driver runs: arm it again with the
     current `K`, so no line is lost or sent twice.
   - **The driver exits:** run `tail -n +<K> "<events_file>"` once, send any
     lines it prints the same way, stop the monitor (`TaskStop`) if it is
     still armed, do not arm it again, then do step 6.

   Where `Monitor` or `PushNotification` is not available, say so in one line
   and run without pings.

   Say in one line that the driver is running, which stages it starts with,
   and that the user can ask for progress at any time. Then end the turn: the
   session is woken by each event and when the driver exits. A wait for a
   usage reset happens inside the driver; only its event line wakes this
   session.

6. **When woken, read only the driver's last line,** `STATUS: <status> · <message>`.
   Never open a stage's log or transcript: this session's context stays
   flat for the whole plan. For a `stage-stopped`, `stage-dead` or
   `stage-background` stage the
   message already carries what the stage's session said last (`its
   session's last words: "…"`, at most 500 characters and ending in
   `… [shortened]` when the session wrote more, or that it left
   none): that is the account of what happened, and you relay it. With stages side by side, more than one may
   need a person: the line's status is the first one found, and each
   further one follows as ` · also <status>: <message>`. Handle each by its
   row below, in that order, and tell the user about all of them. The line
   may also end with a weekly-limit warning, or a note that the usage given
   in step 4 came from another login than the stages use; relay either as
   it is. Act on the status:

   | Status | What to do |
   |---|---|
   | `plan-complete` | Without `run: to-end`, step 8. Under `run: to-end` the driver has already run closeout itself (`/plan-close --unattended`), which opened the final PRs; the message says how it ended. When it finished, ask the run's final ask exactly as `plan-close.md` › *The run's final ask* says: one `Merge?` per repository, nothing else, queued posts only after that repository's yes. When it did not finish, report the message and point at `/plan-staged-rollout:plan-close`. Then step 8. |
   | `run-blocked` | Only under `run: to-end`: the driver carried on past one or more stages that need a person, and nothing more can run. Name each blocked stage from the message, then point at `.plan/RUN-REVIEW.md` on the plan branch (`git show origin/<plan branch>:.plan/RUN-REVIEW.md` reads it without touching the clone): it opens with the blockers, where to look for each, and the command that resumes the run. Offer no merge, neither a stage's nor the final `Merge?`: the plan stays open, and closing only what is done is an explicit `/plan-staged-rollout:plan-close` (a partial close), the user's call. When the user says the blockers are cleared, go back to step 4 and start the driver with `--resume` (step 5). Otherwise step 8. |
   | `gated` | Name each gated stage with its gate: `human` needs a person present, `live` changes a running system and a person chooses when, an unknown value means the index needs fixing. Then offer the cards and watch, as *Gated stages* below says. Step 8 only when no card is offered or the watch ends otherwise. |
   | `waiting` | Nothing is runnable; name the `doing` and `blocked` rows the rest waits on. Step 8. |
   | `stage-blocked` | Tell the user which stage blocked and the first line of its runbook (in the message); the full runbook is the stage's `.plan/BLOCKED.md` section or its ledger notes. **If the block is a merge the stage could not make** (a permission ask rule on `gh pr merge` denies it in a headless session), handle it as a merge below. A blocked `SF` describing a fix is the final review asking: the user runs `/stage-run SF` attended. Otherwise step 8. |
   | `stage-stopped` | The stage stopped short of `done` with no block, its row `doing` or its stage branch pushed: most often a `merge: auto` merge that GitHub or a permission rule refused, or a `merge: manual` stage stopping at its merge question with nobody to answer. Quote the stage's last words from the message, then handle it as a merge below, which decides from evidence whether merging or resuming comes first; with no open PR, offer the resume card below and step 8. |
   | `stage-dead` | Report it as the message says, quoting the stage's last words, with the stage's session id and log path from `driver status`. Never write the ledger or guess the outcome. Offer the resume card below. Step 8. |
   | `stage-background` | The stage's session ended while a command it had started in the background (a test run, a CI watch) was still running, so nothing recorded how the stage stands. Name the pending command from the message and quote the stage's last words. When the message says its stage branch is pushed, handle it as a merge below, which decides from evidence whether merging or resuming comes first; with no open PR, or nothing pushed, offer the resume card below and step 8. Never write the ledger or guess the outcome. |
   | `stage-limited` | A stage session ended on the usage limit, or wrapped itself up near the 5-hour or weekly limit, and the driver could not wait it out on its own: no reset time could be read, the reset is more than `CLAUDE_STAGE_MAX_WAIT_HOURS` away (most often the weekly limit), the stage hit or wrapped again right after a reset, or something changed during the wait, so a session cut off with uncommitted changes was not continued. A limit hit or wrap with a readable reset nearer than that never reaches you: the driver waits and runs the stage again, unless another stage has already stopped the run, which the message then says. Give the reset time the message names. When the user says to carry on after the reset, go back to step 4 and start the driver with `--resume`, naming every stage the line reports limited (`--resume S3,S4`): each stage's fresh session picks up where the cut-off one stopped. When the message names uncommitted work, say where it is and that a fresh session stops at it: the user commits it or removes it first, and you never remove it yourself. Otherwise step 8. |
   | `usage-held` | The usage gate held the next stage on the 5-hour or the weekly limit, and the latest reset among the limits holding it is more than `CLAUDE_STAGE_MAX_WAIT_HOURS` away, too long to wait for on its own. Report the gate's line from the message; a fresh `/plan-run-local` after the reset carries on, since the held stage never started. If the user wants it started now instead, start the driver again with `--ignore-usage-gate` (step 5). Step 8. |
   | `launch-mismatch` | The stage session started with a different permission mode, model or effort than asked, and was stopped before any work. For auto mode turned off by managed settings, give the two ways on: allow the stage's commands in the project's settings and set `CLAUDE_STAGE_PERMISSION_MODE=manual` (or `dontAsk`), or run the stages yourself with `/stage-run <N>`. When the message names `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB`, say it is set in the environment this session started from and forces every stage into Manual; whether to change it is the user's call. Never try to get around the setting. Step 8. |
   | `stop-requested` | The user asked to stop (step 7) and the driver did: the stages in flight ran to their end and nothing new started. Handle every other status in the line by its own row, but wherever this one stands in it, start the driver again only when the user asks. Under `run: to-end` closeout did not run, so ask no `Merge?` for the final PRs. A fresh `/plan-run-local` carries on from here. Step 8. |
   | `driver-hung` | The driver's own watchdog found its main loop stuck past the stale limit (5 minutes with no heartbeat), stopped every stage session in flight and exited. Report the step the message names it was on. Never write the ledger or guess how a stopped stage ended: `driver status` shows each stage's state and log path. A fresh `/plan-run-local` carries on; it refuses with `stage-session-alive` if that session would not stop. Step 8. |
   | `git-timeout` | A git command (most often the fetch before each stage) gave no answer within its time limit. Report the command and the step it names; usually the network or the remote is down. Stages that were in flight ran to their end without the driver reading their result, and the message names them: never guess how they ended; `driver status` shows each one's log. A fresh `/plan-run-local` carries on once git answers again. Step 8. |
   | `stage-session-alive` | One or more stage sessions started by an earlier driver are still running, so nothing was started. Name each stage and its log path from the message. The driver reports those sessions and leaves them running. Letting them end or stopping them is the user's call, then a fresh `/plan-run-local`. If a log has stopped growing, the process id may belong to another program now: say so, and never stop a process on that guess. Step 8. |
   | no `STATUS:` line | The driver exited without a status: a crash, or the process was stopped. Report that it ended without a status, with the last lines of its output, and point at `driver status` and the stage's log. Never guess the outcome or write the ledger. `driver status` may read `running` for up to 5 minutes after the exit; its background command has ended, so nothing is running these stages. Step 8. |
   | `repo-check` | A multi-repository plan's sibling clones are not ready, so no stage started. Report every problem the message lists, as it is: a missing clone, a folder that is not a git repository, an `origin` that does not match the plan's row, or a clone without `origin/plan-<slug>` (bootstrap creates it). Fixing them is the user's call; a fresh `/plan-run-local` checks again. Step 8. |
   | `stage-location` | A stage in another repository could not be placed: its worktree path is taken by something else, its branch cannot be cut or resumed, or its location row could not be committed or pushed on the plan branch. Report the message as it is; the stage never started. Step 8. |
   | `issue-check` | The plan was built from a batch of issues, and the driver could not check them before the first stage: an issue could not be read, or, in a plan without `run: to-end`, an issue's AI prompt changed after its snapshot was taken. No stage was started. Report the message as it is. An unreadable issue is usually `gh`'s login or the network; a changed one needs the user to approve the new prompt (build the stage again from the issue) or drop the stage. Never edit a snapshot to make the check pass. Step 8. |
   | `bad-plan-flag` | The plan flags line carries a `run` value the driver refuses: one that is neither `to-end` nor `watch`, or `run: to-end` without `merge: auto`. No stage was started. Name the flag and what the message says is wrong with it, and stop: which value the plan should carry is the user's call, so never edit the line yourself. A fresh `/plan-run-local` carries on once the corrected line is pushed. Step 8. |
   | `tools-unapproved` | Only under `run: to-end`: the plan's extra commands (`.plan/RUN-TOOLS.md`) were not approved on this machine, are no longer the ones approved, or hold a command that is refused. No stage was started. Say what the message says changed, then ask for the approval as the `tools` key above describes; on a yes, go back to step 4 and start the driver again, with the same `--resume` if it had one. On a change the user did not make, say so plainly: a session may have written it. Otherwise step 8. |
   | `several-plans` | The clone is on a protected branch and holds several `plan-*` branches. Name them as the message does and tell the user to `git switch` to the one to run, then run `/plan-run-local` again. Step 8. |
   | anything else | `not-logged-in`, `launcher-missing`, `version-too-old`, `bad-setting`, `bad-index`, `no-plan`, `protected-branch`, `branch-changed`, `already-running`: report the message as it is, with the fix it names. Step 8. |

   **A merge the stage could not make.** Look for the stage's open pull
   request into the plan branch (`gh pr list --base <plan branch> --state open`;
   for a stage in another repository, add `--repo <owner>/<repo>` from that
   repository's row, since its PR lives there).
   If there is one, decide which answer to recommend **from evidence, never
   by default**: a stage stops at its merge on purpose only when it
   finished and nobody was there to merge (most often `merge: manual`, or a
   permission rule refusing the merge); a refused `merge: auto` merge may
   just as well mean conflicts or red checks, which only the stage's own
   session can fix. Read `gh pr view <N> --json mergeable,statusCheckRollup`
   (with the same `--repo` as above). The stage **finished and only its
   merge is missing** when all three hold: every check has passed (none
   failing or still running), `mergeable` is not `CONFLICTING`, and the
   last words in the message report the work done or a merge question, not
   a failure, unfinished work or another open question. The open PR itself
   is part of that evidence: the finish protocol opens it only after the
   Acceptance evidence is recorded. Then show the PR with the stage's last
   words and what the checks show, and ask (`AskUserQuestion`, header
   `Merge?`, naming the stage in words before its code) with three
   options. When the evidence holds, in this order: **merge and continue**
   (recommended); **resume in a new session**, which offers the resume
   card below; **not yet**. When any part of it fails or cannot be read,
   or the message has no last words, recommend **resume in a new session**
   first, say in one line which part failed, then merge and continue, then
   not yet; with `mergeable` `CONFLICTING`, leave merge out. The resume
   option's label names a new session, never "run it myself". Never tell
   the user the outcome is unknown when the message carries last words. On
   merge, run `gh pr merge <N> --squash --delete-branch` as its own command,
   where the user's own rule prompts them, then go back to step 5 with
   `--resume S<N>`: the stage's preflight sees the merged PR and records the
   row `done`. Where the stage also left a `.plan/BLOCKED.md` section, tell
   the user to delete it once the row reads `done`: this session never
   writes that file, and `plan-close` refuses while it is there. On
   resume, offer the resume card below and go to step 8. On not yet,
   report and go to step 8.

   **Resume a stage in a new session.** Offer it as a card, never as "run
   it myself" or "in here": a stage runs in a fresh session (the
   fresh-session rule at the top of `stage-run.md`), and this session has
   usually bootstrapped the plan. Propose it with `start_session` as
   *Desktop-app chips* in
   `${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/references/next-stage-cards.md`
   describe for a `start_session` card (title `Resume S<N>: <stage name>`, prompt
   `/plan-staged-rollout:stage-run <N>`, no `--unattended`), and say in one
   line that clicking the card starts the stage in its own session, where
   the user watches it and answers its questions: its preflight picks up
   the pushed stage branch and open PR. Where `start_session` is not
   available, give that typed command for a new session instead. Never
   start the driver for that stage while the card's session may run.

   **Gated stages: cards, then watch.** When `gated` leaves stages for a
   person, this session guides them rather than only naming them. Take the
   gated rows whose gate is `human`, `live` or `local` and whose `depends`
   are all `done` or `skipped` (`driver next` lists them under `gated`; a
   stage still waiting on another has no card yet). Offer one card for each,
   plus **at most one** `live` stage, the first in index order: two `live`
   stages never run together, and the next one gets its card when this one
   is done. A row with an unknown gate gets no card. Propose each with
   `start_session` as the same *Desktop-app chips* describe for a
   `start_session` card, with title `Run stage <N> of plan-<slug>`, prompt
   `/plan-staged-rollout:stage-run <N>` (no `--unattended`), and the stage's
   model and effort from its stage index row. Say in one line which card is
   which and that clicking one starts that stage in its own session, where
   the user watches it and answers its questions. Where `start_session` is
   not available, print the typed command for each instead.

   Then start `driver watch` (the clone's `--repo`) with the Bash tool,
   `run_in_background: true`, and end the turn: it polls the pushed plan
   every minute with no model involved, and its one line wakes this session.
   Never start `driver run` while it waits. Read only its last line,
   `WATCH: <reason> · <message>`:

   | Reason | What to do |
   |---|---|
   | `done` | A stage the user ran is `done` or `skipped`. Say so in one line, then go back to step 4 with a fresh usage reading: `driver next` shows what that unlocked, `driver run` runs it, and the next gated stages get their cards when the driver reports `gated` again. |
   | `blocked` | A stage the user ran ended blocked. Handle it as `stage-blocked` above. Step 8. |
   | `timeout` | Nothing ended in the watch's time limit. Start `driver watch` again, once; after a second `timeout` in a row, say the plan is waiting on the user and go to step 8. |
   | `complete` or `nothing-to-watch` | Run `driver next` and handle what it shows: `complete` is step 8; with only blocked stages left, say so and go to step 8. |

   If the user says to stop while the watch runs, stop it (`TaskStop`) and go
   to step 8. A card the user never clicked stays a card; it is not started
   by this session.

   **Several stages stopped at a merge.** Stage PRs merge into the plan
   branch one at a time (the `staged-rollout` skill's *Parallel stages*):
   whoever merges second first syncs the plan branch into its stage branch
   and runs its acceptance check again, and only that stage's session can do
   that. So offer **one** merge per wake, the oldest open PR, and never merge
   a second PR straight after it. Then go back to step 5 with `--resume`
   naming the merged stage **and** every other stage that stopped at its
   merge (`--resume S2,S3`): the merged one's preflight records `done`, and
   each of the others re-syncs and re-checks in a fresh session, merging
   under `merge: auto` or stopping at its merge again for the next wake.

   Every status reaches the user's phone through Remote Control's push when
   that is on; write the message so it stands on its own there.

7. **While the driver runs,** answer a progress question from `driver status`
   alone: the stages finished with their outcome, model and effort, every
   stage in flight, and the gate's last line (beside stages in flight it
   says whether the next one starts or waits for one to end). A stage
   waiting for a usage reset shows as waiting until a named time, and starts
   then on its own. When `driver status` opens with **Driver gone**, the
   driver crashed or was stopped without a `STATUS:` line. Say so with the
   last-update time it names and whether each stage session it lists is
   still running, and handle
   it as the no-`STATUS:` row in step 6. Never tell the user the run is
   still going.

   **When the user asks to stop the run,** run `driver stop` (the clone's
   `--repo`) once and relay the line it prints: the stages in flight run to
   their end and merge as usual, nothing new starts, and a wait for a usage
   reset ends within a minute or so. Then end the turn; the driver's exit
   wakes this session with `stop-requested` (step 6). Never stop the driver's
   background command instead (`TaskStop` or a kill): a stage session runs on
   without it, and nothing reads how it ended. `driver stop` never cuts a
   stage off mid-work; if that is what the user wants, say it does not do
   that. Exit 1 means no driver is running: say so, and handle a run that
   ended without a status as the no-`STATUS:` row in step 6. A request cannot
   be taken back; to carry on, start the driver again once it has exited.

8. **End announcement.** State every stage this run finished and its outcome
   (the ones the user ran from a card included), every stage left and why
   (gated, blocked, waiting, or not reached), and the exact command for each: `/stage-run <N>` for one stage, a fresh
   `/plan-run-local` to carry on. When every stage is `done` or `skipped`,
   say so and point at closeout — the typed command
   **`/plan-staged-rollout:plan-close`** — with the launch hint `plan-close.md`
   defines (*Launch hint*: recommended model and effort); this command does
   not run closeout itself. It never opens or merges the plan→main pull
   request: that stays a person's action, always.

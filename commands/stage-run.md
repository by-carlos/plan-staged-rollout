---
description: Execute one stage of a staged-rollout .plan/, in this session. Use when the user says "run stage 2", "run the next stage", or "do the review stage".
argument-hint: <stage number, or f for the review stage> [--unattended [--runner local]]
---

# /stage-run — execute one stage

Run a single stage of an existing `.plan/`, in this session. This command is a **thin wrapper**:
the operating protocol lives in the project's own `.plan/PLAN.md`, so a `.plan/`
works standalone via the one-line prompt "Follow the instructions in
`.plan/stage-N-<slug>.md`". Do **not** restate or duplicate that protocol here —
locate the stage, defer to `PLAN.md`, and add only the ergonomics below.

Stage to run: **$ARGUMENTS**

If `$ARGUMENTS` carries the token **`--unattended`**, this session has nobody
to answer it — it was launched by an unattended runner, or the user is
walking away. The token selects **declared default over ask**, never "proceed
anyway". Strip it before resolving the stage, and honour it in steps 3, 5 and 6
below: a `gate: human`, `gate: local` or `gate: live` stage is never started (nor is a stage
whose `gate` is any other value than `auto`), and every question the protocol
would put to a person either has a declared default on `PLAN.md`'s plan flags
line (`merge`) or becomes `blocked` + runbook (the `staged-rollout` skill,
*Unattended mode*, classifies each one; `PLAN.md`'s *Recording a block* says
where that runbook is committed). Without the token, nothing changes —
every gate and offer below works exactly as it always has.

Under `--unattended`, a session that may run only listed commands refuses
anything else. Read each environment variable as a command of its own
(`printenv CLAUDE_EFFORT`, `printenv CLAUDE_CODE_REMOTE`, `printenv
PSR_DRIVER_MERGES`): never several names in one, never chained to another
command. **A refused command is not by itself a stop:** run its parts one at
a time, or read the files with the file tools, and stop only when a step the
protocol needs is itself refused.

**In a run to the end, the stage worktree has one place.** For a stage in the
home repository, `/plan-run-local`'s driver opens `../<repo>-s<N>` to this
session before it starts, so the folder may already be there, empty. That is
expected, not an orphan: leave it, and `git worktree add` the stage branch at
exactly that path (`PLAN.md` step 4).
A command aimed at a folder that was not opened is refused, so never make the
worktree elsewhere. To work there, `cd` into it as a command of its own, or use
`git -C`: a chain such as `cd <worktree> && git commit …` can be refused.

**Under `--unattended`, never end the turn while a command this session
started in the background is still running.** Ending the turn can end the
session: the command is killed, and the stage is left with no outcome. Wait
for test runs, gates and PR checks, and read their result, before you merge,
write the ledger or record a block:

- **Run it in the foreground,** with the Bash tool's `timeout` at its
  10-minute limit (`600000`).
- **A longer wait is taken in pieces of at most 9 minutes, in this same
  turn,** as many as it needs, each its own command:
  `python3 -c "import time; time.sleep(540)"`. For PR checks, run
  `gh pr checks <PR>` after each piece until none is pending. For anything
  else, start the command in the background, repeat the piece until the notice
  that it completed arrives, and read its output. Shorter pieces are fine;
  longer ones are not, because `/plan-run-local` stops a session that is
  silent for 15 minutes.
- **A command that will not end by itself** (a dev server, a watch build) is
  stopped before the turn ends. One that hangs is stopped and recorded as a
  block.
- **A usage-limit reset is never waited out here:** step 6 says what to do.

An attended session keeps running long commands in the background and being
woken when they end.

A second token, **`--runner local`**, comes only after `--unattended`: the
session was launched by `/plan-run-local`'s driver, a process on this same
machine. Strip it too. It changes exactly one thing, in step 3's gate check:
a `gate: local` stage is started, because `local` means never *by a driver
that could be running anywhere but the local machine*, and this one cannot.
That holds even where the plan's own `.plan/PLAN.md` is an older copy whose
unattended rule names `local` among the refused gates. Everything else under
`--unattended` stands, `human`, `live` and unknown gates included; in a cloud
session (`CLAUDE_CODE_REMOTE` is `true`) the token is ignored.

**A stage runs in a fresh session.** If this session has already run another
stage or bootstrapped the plan — which is what happens when a desktop-app chip
is opened with **Fix in this session**, dropping the prompt into the finishing
stage's session — do not start: say the stage needs a fresh session and point
at the chip's **Start locally** or the command below. Earlier conversation
that did neither is fine, and so is a weight-check stop of this same stage
followed by **go** (step 3).

**Name a stage in words when you talk to the user.** In every question,
dialog, report and end announcement, give the stage's name from its
stage-index cell first and its code after it: "the login form stage (S3)",
never a bare `S3`. A user switching between sessions reads it cold, and some
setups refuse a dialog that carries a bare code.

Work through these steps **in order**:

1. **Locate `.plan/`.** Find the `.plan/` directory at the repo root. If it
   is absent from the working tree, do **not** conclude there is no plan —
   you may simply be on `main` while the plan lives on its branch. Run
   `git fetch origin`, then look for `plan-*` branches: local first, then
   remote. If a plan branch exists, offer to check it out (that makes
   `.plan/` appear) and continue from there — the clone then **stays** on the
   plan branch for the life of the plan, because stage work happens in
   per-stage worktrees, never in the clone (`PLAN.md`, protocol step 4).
   **One plan per clone:** the plan is the checked-out branch. When two or
   more `plan-*` branches exist (local or on `origin`) and none is checked
   out, ask which one to check out, listing them all — never pick one
   yourself.
   Only when no plan branch exists
   anywhere, stop and tell the user to bootstrap one with the typed command
   `/plan-staged-rollout:plan-stages <idea>`.
   After `.plan/` or the single `plan-*` branch is found, check that
   `.plan/PLAN.md` exists at the repo root of that branch: in the working
   tree, or with `git show origin/<branch>:.plan/PLAN.md` when the branch is
   only remote. If it does not, stop before any notice or stage work and say
   which branch and path were checked, that the plan folder must be at the
   repo root by design, and to bootstrap one with
   `/plan-staged-rollout:plan-stages <idea>`. If the user passed a path to a
   `PLAN.md` elsewhere, say that location is not supported.
   **Unattended**, the checkout is the declared default when exactly one
   `plan-*` branch matches, so take it without asking; two or more is a hard
   stop, because there is no way to guess which plan was meant.
   Then resolve `$ARGUMENTS` to the stage file `.plan/stage-<N>-<slug>.md` by
   matching the leading `stage-<$ARGUMENTS>-` token — a digit (with its letter suffix,
   if any, as in `12b`) for an implementation stage, or `f` for the final review stage
   (`stage-f-review.md`). If nothing matches, stop and list the stage files that
   do exist so the user can pick a valid one.

   **Linked issue.** Read the stage file's optional `Issue:` line (the
   `staged-rollout` skill's *Linking a stage to its issue* defines the
   format). When it names an issue, print one line — `Linked issue: <ref>` —
   before anything else about the stage, so it shows even when a later check
   stops the run. When it is absent, print nothing. Nothing is written to the
   issue here: its status moves only at the two moments step 5's **Ticket
   status sync** names, once the stage has really started.

2. **Defer to the project protocol.** Read `.plan/PLAN.md` and follow its
   **Operating protocol** verbatim for this stage — starting with its
   **Preflight & sync** block (protocol step 0) before reading any status or
   touching any branch; the ledger may only be trusted after it passes.

   **Preflight is one call (ergonomic add).** Run it as a single script,
   whatever this plan's `PLAN.md` says — a plan scaffolded before the script
   lists its checks as separate commands, and the script runs those same
   checks:

   ```
   python3 .plan/preflight.py --slug <slug> --stage <id>
   ```

   When the plan has no `.plan/preflight.py`, run the plugin's copy
   instead: `python3
   "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/preflight.py"
   --plan-dir .plan --slug <slug> --stage <id>`. Act on its verdict as the
   plugin's template `PLAN.md` step 0 says: `OK` goes on; each `REPORT`
   line goes in the preflight report and is acted on by its class (a
   `self-healing` line is this session's `done` write; a `resume` line names
   the worktree to enter); `STOP` is reported as it stands and stops the
   stage. The script prints the ledger slice after an
   `OK` or `REPORT` verdict, so step 5 below reads that output rather than
   running the slice again. What each class means, and every write it
   calls for, stays with the protocol and with this session: the script
   only fetches and fast-forwards.

   **The finish is two calls (ergonomic add).** Run the finish protocol's
   bookkeeping (`PLAN.md` step 7) as two script calls, one on each side of
   the merge question, whatever this plan's `PLAN.md` says — a plan
   scaffolded before the script lists those steps one by one, and the
   script runs the same ones. After the Acceptance evidence is pasted, any
   frozen-decision amendment made, the stage's work committed and the PR
   body written to a file outside the repository, run from the stage
   worktree:

   ```
   python3 .plan/finish.py pre-merge --slug <slug> --stage <id> \
     --verified <yes|no> --result "<one line>" --title "<PR title>" \
     --body-file <file> --plugin-root "${CLAUDE_PLUGIN_ROOT}"
   ```

   and, once the stage PR has merged:

   ```
   python3 .plan/finish.py after-merge --slug <slug> --stage <id> \
     [--parked-file <file>] --plugin-root "${CLAUDE_PLUGIN_ROOT}"
   ```

   When the plan has no `.plan/finish.py`, run
   `"${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/finish.py"`
   instead, with `--plan-dir .plan` added. Act on each verdict as the
   plugin's template `PLAN.md` step 7 says: `OK` goes on; each `REPORT`
   line is acted on by its class (a `re-sync` line means re-sync, re-verify
   and run `pre-merge` again before the merge question); `STOP` is fixed and
   the same call run again. The Acceptance evidence, the row's result, the
   merge question (and the merge under `merge: auto`), a re-sync conflict
   and the worktree teardown stay with this session.

   **Steps 3 to 6 of this command run before the first of the stage's own
   Steps**, the spend and usage check (step 6) last among them: start no
   stage work until it has run, and on its exit `4` end before any.
   Read-scope, dependency gate,
   `mode`/`exec` handling, scope discipline, and the finish protocol all come
   from that file, not from this command. `PLAN.md` is the single source of
   truth; this wrapper never overrides it. That includes the plan-level
   `merge` flag on the plan flags line under the stage index: the finish
   protocol offers the stage PR's merge under `merge: manual` (or when the
   line is absent) and squash-merges it itself under `merge: auto` once checks
   are green — stage PRs only; the plan→main PR is never this command's to
   merge in any mode.

   **Who merges under `merge: auto`.** Merge your own stage PR unless the
   environment variable `PSR_DRIVER_MERGES` is set (`printenv
   PSR_DRIVER_MERGES`). The local driver sets it to `1` at launch exactly when
   it will merge this stage's PR itself: then leave the PR open and the row
   `doing`, and end once the re-sync check has run. Never infer who merges
   from the plan, the plugin's files or any other file in the repository: they
   can describe another version than the driver that is running. This holds
   for a plan whose `PLAN.md` does not mention the variable too.

   **Brief and decisions (ergonomic add).** Two steps run whether or not
   this plan's `PLAN.md` spells them out — a plan scaffolded before them does
   not; one that does places them at preflight step 0.6 and in the read
   scope — once each, and `.plan/RUNNER.md` §3 carries the same two for runs
   without the plugin:

   - **Brief stamp** — after the preflight sync, in the clone on the plan
     branch (the preflight script makes this comparison and reports a
     `stale brief` line): if `.plan/BRIEF.md` exists, compare its line-1 stamp
     (`Generated from PLAN.md @ <hash> — do not edit`) with the first 12 hex
     characters of `git hash-object .plan/PLAN.md`. On a mismatch, regenerate
     the brief — each section rebuilt from the `PLAN.md` section its italic
     *From `PLAN.md` › …* line names, headings and order kept, new stamp
     written — and commit it directly on the plan branch
     (`chore(plan): regenerate brief`), pushed with the `done` write's race
     handling. No `BRIEF.md`, or a matching stamp: nothing to do.
   - **Decisions in force** — with the read scope, before implementing: the
     decisions document is the one `PLAN.md`'s Frozen decisions record as
     adopted, else `DECISIONS.md` at the repository root. If it exists, show
     — verbatim, under their area headings — the entries of every area whose
     `Paths:` line overlaps a path in the stage file's `## Artifacts` section
     (either path under the other; a trailing `/` is a subtree, `*` and `**`
     are globs, `.` is the whole repository), plus the same from any
     `DECISIONS.md` in an artifact's parent folders or named by a `Moved:`
     line; an adopted document with no `Paths:` lines is named in one line
     instead. Work that would contradict an entry needs a frozen decision
     saying so; otherwise it is a question for the user, and unattended a
     block. No decisions document, or no `## Artifacts` section: nothing to
     show, and the stage runs as it always has.

   **Where the decisions document is** follows one convention everywhere:
   bootstrap's requirements step records the adopted path as a **Decided**
   frozen decision — an existing current-decisions document, or
   `DECISIONS.md` — and a plan with no such record reads `DECISIONS.md` at
   the repository root. ADRs are never read here; a `DECISIONS.md` entry
   links the ADR it rests on. The format, `Paths:` lines included, is the
   `staged-rollout` skill's `references/decisions-format.md`.

   **A stage in another repository (ergonomic add).** When the stage's
   `repo` cell in the stage index names a row of `PLAN.md`'s
   `## Repositories`, the stage's code lives in that repository's sibling
   clone, and `PLAN.md`'s *A stage in another repository* says which steps
   change. A plan whose `PLAN.md` predates that section follows the plugin's
   copy, `skills/staged-rollout/references/templates/PLAN.md`. In a cloud
   session (`CLAUDE_CODE_REMOTE` is `true`), stop: a multi-repository plan
   does not run in the cloud. The session stays in the home clone. The
   protocol's start, location and PR-link writes are calls to the shared
   module, from the home clone:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/multi_repo.py" \
     <start [--redo <K>] | pr-state | record-pr --pr <url>> \
     --home . --slug <slug> --stage <id>
   ```

   `start` replaces protocol step 4's worktree creation (and resumes a stage
   that already has a branch); `pr-state` answers the preflight reconcile,
   the dependency gate and teardown for a stage in another repository;
   `record-pr` follows the stage PR's opening. After each `start` and
   `record-pr`, commit `.plan/LEDGER.md` on the home `plan-<slug>` and push.
   A `multi-repo: STOP ·` line is reported as it stands and stops the stage
   (unattended, it is a block, recorded on the home `plan-<slug>`).

3. **Weight check (ergonomic add).** Before doing any stage work, compare the
   session against the stage's `model` and `effort` flags in `.plan/PLAN.md`'s
   stage index. Verify the **model** from your own system prompt, checked
   mechanically against the `staged-rollout` skill's **Model weight tiers**
   rubric — not a guess about your own weight. State the **effort**
   actually set, read from `CLAUDE_EFFORT`, next to the stage's
   `effort` flag (`med` and `medium` are the same level); if that variable is
   absent, say it could not be read rather than assuming it matched — that is
   not a mismatch, and it neither asks nor blocks. If the session's model is
   **lighter** than the stage recommends, or the effort set is **different**
   from the flag — higher or lower, both are misaligned — **stop** before any
   work begins: name the mismatch and the model and effort to relaunch with.
   There is no continue option — a stage run on the wrong weight is the
   failure this check exists to prevent — and nothing is written, so the row
   stays `todo` for the relaunched session. A heavier model alone is not a
   mismatch.

   **Switch in place.** Attended, and before the manual line below, switch
   this session in place as
   [`references/self-switch.md`](../skills/staged-rollout/references/self-switch.md)
   says for a caller that skips the ask: no `Switch` question of its own,
   one plain line saying what will switch and why (*"Stage 2 needs Sonnet /
   low; this session is Opus / high — the app may ask to approve each
   switch"*), then only the call for what differs, model first, then effort,
   and re-run this check from step 1. The app's prompts are the
   confirmation. Where the app has no switch tools, a prompt is denied, or
   the switch does not take, fall through to the manual line.

   **Switch and go.** Otherwise an attended stop ends with one plain instruction the
   operator can act on in place, for example: *"This session is on Opus /
   high; stage 2 needs Sonnet / low. Switch the model and effort in this
   session's model menu, then type **go** (or just **.**)."* A **go** or
   **.** as the next message means exactly that: re-run this command for the
   same stage from step 1, reading the model and `CLAUDE_EFFORT` afresh. The
   switch takes effect from the next turn, which is why the stop comes first.
   If they still differ, stop again with the same line — **go** re-checks, it
   never overrides. If the disclosed
   model doesn't recognizably match a tier in the rubric, don't guess — state
   the exact model ID/name and ask the user which tier applies.

   **Gate check (same step, unattended only).** Read the stage's `gate`
   column from the same index row (an absent column reads as `auto`). Under
   `--unattended`, a stage whose `gate` is anything but `auto` is not
   started — `human`, `local`, `live`, and any unknown value alike (the one
   exception: `local` under `--runner local`, which is started): say
   plainly why — `human` needs a person present, `local` needs a resource
   only the local machine has (local hardware, a LAN-only host, a secret not
   committed anywhere reachable, or a locally-installed toolchain), `live`
   deploys or changes a running system and a driver never fires it, an unknown
   value is not one this command can vouch for — name the
   stage, and stop — a runner reading the previous stage's end announcement
   should already have stopped in front of it, so this is the backstop, not
   the mechanism. For a `gate: auto` stage (or a `local` one under
   `--runner local`) run
   unattended, a weight-check stop has no one to relaunch the session and the
   tier question has no one to answer it — a readable effort that differs from the flag counts here too;
   an effort that could not be read does not: mark the row
   `blocked` with the mismatch as the runbook, and commit it per `PLAN.md`'s *Recording a block* — this step
   runs before the stage branch exists, so that is a direct commit on the plan
   branch, pushed — then stop. Without `--unattended`, `gate` is
   announced and nothing more — the person at the keyboard *is* the gate —
   except that a value other than `auto`, `human`, `local` or `live` is refused
   and named in either mode: stop, say which value the index carries, and leave
   the row `todo`.

   **Live check (same step, attended or not).** Never two `live` stages at
   once. When this stage is `gate: live`, look in the preflight report
   (`PLAN.md` protocol step 0.5) for a live sibling — another stage's `todo` row
   with a stage branch that has commits, or a worktree for another
   `todo`/`doing` stage. If any such sibling's `gate` is `live` too, refuse to
   start: name that stage and its branch or worktree, say that a second `live`
   stage waits until the first one's PR is merged (or its worktree is gone),
   and stop. Nothing is written and the row stays `todo`; a refusal is not a
   `blocked`. A sibling whose `gate` is not `live` does not count — the rule
   limits changes to a running system, not parallel work. The session-start hook
   only notes this; the refusal is here.

   **Then show the estimate**, in one line, before any stage work: the
   stage's `estimate` from the index and what is left of the plan. Run the
   `staged-rollout` skill's `scripts/estimates.py plan --plan-dir .plan` and
   quote its `remaining_line` ("S2 Status page: about 1–2h. Left: summed
   2–4h · elapsed 2–4h"). A `—` cell, or an index with no `estimate` column
   (a plan scaffolded before estimates existed), is said as "no estimate":
   the script's refusal there is not a failure, and nothing stops. The
   estimate leaves out waits and blockers; the method is
   `skills/staged-rollout/references/estimates.md`.

4. **Dependency gate (ergonomic surfacing of the protocol's rule).** Apply
   `PLAN.md`'s dependency gate for every stage this one `depends` on. If a
   prerequisite is not satisfied, stop and say exactly which one and why — do
   not start the stage. A prerequisite in another repository counts as merged
   only when `multi_repo.py pr-state` reports `merged: true` for it.

5. **Resume support.** Check the stage's status and blocks in the **ledger
   slice** — the protocol's read scope, which a stage reads in place of
   `.plan/LEDGER.md`. It prints any block on the stage or a stage it
   `depends` on first: a `blocked` row, or, because a mid-stage block never
   changes that row on the plan branch, a `### S<N>` section of
   `.plan/BLOCKED.md` (preflight step 0.5 prints the slice; the preflight
   script prints it after its verdict). When no preflight script printed it
   and the plan
   has no `.plan/ledger_slice.py` (scaffolded before it existed), run the
   plugin's copy instead — `python3
   "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/ledger_slice.py"
   --plan-dir .plan --stage <id>` — rather than reading the whole ledger.
   A `doing` row with a section there is a stage that stopped at a gate:
   its runbook is on the stage branch and its PR, so read those before picking
   the stage back up, and leave the section for the operator to delete. If
   it is already `doing`, this is a resume: enter that stage's existing
   worktree (preflight step 0.4 names it — never check the stage branch out
   in the clone; a stage in another repository runs `multi_repo.py start`
   again, which resumes its branch and worktree, and stays in the home
   clone), then pick up from the **unticked** checkboxes in the stage
   file's Steps and honor the handoff note in the stage's ledger notes
   block. If it is `done`, confirm with the user before
   redoing anything — a redo follows the protocol's redo rule (a fresh
   `-redo-<K>` branch from the plan branch tip, never the merged stage
   branch). Under `--unattended` that confirmation has no one to give it, so
   the redo is a hard stop: mark the row `blocked` with the redo request as
   the runbook and commit it per *Recording a block* — the redo branch does
   not exist yet, so that is a direct commit on the plan branch — then stop.
   **One exception:** if this session's own preflight (protocol
   step 0.5) has just recorded this very stage `done` — its PR had been
   merged remotely and the row was still `doing` — the stage is finished, not
   a redo and not a resume: go straight to the end announcement. That holds
   under `--unattended` too, where it is not a hard stop. Otherwise run it
   fresh.

   **Parked work in an older plan.** A plan with a `PARKED.md` but no
   `.plan/parked.py` (scaffolded before it existed) has a `PLAN.md` that says
   to append entries by hand. Don't: add them with the plugin's copy, `python3
   "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/parked.py" append
   --plan-dir .plan --file <entry.md>`, the entry file outside the repository.
   On `SF`, run the same copy's `repair --plan-dir .plan` before it reads
   `PARKED.md`, so no entry is left under the section it rewrites.

   **Ticket status sync (ergonomic add).** A stage whose `Issue:` line names
   a ticket moves that ticket at two moments: to the template's
   `[work].status.on_start` when the stage **starts fresh** (the row was
   `todo`, every check above and step 6's usage check passed, before the
   first of the stage's Steps; a stage that ends on that check's exit `4`
   writes nothing to its ticket),
   and to `[work].status.on_pr` right after `PLAN.md`'s finish protocol
   **opens the stage PR** (finish step 4; `finish.py pre-merge` prints its
   URL on the `PR:` line). A resume or a redo writes nothing
   at start, and a stage stopping `blocked` writes nothing at its PR, which
   holds a block, not work to review. The rules are the `staged-rollout`
   skill's *Linking a stage to its issue*; this is how to apply them. At
   each moment, in a scratch folder (never the worktree), run (in every
   command here, `python` where that is the interpreter's name, Windows):

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/tickets/scripts/work_core.py" stage-status \
     --stage-file .plan/stage-<N>-<slug>.md --when <on_start|on_pr> \
     --plan plan-<slug> --origin <owner/repo> --project-dir <clone root> \
     --out-dir <scratch folder> [--pr-url <stage PR URL>] [--unattended]
   ```

   `--pr-url` goes with `on_pr`; `--unattended` goes with this run's token.
   Act on its `action`:

   - `none` — no linked issue, or the template sets no status for this
     moment: say nothing and carry on, exactly as a plan without the line.
   - `report` — show its `line` once and carry on. A done status, an
     unrecognized URL, and (unattended) a write that would need a question
     all land here.
   - `ask` — attended only: ask its `question` once, then run the same
     command again with `--board <N>`.
   - `write` — make the status write, then post the comment, with
     `work-issue`'s adapter calls (`gh-adapter` and `jira-adapter` are
     `github_adapter.py` and `jira_adapter.py` next to `work_core.py`):
     - GitHub: `gh-adapter set-fields --payload <status_file> --number <number> --moment <on_start|on_pr> --confirm`,
       then `gh-adapter comment --repo <repo> --number <number> --body-file <comment_file> --moment <on_start|on_pr> --confirm`.
       `--moment` names this moment: under a `run: to-end` session's run marker the
       adapter sends the `on_start` status write and queues the rest: the
       `on_start` comment and the `on_pr` pair.
     - Jira: `jira-adapter detect --tools <tool list file> > env.json` once
       per session, then, each in a fresh run folder,
       `jira-adapter transition --run <dir> --key <key> --site <site> --env env.json --status "<status>" --refuse-done --confirm`
       and `jira-adapter comment --run <dir> --key <key> --site <site> --env env.json --body <comment_file> --confirm`,
       relaying each `status: RELAY` call exactly as `work-issue` does.
       `--refuse-done` makes the adapter fail, changing nothing, when the
       status sits in Jira's done category under any name; skip the comment
       then.

   A result that is not `VERIFIED` is one line, and the stage carries on: a
   ticket that did not move never stops a stage, attended or not. An adapter
   exit `3` (the write was denied) is shown as it is and that write stops;
   there is no fallback to another tool. A `notice` in the output (the
   configured template could not be used) is shown once. The template
   declaring the status is the authority for the write and its comment, so
   `--unattended` makes them without asking.

6. **Spend and usage check (ergonomic add).** A stage can stop making
   progress and keep spending, or run into a usage limit, and an unattended
   run has nobody to notice. Once before the first of the stage's own Steps,
   and again between its phases — not on a timer — run:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/effortlog.py" check
   ```

   It reads this session's own transcript, so it works the same unattended as
   attended. Exit `3` means the context has blown a **deliberately generous**
   budget: this is a runaway detector, not a judgement that the stage was
   sized wrong, and a healthy stage should never reach it.

   On exit `3`: if the session is **unattended**, stop, mark the row `doing`
   with a handoff note saying the breaker fired and at what figure, and
   recommend relaunching the stage on a heavier `model`. If it is
   **attended**, say the same thing once and carry on — the person at the
   keyboard decides. The script reports which case applies; don't re-derive
   it. Exit `2` is a measurement failure and is never a reason to stop the
   stage — say so in one line and continue.

   Exit `4` means a usage limit is close, and it overrides everything above:
   commit and push the stage branch, tick what is done, write a handoff note,
   leave the row `doing`, and end. On a `live` stage, first reach a point where
   the running system is consistent; never stop in the middle of a change.

   In the desktop app, with no `PSR_USAGE_FILE` set, call `get_usage` at each
   of these points and add `--usage-5h P --resets-5h T --usage-weekly P
   --resets-weekly T`. No tool or no reading: say so in one line, once, and
   carry on. Say a `usage: warning` line once. On exit `4`, wrap up as above.
   **Under `--unattended`, end there** whichever `action` it names, giving the
   reset time: the pushed work and the `doing` row are what the next session
   resumes from, and a runner does its own waiting. Attended,
   if it says `action=wait`, start
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/usage_limits.py" wait --until <until>`
   as a background command, say so, and resume the stage when it returns. If it
   says `action=end`, give the reset time and end.

7. **End announcement.** When you stop, state explicitly:
   - The stage's outcome: **finished**, or `blocked`/`doing` — and if not
     finished, exactly what remains (which checkboxes, what it's waiting on).
     Then this session's time and tokens against the estimate, from the
     `Actuals:` line the finish protocol put in the notes block ("took 2.4h
     against 1.5–3h; 48k tokens out"). A session stopping `doing` adds that
     line with its handoff note, committed with it.
     For a `blocked` outcome, name **where the record was committed** — the
     plan branch's ledger row, or the stage branch plus the plan branch's
     `.plan/BLOCKED.md` section and the stage PR — so whoever reads this knows
     which branch to look at.
   - The **complete runnable set**: *every* `todo` stage whose `depends` are
     now all `done` or `skipped` — derived from the stage index's `Depends`
     column, per `PLAN.md`'s *Runnable set & waves*. Never announce only the
     first one.
     For each stage in the set, give the fresh-session prompt **"run stage
     \<N> of the plan"** — or the explicit command
     **`/plan-staged-rollout:stage-run <N>`** — and state its recommended
     **model and effort** and its **`gate`** from the stage index. A
     `gate: human` stage in the set needs a person at the keyboard, and a
     `gate: local` stage needs to run on a machine that has what it needs, and
     a `gate: live` stage changes a running system and is never run alongside
     another `live` stage —
     say so, because an unattended runner reading this announcement stops in
     front of each rather than launching it.
   - **Whether they can overlap.** If the runnable set holds more than one
     stage, say plainly that those stages are independent and can be launched
     **concurrently, one stage per fresh session** — that launch is the
     operator's action — one chip click each in the desktop app (below), or
     one terminal each; this session never starts them itself. Say that each
     one runs in **its own worktree** (`../<repo-dirname>-s<N>`, created by that session at
     protocol step 4) while the clone stays on the plan branch — that
     isolation is what makes the overlap safe to launch. If the set holds
     exactly one stage, say that too, so "one stage next" reads as a fact
     about the graph rather than a default.
   - **Desktop-app chips (in addition to the printed commands).** When the
     `spawn_task` tool is available (it exists only in the Claude desktop
     app), this is not a cloud session (`CLAUDE_CODE_REMOTE` is not `true`),
     and the run is not `--unattended`, also call `spawn_task` once per stage
     in the runnable set, so the operator can start it with one click:
     - `title`: "Run stage \<N> of plan-\<slug>".
     - `prompt`: when `.plan/RUNNER.md` exists, the one-line runner
       instruction **"Run stage S\<N> of plan branch plan-\<slug>. The plan
       lives only on that branch, so first run `git fetch origin
       plan-<slug> && git checkout -B plan-<slug> origin/plan-<slug>`,
       then follow `.plan/RUNNER.md`."** — it works in every launch mode,
       cloud included, where the plugin is not installed. The checkout must
       be in the prompt: **Send to cloud** starts a clone on the default
       branch, where `RUNNER.md` does not exist yet (see
       `remote-driver.md`, *Firing one stage*). Only a plan without `RUNNER.md`
       gets `/plan-staged-rollout:stage-run <N>`, which a cloud session
       cannot run.
     - `cwd`: the clone's root.
     - `tldr`: the stage's name, its recommended model, effort and `gate`,
       and "Choose **Start locally**."

     **When `spawn_task` is not available but `start_session` is** (some
     desktop-app sessions carry one and not the other; the tool is listed as
     `mcp__ccd_session__start_session`), use `start_session` instead — under
     the same conditions (not a cloud session, not `--unattended`), the same
     once-per-stage rule, the same `title` and `prompt` text, with:
     - `initiation`: `"own_initiative"` — the operator did not ask for this
       stage to be started, so it waits as a card until they click it or say
       "start it"; on "start it", call `start_session` again with only the
       card's `proposal_id`.
     - `background`: required, at least 80 characters — the plan slug, the
       stage, what the finished stage left behind, and that the new session
       must follow the fresh-session rule at the top of this file.
     - `use_worktree`: `false` — the stage creates its own worktree at
       protocol step 4, so the app must not make one.
     - `cwd`: the clone's root, only when this session is not already in it.
     - `target`: `"local"`; never `"cloud"` (that is `/plan-run-cloud`'s job).
     - `model` / `effort`: pass the stage's recommendation only when it is at
       or below this session's own (the tool ignores anything higher); omit
       otherwise and the session inherits, then stops at the model check.
     - Never `wake_when_done` (refused with `own_initiative`) and never
       `permission_mode`.

     When neither tool exists (and the run is attended and not a cloud
     session), print the command and say in one line that this session has no
     chip tool — do not skip the step silently or substitute another surface.

     For a `start_session` card, tell the operator instead: *"Click the card
     for the stage to start it here, or tell me to start it. It starts on
     \<model> / \<effort> unless the stage asks for lighter ones; if the stage
     needs heavier ones it stops and offers to switch for you (or, without
     that option, tells you what to switch to, then you type **go**)."*

     For a `spawn_task` chip, tell the operator how to use it, in one plain
     paragraph: *"In the
     desktop app, click the chip for the stage (top right of the window) and
     choose **Start locally** — Send to cloud may use additional credits.
     The new session starts on this session's model and effort (\<model> /
     \<effort>); if the stage needs different ones it stops and offers to
     switch for you, or tells you what to switch to and you type **go**. On a phone (Remote Control) or
     in a terminal there is no chip — paste the command above into a fresh
     session instead."* The other two launch modes are covered in
     `docs/staged-rollout.md`, not repeated here: **Start with worktree**
     works but leaves an unused app worktree based on the default branch,
     and **Fix in this session** is refused (the fresh-session rule at the top of this file).

     The printed command stays exactly as it is: the chip is an addition,
     never a replacement, because nothing outside the desktop app sees it.

   - **The whole run, in a `run: to-end` plan.** When the plan flags line
     carries `run: to-end` and the runnable set is not empty, also offer the
     whole run, not only the next stage: print
     **`/plan-staged-rollout:plan-run-local`** next to the stage commands,
     saying in one line that it runs every remaining stage on this machine,
     each as its own fresh session and past blockers, to one review and one
     merge ask per repository. Where the chip step above makes a card, make
     one more with the same tool, conditions and fields except `title` "Run
     plan-\<slug> to the end", `prompt` `/plan-staged-rollout:plan-run-local`,
     and the `model`/`effort` from `commands/plan-run-local.md`'s *Launch
     hint* in place of a stage's; it sits next to the next-stage chips. Under
     `--unattended` there is nothing to add: the session was launched by a
     runner, which goes on by itself. A plan with no `run` entry, or
     `run: watch`, gets no whole-run offer here: its announcement stays
     exactly as above.

     **In the VS Code extension there is no card, but there is a button.** When
     the `mcp__plan-staged-rollout__offer_whole_run` tool is listed (the plugin
     registers it only there), this is not a cloud session and the run is not
     `--unattended`, also call it with `plan` set to the slug. It puts a **Run
     to the end** button above the prompt box, which runs the command in this
     session, on its current model and effort. Say so in one line, and that
     pasting the printed command into a new conversation starts it fresh
     instead. When the tool is not listed, say
     nothing about it.

   - If no stages remain runnable (all `done`/`skipped`), point the user at
     closeout — the typed command **`/plan-staged-rollout:plan-close`**
     — instead, with the launch hint `plan-close.md` defines (*Launch hint*:
     recommended model and effort). Under `--unattended`, name it as
     **`/plan-staged-rollout:plan-close --unattended`**: closeout runs
     headless too, and an unattended runner picks it up from here.

   Then append one run record — **on every stage, not only the ones that went
   badly.** A stage that finished comfortably on a heavy model is the only
   evidence that the tier could have been lighter; log only the failures and
   the record can never say anything but "go heavier".

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/effortlog.py" log \
     --source stage-run --repo <owner/repo> --target <plan-slug>/S<N> \
     --estimated-tier <the stage's model/effort from the index> \
     --estimate "<the stage's estimate from the index; omit it when —>" \
     --estimate-scale <the number on PLAN.md's `Estimate scale:` line; omit the flag when there is no such line> \
     --outcome <stage-done|stage-blocked|stage-doing> [--tripped] \
     --note "<one line: what made this stage easy or hard>"
   ```

   Writing is **opt-in**: with `CLAUDE_EFFORT_LOG` unset the script writes
   nothing and exits 0, which is the normal state for anyone who has not asked
   for it. `.plan/` is deleted at closeout, so the ledger is the wrong home for
   anything meant to be read later — this file is deliberately outside the
   repo. A failure here is reported in one line and never blocks the stage.

   Then stop.

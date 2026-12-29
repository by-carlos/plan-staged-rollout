<!-- decisions-format: 1 -->
# Decisions

Decisions in force. Read the area that covers a path before changing it; add
or edit an entry in the same pull request when a change settles something
future work must respect.

## Planning flow

Paths: `commands/plan-stages.md`, `commands/plan-close.md`, `skills/staged-rollout/SKILL.md`, `skills/staged-rollout/references/plan-review.md`, `skills/staged-rollout/references/programme-format.md`, `skills/staged-rollout/references/risk-paths.md`, `skills/staged-rollout/references/model-guide.md`, `skills/staged-rollout/references/templates/`, `skills/staged-rollout/scripts/renumber_stages.py`, `skills/staged-rollout/scripts/final_merge.py`, `skills/staged-rollout/scripts/issue_batch.py`

- **The plan review runs inside `/plan-stages`, on the uncommitted scaffold,
  never as a standing stage before S1; the close-time decision triage runs in
  the final review stage (SF), never in `/plan-close`.** — a standing review
  stage costs every plan one more session and one more human gate, and
  closeout runs unattended. Revisit: if a scaffold grows too big to review in
  the bootstrap session. Source: #226
- **`.plan/BRIEF.md` is the brief: generated from `PLAN.md`, stamped with
  `PLAN.md`'s hash, never hand-edited; an artifact only renders it.** — the
  file works on every surface (cloud, terminal, phone), so there is one
  output, not two by environment. Revisit: never. Source: #226
- **The Simplicity lens always runs; Architect, Security and Operator run only
  when their triggers fire — never all four by default.** — all four on every
  plan doubles the review's cost. Revisit: if effort-log data or a missed
  finding shows a trigger is too narrow. Source: #226
- **Bootstrap overhead is measured from the effort log, not gated: the target
  is under ~15% of a plan's sessions, with at most four lenses and a ~40-line
  digest.** — no real plan ran inside the plan that built this, so a gate
  would have been a guess. Revisit: once a real plan's `plan-stages` row can
  be read off the log. Source: #226
- **Plan versus ticket: a plan needs 10 or more sessions (estimated as the
  next entry says), a solution design, and something only a plan gives
  (parallel waves, risky writes needing the evidence ledger, a review worth
  its cost) — all three tests
  decisive, not about four sessions; `/plan-stages` asks what can be dropped
  or deferred and checks the shape table before decomposing. There is no
  other size metric, and work handled by `work-issue` gets no brief and no
  plan review.** — the four-session line let oversized plans through, cut
  later on value questions after the review had run; 10 is a starting value
  with no measured basis. Revisit: once the effort log holds the real session
  counts of five plans scaffolded under this line, or a plan that passed it
  is cut by a third or more of its stages. Source: #226, #357
- **The plan line is tested before decomposing, in sessions: hours judged
  against the estimate anchors (corrected by `estimates.py calibrate` when it
  reports a ratio) divided by 0.4 hours per session, as a range. Low end 10
  or more passes; a range that straddles 10 is borderline and counts as below, scaffolded only on the
  user's explicit yes, recorded as a Decided frozen decision; high end under
  10 fails. The check runs even when a ticket's AI prompt or a design
  document prescribes a plan. Below the line, the agent offers the cheapest
  shape from one ranked table (single session; chain of sessions with
  handoffs; side sessions; subagents; chain of linked issues; plan), kept
  identical in `commands/plan-stages.md` and the skill's *When NOT to use
  it*. Stage count stays ruled out as a size metric.** — the line was a
  judgement with nothing to measure, a borderline case passed by default,
  and a prescribed plan skipped the check (#382 was scaffolded at 6–10
  sessions, then run as a chain of sessions). 0.4 hours comes from
  120 logged stage sessions (median 17 minutes, mean 27 without the longest);
  the earlier 1.5 had no measured basis and only worked while the hours were
  several times too high. Revisit: with the line above, or once five plans'
  estimated and logged session counts can be compared. Source: #384, #476
- **`/plan-stages` ends by offering one session card per wave-0 stage, through
  `stage-run`'s desktop-app chip step; the printed command stays the handoff
  on every other surface.** — the desktop app can start top-level sessions,
  so forbidding the offer was wrong. Revisit: if the chip tools change.
  Source: #226
- **`/plan-stages` proposes a programme when the requirements hold two or more
  outcomes that can each merge into `main` alone and each still meet the plan
  line, checked only after the value-first pushback and the shape table — a
  count of outcomes, never of stages.** — stages are known only after
  decomposing, and a stage count would be the second size metric the line
  above rules out. Revisit: never. Source: #227, #357
- **A milestone reaches `main` only by closing its own plan: there is no
  milestone merge inside a plan, and no guard against GitHub's
  `delete_branch_on_merge`.** — a plan branch is only ever the head of its
  final PR, so deleting it on that merge removes nothing still needed.
  Revisit: if a plan ever merges into `main` more than once. Source: #227
- **The final review stage (SF) never adds a stage, except a `Fix:` stage that
  repairs a named requirement, failing Done check or regression — made with
  the user present, at most 3 per plan (a fourth is a hard stop), after which
  SF re-runs from the top; SF writes its documentation only on a clean
  pass — except under `run: to-end`, where one fix round replaces the `Fix:`
  stage.** — found work leaves the plan as an issue or a later plan, as in
  Scrum, PRINCE2 and AWS AI-DLC (whose loop-back is capped at 3); a strict
  no-exception rule would let a plan close on a failing Done check.
  (amended 2026-12-20, plan `run-to-end` D-11) In a plan whose flags carry `run: to-end`, SF
  instead runs one fix round, unattended included, and adds no stage: it
  sorts its findings into fixable (a clear defect inside the run's own
  files) and raise-only (anything predating the plan, design or taste, a
  changed default, a critical area); one Sonnet round fixes the
  fixable ones, none at all when they number more than the rework limit
  (5) or the round's diff leaves the run's files or touches the frozen
  critical list ("needs rework"); a second review only raises. Cold-read
  misses in the run review are fixes in that round. The sort, the limit and
  the checks are `run_review.py`'s. A plan without the flag is unchanged.
  Revisit: if a real plan hits the cap, or the rework limit after the first
  real runs. Source: #227; plan `run-to-end`, D-11
- **A programme's `PROGRAMME.md` on `main` lists its plans as ordered pointers
  with no state column; each `/plan-close` removes its own line, and the last
  removes the file.** — a state column would copy what each plan's ledger and
  PR already hold. Revisit: never. Source: #227
- **A wait measured in days is never a stage: it becomes a dated follow-up
  issue stating the date, the check, the pass condition and the action on
  failure, and nothing is scheduled.** — a wait row would put a non-stage in
  the stage table, and scheduling is outside the plugin's tools.
  Revisit: if the plugin gains a reminder tool. Source: #227
- **No stage files an issue, `SF` included: stages append self-contained
  entries to `.plan/PARKED.md` in the plan-branch commit that records them
  `done` (`SF` on its own branch, since nothing runs beside it), never
  editing another's entry; `SF`, on its clean pass only, has one subagent on
  its own declared model and effort rewrite the proposed issue set from
  scratch; `/plan-close` presents it once and files it in one `create-issue`
  batch after a person's yes, recording where each entry went before the PR
  body is written. Unattended runs file nothing before the merge yes.** — a real plan run filed
  100+ separate, unlinked issues, many of which belonged together or were a
  plan of their own; findings are not issues. Rejected: closeout runs the
  analysis (judgement work in a gates-and-cleanup step on Sonnet/medium,
  re-run on every closeout pass, never committed for review); each stage
  analyses as it writes (it sees only the entries so far, and stages editing
  each other's entries conflict on replay); no analysis, a flat list (the
  100+ unlinked issues). Plans scaffolded before this change are not
  migrated and are walked flat at closeout. Revisit: if real proposed sets
  are routinely rewritten by hand at closeout. Source: #395, #391
- **Parked entries are written by `parked.py`, never typed into `PARKED.md`:
  `append` puts them under `## Entries` and `repair`, run by `SF` and
  `/plan-close`, moves back any under `## Proposed issue set`; each plan
  carries a copy as `.plan/parked.py`.** — a stage appended at the end of the
  file, into the section `SF` rewrites. Rejected: a firmer prose instruction
  (the protocol already named the section). Revisit: if `PARKED.md` changes
  shape.
- **Stage IDs are plain numbers plus `SF`, in running order; a suffixed ID
  (`S12b`) is never created but is still read.** — a started stage keeps its
  ID, so plans in flight keep running. Revisit: once no plan in flight carries
  a suffixed ID. Source: #227
- **`renumber_stages.py` renumbers only unstarted stages (status `todo`, no
  stage branch, no `BLOCKED.md` section) and uses the standard library
  only.** — a started stage's number is baked into its branch, worktree and
  PR. Revisit: never. Source: #227
- **A stage is too big when a run of it needs more than 4 interventions or
  more than 1 hour of active time; split it rather than add in-stage
  checkpoints.** — over 46 past stage sessions, time tracked interventions and
  context never did (no compaction up to 376K tokens). Revisit: when a
  designed sample can separate stage types, or count only unprompted
  interventions. Source: #227
- **A stage's `Issue:` line is closed only by the final PR's merge: `/plan-close`
  writes `Closes <ref>` for each linked GitHub issue (`Refs` for one `SF`
  records as not fully delivered, or while `PROGRAMME.md` lists another
  plan), and always `Refs <url>` for a Jira ticket, which a pull request
  cannot close.** — a person merging the PR is the approval, as it is for kept
  decisions, and a reference without the keyword left #227 open after its
  plan merged. Revisit: if a plan's final PR ever targets a branch other than
  the default. Source: #250
- **Drift is judged by kind, not amount: a fresh-context scope referee checks
  each stage added after the scaffold against the plan's Outcome and Out of
  scope, and only its "different plan" verdict stops the session; nothing but
  adding a stage triggers it, and there is no threshold.** — a fixed
  threshold is arbitrary and noisy, and the session that drifted is the worst
  judge of its own drift. Revisit: if real plans show the referee too quiet or
  too noisy. Source: #229
- **On a "different plan" verdict the person is shown the stage's `Impact:`
  and `Cost:` before choosing, and neither is ever given to the referee,
  directly or through the ledger.** — the session writing them wants the
  stage, so its label must not sway the verdict, and a referee that worked
  them out itself would need the whole plan and stop being an outside view.
  Revisit: if people still carry on with stages that are later reverted.
  Source: #334
- **Inside a running stage, drift is prevented, not caught: a stage's
  Acceptance is its stop line, so more of the same work after it passes is a
  new stage through the scope referee, and each stage records an
  `Artifacts check:` line (`match`, `undeclared` or `outside`) that only the
  final review judges.** — a check at a stage's end cannot save that stage's
  work, a file mismatch is a weak drift signal (zero real drift across this
  repo's first six stage PRs, and both raw mismatches were parsing noise), and
  `## Artifacts` stays free prose, read for backticked paths only, so no
  existing plan changes. Revisit: if recorded `outside` lines turn out to be
  real drift, which would justify pausing the stage PR's merge on them.
  Source: #259
- **An idea too vague to state its Done checks, or whose checks name nothing
  a script could assert or a person could see (or leave the Outcome
  uncovered), gets a discovery plan as the recommended answer; its Out of
  scope reads `Building <subject> — that is the next plan.`; and a build plan
  from such requirements is never refused but needs the user's reason,
  recorded as a frozen decision with the drift risk.** — a warning alone is
  waved through and a refusal only pushes people past every guardrail, while
  the referee needs a written boundary, not a resemblance. "Thin" is kept
  narrow (unranked constraints and a short Out of scope do not count) so
  clear plans are never nagged, and the gate adds no question round. An
  Outcome with no edge ("exhaustive", "everything", "etc." with no list of
  what it covers) is thin too, and checks the session writes cannot clear
  it — only the user's list can — because such checks pass while the scope
  grows (an exhaustive-analysis ask otherwise scaffolds open-ended stages
  unchallenged). Applies to plans scaffolded after it; earlier plans are not migrated. Revisit: if
  real plans show the thin check nagging clear requirements, or reasons
  given that never held. Source: #261
- **Lessons at close are three to six blunt, evidence-backed lines in two
  groups, kept only in the final PR body and read back by the next
  `/plan-stages` in the same repository; there is no retro file, and work done
  as a single ticket gets none.** — a retro kept as a record changes nothing;
  the next plan's playback is where a lesson can still act. Revisit: if
  lessons need to reach plans in other repositories. Source: #229
- **A plan-review finding needs a location, a concrete consequence and a
  change, or the digest drops it; a Security finding also names a plausible
  actor and path. A lens may add a one-line unsound verdict, which always
  reaches the user.** — a location and an edit alone let box-ticking findings
  through, and the review should help the plan move, stay quiet when nothing
  matters, and flag bluntly only what is broken. Revisit: if real plans show
  a genuine risk dropped for lack of a stated actor. Source: #276
- **Closeout's recommended model and effort live once, in `commands/plan-close.md`
  (*Launch hint*), never as a row in a stage index; every message that sends
  the user to closeout names it from that section, and the session-start hook
  reads it from that file.** — closeout is not a stage, and the runners launch whatever rows the
  index holds, so a row would be run as one; letting each message pick a tier
  by judgement is the same gap moved. The tier (Sonnet-class, medium) is a
  starting point, not measured. Revisit: if a real closeout needs a heavier
  model (a conflicted plan→main merge, a large usage report). Source: #296
- **The final plan PR's merge method is looked up once at bootstrap and
  recorded as the `final-merge` plan flag; closeout words the PR body from
  the record and never from a fixed rule.** — `merge` when the default
  branch allows a merge commit, else `squash` (the settings themselves allow
  none; the stage history then stays in the merged stage PRs),
  `squash-rule` (the settings allow a merge commit but a branch rule
  restricts the default branch to squash: the PR body says a normal merge
  needs the rule's bypass and shows `gh pr merge <PR> --merge
  --delete-branch --admin` as a command a person holding the bypass can try,
  never run by the session, and no extra API call or read of bypass actors
  is made), `unchecked` (today's wording, said to be
  unchecked) when a lookup failed or the flag is absent, and a stop-and-ask
  when only rebase is allowed. Stage PRs stay squash and `merge: auto` stays
  stage-only. Rejected: a note in the docs (every squash-only repository
  would still hand-write an override), and re-reading the settings at
  closeout (the recorded value is the plan's decision, and a second answer
  could differ from the one the plan was reviewed with). Revisit: if a
  repository's rules often change between bootstrap and closeout. Source: #294
- **Stage size is never capped by line count.** — the 46 measured stage
  sessions tracked interventions by active time, and line count was not shown
  to matter. Revisit: if a measurement shows a size measure that predicts
  interventions better than active time. Source: #301
- **No context-fill warnings inside a stage.** — none of the 46 measured
  sessions compacted, fill level made no difference to interventions, and a
  fresh session per stage already bounds context. Revisit: if stage sessions
  begin to compact. Source: #301
- **Which model and effort a plan stage, a plan's reviews and a single ticket
  get is defined only in `skills/staged-rollout/references/model-guide.md`, and
  the risk paths only in `references/risk-paths.md`; closeout, the local
  runner's session, a nightshift and the plan-review lenses keep their own
  homes. Trigger 1 (parts that depend on each other, clearly described) makes
  work harder and keeps it on Sonnet, at `xhigh`; triggers 2 and 4 (unknown
  cause or design, costly mistake) move it to Opus, never above `high`;
  triggers 3 and 5 (shared contract, risk path) do so only when a mistake would
  be costly, hard to undo or harmful before anyone noticed, and otherwise a
  small change is Sonnet `high`; a close call takes the lighter row unless the
  doubt is about risk, cause or design; an open design question is Opus
  `high`; troubleshooting an unknown cause starts at Opus `medium` and goes to `high` if it stalls; and each
  moved stage is named on a prose `Tier raised:` line under the stage index,
  never in a new flag column.** — on rebuilds of
  finished tickets Sonnet `xhigh` tied Opus `high` at about a third less cost,
  and risky work was not tested, so it stays on Opus. Troubleshooting stays
  there on the maintainer's experience (decided 29 Dec 2026), not on a test. The
  consequence test and the lighter close call (30 Dec 2026) replace "any area
  match is Opus" and "take the stronger one", which booked two of three
  clearly described tickets too high. A
  second copy of the assignments would drift. Some places repeat one line of
  the guide on purpose, and change with it: `/plan-stages`' own weight check
  and `docs/staged-rollout.md` (planning at `high`), `references/risk-paths.md`
  (a risk path that passes the test goes to Opus), the fix round's Sonnet in `SKILL.md`,
  `scripts/run_review.py` and `references/templates/stage-f-review.md` (a cloud
  run cannot read the plugin's files), and the default tier
  `scripts/issue_batch.py` gives a ticket that names none. Revisit: if
  effort-log data shows stages failing at their booked tier, a test covers
  risky work or troubleshooting, or a new model generation ships. Source: #297, #471
- **The model tier ladder (start a stage on a cheap model, climb when its
  checks fail) is on hold.** — the savings sit in the risky stages, nothing
  shows Sonnet passes them, and builds with serious faults still passed their
  checks, so checks are a weak signal for when to climb. Its design and reasons:
  [the dated note](docs/designs/2026-12-29-model-tier-ladder.md). The
  `PROGRAMME.md` line for its plan was removed by hand, with the file, because
  the plan was never created and no closeout would remove it. Revisit: when at
  least 15 of 20 stages raised for a shared contract or a costly mistake, built
  on Sonnet in attended plans (booked by hand, against the model guide), pass
  their checks and final review with no person fixing the code; never risk-path
  stages. Source: #471
- **A plan that changes existing code records its starting state in S0,
  before S0's first change, as a `#### Starting state` block in S0's ledger
  notes; bootstrap only asks the yes/no question and lists the repo's own
  check commands. It is never called a baseline, and nothing in it is fixed
  by the plan unless a stage is added for it.** — bootstrap works on an
  uncommitted scaffold, so the record belongs to the commit S0 starts from;
  the notes block keeps the status table to one line per row; "baseline"
  already names the gitleaks baseline file here. Rejected: recording during
  bootstrap (no commit to record against), and a test runner in the plugin
  (the repo's own commands are the checks). Revisit: if real plans show the
  comparison too loose, such as a pre-existing failure hiding a new one in
  the same test. Source: #300

- **A stage's Acceptance may carry an optional `Quick check:` line above checks
  labeled `Full check:`; only the full check is evidence, and a stage without a
  quick check keeps its checks unlabeled.** — a second, weaker definition of
  done is the risk, so the ledger, the finish protocol and the final review
  read the full check alone; keeping the old form unlabeled leaves plans in
  flight untouched. Revisit: if real plans show quick checks passed off as
  evidence. Source: #299
- **A frozen decision that rests on unverified behaviour of a tool or service
  the plan does not control gets an acceptance check that runs the real thing;
  where that is impossible, the stage says so and names who verifies it.
  `/plan-stages` writes the check, and the always-on Simplicity lens looks for
  a missing one.** — plan `run-to-end` assumed a session's allow list replaces
  the user's allow rules; it adds to them, and only a real headless run showed
  it, where a test with a stand-in would have passed. Rejected: live checks on
  every stage (most need none, and they are slow); a lens of its own (four is
  the cap, and one line of reading needs no subagent). Revisit: if a finished
  plan still fails on an assumption nobody ran, or the checks are routinely
  marked impossible. Source: #477
- **`/plan-stages` collects every decision, install, login and live approval
  into one list, `PLAN.md` › What this plan needs from you, once the stage
  files are final, and asks once for what is open; an open item blocks only
  the stages it names. A default that a later stage uses is asked in planning
  or settled in S0. The `live` stage goes last, just before the review stage,
  and every stage before it names the fake or test copy it works against, or
  why there is none.** — waiting for a person was the slow part of finished
  plans, and defaults that changed mid-plan added stages. The list is
  agreement and access only: a `live` stage still asks for its yes when it
  runs, and `RUN-TOOLS.md` keeps its own approval question, which the list
  points to instead of repeating. The decision-carry stage runs before the
  closing `live` stage, so the wait holds up only the review. Rejected: asking
  when a stage needs it (where the waiting came from); refusing to scaffold
  until everything is answered (one open answer would hold up unrelated work);
  `live` stages at the front by default (kept only where a later stage cannot
  be built without one). Plans already scaffolded are unchanged. Revisit: if a
  plan built on stand-ins fails at its live stage for something the stand-in
  hid. Source: #521
- **A plan closed with `plan-dir: keep` moves to `docs/plans/<slug>/`, in its
  own commit on the plan branch; nothing reads `docs/plans/`, and
  `/plan-stages` stops when the default branch still carries a flat `.plan/`.**
  — a folder kept in place reached `main`, and the next plan branched from it
  inherited it. Rejected: `.plans/<slug>/` (one letter from `.plan/`, and a
  hidden folder for something kept as documentation); `.plan/<slug>/` for every
  plan (every reference changes, and kept and active plans side by side need a
  marker for the live one); a migration step in `/plan-stages` (a one-time
  legacy case, cheaper as an operator's `git mv`); a plan path on the command
  line or a configurable base folder (as costly, and the session-start hook and
  `/plan-close` have no argument to read it from). Revisit: if one repo
  legitimately runs several plans at once.
  Source: #381
- **A value an earlier stage may still settle or change and a later stage uses
  is a frozen decision: stage files point to its entry, and a stage that
  replaces a value swaps leftover copies in unfinished stage files for that
  pointer; `## Artifacts` keeps its paths written out, because tooling reads
  them.** — a copy of an unlisted package version went stale and only the
  final review caught it. Rejected: writing the new value into the later stage
  file (keeps the copy that drifts); a preflight search or script (nothing
  records the old value for it to look for). Revisit: if a stale value in a
  stage file reaches a final review again. Source: #336
- **A batch of issues becomes one plan only from issues the maintainer
  authored, one stage per issue ordered by their blocks links, with each AI
  prompt copied verbatim into its stage file with a hash at the start yes; no
  stage session fetches issue text, and an issue edited since is parked: the
  local driver compares each snapshot with its issue as a run starts or
  resumes, and starts nothing when one cannot be read (#474). Issues of
  several repositories make one multi-repository plan (#472): one stage per
  issue in its own repository, and one final PR per repository that closes
  that repository's issues; an issue whose work spans repositories closes with
  the home PR, which merges last. The plan
  writes `merge: auto` and `run: to-end`, and its final merge method is
  `final_merge.py`'s answer.** — issue text is editable by others and becomes
  instructions to an unattended session, so only what was approved at the
  start runs. Revisit: if batches need Jira or another author's issues.
  Source: plan `run-to-end`, D-12; #472
- **An issue batch skips an issue whose title opens with `[Decide]` or
  `[Spike]`, and lists it with the reason.** — a batch runs with nobody to
  answer and merges each stage, while a decide ticket needs a person while it
  is worked and a spike's code is never merged. Rejected: a stage with gate
  `human` (the plan could not finish unattended); running spikes and leaving
  their pull requests open (a new way for a stage to end). Revisit: if spikes
  or decide tickets gain an unattended mode.
  Source: #545

## Running stages

Paths: `commands/stage-run.md`, `skills/staged-rollout/references/next-stage-cards.md`, `skills/staged-rollout/references/templates/`, `commands/plan-run-cloud.md`, `commands/plan-run-local.md`, `skills/staged-rollout/scripts/plan_run_local.py`, `hooks/session-start`, `hooks/vscode-offer.tsx`, `skills/staged-rollout/references/remote-driver.md`, `skills/staged-rollout/references/templates/RUNNER.md`, `skills/staged-rollout/references/estimates.md`, `skills/staged-rollout/scripts/estimates.py`, `skills/staged-rollout/scripts/effortlog.py`, `skills/staged-rollout/scripts/ledger_slice.py`, `skills/staged-rollout/scripts/preflight.py`, `skills/staged-rollout/scripts/finish.py`, `skills/staged-rollout/scripts/run_review.py`, `skills/staged-rollout/scripts/critical_paths.py`

- **To the user, a stage is named in words first and its code after it**
  ("the login form stage (S3)"); ledger rows, branches and files keep the bare
  code. — a bare code does not read cold, and setups that refuse coded
  dialogs (Tensei's dialog guard) cost a retry turn at full context. Rejected:
  a per-dialog wording template (the questions are not scripted). Revisit:
  never.
- **A runner fires a stage only when its `gate` is `auto` or absent, and the
  local runner (`/plan-run-local`) also `local`; `human`, `live` and any
  unknown value are refused and named by every runner.** — an allow-list
  fails safe when a new gate value appears, and `local` means "never by a
  driver that could be running anywhere but the local machine", which the
  local runner cannot be. Revisit: never. Source: #227, #266
- **The local runner is a standard-library Python driver started in the
  background by an interactive orchestrator session; the driver holds the
  loop, and the session reads only its one `STATUS:` line and its progress
  event lines.** — a headless
  orchestrator lost its background command when its `-p` run ended (CLI
  2.1.268), only a session can reach the user and pass an ask-rule merge,
  and a script keeps the session's context flat. The cloud runner stays
  model-driven (`remote-driver.md`). Revisit: if Claude Code gives headless
  runs long-lived background commands. Source: #266, #326
- **The local runner pings progress by default: the driver appends one line
  per event (stage started, stage finished, waiting for a usage reset) to an
  events file beside its status file, and the orchestrator watches it with
  `Monitor` and sends each line with `PushNotification`. Stopping statuses
  still arrive by the driver's exit.** — a run takes hours and said nothing
  between its start and its first stop. Each ping is one short turn, and a
  notification is skipped when the user is at the terminal. Rejected: the
  driver exiting after each stage to be restarted (the preflight and a full
  orchestrator turn every stage); a user-set notify command the driver runs
  (needs a push route of the user's own; may be added beside this later).
  Revisit: if the pings cost noticeably in a real run, or if Claude Code
  gives a background command a way to notify without waking the session.
  Source: #326
- **The `/plan-run-local` orchestrator's recommended launch is `sonnet` at
  `low` effort, defined once in the command's *Launch hint*; the opening
  notice points to it, and its question offers to switch this session there
  (desktop app) or says to switch before answering yes.** — one
  attended trial of the orchestrator on Haiku (a real multi-stage plan, one
  merge ask, 2026-11-24) was not clean: it skipped the usage-limit step with
  no flags and no word to the user, and never reached the end announcement,
  while the notice wait, background start, merge ask and merge-after-yes were
  right. Rejected: Haiku (the miss above), and a hook or code that switches
  the model (see the no-hook-switches decision further down this section). Revisit: a
  new attended Haiku trial that passes the usage step and reaches the end
  announcement. Source: #320
- **The local runner checks each stage session's opening line for the
  permission mode, model and effort it asked for, and stops a mismatch before
  any work; it never works around a managed setting.** — auto mode turned off
  by an organisation starts `--permission-mode auto` sessions in Manual
  without an error, and a headless Manual session denies everything and keeps
  spending. Revisit: if the CLI refuses an unavailable mode instead.
  Source: #266
- **The local runner reads a stage whose plan-branch row never moved, but
  whose stage branch it pushed or updated during the run, as stopped, not
  dead.** — a stage records `doing` on its own branch, so a merge refused
  under `-p` leaves the plan branch reading `todo`; calling that dead hid the
  merge offer (measured in the #266 end-to-end run). A stage branch left from
  an earlier run does not count. Revisit: if stages start pushing `doing` to
  the plan branch. Source: #266
- **An unattended stage session never ends its turn while a command it started
  in the background is still running; it waits in foreground pieces of at most
  9 minutes, and never waits out a usage-limit reset.** — three stages of one
  plan were lost to it on Claude Code 2.1.283. One foreground command is capped
  at 10 minutes, and the driver stops a session silent for 15. The usage part
  changes nothing for the local runner, whose sessions already end and let the
  driver wait. The driver reports the case as `stage-background`, and still
  lands a pushed stage under `run: to-end` as before. Rejected: ending the turn
  and being woken (newer versions do keep a headless session open for the
  command, seen in stage logs from 2.1.337, but the driver supports older ones
  and its silence limit would still stop a wait past 15 minutes); handing over
  after 10 minutes (any project with a longer test run would stop at every
  stage). Revisit: if the driver's minimum version reaches one that keeps the
  session open, and its silence limit learns to tell a wait from a hang.
  Source: #443
- **The cloud runner reads the same signature the same way, and re-fires the
  stage after the person's merge.** — it records the stage's remote branches
  when firing; after the grace period an unmoved row with a branch created or
  moved since then is a stop with a merge pending, not a dead run, and the
  orchestrator offers the merge (`Merge?`, the person's yes only). Re-firing
  lets the fresh session's preflight record `done`, so the orchestrator still
  never writes the ledger and the run stays hands-off, at the cost of one
  short cloud session. Rejected: pushing `doing` to the plan branch before
  the PR (changes the protocol every plan carries), and rewording the dead
  report only (the person still diagnoses a merge as a crash). Revisit: if a
  cloud run shows the re-fired session does not record `done`, or if stages
  start pushing `doing` to the plan branch. Source: #268
- **The local runner's settings are environment variables
  (`CLAUDE_STAGE_LAUNCHER`, `CLAUDE_STAGE_PERMISSION_MODE`,
  `CLAUDE_STAGE_IDLE_MINUTES`, `CLAUDE_STAGE_MAX_BUDGET_USD`,
  `CLAUDE_STAGE_MAX_WAIT_HOURS`, `CLAUDE_STAGE_MAX_PARALLEL`); the launcher is
  one executable with no arguments, and the plugin reads one secret only: the
  long-lived login token saved at Windows user scope, and only when stage
  sessions would otherwise not be logged in.** — no shell-quoting rules that
  differ between PowerShell and POSIX, and a login wrapper stays the user's.
  No dollar cap by default, in line with the tokens-only usage rule. The one
  secret: a desktop-app session does not pass the user-scope token on, and
  the repeated fix (a helper launcher written by hand mid-run) was the
  problem. The driver reads it from the registry into the stage sessions'
  environment, in memory, only when `claude auth status` fails first, no
  wrapper is set and the session holds no token of its own; it is never
  printed, logged or written, and other platforms read nothing. `/plan-stages`
  runs the same check (`plan_run_local.py login`) so a missing login shows at
  plan creation. Rejected: shipping or auto-writing a `.cmd` launcher (a file
  to keep, and a process tree to stop through it); documenting a launcher each
  user saves once (a manual step that returns on every new machine); writing a
  launcher into the temporary folder on each run (the repeated fix itself).
  Revisit: if Claude Code passes the token on itself, or if the plugin gains a
  settings file. Not checked: a stage started and stopped on a real Windows
  machine from the desktop app. Source: #266, #305, #321, #366
- **The local runner's usage gate reads the 5-hour and the weekly
  (all models) shares from each stage session's own stream-json
  `rate_limit_event` lines, seeded for the first stage by the orchestrator
  from the desktop app's `get_usage`. It judges each window on the share plus
  the average increase measured for the next stage's model this run (the
  all-models average, and a lower cutoff, while that model has none), against
  thresholds that live only in `skills/staged-rollout/scripts/usage_limits.py`.
  Running stages wrap themselves up: the driver writes `usage.json` and passes
  `PSR_USAGE_FILE` and `PSR_WRAP_FILE`, and `effortlog.py check` exits `4`
  at a window's wrap line (desktop `/stage-run` reads `get_usage` instead and
  can sleep in `usage_limits.py wait`). A held, wrapped or limited stage is
  waited out and run again up to `CLAUDE_STAGE_MAX_WAIT_HOURS` and once per
  reset; a stage cut short or wrapped is left out of the averages.** — the
  driver runs in the background and wakes nobody between stages, and the
  stream is a source it already reads, with no secret and no extra session.
  The per-model average replaces the largest single jump this run, which one
  outlier stage could inflate for the rest of the run; wrapping up replaces
  letting a stage run into the limit mid-change. Rejected: waking the
  orchestrator before every stage to call `get_usage` (a turn per stage, and
  no such tool in a terminal); calling the usage endpoint with the login's
  token (the plugin reads no secret for the usage gate; the one secret it reads
  is the login to pass on, above); a probe `claude -p` before each
  stage (a session's cost for one number); keep-alive pings to hold a
  session's cache through a wait (spend for nothing the stage needs, since a
  rerun resumes from its pushed branch). Not covered: cloud runs, `/stage-run`
  in a plain terminal, per-model weekly limits. The thresholds are starting
  values. `run --ignore-usage-gate` starts what the gate would hold, only
  when the user asks, and the final `STATUS:` line names those stages; it
  is the person's call to spend the window, never the driver's. (amended
  2026-12-22, #483) The override also covers the wrap-up: the driver sets
  `PSR_IGNORE_USAGE` for every stage and `effortlog.py check` then ignores
  usage readings, so a stage runs to the real limit; starting a stage only
  for it to wrap up a minute later finished nothing. A stage cut off there
  has no handoff note. Rejected: a second flag for the wrap-up; only
  withholding `PSR_USAGE_FILE`, which leaves desktop `/stage-run` free to
  read `get_usage` and pass the readings itself. Revisit: if
  a stage still runs past the limit with the gate on, or if Claude Code
  gives scripts a usage command. Source: #305, #375
- **The local runner keeps its status file and logs in the clone's git
  directory (`plan-run-local/<slug>/`), never in `.plan/`, and stops at plan
  completion instead of running closeout — except under `run: to-end`,
  below.** — nothing to commit or ignore,
  and closeout opens the PR into `main`, a moment the user should be present
  for. (amended 2026-12-20, plan `run-to-end` D-7) A completed `run: to-end`
  run is the hands-off closeout: the driver runs it, and the person is
  present for the merge ask instead. Revisit: if users ask for a hands-off
  closeout of a plan without the flag. Source: #266
- **A stopped or dead local stage's halt text carries the stage session's
  last words; the orchestrator relays them and still never opens a stage's
  log or transcript.** — the driver already keeps the final message, capped
  at 500 characters (cut after a whole word and marked), so the run can say
  what happened without its context growing. The run review's card for such a
  stage is read by a person, so it names the log, by its path inside the git
  folder since the review lands in a pull request, and says what to do before
  resuming. Its merge question adds resuming the stage as a `start_session`
  card, never in the orchestrator's session (the fresh-session rule). That
  question recommends the merge only on evidence that the stage finished
  and only its merge is missing: an open PR, every check passed, no
  conflict, and last words that report the work done or a merge question;
  otherwise it recommends resuming the stage first. The orchestrator judges
  this from `gh` and the last words, not the driver: the checks are read at
  the moment of the question, not at the halt, and the driver stays free of
  `gh` calls. Revisit: if 500 characters of last words prove too little to
  decide on, or if the orchestrator's judgement proves unreliable enough to
  need a driver status of its own. Source: #454, this pull request
- **A hung local driver is caught by a watchdog thread inside the driver,
  never by a second background command or a scheduled wake-up.** Every
  status-file write is the main loop's heartbeat. When it is older than
  `STALE_SECONDS`, the watchdog prints `STATUS: driver-hung`, stops every
  stage session in flight and exits, and that exit wakes the orchestrator. Each git
  command has a timeout shorter than that limit (`git-timeout`), and
  `driver status` reports a `running` file with a stale heartbeat as gone. —
  a hang costs one wake-up and a healthy run none. Rejected: a separate
  watcher command (a normal finish would wake the orchestrator twice, and
  there would be a second command to track); a scheduled ping (a turn each
  time, the cost #305 weighed, and a terminal has no scheduler); relying on
  the exit wake-up alone (it misses a hang). Revisit: if Claude Code gives
  background commands a liveness signal. Source: #319
- **The local driver records each stage session's process id and refuses
  to start, with or without `--resume`, while the session an earlier driver
  recorded is still running (`stage-session-alive`). It reports that
  session and never stops it.** — two sessions on one stage race on its
  branch and ledger row. Stopping the session is left to a person for two
  reasons: the driver cannot tell whether the session is mid-push or
  mid-merge, and a reused process id would make the driver kill an
  unrelated program. The whole run is refused, not only that stage, even
  now that stages run side by side: the driver cannot watch a session it did
  not start, so it could neither count that session's usage in the ramp-up
  nor read how it ended. Revisit: if the driver can prove a process is the
  session it started (a start time or a handle). Source: #319, #306
- **The local runner launches the runnable set side by side, one fresh
  session per stage, ramping up by measured usage: at most two before any
  stage is measured, then one more only while the 5-hour share plus the
  largest measured jump, once for each stage in flight and once for the
  next, stays within the gate's 95% ceiling. Starts are a minute apart.
  When a stage needs a person nothing more starts (except under
  `run: to-end`, below), the stages in flight run
  to their end, and the `STATUS:` line names every stop.** — a plan's
  independent stages took as long one after another as the whole plan, and
  starting all of them at once would spend the window together and fail
  together. The jump is measured, never assumed, so an unmeasured stage is
  never taken as cheap. Since #375 a stage's jump is its equal share of each
  reading's rise among the stages streaming when it arrived, not the whole
  window's rise across the stage: counting the stages beside it in full held
  a stage over four hours at 60% used. Use outside the run still counts, so
  it errs high. Each session keeps its own worktree, `depends` still
  orders the runnable set, the driver fires no `live` stage, and each
  session merges its own PR, so the merges stay one at a time. With several
  stages stopped at a merge, the orchestrator offers one merge per wake and
  resumes the rest, so each re-syncs before it merges. Rejected: running
  the wave as subagents of one session (collapses stages into one, see
  `SKILL.md` *Parallel stages*); a fixed count with no usage check (fails
  together); a floor cost for an unmeasured stage (a guess standing in for
  a measurement); stopping the sessions in flight when one stage stops
  (their work is real and nearly done). The two-at-once start, the
  one-minute stagger and the ceiling are starting values. The cloud runner
  is unchanged. Revisit: if two stage preflights in the shared clone still
  collide on git, or if the usage stream gives a per-session cost. Source: #306
- **A local run is stopped on request through a file: `plan_run_local.py stop`
  leaves it beside the status file, and the driver reads it before any start
  (closeout included) and during a usage-reset wait, lets the stages in flight
  end and merge, and exits `stop-requested`. Each run clears the file before
  its status file reads `running`, and `stop` records nothing unless it does.**
  — a kill on a stage's finish event can land after the next start, and stage
  sessions run in their own process session, so a killed driver is expected to
  leave one running unread. Rejected: a flag at launch naming the last stage
  (the wish to stop usually comes mid-run); stopping a stage mid-work (its
  work is real and nearly done). Revisit: if users ask to stop after a named
  later stage. Source: #482
- **Beside the usage ramp-up, the local runner also holds a start for the
  machine's room: fewer than `CLAUDE_STAGE_MAX_PARALLEL` stages in flight
  (default half the cores, at least one), and, where free memory can be read
  with the standard library (Windows `GlobalMemoryStatusEx`, Linux
  `/proc/meminfo`, macOS `vm_stat`), one stage session's measured peak
  (`STAGE_SESSION_MB`) times `MEMORY_MARGIN` free. Where it cannot be read,
  the cap alone decides. The first stage is never held, a held start waits
  for a stage to end, and a running stage is never stopped.** — a laptop can
  run out of memory before the usage window fills, and the stages then fail
  in ways that look like their own bugs. Free memory is read as sessions in
  flight stand now, so the margin covers the ones still growing towards
  their peak. Rejected: a fixed cap only (too many on a laptop, too few on
  a workstation); `psutil` (reverses the standard-library rule and adds an
  install step); reading CPU load and stopping stages that worsen it (a
  stopped stage wastes the usage it spent, and Windows gives the standard
  library no load reading). The peak, the margin and the half-the-cores
  default are starting values. Revisit: if a run still runs out of memory
  with the check on, or if stage sessions grow well past the measured peak.
  Source: #321
- **Never two `live` stages at once: `/stage-run` refuses at start when
  another `live` stage has a branch or worktree open; the session-start hook
  only notes it.** — `live` changes a running system, and the refusal reuses
  preflight's live-sibling signature rather than a new lock. Revisit: if a
  plan needs two `live` stages on unrelated systems. Source: #227
- **An unattended session never adds a stage, whichever command or runner
  fired it: the work is noted for the final review instead — and under
  `run: to-end` the final review fixes in place, in its one fix round.** — the scope referee's
  "different plan" verdict needs a person to choose. (amended
  2026-12-20, plan `run-to-end` D-11) An unattended final review in a `run: to-end` plan still adds
  no stage, but makes its one fix round's fixes in place, under the SF entry
  above; every other unattended session is unchanged. Revisit: if the
  referee gains a declared default. Source: #229; plan `run-to-end`, D-11
- **Stage actuals come from the session's own transcript, and usage is
  reported in tokens only — no dollar cost, no share of a usage limit. One
  exception: a runner may read the account's limit share, as Claude Code
  reports it, to gate or wait out the limit, never to report a stage's
  usage and never estimated from tokens.** — the transcript is the one
  source in the CLI, the desktop app and cloud sessions alike; a price table
  goes stale and means nothing on a subscription, and a usage limit is
  shared with other sessions, which is why a gate may read the account's
  share but a report may not split it by stage. Revisit: if Claude Code
  exposes a per-session cost or limit share everywhere. Source: #228, #305
- **A stage with no `Actuals:` line and no waiver is filled at closeout
  from the local runner's history, marked as runner-measured: each
  recorded session's transcript first, the runner's start and finish times
  only when no transcript is found. The runner never writes the ledger,
  and a waived stage stays waived.** — a session that crashes or times out
  never writes its own line, but the runner knows its session id; the
  history file is never reset because a restart is exactly when that id
  would be lost. Rejected: reading the status file (a restart wipes it),
  and the runner writing `Actuals:` lines. Revisit: if stages that already
  have some `Actuals:` lines need a crashed session's share added, which
  needs a session id on each line. Source: #335
- **Estimates are ranges in hours, judged against written anchors and scaled
  by the median ratio of actual time to the range *before* scaling, over past
  `stage-run` rows (three or more) in the effort log. Each plan records its
  scale (`Estimate scale:`) and each row logs it; rows without one are set
  aside. The plan total is computed by `estimates.py`, never by hand.** — no
  size column to fill and drift, and `effort` measures reasoning depth, not
  work. Measuring against ranges already scaled made each factor correct the
  last one, so a plan's median of actual over estimate ran anywhere from 0.11
  to 0.98 without settling. Rejected: a median over recent rows only (plans differ too much
  from each other; replayed on 88 stages it did worse), active minutes
  instead of elapsed (also worse), and adjusting the factor by hand. Revisit:
  if the median of actual over estimate midpoint across the last 20 stages
  that logged a scale leaves 0.67–1.5. Source: #228, #476
- **While a stage runs, `/stage-run` moves its linked ticket only to the
  template's `[work].status` names (`on_start` at a fresh start, `on_pr` when
  the stage PR opens), with one fixed-text comment each, never to a done
  status; the declared status authorizes it unattended, and a failed write
  never stops the stage.** — the board tracks the plan without hand moves,
  and closing stays the final merge's job; `work_core.py stage-status` holds
  the rules so no run drifts. Rejected: one ticket per stage (deferred), and
  asking before each comment (unattended could never post). Revisit: if
  per-stage ticket creation lands. Source: #292
- **The session-start hook announces from the plan branch, not from the
  checked-out branch's `.plan/` copy: exactly one `plan-*` branch (local or
  `origin/plan-*`, carrying both ledger and plan file) is read with `git show`;
  none falls back to the working tree; with several the hook says nothing.**
  — a copy left on `main` goes stale and named stages long done. With several
  plan branches the hook cannot tell which plan the session belongs to, and
  its old "ask the user which plan" note landed in sessions unrelated to any
  plan; `/stage-run` asks which plan branch to check out and
  `plan_run_local.py` refuses naming them, so the question still comes when a
  stage is run. Rejected: only warning when the copies differ (the wrong stage
  stays in the announcement); telling users never to leave a plan folder on
  `main` (not enforceable); a prompt-submit hook that adds the note when a
  prompt mentions a plan or stage (SessionStart input carries no prompt, so
  this would run on every prompt and guess by keyword); keeping a softer note
  (it still reaches unrelated sessions). Revisit: if one repo legitimately
  runs several plans at once. Source: #304
- **No hook switches model or effort per prompt.** — `model`/`effort` are
  launch hints, checked by a weight check that hard-stops, with one
  authoritative home; a router would silently override the declared flag and
  tie the plugin to a minimum Claude Code version, while `RUNNER.md` works
  with no plugin installed. Revisit: if Claude Code offers a documented,
  session-scoped model setter that a plan can honor. Source: #301
- **An attended weight mismatch offers to switch the session in place, in
  one question, where the desktop app's session tools exist; the manual
  "switch, then type go" stays as the fallback.** — the desktop app's
  `set_session_model` / `set_session_effort` tools take `"self"`, ask the
  person to confirm each switch, and apply it mid-turn (four live rounds,
  2026-12-07, read back with `get_session`; `CLAUDE_EFFORT` follows the
  switch). One procedure,
  [`self-switch.md`](skills/staged-rollout/references/self-switch.md), serves
  every check; `RUNNER.md` keeps a compact copy. It switches only what
  differs, offers once per check, and never runs unattended (the app refuses
  there). Still no hook: the switch is asked, never silent, so the decision
  above stands. Plans scaffolded before this keep the manual stop. In
  `work-issue` the offer comes before any other reason the ticket gives to
  stop or wait (a not-before date, a hold): those are the work session's
  steps once the tier matches (#412). `work-issue` and `/stage-run` ask no
  question of their own: their only alternative is the stop, so the app's per-call confirmations
  are the question, preceded by one line naming what will switch and why; a
  denied one stops on the mismatch line.
  Revisit: if the tools reach the CLI or cloud sessions. Source: #373
- **No path-limited commits of "only the files this session wrote".** — a
  worktree and a branch per stage already isolate each stage's changes.
  Revisit: if stages are ever run in a shared working tree. Source: #301
- **No separate reviewer role inside a stage.** — every stage is a fresh
  session, so the implementer and the final review are different sessions by
  construction. Revisit: if a stage starts doing its own review pass.
  Source: #301
- **A stage reads the ledger through `ledger_slice.py`, copied into each
  plan as `.plan/ledger_slice.py`; `PLAN.md` itself is read whole.** — on a real
  plan most of the ledger is other stages' notes blocks. The slice keeps
  everything a stage or its preflight acts on: blocks first and verbatim
  (both a `blocked` row and a `BLOCKED.md` section), the whole status table,
  its own and its dependencies' notes blocks, S0's *Starting state*, every
  `Added by` line and the plan-wide text. A script, not a subagent summary,
  so nothing is paraphrased; the copy in `.plan/` is what a cloud run with no
  plugin runs. The final review stage still reads the whole ledger.
  Splitting the Frozen decisions out of `PLAN.md` was rejected: every stage
  needs them. Revisit: if a stage needs a ledger entry the slice leaves out.
  Source: #341
- **`PLAN.md` holds only what every stage needs. Recording a block, adding a
  stage and a stage in another repository live in `.plan/protocol-*.md`
  files, copied into every plan and never removed; `PLAN.md` keeps each
  heading with the condition for reading its file.** — a stage re-reads
  `PLAN.md` on every turn, and most stages never meet those cases. The
  headings stay so that every pointer by name, and the session-start hook,
  resolve in old and new plans alike; the files sit in the plan because a
  cloud run has no plugin. **Existing plans do not migrate**: their `PLAN.md`
  holds the full text under the same headings and is followed as it is. A new
  rule goes in `PLAN.md` only when every stage needs it. The `## Repositories`
  table stays (scripts parse it), and so does the Plan review record (the
  brief is generated from it). For the same reason `/stage-run` reads its
  end-of-stage card rules from `references/next-stage-cards.md` at step 7.
  Rejected: a script that picks which parts to read (one more script, and
  printed text hits the tool output cap); one file for all the cases (a stage
  needing one loads the rest); telling the model to skip headings (nothing
  enforces it); rewriting plans in flight (conflicts with their open stage
  branches). Revisit: if a stage misses a rule because it did not open the
  file. Source: #431
- **The by-hand version of the steps `preflight.py` and `finish.py` run lives
  in `.plan/protocol-by-hand.md`, read in two cases only: no script copy will
  run, or the stage's `repo` cell names another repository, whose finish
  `finish.py` refuses.** — every stage re-read about 7 KB of steps the scripts
  already carry out. `PLAN.md` keeps the script calls, the verdicts, the full
  action for every class a script reports, and every rule that also governs a
  write no script makes: a direct commit on the plan branch (finish step 5) and
  regenerating the brief (step 0's `stale brief` class). The step numbers are
  the same in both files, because the scripts and the other protocol files
  cite them. A class added to either script gets its action in `PLAN.md` in
  the same change; a test compares the two. Rejected: deleting the by-hand
  text (those two cases would have no instructions); moving steps 0 and 7
  whole (a session could not act on a verdict line); a one-line table of
  classes (it loses the detail the action needs). Revisit: if a session
  misreads a verdict line, or falls back to the by-hand steps often. Source:
  #562
- **A stage runs its preflight as one script call, `preflight.py`, copied
  into each plan as `.plan/preflight.py` beside the `ledger_slice.py` it
  imports. It prints one verdict (`OK`, `REPORT: <lines>` or
  `STOP: <reason>`), then the ledger slice, and writes nothing but the fetch
  and the plan branch's fast-forward.** — run as separate tool calls, the
  checks re-read the whole session about eight times before any stage work
  (bookkeeping was 38% of a stage's tool calls on 0.25.2). What each class
  means, and every write a verdict line names, stays in `PLAN.md` and with
  the session: a missing upstream is a `STOP` that names the push, not a
  push from inside the script where no permission rule can see it. Rejected:
  a subagent running the checks (it paraphrases and costs a session);
  folding the finish steps in (a separate issue). Revisit: if a verdict line
  is routinely misread, or a check needs a judgement the script cannot make.
  Source: #429
- **A stage runs its finish bookkeeping as two calls of `finish.py`, copied
  into each plan as `.plan/finish.py`: `pre-merge` from the stage worktree
  (the `Actuals:` and `Artifacts check:` lines, the row's date, verified
  mark and the result the session passes in, a commit of the plan folder,
  the stage branch's push, the adapter's PR dry run then `pr-create`, the
  re-sync check) and `after-merge` once the PR merged (the clone's
  fast-forward, `estimates.py check`, `parked.py append` of the entries the
  session wrote, the `done` flip, commit, push and up to two replays past a sibling
  that pushed first). Each prints one verdict in the preflight format.** —
  run one tool call at a time, the steps re-read the whole session about
  ten times around the merge question. Unlike the preflight, this script
  pushes, but only the stage branch and the plan branch, never with
  `--force`: those two pushes are the protocol's own, needing no approval,
  and splitting them out would put a turn back between each write and the
  next. A permission rule on `git push` does not see them, as one on `gh pr
  create` never saw the adapter. `after-merge` reads the merge from the
  plan branch's row: pre-merge's `doing` row arrives only through the
  squash merge, so `todo` means not merged; that needs no `gh`, which a
  cloud run lacks. Stays with the session: the Acceptance evidence, the
  row's result, frozen-decision amendments, the merge question and the
  merge, a re-sync or replay conflict, the teardown (the script prints it,
  never runs it) and the end announcement. Rejected: one call after the
  merge (the PR and the re-sync check must come before the question); the
  script writing the parked entries from the notes block's one-liners (an
  entry must stand on its own: the session writes it); confirming the merge
  through `gh` (absent in the cloud). `pre-merge --verified yes` also stops,
  before anything is written, when the stage's notes block holds no text
  beyond the script's own bookkeeping, `####` headings, parked work and the
  `Added by` line, so a stage is not recorded as verified with nothing pasted.
  Rejected: a stop in `after-merge` (the PR has already merged, so it prevents
  nothing); judging whether the text is real check output (a script cannot do
  that reliably; the final review does); requiring a fixed `Acceptance`
  heading (existing plans and the shipped examples write evidence without
  one). Revisit: if a permission rule must gate these pushes, or a stage's
  evidence ever reaches the plan branch without its PR. Source: #430, #565
- **A plan opts in to running to the end with `run: to-end` on its plan flags
  line, which needs `merge: auto`; `run: watch`, or no `run` entry, is today's
  behaviour. One function, `run_to_end()` in `plan_run_local.py`, reads the
  flag; every behaviour it switches asks that function.** — the plugin is
  published and plans are in flight, so a plan that never set the flag must
  run exactly as before; one reader keeps later behaviours from parsing the
  line differently. A `to-end` plan without `merge: auto` and an unknown value
  are refused and named, never read as off. Rejected: an opt-in flag nobody
  sets as the only route (new plans are asked at creation instead); flipping
  every plan, in-flight ones included; a launch-time choice, which records
  nothing in the plan; one flag per behaviour. A new plan is asked once at
  creation, and running to the end is the default. Revisit: if real runs show a
  behaviour that should be switched separately. Source: plan `run-to-end`,
  D-3
- **Under `run: to-end`, the local driver — not the stage session —
  squash-merges a stage PR into the plan branch, and only after the pushed
  diff passes the frozen critical-list check and every check on the PR,
  required or not, is green. This lifts the driver's "never opens or merges a pull request"
  line for stage PRs into the plan branch under `run: to-end` only; it still
  opens none, and never touches the plan→main PR.** — a run to the end must
  not merge a stage that touched a critical path, and a session cannot be
  trusted to check its own diff; a script can, pinned to the head it checked
  (`--match-head-commit`). Every check counts because branch rules seldom
  cover plan branches, where GitHub would merge over a red or running one; a
  PR that shows no check gets a minute to show one. The list (`critical_paths.py`) is the plugin's
  risk paths, the agent-control class and `Critical:` lines, frozen at the
  run's start against the default branch's commit and rebuilt from that
  anchor on every check and on `--resume`; a match leaves the PR open and
  parks the stage. The class reuses the `gate` field: `auto`/`local`
  standard, `live`/`human` critical, anything else — or a standard gate whose
  `## Artifacts` name a critical path — unclear, left for a person.
  A stage in another repository lands the same way since #466, against that
  repository's own list and default-branch anchor (home's paths mean nothing
  there), and only the PR its ledger row names; without a readable list it is
  a blocker. The running driver tells each session whether it merges, with
  `PSR_DRIVER_MERGES=1` at launch; a session never infers it from repository
  or plugin files, which can be newer than the driver (#464). Rejected:
  a new tag for the class (the `gate` field already says it); the session
  merging after a self-check (the session is what the check guards against);
  a list read live from the default branch (a mid-run edit would move it).
  Revisit: if real runs park stages for paths that were never risky. Source:
  plan `run-to-end`, D-4; #466
- **One change to an agent-control file merges without a person: the final
  review of a `run: to-end` plan adding the decisions pointer line to a
  `CLAUDE.md` or an `AGENTS.md`, when that line, written by
  `critical_paths.py pointer` and naming the root `DECISIONS.md` or the
  document on the plan's `Decisions document:` line as the run started, is the
  file's whole change. Both files stay in the class, a `Critical:` line or a
  protected folder that covers one still holds it, and anything wider needs a
  new approval from the maintainer.** — without it every project lacking the
  line stops one step before its closeout. The wording is a constant in the
  script, not read from the format file, so nothing edited during a run moves
  what is let through. Rejected: any document in the repository (the line could
  then point agents at a file the run itself wrote); leaving the line for a person at the merge (a
  manual step per project); taking `CLAUDE.md` out of the class (a stage could
  then rewrite the instructions that steer the next one). Revisit: if a run is
  held over another line it was told to write. Source: #527
- **The final merge ask of a `run: to-end` plan names every `CLAUDE.md` and
  `AGENTS.md` the final PR changes, bar the decisions pointer line alone:
  `run_review.py asks` compares each repository's whole plan branch with its
  default branch after closeout, judges it against the list frozen at the
  run's start, and follows a symlink with one of those names to the file it
  leads to. It informs and never blocks; a comparison that cannot run is said
  in the ask, never shown as "no change".** — the check on each stage's PR does
  not see a commit made straight on the plan branch, closeout's own changes or
  an edited symlink target, and one check at the end covers every route.
  Rejected: blocking each route on its own (a session may run `git` and
  `python3`, so another route is always left); stopping the run on such a
  change (the work is done and a person is about to be asked anyway). Revisit:
  if another critical path reaches a final merge unnoticed. Source: #544
- **Under `run: to-end`, a stage session is launched on an allow list and
  posts nothing: `dontAsk`, an explicit `--allowedTools` list, no settings
  file (`--setting-sources ""`, the plugin by `--plugin-dir`) and a strict,
  empty MCP configuration. Under the run marker the ticket adapters queue
  every write but `pr-create` and the `on_start` status write; the driver
  moves them into a queue file outside `.plan/`, tagged with their unit, and
  refuses any target but the plan's own issues and PRs, and any token
  format. New issues are the driver's alone (#469): before closeout it queues
  the proposed set of `PARKED.md` as one `create-issues` item, for the plan's
  own repository only, and the merge yes files it; `run_review.py post
  --confirm` is refused in a session that carries the run marker.** — an instruction not to post is a request, a refused tool call
  is not, and an allow list fails safe when a new way to post appears where
  a deny list does not. `--allowedTools` adds to the settings files' allow
  rules: in the denied-post check a user-level `gh issue comment` rule let
  the comment run until no settings file was loaded. The queue lives beside
  the driver's status file so it survives closeout, and the driver writes it
  from the session's spool so a session cannot tag another unit's items.
  Rejected: filing the proposed set from the headless closeout (nothing is
  posted before the yes); a deny list over an auto-mode session (a blocklist
  misses what it does not name); hooks (nothing a run session loads may change them);
  the session writing the queue itself. A comment is queued at every moment,
  `on_start` included. The list alone does not hold, since `python3` and
  `git` can start any program: the next entry closes that. Revisit: if Claude
  Code gains a mode where `--allowedTools` replaces every other allow rule.
  Commands a project needs beyond the list: the entry on `RUN-TOOLS.md`,
  below. The list also holds an exact `printenv` entry for each variable the
  plugin's own instructions tell a session to read: a real run ended at its
  final review because reading the effort was refused. Source: plan
  `run-to-end`, D-5; #468
- **Under `run: to-end`, the local driver passes a home stage's worktree with
  `--add-dir`, making `../<repo>-s<N>` as an empty folder before the launch when
  the stage has none.** — `dontAsk` refused `cd <worktree> && …` there, and
  Claude Code ignores `--add-dir` for a folder that does not exist at launch
  (headless sessions, Claude Code 2.1.334, on Windows); `git worktree add`
  fills an empty one. Rejected: `cd`, `sed` or `EnterWorktree` on the allow
  list (wider for every session, and the folder stays out of reach); the driver
  cutting the branch and worktree itself (preflight would read a fresh stage as
  a resume); a location argument for the finishing scripts (`git` and file
  commands there stay refused). Revisit: if a session must work in a stage
  folder of another name. Source: #524
- **The local driver starts a home stage's session in the clone, except when it
  resumes that stage's own work: then in the stage's worktree, made again from
  the branch if it is gone, with the clone passed through `--add-dir` under
  `run: to-end`. It resumes only while the plan branch reads `todo`, and only a
  stage named by `--resume` or one that had no branch or worktree when this run
  first started it.** — a stage's `doing` row is on its own branch, so
  preflight in the clone cannot tell a stage cut off by a usage limit from a
  crashed attempt and stops at both; the driver can tell, and preflight in the
  worktree resumes. Rejected: loosening that stop in preflight (a crashed
  attempt would be run over); starting every stage that has a worktree there (a
  crashed attempt would be resumed with nobody having asked). A stage in
  another repository still starts in the home clone. A cut-off stage with
  uncommitted changes: the next entry.
  Revisit: if a stage's `doing` row is ever written on the plan branch.
  Source: #567
- **A home stage that a usage limit cut off with uncommitted changes in its
  worktree is not started again: the local driver continues the cut-off session
  itself (`claude --resume <session id>`), once, from the folder it was first
  started in.** — preflight stops a new session at the changes, and must, since
  it cannot tell a limit from a crash; the cut-off session passed its own
  preflight, and only the driver saw what ended it. It is the one exception to
  a fresh session per stage. The driver continues only a session it launched and
  saw end on the limit in the same run, whose worktree had no uncommitted changes
  when it launched it (else they may be a crashed attempt's), and only if the
  plan branch still reads `todo` with no block, the clone is clean and the
  worktree is byte for byte as the limit left it; otherwise it stops and says
  where the work is. Limit
  messages in the transcript from before the relaunch are ignored, or a crash
  would read as a second limit. Rejected: the driver committing the leftovers to
  the stage branch (a stray secret would be pushed with a later commit, and
  deleting it afterwards does not unpublish it); preflight accepting changes the
  driver vouches for (existing plans carry their own copy of the script);
  committing just before the repeat (sweeps in edits made during the wait);
  changing only the session's instructions (it cannot tell a limit from a
  crash); a stash (the plan rules forbid it); relaxing the clean-tree check (a
  crashed attempt would be run over). Not covered: a run whose driver ended or
  was started again, and a stage in another repository; both stop as before. Not
  measured: a real usage limit (the sessions tested were killed), and Windows.
  Revisit: if a continued session is seen to fail after a real limit. Source: #569
- **Under `run: to-end`, a session has no GitHub login: it gets a dummy
  `GH_TOKEN` and a stand-in `gh` that asks the driver, which keeps the login
  and runs reads, the unit's own pull request and its own issue's status
  fields, and refuses the rest (`gh_proxy.py`, `gh_standin.py`).** — with the
  allow list alone, a Python one-liner and a git `!` alias both reached
  GitHub, by name and by `/usr/bin/gh`; now the stand-in refuses them by name
  and GitHub answers 401 by path (headless sessions, Claude Code 2.1.357, on
  Linux). It needs nothing installed and is meant to work the same on every
  platform; Windows is not measured yet. Rejected: Claude Code's sandbox (does
  not run on native Windows; its network filter cannot tell a read from a
  post; with file isolation on, a stage cannot commit in its worktree, and
  each script exempted is a new way out); narrower `git` and `python3`
  patterns (no stage could run Python tests); a stand-in on the PATH alone
  (`/usr/bin/gh` walks past it). Not closed: this is no sandbox, so a session
  that sets out to recover the stored login still can, and `git push` still
  publishes what it pushes. A tool added to the allow list needs no `gh` rule
  of its own, since it finds no login either. Revisit: if a real run is seen
  recovering the login, or the sandbox reaches native Windows. Source: #467
- **A `run: to-end` plan names the commands it needs beyond the fixed allow
  list in `.plan/RUN-TOOLS.md`, and a person approves exactly that list, in a
  turn of its own, before the run. The approval is a record beside the
  driver's status file, tied to the list's hash; the driver reads it once per
  start, `--resume` included, uses its own copy in memory, puts a changed
  record back, and starts nothing on a list that does not match.** — without
  it a project with its own build tool could not check its work unattended.
  Installs happen at the approval, so none waits on a person mid-run, and a
  record per machine asks again where the tools may be missing. `gh`, shells,
  wrappers, network clients and publishing commands are refused even when
  approved (`run_tools.py`). That is a list of names and misses what it does
  not name, so the approval is the other half, and its text says that a build
  tool can run any project script. A hook blocks a session's edits to both
  files and the list is a critical path; both are second layers, since
  `python3` and `git` write files too. Rejected: a protected file alone (an
  interpreter gets around the hook); widening the fixed list for everyone; the
  approval kept in `.plan/` (a session can write to the plan branch, so it
  could approve its own list). Not closed: a session that outlives a dead
  driver could forge both files; the list is shown again at the next start.
  Revisit: if real plans keep needing a refused command. Source: #473
- **Under `run: to-end`, the driver keeps `.plan/RUN-REVIEW.md` current and a
  completed run ends in one `Merge?` per repository: the driver regenerates
  the review after every unit (atomic temp file and rename in its state
  folder, token scan, then a plumbing commit onto `origin/<plan branch>`
  and a push, retried on a rejected push), publishes it a last time, runs
  closeout itself as one headless `/plan-close --unattended` session on the
  allow list, and the orchestrator asks `merge and post as listed` / `don't
  merge` per repository, `## Repositories` rows first and home last. The
  queue is posted by `run_review.py post` only for a repository whose PR
  merged on that yes, once per item (`posted.jsonl`). A stopped run starts no
  closeout and asks nothing.** — a person away for hours comes back to one
  page and one decision per repository; a commit made without the working
  tree cannot collide with a stage session editing the clone, and a review
  the driver writes cannot be forged by a session. `/plan-close` is a typed
  command, so the orchestrator cannot invoke it, and a headless closeout
  cannot ask; the driver runs it and the attended orchestrator asks.
  Rejected: committing the review from the clone's working tree (a sibling's
  uncommitted edit there blocks or joins the commit); the review written by
  closeout alone (nothing readable while the run is going); closeout asking
  the merge (a headless session cannot ask). Revisit: if the per-unit push
  noise is unwelcome on the plan branch, or `/plan-close` becomes invocable
  by a session. A real driver-started closeout passed on 2026-12-23 (a
  throwaway repository, one stage and the final review, after the read above
  was allowed): closeout finished, the run review was in the final PR body as
  generated, and the queued comment was still unposted before the merge yes.
  Source: plan `run-to-end`, D-7; #468
- **Under `run: to-end`, a stage may take a default on a question that touches
  no frozen decision, risk path or shared contract, and may build two variants
  only when the choice is decided by looking, both fit behind one switch or as
  two previews, and the run holds fewer than `max(2, 15% of its stages)`.
  Each stage writes `.plan/defaults/S<N>.md` once; the run review renders them
  as decision cards and shows an incomplete or hard-stop card as rejected.** —
  asking stops an unattended run, and a card with where to look lets the
  operator decide afterwards. The cap values live only in `run_review.py`.
  Revisit: the cap, after the first real runs. Source: plan `run-to-end`
- **Under `run: to-end`, the local driver keeps starting every stage that does
  not depend on a blocked one, and a run with blockers left stops with the plan
  open: nothing is closed or deleted on its own. Partial close is only an
  explicit, attended `/plan-close`, which lists the blocked and critical rows
  first and carries them over as parked work; `--resume` after a dead driver
  lists each in-flight stage as a blocker.** — stopping at the first blocker
  wastes the hours the person is away, while closing a plan with work left
  undone is that person's call. Revisit: if real runs leave plans open that
  should have closed. Source: plan `run-to-end`, D-6
- **Every side-by-side in a run review says "I built A and B. You need to
  decide which to keep.", then where to look for each (path, command or link),
  what each changes, the recommendation and how to answer; every blocker and
  default names where to look too. The final review's template runs a
  cold-read check against this, and a miss is fixed at its source, never in the
  generated `RUN-REVIEW.md`.** — the review is read cold, often on a phone,
  and the file is regenerated. Revisit: if real reviews still need the
  session's context to answer. Source: plan `run-to-end`, D-8
- **In a `run: to-end` plan, the end of bootstrap and of every stage offers the
  whole run (`/plan-run-local`), as the desktop-app card or the VS Code button
  and the printed command, not only the next stage; bootstrap's card starts it
  right away when the first wave has no `human` or `live` stage.** — offering
  one stage at a time brings back the per-stage handoff the flag removes.
  Revisit: if a route to a one-click offer appears in the terminal. Source:
  plan `run-to-end`, D-17, and #470
- **In the VS Code extension the offer is a button a mod draws
  (`hooks/vscode-offer.tsx`), asked for by a tool the mod registers only there,
  and it runs `/plan-run-local` in the current session.** — the extension has
  no cards. A `vscode://anthropic.claude-code/open?prompt=…` link would open a
  fresh conversation, but the chat panel (2.1.357) blanks every link that is
  not `http`, `mailto`, `irc` or `xmpp`; opening that URL through the operating
  system instead needs a different command on each one and cannot reach a
  local window from a remote one. Revisit: if the panel makes those links
  clickable, or a mod can open a new conversation. Source: #470

- **When the local runner is left with only `human`, `live` or `local` stages
  that are ready, the orchestrator offers each as a card, waits with a
  model-free `driver watch`, and restarts the driver when a stage the person
  ran is `done`; it never runs such a stage itself.** — the single-stage
  command already offers cards and the whole-run command only named the
  stages, leaving the person to retype commands and restart it. At most one
  `live` stage has a card at a time, since two never run together. The watch
  polls the pushed ledger (a stage's own push is the completion signal) and
  ignores a row moving to `doing`, so a card click does not restart anything.
  Rejected: the driver waiting at `gated` itself (breaks the one `STATUS:`
  line on exit); a shell loop under `Monitor` inside the command (untested,
  rewritten by the orchestrator each run); cards for gated stages while the
  automatic ones still run (two writers on the plan branch ledger; assumed).
  The orchestrator stays on `sonnet` at `low`: a Haiku trial is still open
  (see the launch decision above). Revisit: if the watch's one-minute poll
  costs noticeably, or if a Haiku trial passes the usage step and the end
  announcement.

## Multi-repository plans

Paths: `skills/staged-rollout/scripts/multi_repo.py`, `skills/staged-rollout/scripts/multi_repo_close.py`, `skills/staged-rollout/scripts/plan_run_local.py`, `skills/staged-rollout/scripts/renumber_stages.py`, `skills/staged-rollout/references/templates/PLAN.md`, `skills/staged-rollout/references/templates/LEDGER.md`, `skills/staged-rollout/references/templates/RUNNER.md`, `commands/plan-stages.md`, `commands/stage-run.md`, `commands/plan-run-local.md`, `commands/plan-run-cloud.md`, `commands/plan-close.md`, `scripts/validate_plugin.py`, `examples/multi-repo/`

- **A plan has one home repository: the plan, the ledger and every `.plan/`
  write live there on `plan-<slug>`; other repositories get stage branches
  and pull requests, never plan files.** — one progress record, read by one
  session-start hook, with no cross-repository sync. Revisit: never.
  Source: #382
- **Stage evidence and every ledger write for a stage in another repository
  (start record, PR link, `done`, blocks) are committed directly on the home
  `plan-<slug>`, not on the stage branch.** — the stage branch lives in
  another repository, where the ledger does not exist; this is the one
  exception to "evidence is committed on the stage branch". Revisit: never.
  Source: #382
- **`PLAN.md`'s `## Repositories` table (`repo | url | final-merge`) lists
  the other repositories only; an empty or absent table is a
  single-repository plan with behaviour unchanged.** — home keeps its
  `final-merge` on the plan flags line, so single-repository plans need no
  edit. A row's URL identifies the repository and is never a push target on
  its own; a URL carrying userinfo is rejected, and bootstrap strips it from
  `origin`. Revisit: never. Source: #382
- **A `repos` row is added only in an attended bootstrap; no stage and no
  unattended runner adds one, and only bootstrap creates another
  repository's `plan-<slug>`.** — a row grants a stage write access to
  another repository. Revisit: never. Source: #382
- **The stage index's `repo` column stays last (after `estimate`); empty
  means home, and a value must name a `repos` row.** — `renumber_stages.py`,
  the session-start hook and older readers read index columns by position.
  Revisit: when every index reader maps columns by header name. Source: #382
- **The `repos` table is parsed and validated in one module,
  `skills/staged-rollout/scripts/multi_repo.py`, which every reader and the
  validator call; another repository's stage starts only through
  `multi_repo.py start`.** — the name regex (one safe path segment), the
  child-of-parent path check and the branch and `origin` checks are security
  checks, and a second copy would drift. Revisit: never. Source: #382
- **Another repository's clone is the sibling folder `../<name>` of the home
  clone; a missing clone or an `origin` that does not match the row URL
  stops with the path or both URLs named, checked at bootstrap, stage start
  and closeout.** — no clone-path map and no cloning keeps the per-machine
  state at zero. A stage branch `plan-<slug>-s<N>(-redo-<K>)` is cut from
  that repository's `origin/plan-<slug>` into the worktree
  `../<name>-<slug>-s<N>`, so two plans never collide. Revisit: if clones
  must live elsewhere than beside the home clone. Source: #382
- **Where a stage outside home lives is the `## Stage locations` table of
  the home `LEDGER.md` (`| Stage | Repo | Branch | PR |`, between `## Status`
  and `## Notes`), written only by `multi_repo.py`; every check that looks
  for a stage branch reads it, validated, before use.** — the four ledger
  readers read only `## Status` as status, so the section is never under it.
  A PR lookup that fails or is unauthorised is a stop naming the repository
  and the call, never read as merged or not merged. Revisit: never.
  Source: #382
- **A session for a stage in another repository stays in the home clone and
  edits that repository's worktree by path; its blocks go straight on the
  home ledger, never in `.plan/BLOCKED.md`.** — the ledger and the protocol
  live at home, and a block written to the stage branch would land in the
  wrong repository. Revisit: never. Source: #382
- **The plan is the checked-out `plan-*` branch: `/stage-run` asks when
  several exist and none is checked out, `/plan-run-local` stops with
  `several-plans`, and `/plan-run-cloud` takes `--plan <slug>`.** — one
  active plan per clone keeps `.plan/` at the root of its plan branch.
  Revisit: if one repo legitimately runs several plans at once. Source: #382
- **`/plan-run-local` checks every `repos` row before any stage starts and
  stops the whole run on any problem, naming all of them at once.** — holding
  only the stages in a bad repository would let a half-plan run unseen.
  Revisit: if real runs show whole-run stops too costly. Source: #382
- **`/plan-run-cloud` refuses a plan whose `repos` table is not empty.** — a
  cloud session has no sibling clones. Revisit: if cloud sessions can check
  out several repositories. Source: #382
- **`/plan-close` opens one plan→default-branch PR per touched repository,
  in `repos` row order with home last, and merges none on its own: each
  merge is its own yes, with that repository's `final-merge` type.** — row
  order is the dependency order, and atomic merges across repositories do
  not exist. "Touched" means its `plan-<slug>` is ahead of its default
  branch; an untouched row is reported "no changes, no PR". Revisit: never.
  Source: #382
- **Closeout logic lives in `multi_repo_close.py`, which never merges or
  opens a PR; other repositories' PRs open before `/plan-close` removes
  `.plan/`, their links go in the ledger's `## Closeout PRs`, and the home PR
  opens last.** — a partial round leaves the ledger in place, so closeout is
  re-runnable: it skips a merged PR and reuses an open one. Revisit: never.
  Source: #382

## Tickets

Paths: `skills/create-issue/SKILL.md`, `skills/staged-rollout/references/question-check.md`, `skills/staged-rollout/references/question-check-samples.md`, `commands/plan-stages.md`, `skills/work-issue/SKILL.md`, `skills/work-nightshift/SKILL.md`, `skills/work-nightshift/references/review.md`, `skills/staged-rollout/scripts/nightshift.py`, `skills/staged-rollout/scripts/nightshift_review.py`, `tickets/references/gap-rubric.md`, `tickets/references/thread-digest.md`, `tickets/references/adapter-contract.md`, `tickets/scripts/ticket_core.py`, `tickets/scripts/header_hook.py`, `hooks/work-header`, `tickets/scripts/github_adapter.py`, `tickets/scripts/jira_adapter.py`, `tickets/scripts/work_core.py`, `skills/staged-rollout/scripts/effortlog.py`, `.github/workflows/parent-status.yml`

- **The gap review trims as well as asks, through nits only, and never by a
  word count.** — every earlier check could only add text, which inflated
  small tickets; a trimming nit costs no question and is listed for the user
  to restore at the approval gate, while a size limit would force cuts or
  padding the work does not justify. Revisit: if trimmed tickets start
  losing information that later comes back as a question. Source: sample of
  20 AI-written tickets, 2026-11-11
- **A `create-issue` question reaches the user only when the work cannot start
  without the answer, or when it is about an acceptance criterion, the ticket
  itself (a duplicate, a split) or a guarded field. A claim with no source is taken out, a handoff
  or findings file is not proof that the user said something, and everything
  settled without asking is named in the preview.** — in a real run the
  reviewer raised four questions and most were noise: they defended claims a
  handoff had invented, asked for a rollback plan for something not built
  yet, and pointed at lines the user could not see. Rejected: "keep it" as
  the default for an unsourced claim (it files a session's guess as the
  user's wish), and lowering the number of questions alone (it cuts by count,
  not by worth). Revisit: if claims taken out are often put back at the
  approval gate. Source: maintainer review of a failed run, 2026-12-23
- **A question that `create-issue` or `/plan-stages` writes is read by a
  cheapest-tier subagent that gets only the question, before the user sees it;
  a wrong or incomplete reading means a rewrite, at most two, then it is asked
  marked as possibly unclear. One reader call per attempt covers the whole
  message, what the question means is written down before the reader runs, and
  fixed-wording gates are not tested.** — the rule that a question must make
  sense on its own was already written in step 4.6 and still failed, because
  the session that wrote the question judged it with the background in mind.
  The cheapest model is right here, unlike for the gap review: a weaker reader
  is a stricter test. The reader is the `Explore` type because it starts
  without `CLAUDE.md`, memory or git status, which the general type loads
  (checked by asking one of each). Rejected: more wording in the skills (what
  fails today); testing fixed questions (their options never change); one
  reader per question (the cost grows with the message). Revisit: if questions
  still come back as unclear after passing, or clear ones are often failed.
  Source: #520
- **An acceptance criterion is never "not decided yet": an unknown that
  decides whether one is met is asked, and every other open point goes in its
  own `To be confirmed` section.** — a dry run settled the reviewer's only
  blocker, where a list would be kept, by writing "not decided yet", so the
  ticket could be approved with a criterion nobody could check. Rejected:
  asking about every unknown (brings back the noise the rule above removed);
  open points inside Context (they read as background). Revisit: if points
  listed as to be confirmed often turn out to change a criterion. Source:
  maintainer, 2026-12-23
- **Every ticket `create-issue` files is a build, a spike or a decide ticket,
  and only a decide ticket needs the user while it is worked. A spike or
  decide ticket says so in a title tag, and `check` refuses a build ticket that
  still has an open choice, with no waiver.** — an open choice used to travel in
  the AI prompt as "ask before you build on it", so a ticket filed as buildable
  stopped halfway to ask. A choice with no answer in the preview stays open
  and is not settled by a default, because a default nobody confirmed is the same
  hidden choice. Rejected: only build and decide (a spike needs no person but
  delivers no change to merge); a label or an issue type as the marker (both
  have to exist in the target first); `needs:user` (it means one step only a
  person can do). Revisit: if build tickets still stop to ask what was meant,
  or if most asks are held up over choices the worker could have made.
  Source: #519
- **The gap review cuts no question. A ticket with more than
  `review.max_questions` (5) still open after the session has settled what it
  can is called not ready, and the ways on are to answer them, investigate,
  split or not post.** — a cap drops gaps and leaves vague tickets. Rejected:
  filing it marked "not ready" (puts vague tickets on the board); a lower cap
  (more gaps lost); no limit and no flag (nothing says the ask itself is the
  problem). Revisit: 5 is provisional, since past reviews were capped at it;
  look again once the effort log holds enough uncapped counts. Source:
  maintainer, 2026-12-23
- **The built-in default template asks for one to three acceptance criteria,
  and the gap review flags more as a likely plan without refusing the
  ticket.** — a longer list usually holds steps, or more than one ticket.
  Rejected: a hard limit in `check` (refuses tickets that need the fourth).
  Revisit: if the question is mostly waived. Source: maintainer, 2026-12-23
- **The AI prompt is the one section that repeats on purpose: it restates
  every guardrail and stops when it disagrees with the description.** —
  `work-issue` follows no instruction outside the prompt, so a guardrail
  written only in the description never reaches the agent. Revisit: if
  `work-issue` ever reads the description as instructions. Source: same
- **The AI prompt is not put in a collapsed block, on GitHub or on Jira.** —
  a Jira expand forces the whole description into HTML, so posting,
  read-back, repair and section parsing would all need a converter, and an
  untrusted-evidence marker lost on the way would let planted log text be
  read as the prompt. Rejected: collapsing on GitHub only (it still changes
  a format several scripts and older plugin versions read, for a cosmetic
  gain). Revisit: never. Source: maintainer, after a design review,
  2026-12-23

- **A stated ordering against another ticket with no `blocks` link is a
  `blocker` (`missing-blocks-link`), found by the reviewer comparing the
  drafts' text with their links across the whole batch.** — the order tickets
  are worked in broke when orderings written only in the text were left
  unlinked, and a `gap` can be left on its default so posting went ahead.
  Rejected: a deterministic text parser in `check` (orderings come in too many
  phrasings, so it misses most or warns on noise); relying on the drafter
  brief alone (briefs are per run). Orderings against a team, system or
  approval stay a `dependencies` gap. Revisit: if blockers on this check are
  mostly waived as false positives. Source: #417

- **A pull request body layout is the `pr_template` config key, not a field in
  the ticket template.** — it shapes only the body, so putting it in the
  `[work]` section would change the ticket schema for a body-only concern;
  the layout never loosens "a body claims only what ran", the ticket
  reference or the footer. Revisit: if layouts need to differ per tracker.
  Source: #438

- **`work-issue` has every merge confirmed exactly once: in its `Merge?`
  dialog or, with `[work].merge_confirmation = "machine"`, at the prompt the
  user's machine raises on the merge command. An unattended run never
  merges.** — a person whose hook or permission rule already asks was
  confirming the same merge twice. The plugin cannot see whether such a prompt
  exists, so the key is off by default and its documentation says what turning
  it on without one does. It states a fact about one machine, so it counts
  only in a template the user's own config names; from a repository's config it
  is ignored with a notice. The script honours it only when
  `CLAUDE_CODE_SESSION_ATTENDED` is `1`: a live `claude -p` test did not
  recognise by itself that nobody was watching. Rejected: removing the dialog for everyone (an
  installation with no prompt would merge unasked). Revisit: if Claude Code
  lets a plugin see that a prompt will fire. Source: #523

- **The `Merge?` question is never plain text, and `work-issue` never arms
  keep-alive, whatever an output style or `CLAUDE.md` says.** — an answer
  typed into the session is a turn the user started, and the app then holds
  the note that wakes the session that started the work. Accepted cost: one
  prompt-cache rewrite when the dialog waits longer than the cache lives.
  Revisit: if the app sends that note for user-started turns. Source:
  2026-12-14

- **The merge question is the last one a `work-issue` run asks. After a merge
  it asks nothing, starts no background command and ends on a statement;
  closing a ticket the merge leaves open, and any follow-up, are asked before
  it and acted on after it.** — the person takes the merge as the end and
  closes the session, so a later question is never answered and whatever
  waits on that session keeps waiting. A step that fails after the merge is
  reported, and a ticket not yet closed stays open. Rejected: dropping
  `Closes #N` and closing the ticket as the last step, which leaves it open
  whenever something fails after the merge and gives up a link people and
  tools rely on. Revisit: if the app keeps a closed session's question
  answerable. Source: #518

- **`work-issue` opens with a header the script builds: the linked ticket, its
  title and its plain terms.** — a person with many sessions open has to see
  what each one is working on, and a layout left to the model drifts or gets
  skipped. Rejected for now: a band pinned above the prompt (not verified to
  draw in an SSH session). A `PostToolUse` hook (`hooks/work-header`) shows the
  same header as a `systemMessage`, which the model does not receive, because
  asking the model to post it was not enough: 1 of 6 headless runs did. The
  model is told not to send it, so it does not appear twice.
  Revisit: if the header scrolling out of view is a problem in use.

- **`work-issue` does its setup in one `work_core.py start` call, which only
  reads; the claim stays the adapter's own `--confirm` call. The digest prints
  each piece of ticket text once, inside markers carrying a random tag.** —
  every separate call re-reads the whole session, so about nine setup calls
  cost far more than the text they fetch. The write stays visible to
  permission rules and to the user. The tag keeps ticket text from passing as
  one of the script's own lines. Rejected: chaining the old calls in one shell
  line (error handling in shell glue, no tested output), and trimming the
  ticket text (a small share of a session). Revisit: if a digest gets too big
  for one tool output. Source: by-carlos/claude-lab#444

- **An unattended run over a list of issues (`/work-nightshift`) asks once, works on
  one branch with one commit per issue, and leaves one pull request: it never
  merges and never writes to an issue. An issue that needs a decision, is
  refused a command, touches a critical path or fails after two fixes is
  discarded whole, with its dependents. The session runs the checks itself, and
  `nightshift.py done` passes a commit before it is pushed. Only the typed
  command starts it, on the issues typed after it.** — a list of small
  issues is too little for a plan, and nobody is there to answer. Bad work has
  to come out before the merge: replaying a ten-issue batch, 9 of 10 later
  reverts conflicted. `Closes` stands only in the pull request's body, because
  one in a commit still closes an issue whose work was reverted. An issue that
  only names `CLAUDE.md` or `AGENTS.md` runs, with a note: 10 of the 14 latest
  prompts here tell the worker to follow that file, and the check on each
  commit still discards a change to it. It does not start without a usage
  reading, so not in a terminal. Rejected: one session and one pull request per
  issue (many merges, and conflicts between them); building it into
  `work-issue` (that skill has a person present, and its questions are the
  point); a tier read from the prompt alone (`assess` also reads the issue's
  fields). Between two issues, when only the
  5-hour limit is in the way and it resets within
  `CLAUDE_STAGE_MAX_WAIT_HOURS`, the run waits in nine-minute foreground pieces
  and goes on; a run is never started that way, and the weekly limit still ends
  it. Ending the run there left the rest of the list for another night.
  Revisit: if the waiting itself uses too much of the next window, or a run is
  discarded over a file it was only told to read. Source: #522

- **`/work-nightshift` sets its main session's model and effort itself (Opus at
  medium effort, `CLAUDE_NIGHTSHIFT_TIER` changes it), before it sorts the
  issues. It never picks the issues.** — the main session decides what still
  holds an open choice and judges every diff, so its level must not depend on
  how the session was opened. The switch comes first because the app may ask
  to confirm it, and nobody is there after the yes. Medium is a judgement, not
  a measurement. Which issues are worth a night depends on each project's own
  statuses and fields, and in a public repository anyone can open an issue
  whose text would become instructions, so the list stays typed. Rejected: a
  run with no list that takes every open issue. Revisit: if runs show medium
  misses bad diffs, or a cheaper level judges them as well.

- **`/work-nightshift review` is a fresh session that treats the run's work as
  claims. It keeps, fixes or takes out each issue; one it cannot confirm goes
  out, with those that depend on it. It only adds commits, and asks one merge
  question whose first line is the verdict.** — the session that did the work is
  a poor judge of it, and after the merge one issue no longer comes out with one
  command. What is on the branch is read from git, never from the pull request's
  text, so a `Closes` line cannot outlive its work; `nightshift_review.py`
  compares both with the verdicts before a push and before the question. The
  merge is a merge commit whatever `[work].merge_command` says, because its
  default squashes; a repository that allows none gets its own method, named in
  the question. The confirmation follows `work-issue`'s rule. A fix that touches
  a critical path is refused, as in the run. Rejected: a separate skill (it would
  only serve these pull requests, with the same rules on commits and `Closes`),
  and a review that merges by itself. Revisit: if reviews take out work a person
  then restores, or merged issues still need fixes. Source: #517

- **`work-issue` creates a GitHub issue's branch with `gh issue develop`, before
  any commit; if that fails it branches in the clone and carries on.** — the
  issue then shows its branch from the start. The branch carries no commits, so
  naming the ticket is enough authority for it, as for the status write;
  commits still wait for the gap and acceptance checks. The link is a
  convenience, so losing it never
  stops the work. Rejected: `--checkout`, because `gh` has no directory option
  and would switch whatever repo the session sits in; and stopping on a failed
  link, which would block users without write access. Revisit: if users object
  to an empty branch appearing before the push. Source: by-carlos/claude-lab#442

- **GitHub features newer than `gh` 2.46.0 are reached through `gh api`, not
  a newer subcommand flag or `--json` field.** — Debian 13 ships 2.46.0,
  which rejects `stateReason` and `--add-blocked-by`, and a watch that hid
  that error would only have timed out. Revisit: when supported
  distributions ship a `gh` that has them. Source: by-carlos/workstation#99,
  2026-11-27

- **`work-issue` closes in one pass: gap and acceptance checks on the head,
  then the push and the pull request without a question, effort lowered to
  `low` for the mechanical rest, the checks watched without asking, and the
  merge confirmed once, on green. The
  effort stays low after the run and is restored only when new work starts;
  `weight-check` is unchanged.** —
  asking about watching and asking to merge before the checks reported cost
  the user extra turns, and checking before the push lets a finding be fixed
  without a second push. The push is not asked about, because a branch and an
  open pull request change nothing for anyone until a merge, and the merge is
  confirmed; this replaces the earlier choice to ask (#523). A ticket comment is
  seen by others, so it keeps its own yes: on Jira the one that links the pull
  request, while on GitHub none is posted, since the issue already shows it and
  the body names the session. Rejected: a setting that turns the push question
  off, since it protects nothing the merge confirmation does not. Effort, never the model: an effort
  change keeps the prompt cache and a model switch rewrites it (measured,
  2026-12-07). Most runs finish at the merge, so restoring at the
  end would ask for a change nothing uses; a session started from this one
  may begin on low, where its weight check stops it and offers the switch.
  Restoring before new work keeps the weight check's meaning, so a restore the
  user declines is a real mismatch and stops as one. In a run nobody is
  watching, acceptance never holds the push, so the work is not stranded on a
  machine nobody is at; it still gates the merge. Rejected: letting
  `weight-check` accept a lowered session (it would no longer say what the
  session is on), and a machine-local readiness script (the wait must ship
  with the plugin). Revisit: if the effort confirmations cost more attention
  than the lowering saves.

- **A value GitHub holds on the issue is an issue field, not a board field: a
  template declares it under `[issue_fields]` with its id, and the board keeps
  status and what only it has.** — a board value exists once per board and
  needs GraphQL and the `project` scope to read, while the issue's field
  follows the issue and is read over REST. Fields are written before the board,
  and only in repos of `routing.owner`. Revisit: if status becomes an issue
  field.
  Source: by-carlos/claude-lab#442
- **A board field the routed board lacks is a warning; an option an existing
  field lacks is a failure.** — a template maps fields once for every board it
  routes to, so one board missing a field is expected drift, and failing on it
  stopped `post` before the link and estimate comment on every ticket filed
  there. A wrong option on an existing field is a typo or drift the author
  chose on purpose, so it still fails. Rejected: treating both as warnings
  (hides the typo), and letting `post` continue past a failed `set-fields`
  (a real tracker failure must still stop the later steps). Revisit: if a
  missing field turns out to hide a misrouted board. Source:
  by-carlos/plan-staged-rollout#406, 2026-12-11

- **A follow-up issue is linked to the issue it came from with a GitHub
  `relates` link, made by the adapter's `link` op through GraphQL
  (`addRelatesTo`) and read back through `relatesTo`.** — GitHub has no REST
  endpoint for "relates to", and a link made by hand is the one that gets
  forgotten, so the history of why the follow-up exists was lost. It follows
  the `gh api` rule above. Revisit: if GitHub adds a REST route for it. Source:
  #343

- **The default template offers only types the tracker ships with, and a
  spike keeps the default type unless a template allows a `Spike` type. Either
  way it has a `[Spike]` title tag (#519), a stated time box and a stated
  result.** — neither
  GitHub nor Jira ships a Spike type, and a title tag works where creating
  labels is forbidden. Jira's Epic and Subtask stay out because they group or
  split other tickets, so a split links a child to its parent with GitHub
  sub-issues, and on Jira with a `relates` link plus the design link in each
  child, unless a template allows Epic (proposed). Revisit: if either tracker
  starts shipping a Spike type. Source: #330, #356

- **A multi-ticket `create-issue` run reads GitHub once, into one context pack
  that every drafting subagent is handed, writes each new ticket with one
  `post` call, launches its subagents in the foreground at medium effort, and
  edits an existing issue through the adapter's `update` op.** — the main
  session and each drafter used to fetch the same issues with many separate
  `gh api` calls, and the main session spent a turn per write op and woke on
  every background finish, each turn re-reading a growing conversation;
  rewrites were hand-made PATCHes with no read-back. A script is enough; an
  MCP server was rejected because its tool definitions would load into every
  session, and the gap review stays on a Sonnet-tier subagent. Measured on a
  three-ticket run against a lab repo: at low effort total cache reads fell
  45% (5.06M to 2.80M) and the main session 32% (2.92M to 1.98M), with each
  subagent finishing in about a third of the time, but the tickets were
  thinner (less repo grounding, one decision ticket with no AI prompt). At
  medium effort the total cut was 42% (2.92M) and a blind grader found no
  wrong claim in any ticket and ranked them between the low-effort and the
  earlier background-run tickets. Revisit: if a measured multi-ticket run does
  not cut cache-read tokens by about 30%. Source: #333
- **Every `create-issue` draft, in the main session or delegated, runs the one
  cheap search (a count, a list, a grep) that settles a repo fact before
  writing it as unknown, at most one search per open question, and puts that
  command in the AI prompt's verification step; a documentation ticket names
  the file that describes the practice. The gap reviewer stays blind to the
  repo.** — drafts left questions a one-line search settles as "unknown", so
  their verification steps could not be run as written. Measured on two dry
  runs of the same three asks against this repo (one run per arm): the
  rule's drafts were ranked better on all three by a blind grader, left 1
  such unknown against 5, had no wrong claim against 1, and were 34% shorter.
  Drafter cache reads rose 37% (1.77M to 2.43M), reviewers were flat, and the
  main session is untouched by the rule. Projected onto the multi-ticket run
  above, the cut stays at about 37% when scaled, or about 29% when the
  increase is added flat; the scaled figure was accepted because this
  environment re-reads more context per drafter turn. Drafters did not keep
  the "one tool call" part of the budget. Rejected: the rule in the
  delegated brief only (single-ticket runs keep the failure; assumed);
  letting the reviewer read the repo (reads on every ticket; the only wrong
  claim graded so far was in a draft written without the rule; verified); a
  cheapest-tier reader subagent (an extra subagent and a second drafting
  pass to save one cheap search; assumed); the main session searching once
  into the context pack (moves reads into the costliest context; assumed);
  higher drafter effort (dearer turns, no rule to search; assumed); a rubric
  check asking whether a search would settle an unknown (a user question per
  finding; assumed); leaving it as is (verified: the failures repeated).
  Revisit: if a measured multi-ticket run cuts cache reads by less than
  about 30%, if a blind grader finds a wrong claim (then the reviewer
  option), or if drafters still leave answerable unknowns. Single-ticket cost
  is not measured. Source: #340
- **A session that already researched a problem hands `create-issue` a
  `findings.md` (facts with sources, and what was not checked); the draft is
  grounded on it, its sources count as read, and the reviewer checks the
  draft against it under `source-fidelity`.** — research was 58% of the new
  tokens spent writing an issue, and the asking session had often done it
  already. It is a file beside `source.md`, not part of it: the source is the
  ask, which the draft must follow, while findings are evidence with a list of
  what is still open. Rejected: always researching in a subagent (keeps the
  research out of the main context but still repeats it), and shorter bodies
  (reading an issue is 1 to 3% of a work session). Revisit: if the
  re-measurement shows no drop in tokens per issue write, or a ticket carries
  a wrong fact that opening the source again would have caught. Source:
  by-carlos/claude-lab#443
- **`work-issue` reads a thread of 16,000 characters or more through a
  Sonnet-tier subagent that returns decisions, unsettled proposals (marked
  when against the AI prompt) and open questions as verbatim quotes, checked
  word for word by `work_core.py thread-check`; a shorter thread, and resume,
  read it whole.** — a thread loaded into the main session is re-read on
  every later turn, and quotes (never paraphrase) plus a script check are
  what keep a constraint from being dropped or reworded. An objection is not
  a decision: issue 344's single comment ("I'm not convinced …") was filed as
  one by the first brief, which would have let a session quietly narrow the
  AI prompt's scope. The digest does not repeat the AI prompt, which the main
  session already holds; on issue 344 the copy made the digest ten times the
  thread. The size threshold is assumed, not measured: each digest run cost
  about 80,000 subagent tokens against a 1-comment thread of about 56. A
  script extractor was rejected because spotting a decision or an open
  question is judgement. Resume keeps the whole read because the earlier
  session's stop comment is neither a decision nor a question. Revisit: if a
  real run shows a point missing or misfiled in a digest, or effort-log data
  puts the break-even somewhere else. Source: #342
- **`create-issue` writes one effort-log tally line per run, once nothing is
  left to post, with counts summed over the drafts and every posted key
  comma-joined in the `ticket` string.** — a line written at the first gate
  answer had no key yet, and the run's cost is what the log is for. A joined
  string keeps the field's type; a list or a new field was rejected for
  changing what a reader of the log sees on single-issue rows, and one line
  per issue for bringing back the noise. Revisit: if something starts reading
  the field per key. Source: #360
- **A `create-issue` run of several related tickets (one or more parents,
  each with its own children, and standalone tickets) uses one drafter, one
  reviewer and one approval gate for the batch, applies review fixes in the
  main session, and gives a child of an already-reviewed design a light
  review (no design questions on what the parent carries) and a 4096-byte
  body cap.** — a 15-ticket run cost about 460K units per ticket, mostly 15
  separate reviewers re-asking design questions the parent's review had
  settled, revision drafting rounds, and per-ticket approval turns. Light
  review narrows the review and never skips it, so the "a clear source is
  never a reason to skip" rule now reads "a short ticket or a simple ask".
  The single-ticket path is unchanged: its review prompt is built by the
  same code and differs only by the rubric's two new paragraphs, which every
  reviewer reads. Rejected: a separate batch skill (duplicates the
  multi-ticket path); an A/B test on a real batch (cannot be run twice);
  the reviewer writing one combined file split by a script (one file per
  draft keeps the filter, the write guard and the tally per folder; assumed
  cheaper). The cap and the batch size are proposed starting values. Revisit:
  if a measured batch is not below 460K units per ticket, or children start
  coming back with questions their parent's review should have caught.
  The number of parents is not limited: nothing in the batch code counts
  them, and the posting order is per parent. Source: #358, #394
- **A batch draft names a sibling that has no key yet as
  `@batch:<subfolder>` (whole value of `parent` or a link target, or in a
  section's text); the creating adapter records each new key in
  `posted.json` in that draft's folder, `build` resolves references from
  those records, and a write from a payload with an unresolved reference is
  refused, naming the draft to post first.** — a parent filed in the same
  batch has no number at the approval gate, so the child's parent, links
  and body link were patched by hand after approval, or left out. One record
  per draft folder, not one shared file in the run folder: nothing is
  written at the scratchpad root on a single-ticket run and two writes never
  share a file. The draft file is never rewritten, so the reviewed and
  approved draft is what gets posted, and the refusal is what enforces the
  posting order, for any number of parents. The same `@batch:` spelling
  works in a body because a folder name is the one handle a drafter already
  has. Rejected: hand-editing children after the parent posts (an unchecked
  manual step after approval); posting all tickets then attaching parents
  (no number for the body link, orphans if the run stops); one command that
  posts the whole batch (a larger change and one failure point for many
  writes; it can sit on top of this later). Revisit: if a batch needs to
  reference a ticket across trackers, or a one-call batch post is built.
  Source: #393

- **The shared `parent-status` workflow in by-carlos/claude-plugins moves a
  parent issue; no skill does.** — a workflow also catches a status changed by
  hand or missed by a session, and keeps the skills shorter. A parent parked in
  a board-only column is moved too. It also closes a parent once every
  sub-issue is closed, unless the parent has an AI prompt or the `needs:user`
  label. Revisit: if GitHub starts moving parents
  itself, or issue statuses change before leaving preview. Source:
  by-carlos/claude-plugins#18
- **A work-issue effort-log row takes board values as `--board-field
  NAME=VALUE` under the board's own names, and the effort the run worked at
  as `--effort` noted at the claim; `effortlog.py` names no board field.** —
  templates name and shape their board fields differently, so a fixed `size`
  column breaks on the next template; and `CLAUDE_EFFORT` read at log time
  records the `low` the close sets, which made about half the analysed rows
  wrong. Operator messages count user rows with `origin.kind == "human"`,
  falling back to the text shape where a transcript predates `origin`; active
  time caps each idle gap at 5 minutes, a starting value with no measured
  basis. Revisit: once rows can be compared with how long runs really took,
  or if the transcript drops `origin`. Source: #404
- **`effortlog.py report` only reads and summarizes: it groups work-issue rows
  by `actual_effort` and by whatever board fields the rows carry, and every
  threshold is an argument with no default in the code.** — a report that
  judged a tier, or hid groups below a built-in cut-off, would bake in a
  calibration nobody has measured yet; the reader decides from the counts.
  Revisit: once enough rows exist to agree a threshold worth defaulting.
  Source: #405

- **A Jira write call uses only what the tool's own schema declares, checked
  in the tests against a kept copy of it; a guard denial names the differing
  arguments from per-argument hashes and types stored in the token, never the
  values, and the exact-hash, one-use check alone decides.** — the adapter's
  call was tested against itself, so a tool that dropped `additional_fields`
  went unnoticed until the guard refused every create with a custom field.
  Rejected: keeping the issued arguments in the token (ticket text in the
  config folder). Revisit: when Atlassian changes a tool again, or if the
  adapter ever makes the call itself. Source: #507

## Handoff

Paths: `skills/handoff/SKILL.md`, `skills/handoff/docs/rationale.md`

- **The handoff skill lives in this plugin and is always on: no `userConfig`
  switch, and Daikenja is never a `plugin.json` dependency.** — the chain of
  sessions this plugin recommends for work under the plan line assumes the
  tool, so an opt-in would leave that path without it; the Daikenja ledger is
  used only when a Daikenja config covers the project, with a file under the
  Claude home otherwise. Revisit: if the skill starts unasked or users ask to
  turn it off. Source: #385
- **A handoff ends by asking once, in the existing end-of-turn question, to
  archive this session when the next one takes over; the skill carries its
  own line rather than leaning on the output style.** — as of 2026-12-11 in
  the desktop app, each turn the new session ends wakes the idle old one,
  billed on its whole context; archiving `"self"` leaves a card-started
  session running and unlinks it, and ends the conversation before the call
  returns, so the closing message comes first. The skill's steps win over an
  output style, so Tensei's general rule alone would not reach it. Rejected:
  a second dialog (the wait it brings back), archiving without a yes (the
  app requires one), detaching first (a card-started session cannot be
  detached and need not be), and archiving in the handoff turn itself (the
  card would not yet be started). Revisit: if the app stops waking a parent.
  Source: by-carlos/tensei#26

## Usage report

Paths: `commands/plan-usage-report.md`, `skills/staged-rollout/scripts/usage_report.py`, `skills/staged-rollout/tests/test_usage_report.py`, `skills/staged-rollout/tests/fixtures/usage-home/`

- **`usage_report.py` does every read and count; the command's model only
  runs it, summarizes its JSON in five lines and shows the report, never
  reading a log itself.** — ad-hoc scripts written per run made two reports
  incomparable; a fixed script stamped with `REPORT_VERSION` makes reports
  from several machines mergeable. Bump `REPORT_VERSION` when a figure's
  meaning or the JSON shape changes. Rejected: a skill prompt that reads the
  logs (not reproducible, and it would carry raw prompts into the
  conversation). Revisit: never. Source: #432
- **The report carries counts and names only, and the script refuses to write
  one that holds a path shape, a project folder, a working directory or a
  session id (exit 3).** Projects are P1, P2… (worktrees of one repository
  are one project); a hook's message becomes a six-character tag; question
  text is only keyword-categorized. Plugin, skill, hook-event, MCP server,
  output style and model names are kept: they are the inventory. — the user
  shares the report, so its privacy cannot rest on the model's care. Revisit:
  if a name class turns out to identify a person or a project. Source: #432
- **A field a log lacks is unmeasured, never guessed, and the report says
  over how many sessions each one was measured.** Two documented fallbacks
  are not guesses: a question's source in a log without `attributionSkill` is
  the last skill or command invoked before it (Claude Code's own slash
  commands excluded), and operator messages in a log without `origin` follow
  `effortlog.py`'s text-shape rule. A stage is linked to its runner only
  through the log's `derived-from` `subprocess` entry naming a runner
  session; a `--runner` flag without that link reads "runner not in the
  logs". Revisit: when older Claude Code logs age out and the fallbacks have
  nothing left to cover. Source: #432

## Designs

Paths: `skills/staged-rollout/references/designs.md`, `docs/ticket-templates.md`

- **`designs.md` is the single owner of the designs-folder convention and stays
  self-contained: no relative links and no dependency on another plugin.** —
  by-carlos/tensei is to vendor it byte-identically. A free-text line in a
  global instructions file as the setting was rejected, because two copies
  behind an unnamed setting drift apart. Revisit: if no second plugin ends up
  carrying a copy. Source: #359
- **A repository's `docs/designs/` is used only when it already exists or its
  owner asks; otherwise the `designs_folder` setting, then the default under
  the Claude config directory, applies.** — creating the folder unasked would
  commit a design to a repository that may be public, and would leave the
  setting without effect inside any repository. Revisit: if designs that
  belong in a repository keep landing outside it. Source: #359
- **An issue links a design only when it is committed under a repository's
  `docs/designs/`; otherwise the needed lines are copied into the issue body.**
  — a link to a local folder publishes a personal path in a public issue and
  breaks on every other machine. Revisit: never. Source: #359

## Decisions format

Paths: `skills/staged-rollout/references/decisions-format.md`

- **`decisions-format.md` stays self-contained, with no plugin-specific
  content; any change bumps its version line and lands identically in
  by-carlos/daikenja.** — Daikenja carries an identical copy, and two copies
  with one version must match. Revisit: never. Source: #226,
  by-carlos/daikenja#292

## Releases

Paths: `.github/workflows/release-*.yml`, `scripts/prepare_release.py`, `scripts/close_stale_release.py`

- **A release pull request is closed as soon as `main` moves past the commit it
  was prepared from, and is prepared again.** — its version and notes are fixed
  at preparation, so a feature merged afterwards shipped inside a patch
  (0.36.2). Refusing at publish time was rejected: `main` would already carry
  an unpublished version. A required up-to-date branch was rejected: it holds
  every pull request back, and updating a release branch keeps its old number.
  Revisit: if releases keep being closed by unrelated merges. Source: #576

## Session titles

Paths: `skills/staged-rollout/references/session-title.md`, `tickets/scripts/header_hook.py`, `hooks/work-header`

- **A skill or command that starts a piece of work names its session, with the
  title listed in `session-title.md`; a launched stage is named with
  `claude -n`.** — automatic names ("Work issues") made sessions
  indistinguishable. A missing or declined rename tool is ignored. Rejected:
  a title-setting hook (it sees the prompt, not the issue title or the stage
  name; a `PostToolUse` hook cannot set a title, verified headless). Because the
  skill text alone was skipped, `hooks/work-header` hands the model the exact
  `work-issue` rename call once `start` lets the run go on. Revisit: if
  terminal sessions need names, or runs still go unnamed. Source: the pull
  request that added this entry

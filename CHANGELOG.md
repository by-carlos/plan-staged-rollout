# Changelog

All notable changes to the `plan-staged-rollout` plugin are documented here. The
format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
plugin follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Entries before 0.4.0 were made while this repository was the `carlos-plugins`
marketplace and therefore also cover the standalone skills that have since moved
elsewhere. See 0.4.0 for the split.

## [0.39.0] - 2026-12-29

### Fixed

- **`work-issue` sessions are less likely to keep a default name.** Once the
  ticket is read and the run may go on, the header hook hands the model the
  exact rename call with the title filled in.

### Changed

- **Small tickets and stages are no longer booked on a heavier model than they
  need.** In the model guide, a list of separate simple changes stays on Sonnet /
  `medium` however long it is; a shared contract or a risk path moves work to
  Opus only when a mistake would be costly, hard to undo or harmful before anyone
  noticed; small but subtle work gets Sonnet / `high`; and a close call takes
  the lighter tier unless the doubt is about risk, cause or design.
  Authentication, secrets, money, migrations and data that cannot be rebuilt
  always stay on Opus.

## [0.38.1] - 2026-12-29

### Fixed

- **`work-issue`'s header no longer depends on the session posting it:** a new
  hook shows it as a `PostToolUse:Bash says:` message when the start step
  finishes, and the session no longer posts it.

## [0.38.0] - 2026-12-29

### Added

- **Sessions get names that say what they are doing.** `work-issue`,
  `work-nightshift`, the plan commands and `/plan-run-local`'s own stage
  sessions name their session (the issue, the plan and stage, or the date), and
  a handoff passes a `· part 2` name on to the next session.
- **`work-issue` opens with a header saying what it is working on:** the ticket
  as a link, its title and its "In plain terms" text.

## [0.37.0] - 2026-12-29

### Changed

- **This is the minor release for the model guide.** New plans, reviews and
  tickets get their model and effort from
  `skills/staged-rollout/references/model-guide.md`, and GitHub tickets can use
  a `sonnet-xhigh` Effort value (add the option to your Effort field). All of it
  first went out in 0.36.2, which was numbered as a patch by mistake, and
  nothing else differs from that version. The
  [0.36.2 notes](https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.36.2)
  list every change.

## [0.36.2] - 2026-12-29

### Added

- **A model guide** (`skills/staged-rollout/references/model-guide.md`) says
  which model and effort a plan stage, a plan's reviews and a single ticket get,
  the criterion for each, and how strong the evidence is. `create-issue` and
  `handoff` pick their recommendation from it.
- **`sonnet-xhigh` in the suggested Effort values** for GitHub tickets. Add the
  option to your Effort field; if you copied the block from the default template
  before, add the value to your template too.

### Changed

- **New plans book different models.** A simple stage gets Sonnet at medium
  effort and a harder one Sonnet at extra-high effort. A clearly described
  stage that spans several modules now stays on Sonnet at extra-high instead of
  moving to Opus. An unknown cause or design, a shared contract, a costly
  mistake or a risk path still moves it to Opus, at high effort at most.
  Work with an open design question is booked on Opus at high effort.
  Troubleshooting an unknown fault starts on Opus at medium effort, and goes to
  high if it stalls. A keystone is no longer booked
  on Opus for being the keystone. The final review is booked on Opus, at high
  effort when a stage names a risk path, and `/plan-stages` now recommends high
  effort for planning. Plans already scaffolded keep their flags.
- **The final review's fix round runs on Sonnet**, where it was left to the
  session to pick a cheaper model.
- **The estimate method notes that Sonnet at extra-high effort is slower**, on
  early evidence. No range or multiplier changes.

### Fixed

- **A batch of issues reads `sonnet-extra` as extra-high effort.** It booked
  such a ticket at medium.
- **`work-issue` no longer pushes work whose verification failed.** The push and pull request still open without asking, but only once verification passed and each gap-check finding is fixed or named; otherwise the commits stay on the local branch.
- **`/plan-run-local` carries on with a stage that a usage limit cut off with
  uncommitted changes.** The stage's own check refuses to start on uncommitted
  changes, so the stage was left for you. The driver now continues the session
  that was cut off, once, after the reset, with its uncommitted work as it was.
  It stops instead when you blocked the stage, or changed its worktree or the
  main clone, during the wait. A crashed attempt still stops, and so do a stage
  in another repository and a run whose driver has ended. A stop now also says
  where the uncommitted work is.

## [0.36.1] - 2026-12-27

### Fixed

- **`/plan-run-local` picks a stage up again after a usage limit when it had
  already committed work.** The driver started the repeat in the main clone,
  where the stage's own check took its branch for a crashed attempt and
  stopped, so the stage was left for you. The repeat now starts in the stage's
  worktree and carries on, and so does a stage you name with `--resume`. A
  crashed attempt nobody named still stops, and so does a stage cut off with
  uncommitted changes.
- **A stage can no longer be recorded as verified with no check output.** When
  a stage finishes as verified and nothing has been pasted into its notes in
  `LEDGER.md`, the finish script now stops and asks for the Acceptance output
  before it writes, pushes or opens anything. A plan that already has its own
  copy of the script in `.plan/` keeps the old behaviour.

## [0.36.0] - 2026-12-25

### Added

- **`/work-nightshift review <pull request>` checks an unattended run's work
  before you merge it.** Reading all of it closely was the work the run was meant
  to save. A fresh session now reads each commit against its issue, runs the
  checks again, repairs small problems and takes out what is wrong or cannot be
  confirmed, together with its `Closes` line. It ends on one merge question that
  opens on the verdict, and a yes keeps one commit per issue. A run that stopped
  early can be reviewed too.

### Changed

- **A stage loads about 17% less instruction text.** Every stage read the whole
  protocol and re-read it on every turn, including rules most stages never use.
  In new plans, the rules for recording a block, adding a stage and working in
  another repository sit in their own `.plan/protocol-*.md` files, opened only
  when they apply. `/stage-run` also reads its rules for starting the next stage
  at the end instead of the start. Plans you already have keep working as they
  are and need no change.
- **A stage no longer loads the manual version of checks its scripts run.** Two
  scripts already do a stage's opening checks and closing bookkeeping, yet every
  stage still read those steps written out in full. In new plans they sit in
  `.plan/protocol-by-hand.md`, opened only when the scripts cannot run or the
  stage works in another repository. Plans you already have need no change.

## [0.35.0] - 2026-12-25

### Changed

- **`/work-nightshift` waits for the 5-hour limit to reset.** It used to end the
  run there. Between two issues it now sleeps until the reset and goes on. The
  weekly limit, an unknown reset or one more than `CLAUDE_STAGE_MAX_WAIT_HOURS`
  away still stops it.

## [0.34.0] - 2026-12-25

### Changed

- **`/work-nightshift` chooses the model and effort of its own session.** It ran
  on whatever the session was opened with, although that session decides which
  issues may run and judges every change. It now switches itself to Opus at
  medium effort before anything else, and stops if you decline. A heavier model
  is kept, and each issue still runs on the level it names. Set
  `CLAUDE_NIGHTSHIFT_TIER` for another level.

## [0.33.0] - 2026-12-25

### Fixed

- **The documentation gives one answer to "ticket or plan?".** The tickets page
  and the FAQ still said four sessions make a plan, while the README and
  `/plan-stages` say about ten. All now say: up to three sessions is a ticket,
  up to about ten is a chain of linked tickets, more is a plan.
- **A batch of issues leaves out decide and spike tickets.** An issue whose
  title opens with `[Decide]` or `[Spike]` was made into a stage like any
  other, so it ran with nobody to answer and its pull request was merged into
  the plan branch. It is now listed as skipped, with the reason. (#545)
- **The last merge question of a run to the end names changed agent
  instructions.** Each stage was checked for changes to `CLAUDE.md` and
  `AGENTS.md`, but a commit made straight on the plan branch, a change made
  while closing the plan, or an edit to the file one of them links to could
  reach the final pull request unmentioned. The text shown with that question
  now names every such file, or says so when it could not check. The agreed
  pointer line to the decisions document is still not reported. (#544)

### Added

- **`/work-nightshift` works a list of small GitHub issues while you are
  away.** Type `/plan-staged-rollout:work-nightshift 12 14 15`, answer one
  question and leave. It starts only from that typed command. Claude works the issues one after the other on a single branch, one commit
  each, and leaves one pull request that says what was done, what was skipped
  and why. An issue that needs a decision, is refused a command, touches a
  critical path or keeps failing its checks is thrown away, with everything
  that depends on it. It never merges and never writes to an issue. It needs
  the desktop app, where it can read your usage limits, and a machine that
  stays awake; a command your machine wants to confirm still holds it up. (#522)
- **VS Code offers the whole run as a button.** In a `run: to-end` plan, the
  end of planning and of each stage now puts **Run to the end** above the
  prompt box in the VS Code extension, where there was only a command to copy.
  Pressing it runs `plan-run-local` in that conversation, which still asks for
  your yes before any stage starts. The plugin now ships a mod for this
  (`hooks/vscode-offer.tsx`), which does nothing outside VS Code.
- **Planning collects everything it needs from you in one list.** Large plans
  stopped midway for a choice, a program to install, a login or permission to
  touch a live system. `/plan-stages` now gathers all of these once the stages
  are final, writes them to `PLAN.md` under *What this plan needs from you*,
  shows the list in one message and asks only for what is open. Approved
  installs and logins are done right then. An item left open blocks only the
  stages it names. The [`live-last`](examples/live-last/.plan/PLAN.md) example
  shows one.
- **Every new ticket is a build, a spike or a decide ticket.** `create-issue`
  settles the kind from your words before it drafts, and shows it in the
  preview. A build ticket ends in a change to merge and needs nobody while it
  is worked. A spike tries something out inside a time box and ends in evidence
  and a recommendation; its title opens with `[Spike]`. A decide ticket needs
  you and ends in recorded choices and the build tickets they lead to; its
  title opens with `[Decide]`. A choice only you can make can no longer hide
  in a build ticket under "ask before you build on it": you answer it, or it
  becomes a spike or decide ticket that blocks the build ticket. The rest of
  *To be confirmed* is for facts the worker can look up. A spike now carries
  its tag even when your template has a `Spike` type. Tickets that already
  exist are not changed, and `work-issue` works as before.

### Changed

- **Every skill now says why it exists and what to type.** The tickets page
  opens with a table of which skill to use when, and the usage report has its
  own section in the reference. `work-issue` and `plan-stages` typed with
  nothing after them ask for what is missing, with an example.
- **The step that changes a live system comes last.** In a new plan, a
  `gate: live` stage goes just before the review stage, instead of at either
  end, and every stage before it names the fake or test copy it works against,
  or says why there is none. Agreeing to the change while planning does not
  make it: that stage still asks for your yes when it runs.
- **A working default that a later stage uses no longer stays open.** It is
  asked while planning, or the first stage settles it. Plans already
  scaffolded are not changed.
- **`work-issue` asks everything before the merge.** It used to be able to end
  on a question, such as whether to close a related ticket, which went
  unanswered once you took the merge as the end. When a merge will leave a
  ticket open (a base that is not the default branch, a Jira ticket, a related
  ticket the work also finishes), it now asks about closing it before the
  merge question and closes it afterwards. Follow-up offers come before the
  merge question too. After a merge it asks nothing and ends on a statement; a
  step that fails there is reported.
- **A run to the end now protects `AGENTS.md` as it does `CLAUDE.md`.** A
  stage that changes an `AGENTS.md`, in any folder, is left for a person to
  merge. Until now only `CLAUDE.md` was held.

### Fixed

- **A plan that runs to the end no longer stops at its own final review over
  one line.** That review adds a line to the project's `CLAUDE.md` or
  `AGENTS.md` saying where decisions are kept, and the run held any change to
  the file for a person. The driver now merges exactly that line, written by a
  script, from the final review only. The line may name `DECISIONS.md`, or the
  document on your plan's new `Decisions document:` line, and nothing else. Any other change to either file is still
  held, and so is this one when a `Critical:` line of yours names the file.
- **The run review says how to act on a stage that died or stopped short.**
  Its card pointed at notes nobody had written and gave the resume command
  without saying what to do first. It now names the session's log, by its path
  inside the clone's git folder, and what to check before resuming. A
  session's last message that is too long to keep whole ends on a whole word
  and says `[shortened]`, in the review and in the driver's status line.

### Fixed

- **A run to the end can work in a stage's own worktree.** A stage session in
  the home repository was refused commands aimed at `../<repo>-s<N>`, so it
  opened the stage PR by hand and never ran the artifacts check. The local
  driver now opens that folder to the session with `--add-dir`, making it
  first, empty, when the stage has no worktree yet.

## [0.32.0] - 2026-12-23

### Added

- **A plan that runs to the end can use your project's own build tool.** Its
  stage sessions were held to a fixed list of tools, so a project that needs
  `npm`, `dotnet`, `make` or `cargo` could not check its work. Planning now
  writes every extra command to `.plan/RUN-TOOLS.md`, shows you the list, and
  asks you to approve it in a question of its own; missing tools are installed
  then, not during the run. The run uses only the list you approved: editing
  the file later has no effect on a run in progress, and the next start stops
  with `tools-unapproved` until you approve the change. `gh`, shells, network
  clients and publishing commands are refused even if you approve them. An
  approved build tool can run any script in your project, which the question
  says. Plans that need nothing extra are asked nothing.
- **Questions are tested on a cold reader before you see them.** When
  `create-issue` or `/plan-stages` writes a question, a subagent on the
  cheapest model reads it with nothing else and says what is being decided and
  what each option changes. A question it gets wrong, or that uses a code or
  points to something not shown, is rewritten and tried again, at most twice;
  one that still fails is marked as possibly unclear. All the questions of one
  message cost one reader call per attempt. Fixed questions such as `Post it?`
  are not tested. With no subagent available, it says so and asks anyway.

- **`work-issue` can leave the merge question to your machine.** If a hook or
  permission rule of yours already asks before `gh pr merge`, set
  `merge_confirmation = "machine"` under `[work]` in your ticket template. The
  **Merge?** question is then skipped, and your prompt is the one
  confirmation. Turn it on only if that prompt exists: the plugin cannot
  check, and without one the merge runs unasked. It is off by default, and
  ignored in a template that only a repository's config names.
- **Every pull request `work-issue` opens starts with a change description:** a
  `Change description:` paragraph of at most 60 plain words, also shown when
  the merge is confirmed. It comes first with a `pr_template` layout too.

### Fixed

- **Stage time estimates now settle on measured times.** `estimates.py
  calibrate` compared past times with estimates that had already been scaled,
  so each plan's factor corrected the last plan's and estimates stayed several
  times too high. A plan now records its scale on an `Estimate scale:` line,
  each `/stage-run` log row carries it, and the comparison is made with the
  range before scaling. Stages logged without a scale are set aside, so
  calibration starts again and applies after three new finished stages.
- **A run to the end no longer loses a stage to a refused environment read.**
  A stage session has to read its effort setting before it starts work, and
  the run's fixed list of commands did not allow that read. A session could
  give up there and leave the stage unfinished, so the plan never closed. The
  list now allows the reads a stage needs, and a session is told to carry on
  with the parts of a refused command.
- **Resuming a run to the end no longer reports a merged stage as blocked.**
  When an earlier run had merged a stage and stopped before the plan recorded
  it, the resumed run listed that stage as in flight, in its status line and in
  the run review of the final pull request. It now sees the merge.
- **A session of a `run: to-end` plan can no longer post to GitHub through a
  Python one-liner or a git alias.** Its allowed tools include `python3` and
  `git`, which can start `gh`. Such a session now has no GitHub login: the
  driver keeps it and answers the session's `gh` calls, running reads, that
  stage's own pull request and its own ticket's status, and refusing the rest.
  The comment on a ticket when a stage starts is now queued with the others.
  A session that sets out to recover the stored login still can. Not yet
  checked on Windows.
- **Jira creates that set a custom field are no longer refused.** The adapter
  put custom fields in `additional_fields`, which Atlassian's create tool no
  longer has, so with `guard_tracker_creates` on the printed call could not be
  made as issued. Custom fields now go in the `fields` list, edits and repairs
  send their fields the same way, and an assignee is sent as `{"id": ...}`.
- **A create the write guard denies now says why.** It names the hash of the
  arguments it received and which arguments differ from the closest issued
  call. The one-use check itself is unchanged.

- **An unattended stage no longer walks away from its own test run.** A stage
  session with nobody watching could start a test suite or a CI watch in the
  background and end its turn to wait for it, which could close the session
  and lose the stage. Such a session now waits in the foreground, in pieces of
  at most 9 minutes for longer jobs, and never waits out a usage-limit reset:
  it pushes its work and ends. If a session still ends that way,
  `/plan-run-local` reports `stage-background` and names the command, instead
  of `stage-dead` or `stage-stopped`. Attended stages are unchanged. Plans
  scaffolded earlier keep their own copy of the rules.

### Changed

- **`work-issue` no longer asks before it pushes.** Once its own checks have
  passed, it pushes the branch and opens the pull request, unattended runs
  included; a merge still needs a confirmation, and an unattended run never
  merges. On GitHub it no longer comments on the issue, which already shows
  the pull request; the pull request body names the session instead, and
  `--resume` finds the work from the linked branch. On Jira the linking
  comment now has its own **Post it?**.
- **The starting ranges for stage estimates are much shorter.** They come from
  88 measured stages: most take 10 to 30 minutes, whatever their size. A stage
  judged longer than 1 hour (was 4) is now split.
- **The plan-size check divides by 0.4 hours per session, not 1.5.** The new
  figure is measured, and it keeps the 10-session line in about the same place
  now that the judged hours are shorter.
- **`create-issue` asks fewer and clearer questions.** Questions now come
  under the drafted ticket, and each one quotes the line it is about. A claim
  that neither you nor a checked source made is taken out instead of asked
  about, even when a handoff or findings file states it. A detail that does
  not stop the work from starting is left out, or listed as to be confirmed. A
  topic you call irrelevant is removed from the whole ticket. The preview
  lists everything that was settled without asking.
- **Acceptance criteria are never left open.** An unknown that decides
  whether a criterion is met is now always asked. Other open points, such as
  where something runs or which repo it lives in, go in a new optional **To be
  confirmed** section of the default template. A team template with its own
  section list keeps it, and adds that section to use it; until then open
  points go at the end of Context.
- **The gap review drops no question.** It used to report at most 5 blockers
  and gaps. Now every one is kept, and a ticket with more than 5 still open is
  called not ready: you can answer them, turn it into a time-boxed
  investigation, split it, or not post it. A template's `review.max_questions`
  now sets the point to flag above, and cuts nothing.
- **The default template asks for one to three acceptance criteria.** With
  more, the gap review asks which ones a single check covers, or proposes a
  split; the ticket is not refused. A team template that sets no
  `review.extra_checks` of its own gets this check too; `extra_checks = []`
  turns it off.
- **The gap review raises less noise.** The rollback and location check
  applies only to a request to run something in a live system, not to a ticket
  that builds something, and the plain-words check applies only to the
  sections a template marks `no_identifiers`.
- **A handoff says whose word each line is**: what the user decided, and what
  the session concluded by itself.

## [0.31.0] - 2026-12-22

### Added

- **A template can keep the status on the GitHub issue itself.** With
  `status_target = "issue"` under `[work]`, `work-issue` and `/stage-run` set
  GitHub's built-in issue status instead of a project board field, so no board
  access is needed. They never reopen a closed issue, and an issue that is
  already in progress or in review keeps its status when work starts. Without
  the key nothing changes: the status still goes to the board.

### Changed

- **`work-issue` names the board field your template uses.** When the ticket's
  tier comes from a board field, the start line gives that field's own name. It
  used to say "Effort" whatever the field was called.
- **`work-issue` links its branch to the GitHub issue.** The branch is now
  created with `gh issue develop`, so the issue shows it before a pull request
  exists. This puts an empty branch on GitHub when the work starts; commits
  still wait for the `Push?` yes. When the link cannot be made, the run says so
  and branches in the clone as before. Jira tickets are unchanged.
- **The run-to-the-end pages match the driver.** `/plan-run-local` now names
  the stages a `run: to-end` plan leaves for a person, with the reason, before
  it asks to start, and it handles the `run-blocked` and `bad-plan-flag`
  statuses and a bare `--resume`. [The reference](docs/reference.md) lists both
  statuses and the status file's `final` and `blockers` fields. The example
  plan flags line in the plan template opens with `run: to-end` and
  `merge: auto`.
- **The `Artifacts check:` line reports fewer expected files.** Test files, and
  files another stage of the same plan lists in its `## Artifacts`, are no
  longer named as `outside`, so a note there means something unexpected. A
  stage's edit to a file another stage owns is not named either.
- **A run to the end lands stages in every repository of the plan.** The local
  driver checks a stage in another repository against that repository's own
  critical list, frozen at the run's start like home's, and merges its stage
  pull request there. A stage that touches a critical path is parked with its
  pull request open. When the repository's list cannot be read, the stage is
  not started and is listed as a blocker (`critical-unread`). Before, every
  such stage was set aside for a person.

- **A batch of issues can span repositories.** `/plan-stages` given issues of
  several repositories builds one plan: each issue is a stage of its own
  repository, whose clone must sit beside this one, and each repository gets
  its own merge-method lookup and critical list. At closeout, each final pull
  request carries the `Closes` lines of its own repository's issues, where one
  body used to hold them all. Before, a batch refused any issue of another
  repository.
- **A run to the end files its proposed issues after the merge yes.** The final
  `Merge?` question for the plan's own repository now lists the issues the
  final review proposed, each with its full title and body, and `merge and post
  as listed` files them, links them and records where each piece of parked work
  went. Running the step again files nothing twice, and an issue for another
  repository stays in the proposed set for a person. A session of the
  unattended run itself cannot post: `run_review.py post --confirm` refuses it,
  for queued comments too. Before, nothing filed them unless someone remembered.
- **Planning asks for a real check where a design assumes how a tool behaves.**
  When a frozen decision rests on unverified behaviour of an outside tool or
  service, `/plan-stages` gives the stage that builds on it an acceptance check
  that runs the real thing, or has the stage say why that is impossible and who
  verifies it. The plan review looks for a missing one. Plans already running
  are unchanged.

### Fixed

- **A run to the end no longer merges a stage over red or unfinished checks.**
  The local driver waited only for the checks a branch rule requires, and plan
  branches seldom have one. It now waits for every check on the stage's pull
  request, up to 30 minutes, and leaves the pull request open as a blocker when
  one is red, cancelled or still running. A pull request that shows no check is
  given a minute to show one, so a repository without CI still lands.
- **A stage session no longer guesses whether the local driver merges its pull
  request.** The driver now says so at launch, with `PSR_DRIVER_MERGES=1` in
  the session's environment exactly when it will merge the stage itself. Under
  `merge: auto` a session merges its own pull request unless the variable is
  set. Before, it inferred the answer from repository files, which can describe
  a newer driver than the one running, and the work was then left unmerged.
- **The local driver lands a stage that was done again.** It checks and merges
  the newest `-redo-<K>` branch of the stage. Before, it looked only at the
  stage's first branch, so redone work was set aside as blocked.
- **The local driver checks a batch plan's issues before it starts or resumes.**
  A stage whose issue's AI prompt changed after its snapshot is set aside as a
  blocker and added to `PARKED.md`, and nothing starts when an issue cannot be
  read (`STATUS: issue-check`). Before, the check existed but nothing in an
  unattended run called it.
- **`issue_batch.py check --park` can be run twice.** A stage already in
  `PARKED.md` is left as it is, where the second run used to fail.
- **A multi-repository plan accepts SSH-style repository addresses.** A
  `## Repositories` row written as `host:owner/repo.git` now records its
  stages' pull requests, and a clone made over SSH matches a row written as
  `https://`, and the reverse. Before, no form passed both checks. `ssh://`
  addresses work as they did.

## [0.30.0] - 2026-12-22

### Changed

- **A GitHub template can declare issue fields.** The new `[issue_fields]`
  table maps an account's own issue fields, by id, to priority, size or any
  template field. `create-issue` writes them on the issue itself, and
  `work-issue` reads its tier from the one mapped to `effort`. Repos of another
  owner are left alone. A template without the table behaves as before. The
  built-in template suggests Priority, Size and Effort in a commented block, and
  [the template guide](docs/ticket-templates.md) has the setup steps.
- **`work-issue` sets a run up in one call.** The new `work_core.py start`
  fetches the ticket, assesses it, checks the model and effort, builds the
  claim, searches for an open pull request, checks the clone and names the
  branch, then prints one digest with the AI prompt in full once. The claim is
  still its own confirmed write, and every stop is unchanged. It replaces about
  nine separate calls, each of which re-read the whole session. The older
  subcommands still work.
- **`create-issue` drafts from what the session already found.** A session that
  has looked into a problem hands over a `findings.md`: each fact with its
  source, and what was not checked. The draft is grounded on it, its sources
  count as read, and a search runs only for a fact it lacks. The gap reviewer
  gets the file too, so a dropped finding is raised. `work-issue` writes one
  before creating a follow-up. Without the file, a run is unchanged.

### Fixed

- **Ticket evidence markers work with any line ending.** A body or comment with
  CRLF or CR line endings is now read the same way as one with LF endings.

## [0.29.0] - 2026-12-22

### Changed

- **`/plan-run-local`'s `--ignore-usage-gate` now also skips the wrap-up.** A
  stage started under the override is no longer told to save its work and stop
  near the 5-hour or weekly limit; it runs until it finishes or hits the limit.
  A stage cut off there leaves no handoff note.

### Added

- **A local plan run can be asked to stop cleanly.** Tell the session running
  `/plan-run-local` to stop, or run the new `plan_run_local.py stop`: the
  stages in flight finish and merge as usual, nothing new starts, and the run
  ends with `STATUS: stop-requested`. Before, the only way was to kill the run
  by hand, which could cut off a stage that had just started.

### Fixed

- **The cloud-run example no longer pins an old model.** It showed
  `claude-sonnet-5` in the call that books a stage, which a session could copy.
  It now takes the newest full model id of the stage's family.

## [0.28.0] - 2026-12-20

### Added

- **`/plan-run-local` now guides the stages that need a person.** When the
  automatic stages are done and only `human`, `live` or `local` stages are
  left, it offers each as a card (one `live` stage at a time), waits while you
  run it in its own session, and carries on once the stage is `done`. The wait
  is a new `plan_run_local.py watch` command that polls the pushed plan with no
  model involved. Before, the run stopped and only named the stages.

## [0.27.0] - 2026-12-20

### Added

- **A `run: to-end` run's final review now fixes clear defects once, by
  itself.** It sorts what it finds: a clear defect in the run's own files is
  fixed in one round by a cheaper model; anything older than the plan, a
  matter of design or taste, a changed default or a critical area is only
  raised. More than five fixes, or a fix that strays outside the run or onto a
  critical path, means no fix and a "needs rework" note. A second review then
  checks the fixes and only raises. The run review lists what was fixed and
  what was raised. Plans without `run: to-end` are unchanged.
- **A `run: to-end` run can take a default instead of stopping, and reports it
  as a decision card.** A stage records its choice, the alternatives and where
  to look; when a choice is best made by looking, it may build both variants,
  up to a cap per run. The run review shows each with where to look and how to
  answer. Questions on a frozen decision, a risk path or a shared contract
  still stop the stage.
- **A `run: to-end` run now keeps one review page current and ends in one
  question per repository.** After every stage the local driver rewrites
  `.plan/RUN-REVIEW.md` on the plan branch: whether the run is still going,
  then the blockers with where to look and how to resume, what was built,
  what was not verified, and every queued post in full. When every stage is
  done, the driver runs closeout itself, which copies the review into the
  final PR, and `/plan-run-local` asks one `Merge?` per repository: `merge and
  post as listed` or `don't merge`. Queued comments are posted only after
  that yes, once each. A run that stops short asks nothing and shows the
  blockers instead.
- **A batch of GitHub issues can now become one plan.** Give `/plan-stages`
  issue references instead of an idea: each issue you authored becomes one
  stage, ordered by the issues' blocks links, with its AI prompt copied in
  verbatim at the start; others are listed as skipped. The plan runs to the
  end on one integration branch, its final PR closes the issues, and an issue
  edited after the start is parked instead of worked. Jira issues are refused.
- **A plan can now say how far a run goes: `run: to-end` or `run: watch` on
  its plan flags line.** The local driver reads it in one place; `to-end`
  needs `merge: auto` and is refused without it, and an unknown value is
  refused and named. A plan with no `run` entry, which is every plan made
  before this, behaves exactly as before. The behaviours `to-end` switches on
  arrive in later changes.
- **A `run: to-end` run now carries on past a blocked stage.** The local
  driver sets the stage aside, skips every stage that depends on it, keeps
  running the rest, and ends with the stages done, blocked and not run listed
  and the plan left open. After a driver crash, `driver run --resume` sets
  aside any stage left half-done instead of running over it. Plans without
  the flag stop at the first blocker as before.
- **A `run: to-end` run keeps critical work out.** The local driver freezes a
  critical list at the start (the plugin's risk paths, the files that steer
  the agent, and `Critical:` lines from the plan, the repository and the
  owner), never starts a stage that is critical or unclear, and checks each
  stage's diff before it merges the stage PR into the plan branch itself; a
  diff touching the list leaves the PR open and the stage parked. Plans
  without `run: to-end` are unchanged.
- **New plans run to the end by default, and every handoff offers the whole
  run.** `/plan-staged-rollout:plan-stages` asks once whether to watch each
  stage or run to the end (the default) and writes the answer on the plan
  flags line. In a `run: to-end` plan, the end of bootstrap and the end of
  every stage offer `/plan-staged-rollout:plan-run-local` — printed, and as a
  desktop-app card beside the next-stage cards — not only the next stage.
  Plans with no `run` entry keep today's wording.
- **A `run: to-end` run cannot post anywhere by itself.** Its stage sessions
  start with an allow list: commands that are not listed are refused, no
  settings file adds rules of its own, and no MCP server loads. Issue comments
  and status changes the ticket adapter would post are queued instead, in a
  file the driver keeps outside `.plan/`, tagged with the stage that asked;
  only the plan's own issues and pull requests can be targeted, and text that
  looks like a token is refused. The ticket move at a stage's start still
  goes out. Plans without `run: to-end` launch exactly as before.
- **A `run: to-end` plan that stopped on blocked or critical stages can be
  closed partially, but only when you ask.** The run never closes itself: it
  leaves the plan open and says so. An explicit `/plan-close` then carries
  the unfinished stages over, listed first, each as a parked-work entry, so
  the final review runs over what was finished and the closeout goes on from
  there. A plan without `run: to-end` is still refused until every stage is
  done or skipped.

### Changed

- The README now explains running a plan to the end: the creation question,
  what keeps critical work gated, how the run goes past blockers, the queued
  posts and the run review, and turning a batch of issues into a plan.
- `DECISIONS.md` now records the run-to-end decisions still in force:
  continuing past blockers, run review cards, the whole-run offer and issue
  batches.
- **A stopped local stage now tells you what it said last.** When a stage run
  by `/plan-run-local` stops short of done, or dies, the driver's status line
  now carries the stage session's final message (up to 500 characters), and
  the run quotes it instead of saying the outcome is unknown. Next to merging
  the stage's PR or waiting, the run now offers a card that resumes the stage
  in a new session where you can watch it.
- **A stopped local stage's merge is no longer the default answer.** The
  run now checks the stage's pull request first: it recommends merging only
  when every check passed, nothing conflicts and the stage's last words show
  it finished. Otherwise it recommends resuming the stage in a new session,
  and says which part of that evidence was missing.

## [0.26.0] - 2026-12-19

### Added

- **New `/plan-usage-report` command: a report you can share of where the
  plugin's time and tokens go.** It reads this machine's Claude Code session
  logs and configuration, never the network, and writes one Markdown report
  with a JSON copy beside it: tokens, requests, context and time per session
  kind and per plugin version; which stages a runner launched; the questions
  asked and the skill or plugin that asked them; permission and hook denials
  with the retries they caused; bookkeeping in calls and tokens; the first
  turn's context by source; and the plugins, hooks, MCP servers and settings
  by name. A script does every count, so two reports compare; it holds no
  code, prompts, paths or project names, and refuses to write one that would.
  Read it before you share it.
- **`work-issue` can fill its pull request body from your own layout file.**
  Name the file once with `pr_template` in the plugin's config, and the
  workflow fills that file's headings, keeping the ticket reference and the
  attribution footer and never claiming more than ran. Unset, the body is
  unchanged; set to a missing file, it says so in one line and uses the
  built-in body.

### Changed

- **The session-start notice stays quiet when a repo has several plan
  branches.** It used to tell Claude to ask which plan you meant, and that
  question came up in sessions that had nothing to do with any plan. Now the
  hook says nothing in that case; `/stage-run` still asks which plan branch to
  check out when you run a stage, and `/plan-run-local` still refuses and names
  the branches.

- **Kept plans now go to `docs/plans/<slug>/` instead of `.plans/<slug>/`.**
  `.plans/` was one letter from the live `.plan/` folder, and hidden. Nothing
  reads either folder, so plans already kept in `.plans/` keep working where
  they are. To move them, run `mkdir -p docs/plans`, then
  `git mv .plans/<slug> docs/plans/<slug>` for each. If your repository
  publishes `docs/` as a website, kept plans are now inside it.

- **A missing `blocks` link between batch drafts is now a review blocker.**
  When `create-issue` drafts several tickets at once and a draft's text says it
  must wait for, or come before, another ticket without a matching `blocks`
  link, the gap review now reports it as a `blocker` (new check
  `missing-blocks-link`) on the draft that is blocked, so the approval gate
  waits until it is linked or waived. The batch reviewer compares every draft's
  stated orderings with every draft's links, and the skill tells the drafter
  that a links table it is handed is a floor, not the full set. Orderings
  against a team, system or approval stay a `dependencies` gap.

- **A stage's preflight is one script call.** Before any stage work, a stage
  session ran about eight checks one tool call at a time, each re-reading the
  whole session. `preflight.py` now runs them all — git and upstream, fetch,
  fast-forward, clean trees, the two-tree rule, the ledger reconcile and the
  brief stamp — and prints one verdict, `OK`, `REPORT` or `STOP`, followed by
  the ledger slice. New plans carry it as `.plan/preflight.py`; in a plan
  scaffolded earlier, `/stage-run` uses the plugin's copy. A plan branch with
  no upstream now stops with the push to run; the session pushes it and runs
  the preflight again.

- **A stage's finish bookkeeping is two script calls.** After a stage's work,
  the finish protocol ran about ten bookkeeping steps one tool call at a time,
  around the merge question. `finish.py pre-merge` now writes the `Actuals:`
  and `Artifacts check:` lines and the stage's row, commits, pushes the stage
  branch, opens the stage PR and checks whether a sibling merged first;
  `finish.py after-merge` fast-forwards the clone, runs the estimates check,
  adds the parked entries, records the row `done`, commits and pushes. Each
  prints one verdict, `OK`, `REPORT` or `STOP`, in the preflight's format. The
  Acceptance evidence, the row's one-line result, the merge question and the
  worktree teardown stay with the session. New plans carry it as
  `.plan/finish.py`; in a plan scaffolded earlier, `/stage-run` uses the
  plugin's copy.

### Added

- **CI rejects a pull request that edits a released changelog section.** An
  entry once landed under an already released version after a release renamed
  `## [Unreleased]`, and nothing caught it. `scripts/check_changelog.py` now
  fails such a pull request, and one that changes a shipped path without a new
  `## [Unreleased]` entry. Release pull requests are exempt, and a
  `Changelog-override: <reason>` line in the description overrides it.

## [0.25.3] - 2026-12-15

### Fixed

- **Questions and reports name a stage in words before its code.** A dialog
  that said only `S3` was hard to read when coming back to a session cold, and
  setups that refuse coded dialogs made Claude ask twice. Stage runs, the
  runners' merge question and the skill now say "the login form stage (S3)".

## [0.25.2] - 2026-12-14

### Fixed

- **A stage no longer adds parked work to `PARKED.md` by hand.** An entry
  appended at the end of the file landed under `## Proposed issue set`, which
  the final review rewrites. Each plan now carries `.plan/parked.py`, which
  adds entries under `## Entries` and refuses one with no `From`, `What` or
  `Why parked` line. The final review and `/plan-close` move back any entry
  that still landed under the proposed set. In a plan scaffolded earlier,
  `/stage-run` uses the plugin's copy.

## [0.25.1] - 2026-12-14

### Fixed

- **work-issue always asks to merge in a dialog and never arms keep-alive.**
  A rule to keep a large session warm could turn the question into plain
  text, and the typed answer then kept the session that started the work from
  being woken. A session left waiting on the dialog for long may pay one
  prompt-cache rewrite.
- **The model and effort switch now says the app may ask to approve it, not
  that it will.** Whether a prompt appears depends on the user's permission
  settings.

## [0.25.0] - 2026-12-11

### Changed

- **work-issue and `/stage-run` no longer ask their own question before
  switching a session to the required tier.** Each says in one line what
  will switch and why, then calls only the switch for what differs (model
  first, then effort); the desktop app's prompts are the confirmation, one
  per setting. A denied prompt stops on the existing mismatch line, as
  before. Plans scaffolded from now on carry the same change in their
  `PLAN.md`; existing plans keep the question. `/plan-stages` and
  `/plan-run-local` still ask first.

## [0.24.0] - 2026-12-11

### Added

- **A handoff now offers to archive the old session once the new one takes
  over.** Where the desktop app can archive sessions, the handoff asks once,
  in the end-of-turn question after the session card, and on a yes archives
  itself on the new session's first wake (or at once when no card was used),
  as the last call after the closing message. Without it, the old session
  kept being woken, and billed on its whole context, each time the new one
  ended a turn.
- **A work-issue run's effort-log row can now answer whether its tier was
  right.** `effortlog.py log` takes a repeatable `--board-field NAME=VALUE`,
  stored as a `board` object under the board's own field names, and an
  `--effort` that wins over `CLAUDE_EFFORT`. The row also gains
  `active_minutes` (idle gaps capped at 5 minutes) beside `elapsed_minutes`,
  and counts of operator messages and question dialogs read from the
  transcript. The work-issue skill notes the effort at the claim, before the
  close lowers it, and passes it with every board value. Every existing key
  keeps its meaning.
- **The effort log can now be read back as a calibration summary.**
  `effortlog.py report` reads the log (`--log`, else `CLAUDE_EFFORT_LOG`)
  without writing to it and prints Markdown tables of the work-issue runs,
  grouped by the effort each run worked at (with the estimated tier beside
  it) and by each board value found in the rows. Each group shows its run
  count, outcomes, total and median active minutes, tokens, and operator
  message and dialog counts. A run missing the field goes to an `unlogged`
  group, and the optional `--min-rows` hides small groups.

### Fixed

- **work-issue always offers the in-place model switch on a tier mismatch.**
  The offer now comes first, regardless of any other reason the ticket gives
  to stop or wait, such as a not-before date in its AI prompt; before, such a
  reason could lead the session to stop on the manual "switch, then type go"
  line without offering the switch.
- **A board field the routed board lacks no longer fails the whole filing.**
  When a template maps a field that one routed board does not have, the GitHub
  adapter now leaves that field blank with a warning, sets the other fields,
  and reports set-fields as verified, so `post` still runs its link and comment
  steps. A field that exists but lacks the requested option still fails.

## [0.23.1] - 2026-12-09

### Fixed

- **The gh body guard no longer blocks `--body-file` off Windows.** Only native
  Windows `gh` reads the file as cp1252; on Linux and macOS it reads UTF-8, so
  the denial sent every PR there through the adapter for nothing. The
  `--body "@path"` denial still applies everywhere.

## [0.23.0] - 2026-12-08

**Codename:** Gotta Plan 'Em All

### Added

- **A plan's parked work is grouped before anything is filed (#395).** No
  stage files an issue any more, the final review included. Work a stage
  finds and will not do goes in one list, `.plan/PARKED.md`, scaffolded into
  each new plan. The final review reads the whole list and proposes an issue
  set: which entries each issue absorbs, why they piled up, how the issues
  link, and which clusters deserve a later plan. `/plan-close` shows that set
  once and files it in one batch after your yes, and the final pull request
  lists every entry with where it went. Unattended, nothing is filed and the
  set is shown as proposed. Plans already in flight carry on as before.

- **A batch can file a new parent and its children in one run (#393).** A
  child's draft names a parent that has no number yet as
  `@batch:<subfolder>` (in its parent, a link target or its text). The
  approval preview shows it as "new: <parent title>", and posting the
  parent records its number so each child's post fills it in: the child
  becomes a sub-issue of the new parent and its body links to it, with no
  hand edit after the approval. A child posted before its parent is refused
  with the draft to post first, and a batch may hold more than one parent.
  Works on GitHub and Jira; a plain number or key behaves as before.

- **Runner-measured actuals at closeout (#335).** When a stage session run by
  the local runner crashes or times out before recording its time and tokens,
  the closeout usage report now fills that stage in from the runner's record
  instead of listing it as not measured: from the session's own transcript
  when it is still on disk, otherwise from the runner's start and finish
  times. Such rows are marked as runner-measured. The runner keeps that
  record in a new `history.jsonl` that survives restarts, and
  `effortlog.py usage` can now measure a named session with `--session`.
  Stages with recorded or waived actuals, attended runs and cloud runs are
  unchanged.

- **Impact and cost on a "different plan" verdict (#334).** Before choosing,
  you now see whether the new stage is Required, Worthwhile now or Can be
  deferred, and the top of its estimate range. A fourth choice, "leave it
  out", records the work as a follow-up instead of adding the stage. The
  scope referee's inputs and verdicts are unchanged, and plans already
  scaffolded are not updated.
- **A `handoff` skill (#385).** `/plan-staged-rollout:handoff` writes a record
  scoped to the exact next step and prints the prompt that starts a fresh
  session on it. The record goes to the project's Daikenja ledger when a
  Daikenja config covers the project, and to a file under the Claude home's
  `handoffs/` folder otherwise; Daikenja is not a dependency. The size check's
  "chain of sessions" shape now names it, and the docs explain when to use it.
- **The plan format can name other repositories (#382, part 1).** A plan kept
  in a home repository may list the other repositories its stages change in
  a `## Repositories` table (`repo | url | final-merge`), and mark each
  stage's repository in a new last stage-index column, `repo` (empty means
  home). One shared module, `scripts/multi_repo.py`, parses and checks both:
  a repository name must be one safe folder name, a URL may not carry a user
  or token, and every `repo` cell must name a row. The plugin validator runs
  it on the example plans, and `/plan-stages` bootstrap fills the table,
  strips userinfo from URLs it reads, and creates `plan-<slug>` in each listed
  repository's sibling clone after the same commit OK. A plan without the
  table works exactly as before. Running stages in other repositories comes
  in later parts.
- **A stage in another repository can be started and found (#382, part 2).**
  The ledger gains a `## Stage locations` section, one row per stage outside
  home (`Stage | Repo | Branch | PR`), written when the stage starts and
  given its PR link when the PR opens. `scripts/multi_repo.py start` checks
  the sibling clone `../<name>` (present, a git repository, `origin` matching
  the plan's URL), fetches it, cuts `plan-<slug>-s<N>` from
  `origin/plan-<slug>` with no upstream, makes the worktree
  `../<name>-<slug>-s<N>` and writes the row; a branch the stage already has
  is resumed. Every reader validates a row first (the repository is a listed
  one, the branch is the stage's, the PR belongs to that repository), and a
  PR lookup that fails stops with the repository and the call named instead
  of guessing. The local runner looks for a stage's branches in the clone it
  lives in, stopping with `STATUS: stage-location` when that cannot be told
  safely, and `renumber_stages.py` counts a stage in another repository as
  started. Nothing changes for a plan without a `## Repositories` table.
- **Closeout opens one PR per repository, and the cloud runner refuses
  multi-repository plans (#382, part 3).** `/plan-close` on a plan with a
  `## Repositories` table checks every sibling clone's `origin`, refuses
  while a stage is in flight or a stage PR is open in any repository, then
  opens one plan→default-branch PR per repository whose `plan-<slug>` is
  ahead, in the table's order with home last; an untouched repository is
  reported "no changes, no PR". Each merge stays a person's yes, with that
  repository's own `final-merge` method; closeout merges none. Each PR's link
  goes into a new `## Closeout PRs` ledger section, so a re-run skips a merged
  PR, reuses an open one and opens the rest. `/plan-run-cloud` refuses a plan
  that lists other repositories, and gains `--plan <slug>` to pick one plan
  branch when several exist. The decisions live in a new script,
  `scripts/multi_repo_close.py`.
- **Stages run in another repository (#382, part 4).** The plan template's
  operating protocol gains *A stage in another repository*. Such a stage's
  branch is cut from that repository's `origin/plan-<slug>`, its worktree
  sits at `../<name>-<slug>-s<N>`, and its PR goes into that repository's
  plan branch. The session stays in the home clone, and every ledger write
  for the stage, evidence included, is committed directly on the home
  `plan-<slug>`. The preflight check, the dependency gate and teardown read
  the stage's recorded PR through the new `scripts/multi_repo.py pr-state`.
  A lookup that fails stops the stage and is never read as merged or not
  merged. `/stage-run` runs these steps and asks which plan to use when
  several `plan-*` branches exist and none is checked out. `RUNNER.md` stops
  such a stage in the cloud or wherever the plugin's script is missing. A
  scripted test runs two stages of the multi-repository example end to end.
  The steps for a single-repository plan are unchanged.
- **`/plan-run-local` drives stages in other repositories (#382, part 5).**
  Before starting anything, the local driver checks every row of a plan's
  `## Repositories` table: the sibling clone is present and is a git
  repository, its `origin` matches the row, and it has
  `origin/plan-<slug>`. It reports every problem in one `repo-check` stop.
  A stage in another repository starts through `multi_repo.py start`: its
  location row is committed and pushed on the home plan branch first, and
  the session gets the sibling clone and the stage's worktree through
  `--add-dir`. Events, `driver status` rows and halt messages name the
  repository and branch, and a halt adds the stage's PR and its state. The
  driver runs the checked-out plan branch only: on a protected branch it
  names the plan branch to check out, or stops with `several-plans` and
  names them all when the clone has more than one.

### Changed

- **`create-issue` says plainly that one batch can hold several parents
  (#394).** Its batch mode and the tickets guide now describe a batch as one
  or more designs, each with its own children, plus standalone tickets, with
  one reviewer and one approval table for all of them. Each parent posts
  before its children; a standalone ticket can post at any point. Nothing in
  the code changed: a batch was never limited to one parent, only the
  wording read that way. A new test files two parents, their children and a
  standalone ticket in one batch.
- **Values shared between stages live in Frozen decisions (#336).** A value
  that an earlier stage may still settle or change and a later stage uses (a
  version, a name, a path) now gets its own entry, and stage files point to it
  instead of copying it. A stage that replaces a value also swaps leftover
  copies in unfinished stage files for that pointer. Applies to plans
  scaffolded from now on; an existing plan keeps its own `PLAN.md`.
- **The plan line is testable, and holds against a prescribed plan (#384).**
  `/plan-stages` now estimates sessions before decomposing (judged hours ÷
  1.5 hours per session, a stated starting value) and reads the range in
  three bands: low end 10 or more passes, a range straddling 10 counts as
  below and is scaffolded only on your explicit yes, high end under 10
  fails. The check runs even when a ticket or design document asks for a
  plan. Below the line it offers the cheapest fitting shape from a ranked
  table — single session, chain of sessions with handoffs, side sessions,
  subagents, chain of linked issues, plan — now the same in `/plan-stages`
  and the skill.
- **A kept plan moves to `.plans/<slug>/` at closeout.** With
  `plan-dir: keep`, `/plan-close` no longer leaves `.plan/` in place, so the
  next plan branched from `main` does not inherit it. `/plan-stages` now stops
  when the default branch still has a `.plan/` folder. **If you kept a plan
  before this change,** move it in its own commit on the default branch:
  create `.plans/`, then run `git mv .plan .plans/<old-slug>`.

## [0.22.0] - 2026-12-07

### Changed

- **`work-issue` asks about merging once, when the checks are green.** The gap
  check and the verification step now run before **Push?**, so their findings
  are fixed before anything goes out. After the push it watches the pull
  request's checks without asking, and then asks **Merge?**. In the desktop
  app it lowers the session's effort to low for these closing steps (the
  **Push?** question says so) and leaves it low unless new work starts; the model
  is never changed. In a run nobody is watching, the effort is left as it is
  and a pending verification step does not hold the push.

### Added

- **`/plan-run-local` can start a stage the usage gate holds.** Ask for it
  and the driver runs with `--ignore-usage-gate`: stages the gate would hold
  until the usage reset start anyway, and the final status line names them
  once. The machine's memory and parallel cap still apply.

- **A wrong model or effort is fixed in one question, in the desktop app.**
  When `/stage-run`, `/plan-stages`, `/plan-run-local` or `work-issue` finds
  the session on the wrong model or effort, it now offers "Switch to
  \<model> / \<effort>" and, on yes, switches this session itself (the app
  asks you to confirm), changing only what differs, then re-checks and
  carries on. The `/plan-run-local` notice puts the switch first among its
  answers, so a run is no longer started on the wrong model by answering
  yes. In a terminal, in the cloud, unattended, and in plans scaffolded
  before this version, the old "switch, then type **go**" stop stays.
- **Local stage runs pick up a long-lived login saved at Windows user scope.**
  A desktop-app session does not pass `CLAUDE_CODE_OAUTH_TOKEN` on to the
  commands it runs, so `/plan-run-local` could stop with `not-logged-in` before
  the first stage until someone wrote a helper launcher by hand. When the login
  check fails, no `CLAUDE_STAGE_LAUNCHER` is set and the session carries no
  token, the driver now reads the token from the Windows user environment into
  the stage sessions' environment only, and uses it only if it makes the check
  pass. It is never printed, logged or written to a file; other platforms are
  unchanged. A new `plan_run_local.py login` runs the same check, and
  `/plan-stages` runs it right after its weight gate, so a missing login or the
  use of the saved token is shown when the plan is created, not at the first
  stage. This amends the decision that the plugin never reads a secret
  (`DECISIONS.md`, *Running stages*). Not yet tried on a real Windows machine.

- **Unattended stages watch the weekly limit too, and wrap themselves up
  before a limit.** `/plan-run-local` checks both the 5-hour and the weekly
  (all models) usage windows before each stage, judged on the average
  increase measured per model. Near a limit, a running stage commits, pushes,
  hands off and ends (`effortlog.py check` exits `4`), and the driver waits
  for the reset within `CLAUDE_STAGE_MAX_WAIT_HOURS` and runs it again, or
  stops the run when the reset is further off. A desktop `/stage-run` does the
  same from `get_usage` and can sleep in `usage_limits.py wait --until T`. A
  weekly share of 85% or more is passed on as a warning. `run` and `next`
  take `--usage-weekly-percent` and `--usage-weekly-resets-at`.

- **`work-issue` sizes the work once the approach is agreed.** Work that fits
  one session goes ahead. Longer work first asks which parts can be dropped or
  deferred, then offers to split it into child issues under a parent that holds
  the design (handed to `create-issue`) or to work it as one ticket anyway. The
  skill and `DECISIONS.md` state the proposed parent and child links: GitHub
  sub-issues; on Jira a `relates` link plus the design link, unless a template
  allows Epic.
- **`create-issue` has a batch mode for filing several related tickets at
  once.** One drafter and one reviewer cover the whole batch (the rubric and
  template are loaded once, through the new `ticket_core.py
  batch-review-prompt`), review fixes are applied in the main session instead
  of a second drafting round, and one approval table with "Post all / Edit
  some / Don't post" replaces a preview and a dialog per ticket. A child of an
  already-reviewed design gets a light review that drops the design questions
  its parent settled, and its body is capped at 4096 bytes. Filing a single
  ticket is unchanged.
- **Agreed designs have a documented home.** `skills/staged-rollout/references/designs.md` says where a dated design is saved (including the new `designs_folder` key in `plan-staged-rollout.toml`) and when an issue may link one.

- **`/plan-stages` pushes back on oversized work before decomposing.** It asks
  what can be dropped or deferred, checks the rest against a shape table (child
  issue, "blocked by" chain, related link or plan), and recommends a parent
  issue with children when that covers the work. Pieces under the plan line run
  as a chain of sessions with handoffs. The programme check now runs only on
  outcomes that each still meet the plan line.

### Changed

- **The plan line moves from about four to about 10 sessions.** A plan also
  needs a solution design and something only a plan gives (parallel waves,
  risky writes needing the evidence ledger, a review worth its cost). The
  README, docs, skill, plan-review reference and `DECISIONS.md` now agree.
  `skills/staged-rollout/references/plan-review.md` changed, so by-carlos/tensei
  needs its vendored copy re-synced after the release.

### Fixed

- **Stages side by side no longer hold the next stage for hours.** The local
  plan runner charged each stage every point of usage spent while it ran,
  stages running beside it included, and then held the next stage until the
  reset on that inflated cost: one real run waited over four hours at 60%
  used. Each new usage reading's rise is now split equally between the
  stages running at that moment, so a stage is charged its own share. A stage
  running alone is charged as before.
- **A plan whose `.plan/PLAN.md` is not at the repo root now stops before
  the confirmation notice.** `/plan-run-local`, `/plan-run-cloud` and
  `/stage-run` check the root first and say the plan folder must be at the
  repo root by design, and the driver's error names the branch (#370).

- **The command `work-issue` prints for a ticket freed by a merge now runs, and
  names the right issue.** It is `/plan-staged-rollout:work-issue`, not
  `/tickets:work-issue`. A GitHub issue in another repository is printed as
  `owner/repo#N`: a fetched ticket's blocking links now keep that repository,
  and two issues with the same number in different repositories are no longer
  mistaken for each other.
- **A `create-issue` run writes one accurate tally line, also when it files
  several issues.** The skill asked for the effort-log line at the first
  approval answer, before posting had returned a key, so it could read
  "not posted" beside the gate answer "posted". The line is now written once,
  when nothing is left to post. `effortlog.py tally` takes `--work` and
  `--ticket` repeatedly, sums the counts over the drafts and lists every
  posted key in the `ticket` field, comma-separated. A single-issue run writes
  the same fields as before; one edited at the gate and then posted now
  carries its key.

## [0.21.0] - 2026-12-02

### Added

- **The final plan PR says when a normal merge needs a branch-rule bypass.**
  `scripts/final_merge.py decide` prints the new `squash-rule` word when the
  repository settings allow a merge commit but a branch rule restricts the
  default branch to squash, and `line --method squash-rule` words that case
  instead of saying the repository does not allow a merge commit. `/plan-close`
  follows the line with `gh pr merge <PR> --merge --delete-branch --admin` as a
  command a person holding the bypass can try; the session never runs it.
  `squash` now means the settings themselves allow no merge commit; the other
  outcomes keep their words.

- **A follow-up issue is linked to the issue it came from.** The GitHub
  adapter's `link` op accepts a `relates` link (no direction): it resolves both
  issues' node ids, calls `addRelatesTo` (the target may be in another
  repository) and reads the first one back through `relatesTo`. `work-issue`'s
  "Create a follow-up" hands `create-issue` the worked ticket as a `relates`
  link, and the default Jira template declares a `Relates` link type.
  `blocks` and parent links are unchanged.

### Changed

- **A stage session reads a slice of the ledger, not the whole file.** A new
  standard-library script, `skills/staged-rollout/scripts/ledger_slice.py`,
  prints what one stage needs from `LEDGER.md`: every block on the stage or a
  stage it depends on first and verbatim (a `blocked` row with its runbook,
  or a `### S<N>` section of `.plan/BLOCKED.md`), then the whole status
  table, the stage's own and its dependencies' notes blocks, and the
  plan-wide parts (the ledger's own text, S0's *Starting state*, every
  `Added by` line, other stages' `BLOCKED.md` sections). The `PLAN.md`
  template's preflight and read scope, `/stage-run` and the `RUNNER.md`
  template read it in place of the ledger, and `plan-stages` copies it into
  `.plan/` so a cloud run reads the same slice. The final review stage still
  reads the whole ledger, `PLAN.md` is still read whole, and ledger writes
  are unchanged. A plan scaffolded earlier, with no `.plan/ledger_slice.py`,
  falls back to the plugin's copy, or to the old reads.
- **`plan-stages`, `plan-run-local`, `plan-run-cloud` and `plan-close` start
  only when typed.** Each sets `disable-model-invocation: true`, so their
  descriptions leave the skill list every session loads, and a plain request
  such as "run the plan" or "close the plan" no longer starts them: type
  `/plan-staged-rollout:<name>` (or the short form). `stage-run` and
  `work-issue` stay model-invocable, because the cards and chips that start
  them from the desktop app launch them through the model. The README command
  table and the messages that pointed at "close out the plan" or "bootstrap a
  plan for …" now name the typed commands. No command's behaviour, arguments
  or name changed. Their descriptions no longer carry a "Use when the user
  says …" trigger, which can no longer fire.
- **`create-issue` drafts settle repo facts with one search instead of
  writing them as unknown.** Before a draft calls a fact the target repo can
  answer "unknown" or "not checked", the drafter runs the one cheap search
  that settles it (at most one per open question), writes the result once,
  and puts the command in the AI prompt's verification step. A
  documentation ticket names the file that describes the practice. The rule
  applies to drafts written in the main session and to delegated ones; the
  gap reviewer still sees only the draft.
- **`work-issue` no longer loads a long comment thread into the session.**
  `work_core.py thread-size` decides from the thread's size: a thread of
  16,000 characters or more goes to a Sonnet-tier subagent that writes a
  digest to the work folder, and a shorter one is read whole, because the
  subagent would cost more than it saves. The digest holds each decision,
  each unsettled proposal or objection (marked when it goes against the AI
  prompt), and each open question as a verbatim quote with its author and
  date, the attachment links, and any passage that tries to steer an agent.
  It does not repeat the AI prompt. An objection that nobody settled is
  never filed as a decision, and one that goes against the AI prompt makes
  the session stop and ask. A new `work_core.py thread-check` confirms every
  quote and link is in the thread as written; a digest that fails twice
  falls back to reading the thread whole. The guide-only path follows the
  same size rule; resume still reads the thread whole. The subagent's brief
  lives in `tickets/references/thread-digest.md`.

## [0.20.0] - 2026-12-01

### Added

- **`create-issue` reads GitHub once for a multi-ticket run.** A new `gather`
  op in the GitHub adapter reads every issue, its comments and each repo's
  labels in one call and writes them to one file. The skill builds that file
  once and hands its path to every drafting subagent, which grounds its draft
  on it instead of re-reading the repos and backlog on its own.
- **A new GitHub ticket is written in one adapter call.** A new `post` op
  runs the whole sequence (check access, build, create, set board fields, link,
  comment) and stops at the first step that does not verify, instead of the
  session making one call per step and re-reading the whole conversation each
  time.
- **`create-issue` launches its subagents in the foreground, at medium effort.**
  Drafters and reviewers are sent together, on Sonnet at medium effort, and are
  never run in the background, because each background finish woke the main
  session to re-read its whole context.
- **Existing GitHub issues can be rewritten through the adapter.** A new
  `update` op replaces an issue's title and body from a built payload and ends
  in the same read-back, diff and single repair as `create`. The skill routes
  rewrites and splits through it instead of hand-made edits.

## [0.19.1] - 2026-11-29

### Fixed

- **Issues filed on a personal GitHub account now get their type.** The type
  lookup asked only the organization endpoint, so every user-owned repository
  was reported as having no such type. It now asks the repository, which
  answers for users and organizations.

### Changed

- **The default template offers only issue types the tracker ships with.** On
  GitHub that is Task (the default), Bug and Feature, in place of Story and
  Spike. On Jira it is Story (still the default), Task and Bug, without Spike.
  A spike now keeps the default type: its title starts with `[Spike]` and it
  states its time box and what it must produce. If your Jira site has a Spike
  type, or your template extends the default and sets `types.default` to a
  removed type, list the types you want in your template's `types.allowed`.

## [0.19.0] - 2026-11-27

### Fixed

- **`work-issue --after` now works with the `gh` that Debian ships
  (2.46.0).** The wait asked for a field that release doesn't have and hid
  the error, so it would have timed out after 24 hours even once the blocking
  issue closed. Reading the blocker, recording the dependency and the wait
  now use `gh api`, and after 30 failed lookups in a row (about half an
  hour) the wait stops and shows the error. Creating an issue's blocked-by
  links, and reading its links, type and parent, work on that release too.
- **The plugin no longer tells a session to run `python` where only
  `python3` exists.** The `gh-body-guard` denial now names the interpreter
  it found on your machine, and the commands in `/plan-stages`, `/stage-run`,
  `/plan-close` and new plans say `python3` (`python` on Windows).

### Added

- **`/plan-run-local` now sends a progress ping as each stage starts and
  finishes.** A run of several stages used to be silent until it stopped. You
  now get a short notification when a stage starts (with its model and
  effort), when it finishes (with its outcome) and when the run starts waiting
  for a usage reset; with Remote Control on it reaches your phone. The driver
  writes these lines to `events.log` beside its status file. Pings are on by
  default, and how a run that needs you is reported is unchanged.

### Changed

- **`/plan-run-local` now runs independent stages side by side, ramping up
  by usage.** Stages that don't depend on each other used to run one after
  another. The driver now starts two at once, a minute apart, and adds more
  only once the stages it has run show how much of the 5-hour usage limit
  one stage takes and there is room for another; when usage runs short it
  starts nothing new and waits for the reset. Each stage still runs in its
  own worktree, a stage never starts beside one it depends on, and stage PRs
  still merge into the plan branch one at a time. When one stage needs you,
  the stages already running finish and the status line names every stage
  that stopped. `--resume` now takes several stages (`--resume S2,S3`). The
  cloud runner is unchanged.
- **`/plan-run-local` now also checks that this machine has room before it
  starts another stage beside running ones.** Each stage is a full session,
  so a laptop could run short of memory before the usage limit filled. The
  driver now starts one more only while there is free memory for another
  stage session and fewer stages are running than a cap. The new
  `CLAUDE_STAGE_MAX_PARALLEL` setting sets the cap (default half your
  cores; `1` runs stages one at a time). `driver status` shows a held
  start, the free memory it read and the cap. A running stage is never
  stopped, and nothing new needs installing.
- **`/plan-run-local` now has a tested launch hint for its orchestrator
  session: Sonnet at low effort.** The opening notice used to say this inline
  as an untested guess; it now points to a `## Launch hint` section (the one
  home for the advice) and tells the user to switch model before answering
  yes. Haiku was tried in an attended run and is not recommended: it skipped
  the usage-limit step without saying so. Nothing switches the model for you.

### Added

- **The plan review now checks that risky stages have targeted evidence.** The
  final review stage lists each stage whose `## Artifacts` name a risk path
  (defined once in `references/risk-paths.md`) and looks in its ledger notes
  for a command and output that exercises the risky change. A stage without
  one becomes a loose end, resolved like any other; nothing blocks a merge and
  the ledger columns are unchanged. A worked example is in
  `examples/risk-evidence/`.

### Fixed

- **`/plan-run-local` now ends a crashed or hung driver with a status it acts
  on.** A watchdog inside the driver reports `driver-hung` when the driver's
  main loop stops making progress for 5 minutes. It also stops the stage
  session in flight and exits, which wakes the orchestrator; before this, a
  hang woke nobody. A git command that gives no answer now ends the run as
  `git-timeout` instead of hanging it. `driver status` says a driver is gone
  when its status file still reads `running` but has not been updated, and
  the orchestrator has instructions for an exit with no `STATUS:` line. Each
  stage session's process id is recorded, and a new run refuses to start
  while an earlier driver's stage session is still running
  (`stage-session-alive`), so a restart no longer starts a second session on
  the same stage.

- **Renumbering stages now rewrites stage-numbered paths too.** A path built from
  a stage's number, such as `logs/<slug>-s6/`, used to keep the old number when
  `renumber_stages.py` moved the stage, so a stage could point at another
  stage's folder. Those `<slug>-s<N>` tokens now follow the same old-to-new map
  as the stage ids. Branch and worktree names (`plan-<slug>-s<N>`) are left as
  written, and ids, file names and every other rewrite behave as before.

- **The session-start announcement now reads the plan from the plan branch.**
  A stale copy of the plan folder left on `main` (or any non-plan branch) made
  the announcement name a stage that was long done. With exactly one `plan-*`
  branch (local or `origin/plan-*`) the hook reads the ledger and stage index
  from it with `git show`; with none it reads the working-tree folder as
  before; with several it names them and announces no stage. Closeout and the
  stage commands are unchanged.

### Added

- **Stage and final pull requests now have a body-safe way to open.** The
  GitHub adapter gains `pr-create` (`--repo`, `--base`, `--head`, `--title`,
  `--body-file`, `--confirm`): it reads the body file as UTF-8, posts it as
  ASCII-escaped JSON through `gh api`, then reads the pull request back and
  checks title, base, head and body, ending `VERIFIED` or `FAILED`. Without
  `--confirm` it prints the payload and posts nothing. Until now the
  `gh-body-guard` hook denied `gh pr create --body-file` and the adapter only
  built issues, so each session improvised a payload. A plan's finish step 4
  (the scaffold template) and `/plan-close` step 5 now name `pr-create` and
  keep the explicit base, the cloud runner template's MCP override covers it,
  and the guard's denial message names it, with the full command for
  `gh pr create`. The guard is not loosened and the issue `create` path is
  unchanged. Plans already scaffolded keep their old finish-step text until
  regenerated; the guard's message points their sessions at `pr-create`.

- **The final plan PR's merge method now comes from what the repository
  allows.** `/plan-stages` reads the default branch's allowed merge methods
  (repository settings and any `pull_request` branch rule) with the new
  `scripts/final_merge.py` and records `final-merge: merge`, `squash` or
  `unchecked` on the plan flags line; `/plan-close` words the final PR body's
  merge line from it. A repository that allows no merge commit gets a squash
  line (the stage history stays in the merged stage PRs) instead of an
  instruction it cannot follow; a failed lookup keeps the normal-merge wording
  and says the methods were not checked; a repository allowing only rebase
  merges makes bootstrap ask. Existing plans have no entry and read as
  `unchecked`, so they need no edit. Stage PRs and `merge: auto` are
  unchanged.

- **Stages now get their model and effort from a written tier rubric.** The
  old rule said to take the higher tier when two were arguable but never said
  what made them arguable. `/plan-stages` now moves a stage up one tier when
  it spans several modules, its cause or design is unknown, it changes a
  shared contract, a wrong result is costly to reverse, or its Artifacts name
  a risk path; the risk paths are defined once in the skill's new
  `references/risk-paths.md`, and each move is named on a `Tier raised:` line
  under the stage index. Nothing ever moves a stage down, and existing plans
  are unchanged.

- **A plan that changes existing code can record what already failed.**
  `/plan-stages` now asks, in its one batch of questions, whether the plan
  changes existing code. On yes, the first stage records the project's own
  checks before its first change: the commit, each check's pass, fail or skip,
  and the real output. Later stages compare against that record, so a failure
  that was already there is noted and does not count against them. New plans
  only; new projects and plans already in flight are unchanged.

- **A stage can carry an optional quick check beside its full check.** The stage
  template's `## Acceptance` may add a `Quick check:` line (fast, run after each
  step, never recorded) above the checks labeled `Full check:`, which stay the
  only evidence. A stage without a quick check is unchanged.

- **A plan that deletes its folder now gets a decision-carry stage.** When
  `/plan-stages` writes `plan-dir: delete`, it also scaffolds a stage just
  before the final review that maps each frozen decision to a drop, a doc entry
  or an ADR with a target path and writes them, so the decisions are not lost
  when closeout deletes the folder. Plans with `plan-dir: keep`, closeout and
  the review stage's triage are unchanged.

- **`/plan-run-local` now waits out the usage limit instead of failing a
  stage.** Before each stage the driver reads the share of the 5-hour limit
  used so far and holds the stage until the limit resets when the share is
  90% or more and no stage has been measured yet, or when the share plus the
  largest jump one stage caused so far this run would pass 95%. A stage that
  is cut off by the limit anyway now ends as its own outcome,
  `stage-limited`, instead of `stage-stopped` or `stage-dead`. The driver
  waits for the reset and runs the stage again, and its fresh session picks
  up where the cut-off one stopped. The share comes from the stage sessions'
  own output (`rate_limit_event` lines), and the desktop app's usage card
  seeds it for the first stage through new `--usage-percent` and
  `--usage-resets-at` flags on `driver run` and `driver next`. The run stops
  for you only when no reset time can be read, when the reset is more than
  `CLAUDE_STAGE_MAX_WAIT_HOURS` away (new, default 6, which covers a weekly
  limit), or when a stage hits the limit again straight after a reset; it
  then ends on `stage-limited` or the new `usage-held`. Where no reading
  exists, the final status line says once that the gate was skipped.
  Nothing estimates tokens or turns them into a share. `/plan-run-cloud` is
  unchanged.

### Changed

- **Every message that sends you to closeout now names a recommended model and
  effort for `/plan-close`.** Closeout was the one step with no launch hint:
  stages carry one in the stage index, but closeout has no row there, so after
  the final review you had to ask. The hint (model `sonnet`, effort `medium`)
  is defined once, in `commands/plan-close.md`; the session-start hook reads it
  from there for its all-done message, and `PLAN.md`'s finish step 6,
  `/stage-run`, `/plan-run-local` and `/plan-run-cloud` point at it. Closeout
  stays out of every stage index, and stages are weight-checked exactly as
  before. A new test pins that the hook's all-done output carries the hint.

## [0.18.0] - 2026-11-13

### Added

- **A stage's linked ticket now follows the stage.** When a stage file's
  `Issue:` line names a ticket and the ticket template sets `[work].status`,
  `/stage-run` moves the ticket to `on_start` when the stage starts fresh and
  to `on_pr` when the stage PR opens, each time with a short comment naming
  the stage and the plan (the second links the PR). It reuses `work-issue`'s
  adapter calls and read-back (Jira `transition` and `comment`, GitHub
  `set-fields` and `comment`), never moves a ticket to a done status, and
  reports a write that did not verify in one line without stopping the stage.
  Unattended runs make the declared writes and skip and report anything that
  would need a question. A stage with no `Issue:` line, or a template with no
  `[work].status`, behaves exactly as before. The rules live in a new
  `work_core.py stage-status` subcommand, and the Jira adapter's `transition`
  gains `--refuse-done`, which refuses a status in Jira's done category under
  any name.

### Changed

- **`/plan-close` writes `Refs <url>` for a Jira ticket, never `Closes`.**
  Only GitHub closes an issue from a pull request, so a `Closes` line for a
  Jira ticket promised a close that never happened. The closeout now says the
  Jira tickets are referenced, not closed, and lists moving them to done as
  the one thing left after the merge.

## [0.17.0] - 2026-11-11

### Changed

- **The gap review can now shorten a ticket, not only lengthen it.** All 19
  existing checks looked for something missing, so every review round could
  only add text. Two new nits, `earns-its-place` (a bullet that repeats
  another section or changes nothing for whoever does the work) and
  `how-in-criteria` (an acceptance criterion that is a step, not a result),
  are applied by the drafter without costing a question, and the preview
  lists each cut. They never touch the AI prompt, a guardrail, or anything
  the source states. The drafting rules now say: one place per fact, length
  follows the work with no word target, and the AI prompt repeats every
  guardrail and stops when it disagrees with the description, because
  `work-issue` follows nothing outside the prompt.
- **A plan review redo can now tell which stage notes changed.** The coverage
  record keeps counts, not content, so "differs from the first pass" had no
  test. The first pass now records the commit it read the ledger at, and a
  redo re-reads a stage only when `git diff` of the ledger against that commit
  touches its notes block.
- **A plan review redo after a fix now re-reads only what changed.** The review
  stage used to rerun from the top and re-read the whole ledger, so one
  finished plan's review cost about 19.2M input tokens over two sessions, twice
  the next most expensive stage. The first pass still reads everything; a redo
  reads the plan file, the first pass's loose-end list with outcomes, the notes
  of the fix stages added since, and any stage whose notes are missing from or
  differ from the first pass's coverage record.

### Added

- **The plan review's first pass now shows it read every stage's notes.** The
  review stage writes one coverage line per stage notes block (stage id, loose
  ends found or none) into its own ledger notes, and its "no loose end was
  dropped" check fails on any stage with notes but no line. Before, a skipped
  or skimmed stage was invisible until a forced second pass found what the
  first had missed.
- **A stage can no longer be recorded `done` without its actual-time line.**
  The usage report at closeout listed stages as "not measured" when a session
  skipped its `Actuals:` line, understating the plan's actual total. The
  finish protocol now runs the new `estimates.py check --stage <ID>` before
  flipping a row to `done`; it exits 1, naming the stage, when the ledger
  notes block has no `Actuals:` line. Where `effortlog.py usage` cannot run, an
  `Actuals waived: <reason>` line stands in. Applies to plans scaffolded from
  this version; the `uptime-page` and `feed-digest` example plans carry the new step
  (`feed-digest` also gains the `estimate` column and sample `Actuals:` lines).

## [0.16.0] - 2026-11-02

### Added

- **A stage now stops when its Acceptance passes, and records whether it
  stayed inside its declared files.** The proof of concept that quietly
  becomes the production build never adds a stage, so the scope referee
  never saw it. Now each stage reads the plan's Outcome and Out of scope
  before it starts, and more of the same work after its Acceptance checks
  pass is a new stage, through the referee. The finish protocol adds an
  `Artifacts check:` ledger line from the new `scripts/artifacts_check.py`
  (`match`, `undeclared` or `outside: <paths>`), and the final review judges
  each `outside` line. It never stops a stage, and `## Artifacts` needs no new
  format. Applies to plans scaffolded from this version; the drift diagram in
  [Why it is built this way](docs/why.md#what-stops-it-becoming-a-different-project)
  gains the row.

- **`/plan-run-local` runs every remaining stage as fresh sessions on your
  own machine.** The session you run it from starts a standard-library
  driver in the background and waits; the driver runs one stage at a time
  with `claude -p`, at the model and effort each stage books, and wakes the
  session only when a person is needed: a block, a dead or stopped stage,
  only gated stages left, or the plan done. Stages keep local tools, files
  and networks, it uses no cloud sessions, and it runs `gate: local` stages,
  which no runner could before. A `merge: auto` merge your permission rules
  ask about is offered to you in the orchestrator's session, and the run
  carries on. It checks the stage sessions' login first, stops a stage before
  any work when your organisation has turned auto mode off, and never writes
  the ledger. Diagram: `docs/diagrams/plan-run-local.svg`, in
  [How a staged rollout works](docs/staged-rollout.md#running-every-stage-on-this-machine);
  settings in [Reference](docs/reference.md#the-local-runner).
- **`/plan-run-cloud` reads an unmerged stage branch as a stop, not a dead
  run.** A cloud stage whose pull request was not merged leaves its ledger row
  unmoved on the plan branch; the orchestrator now compares the stage's remote
  branches with what they were at fire time, and when one was pushed during
  the run it shows the open pull request, asks whether to merge it, and on
  yes merges, re-fires the stage so it records `done`, and carries on. A
  session that pushed nothing is still reported dead. No cloud run has
  exercised this path yet. Same rule as the local runner; see
  [Running a plan in the cloud](docs/ON-THE-RUN.md#when-a-stage-is-gated-blocked-stopped-or-dead).
- **`/plan-stages` and the session-start nudge offer both runners**, so a new
  plan says how to run it all, not only its first stage.

### Changed

- **`/plan-run` is now `/plan-run-cloud`.** Same contract, a name that says
  where it runs. "Run the plan" now means the local runner; say "run the plan
  in the cloud" for this one.
- **`/stage-run` takes `--runner local`** after `--unattended`. The one
  change: a `gate: local` stage starts, since the driver runs on this machine.
- **`/plan-stages` holds a vague or thin idea to a discovery plan unless you
  say why.** An idea too vague to state its Done checks, or whose checks name
  nothing a script could assert or a person could see, or whose Outcome has
  no edge ("exhaustive", "everything", "etc." with no list of what is in),
  gets a discovery plan as the recommended answer, and its Out of scope now reads
  `Building <subject> — that is the next plan.`, so the scope referee has a
  written boundary to stop a "now build it" stage against. Asking for the
  build plan anyway is never refused; it takes one sentence of why, recorded
  as a frozen decision with the drift risk and shown in the brief. Clear
  requirements see no change, and plans already scaffolded are untouched.
  Diagram: `docs/diagrams/drift-guards.svg`, in
  [Why](docs/why.md#what-stops-it-becoming-a-different-project).
- **Every plan-review finding now names a concrete consequence, or it is
  dropped.** A finding used to need only a plan location and a proposed
  edit, so a lens could still raise box-ticking points that change nothing
  real. The finding shape gains a `**Consequence:**` line — what breaks,
  leaks, costs or is wasted if the plan ships as written — and the digest
  drops and counts findings without one. A Security finding must also name a
  plausible actor and the path they take; checklist hygiene with no one to
  exploit its absence is dropped. A lens that finds the plan genuinely broken
  can open with a one-line `**Unsound:**` verdict, which heads the digest and
  always goes to the user. A quiet review stays a valid result for a sound
  plan. Lens triggers, count and models are unchanged.

### Fixed

- **The hooks failed with `Permission denied` on Linux and WSL2**, because the
  wrapper that launches them was stored in git without the executable bit, so
  the session-start nudge and both command guards never ran there. The wrapper
  is now executable, and `validate_plugin.py` fails if any hook script loses
  the bit again.
- **The session-start nudge named `plan-run <N>` for each runnable stage**, a
  leftover from when that was the single-stage command; it would have fired
  the whole plan in the cloud. It now names `stage-run <N>`.

## [0.15.0] - 2026-10-27

### Added

- **Hand-drawn diagrams of how the plugin works, for the docs and for
  presenting.** `docs/diagrams/how-it-works.svg` shows the four phases
  (brainstorm, plan, build, close) in three lanes — what you say, what the
  plugin does, and what lands in your repo — with the rework loop that turns a
  finding into a new stage, a new plan, or a ticket, and a bracket strip
  mapping the phases onto the classic software lifecycle. It opens the README
  and [How a staged rollout works](docs/staged-rollout.md).
  `docs/diagrams/gates.svg` shows what the orchestrator fires unattended and
  what it skips for you, in
  [Running a plan in the cloud](docs/ON-THE-RUN.md). Each ships as SVG with a
  2300px PNG export for slides, and `CONTRIBUTING.md` now requires a change
  that alters what a diagram shows to update it in the same pull request —
  Mermaid blocks included.
- **"What stops it becoming a different project", in [Why](docs/why.md).** The
  five moments a plan is checked against the project it was supposed to be —
  discovery plan, requirements before decisions, plan review, the scope
  referee and the final review stage — collected in one place for the first
  time, with `docs/diagrams/drift-guards.svg`. The mechanisms already existed;
  only the answer to "what stops this drifting" was scattered.

- **How to re-plan, and what a later change reads once the plan is gone.**
  Two questions the docs never answered: [the FAQ](docs/faq.md) gains *The
  design changed. How do I re-plan?* — the rewrite happens in its own session
  on the plan branch, never inside a stage — and
  [How a staged rollout works](docs/staged-rollout.md) gains *After it
  closes*, naming the four things a maintainer reads months later (the code
  and its docs, `DECISIONS.md`, one commit per stage on `main`, and the final
  PR body) and how a later change routes to a ticket or a new plan. The two
  pages that were listed only in the README — brainstorming and single
  session or many — are now in every page's navigation bar.

- **The PoC case, in "Is it for me?".** The README table told anyone with a
  proof of concept or a spike "neither, for now", while
  [Why](docs/why.md) documented the **discovery plan** as the path for
  exactly that. It now has a row of its own, saying what the plan delivers —
  the decision, not the prototype, with the build as the next plan — and
  [How a staged rollout works](docs/staged-rollout.md) says plainly that a
  prototype built on the way is evidence for the decision, not the start of
  the build. The row that read "exploring" now says what it meant: no
  settleable design at all. The diagram's opening lines changed with it,
  from "I need…" and "I have this issue…" to "I want to build…" and "We're
  moving X to Y." — an issue small enough to work is a ticket, and the
  picture no longer offers it a plan.

- **Two questions the FAQ never answered: testing, and work too big for one
  plan.** *Will it test what it builds?* says what `done` actually requires —
  the acceptance check ran and its output is in the ledger — and what stays
  the author's job. *My project is too big for one plan* points at the
  programme, which `plan-stages` already proposes but which the FAQ mentioned
  only in passing, and sets out the ladder: a ticket, a plan, a programme.
  [Why](docs/why.md) also names a fifth failure mode in its problem list, the
  one people recognize fastest — without a structure, you are the loop
  between every round, running and checking the work by hand and remembering
  what you already verified.

- **Time estimates per stage and for the plan, and a usage report at the
  end.** The stage index gains an `estimate` column (a range in hours) and a
  `Plan estimate:` line with the total both summed and elapsed, computed by
  the new `scripts/estimates.py`. `/stage-run` shows the estimate and what is
  left before it starts; every session adds an `Actuals:` line, its time and
  tokens read from its own transcript by the new `effortlog.py usage`, to the
  stage's ledger notes. `/plan-close` puts estimates against actuals in the
  final PR. Effort-log rows now carry the estimate, the time and the tokens,
  and `/plan-stages` scales its estimates from them once there are three.
  Plans scaffolded before this keep working and report "no estimate".

- **Requirements, a brief and a plan review before stage 1, and kept
  decisions after `.plan/` is gone.** `plan-stages` now captures and plays back
  your requirements before deciding how, sorts decisions into Decided, Needs
  you and Default for now and asks the open ones once, generates a one-page
  `.plan/BRIEF.md` from `PLAN.md` (also published as an artifact where that
  tool exists), and runs a plan review with up to four lenses before the
  scaffold is committed. The review stage proposes drop, a `DECISIONS.md`
  entry or an ADR for every frozen decision, updates the README and runs a
  cold-reader check; `plan-close` lists the kept decisions in the final PR.
  Stages check the brief's stamp and show the decisions in force for the paths
  they touch. Work that fits one issue is unchanged. `DECISIONS.md` follows a
  new portable format (#226).
- **Plans for work with several milestones, and a `live` gate.** `plan-stages`
  proposes a programme of plans when the requirements hold two or more
  outcomes that can each merge into `main` alone, and refuses to accept a wait
  measured in days as a stage: it becomes a dated follow-up. A stage that
  changes a running system is marked `gate: live`; no driver fires it, only one
  runs at a time, and an unknown gate value is refused and named (#227).
- **Plain stage numbers that follow running order.** New plans number stages in
  the order they run, and a suffixed ID such as `S12b` is no longer created.
  `scripts/renumber_stages.py` renumbers only the stages that have not started,
  and keeps `SF` last (#227).
- **Two plan-review checks.** The Operator lens flags a guard or alert that
  would wait on the plan branch until the final merge; the Simplicity lens and
  the `stage-N.md` acceptance section ask a pass threshold to say why that
  number and whether the check can detect the difference (#227).
- **A scope referee when a stage is added, and lessons at close.** Adding a
  stage mid-plan first goes to a fresh subagent that checks it against the
  plan's Outcome: it goes in silently, goes in with a one-line suggestion to
  re-plan, or — when the plan is becoming a different plan — stops and offers
  to carry on, re-plan, or close this plan and start a new one. Nothing else
  triggers it, and unattended sessions never add a stage. `plan-close` prints
  three to six blunt, evidence-backed lessons for you and for the plugin —
  estimates against actuals included — and copies them into the final PR;
  the next `plan-stages` reads them back. A vague idea is scaffolded as a
  discovery plan (#229).
- **A measured stage size.** The stage-size guidance in the skill rests on 46
  past stage sessions: a stage is too big when a run needs more than 4
  interventions or more than 1 hour of active time (#227).

### Changed

- **The final review stays last.** `SF` offers three outcomes — an issue (a
  dated follow-up for a long wait), a later plan, or accepted, won't fix — and
  never adds a stage, except a capped, user-approved `Fix:` stage (at most 3 per
  plan). Unattended, it stops and asks instead. The decision triage and README
  update run only on a clean pass, and `plan-close` lists what an unattended
  review recorded in the final PR (#227).

- **The interactive column of the decision table now matches the `merge` flag.**
  An attended `stage-run` under `merge: auto` squash-merges its stage PR; under
  `manual` it offers the merge. The table said "offered" for both (#209).

### Fixed

- **Merging a plan closes its issue.** `plan-close` now writes a `Closes`
  line into the final PR body for each issue the stages link to, so merging
  the PR closes it. An issue the review stage found only partly delivered
  gets `Refs` instead, and so does every issue while a programme still lists
  another plan. Before, the body only named the issue, and it stayed open
  after the merge.
- **The body guard's suggested command now runs as written.** When the
  `gh-body-guard` hook denies a `--body-file` or `--body @path` call, it names
  the GitHub adapter by its real path. Before, it said
  `${CLAUDE_PLUGIN_ROOT}/tickets/scripts/github_adapter.py`, and that variable
  is empty in the Bash tool, so the suggestion could not be run.
- **`work-issue`'s failure table matches its tier check.** A ticket whose tier
  differs from the session stops on the `weight-check` line; the table no
  longer promises a `Continue?` question the skill does not ask.

## [0.14.2] - 2026-10-23

### Added

- **A ticket-template example.** `examples/tickets/` holds a GitHub team
  template, the draft `create-issue` produces against it and the rendered
  body, with commands to validate and render them. It is the third working
  example.
- **Two new docs pages.** "Pairing with superpowers brainstorming" says what
  to do with the spec that skill writes and where to stop before
  `writing-plans`; "Single session or many" compares running a build in one
  session with running it as stages. Both are linked from the README and from
  "How it compares" in the Why page.

### Changed

- **The README discloses the hooks the plugin installs.** A new "What this
  plugin installs" section covers the session-start hook, `gh-body-guard` and
  `tracker-write-guard`, and says the plugin collects and sends no data. The
  plugin description, in `plugin.json` and the marketplace listing, now names
  the session-start hook and the command guards.
- **`create-issue` asks less.** The draft keeps the template's default issue
  type unless the user names one, and adds no acceptance criterion or
  safeguard the ask did not contain. Questions the ask or the session already
  answer are settled in the draft instead of asked; every question carries a
  proposed default, a partial reply takes the defaults for the rest, and no
  question is asked twice. Adapter ops run as separate Bash calls, so one
  permission denial no longer stops a chained detect, build and duplicate
  search.

### Fixed

- **The tracker write guard no longer blocks creates on Windows.** It decoded
  the hook event with the console code page, so a ticket body with an emoji
  crashed the token check and the create was denied. It now reads stdin as
  UTF-8.
- **Jira `set-fields` works.** It built its edit draft without a tracker and
  with `confirmations` outside `draft_notes`, so every call failed its own
  validation and nothing was sent.

## [0.14.1] - 2026-10-19

### Added

- **Opt-in gap-review tally for `create-issue`.** With `CLAUDE_EFFORT_LOG`
  set, each run appends one line at the approval gate through the new
  `effortlog.py tally`: project, ticket key (or "not posted"), whether the
  review ran or was skipped, blockers, gaps, questions asked, nits applied,
  gaps dropped, the gate outcome and whether the posted text changed. It
  shares the log and switch `work-issue` and `stage-run` already use, writes
  nothing while the variable is unset, and never stops the run when it fails.

### Fixed

- **`effortlog.py` no longer fails to load.** 0.14.0 shipped the script with
  two unterminated string literals, so every `effortlog.py` call (`check` and
  `log`, from `work-issue` and `stage-run`) died with a `SyntaxError`. A test
  now imports the script on every CI run.

## [0.14.0] - 2026-10-19

### Added

- **`work-issue` treats machine-written evidence as untrusted data.** Anything
  between the untrusted-evidence begin and end marker lines in a ticket is
  read as data only: the GitHub adapter parses sections outside those blocks
  and flags bot-written posts, so a planted "AI prompt" or summary heading is
  never picked up, and `work assess` lists every such post under `untrusted`.

### Fixed

- **`create-issue` no longer leaves Size and Effort blank after a delegated
  draft.** A drafter subagent now records what it read in
  `draft_notes.read`, and that counts as the investigation for every
  `set_only_if = "investigated"` gate, in both adapters and in `estimate
  --draft`.
- **Effort, or any template field, can now be proposed like Size.** A
  `[fields.<key>]` entry takes `set_only_if` and `guidance`; step 5 proposes a
  value for each such field on every run, and the preview shows whether it
  will be set or only proposed.
- **A blank board field is named, not hidden.** The GitHub `build` lists
  mapped board fields with no value under `unset`, and `set-fields` names
  every field it left blank even when the read-back is `VERIFIED`.

## [0.13.0] - 2026-10-14

**Codename:** What's up Doc?

### Added

- **Stage-to-issue linking.** A stage file may carry an optional `Issue:` line
  (`#123`, `owner/repo#123` or an issue URL) under its title. `/stage-run`
  prints the linked issue when it picks the stage up, and `/plan-close` lists
  every stage's linked issue in the closeout. Plans without the field run
  unchanged, and nothing posts to the issue or changes its status.
- **Opt-in write guard for tracker creates.** With `guard_tracker_creates =
  true` in `plan-staged-rollout.toml`, both adapters refuse to `build` a create
  unless the draft's work folder holds the resolved `template.json`, the gap
  review's `review-filtered.json` (or a recorded `review-skipped.json`) and
  `estimate.json`, and a new `tracker-write-guard` `PreToolUse` hook denies any
  `createJiraIssue` call whose arguments the Jira adapter did not issue, any
  `executeWrite` create, and `gh issue create` or a `gh api` POST to an issues
  endpoint from the Bash tool. Off by default; edits, comments and links are
  not guarded.
- **`ticket_core.py prepare`** runs the mechanical steps of a create-issue
  run in one call (resolve the template, check the draft, write the review
  prompt), and **`review-skip`** records why no gap review ran.
  `review-filter` now also writes `review-filtered.json`.
- **`work-issue` works Jira tickets end to end.** The Jira `fetch` reads the
  ticket's comments into `thread`, so the thread is read on Jira as on GitHub. A
  new `transition` operation moves a ticket to the template's `[work].status`
  names and reads the status back, so the claim and review statuses now land on
  Jira. `comment` reads the posted comment back before it reports `VERIFIED`.
  `--after` now works on Jira: a new `wait` operation checks the blocker once
  per call, and the session paces the checks with `CronCreate`, every 10
  minutes for up to 24 hours. A blocker counts as done by its status category,
  whatever its workflow calls the status. GitHub behaviour is unchanged.
- `docs/ticket-templates.md`: a short guide to writing a team ticket template,
  selecting it with `ticket_template` and validating it, linked from the README.
- `docs/faq.md`: short answers to common questions (is my plan saved, resume,
  skip, add, undo, abandon, parallel stages, cloud runs, tickets, install).

### Changed

- **The Jira adapter supports only the Atlassian MCP v2 tool set.** The v1 call
  shapes (`issueTypeName`, `addCommentToJiraIssue`, `createIssueLink`) were never
  run live, and Atlassian now serves v2 tools on its `/v1/mcp` endpoints as well.
  The v1 table and its code paths are gone. `detect` returns `unsupported` (exit
  4) for a server that offers only the v1 tools, naming the v2 endpoint to
  reconnect to.
- **The README is a landing page now.** It says what the plugin is, who it is
  for, what it costs, how to install it and how to try it, with one diagram
  and a page index. The method moved into task pages under `docs/`:
  `install.md`, `staged-rollout.md`, `reference.md`, `tickets.md` and `why.md`,
  plus the existing `ON-THE-RUN.md` (retitled "Running a plan in the cloud").
  Each page opens with a short summary and shares one nav line; Mermaid
  diagrams show the plan lifecycle, a stage session, the review outcomes, the
  branch model, parallel waves, the cloud run and the ticket flows.
- **Docs corrected against the commands and protocol.** Skipping a stage goes
  through its own stage PR; a stopped or crashed stage makes preflight ask
  whether to resume or discard; `plan-run` needs `merge: auto`, skips gated
  stages and ends by pointing at `plan-close`; `plan-close` asks before
  deleting `.plan/`; undoing a merged stage is a redo; `.plan/BLOCKED.md`
  sections are cleared by hand; the model-and-effort check reads both.
- The plugin and marketplace descriptions mention the ticket skills.
- The task pages cover the stage `Issue:` line, the opt-in
  `tracker-write-guard`, the v2-only Jira adapter and `--after` on Jira.
- `scripts/validate_plugin.py` checks relative links in `docs/*.md` as well as
  in README files.

### Fixed

- **The create-issue preview no longer promises an issue type GitHub will not apply.**
  The preview now runs `build` first and shows the type only when the owner supports
  it, otherwise the note that it will not be applied. The adapter test pins that note.

- **Both ticket adapters return the AI prompt under the same keys, and the estimate
  ceiling applies to every tracker.** GitHub's `fetch` returned the prompt text as
  `ai_prompt` while Jira's returned only the section title as `ai_prompt_section`,
  and `work_core.py` bridged the two. Both now return `has_ai_prompt`, `ai_prompt`
  and `ai_prompt_section`, built by one helper in `ticket_core.py`, and `assess` reads
  them directly (documented in `adapter-contract.md`). The `ceiling` check moved from
  the Jira adapter into `check_draft`, so a GitHub draft above it now fails `check`
  too. A ticket fetched without `--template` no longer has `assess` look up a custom
  AI prompt title.
- **The Jira duplicate search no longer needs every title word to match.** The
  `duplicates` operation required all words, so a reworded title found nothing and
  one recorded case missed its source ticket. It now ORs the title words longer than
  three letters that are not common stop words and ranks hits by words matched. A
  draft can record `draft_notes.source_key`, and the search then also looks for that
  key in the Jira key and text fields. The workaround wording in the `create-issue`
  skill is gone. Jira only; the GitHub adapter is unchanged.
- **`gh-body-guard` judges the commands the shell will run, not words in the
  string.** It matched `gh issue|pr` and `-F` anywhere, so `git commit -F -`
  with a message that named a gh command was denied. A new parser,
  `tickets/scripts/shell_cmd.py`, shared with `tracker-write-guard`, folds line
  continuations, splits on `;`, `&&`, `||`, `|`, newlines and `$(` only outside
  quotes, drops heredoc bodies and strips `VAR=x` and `command` prefixes, so
  the corrupting shapes are still caught across continuations, behind
  `GH_REPO=` and with a `|` in a quoted title.
- **`gh-body-guard` no longer answers "allow".** It returned "allow" for
  every Bash call, which skips the user's own permission rules for that call.
  It now denies or stays silent, needs no `jq`, and adds less time to an
  ordinary Bash call.
- **create-issue can no longer be shortcut silently.** A session that judged
  the pipeline too heavy for one ticket wrote the body by hand from a team
  reference document, skipped the template, check, gap review and estimate,
  and posted with a direct MCP call, without saying so. "Rules that never
  bend" now make the pipeline mandatory once invoked, require any skipped step
  to be named in the preview and the report, forbid hand-made tracker creates,
  and rank a separate filing guide below the resolved template.
- **Preflight now stops when the plan branch is ahead of its upstream.** Protocol
  step 0.2 synced with `git merge --ff-only`, which prints `Already up to date.`
  and passes when the local plan branch holds unpushed commits, so those commits
  flowed into stage worktrees and the remote squash merge. Step 0.2 now also
  checks `git rev-list --count origin/plan-<slug>..plan-<slug>` and, when it is
  non-zero, stops and reports the count without pushing or resetting. The inaccurate
  "(both refuse non-fast-forward updates)" note is gone.

## [0.12.0] - 2026-10-13

### Added

- **`work-issue` records each act-mode run in the run log.** After a merge, a
  pull request left open or an abandoned ticket it appends one line through
  `effortlog.py log` (ticket, estimated tier, outcome, one-line note), the same
  record `stage-run` writes, so the tiers on tickets can be checked against how
  runs went. Still opt-in: nothing is written unless `CLAUDE_EFFORT_LOG` is set.

### Changed

- **`work-issue` triggers on plain requests again.** The skill no longer sets
  `disable-model-invocation`, so "work issue 12" starts it without the full
  `/plan-staged-rollout:work-issue` name. Its description still limits triggering
  to an explicit request that names a ticket.

## [0.11.0] - 2026-10-13

### Added

- **`create-issue` and `work-issue`: tickets for GitHub and Jira.**
  `create-issue` drafts one ticket from a template, has a Sonnet-tier reviewer
  challenge its gaps, proposes size and priority, posts after approval, and
  reads the ticket back to diff every field. `work-issue` works a named
  ticket: with an AI prompt it branches, implements and opens a pull request,
  merging only after an explicit yes; without one it is guide-only. Team
  conventions plug in as a TOML template selected by `ticket_template` in
  `plan-staged-rollout.toml`. A new `gh-body-guard` `PreToolUse` hook denies
  the `gh` body shapes that corrupt non-ASCII text, and CI now runs the
  ticket scripts' unit tests.

### Fixed

- **Stage chips now work in desktop sessions that have `start_session` but not
  `spawn_task`.** The chip step was gated on `spawn_task` alone, so such
  sessions skipped it and offered only the printed command. `stage-run` now
  falls back to `start_session` (an `own_initiative` card, no app worktree,
  model/effort only when at or below the current session's) and says so when
  neither tool exists, instead of skipping silently.

### Changed

- **A stage must change something or feed a stage that does.** A stage whose
  only output is a finding, a verification or documentation is allowed only
  when a later stage lists it in `depends` and names what it consumes;
  otherwise it is folded into the stage that acts on it or dropped. The
  `stage-N.md` template's Goal now asks for that consumer. Stages that only
  wrote down what they found, with nothing downstream using it, spent a
  session and changed nothing.

## [0.10.1] - 2026-09-30

### Fixed

- **`CHANGELOG.md` is valid UTF-8 again, and CI now checks tracked text files
  for it.** A stray Windows-1252 byte in the previous entry made
  `release-prepare` crash reading the changelog. `validate_plugin.py` now fails
  the PR when any tracked text file is not UTF-8.
- **The SessionStart hook understands stage ids with a letter suffix
  (`S12b`) and no longer claims nothing is runnable when it can't read a
  dependency.** A stage inserted between two others, such as `S12b`, was
  dropped from the ledger and index and made every stage depending on it look
  blocked, so the hook told each session "no stage is currently runnable… Do
  not run any stage" on a plan that had a runnable stage. Suffixed ids now
  parse and `describe_stage` emits the right `plan-run 12b` command; a
  dependency the hook still cannot read (unknown id format, or an id with no
  ledger row) now makes it stay silent, as its fail-silent policy says, rather
  than assert the plan is stuck. `RUNNER.md` and `/stage-run` now state the id
  format with the suffix.

- **`/plan-stages` copies the templates itself before dispatching the
  scaffold subagent.** The subagent used to get the plugin's templates path
  and copy them in its own shell command; one that also ran `sed -i` on the
  copies raised a permission prompt that read as an edit to the plugin's
  templates, because the cache sits under the Claude config directory. The
  parent now runs a plain copy into `<repo>/.plan/`, and the subagent gets
  only that folder and edits it with the Edit and Write tools.

- **Every cloud-bound stage one-liner now checks out the plan branch first.**
  The desktop-app chip's prompt, `/plan-stages`' description of the runner
  instruction and the one-liner scaffolded into each plan's `.plan/README.md`
  now carry `git fetch origin <branch> && git checkout -B <branch>
  origin/<branch>` ahead of "follow `.plan/RUNNER.md`", matching the
  `/plan-run` fix in #170. A cloud session starts on the default branch,
  where `RUNNER.md` does not exist, so a session told only "per
  `.plan/RUNNER.md`" could find no plan and stop having done nothing.
  `RUNNER.md` §1 now says a leading checkout is expected. (#171)
- **The on-the-run proof-of-concept closeout no longer opens the final pull
  request.** `examples/on-the-run/poc/.plan/stage-f-closeout.md` told stage SF
  to open the plan → `main` pull request, contradicting `RUNNER.md` §7, which
  keeps that step permanently human. SF now stops after squash-merging its own
  stage PR into the plan branch, and the fixture's README says the maintainer
  proposes the final PR with `/plan-close`. (#172)

## [0.10.0] - 2026-09-27

**Codename:** too large

### Added

- **A finished stage offers the next runnable stages as desktop-app chips.**
  In the Claude desktop app, `/stage-run`'s end announcement now also calls
  `spawn_task` once per runnable stage, so the next stage starts with one
  click (**Start locally** recommended; Send to cloud may use additional
  credits) instead of a pasted command. The chip's prompt is the
  `.plan/RUNNER.md` one-liner when the plan has one, so it works in every
  launch mode, cloud included. The printed command is unchanged and still
  the only handoff on a phone (Remote Control) or in a terminal, where no chip
  appears. Launch-mode matrix and results: #165.
- **Switch and go.** An attended weight-check stop now ends with one line
  naming the model and effort to switch to in the session's model menu, and
  a **go** (or **.**) as the next message re-checks and starts the stage in
  place. It never overrides a mismatch that is still there.

### Changed

- **`/plan-run`'s fired prompt now spells out the plan-branch checkout.**
  A cloud clone starts on the default branch, where `.plan/RUNNER.md` does
  not exist, so "per `.plan/RUNNER.md`" alone could leave a stage unable to
  find its own instructions. The remote-driver contract also records that
  `RemoteTrigger create` requires an `environment_id` and that a finished run
  shows `worker_status: idle` while `status` stays `active`. `ON-THE-RUN.md`
  now reports the first live end-to-end `/plan-run` result instead of "not
  yet proven" (#168).

- **A stage refuses to start in a session that has already run another
  stage** (or, for `/stage-run`, bootstrapped the plan) — the desktop chip's
  **Fix in this session** mode drops the prompt into the finishing stage's
  session. In `/stage-run` and the `RUNNER.md` template; earlier conversation
  that ran no stage is unaffected.
- **`RUNNER.md` refuses a `gate: local` stage in every cloud session**
  (`CLAUDE_CODE_REMOTE=true`), attended or not. It used to refuse only when
  unattended, and a chip-started cloud session has someone watching.

- **The weight check now treats an effort that differs from the stage's
  `effort` flag — higher or lower — as a mismatch.** Reading `CLAUDE_EFFORT` (0.9.0) only
  stated the value; the continue/abort offer still fired on a lighter *model*
  alone. A readable effort that differs from the flag now gets the same
  handling as a lighter model — interactively a hard stop, per the next
  entry, and `blocked` + runbook unattended — in
  `/stage-run`, the `PLAN.md` template, the worked example and the skill's
  unattended table. An effort that **cannot be read** is stated but is not a
  mismatch, so it never stops or blocks — a fired cloud session can report it
  empty, and blocking on that would stop every unattended run. A heavier
  model on its own is still not a mismatch.
- **A model or effort mismatch now stops a stage outright, attended or not.**
  The weight check used to offer continue/abort to a person at the keyboard;
  it now stops before any work, names the model and effort to relaunch with,
  and writes nothing, so the row stays `todo`. There is no continue option.
  Unattended runs already stopped with `blocked` + runbook and still do. An
  effort that cannot be read is still not a mismatch, and a heavier model
  alone still is not one either. An unrecognised model tier is still asked
  about interactively. Changed in `/stage-run`, the `PLAN.md` template, the
  worked example, the skill's unattended table and the README.
- **`/plan-run`'s opening notice says what running on the cloud means.**
  Before the yes/no it now states that a cloud stage has no access to local
  files, LAN hosts, local services, local tools or uncommitted secrets, and
  that each fired stage is a separate cloud session that may use additional
  credits, linking the Claude Code on the web documentation.

### Fixed

- **The SessionStart hook no longer stalls Windows sessions on large plans.**
  Its `.plan/` parser started a new process for nearly every table cell, and
  Git Bash on Windows pays tens of milliseconds per process, so the hook's run
  time grew with the plan: about 16 seconds for 34 stages on a fast machine.
  In stream-json mode (the VS Code extension,
  `claude --print --output-format stream-json`) session startup waits for the
  hook, so on a slower machine a large plan ran past the 60-second
  initialization limit and every session failed. The parser now does its
  per-row work without starting processes: 34 stages take about 0.4 seconds,
  99 about 0.6, with byte-identical output. The hook also declares
  `shell: "bash"`, matching superpowers, and a 30-second `timeout`, so a hook
  that stalls for any other reason is cut off instead of blocking startup.
  Thanks [Nachitous](https://github.com/nachitous) for going to great lengths
  to find the limit and lending a hand.
- **`docs/ON-THE-RUN.md` no longer lists effort booking as pending work.** Its
  known-limits entry pointed at #125, closed in 0.8.0. Effort is still not
  booked through `RemoteTrigger`; the entry now says so plainly and explains
  that the fired stage reads `CLAUDE_EFFORT` and blocks on a readable
  mismatch.
- **The README no longer says a `/plan-run` build keeps going after you close
  the laptop.** The orchestrator is a local session, so the machine running it
  has to stay on; a stage already fired finishes, but nothing fires the next.
  `docs/ON-THE-RUN.md` already said so.

## [0.9.0] - 2026-09-21

### Fixed

- **Reasoning effort is readable, and the weight check now verifies it instead
  of reminding.** Seven places across the skill, both plan commands, the
  `PLAN.md` template, the worked example and the README stated that "effort is
  not introspectable, so never claim to verify it" — a session can in fact read
  `CLAUDE_EFFORT` from its environment. The weight check now states the effort
  actually set, and says it could not be read when the variable is absent
  rather than assuming it matched the flag. What has **not** changed: a session
  still cannot *switch* its own effort or model mid-run, so a mismatch is
  reported, never corrected — that half of the constraint was always real and
  is what made the claim plausible for so long.

### Added

- **`/stage-run` gets a runaway-spend breaker and an opt-in per-stage
  record.** A stage that stops making progress keeps spending, and an
  unattended run has nobody to notice. A new
  `skills/staged-rollout/scripts/effortlog.py` reads the session's own
  transcript — located from `CLAUDE_CODE_SESSION_ID`, so it behaves the same
  headless as attended — and compares the context total against a deliberately
  generous budget. Over budget, an unattended stage stops with a handoff note
  recommending a heavier `model`; an attended one warns once and continues.
  The harness states which case applies via `CLAUDE_CODE_SESSION_ATTENDED`, so
  the command no longer has to infer it. This is a runaway detector with
  headroom, **not** a judgement that a stage was sized wrong, and a healthy
  stage should never reach it.

  The same script appends one NDJSON row per stage, on every outcome rather
  than only the bad ones. **Writing is opt-in on `CLAUDE_EFFORT_LOG` and does
  nothing when unset** — a plugin distributed to other people must not start
  writing files into their home directory because it was installed. The record
  lives outside the repository deliberately: `.plan/` is deleted at closeout
  under the default `plan-dir: delete`, so the ledger cannot hold anything
  meant to be read later. Nothing in this plugin consumes the log.

### Changed

- **A stage's `model`/`effort` is now sized to finish the stage, not
  minimised.** The guidance was "default to the cheaper capable model" with
  "most staged work is `low`/`med` effort" stated alongside it — a
  prescriptive prior rather than an estimate, which a stage inherits at
  planning time when nobody yet has the evidence to argue it up. The test is
  now whether the tier carries the stage to its exit criteria without the
  session having to escalate, with a genuine tie resolved upward: a stalled
  stage gets re-run in a fresh session, so it costs more than the tier it
  saved and the plan never records that it happened. `mode`, `exec` and
  `gate` keep their deliberately cheap defaults — only `model`/`effort` are
  exempted from the "escalate only where warranted" framing.
  `commands/plan-stages.md`, `README.md` and the `PLAN.md` template follow.

## [0.8.0] - 2026-09-15

**Codename:** Head on the cloud

### Added

- **The remote-driver contract defines a concrete poll cadence and a
  dead-run definition** (#122). Watching a fired stage was "wait, then
  re-read," with no number attached — now it's poll `list_runs` and
  `.plan/LEDGER.md` together every 3–5 minutes, and once `list_runs` shows
  the session has ended, a fixed 10-minute grace period before an unmoved
  ledger row counts as the stage having died rather than merely being slow to
  push. `get_run_log` is read at that point purely as diagnostic evidence for
  the person; the orchestrator still never writes to the repository, and
  still reports rather than records — the same pattern `needs-local` already
  uses. See `skills/staged-rollout/references/remote-driver.md`, "When a
  fired run doesn't settle."

- **`/plan-stages` scaffolds the stage-runner contract into the plan:
  `.plan/RUNNER.md`** (#123). Every new plan now carries, inside `.plan/`, the
  complete contract for running one stage cold — checkout-first, the
  `gate: human`/`gate: local` refusals, the early stage-branch push, the
  ledger-as-only-completion-signal rule, and the GitHub-MCP substitutions a
  cloud run needs — so any session, cloud included, runs a stage from the
  one-line instruction "run stage \<N> of plan branch \<branch> per
  `.plan/RUNNER.md`", with nothing pasted first. The template lives at
  `skills/staged-rollout/references/templates/RUNNER.md`; the scaffolded copy
  is a deliberate generation-time copy with a plugin-version marker in its
  header, refreshed by regeneration — never silently diverged. Plans
  scaffolded before this change get the file backfilled from the template
  before their first remote fire (documented in
  `references/remote-driver.md`).

- **[`docs/ON-THE-RUN.md`](docs/ON-THE-RUN.md), a plain-language quickstart for driving a
  plan from a phone.** Answers what it does (`/plan-run` in one local session
  fires each stage as a cloud session via `RemoteTrigger` and watches it —
  the local computer stays on, but nobody opens a session per stage by hand),
  the prerequisites (plugin installed locally, a pushed plan branch carrying
  `.plan/RUNNER.md`, cloud access on the account, GitHub connected to
  claude.ai/code), the run step by step, what a cloud stage cannot reach (no
  LAN, no local files, no local services — that's what `gate: local` is for),
  and what to do when a stage is reported dead or blocked. It closes with the
  known limits (effort booking unresolved, spent routines not
  auto-deleted, no remote branch deletion, no cross-call path persistence,
  and the multi-stage loop not yet proven end to end) and a short note on the
  two rejected designs. Linked from the README's remote-driving section and
  its layout tree.

- **The end-to-end proof-of-concept plan and its verification script** (#110).
  `examples/on-the-run/poc/` holds what a full "on the run" lifecycle run
  consumes: a four-stage plan for a throwaway repository — two automatic
  stages that make real edits and open real pull requests, one `gate: human`
  stage the orchestrator must refuse to fire unattended, and a closeout whose
  plan-to-main merge stays the maintainer's by hand — plus `verify_run.py`,
  which turns "did it work" into a command result. The script asserts that
  each stage branch's work reached the plan branch — the branch itself may be
  gone, since a merged stage branch is deleted — that every
  stage's pull request is closed as merged against the plan branch, that the
  ledger has every row settled, that each stage's claimed edits are actually
  present, and that nothing reached the default branch. Squash merges make
  ancestry-based merge checks meaningless, so merged-ness is established from
  the pull request's state plus the presence of the branch's changed paths.
  Stdlib only and no network call of its own: pull-request state is captured
  into `.plan/pr-states.json` by the closeout stage through the GitHub MCP
  server, since a routine run has no `gh`. The run has since happened and
  passed: four stages on a disposable repository, phone-driven with the
  computer off, `verify_run.py` exiting 0. Its one gap is that the final merge
  landed as a squash, so stages landing as distinct commits on `main` remains
  unproven by a live run.

- **The orchestrator session prompt, as a committed contract** (#109).
  `examples/on-the-run/orchestrator-prompt.md` holds the operating
  instructions for the interactive session that drives a whole plan from a
  phone — the half a fired run cannot do for itself, since nothing inside a
  routine run can fire another routine. It reads the plan branch fresh every
  round, computes the runnable set with `.plan/PLAN.md`'s own derived rule,
  fires one stage-runner routine, waits for the plan branch to say what
  happened, and repeats. It judges a stage strictly from the pushed
  `.plan/LEDGER.md` and `.plan/BLOCKED.md`, never from a fired run's log — the
  phone-side tooling cannot read one back at all — holds no state between
  rounds, never fires a `gate: human` stage, never retries or guesses at a
  fix, treats the tool-permission prompt raised by firing as the per-stage
  notification, and stops before closeout and the plan-to-main merge. It
  deliberately carries no retry counter, no concurrency, no repository writes,
  no merge behaviour and no notification channel of its own. The file also
  records what the operator must have ready before starting (a pushed plan
  branch, `merge: auto`, a routine per model the plan uses) and carries a
  self-check table mapping each binding constraint to the section that names
  it. Proven end to end by #110's run.

- **The stage-runner routine prompt, as a committed contract** (#108).
  `examples/on-the-run/stage-runner-prompt.md` holds the saved prompt a cloud
  routine runs to execute one stage unattended — the cloud-side counterpart of
  `scripts/plan_driver.py`, for running a plan from a phone with the computer
  off. It defers to `.plan/PLAN.md`'s operating protocol rather than restating
  it, and adds only what a cloud run needs on top: opt in to the fire payload
  for two narrow values and treat the rest as inert; check out the plan branch
  first, because the run's clone starts on the default branch at a detached
  HEAD; push the stage branch before the bulk of the work, so a run that dies
  is distinguishable from one that never started; treat the pushed ledger row
  as the only completion signal, because nothing outside the run can read what
  it says; refuse a `gate: human` stage and *record* the refusal rather than
  only reporting it; and never merge into the default branch, which stays a
  human step. It deliberately carries no retry logic, no sequencing decisions,
  no notification channel of its own, and no state beyond what the protocol
  already writes. The file also records what the caller must set on the
  routine (repository, model, and *not* a narrowed tool list) and carries a
  self-check table mapping each binding constraint to the section that names
  it. Written, not yet proven end to end — #107 and #110 verify it.

### Changed

- **`/plan-run` prints each stage's model and effort before firing** (#125).
  The model is booked on the run-once routine; effort is restated in the stage
  prompt, not booked — no cloud-side effort control has been measured to work.
- **`docs/ON-THE-RUN.md` rewritten around the current `/plan-run` design**
  (#127). The page previously described the retired routine-based setup
  (one hand-provisioned cloud routine per model, tap-approve each stage);
  it now covers what `/plan-run` actually does — prerequisites, the run as
  the person experiences it, what a cloud stage cannot reach, what to do
  when a stage is reported dead or blocked, and the current known limits.
  `examples/on-the-run/stage-runner-prompt.md` and
  `examples/on-the-run/orchestrator-prompt.md` are retired to short notes
  pointing at `.plan/RUNNER.md` and `remote-driver.md`, and
  `examples/README.md` / `README.md` updated to match.

- **Migration note: `/plan-run` no longer runs one stage — it now drives every
  remaining stage of the plan on the cloud.** If you're used to typing
  `/plan-staged-rollout:plan-run <N>` for one stage in the current session,
  that habit now fires an unattended cloud session for **every** stage the
  plan has left to run, one after another, until nothing is runnable or a
  `gate: human`/`gate: local` stage stops it — not what the old command did.
  `/plan-run` opens with a plain-language notice and a yes/no confirmation
  before touching anything, precisely so this can't happen by reflex. The old,
  narrower behaviour — run exactly one stage, in this session — is unchanged
  in substance and now lives at **`/plan-staged-rollout:stage-run <N>`**; use
  it wherever you used to reach for `/plan-run <N>`. This is a deliberate,
  pre-1.0 rename, not a bug: see [`README.md`](README.md#driving-a-plan-remotely--plan-run)
  and [`remote-driver.md`](skills/staged-rollout/references/remote-driver.md)
  for the mechanism `/plan-run` now drives (#129).

### Removed

- **The Python drivers are gone: `scripts/plan_driver.py` and
  `scripts/cloud_fire.py`, plus
  `skills/staged-rollout/references/cloud-session-api.md`** (#143). Driving a
  plan no longer runs a program anywhere: an ordinary orchestrator session
  fires each stage as a cloud session through Claude Code's built-in
  `RemoteTrigger` tool, which talks to the claude.ai routines API with the
  account's own authentication handled in-process — no runtime dependency, no
  hand-maintained credential, and nothing shipped that touches a user's auth.
  The driving contract (fire shape, refusals, measured facts and open
  questions) now lives at
  `skills/staged-rollout/references/remote-driver.md`; the `gate: human` /
  `gate: local` refusals, dependency checks, protected-branch refusal, the
  ledger as sole status truth, and the manual plan→main merge all carry over
  unchanged. README's "Unattended runs" and "Firing a stage in the cloud"
  sections are replaced by "Driving a plan remotely — the orchestrator".

### Fixed

- **The stage-runner prompt told a cloud routine to open its PR with `gh`,
  which does not exist there** (#107). The contract was written against the
  assumption that a routine run has `gh` pre-installed behind a proxy that
  blocks some GraphQL operations, so it made `gh pr create --base <branch>`
  compulsory and named `gh api` as the fallback for whatever the proxy
  refused. The git-cycle probe measured the environment and found something
  else: there is no `gh` binary in a routine run at all, and GitHub is reached
  through the GitHub MCP server. As written, every stage fired under that
  contract would have failed at the one step it calls compulsory, and — by the
  contract's own rule — recorded a block instead of landing the stage. §8 now
  names `mcp__github__create_pull_request` and
  `mcp__github__merge_pull_request`, the "measured facts" preamble states the
  absence of `gh` rather than its presence, and the routine-setup notes add
  that a narrowed tool list must still leave the GitHub MCP tools reachable,
  since they are now the only route to the PR step. §8 also states that the
  substitution reaches the finish protocol's own PR steps in `.plan/PLAN.md`,
  which name `gh` too, and that everything else about them is unchanged — the
  base stays pinned to the plan branch, the merge stays a squash merge, and
  the stage branch is still deleted afterwards, as a separate step the MCP
  merge tool does not perform. The same probe settled two
  questions the file had left open against #107: the full
  branch-push-PR-merge sequence completes unattended with no approval prompt,
  and a non-`claude/` stage branch cut from a plan branch pushed and merged
  without tripping the routine push restriction — recorded as one passing case
  rather than a guarantee.

## [0.7.0] - 2026-09-10

### Added

- **Stages can be fired as cloud sessions** (#140). A new
  `scripts/cloud_fire.py` launches one stage on Anthropic's hosted
  infrastructure instead of as a local `claude -p` process, so the stage keeps
  running after the machine that started it goes away. It reads the stage's row
  in `.plan/PLAN.md` and books what it finds — the `model` and `effort` columns
  become the session's model and effort level, the plan branch becomes the
  content the container starts from, and the stage branch plus the plan branch
  become the only branches the session may push. The model booking is confirmed
  from inside a fired container; the effort level is stored and echoed by the
  API but **cannot currently be confirmed to take effect** — `CLAUDE_EFFORT`
  came back empty from sessions booked at `low`, `medium` and `high` alike — so
  the README and the reference both read a booked effort level as requested
  rather than proven. It fires one stage and returns;
  sequencing, retries and closeout stay with `scripts/plan_driver.py`. The
  script is deliberately not `claude --cloud`, which needs a real TTY and
  silently drops `--effort`, booking the model and nothing else — the exact
  wrong-weight run the `effort` column exists to prevent. It talks to the
  session-creation API instead, whose **beta** request shape lives in one
  function and is recorded, with the measurements behind it, in
  `skills/staged-rollout/references/cloud-session-api.md`. Credentials resolve
  to a self-renewing OAuth grant the script maintains itself (`--seed-token`
  once per machine, `--probe-credentials` to check it), because an unattended
  run cannot stop every eight hours to re-authenticate. Guardrails mirror the
  local driver: it refuses to fire from a protected branch, refuses a
  `gate: human` or `gate: local` stage, refuses a stage whose `depends` are
  unsettled, and fails loudly if the API's response does not echo the model and
  effort it was asked to book. `--dry-run` prints the request without sending
  it, and `--tail` reads a fired session's transcript back.

- **The repository is now self-installable.** A
  `.claude-plugin/marketplace.json` lists this plugin as its own marketplace
  entry, pinned to the `release` branch, so
  `claude plugin marketplace add by-carlos/plan-staged-rollout` works without
  adding the shared `by-carlos/claude-plugins` catalog first. Both routes serve
  the same plugin from the same branch; the `@<marketplace>` suffix on the
  install command is the only difference. The shared catalog is unchanged and
  keeps working exactly as before.

- **A `gate: local` value for stages that need local resources** (#128). Alongside
  the existing `gate: human`, a stage can now be marked `gate: local` at
  authoring time — for work that needs local hardware, a LAN-only resource, a
  secret not committed anywhere reachable, or a locally-installed toolchain.
  The unattended driver (`scripts/plan_driver.py`) and `/stage-run --unattended`
  refuse to launch it, exactly as they already refuse `gate: human`, and hand
  it back to be run locally with `/stage-run`. For the case a stage only
  discovers *mid-run* — nothing declared up front — the ledger convention adds
  a `needs-local` blocked reason (written to the ledger row's `Result` cell,
  or the `.plan/BLOCKED.md` section, depending on whether the stage branch
  exists yet): the driver recognizes it and reports "re-run this stage
  locally" instead of a generic block. `gate: human` semantics are unchanged;
  `.plan/LEDGER.md` remains the sole source of truth for stage status in both
  cases.

- **README gained "Where it runs" and "Updating".** Install is split by surface
  — a **Claude Desktop app** section with the two-step pane flow, a
  **Claude Code CLI** section with both the in-session
  `/plugin` commands and the shell `claude plugin` ones, the shared-catalog
  route, and an "After installing" that says there is nothing to configure.
  "Where it runs" names the surfaces that run Claude Code plugins and the ones
  that do not — Chat, Cowork and claude.ai never load it, and a desktop *cloud*
  session loads from your claude.ai account rather than your machine — then
  points at the two pieces that want more than a session: the session-start
  hook's `bash` dependency and the driver's need for a machine left running.
  "Updating" covers the desktop app's **Update** button, the CLI's
  **Marketplaces** tab where **Enable auto-update** lives, the shell commands,
  and the restart a new version needs; it warns that desktop updating has been
  inconsistent in testing and that a remove-and-reinstall is the fallback. It
  closes by answering the question an in-flight rollout raises: updating
  disturbs nothing, because a `.plan/` carries its own operating protocol and
  `/stage-run` defers to it.

- **The plan-to-main merge type is documented as unenforceable** (#110). The
  final merge is the one step no session performs, so it is also the one step
  the plan cannot police: whoever merges gets the repository's default merge
  button, and a default of "Squash and merge" collapses every stage into a
  single commit on `main` while still looking like a clean, successful merge.
  A real run hit exactly this. The README's repo-settings prerequisite, the
  skill's merge-type rule, and `/plan-close`'s final-PR step now all say to set
  the repository default to "Create a merge commit", and closeout must state
  the required merge type in the PR body — a reminder rather than a control,
  and named as such.

### Changed

- **Skill and command descriptions trimmed** to cut the context every session
  pays for the plugin being installed. All four descriptions — the
  `staged-rollout` skill and the `/plan-stages`, `/plan-run` and `/plan-close`
  commands — are now one plain sentence saying what the thing does plus a short
  trigger clause, instead of restating the body's step list, its refusals and
  its scope boundaries. Behaviour is unchanged: every claim dropped from a
  description is still asserted in the skill or command body that has to obey
  it. In-context description text goes from 1001 to 790 characters.

- **`/plan-stages` no longer asks the `merge` bootstrap question** (#124). A
  new plan's flags line now gets `merge: auto` by default, written without
  asking — a stage that finishes itself needs its PR merged without a person
  showing up to approve it, so that is what an unattended or cloud-driven run
  needs by default. `merge: manual` remains available as an explicit opt-in a
  plan author can still set by editing `PLAN.md`'s plan flags line, and
  `/stage-run`'s finish protocol still honours it exactly as before for any
  plan that sets it.

## [0.6.0] - 2026-08-23

**Codename:** Frenacho AFK

### Added

- **The protocol now says where a stage session commits its own `blocked` row**
  (#98). It had always said to record the block and stop, never on which branch,
  and under worktree-per-stage that gap made the record invisible: a mid-stage
  block landed on the stage branch, so the driver re-read `doing` from the plan
  branch, relaunched a stage that had deliberately stopped, burned its retry cap,
  and only then wrote its own generic runbook — while the session's specific one
  sat unread on an unmerged branch. The rule is now stated once, in the template
  `PLAN.md`'s operating protocol under **Recording a block**, and referenced (not
  restated) from the skill, `/plan-run`, `LEDGER.md`, the README and the worked
  example. It turns on one thing: whether the stage branch exists yet. Before it
  does — the weight check, the `gate: human` backstop, a refused redo — the
  `blocked` row and runbook are committed straight onto the plan branch. After it
  does, they go on the stage branch and ride its PR, and the block is announced
  on the plan branch through a `### S<N>` section in `.plan/BLOCKED.md`, the
  sibling file from #89 that no stage branch ever edits. A stage that merely
  stopped at a withheld merge is explicitly **not** a block.

- **Preflight and the session-start hook read `.plan/BLOCKED.md`** (#98). A
  mid-stage block leaves the plan branch's ledger row reading `doing`, so the row
  alone cannot show it. Preflight step 0.5 now reports any `### S<N>` section
  alongside its ledger reconciliation, and the hook tells a fresh session to read
  the file before offering a stage as an ordinary resume. Neither deletes a
  section — that stays the operator's deliberate act.

- **One unattended mode, honoured at every decision point** (#86). `--unattended`
  is now a single contract across the whole plan lifecycle rather than a property
  of `/plan-run` alone. Every question the protocol can put to a person is
  classified once — it either has a **declared default** written on `PLAN.md`'s
  plan flags line, or it is a **hard stop** — and `--unattended` is the switch
  that selects default-over-ask. Interactive sessions keep asking exactly as
  before, and the skills are not forked into two bodies. The classification table
  lives in the `staged-rollout` skill, *Unattended mode*.

- **`/plan-close --unattended`** (#86). Closeout had no unattended behaviour at
  all: headless it asked prose questions that each ended the session, which cost
  four relaunches to reach the plan→main PR in the #85 validation run. It now
  applies the plan flags, clears finished stage worktrees, opens the plan→main PR
  and stops. **It still never merges that PR** — that gate survives every mode and
  has no flag.

- **`plan-dir: delete | keep` on the plan flags line** (#86). The plan's declared
  answer to closeout's "delete `.plan/` or keep it?" question. `delete` is the
  default and is what `/plan-close` already recommended, so an absent flag is
  today's behaviour; bootstrap writes it without asking, and an interactive
  closeout still puts the choice to you with this value as its recommendation.

- **The driver closes the plan out itself** (#86). Once every stage is `done` or
  `skipped`, `scripts/plan_driver.py` launches
  `/plan-staged-rollout:plan-close --unattended` as one more session instead of
  telling the operator to. A rollout now runs from bootstrapped `.plan/` to an
  open plan→main PR with exactly two human gates: a `gate: human` stage, and the
  final merge. New flags: `--no-close` (stop at "plan complete" as before) and
  `--close-model` / `--close-effort`, since closeout has no stage-index row to
  read a weight from. The outcome is confirmed with `gh pr list` and reported
  three ways — PR URL, no PR (closeout stopped at a gate, exit 1), or `gh` unable
  to answer.

- **`AskUserQuestion` in the driver's default `--allowedTools`** (#86). Not
  because an unattended session asks anything, but because the same profile is
  what an operator copies to launch a session by hand — without the tool, that
  session falls back to asking in prose.

- **`--plugin-dir` on `scripts/plan_driver.py`** (#85). Passes `claude
  --plugin-dir` through to every stage session, so a rollout can be driven
  against a plugin directory or `.zip` instead of the installed plugin.
  Repeatable. It exists because a stage session resolves
  `/plan-staged-rollout:plan-run` against the **installed** plugin regardless of
  where the driver was launched from — so before this flag there was no way to
  exercise an unreleased change to the plugin, or to the driver itself, without
  releasing it first. A directory that has no `.claude-plugin/plugin.json` is
  refused at startup rather than passed on, because the failure it prevents is
  a run that silently uses the installed plugin and looks like it passed. The
  side-loaded path is printed on the driver's own stream before the first
  launch.

- **`--setting-sources` on `scripts/plan_driver.py`** (#85). Passes
  `claude --setting-sources` through to every stage session. A `permissions.ask`
  entry in your own settings resolves as a denial in a headless session, which
  stalls `merge: auto` at the first stage PR; measured against a real `ask` rule,
  neither `--allowedTools`, nor `--permission-mode bypassPermissions`, nor a
  matching `permissions.allow` supplied via `--settings` gets past it. Omitting
  `user` from the setting sources does, because the rule is then never loaded —
  along with your user hooks and user `CLAUDE.md`, which is why the driver logs a
  warning when `user` is absent and the README recommends `merge: manual` over
  reaching for it.

- **`scripts/plan_driver.py` — an unattended stage driver** (#82). Runs a plan
  without a person at the keyboard: a re-scanning loop that reads
  `.plan/LEDGER.md` and `.plan/PLAN.md`'s stage index, recomputes the runnable
  set exactly as `/plan-run` does, launches the next stage as its own
  `claude -p "/plan-staged-rollout:plan-run <N> --unattended"` session at the
  stage's `model`/`effort`, waits, re-reads the ledger, and repeats. The ledger
  is the only state, so the driver can be stopped and restarted at any point.
  It stops — and calls a notify command — in front of a `gate: human` stage, on
  a stage that comes back `blocked`, when nothing is runnable, and when the
  plan is complete. `--dry-run` prints the whole order, with the model, effort
  and exact command per stage, launching nothing. Guardrails: it refuses to run
  on a protected branch (`main`, `master`, `release`, `trunk`, `develop`, or
  the remote default) with no override; a stage that fails to reach `done`
  within `--max-attempts` (default 2) is recorded as `blocked` with a runbook,
  committed, and never retried; model and effort are printed before every
  launch, with an optional `--max-budget-usd` ceiling passed through to each
  session. It never merges anything itself — stage PRs are merged by their own
  sessions under the plan's `merge` flag, and the plan→main PR stays manual in
  every mode. Notify is configured through the `PLAN_DRIVER_NOTIFY`
  environment variable rather than a `.plan/` setting, because `.plan/` is
  tracked and shared on the plan branch while a notify target is personal and
  machine-local. Sequential only; parallel waves and any live relay of
  in-flight questions are deliberately out of scope. README gains an
  **Unattended runs** section documenting the `--permission-mode` /
  `--allowedTools` profile a `-p` session needs, that a `permissions.ask` entry
  acts as a denial headless (so `merge: auto` is incompatible with a merge-gate
  policy), and that `merge: manual` means no stage reaches `done` unattended.

- **`merge: auto|manual` plan flag and `gate: auto|human` stage flag** — the
  contract an unattended runner needs, without the runner itself (#81; the
  runner is separate work under #80). `gate` is a new last column of the
  `PLAN.md` stage index: `human` marks a stage that must never be launched
  with nobody watching. `merge` lives on a new **plan flags** line directly
  under that index: `auto` lets the finish protocol squash-merge a stage PR
  into the plan branch itself once checks are green, instead of offering it.
  The plan→main PR is manual in every mode — `merge` is never read at
  closeout. Defaults are `gate: auto` and `merge: manual`, and an absent
  column or line means the default, so every existing plan behaves exactly as
  before. With them come the **group by gate** decomposition rule (`human`
  stages at the front of the graph, the review stage at the end, the
  mechanical middle `auto`), the rule that in unattended mode any would-be
  question becomes `blocked` + runbook rather than a wait, a `--unattended`
  argument on `/plan-run` that declares that mode (`gate: human` stage →
  report and stop; questions → `blocked`), and `/plan-stages` setting `gate`
  per stage from the decomposition and asking one explicit multiple-choice
  question for `merge` (`manual` recommended). The `gate` column is appended last so the
  session-start hook's positional parsing of the index is unaffected.

### Changed

- **The driver reports a session's own mid-stage block instead of shrugging at
  it** (#98). A session that writes its own `### S<N>` section to
  `.plan/BLOCKED.md` is now recognised the moment its session exits: the driver
  names the block, the stage branch and its PR, and stops. Previously that stage
  simply vanished from the next round's runnable set and the run ended on the
  generic "nothing runnable" message. No retry behaviour changed — the round-start
  override from #89 already kept a listed stage from being relaunched, and the
  retry cap is untouched. `.plan/BLOCKED.md`'s own header now says both the driver
  and a stage session write there; existing files keep the header they were
  created with.

- **Closeout clears finished stage worktrees instead of refusing to close over
  them** (#86). One rule, two modes: a stage worktree whose branch is merged with
  nothing unpushed is finished work — interactive closeout now **offers** to
  remove it, and unattended closeout removes it. Anything holding unpushed
  commits, a stash, an unmerged branch or a modified tracked file is still a hard
  stop in both modes, still reported with its path and contents, and still never
  removed with `--force`. Previously a surviving worktree of any kind refused
  closeout outright and had to be cleared by hand.

- **License changed from MIT to FSL-1.1-ALv2** (Functional Source License).
  Every use stays free except offering the plugin in a competing commercial
  product, and each release automatically becomes Apache-2.0 two years after it
  is made available. Versions released before this change remain MIT.

### Fixed

- **Closeout's completion gate now reads `.plan/BLOCKED.md`, not just the
  ledger and open PRs** (#101). A stage the driver blocked at the retry cap
  and that a person then finished by hand ends up with a `done` `LEDGER.md`
  row and no open PR — but its `### S<N>` section in `.plan/BLOCKED.md` is
  cleared only by deliberate deletion, and closeout's step 2 never looked at
  that file. A leftover section could ship as permanent documentation of a
  block that no longer exists (`plan-dir: keep`), or a restarted driver could
  refuse an already-finished stage with no clue why. `commands/plan-close.md`
  step 2 now treats any surviving `### S<N>` section as a gate failure in
  both modes, names the stage and what its ledger row and PR say, and tells
  the operator to delete the section — closeout never deletes it itself.

- **The driver no longer declares a plan complete over a stage that never ran.**
  `scripts/plan_driver.py` counted open stages from `LEDGER.md` rows only, so a
  stage present in `PLAN.md`'s stage index with no ledger row (the shape a
  review stage leaves when it adds the index row and forgets the ledger row)
  was neither runnable nor open — with that as the last stage, the driver
  reported "plan complete" and launched closeout. The reverse shape, a ledger
  row with no index row, stalled forever as "nothing runnable" with no hint
  why. Open stages are now the union of both tables, and the stop message
  names each half-registered stage and which row to add. Also: the Windows
  branch of the driver's shell quoting mangled a value ending in a backslash
  (it reached the real notify command, not only the log) and now uses
  `subprocess.list2cmdline`; and the default `--allowedTools` profile names the
  subagent tool `Agent`, its current name, instead of the retired `Task` — the
  README copy of the profile too.

- **Documentation brought back in step with the protocol.** The `uptime-page`
  example `.plan/` regains the two edits that landed after its last resync —
  preflight step 0.5's "a row this session's own preflight just self-healed is
  a finished stage" sentence and the `BLOCKED.md` entry in its README; the
  `/plan-run` end announcement and the README's dependency-gate line say a
  prerequisite must be `done` **or `skipped`**, as every other surface has
  since the skipped-stage fix; the scaffolded `.plan/README.md` names the
  `merge: auto` carve-out next to "merges are offered", since it is the file a
  plan's human actually reads; and the session-start nudge's "nothing
  runnable" message points at `.plan/BLOCKED.md` as well as the ledger.

- **The driver's `blocked` write no longer makes its own runbook unmergeable**
  (#89). When a stage ran out of attempts, `scripts/plan_driver.py` wrote the
  `blocked` row and runbook straight into `.plan/LEDGER.md` on the plan branch
  — but by then the stage had usually already committed its own edits to that
  same row and notes on its own branch (real acceptance evidence, or a PR that
  opened but couldn't merge), so the two diverged and the stage's pull request
  went `CONFLICTING`. The runbook then instructed a human to merge a PR that
  could no longer be merged. The driver now records a retry-cap block in a new
  sibling file, `.plan/BLOCKED.md`, that the stage branch never edits, so the
  two writers never contend for the same lines; every driver round still
  treats a stage listed there as `blocked` and never retries it, even across a
  restart, regardless of what its `LEDGER.md` row reads. The runbook now also
  says what happens after a hand merge — the row keeps reading `doing` until a
  session's preflight records it `done` — and `/plan-run` (step 5) and the
  template `PLAN.md` (protocol step 0.5) now state that a row the session's
  own preflight just self-healed is a finished stage, not a redo, so relaunching
  it unattended no longer risks a spurious `blocked`. The `.plan/README.md`
  template lists the new file. Verified with a git fixture reproducing #85's
  exact shape (a stage branch with its own unmerged `LEDGER.md` commit): the
  old write conflicted on merge as reported, the new one merges clean.

- **A `skipped` stage no longer deadlocks the stages that depend on it** (#87).
  `deps_satisfied()` in `scripts/plan_driver.py` required a dependency to be
  exactly `done`, while the same file already treated `skipped` as terminal
  everywhere else — so a plan that skipped a stage with dependents reported
  "nothing runnable" and blamed an unmet dependency that was actually settled,
  with no way out short of hand-editing the ledger. `skipped` now satisfies a
  dependent's `depends`, matching the completion rule already stated in
  `skills/staged-rollout/references/templates/PLAN.md` and `SKILL.md`; the
  `Dependency gate` preflight step and the ledger's `skipped` note now also
  flag that a skip can leave acceptance/verification work unowned, for the
  final review stage to catch. Same code path: the "nothing runnable" stop
  message now uses correct singular/plural grammar, and the notify payload's
  stage field is populated with the waiting stages instead of being empty.

## [0.5.0] - 2026-08-21

### Changed

- **`/plan-stages` delegates `.plan/` scaffolding to a subagent.** Step 5 used
  to copy the templates and fill every placeholder directly in the bootstrap
  session — the session already gated on Opus-class for the design work in
  steps 1–4, and by step 5 nothing left is a decision. The scaffolding now
  runs in a dispatched `sonnet` subagent that writes `.plan/` and returns a
  manifest of files written; the `.plan/` ignore check and every git action
  (branch, commit, push, `git ls-files` confirmation) stay in the parent,
  since the ignore check gates on a fix that's the user's call and cannot
  leave the session (#74).

- **`/plan-close` delegates story distillation to a subagent.** Step 3 used to
  read the full `.plan/PLAN.md` and `.plan/LEDGER.md` — the largest material
  the command touches — directly into the closeout session, where it then sat
  resident through cleanup, the final PR proposal, and the end announcement,
  even though nothing after step 3 needs it. The distillation now runs in a
  dispatched `sonnet` subagent that returns PR body text only (no file writes,
  no `git`, no `gh`); every write stays in the parent, and dispatch happens
  only after step 2's completion gate has passed (#73).

### Added

- **Worktree-per-stage is now part of the frozen git model.** The clone stays
  parked on the plan branch for the life of the plan — *the clone holds the
  plan; worktrees hold the work* — and every stage branch is checked out only
  in its own sibling worktree (`../<repo>-s<N>`). Parallel stages were already
  semantically safe, but two concurrent sessions still shared one working tree
  and contended for `HEAD`; separate worktrees are what make a fanned-out wave
  physically runnable. It also keeps `.plan/` readable and the `done` write
  committable at any moment, without disturbing an in-flight stage.
  `SKILL.md`, the template `PLAN.md`, and both READMEs record it as a fixed
  decision, not a bootstrap question. The protocol gains: a **two-tree rule**
  in preflight (the clone's `HEAD` must be the plan branch; a stage branch
  checked out there is drift), worktree reconciliation that classifies live
  siblings, crashed attempts, and orphans the same way branches are already
  classified, worktree provisioning at protocol step 4 (native harness
  mechanism first, `git worktree add` as fallback, and never a silent
  degradation to checking out in the clone), and **teardown** at finish step
  5 — a clean, fully-pushed worktree is removed with its merged branch, while
  anything uncommitted, unpushed, or stashed is left alone and reported.
  `/plan-close` refuses to close while a stage worktree survives.
- **Releases are now cut by GitHub Actions.** `release-prepare.yml` is run by
  hand from the Actions tab, bumps `version` in `.claude-plugin/plugin.json`,
  rotates `## [Unreleased]` into a dated section with its tag link, and opens
  the release pull request. Merging that pull request triggers
  `release-publish.yml`, which tags the version, cuts the GitHub release using
  that version's changelog section as the notes, and fast-forwards `release`.
  The manual four-step sequence this replaces was easy to half-complete — most
  damagingly by moving `release` without bumping the version, which ships
  nothing and fails silently.
- **Parallel stages are now reported.** The stage index's `depends` column has
  always been a full dependency DAG, but every surface that answered "what's
  next" collapsed it to a single stage, so a plan whose real graph is
  `S0 → {S1, S2, S3}` was executed serially and the operator only noticed by
  reading the index by hand. `PLAN.md`'s finish step 6, `/plan-run`'s end
  announcement, and the `SessionStart` hook now report the **complete runnable
  set** — every `todo` stage whose `depends` are all `done` — each with its
  launch command and recommended model/effort, stating plainly when those
  stages can be run concurrently in separate sessions. `/plan-stages` prints
  the derived **wave structure and critical path** after decomposition and
  warns against serialising `depends` beyond genuine prerequisites. Waves stay
  **derived** from `depends` — no `wave` or `parallel-group` column, because a
  stored copy of the graph is what drifts (#54).
- **Concurrent stages are now safe to run, not just visible.** Reporting a
  fan-out is useless if the protocol still assumes one stage is in flight, and
  three rules broke the moment it wasn't. Preflight step 0.5 now classifies a
  mismatch by *whose* stage it belongs to: drift on the stage this session is
  running still halts it, but another stage's in-flight branch — previously
  read as a crashed session, which would have stopped every parallel session —
  is reported and stepped over, while a genuinely crashed stage stays visible
  in later preflights and in closeout's gate. Finish step 4 specifies the
  merge order for parallel stage PRs: the plan branch is the serialization
  point, they merge one at a time, and the second merger merges the plan
  branch *into* its stage branch and **re-runs the acceptance check** (never
  rebasing or force-pushing — the squash merge discards the merge commit).
  Finish step 5 resolves the race on the `done` ledger commit: edit after the
  fast-forward, replay the commit if the push is rejected, keep both rows on
  conflict, never force-push the plan branch. Write territory between
  logically independent stages is modelled as a `depends` edge — there is
  deliberately no separate field, and `/plan-stages` checks same-wave stages
  for overlapping artifacts at decomposition time. `SKILL.md` also records the
  verdict on `exec: subagent(<model>)` fan-out: viable *within* a stage,
  never as a substitute for parallel sessions, because it collapses N stages
  into one PR and one ledger row and makes per-session cost grow with the
  width of the wave (#54).

## [0.4.1] — 2026-08-17

### Changed

- **Pull requests now require maintainer approval.** Every tracked path is owned
  by `@by-carlos`, allowing public contributions while ensuring the maintainer's
  review is required before changes merge.
- **CI check names and plugin validation are stricter.** Required jobs now use
  the shared `gitleaks` and `validate` names, while plugin validation parses
  frontmatter as YAML and verifies every skill name matches its directory.

### Fixed

- **The stage PR gate could deadlock a plan.** When `.plan/` was untracked or
  `.gitignore`d, a decision- or documentation-only stage produced nothing to
  commit and so could never open the stage PR that its dependents' gate
  requires — the plan could not advance past S0 without overriding its own
  rules. A local-only plan branch was the quieter half of the same failure:
  the preflight's `git fetch` and fast-forward both succeeded while doing
  nothing, forever. `.plan/` being tracked and the plan branch having an
  upstream are now stated as load-bearing invariants and **checked**:
  `/plan-stages` refuses to scaffold into an ignored path, pushes the plan
  branch with `-u`, and verifies the scaffold is tracked; every stage
  preflight re-checks both as a hard gate (protocol step 0.0). The finish
  protocol and dependency gate now state explicitly that ledger evidence is
  itself committable content, so no stage is ever exempt from producing a
  commit and a PR (#43).
- **The weight check misread frontier sessions as mid-tier.** The Model weight
  tiers rubric listed the `claude-fable-*` family as "Sonnet-class", so a
  session on Anthropic's most capable widely released model — priced above the
  Opus generation — was graded *lighter* than a stage flagged `model: opus`.
  Both `/plan-stages` and `/plan-run` would then advise relaunching on a
  heavier session that does not exist, or abort a perfectly valid one. The
  family now sits in the top tier, and the rubric says to place a new family by
  capability and price rather than by where its name sorts (#64).

### Documentation

- **Recorded why `model`/`effort` are launch hints rather than automation.**
  The README's per-stage knobs section now states the platform constraint
  behind the design: as of August 2026 no mechanism available to a session can
  start another session at a chosen model or effort — an agent cannot switch
  its own model, effort is not introspectable, and the desktop app's
  suggested-task chips carry only title/prompt/cwd. The verify-model,
  remind-effort split follows from that limit, so the rationale no longer has
  to be re-derived.

## [0.4.0] — 2026-08-15

### Changed

- **This repository is now the plugin's own home.** It was renamed from
  `by-carlos/claude-plugins` to `by-carlos/plan-staged-rollout` and the plugin
  directory was hoisted to the repo root; `.claude-plugin/marketplace.json` moved
  to a new, catalog-only `by-carlos/claude-plugins` repo. Git history, tags,
  releases and issues are unchanged — this was a rename, not an extraction (#56).
- **Distribution moved from `main` to a `release` branch.** The catalog now
  sources this plugin at `ref: release`, so merging to `main` no longer ships to
  users; a release is an explicit fast-forward of `release` onto a tagged commit.
  Install and update commands are unchanged
  (`/plugin marketplace add by-carlos/claude-plugins`).

### Added

- **`/summary`** — a fixed, skimmable summary format (Context, numbered
  findings, optional Conclusion, optional Notes), invoked only on explicit
  request, not on generic "summarize" asks. Overrides default brevity rules
  while active. Also packaged as a standalone `.zip` for upload to claude.ai
  (Settings → Capabilities → Skills).

### Changed

- **`/work-issue` pre-merge acceptance** — user-verifiable changes must leave
  the exact PR head deployed for maintainer inspection and receive explicit
  acceptance before merge; automated and agent verification no longer count as
  a substitute.

### Removed

- **Standalone skills** (`debloat-context`, `summary`, `triage-issues`,
  `work-issue`) — moved out of `skills/` into a private incubator repo
  (`by-carlos/claude-lab`) so they can be developed and tested through the
  real plugin install path instead of a manual copy into
  `~/.claude/skills/`. They'll return here as a proper installable plugin
  once ready.

## [0.3.0] — 2026-08-04

### Added

- **`/debloat-context`** — a standalone skill that audits the fixed per-session
  context cost of a Claude Code setup (every harness's instruction files, skill
  listings, memory index, settings flags) against real usage measured from local
  transcripts, reports ranked savings, then applies approved trims one gated step
  at a time, verified with `/context` before and after. It checks whether the
  harness already defers tool schemas before recommending any `permissions.deny`
  or `disable*` switch — under deferred loading those save close to nothing — and
  it never removes a settled-decision marker from an instruction file. Sized for a
  cheaper model; only a first deep rewrite of a large, dense instruction file is
  escalated to a top-tier one.
- **Secret scanning in CI** — [gitleaks](https://github.com/gitleaks/gitleaks) runs
  on every push and pull request, with an empty baseline so this clean history stays
  green while anything newly introduced still fails the check (#35).
- **Dependabot** — weekly update checks for the `github-actions` ecosystem (#37, #40).

### Changed

- **`/work-issue`** — tightened the board-status lifecycle: the issue moves to
  `In progress` the moment investigation begins (now also in direct
  `/work-issue <number>` mode, not just `next`); a new `In review` state is set
  once the code is in the PR and every non-merge step is done, so the issue
  sits awaiting verification/go-ahead; and the merge is now explicitly the
  final step — any bundled work ("do x and merge") must finish before merging,
  so a mid-flight error can't auto-close an unresolved issue.
- **`/triage-issue` renamed to `/triage-issues`.** Update any saved invocations.
- **Incremental triage by default.** `/triage-issues` now deep-reads only untriaged
  issues (not `Ready`, not `Effort = human`), cutting tokens and wall-time on
  already-groomed boards. Pass `--full` for the previous exhaustive sweep (re-reads
  every issue and dedups against the whole board).
- **`/triage-issues` leaves other boards alone.** An issue is eligible when it is
  already on the target board **or** carries no Project items at all; one that lives
  on a different Project is reported as externally assigned and excluded rather than
  re-queued. Project identities and field values are gathered in a single paginated
  GraphQL query, and `gh project item-list` is avoided during ordinary triage because
  it walks the whole board and can exhaust the hourly GraphQL budget on its own.
- **`plan-staged-rollout`** — documented that the bundled `SessionStart` hook is
  cross-platform (#41).
- **Repo conventions** — added this repository's GitHub issue conventions, including
  the public-repo scrubbing rules, to `CLAUDE.md` (#47).

### Fixed

- **`/triage-issues`** — scoped the incremental gather to open issues, so historical
  `Done` cards no longer make routine queue grooming progressively more expensive (#46).

## [0.2] — 2026-07-13

### Added

- **`/triage-issue`** — a standalone skill that triages open issues across one or
  more repos into a ranked burn-down queue on a GitHub Projects (v2) board. It
  dedups and *consolidates* overlapping issues into single self-contained ones,
  fixes label/field hygiene, and (behind a single go/no-go) sets
  `Status`/`Priority`/`Size`/`Effort` so the board — not a local file — is the
  queue's source of truth. Before ranking, it resolves each issue's
  cross-references and — via `closedByPullRequestsReferences` on any cited,
  already-closed umbrella/parent — detects work whose fix already merged, closing
  it out as completed rather than re-queueing or re-implementing it. Pairs with
  `/work-issue next`.
- **`/work-issue`** — a standalone skill (in `skills/`, installed by copying
  the folder to `~/.claude/skills/` or uploading it to claude.ai / Claude
  Desktop) that works a GitHub issue end-to-end: reads
  the full issue thread, gates on scope (pushes back on multi-session epics and
  trivial one-liners), branches as `<type>/<issue>-<slug>` off a configurable
  base, implements with conventional commits, opens a PR with `Closes #<n>`,
  and squash-merges only after explicit confirmation, tidying up branches
  afterwards. A `next` mode (`/work-issue next`) pulls the top `Ready` issue off
  a `/triage-issue` board queue — ordered by Priority, then Size, then issue
  number — flips it to `In progress` to prevent double-grabs, bounces a too-big
  issue back to `Backlog` so the queue can't loop on it, and on close names the
  next issue and its suggested model.
- **`plan-staged-rollout`:** a worked example of a scaffolded `.plan/` under
  `examples/` — a complete toy project (3 implementation stages + the standing
  final review) captured mid-rollout: a `done` stage with real acceptance output
  pasted as ledger evidence, a `doing` stage with ticked step checkboxes and a
  handoff note, and untouched `todo` stages — plus a tour README of the ledger
  discipline it demonstrates. Linked from the plugin README (#11).
- **`plan-staged-rollout`:** `/plan-stages` bootstrap now computes the modal `model`
  across the stage index and, when a strict majority of stages share one, recommends
  setting it as the session default (and notes it in the scaffolded `.plan/README.md`)
  so the per-stage weight gate only prompts on the exceptions. Bootstrap-time
  convenience only — the stage index stays the authoritative, individually-checked
  home for each stage's `model`/`effort` (#18).
- **`plan-staged-rollout`:** a `.plan/`-aware `SessionStart` hook — opening a fresh
  session in a repo with an active staged rollout now automatically surfaces the
  rollout and its next runnable stage (a `doing` stage to resume, else the first
  `todo` whose `depends` are all `done`), with the stage's recommended model/effort
  and the exact `/plan-run` invocation. It offers, never auto-runs — the weight
  check and dependency gate in `PLAN.md` still govern execution. No `.plan/` in the
  repo → the hook emits nothing; malformed files or parse ambiguity fail silent
  (#13). Cross-platform via the polyglot `run-hook.cmd` wrapper (Windows cmd.exe +
  Unix), mirroring Superpowers' hook layout.

### Fixed

- **`plan-staged-rollout`:** stage sessions and closeout now run a **Preflight & sync**
  block (defined once in the template `PLAN.md`'s operating protocol) before trusting
  the ledger — fetch, fast-forward the plan branch, clean-tree and HEAD-position
  checks, and a ledger-vs-reality reconcile that reports and stops on drift instead of
  auto-repairing (#4; instances #3, #6, #16, #17, #19).
- **`plan-staged-rollout`:** `/plan-run` and `/plan-close` locate the plan via
  `plan-*` branches when `.plan/` is not in the working tree, instead of advising a
  second bootstrap (#3); `/plan-close`'s completion gate also fails on open or
  unmerged stage PRs (#6).
- **`plan-staged-rollout`:** stage PRs pin their base to the plan branch
  (`gh pr create --base plan-<slug>`) (#17); the ledger `done` edit moves to the plan
  branch after the stage PR merges (#19); redo of a `done` stage cuts a fresh
  `-redo-<K>` branch from the plan branch tip.
- **`plan-staged-rollout`:** the `PLAN.md` stage index is now the single authoritative
  home for each stage's `depends` / `mode` / `exec` / `model` / `effort`; stage files
  no longer restate them, ending the two-copies-that-drift ambiguity. Adding a
  PLAN.md stage index row is now a required part of a review-spawned stage's outcome,
  so `/plan-run`'s weight check and next-runnable logic can see it (#5).

## [0.1.0] — 2026-07-10

Initial public release of the `carlos-plugins` marketplace.

### Added

- **`plan-staged-rollout` plugin (0.1.0)** — run big builds as many small, resumable
  sessions instead of one huge one. Decomposes a project into dependency-ordered
  `.plan/` stages with an evidence ledger, then executes one stage per fresh session.
  - Commands: `/plan-stages` (design + decompose an idea), `/plan-run` (execute one
    stage), `/plan-close` (final PR and cleanup).
  - Bundled `staged-rollout` skill documenting the method, the git model, and when
    *not* to use it.
- Marketplace manifest, root and plugin READMEs, and MIT license.

[Unreleased]: https://github.com/by-carlos/plan-staged-rollout/compare/v0.39.0...HEAD
[0.39.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.39.0
[0.38.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.38.1
[0.38.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.38.0
[0.37.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.37.0
[0.36.2]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.36.2
[0.36.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.36.1
[0.36.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.36.0
[0.35.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.35.0
[0.34.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.34.0
[0.33.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.33.0
[0.32.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.32.0
[0.31.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.31.0
[0.30.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.30.0
[0.29.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.29.0
[0.28.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.28.0
[0.27.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.27.0
[0.26.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.26.0
[0.25.3]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.25.3
[0.25.2]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.25.2
[0.25.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.25.1
[0.25.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.25.0
[0.24.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.24.0
[0.23.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.23.1
[0.23.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.23.0
[0.22.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.22.0
[0.21.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.21.0
[0.20.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.20.0
[0.19.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.19.1
[0.19.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.19.0
[0.18.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.18.0
[0.17.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.17.0
[0.16.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.16.0
[0.15.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.15.0
[0.14.2]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.14.2
[0.14.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.14.1
[0.14.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.14.0
[0.13.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.13.0
[0.12.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.12.0
[0.11.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.11.0
[0.10.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.10.1
[0.10.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.10.0
[0.9.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.9.0
[0.8.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.8.0
[0.7.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.7.0
[0.6.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.6.0
[0.5.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.5.0
[0.4.1]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.4.1
[0.4.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.4.0
[0.3.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.3.0
[0.2]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.2
[0.1.0]: https://github.com/by-carlos/plan-staged-rollout/releases/tag/v0.1.0

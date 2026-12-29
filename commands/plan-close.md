---
description: Close out a finished staged-rollout `.plan/` and propose the final PR to main. Typed command only.
disable-model-invocation: true
argument-hint: [--unattended]
---

# /plan-close — closeout

Finish a `.plan/` that has run its course: verify every stage is settled,
preserve the story, clean up, and propose the final PR. This command is a
**thin wrapper**: the source of truth for what happened is the project's own
`.plan/PLAN.md` and `.plan/LEDGER.md`. Do not re-derive the story from the
repo or git log — distill it from those two files.

If `$ARGUMENTS` carries the token **`--unattended`**, this session has nobody
to answer it — it was launched by an unattended runner (an orchestrator may
fire closeout as one more session once every stage is settled), or the user is
walking away.
The token selects **declared default over ask**, never "proceed anyway": every
question below either has an answer already written on `PLAN.md`'s plan flags
line or is a hard stop, per the `staged-rollout` skill's *Unattended mode*.
Honour it in steps 1, 2, 3, 4, 5 and 6. Without the token nothing changes — every
gate and offer below works exactly as it always has. **In neither mode does
this command merge the plan→main PR**; that gate survives every mode and has
no flag.

**At the end of a `run: to-end` run** the local driver starts this command
itself, with `--unattended`, once every stage is `done` or `skipped` (D-7):
it opens the final PRs and stops, as below. The merge is then asked by the
`/plan-run-local` orchestrator, which follows *The run's final ask* (step 5):
one `Merge?` per repository, and nothing else.

## Launch hint

Closeout is not a stage, so it has no row in any stage index. Its recommended
launch is defined **here, once**, and every message that sends the user to
closeout names the model and effort from it (read this section; do not
substitute a tier of your own):

> **model `sonnet`, effort `medium`** — Sonnet-class at medium effort.

Closeout is gates, a subagent digest, cleanup and a PR proposal, with no
design work. A conflicted plan→main merge or an unusually large usage report
may call for an Opus-class model: that is the user's call, not a different
default. The weight check in `PLAN.md` governs stages only and does not apply
to this command.

Work through these steps **in order**:

**Session title.** As soon as the plan is located, name this session as `${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/references/session-title.md`
says.

1. **Locate `.plan/`.** Find the `.plan/` directory at the repo root. If it
   is absent from the working tree, do **not** conclude there is no plan —
   you may simply be on `main` while the plan lives on its branch. Run
   `git fetch origin`, then look for `plan-*` branches: local first, then
   remote. If a plan branch exists, offer to check it out (that makes
   `.plan/` appear) and continue from there. Closeout runs **in the main
   clone**, on the plan branch — never inside a stage worktree.
   Only when no plan branch exists
   anywhere, stop and tell the user there is nothing to close (or that they
   may want to bootstrap one with the typed command
   `/plan-staged-rollout:plan-stages <idea>` if they meant to start one).

   **Unattended:** the checkout is the declared default when there is exactly
   one candidate — a single `plan-*` branch, local or remote — so check it out
   and carry on without asking. Two or more matching branches is a hard stop:
   there is no way to guess which plan was meant, so name them all and end.

2. **Preflight, then completion gate.** First run `PLAN.md`'s **Preflight &
   sync** block (Operating protocol, step 0), giving its script call the
   final review stage (`--stage SF`), since closeout has no stage of its own
   — the ledger may only be read
   after the plan branch is synced, and the preflight's reconcile step is
   part of this gate: a `done` row whose stage PR is still open or unmerged
   is a gate failure (the work isn't on the plan branch), not a pass. Then
   read `.plan/LEDGER.md`'s status table. Every row must be `done` or
   `skipped` — this includes any stages the final review stage (`SF`)
   spawned — **and** `gh pr list --base plan-<slug> --state open` must show
   no remaining stage PRs. If any row is `todo`, `doing`, or `blocked`,
   **refuse to run**: list exactly which stages are pending, their status,
   and what to run instead — "run stage \<N> of the plan", or the explicit
   command `/plan-staged-rollout:stage-run <N>`, for `todo`/`doing`, or
   resolve the `blocked` runbook first. Stop there — do not proceed to
   distillation or cleanup. This gate is a **hard stop in both modes** —
   unattended, it has no default to fall back on, so report the same way and
   end. The one exception is a partial close, below.

   **Partial close (a `run: to-end` plan that stopped).** Read the gate's
   verdict with one call from the clone:
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/plan_run_local.py" close-gate --repo .`
   (exit 0 `close` or `partial`, 1 `refused`, 2 a failure). It prints JSON:
   `verdict`, `partial`, `carried` (each row's `id`, `name` and `why`) and
   `pending`. `refused` is the refusal above, `pending` naming each stage;
   that is every plan without `run: to-end`, and a `run: to-end` plan with a
   stage still runnable or in flight. `close` goes on with this step's other
   gates. **`partial`** means the run stopped on blocked or critical rows (a
   `blocked` row or a `.plan/BLOCKED.md` section; a `human`, `live` or
   unknown gate): those rows and every stage that waits on them can be carried
   over, and closeout goes on over the finished stages.

   - **Only an explicit, attended `/plan-close` closes partially.** A stopped
     run never starts closeout by itself, and `--unattended` is a **hard stop**
     here: report the `carried` list and end.
   - **Ask once, the carried-over rows first.** List every `carried` row with
     its `why`, blocked and critical rows before the ones waiting on them,
     and ask whether to close the finished stages and carry those over. On no,
     stop as for a refusal.
   - **On yes, carry them over with one call:** the same command with
     `--apply`. It adds one parked-work entry per carried row through
     `parked.py append` (never by hand; when it refuses, nothing is written)
     and then records each row `skipped`, unverified, with a Result starting
     `carried over`. Commit `.plan/LEDGER.md` and `.plan/PARKED.md` on the
     plan branch (`chore(plan): carry over S<N>, … (partial close)`) and push.
     A carried row's `.plan/BLOCKED.md` section, its open stage PR and its
     unmerged stage branch no longer fail this gate: name each in the report,
     leave them as they are, and the parked entry points at them. Its stage
     worktree still fails it while it holds anything unpushed, a stash or a
     modified tracked file, since that work is not in git.
   - **Then the final review runs over the done subset.** With every other
     row settled, the final review stage (`SF`) is runnable: stop and give
     its command (`/plan-staged-rollout:stage-run f`). Run `/plan-close`
     again once it is `done`; the gate then reads `close` with `partial`
     true, and every later step names the plan **partially closed**, the
     carried-over rows listed first — in the final PR body, the end
     announcement and the parked-work set.

   **`.plan/BLOCKED.md` is part of this gate too.** A stage can reach `done`
   in `LEDGER.md` with its PR merged, and still leave behind a `### S<N>`
   section from an earlier mid-stage stop or retry-cap block that was later
   resolved by hand — nothing clears that section automatically (*Recording a
   block*, `PLAN.md`). Read the file if it exists: any surviving `### S<N>`
   section is a gate failure, in both modes, exactly like a pending ledger
   row. For each one, name the stage and state what its `LEDGER.md` row and
   stage PR currently say, then tell the operator to delete the section once
   satisfied the stage is genuinely resolved. **Never delete the section
   yourself** — clearing it is a deliberate human act by design (*Recording a
   block*), and unattended closeout has nobody watching to catch a wrong
   deletion. A section of a row a partial close carried over (Result starting
   `carried over`) is the exception: it is named, not a gate failure.

   **Stage worktrees are part of this gate — one rule, two modes.**
   `git worktree list` must show only the clone plus worktrees whose branch
   matches `plan-<slug>-s*`; an operator's unrelated worktree (any other
   branch) is none of this plan's business and does not block closeout. A
   surviving worktree on a matching branch means some stage never finished
   its teardown (`PLAN.md` finish step 5), so classify each one:

   - **Finished work — safe to remove.** Its stage branch is merged into the
     plan branch and it holds nothing unpushed: no unpushed commits, no
     stash, and no modification to a tracked file. `--unattended` removes it
     (`git worktree remove <path>`, then `git branch -D plan-<slug>-s<N>` —
     `-D` because the squash merge means git never sees the branch as
     merged); interactively, **offer** the same removal and act on the
     answer. Either way, say which paths were removed.
   - **Anything else — hard stop, in both modes.** Unpushed commits, an
     unmerged branch, a stash, or a modified tracked file means the worktree
     may hold work git cannot recover. Report each path and exactly what is
     in it, say what would clear it, and refuse to close. Never `--force`,
     and never `git worktree prune` to tidy up. A carried-over row's worktree
     whose branch is unmerged but fully pushed is left in place and named,
     not a gate failure (*Partial close*, above).

   Untracked files alone do not decide this either way: they are reported as
   part of "what it holds", so a genuine leftover surfaces rather than
   vanishing, but they do not by themselves make a merged, fully-pushed
   worktree unsafe.

   **Other repositories (a multi-repository plan).** When `PLAN.md` has a
   non-empty `## Repositories` table, some stages lived in sibling clones
   `../<name>`, and the gate covers them too. Run
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/multi_repo_close.py" plan --slug <slug>`
   from the home clone. It checks every row's clone (present, a git
   repository, its `origin` the same repository as the row's URL), fetches
   each, and reads the ledger's `## Stage locations` record: a stage in
   flight there (branch, no PR), a recorded stage PR not merged, or any PR
   still open into a repository's `plan-<slug>` is listed under `blockers`
   and makes `ready` false. A `multi-repo: STOP ·` line — a missing clone,
   an `origin` that does not match (both URLs named), a `gh` lookup that
   failed — and `ready: false` are both gate failures, hard stops in both
   modes: report every line and end. A `gh` failure is never read as "no
   open PRs". The worktree rule above applies in each sibling clone as well
   (`git -C ../<name> worktree list`, stage worktrees
   `../<name>-<slug>-s<N>`). Keep the script's JSON: step 5 acts on its
   `repos` list. A plan without the table prints `{"multi": false}`, and
   nothing in this command changes for it.

   **Linked issues.** Once the gate has passed, read the optional `Issue:` line
   of every `.plan/stage-*.md` file (the `staged-rollout` skill's *Linking a
   stage to its issue* defines the format) — before step 4 can delete them —
   and print one list, `Linked issues:`, one row per stage that has one
   (`S<N> — <ref>`). A plan whose stages carry none prints nothing. Never
   comment on an issue or change its status from here (`/stage-run` already
   moved each one while its stage ran): the one effect is the line step 3
   writes into the final PR body. For a GitHub issue that is a closing
   keyword, which closes the issue only when a person merges that PR. When
   the list holds a Jira issue (an Atlassian `/browse/KEY-N` URL), add one
   line under it: *Jira issues are referenced, not closed: only GitHub closes
   an issue from a pull request, so move these tickets to done by hand after
   the merge.*

3. **First, the parked work.** `.plan/PARKED.md` holds the work the plan
   found and did not do, and, under `## Proposed issue set`, the issues the
   final review (`SF`) proposes for it. Nothing in it has been filed: no
   stage files an issue. This runs before the distill below, because the PR
   body shows where each entry went.

   When the plan has a `PARKED.md`, first run `python3
   "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/parked.py" repair
   --plan-dir .plan`. It moves any entry sitting under `## Proposed issue
   set` back to `## Entries`. When it moves some, commit the move on the plan
   branch and say how many; a moved entry that no proposed issue names gets
   one of its own in the pass below.

   - **Attended:** present the proposed set in **one pass**: each proposed
     issue's title, kind, the entries it absorbs, its shared cause and its
     links, then the `### Not proposed` lines. The person may drop, merge or
     reword proposals in that pass. Then hand the agreed set to
     `create-issue` as **one batch** (its *Batch mode*): a parent before its
     children, a child named to its parent as `@batch:<subfolder>`, a
     tracking issue for a later plan filed like any other issue. Its
     `Post all?` table is the person's yes; nothing is filed without it.
   - **Record where each entry went**, once the batch is done: fill every
     entry's `Went to:` line in `.plan/PARKED.md` — the link of the issue
     that absorbed it, `later plan: <plan>`, or `dropped because <reason>`
     (the person's reason, or the `### Not proposed` one). Commit it on the
     plan branch (e.g. `chore(plan): record where parked work went`) before
     the PR body is written. An entry whose `Went to:` line is already
     filled is never filed again, so a re-run after a stop picks up only the
     rest.
   - **Unattended:** file nothing and write no `Went to:` line. The PR body
     shows the set as *proposed, not applied*. In a `run: to-end` plan the
     driver has already queued the set for this repository, and the merge yes
     files it (*The run's final ask*, below): say so under that heading.
   - **No analysis to present.** A plan whose `## Proposed issue set` is
     empty, or that has no `PARKED.md` (scaffolded before it existed; its
     items sit under `SF`'s `closeout will list` heading), is walked flat:
     one proposed issue per entry, in the same single pass. Say so in one
     line. With no `PARKED.md`, record where each item went beside its line
     in `SF`'s notes block.
   - **No entries at all:** say so in one line and go on.

   **Then distill the story — dispatch a subagent.** `.plan/PLAN.md` and the full
   `.plan/LEDGER.md` are the largest material this command touches, and
   nothing after this step needs them once the PR body exists — so don't keep
   them resident. Dispatch a `sonnet` subagent (not a cheaper tier: turning
   the ledger's raw notes into a readable summary rather than a paste is a
   judgment call on register, the same call the issue-body contract makes for
   its plain-language section — a cheaper tier tends to paste, and the failure
   is only visible to someone who reads the source material it was built from,
   which is exactly the reader who no longer exists after closeout) carrying:
   - the paths to `.plan/PLAN.md` and `.plan/LEDGER.md`, and to a scratch
     copy of the **scaffold's** `PLAN.md` — the version in the plan branch's
     first commit that added it
     (`git log --diff-filter=A --format=%H plan-<slug> -- .plan/PLAN.md`,
     the last hash printed, then `git show <hash>:.plan/PLAN.md`), written by
     the parent so the subagent runs no git;
   - the path to `.plan/PARKED.md`, and the required body shape — what was
     built and why (from `PLAN.md`'s opening + frozen decisions), the
     stage-by-stage as-built summary (from the ledger notes), a **Kept
     decisions** section, a **Parked work** section, and the
     accepted-won't-fix items `SF` recorded, called out explicitly as
     follow-up work;
   - the rule for **Parked work**: list **every** entry under `## Entries`
     and show the mapping — a link for each one filed (grouped under the
     issue that absorbed it), the later plan or the drop reason its
     `Went to:` line gives, and the full write-up for each one not filed.
     When nothing was filed (unattended), show the proposed set under the
     heading *proposed, not applied*, each entry under the issue that would
     absorb it. A plan with no `PARKED.md` lists the items under `SF`'s
     `closeout will list` heading instead;
   - the rule for **Kept decisions**: copy the `#### Kept decisions` list from
     the `SF` notes block — every frozen decision with its outcome (drop,
     entry or ADR) and target path — line for line, never summarized, since
     it is the record of what survives `.plan/`. Keep its approval line. When
     that line says the list was applied unattended, open the section with
     one sentence saying so: *merging this PR approves these decisions; edit
     or revert any entry on this branch first if one is wrong.* When the `SF`
     notes carry no such list (a plan scaffolded before the decision triage
     existed), write the section as one line saying no decision triage ran;
   - the distinct linked issues from step 2, and the rule for closing them:
     one `Closes <ref>` line per GitHub issue, near the top of the body, with
     an issue URL rewritten as `owner/repo#N`. A Jira issue always gets
     `Refs <url>`, its URL kept as it is: a pull request cannot close a Jira
     ticket, so `Closes` would promise something the merge does not do.
     GitHub closes an issue only from
     a PR into the default branch, which this final PR always targets, and
     only on a closing keyword such as `Closes` — "Implements #N" or a bare
     reference leaves the issue open after the merge. In a multi-repository
     plan each repository's PR carries only its own `closes` lines from step
     2's JSON, home's included; the rules here hold for all of them. An issue
     gets
     `Refs <ref>` instead, so the merge does not close it, when the `SF`
     notes record it as not met or only partly delivered, or when
     `PROGRAMME.md` still lists a plan other than this one: a programme's
     issue closes with its last plan. Open the lines with one
     sentence: *merging this PR closes these issues; change a line to
     `Refs` first if one is not fully delivered.* When any line is a Jira
     `Refs`, add: *Jira tickets are not closed by this merge; move them to
     done by hand.* No linked issues means no such lines;
   - a **`## Lessons`** section, built by the `staged-rollout` skill's
     *Lessons at close* — its fixed layout, its evidence (the scaffold's
     `PLAN.md` against the final one, the `Added by` lines and their referee
     verdicts, skipped and blocked stages, unverified rows, `SF`'s fixes,
     the `### For the closeout Lessons` lines in `.plan/PARKED.md` (causes
     of parked work that lie in the plan's own shape),
     and the usage report below: the stages whose actual hours fell outside
     their estimate range, and the plan's actual total against its
     estimate), three to six lines in all, and its tone rule: blunt, no praise, every
     line an action backed by evidence;
   - the instruction not to just paste the raw files, but to summarize them
     into a readable PR description;
   - the **usage report**, which you run here before dispatching, because it
     reads `.plan/` and step 4 may delete it:
     `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/estimates.py" report --plan-dir .plan`
     (here and below, `python` where that is the interpreter's name, Windows).
     It goes in the body as its own **Usage** section, verbatim: estimates
     against actual time and tokens, per stage and for the plan. A plan with
     no `estimate` column (scaffolded before estimates existed) makes the
     script refuse; the section then says in one line that the plan carried
     no estimates.

   **The run review goes in as it stands.** When `.plan/RUN-REVIEW.md`
   exists (a `run: to-end` plan, D-7), run the token scan over it first —
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/plan_run_local.py" scan .plan/RUN-REVIEW.md`
   — and on a `fail` line stop and name the formats, in every mode (D-16).
   On `pass`, copy the file into the body yourself, after the subagent's
   text, under a `## Run review` heading, verbatim and in the file's own
   order: blockers, what was built, what was not verified, defaults taken,
   side-by-side decisions, queued posts, review findings. The subagent never
   summarizes it. A plan **partially closed** (step 2) opens the body, before
   everything else, with a `## Partially closed` section: one line per
   carried-over row — blocked rows first, then critical, then not run — each
   with the reason its Result cell gives and where to look (its parked
   entry, its open PR or its `.plan/BLOCKED.md` section).

   The subagent returns **PR body text only** — it must not write files, run
   git, or call `gh`. Every write stays here in the parent: the `.plan/`
   cleanup commit (step 4), the branch push and the final PR proposal
   (step 5). Only dispatch after step 2's gate has passed — a gate failure is
   a decision that cannot leave this session.

4. **Clean up `.plan/`.** A multi-repository plan first opens the other
   repositories' PRs (step 5's *Other repositories*), before this cleanup:
   their links go into the home ledger, and a partial result leaves `.plan/`
   in place for a re-run. Clean up only once every repository the script
   listed has its PR open or merged, or reads `no-changes`.

   Read the **`plan-dir`** entry on `PLAN.md`'s plan
   flags line, under the stage index — `delete` or `keep`, and an absent
   entry (or an absent flags line) reads as `delete`. That value is the
   plan's declared answer: delete `.plan/` as the last commit on the plan
   branch (nothing is lost — the full plan history remains in git and the
   final PR shows the removal), or keep it, for a project where the plan
   doubles as documentation. Offer the user the choice with that value as the
   recommendation, and act on their answer. Either way it is its own commit,
   and it waits for the user's OK, same as any other change:

   - **delete:** conventional message, e.g. `chore(plan): remove .plan/ at
     closeout`.
   - **keep:** move the folder to `docs/plans/<slug>/` (`<slug>` from the plan
     branch `plan-<slug>`), so the next plan branched from the default branch
     does not inherit it: `mkdir -p docs/plans`, then
     `git mv .plan docs/plans/<slug>`, committed as e.g. `chore(plan): keep this
     plan at docs/plans/<slug>/`. The final PR shows the move. If
     `docs/plans/<slug>` already exists, do not run the move (`git mv` would nest
     the folder inside it): attended, ask for another name; unattended, stop
     and report it. Nothing reads `docs/plans/`. Read anything a later step still
     needs from `PLAN.md` at its new path.

   **Unattended:** apply the flag without asking, and commit without waiting
   for an OK — declaring the flag *is* the OK, exactly as `merge: auto` is
   for a stage PR.

   **Programme index.** When `PROGRAMME.md` exists at the repository root
   (`skills/staged-rollout/references/programme-format.md`), remove **this
   plan's line** — the one whose pointer is `plan-<slug>` — in its own commit
   on the plan branch (e.g. `chore(plan): remove this plan from PROGRAMME.md`),
   so the final PR carries the removal. If that was the last line, remove the
   file instead. No file means no programme: do nothing. A file with no line
   for this plan is reported and left unchanged. This runs whatever `plan-dir`
   says, and unattended it needs no OK: it is bookkeeping, not a choice.

5. **Propose the final PR.** Push the plan branch, then propose the PR from it
   to `main` using the distilled body from step 3 (opened, once the user
   agrees, the way the unattended paragraph below names: the adapter's
   `pr-create`). Unlike the per-stage PRs
   (which are squash-merged), this final PR is merged by the method recorded
   in the **`final-merge`** entry on `PLAN.md`'s plan flags line: `merge` (a
   **normal, non-squash merge**, so each stage's squashed commit lands on
   `main` as its own distinct commit and the as-built history survives),
   `squash` (the repository settings allow no merge commit, so the PR lands as
   one commit and the stage history stays in the merged stage PRs),
   `squash-rule` (the settings allow a merge commit but the default branch's
   rule restricts it to squash, so a normal merge needs the rule's bypass), or
   `unchecked`. An absent entry, or an absent flags line, reads as `unchecked`,
   which is the normal merge with a note that the repository's allowed methods
   were not checked. **Say the method in the PR body, in its own line near the
   top**, using the sentence `scripts/final_merge.py line --method <value>`
   (in the `staged-rollout` skill) prints for the recorded value — never worded
   by hand. Under `squash-rule`, follow that sentence with the exact command
   `gh pr merge <PR> --merge --delete-branch --admin`, with the real PR number,
   worded as what a person holding the rule's bypass can try; GitHub refuses it
   for anyone else. The session never runs it, and the body does not say the
   flag exercises a bypass unless it was run against a real repository. The merge is performed by a person using whatever the repo's
   default merge button offers, and under `merge` a default of "Squash and
   merge" silently discards the per-stage history while still producing a
   merged PR that looks correct. The body is the last place that can warn them.
   Do not re-read the repository's settings here: the recorded value is the
   plan's decision, and a settings change since bootstrap is the person's to
   weigh at merge. Wait for
   the user to review and merge — never merge into `main` unilaterally. The plan's `merge` flag does not
   apply here: it governs stage PRs only, and closeout never reads it —
   `plan-dir` and `final-merge` are the only plan flags closeout does read.

   **A PR from this branch may already be open** — closeout run twice, or a
   stop part-way through a previous pass. Check first (`gh pr list --head
   plan-<slug> --state open`) and report the existing URL rather than trying
   to create a second one; update its body from step 3's distillation if it
   is out of date.

   **Unattended:** open the PR rather than offering to — an open PR is what
   the operator is coming back to, and opening it changes nothing on `main`.
   Pin the base explicitly (`--base main`, or the repo's actual default
   branch) rather than relying on `gh`'s default, and open it with the
   adapter's `pr-create` — `python3 "${CLAUDE_PLUGIN_ROOT}/tickets/scripts/github_adapter.py"
   pr-create --repo <owner/name> --base main --head plan-<slug> --title
   "<title>" --body-file <file> --confirm` — not `gh pr create --body-file`,
   which corrupts non-ASCII text on native Windows and which the
   `gh-body-guard` hook denies. It posts the body as ASCII-escaped JSON and
   reads the title, base, head and body back (`VERIFIED` or `FAILED`). Run it
   without `--confirm` first to see the payload. Then **stop**:
   merging it is the human gate that survives every mode, and no flag,
   argument or runner may take it. Print the PR URL in the end announcement
   so an unattended runner's notification carries it.

   **The run's final ask (a `run: to-end` run that completed).** This is
   asked by the `/plan-run-local` orchestrator after the closeout the driver
   started has opened the PRs — never by a closeout session, which stops
   above. Read the asks:
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/run_review.py" asks --state-dir <state folder> --plan <PLAN.md>`
   — the state folder is the driver's status-file folder,
   `<git dir>/plan-run-local/<slug>/`, and `<PLAN.md>` is the copy the driver
   saved there before closeout, `<state folder>/PLAN.md`, since closeout may
   have removed `.plan/`. It prints one ask per
   repository — the `## Repositories` rows in order, this repository (`home`)
   last — each with its `final_merge` method and the **full text** of every
   queued post for it; a stopped run prints none, and then nothing is asked.
   Run it from this repository's clone (or pass `--repo <clone>`): it also
   compares each final PR with its default branch and lists, in
   `instruction_files`, every `CLAUDE.md` and `AGENTS.md` the PR changes.
   Ask in that order, **one `AskUserQuestion` per repository**, header
   `Merge?`, with exactly two answers: `merge and post as listed` and `don't
   merge`. Before each dialog, in its own text turn, show that repository's
   PR URL (`gh pr list --head plan-<slug> --state open`, with `--repo` for
   another repository), the PR's change description, the sentence
   `final_merge.py line` prints for its method, and every queued post in
   full (op, target, text), or "no queued posts". In the same text, the agent
   instructions:
   - `instruction_files` lists files: name every one, and say that merging
     changes the instructions agents follow in that repository. For one with a
     `through`, say it is a link and name the file that changed
     ("`AGENTS.md`, a link to `docs/agents.md`, which changed").
   - `instruction_files_error` is not empty: say that nobody could check
     whether this PR changes a `CLAUDE.md` or an `AGENTS.md`, give the reason,
     and suggest a look at the PR's changed files before answering.
   - An empty list and no error: say nothing about these files.

   Nothing else is asked at the end of a run.
   - **`merge and post as listed`:** merge that PR by its method — a normal
     merge (`--merge --delete-branch`) for `merge` and `unchecked`, a squash
     (`--squash --delete-branch`) for `squash` and `squash-rule` — as its own
     command, where the person's own rules may prompt again. Only once it has
     merged, run the queue executor for that repository:
     `run_review.py post --state-dir <state folder> --plan <PLAN.md> --yes <repo>`
     shows what it will post; the same with `--confirm` posts each item
     once, without the run marker, and records it in `posted.jsonl`. A
     failed item is reported with its reason, never retried; a refused merge
     posts nothing for that repository. A session of the run itself,
     closeout included, is refused `--confirm`.
     The `create-issues` item is the plan's proposed issue set, for this
     repository only: the ask shows each new issue's title and body as they
     will be filed, and the executor files them, links them and fills each
     entry's `Went to:` line in `<state folder>/PARKED.md`. Report every
     result with its link. Running the same command again files only what is
     left, never one twice. Nothing is filed while the person's
     `guard_tracker_creates` setting is on; file the set with `create-issue`
     then, as for an issue the review says belongs to another repository.
   - **`don't merge`:** merge nothing and post nothing for that repository.
     Its queue stays in the state folder, outside `.plan/`, for a later
     `post` after a later merge.

   **Other repositories (a multi-repository plan).** One plan→default-branch
   PR per touched repository, in the `repos` order step 2's script printed —
   the `## Repositories` rows in order, the home repository last. These run
   before step 4's cleanup; the home PR above runs after it, last. For each
   row, by its `action`:

   - **`no-changes`** — its `plan-<slug>` is not ahead of its default
     branch. No PR; report it as "no changes, no PR".
   - **`merged`** — its PR merged on an earlier pass. Skip it and name the PR.
   - **`reuse`** — its PR is already open (`pr`). Report the URL; never open a
     second one.
   - **`open`** — open it from that sibling clone's `plan-<slug>` into its
     `default`, with the adapter's `pr-create` as above (`--repo` the row's
     `owner/name`, `--base <default>`, `--head plan-<slug>`) and a short body:
     what this plan changed in that repository, the row's `closes` lines (by
     step 3's `Closes` or `Refs` rule), a link to the home
     repository's plan branch, and the merge-method line
     `final_merge.py line --method <final_merge>` prints for that row's own
     `final-merge`, never home's. Step 2 already compared the clone's
     `origin` with the row URL; push nothing to that clone (bootstrap pushed
     `plan-<slug>` and the stage PRs moved it). Attended, show the list of
     PRs to open and open them on one OK; unattended, open them.

   Record each new PR's link in the home ledger, right after it opens:
   `multi_repo_close.py record --slug <slug> --repo <name> --pr <url>` checks
   it is that repository's PR from `plan-<slug>` into its default branch and
   writes the row to `## Closeout PRs`. Commit `.plan/LEDGER.md` on the home
   `plan-<slug>` once the round is done (bookkeeping: unattended needs no
   OK). If a PR fails to open, stop the round there, commit the links that
   did land, skip step 4, and report the partial state: a re-run of
   `/plan-close` skips the merged, reuses the open and opens the rest. The
   home PR's body lists every other repository's PR with its state, in the
   same order, and says the merges go in that order, home last.

   **Each merge is its own yes**, one repository at a time, using that
   repository's `final-merge` method. This command merges none of them, in
   any mode. Cross-repository merges are not atomic, and the rule is
   forward-only: a merged PR is never reverted to match a repository that
   failed; fix forward with a new PR in the repository that needs it.

6. **End announcement.** State explicitly: the plan is **closed**, the final
   PR has been proposed (or opened, if the user acted on it during this
   session, or always under `--unattended`) with its URL, which worktrees
   were removed, which `.plan/` decision was applied (deleted, or kept and
   moved to `docs/plans/<slug>/`), the usage report's
   three totals (estimate, actual, tokens) from step 3, the parked work from
   step 3 (how many issues were filed, or that the set is proposed, not
   applied), the linked issues from
   step 2 (when any), and that there is
   nothing left to run **except the merge, which is the user's** — plus, when
   a linked issue is on Jira, moving each such ticket to done after the merge,
   because the PR's `Refs` line does not close it.

   A multi-repository plan's announcement carries one row per repository, in
   the `repos` order with home last: its PR URL and state (opened, reused,
   merged earlier) or "no changes, no PR", and its merge method. A partial
   state is named as one: which repositories have a PR and which do not, and
   why. The announcement ends with the next command — `/plan-close` again
   when a PR is missing, otherwise "merge the PRs in this order, each on its
   own yes" — and the forward-only rule: a merged PR is not reverted to match
   another repository; a fix goes forward as a new PR.

   **Lessons.** Print the `## Lessons` section from step 3's body in the chat,
   exactly as it stands in the PR body, after the announcement and set apart
   from it — it is the part of closeout meant to change what the user does
   next. Then, attended, offer each *For the plugin* line as an issue in the
   plugin's own repository (the `repository` in its `plugin.json`), drafted
   through `create-issue` and scrubbed of every project detail — names,
   hosts, paths, private issue numbers — and file one only after the user's
   yes. Unattended, print the section and file nothing.

   When a
   programme file remains after step 4, **offer to plan the next plan**: name
   its first line and give the command
   `/plan-staged-rollout:plan-stages <that outcome>`, to be run from `main`
   once the final PR is merged. Unattended, print the same line and offer
   nothing. Then stop.

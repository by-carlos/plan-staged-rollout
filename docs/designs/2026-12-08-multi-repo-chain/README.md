# Multi-repository plans (#382) — chain of sessions

Issue #382 asks for one staged-rollout plan, kept in a home repository, to
send each stage to the repository it changes. The design narrative is
`docs/designs/2026-12-08-kept-plans-and-multi-repo.md` (Decisions 2 and 3).

The work is below the plan line (about 10 sessions), so it runs as a **chain
of sessions with handoffs**, not as a staged-rollout plan. Each link is one
session working one brief in this folder, in order. The briefs came from a
reviewed plan scaffold: four review lenses ran, and their 20 findings are
already applied to the briefs and the decisions below.

## Chain rules

- **One branch.** Every link works on `feat/multi-repo` (cut from `main`)
  in the main clone, with no worktree, no per-link branch and no per-link PR.
  Commit in logical units and push after each one. The final link opens the
  only PR, `feat/multi-repo` → `main`.
- **Order, one link at a time** (they share the branch):

  | Link | Brief | Needs | Model / effort | Estimate |
  |---|---|---|---|---|
  | S0 | `link-0-repos-format.md` | — | Opus / high | 0.8–1.5h |
  | S1 | `link-1-stage-location.md` | S0 | Opus / medium | 0.8–1.5h |
  | S2 | `link-2-closeout-cloud.md` | S0, S1 | Opus / medium | 0.8–1.1h |
  | S3 | `link-3-stage-protocol.md` | S0, S1 | Opus / high | 1.1–1.5h |
  | S4 | `link-4-local-runner.md` | S1 | Opus / high | 0.8–1.5h |
  | S5 | `link-5-carry-decisions.md` | S0–S4 | Sonnet / medium | 0.2–0.4h |
  | SF | `link-f-review.md` | S0–S5 | Opus / medium | 0.4–0.8h |

  S2, S3 and S4 can go in any order after S1.
- **Start of a link:** `git switch feat/multi-repo && git pull --ff-only`,
  then read this file, the link's brief and the Progress log notes of every
  earlier link.
- **No questions mid-chain** (D-16). A link that hits something only the
  operator can decide records it under its Progress log notes as
  "left for the final link" and carries on with the rest of its brief. A
  blocker that stops the whole link is recorded the same way, and the link
  stops there.
- **Finish of a link:** its Acceptance passes
  (`python3 scripts/validate_plugin.py` and
  `python3 -m pytest skills/staged-rollout/tests -q` at least); its
  `CHANGELOG.md` entry is under `## [Unreleased]` with no version bump (D-13);
  it adds its row and notes to the Progress log (what it built and what
  later links need to know, nothing else); everything is committed with
  Conventional Commits and pushed. Then it offers a handoff with a handoff
  skill, whose next step is the next link's brief.
- **Amending a decision:** edit it below, in the same commit as the change
  that forces it, and say so in the link's notes.

## Requirements

- **Outcome:** One plan, kept in a home repository, sends each stage to the
  repository it changes, while its progress record stays at home. A plan that
  touches only one repository works exactly as today.
- **Day to day:** The operator keeps plans in a coordination repository and
  the other repositories' clones sit beside it on the same machine as sibling
  folders. Stages run from the desktop app or the local runner
  (`/plan-run-local`); every stage starts from the home clone. At the end,
  each repository gets its own pull request into `main`, and each merge waits
  for a person's yes.
- **Constraints, ranked:** (1) a plan with no `repos` table behaves exactly as
  today; (2) nothing merges into any repository's `main` without a person's
  yes; (3) where an active plan lives (`.plan/` at the root of its plan
  branch) does not change; (4) no cloud support for multi-repository plans —
  `/plan-run-cloud` refuses them with a clear message; (5) if issue #382's AI
  prompt and its description disagree, stop and ask.
- **Out of scope:** cloud runs of multi-repository plans; cloning a missing
  repository or a per-machine map of clone paths; several active plans on one
  branch; atomic merges across repositories; kept plans (shipped in #383).
- **Done, as checks:**
  1. `python3 scripts/validate_plugin.py` and `python3 -m pytest
     skills/staged-rollout/tests -q` pass after every stage.
  2. The existing single-repository test fixtures pass without being edited
     (`git diff main -- skills/staged-rollout/tests/fixtures` shows no change
     to existing fixture files).
  3. A test shows `/plan-run-cloud`'s refusal logic rejecting a plan whose
     `repos` table is not empty.
  4. A test shows the closeout logic producing one plan→`main` PR per touched
     repository, in `repos` row order with home last, and merging none of
     them.
  5. A scripted test with two local repositories (each with a local bare
     remote; PR creation stubbed) runs one stage of the `examples/`
     multi-repository plan and shows: the stage worktree comes from the
     sibling clone `../<name>`; its branch `plan-<slug>-s<N>` is cut from that
     repository's `plan-<slug>`; the home ledger records repository, branch
     and PR link; the stage evidence is committed on the home `plan-<slug>`.
  6. The plan's review stage (SF) checks that each final PR merges on its

## Frozen decisions

In force for every link. "Stage" below means a stage of the multi-repository
*feature* being built, not a link of this chain.

- **D-1 — Home repository** *(Decided — issue #382 / design D2)*. The plan,
  ledger and every `.plan/` write live in the home repository on
  `plan-<slug>`.
- **D-2 — `repos` table** *(Decided — #382)*. `PLAN.md` gains a `repos`
  table: name, remote URL, `final-merge` type. It lists the OTHER
  repositories only; home keeps its `final-merge` on the plan flags line.
  Empty or absent table = single-repository plan, behaviour unchanged. The
  row's URL **identifies** the repository; it is never a push target on its
  own. Parsing and validating the table lives in one shared module (D-17):
  a strict name regex (one safe path segment, no `/`, `\`, `:`, `..`, leading
  `-` or `.`), a child-of-parent path check, and "the `repo` cell must name a
  row" — the validator and every reader call it. A URL carrying userinfo
  (`user:token@`) is rejected, and bootstrap strips it from the URL it reads
  from `origin`. Adding a `repos` row after bootstrap is attended-only: no
  stage and no unattended runner adds one.
- **D-3 — `repo` column** *(Decided — #382)*. The stage index gains a `repo`
  column, added LAST (after `estimate`), because positional readers
  (`renumber_stages.py` `parse_index`, `plan_run_local.py`, the session-start
  hook) read columns by position. Empty means home. A non-empty value must
  name a row of the `repos` table.
- **D-4 — Sibling clone rule** *(Decided — #382)*. A stage in repository X
  makes its worktree from the clone at `../<name>` (relative to the home
  clone); a missing clone stops the stage and names the path. The `origin`
  of `../<name>` is compared with the row URL at bootstrap, at stage start
  and at closeout, and a mismatch stops with both values named. X's
  `plan-<slug>` is created only by bootstrap (attended), never by a stage.
  A stage fetches X and cuts its branch `plan-<slug>-s<N>` from
  `origin/plan-<slug>` (stopping if the local branch has diverged); its PR
  targets X's `plan-<slug>`. Worktree path `../<name>-<slug>-s<N>`
  (`-redo-<K>` for a redo), so two plans with a stage in X never collide.
  The runner checks every `repo` row at start — clone present, a git
  repository, `origin` URL matching, `origin/plan-<slug>` present — and
  reports all problems at once.
- **D-5 — Where a stage lives** *(Decided — #382)*. When a stage starts it
  records in the home ledger the repository and branch; the PR link is added
  at finish, when the PR opens ("branch, no PR" means in flight). The checks
  that today look for stage branches in the home repository —
  `plan_run_local.py` stage heads, the preflight reconcile and heal of a
  merged stage to `done`, the dependency gate, worktree teardown,
  `renumber_stages.py`'s live-stage check and `/plan-close`'s open-PR gate —
  read that record instead. A record is validated before use: the repo is a
  `repos` row; the branch matches `plan-<slug>-s<N>(-redo-<K>)?`; the PR's
  owner, repo, base and head match; refs are passed to git as
  `refs/heads/<branch>` or after `--`. With no record and a non-empty `repo`,
  the check looks for the branch in `../<name>` (local and origin) and
  resumes it. A PR lookup that is unreachable or unauthorised is a stop
  naming the repo and the call, never read as merged or not merged.
- **D-6 — Evidence at home** *(Decided — #382)*. Stage evidence (notes,
  actual hours, artifacts check, blocked entries) is committed directly on
  the home `plan-<slug>`, and so is every other ledger write for a stage that
  lives in repository X (start record, PR link, `done`, blocks). This is an
  exception to "evidence is committed on the stage branch" and is recorded in
  `DECISIONS.md` by S5.
- **D-7 — Closeout per repository** *(Decided — #382)*. `/plan-close` opens
  one plan→`main` PR per touched repository, listed in `repos` row order with
  home last; each merge is its own yes using that repository's `final-merge`
  type; a partial state is named in the report. It never merges on its own.
  "Touched" means X's `plan-<slug>` is ahead of its default branch; a listed
  repository that is not touched is reported "no changes, no PR". Closeout is
  re-runnable: it skips a repository whose PR merged, reuses one already
  open, records each PR link in the home ledger, and ends its report with the
  next command and the forward-only rule.
- **D-8 — One plan per clone** *(Decided — #382 / design D3)*. The plan is
  chosen by the checked-out branch. `/stage-run` asks when several `plan-*`
  branches exist and none is checked out; `/plan-run-local` stops and names
  them; `/plan-run-cloud` gains `--plan <slug>`. The session-start hook keeps
  its #304 behaviour.
- **D-9 — Cloud refusal** *(Decided — #382)*. `/plan-run-cloud` refuses a
  plan whose `repos` table is not empty, with a clear message.
- **D-10 — Decisions record** *(Decided)*. The repo already keeps
  `DECISIONS.md` at its root (decisions-format 1); the plan's lasting
  decisions go there. No parallel list.
- **D-11 — Closing order** *(Decided — reversible)*. The order of rows in the
  `repos` table is the dependency/closing order; home is always last.
- **D-12 — Per-repository final-merge lookup** *(Decided — reversible)*.
  `/plan-stages` reads each listed repository's final-merge method with the
  existing `scripts/final_merge.py`, the same way it does for home.
- **D-13 — Changelog** *(Decided — repo rule)*. Every stage adds its entry
  under `## [Unreleased]` in `CHANGELOG.md`; no version bump, no versioned
  heading.
- **D-14 — Ledger record format** *(Decided — S1)*. The record is a
  `## Stage locations` section of `LEDGER.md`, between `## Status` and
  `## Notes`, holding a table `| Stage | Repo | Branch | PR |`: one row per
  stage outside home, keyed by the bare stage ID, updated in place (a redo
  replaces the branch), `—` in PR while in flight. A home stage has no row;
  an absent section means no stage lives elsewhere. Only `multi_repo.py`
  writes it (`start`, `record-pr`). The ledger table's existing columns are
  unchanged, and the section is never under `## Status` (the four ledger
  readers — the session-start hook, `plan_run_local.py`,
  `renumber_stages.py` and `ledger_slice.py` — read only that section as
  status; `ledger_slice.py` prints this one in its plan-wide part).
- **D-18 — Closeout record and script** *(Decided — S2)*. Closeout's PR
  links go in a `## Closeout PRs` section of the home `LEDGER.md`, after
  `## Stage locations` and before `## Notes`, holding `| Repo | PR |`: one
  row per OTHER repository whose plan→default PR opened (the home PR is the
  one from the plan branch and has no row). The decisions live in
  `scripts/multi_repo_close.py` (`plan`, `record`, `cloud-check`,
  `pick-plan`), which imports `multi_repo.py` and never merges or opens a PR.
  The other repositories' PRs open **before** `/plan-close` step 4's
  `.plan/` cleanup, so a partial round leaves the ledger in place for a
  re-run; the home PR opens last, after cleanup.
- **D-17 — One shared multi-repository module** *(Decided — review F1, F2)*.
  `skills/staged-rollout/scripts/multi_repo.py` holds the `repos` table
  parser and validator (S0 creates the parser, S1 extends it) and the
  X-stage start: fetch, clone and `origin` check, worktree, branch, ledger
  record. S3's protocol and `/stage-run` and S4's runner call it, and S3's
  end-to-end test runs it. The runner also passes the sibling paths to the
  stage session (for example `--add-dir`), and its events line, status row
  and halt text name the repo (and branch or PR) for a stage outside home.
- **D-15 — Starting state** *(Decided)*. The plan changes existing code with
  checks. Commands:
  - `python3 scripts/validate_plugin.py`
  - `python3 -m unittest discover -s tickets/tests`
  - `python3 -m unittest discover -s tickets/scripts/tests`
  - `python3 -m unittest discover -s skills/staged-rollout/tests`
  - `python3 -m pytest skills/staged-rollout/tests -q`
- **D-16 — Gating** *(Decided — user confirmed)*. Every question and approval
  point is at the start (already settled) or in the final link (one batch,
  then the merge); links S0–S5 run without asking, and the end-to-end check
  is a scripted local test, so no link needs a person, a GitHub test
  repository or a specific machine.

## Progress log

| Link | Status | Commit | Checks | Date |
|---|---|---|---|---|
| S0 | done | 3d92f6e, bbe8e46 | validate OK · pytest 310 passed · fixtures unchanged | 2026-12-08 |
| S1 | done | b3bda31 | validate OK · pytest 357 passed · fixtures unchanged | 2026-12-08 |
| S2 | done | 9d3b3d9 | validate OK · pytest 373 passed · fixtures unchanged | 2026-12-08 |
| S3 | done | 1b775d2 | validate OK · pytest 380 passed · fixtures unchanged | 2026-12-08 |
| S4 | done | a15ed68 | validate OK · pytest 394 passed · fixtures unchanged | 2026-12-08 |
| S5 | done | 8d39287 | validate OK · pytest 394 passed · fixtures unchanged | 2026-12-08 |
| SF | todo | — | — | — |

### Notes

<!-- One `#### S<N>` block per link, appended at its finish. -->

#### Starting state

Run on `a79e103` (`feat/multi-repo` before S0), 2026-12-08. Nothing failed.

| Command | Result | Output tail |
|---|---|---|
| `python3 scripts/validate_plugin.py` | pass | `validate-plugin: OK` |
| `python3 -m unittest discover -s tickets/tests` | pass | `Ran 218 tests in 3.237s` / `OK` |
| `python3 -m unittest discover -s tickets/scripts/tests` | pass | `Ran 87 tests in 1.761s` / `OK` |
| `python3 -m unittest discover -s skills/staged-rollout/tests` | pass | `Ran 295 tests in 57.309s` / `OK` |
| `python3 -m pytest skills/staged-rollout/tests -q` | pass | `295 passed in 58.62s` |

#### S0

Built:

- `PLAN.md` template: a `## Repositories` section (`repo | url |
  final-merge`) placed just before `## Stage index & dependencies`, and a
  trailing `repo` index column, with its flag-value text.
- `skills/staged-rollout/scripts/multi_repo.py` (D-17, parser part):
  `parse_repos(text)` → `[{name, url, final_merge}]` (absent table = `[]`,
  raises `PlanFormatError`), `stage_repos(text)` → `{stage id: repo or ""}`,
  `validate_plan(text, home=None)` → list of problems, `check_name`,
  `sibling_path(home, name)` (child-of-parent check), `has_userinfo`,
  `strip_userinfo`. CLI: `validate <PLAN.md> [--home <clone>]`,
  `repos <PLAN.md>` (JSON), `strip-userinfo <url>`. An empty `final-merge`
  cell reads as `unchecked`; scp-style `git@host:path` counts as userinfo.
- `scripts/validate_plugin.py` imports the module and runs `validate_plan`
  on every tracked `examples/**/.plan/PLAN.md`.
- `examples/multi-repo/.plan/` — home `notify-hub`, one row
  `notify-client` (placeholder `.invalid` URL, `final-merge: squash`); S0 is
  in `notify-client`, S1 and SF at home; full stage files and a ledger, so
  S3's end-to-end test can run its S0. Listed in `examples/README.md`.
- `commands/plan-stages.md`: step 5 gains the `repos` table bootstrap
  (sibling clone required, `origin` read and userinfo stripped, URL
  compared, per-repo `final_merge.py`); step 9 creates and pushes
  `plan-<slug>` in each sibling clone under the same commit OK.
- Tests: `skills/staged-rollout/tests/test_multi_repo_format.py` (15).

For later links:

- The three positional readers needed **no code change**: `renumber_stages.py`
  and the session-start hook read by position and ignore extra cells;
  `plan_run_local.py` maps cells by header name, so its row dicts now carry a
  `repo` key it does not yet use (S4 can read `row.get("repo")`).
- `multi_repo.py` has the parser only; S1 adds the X-stage start (fetch,
  `origin` check, worktree, branch, ledger record) to the same module.
- The validator checks example plans only, not the template (its cells are
  placeholders).
- Nothing left for the final link.

#### S1

Built:

- D-14 decided: `## Stage locations` in `LEDGER.md`, between `## Status`
  and `## Notes`, table `| Stage | Repo | Branch | PR |`, one row per stage
  outside home, `—` in PR while in flight. Documented in
  `references/templates/LEDGER.md` (the template says to delete the section
  from a single-repository plan).
- `multi_repo.py` (D-17, location part): `parse_records`, `write_record`
  (creates the section before `## Notes` when absent, replaces a row in
  place), `check_record` (repo is a row and equals the index cell; branch
  matches `plan-<slug>-s<N>(-redo-<K>)?`; PR link host/owner/repo match the
  row URL), `check_pr_link`, `pr_state` (`gh pr view <url> --json ...`;
  checks base `plan-<slug>`, head = branch, head owner; a failed or missing
  `gh` is a `StageStop` naming repo and call), `locate` (record, else the
  branch in `../<name>` local or origin, highest redo; `None` for a home
  stage), `find_branch`, `check_clone`, `same_remote`, `home_clone`,
  `start_stage`, `record_pr`. All raise `StageStop`. CLI: `start`, `locate`,
  `record-pr` (`--home`, `--slug`, `--stage`; `start --redo K`), JSON out,
  exit 1 with `multi-repo: STOP · <reason>`.
- `start_stage(home, slug, sid, redo=None)` reads `home/.plan/PLAN.md` and
  `LEDGER.md` and writes the ledger file only; **the caller commits it on
  the home `plan-<slug>`** (D-6). It cuts the branch with `--no-track` (no
  upstream, so the stage branch never tracks `plan-<slug>`), resumes an
  existing branch (local, origin-only or an existing worktree), and stops on
  a diverged local `plan-<slug>`, a mismatched `origin`, a missing clone or
  a missing `origin/plan-<slug>`.
- `plan_run_local.py`: `stage_clone()` picks the clone a stage's branches
  live in (record, then `repo` cell, then home); `start()` uses it for
  `stage_heads` and halts with the new `STATUS: stage-location` (row added
  to `docs/reference.md`) on a bad record or clone. `parse_index` adds a
  `repo` key **only for a stage outside home**, so existing exact-dict tests
  stay unedited.
- `renumber_stages.py`: `located_stage_ids()` adds stages with a record, or
  with a branch in the sibling clone, to the started set; no git call for a
  plan without `## Repositories`; it resolves the main clone with
  `home_clone()`, so it works from a stage worktree.
- Tests: `skills/staged-rollout/tests/test_stage_location.py` (47), with two
  local repos and bare remotes.

For later links:

- `hooks/session-start` and `ledger_slice.py` needed **no change**: both
  read only `## Status` as status; `ledger_slice.py` prints the location
  section in its plan-wide part, so every stage session sees all rows.
- S3: the preflight heal, dependency gate and teardown are prose only, so
  their wording is yours; call `multi_repo.py locate` / `pr_state` for a
  stage outside home, `start` at stage start and `record-pr` when the PR
  opens, then commit `.plan/LEDGER.md` on the home `plan-<slug>`.
- S2: `pr_state` and `check_pr_link` validate a stage PR; the closeout's
  plan→`main` PRs need their own base/head check (base is the default
  branch, head `plan-<slug>`), not `pr_state` as is.
- S4: the runner reads the record for stage heads only; the events line,
  status row, halt text and `--add-dir` are yours. `stage["repo"]` exists
  only for a stage outside home (`stage.get("repo", "")`).
- `pr_state` needs a hosted https row URL (`repo_slug`) to check a PR, so a
  local-path URL cannot have its PR checked; the S3 end-to-end test stubs PR
  creation, as planned.
- Nothing left for the final link.

#### S2

Built:

- D-18 decided (added above): `## Closeout PRs` in `LEDGER.md`
  (`| Repo | PR |`, other repositories only) and the new
  `skills/staged-rollout/scripts/multi_repo_close.py`:
  `closeout_plan(home, slug, run, fetch)` → `{multi, ready, blockers,
  repos}`; every `repos` row in order with an `action` (`no-changes`,
  `open`, `reuse`, `merged`), then home last (`action: home`, its
  `final_merge` from the plan flags line). It checks every clone first and
  names all clone/`origin` problems in one `StageStop`; `stage_blockers`
  reads `## Stage locations` (in flight, stage PR not merged via `pr_state`)
  and `gh pr list --base plan-<slug> --state open` per repository.
  `closeout_pr_state` is the plan→default check (base = the clone's
  default branch, head `plan-<slug>`, head owner). `default_branch` reads
  `origin/HEAD`, else `git ls-remote --symref origin HEAD`. `record_closeout`
  validates a link and writes its row (the caller commits it). Also
  `cloud_refusal(plan_text)` and `pick_plan(branches, plan)`. CLI: `plan`,
  `record`, `cloud-check`, `pick-plan`; stops exit 1 with
  `multi-repo: STOP ·`.
- `commands/plan-close.md`: step 2 runs `plan` as part of the gate (STOP or
  `ready: false` is a hard stop in both modes; worktree rule per sibling
  clone); step 4 opens the other repositories' PRs first; step 5's *Other
  repositories* acts per `action`, records links, stops a round on a failed
  PR (partial state, re-run), each merge its own yes with that row's
  `final-merge`, forward-only rule; step 6 reports per repository and ends
  with the next command and the forward-only rule.
- `commands/plan-run-cloud.md`: `cloud-check` refusal before the notice;
  `--plan <slug>` via `pick-plan`. `references/remote-driver.md`: both added
  to *What the orchestrator refuses*.
- Tests: `skills/staged-rollout/tests/test_multi_repo_close.py` (16). Two
  sibling clones whose `origin` is a hosted-looking URL; the test `run`
  rewrites it to a local bare remote with `-c url.<bare>.insteadOf=<url>`
  on every git call except `remote get-url` (which expands `insteadOf`), and
  answers `gh` from a dict.

For later links:

- S3/S4: `multi_repo_close.py` is closeout and cloud only; nothing there is
  needed by the stage protocol or the runner, except that `/plan-run-local`
  could reuse `pick_plan` for D-8's "stops and names them".
- Not reviewed through the plan-review lenses: D-18 follows D-14's pattern
  and was decided in-link under D-16.
- Left for the final link: the home PR's own link is not written to the
  ledger (the ledger is deleted or moved in step 4 before that PR opens);
  closeout finds it as today with `gh pr list --head plan-<slug>`. Confirm
  that reading of D-7's "records each PR link in the home ledger".

#### S3

Built:

- `references/templates/PLAN.md`: one pointer sentence under
  `## Operating protocol` and a new `### A stage in another repository`
  before *Recording a block* (94 lines added, none removed, so the
  single-repository steps read as before). It covers what lives where; the
  session staying in the home clone (step 0.4's "resume inside the
  worktree" does not apply); every ledger write as a direct commit on the
  home `plan-<slug>`; reconcile, dependency gate and teardown through
  `pr-state`; decisions in force from X's `DECISIONS.md`; step 4 only
  through `multi_repo.py start`; the Artifacts check from X's worktree with
  the home stage file; the PR via `--repo` from the row URL, then
  `record-pr`; teardown with `git -C ../<name>`; blocks always the
  before-the-branch case on the home ledger (no `.plan/BLOCKED.md`); and
  the per-repository *Starting state*, home first.
- `multi_repo.py`: `stage_state(home, slug, sid, run)` (= `locate` plus
  `pr_state` when a PR is recorded; `state` `''` and `merged: false` while
  in flight) and the CLI `pr-state`. The protocol needed the PR state from
  the command line, and only the Python function existed.
- `commands/stage-run.md`: D-8's ask in step 1; *A stage in another
  repository (ergonomic add)* in step 2 (cloud stop, the three calls,
  ledger commit after `start` and `record-pr`, STOP handling, the plugin's
  template for an older `PLAN.md`); pointers in steps 4 and 5.
- `references/templates/RUNNER.md`: §3 stops such a stage in the cloud or
  where the plugin's script is missing (block on the plan branch); §8 widens
  the blast radius by that one repository.
- `SKILL.md` › Git model: one paragraph pointing at the template section.
- Tests: `skills/staged-rollout/tests/test_multi_repo_e2e.py` (7). Its copy
  of the example moves S1 into `notify-client` so two stages run there (the
  example itself is unchanged); a merge is a squash commit sent to the
  bare remote; `gh` answers `pr view` only.

For later links:

- S4: an X-stage session runs from the home clone and edits X's worktree by
  absolute path, so the runner's `--add-dir` must carry `../<name>` and the
  worktree's parent folder. The runner can call `multi_repo.py pr-state`
  for a stage's merge state, rather than repeating `locate` and `gh`.
- S5: three protocol rules worth a `DECISIONS.md` line next to D-6. An
  X-stage session stays in the home clone. Its blocks go straight on the
  home ledger, never in `.plan/BLOCKED.md`. Its start goes only through
  `multi_repo.py start`.
- No frozen decision amended.

Left for the final link:

- `multi_repo.py` is a plugin script, not copied into `.plan/` the way
  `ledger_slice.py` is, so a session with only `RUNNER.md` (no plugin)
  cannot run a stage in another repository; `RUNNER.md` stops it. Accept
  that, or copy the module into `.plan/` at bootstrap.
- The per-repository *Starting state* is written only in the template
  `PLAN.md`; `references/templates/LEDGER.md`'s `starting` note and
  `/plan-stages`' S0 wording still describe one block. Both were outside
  S3's Artifacts.
- `multi_repo.py` was outside S3's Artifacts list too (the `pr-state`
  addition above).
- Not reviewed through the plan-review lenses (in-link under D-16).

#### S4

Built:

- `plan_run_local.py`:
  - `check_repos(home, plan_text, slug)`: at the start of `run`, for each
    `## Repositories` row, `multi_repo.check_clone`, then `git fetch origin`
    and `origin/plan-<slug>`. All problems go in one
    `STATUS: repo-check · N problem(s) …` and no stage starts. A plan
    without the table makes no git call. It reads the pushed `PLAN.md`
    without a refresh (the table only changes in an attended bootstrap).
  - `Driver.place()`: for a stage with a `repo`, fast-forwards the home
    clone to `origin/<plan branch>`, calls `mr.start_stage`, then commits
    `.plan/LEDGER.md` as `chore(plan): S<N> starts in <repo> on <branch>`
    and pushes it (D-6). Any failure is `STATUS: stage-location`, and the
    stage never launches. The session still starts in the home clone, with
    `add_dirs(placed)` = `--add-dir <sibling clone> --add-dir <worktree>`.
  - `where_text(record)` adds ` in <repo> on <branch>[, PR <url>]` to the
    started and finished events and to `driver status` rows. `located()`
    refreshes branch and PR from the pushed ledger's `## Stage locations`.
    `where_halt()` adds `; it lives in <repo> on <branch>, no PR opened` or
    `, PR <url> (merged | open | closed | its state is unknown: …)` to the
    stage-blocked, stage-stopped, stage-dead and stage-limited halts. A
    launch mismatch names the worktree.
  - D-8: `refuse_branch()` on a protected branch names the single plan
    branch (`protected-branch`), or stops with `several-plans` naming them
    all; `plan_branches()` excludes stage branches (`-s<N>`, `-sf`,
    `-redo-<K>`). `driver next` exits 2 on `several-plans`.
- `commands/plan-run-local.md`: step 2 (D-8), step 4 (*A plan with other
  repositories*; `next`'s `command` lacks `--add-dir`), status rows
  `repo-check`, `stage-location` and `several-plans`, and `--repo` on the
  merge step's `gh pr list`. `docs/reference.md` gains the two new
  statuses and a wider `stage-location` row.
- Tests: 14 new in `test_plan_run_local.py` (`MultiRepoLaunch`,
  `MultiRepoStartCheck`, `MultiRepoPrState`, `SeveralPlans`), with two
  local repos and bare remotes and their own fake launcher; no existing case
  edited.

For later links:

- `--add-dir` carries the worktree itself, not its parent folder as S3's
  note said: `start` runs before the launch, so the worktree already exists.
- The halt text reads the PR state with `mr.pr_state` on the pushed
  `PLAN.md`/`LEDGER.md`, not `stage_state` or `multi_repo.py pr-state`
  (both read the working tree, which the driver does not trust).
- The start check stops the whole run rather than holding only the stages
  in a bad repository: the safer reading of D-4.
- The location-row commit runs in the home clone while an earlier X-stage
  session may commit there too. The start stagger keeps them apart; an
  `index.lock` clash would surface as `stage-location`.
- S5: the D-8 rule now has the driver side (checked-out branch only,
  `several-plans`), worth a `DECISIONS.md` line with the S3 rules.
- No frozen decision amended.

Left for the final link:

- `docs/reference.md` was outside S4's Artifacts list (the two new status
  rows above).
- `/plan-run-local` was not run against real sibling clones with a real
  `claude`; only the scripted fake launcher drove it.
- Not reviewed through the plan-review lenses (in-link under D-16).

#### S5

Built: a new `## Multi-repository plans` area in `DECISIONS.md`, after
*Running stages*, with 14 entries, each `Source: #382`. The format puts
`Paths:` on the area, not on an entry, so the area's `Paths:` line covers
every file the entries govern (the two `multi_repo*` modules, the runner,
`renumber_stages.py`, the three templates, the five commands, the validator
and `examples/multi-repo/`). No frozen decision amended. No `CHANGELOG.md`
entry: nothing user-facing changed, and it was outside S5's Artifacts.

Decision map (entry titles abbreviated; the full rule is in `DECISIONS.md`):

- D-1 Home repository — entry — DECISIONS.md ("A plan has one home repository")
- D-2 `repos` table — entry — DECISIONS.md, split in two ("`PLAN.md`'s
  `## Repositories` table …" and "A `repos` row is added only in an attended
  bootstrap"); the shared-module part goes with D-17
- D-3 `repo` column — entry — DECISIONS.md ("The stage index's `repo` column
  stays last")
- D-4 Sibling clone rule — entry — DECISIONS.md ("Another repository's clone
  is the sibling folder"); its runner start check is a separate entry
  ("`/plan-run-local` checks every `repos` row"), with S4's whole-run-stop
  reading
- D-5 Where a stage lives — entry — DECISIONS.md, merged with D-14 ("Where a
  stage outside home lives is the `## Stage locations` table")
- D-6 Evidence at home — entry — DECISIONS.md ("Stage evidence and every
  ledger write …"), the evidence-at-home exception
- D-7 Closeout per repository — entry — DECISIONS.md ("`/plan-close` opens
  one plan→default-branch PR per touched repository")
- D-8 One plan per clone — entry — DECISIONS.md ("The plan is the
  checked-out `plan-*` branch"), with S4's `several-plans` driver side
- D-9 Cloud refusal — entry — DECISIONS.md ("`/plan-run-cloud` refuses a
  plan whose `repos` table is not empty")
- D-10 Decisions record — drop: it governed this chain's own output, and the
  repo's `CLAUDE.md` pointer and the decisions format already state it
- D-11 Closing order — entry — DECISIONS.md, inside the D-7 entry ("in
  `repos` row order with home last")
- D-12 Per-repository final-merge lookup — drop: `/plan-stages` step 5 says
  it and reuses the existing `final_merge.py`; nothing to undo unknowingly
- D-13 Changelog — drop: a repo rule already in `CLAUDE.md`
- D-14 Ledger record format — entry — DECISIONS.md, merged with D-5
- D-15 Starting state — drop: it only recorded this chain's baseline
- D-16 Gating — drop: it only governed how this chain ran
- D-17 Shared module — entry — DECISIONS.md ("The `repos` table is parsed
  and validated in one module"), with S3's "start only through
  `multi_repo.py start`"
- D-18 Closeout record and script — entry — DECISIONS.md ("Closeout logic
  lives in `multi_repo_close.py`")
- S3 protocol rules (not frozen; from the S3 notes) — entry — DECISIONS.md
  ("A session for a stage in another repository stays in the home clone"),
  covering the home-clone and blocks-on-home-ledger rules

For the final link:

- The map above was applied without asking (D-16); show it to the operator
  with the merge ask.
- Left for the final link: the existing *Planning flow* entry on kept plans
  (#381) and the new D-8 entry share the revisit condition "if one repo
  legitimately runs several plans at once"; confirm keeping both or folding
  one into the other.

#### SF

Done checks, run on `e9bdf10`, 2026-12-08:

| Check | Result | Evidence |
|---|---|---|
| 1 validate + pytest | pass | `validate-plugin: OK`; `394 passed`; the three unittest suites of the Starting state also pass (218, 87, 394) |
| 2 fixtures unchanged | pass | `git diff main -- skills/staged-rollout/tests/fixtures` is empty |
| 3 cloud refusal | pass | `test_multi_repo_close.py` › `test_refuses_a_plan_with_other_repositories` (and the single-repository accept case) |
| 4 closeout per repository | pass | `test_one_pr_per_touched_repository_in_row_order_home_last_none_merged`: order client, docs, hub; actions `open, open, home`; no `gh pr merge` or `create` call |
| 5 scripted two-repository stage | pass | `test_multi_repo_e2e.py` › `test_first_stage_lives_in_the_sibling_and_its_record_and_evidence_at_home`: worktree `../notify-client-<slug>-s0` from the sibling, branch cut from `origin/plan-<slug>`, ledger row with repo/branch/PR, evidence commits on the home plan branch |
| 6 each final PR merges on its own | pass | `commands/plan-close.md` step 5 *Other repositories*: each PR goes from that clone's `plan-<slug>` into its own default branch, each merge is its own yes with that row's `final-merge`, and the command merges none. The check's text in Requirements was cut off mid-sentence since `a79e103`; the brief's wording was used. Mergeability (conflicts) is not computed by closeout; GitHub shows it on each PR. |

Smoke run (not a gate; script kept out of the repo): two scratch
repositories `notify-hub` and `notify-client` as sibling folders, each with a
local bare remote; the example `.plan/` copied into the hub on
`plan-notify-hub`, the row URL pointed at the client's bare remote; the real
`plan_run_local.py run` with `CLAUDE_STAGE_LAUNCHER` set to a stub that
answers `--version` and `auth status` and does nothing else. It showed:

- `multi_repo.py validate` passes; `next` names S0 with `repo: notify-client`.
- `run` checked the row, cut `plan-notify-hub-s0` in `../notify-client` with
  worktree `../notify-client-notify-hub-s0`, committed and pushed
  `chore(plan): S0 starts in notify-client on plan-notify-hub-s0` on the
  home plan branch with the row `| S0 | notify-client | plan-notify-hub-s0 | — |`,
  and launched the session from the home clone with `--add-dir` for the
  sibling clone and the worktree.
- The stub wrote nothing, so the run halted
  `stage-dead · … it lives in notify-client on plan-notify-hub-s0, no PR opened`.
- With the sibling clone moved away, `run` stopped with
  `repo-check · 1 problem …: no clone at …` and launched nothing.

Not exercised: a real `claude` stage session, PR creation and closeout
against a hosted repository (no GitHub test repository, per D-16).

Loose ends and proposed outcomes:

1. Home closeout PR link not in the ledger (S2) — accept, won't fix: the
   ledger is deleted or moved in `/plan-close` step 4 before that PR opens,
   and closeout finds it with `gh pr list --head plan-<slug>`.
2. `multi_repo.py` not copied into `.plan/` (S3) — accept, won't fix:
   `RUNNER.md` §3 stops such a stage with a block, the cloud already refuses
   these plans, and a multi-repository plan needs local sibling clones,
   where the plugin is the normal route.
3. Per-repository Starting state described only in the template `PLAN.md`
   (S3) — fix here: one sentence each in `references/templates/LEDGER.md`'s
   `starting` note and `/plan-stages`' S0 wording.
4. Files changed outside a link's Artifacts list (S3, S4: `multi_repo.py`,
   `docs/reference.md`) — accept: both changes were needed, are tested and
   named in the notes above.
5. `/plan-run-local` not run with a real `claude` (S4) — accept: the smoke
   run above drove the real runner to the session launch; a full session
   needs a hosted repository for its PR.
6. S2–S4 decisions not reviewed through the plan-review lenses — accept:
   D-14 and D-18 follow the reviewed D-5 and D-7 and are covered by tests.
7. Shared revisit condition (S5) — keep all: it is three entries, not two
   (kept plans, the session-start hook, D-8), each governing different
   paths; folding them would drop path coverage.
8. Done check 6's truncated text — no action: this folder is deleted in SF.

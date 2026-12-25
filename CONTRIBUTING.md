# Contributing

Thanks for your interest in improving this plugin. This is a small, solo-maintained
project, so the workflow is deliberately lightweight.

## Workflow

1. **Open an issue first** for anything non-trivial — a bug, a feature idea, or a
   behavior change. It saves you from building something that won't be merged. Typo
   fixes and other small changes can skip straight to a PR.
2. **Fork** the repo and branch off `main` (e.g. `fix/…`, `feat/…`, `docs/…`).
3. **Commit** using [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat:`, `fix:`, `docs:`, `chore:`, …) with clear, present-tense messages.
4. **Open a PR** against `main`. Keep it focused — one logical change per PR — and
   describe what changed and why.

The maintainer ([Carlos Eng](https://github.com/by-carlos)) reviews and merges all PRs.

**Where an install problem goes.** This repository is its own marketplace, so
anything wrong with `claude plugin marketplace add by-carlos/plan-staged-rollout`
— or with the plugin it serves — belongs here. A problem with the shared
`carlos-plugins` catalog listing belongs in
[`by-carlos/claude-plugins`](https://github.com/by-carlos/claude-plugins),
which owns that catalog.

## Validation

A GitHub Actions workflow (`.github/workflows/validate.yml`) runs on every PR and on
pushes to `main`. It runs `scripts/validate_plugin.py`, which checks that:

- `.claude-plugin/plugin.json` parses as JSON and carries `name`, `description` and
  an `x.y.z` semver `version`.
- `commands/*.md` have a `description` and `skills/*/SKILL.md` have `name` and
  `description` in their frontmatter.
- The templates referenced by each `SKILL.md` (`PLAN.md`, `LEDGER.md`, `stage-N.md`,
  `README.md`) exist under `references/templates/`.
- Relative links in `README.md` files and in `docs/*.md` pages resolve.

The script is stdlib-only Python (no external dependencies). Run it locally before
pushing:

```
python3 scripts/validate_plugin.py
```

The staged-rollout skill has its own unit tests (`renumber_stages.py`, and the
plan protocol's check for unpushed plan-branch commits). CI runs them on every
pull request; to run them locally when you touch `skills/staged-rollout/`:

```
python3 -m unittest discover -s skills/staged-rollout/tests
```

On pull requests CI also runs `scripts/check_changelog.py`, which fails a pull
request that edits a released `CHANGELOG.md` section (an entry that landed under a
version heading after a release renamed `## [Unreleased]`), or that changes a path
that ships (`skills/`, `commands/`, `hooks/`, `tickets/`) with no new entry under
`## [Unreleased]`. A release pull request, which changes `version` in
`plugin.json`, is exempt. To break a rule on purpose, put a line
`Changelog-override: <reason>` in the pull request description. Its tests:

```
python3 -m unittest discover -s scripts/tests
```

## Diagrams

This repository draws diagrams two ways: **Mermaid blocks inside the pages**, for
the detailed mechanics, and **hand-authored SVG in `docs/diagrams/`**, for the
few pictures that carry the whole story and get reused in slides. For an SVG the
`.svg` is the source; the `.png` beside it is an export and is never edited by
hand.

- **A change that alters what a diagram shows updates the diagram in the same
  pull request — Mermaid blocks included.** Renaming a command or a `.plan/`
  file, adding or removing a phase, or changing what a stage produces all count.
  A diagram that disagrees with the page around it is worse than no diagram.
- **Where a Mermaid block and an SVG cover the same ground**, say in one line
  what the Mermaid adds, so neither is left looking redundant and both get
  updated.
- **Re-export the `.png` whenever you touch the `.svg`**, so the two never
  disagree. Export at **2300px wide** with a rasterizer that loads system fonts
  — the committed files were produced with
  [`@resvg/resvg-js`](https://github.com/thx/resvg-js).
- **Keep the one style:** the `docs/hero.jpg` palette (cream ground, rounded
  boxes, terracotta for what you say, orange for what the plugin does, green for
  what lands in the repo), plain `<svg>` with no scripts or external references,
  and a `<title>`/`<desc>` pair plus an `aria-label` carrying the same sentence
  as the image's alt text.
- **No brand logos.** Use the plain glyphs already in the files rather than the
  GitHub or Atlassian marks, which carry trademark terms of their own.

## Ground rules

- Match the existing style and structure of the code you're touching.
- Update the relevant page (the README or a page in `docs/`) and `CHANGELOG.md`
  when your change is user-facing.
- Be respectful and constructive — assume good faith on all sides.

## Status and layout

**Shipped.** The skill, the six commands, the two ticket skills, the handoff
skill and the templates are implemented; the user documentation is the README
plus the pages in `docs/`. The staged-rollout pieces were built with the
method itself — decomposed into a `.plan/` and executed stage by stage in this repo
(the plan folder was removed at close, as the method prescribes; its full
history is in git). See [`CHANGELOG.md`](CHANGELOG.md) for what shipped when.

Layout:

```
.
  .claude-plugin/plugin.json
  .claude-plugin/marketplace.json  # lists this repo as its own marketplace
  README.md                      # landing page: what it is, install, try it
  docs/
    install.md                   # install, requirements, updating
    staged-rollout.md            # how a plan runs, from planning to close
    ON-THE-RUN.md                # running a plan in the cloud (plan-run-cloud)
    tickets.md                   # create-issue, work-issue and work-nightshift
    ticket-templates.md          # customizing the ticket template
    faq.md                       # short answers to common questions
    reference.md                 # flags, statuses, .plan/ files
    why.md                       # the problem, the idea, how it compares
  skills/staged-rollout/
    SKILL.md                     # method: principles, decomposition guidance,
                                 #   flag heuristics, anti-patterns
    references/templates/        # PLAN.md, LEDGER.md, stage-N.md, stage-f-review.md, README.md, RUNNER.md
    references/remote-driver.md  # the RemoteTrigger contract for firing stages remotely
  examples/
    uptime-page/.plan/           # worked example: a filled-in scaffold, mid-flight
    on-the-run/                  # retired routine-based prompt contracts, kept so old links resolve
      poc/                       # end-to-end proof-of-concept plan + verify_run.py
  commands/
    plan-stages.md               # plan-stages <idea>  — split a project into stages, write .plan/
    stage-run.md                 # stage-run <N>       — run one stage, in this session
    plan-run-local.md            # plan-run-local      — run every remaining stage on this machine
    plan-run-cloud.md            # plan-run-cloud      — run every remaining stage in the cloud
    plan-close.md                # plan-close          — final PR + cleanup
    plan-usage-report.md         # plan-usage-report   — usage report from local session logs
  skills/create-issue/SKILL.md   # draft, review, post and verify one ticket
  skills/work-issue/SKILL.md     # work one named ticket to a confirmed merge
  skills/work-nightshift/
    SKILL.md                     # work a list of issues unattended, one pull request
    references/review.md         # review that pull request, one merge question
  skills/handoff/
    SKILL.md                     # record the next step for a fresh session
    docs/rationale.md            # why the handoff rules are what they are
  tickets/
    scripts/                     # template loader, core, GitHub and Jira adapters
    references/                  # template schema, adapter contract, gap rubric
    templates/default.toml       # the built-in ticket template
    fixtures/  tests/            # dry-run inputs and unit tests
  hooks/
    hooks.json                   # SessionStart and PreToolUse registration
    run-hook.cmd                 # polyglot cmd/bash wrapper (Windows + Unix)
    session-start                # .plan/-aware nudge: next runnable stage
    gh-body-guard                # denies gh body shapes that corrupt non-ASCII
    tracker-write-guard          # opt-in: tracker creates only through create-issue
    run-tools-guard              # a run's sessions cannot edit its approved commands
  scripts/                       # validate_plugin.py and release scripts
  .github/workflows/             # CI and the release pipeline
  CHANGELOG.md
```

# Plan-Staged Rollout

![Plan-Staged Rollout](docs/hero.jpg)

**Run big projects as many small sessions — not one huge one.**

A Claude Code plugin. It splits a build too big for one session into small
**stages** and runs each stage in its own fresh session. A stage counts as
done only when its acceptance check has run, the output is recorded in
`LEDGER.md` (the plan's progress file in your repo), and its PR is merged.

It also includes skills for tickets: `create-issue` writes a GitHub issue or
Jira ticket, and `work-issue` has Claude work one. A third, `work-nightshift`,
works a list of small GitHub issues while you are away and leaves one pull
request to review. See [Tickets](docs/tickets.md).

And for work that needs a few sessions but no plan, there is `handoff`: type
it when a session is getting long or you are stopping for the day. It writes
down only what the next step needs and gives you the prompt that starts a
fresh session on it. See
[Pass work to a fresh session](docs/tickets.md#pass-work-to-a-fresh-session--handoff).

## Is it for me?

| Your situation | What to use |
|---|---|
| A build that needs **about 10 or more sessions**, a solution design, and something only a plan gives (parallel waves, risky writes, a review worth its cost) | a **staged rollout** |
| Work you want to stop for days and pick up exactly where you left it | a **staged rollout** |
| One task that fits in **one to three sessions** | a **ticket**: `create-issue`, then `work-issue` |
| Several small GitHub issues that need no decision from you | **`work-nightshift`**: one yes, then one pull request, which a fresh session reviews with you |
| Several pieces under that line that depend on each other | **linked tickets** (a parent with children, or "blocked by" links), worked as a chain of sessions, each ending with `handoff` |
| **A question you must answer before you can design** — a PoC, a spike, or an ask with no edge ("review everything, etc.") | a **discovery plan**: it delivers the decision, not the prototype; the build is the next plan |
| **No settleable design at all** — every session would legitimately rewrite the decisions | neither, for now |

**What it costs you:** one planning session on an Opus-class model, then one
session per stage, each on the model its stage recommends. The example plan
below has three stages plus a review; the
[pilot rollout](docs/why.md#provenance) had eight.

## How a plan runs

[![How a plan runs: four phases — brainstorm, plan, build, close — showing what you say, what the plugin does, and what lands in your repo at each one, with the rework loop that turns a finding into a new stage, a new plan, or a ticket.](docs/diagrams/how-it-works.svg)](docs/diagrams/how-it-works.svg)

The bottom row is the part people ask about first: **what the plugin produces
lands in your repo, not in a chat log** — the plan and its ledger, the code,
the docs, the tests, the decisions, and a blunt retro at the end.

- **Each stage gets a fresh session**, so a stage costs about the same
  however many came before it.
- **Each stage is its own branch and pull request (PR)** into a plan branch
  (`plan-<slug>`, which lives until the plan is closed).
  `main` is not touched until the final PR, and you merge that one yourself.
- **Everything is committed** in a `.plan/` folder in your repo. Close the
  laptop whenever you like: the next session reads where things stand.
- **Work with several milestones becomes a programme**: one plan per
  milestone, each closing into `main` on its own, listed in order in
  `PROGRAMME.md` at the repo root.
- **Planning asks for everything it needs from you in one list**: decisions,
  installs, logins and approvals, each with the stages it serves. Anything
  left open blocks only those stages.
- **A stage that changes a running system is marked `gate: live`** and comes
  last, just before the review; the stages before it work against a fake or a
  test copy. No unattended run fires it, and only one runs at a time.

### Run to the end (the default for new plans)

When you create a plan, `plan-stages` asks once: **watch each stage, or run to
the end?** No answer means run to the end, and the plan's flags line gets
`run: to-end` with `merge: auto`. A plan with no `run` entry, such as one
created before this choice existed, behaves as it always has.

In a plan that runs to the end, `/plan-staged-rollout:plan-run-local` turns
one yes at the start into one review at the end and one merge question per
repository:

- **Critical work keeps its gates.** A stage marked `gate: human` or `live`,
  or whose files touch a risk path or a pattern on a `Critical:` line (in
  `PLAN.md`, the repo's root `CLAUDE.md` or your user-level `CLAUDE.md`), is
  never started. The list is frozen when you say yes. After each stage, the
  driver compares its diff with that list and merges the stage PR into the
  plan branch only when no critical path was touched and the checks are green.
- **The run goes past blockers.** A blocked stage is set aside with every
  stage that depends on it, and the rest keeps going. A run that ends with
  blockers leaves the plan open: resume it, or run `/plan-close` yourself to
  close it partially, carrying the blocked stages over as parked work.
- **Nothing is posted while you are away.** Stage sessions start with a fixed
  list of allowed tools. If your project needs others, such as its own build
  tool, planning lists them and asks you to approve that exact list; a session
  cannot widen it afterwards. An approved build tool can run any script in
  your project, so read the list with that in mind. Comments and status changes on the plan's own issues
  and PRs are queued, and posted only after you answer
  `merge and post as listed`.
- **One file to read when you are back.** `.plan/RUN-REVIEW.md`, refreshed
  and pushed after every stage, lists the blockers first, then what was
  built, what was not verified, the defaults taken and any "I built A and B"
  choice, each saying where to look, then the queued posts and the final
  review's findings. The close copies it into the final PR's body. The final
  review fixes clear defects in the run's own
  files in one round of at most five fixes; everything else it only raises.

`plan-stages` can also turn a batch of GitHub issues you wrote, each carrying
an AI prompt, into one such plan: one stage per issue, in the order their
"blocks" links give, with the final PR closing them. The issues may belong to
several repositories; each then gets its own final PR.

The driver is `skills/staged-rollout/scripts/plan_run_local.py`; the critical
list, the run review and issue batches are `critical_paths.py`,
`run_review.py` and `issue_batch.py` beside it, tested by the skill's unit
tests ([CONTRIBUTING.md](CONTRIBUTING.md) has the command). The rules and
their reasons are in [`DECISIONS.md`](DECISIONS.md), under *Running stages*
(issue batches under *Planning flow*).

What the progress file looks like halfway through (from the
[example plan](examples/uptime-page/.plan/LEDGER.md); `Verified` says whether
the acceptance check ran):

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Checker core | done | yes | 2026-07-08 | Checker + config parsing landed; PR #1 squash-merged |
| S1 CLI runner | doing | — | 2026-07-10 | Args + dispatch done; `--config` override and exit codes left (see notes) |
| S2 Status page | todo | — | — | — |
| SF Plan review | todo | — | — | — |

## Install

**Needs:** Claude Code (the CLI, or the desktop app's **Code** tab), and a git
repo on GitHub with the `gh` CLI signed in.

**CLI:**

```bash
claude plugin marketplace add by-carlos/plan-staged-rollout
claude plugin install plan-staged-rollout@plan-staged-rollout
```

**Desktop app:** in the **Code** tab, click **+** next to the prompt box,
then **Plugins** → **Add**. Enter `by-carlos/plan-staged-rollout`, click
**Sync**, then click the **+** beside Plan-Staged Rollout to install it.

There is nothing to configure. Other routes, full requirements and updating:
[Install and update](docs/install.md).

## What this plugin installs

Besides its commands and skills, the plugin registers these hooks (small
scripts that Claude Code runs on its own at set moments) and one
[mod](https://code.claude.com/docs/en/plugins/mods/overview) (code that runs
inside Claude Code). They are listed here so nothing runs in your session
without your knowing.

| Hook | Runs | What it does |
|---|---|---|
| **Session start** | When a session starts, or after `/clear` or a compaction | If the repo root has a `.plan/` folder holding both `LEDGER.md` and `PLAN.md`, it adds one short plain-text note to the session: which stages can run now, each with its recommended model and effort and the command to run it. The note tells Claude to *offer* the next step and wait for you, never to start it. With no such `.plan/` it prints nothing. It reads only your own plan files (and asks git for the repo root), makes no network call, and always exits quietly. |
| **`gh-body-guard`** | Before each `Bash` command | Denies `gh issue` or `gh pr` `create`, `comment` and `edit` when the body comes from `--body-file`, `-F` or `--body "@path"`, which post a garbled or literal-path body. The denial says why and names the plugin's adapter as the alternative. Any other command is left alone. |
| **`work-header`** | After each `Bash` command | Does nothing unless the command was `work-issue`'s start step. Then it shows you the ticket's number, title, plain-language summary and link. Claude does not receive that display. Once the run may go on, the hook also hands Claude the call that names the session after the ticket. Needs Python 3.11 or later. |
| **`tracker-write-guard`** | Before each `Bash` command and each Jira create or write tool call | Does nothing unless you set `guard_tracker_creates = true` in `plan-staged-rollout.toml`. With it on, it denies a ticket create that did not come through `create-issue`. |

Both guards only ever *deny* or stay silent; they never approve a command, so
your own permission rules still apply to everything. If Python 3.11 or later
or `bash` is missing, they step aside and the command runs as if they were not
there. Requirements per part are in the
[prerequisites table](docs/install.md#where-it-runs).

**The mod**, [`hooks/vscode-offer.tsx`](hooks/vscode-offer.tsx), does something
only in the VS Code extension. It adds one tool that Claude calls at the end of
planning or of a stage in a run-to-the-end plan, and draws a **Run to the end**
button above the prompt box. Pressing it runs `plan-run-local`; nothing runs
until you press it, and the command still shows its notice and waits for your
yes.

**Data.** The plugin collects no personal data, sends nothing anywhere of its
own, and keeps nothing outside your repository (`.plan/`) and your machine.
The ticket skills write to GitHub through your own signed-in `gh`, and to Jira
through the Atlassian tools you have connected yourself.

## Try it

1. Open a session in a repo that has a big job to do.
2. Run `/plan-staged-rollout:plan-stages <your idea>`. It plays your
   requirements back for you to confirm, asks its open design questions in
   one batch, splits the work into stages, writes a one-page brief
   (`.plan/BRIEF.md`) and reviews the plan before committing `.plan/`.
   **It does not run any stage.**
3. Open a **new** session. It lists the stages that can run now; say yes to
   one. (If it says nothing, run `/plan-staged-rollout:stage-run 0`.) When
   the stage finishes, it opens a PR into the plan branch and offers to merge
   it: say yes.
4. Repeat step 3 until every stage is done, including the final review
   stage, which asks you once which of the plan's decisions to keep and
   writes them to `DECISIONS.md` so they outlive `.plan/`. Then run
   `/plan-staged-rollout:plan-close`; it proposes the final PR into `main`,
   and you merge it.

In a plan that runs to the end, step 3 also offers
`/plan-staged-rollout:plan-run-local`, which runs every stage and the close
for you; you come back to the run review, in the final PR's body, and one
merge question per repository.

## Commands and skills

All commands start with `/plan-staged-rollout:`. Six of them (`plan-stages`,
`plan-run-local`, `plan-run-cloud`, `plan-close`, `plan-usage-report` and
`work-nightshift`) start only when you type the command, so they do not add to
the skill list every session loads.
`handoff` starts only when you type it or accept a dialog that offers it; the
others also start from plain language once the plugin is installed.

| To… | Command | Or say |
|---|---|---|
| Split a project into stages | `plan-stages <idea>` | Type the command only |
| Run one stage in this session | `stage-run <N>` | "run stage 2", "run the next stage" |
| Run every remaining stage as fresh sessions on this machine, instead of one by one | `plan-run-local` | Type the command only |
| Run every remaining stage in the cloud instead (the plan needs `merge: auto`) | `plan-run-cloud` | Type the command only |
| Finish the plan and propose the final PR | `plan-close` | Type the command only |
| See where the plugin's time and tokens go, in a report you can share | `plan-usage-report` | Type the command only |
| Write one ticket | `create-issue` | "create an issue for …" |
| Have Claude work one ticket | `work-issue <ticket>` | "work issue 124" |
| Have Claude work a list of small GitHub issues unattended | `work-nightshift <issues>` | Type the command only |
| Have a fresh session check that work, then ask you once to merge it | `work-nightshift review <pull request>` | Type the command only |
| Hand the next step to a fresh session | `handoff [step]` | Type the command only |

## Documentation

| Page | Read it when |
|---|---|
| [Install and update](docs/install.md) | you install, update, or can't find the plugin |
| [How a staged rollout works](docs/staged-rollout.md) | before your first plan: the steps, branches, review and close |
| [Running a plan in the cloud](docs/ON-THE-RUN.md) | you want stages to run without opening each session yourself |
| [Tickets](docs/tickets.md) | you want to use `create-issue`, `work-issue`, `work-nightshift` or `handoff` |
| [Customizing the ticket template](docs/ticket-templates.md) | your team's tickets follow their own format |
| [FAQ](docs/faq.md) | is my plan saved? How do I resume, skip, undo or abandon? |
| [Reference](docs/reference.md) | you want every flag, status and `.plan/` file, or what the usage report holds |
| [Why staged rollouts](docs/why.md) | you want the problem it solves, when not to use it, and how it compares |
| [Pairing with superpowers brainstorming](docs/superpowers-brainstorming.md) | you brainstorm designs with the superpowers plugin and want to know what to do with its spec |
| [Single session or many](docs/single-vs-multi-session.md) | you are deciding between one long session and a staged rollout |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). [CHANGELOG.md](CHANGELOG.md) lists what
shipped when.

## Author

Built by **Carlos Eng** —
[GitHub](https://github.com/by-carlos) ·
[LinkedIn](https://www.linkedin.com/in/carlos-eng/)

## License

[FSL-1.1-ALv2](LICENSE) © Carlos Eng — free for any use except building a
competing commercial product.

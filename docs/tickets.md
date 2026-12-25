# Tickets — `create-issue`, `work-issue` and `work-nightshift`

[Home](../README.md) · [Install](install.md) · [How it works](staged-rollout.md) · [Brainstorming](superpowers-brainstorming.md) · [One or many sessions](single-vs-multi-session.md) · [Cloud runs](ON-THE-RUN.md) · **Tickets** · [Ticket template](ticket-templates.md) · [FAQ](faq.md) · [Reference](reference.md) · [Why](why.md)

**In short:** four skills for work smaller than a plan, on GitHub issues or
Jira tickets. `create-issue` writes a ticket and posts it only
after you approve. `work-issue` works a ticket you name: if the ticket has an
**AI prompt** section, Claude implements it; without one, Claude only guides
you. For a list of small GitHub issues,
[`work-nightshift`](#work-a-list-while-you-are-away--work-nightshift) asks once,
then works them unattended. When the work runs past one session,
[`handoff`](#pass-work-to-a-fresh-session--handoff) carries it into the next
one. No ticket or comment is posted, and nothing is merged, without your yes.

| You have | Use |
|---|---|
| An idea, a bug or a thread that should become a ticket | `create-issue` |
| One ticket, and you are around to answer questions and confirm the merge | `work-issue` |
| Several small GitHub issues with nothing left to decide, and you want to leave | `work-nightshift` |
| Unfinished work and a session that is getting long | `handoff` |

```mermaid
flowchart LR
    q{"How big<br/>is the work?"} -->|"1–3 sessions"| t["<b>Ticket</b><br/>create-issue, then work-issue"]
    q -->|"more, but under<br/>about 10"| l["<b>Linked tickets</b><br/>worked as a chain of sessions"]
    q -->|"about 10 or more, and it needs<br/>something only a plan gives"| p["<b>Plan</b><br/>plan-stages, then stage-run"]
    t -->|"grows past that<br/>while you work it"| l
```

A ticket's acceptance criteria are its gate and its AI prompt is the
instruction. A plan's stages are not tickets, though a stage can name the
ticket it came from (the `Issue:` line in [Plan files](reference.md#plan-files)).
If a ticket grows past three sessions while you work it, split it into linked
tickets rather than stretching one branch across days. At about 10 sessions,
start a plan with the ticket as its origin.

## Write a ticket — `create-issue`

A thin ticket costs more later: whoever works it, a person or Claude, has to
guess or come back and ask. `create-issue` finds the gaps while you still have
the answers in your head.

Say "create an issue for …", "draft a Jira story for this" or "write this up
as a GitHub issue", or run `/plan-staged-rollout:create-issue`.

```mermaid
flowchart LR
    ask([Your ask]) --> draft["Draft"]
    draft --> review["Gap review<br/>by a cheaper model"]
    review --> estimate["Estimate and<br/>priority"]
    estimate --> preview{"Post it?"}
    preview -->|"edit first"| draft
    preview -->|"yes"| posted(["Posted, read back<br/>and checked"])
```

1. **Gather.** It works out the tracker and the target repo or project (the
   current repo by default) and reads what you point it at: a thread, a
   document, an error. It searches for duplicates and shows any likely match.
   If the session already looked into the problem, it writes what it found,
   with sources, to a `findings.md` and drafts from that instead of
   researching again.
   It also settles which of [three kinds](#three-kinds-of-ticket) the ticket
   is, and asks only when your words fit more than one.
2. **Floor test.** If the work is tiny and in a repo this session can change,
   it offers to just do it instead. If the outcome, the reason or the place
   is missing, it asks for all of them in one message rather than inventing
   them.
3. **Draft.** The default body is *In plain terms / Context / Out of scope /
   Acceptance Criteria*, plus an optional *To be confirmed* and *AI prompt*.
   It asks for one to three acceptance criteria, and the review questions a
   longer list. A criterion is always settled. A fact the worker can still
   look up goes under *To be confirmed*; a choice only you can make never does.
4. **Gap review.** A cheaper Sonnet-tier reviewer checks the draft against
   your material, any findings and a fixed checklist. The session settles
   what it can first: a claim that nobody made and nothing backs up is taken
   out, and a detail that does not stop the work is left out or listed as to
   be confirmed. An unknown that decides whether an acceptance criterion is
   met is always asked, and so is a choice left open in a build ticket. What is
   left comes to you as questions under the drafted ticket, each quoting the line
   it is about and carrying a default. Each one is first tried on a small
   subagent that sees only the question; if it cannot say what is being
   decided, the question is rewritten before you see it, and one that stays
   unclear says so. No question is dropped: with more than
   5 left for one ticket (the template's `max_questions`), it says the ticket
   isn't ready, lists them all, and offers to take your answers, turn it into
   a spike or a decide ticket, split it, or not post it.
5. **Estimate.** It proposes a size or story points and a priority, each with
   its reason. It may propose a time-boxed spike or a split instead.
6. **Preview.** It shows the ticket's kind and the ticket as it will land, lists what was taken out
   or settled without asking, and asks **Post it?** You
   can post, edit first, or not post.
7. **Post and read back.** It posts through the tracker, reads the ticket
   back, compares every field and repairs a mismatch once.

### Three kinds of ticket

| Kind | Needs you while it is worked? | What comes out | Title |
|---|---|---|---|
| **Build** | No | A change to merge | No tag |
| **Spike** (also a proof of concept) | No, and it has a time box | Evidence and a recommendation. Its code is never merged | `[Spike] …` |
| **Decide** (also a design or an open question) | Yes | Recorded choices and the build tickets they lead to, a decision not to build, or the missing fact and the ticket that will get it | `[Decide] …` |

A ticket with a choice still open cannot be posted as a build ticket. You
answer the choice, or it becomes a spike or decide ticket that blocks the
build ticket. So a build ticket can be worked without stopping to ask you
what you meant. The tag sits in the title because your repository may not have
a label or an issue type for it. Tickets that already exist are not changed.

**Dry run:** say "dry run", "don't post" or "just draft" (it also runs as one
when the tracker's adapter isn't available). It does steps 1–5, shows the
preview without asking **Post it?**, and says plainly that nothing was
posted.

**Several related tickets at once** (one or more designs, each with its
child tickets, standalone tickets beside them, or a split) run as one batch:
one drafter, one reviewer for the whole batch, and one table that asks
**Post all?** (post all, edit some, or don't post). Each parent is posted
before its children, so each child is linked to its own parent. A
child of a design that was already reviewed gets a lighter review that
skips the design questions, and its body is kept short, with a link to
the parent for the rest.

## Work a ticket — `work-issue`

Asking Claude to "fix issue 124" can miss a decision made in the comments, land
on the wrong branch or call itself done untested. `work-issue` follows the same
steps every time, and you confirm the merge.

Say "work issue 124" or "work WID-120", or run
`/plan-staged-rollout:work-issue <ticket>`. It only starts when you name a
ticket; it never starts on its own. The ticket doesn't have to come from
`create-issue`.

```mermaid
flowchart LR
    t([A ticket you name]) --> p{"Has an<br/>AI prompt?"}
    p -->|no| g["Guide only:<br/>a step plan,<br/>nothing changed"]
    p -->|yes| b["Branch, implement,<br/>commit"]
    b --> c["Gap check,<br/>verification step"]
    c --> pr["Push and<br/>open the PR"]
    pr --> w["Wait for<br/>green checks"]
    w --> m{"Merge?"}
    m -->|yes| d([Merged])
    m -->|no| s([PR stays open])
```

| Say | Or type | It does |
|---|---|---|
| "work issue 124" | `work-issue 124` | Works that ticket: a GitHub number, `owner/repo#124`, a URL, or a Jira key |
| | `work-issue 124 <base>` | Same, landing the work in the base branch you name |
| "resume issue 124" | `work-issue 124 --resume` | Continues the ticket's existing branch and open pull request |
| "work 124 after 123" | `work-issue 124 --after 123` | Waits for ticket 123 to close or be done (up to 24 hours, session kept open), then works 124. Both on the same tracker; [details](#waiting-on-another-ticket). |

**The AI prompt decides what happens.** There is no other switch:

- **With an AI prompt:** it reads the ticket and its thread, checks the
  session's model and effort against the ticket's recommendation, creates a
  branch, implements, commits and opens a pull request. If the prompt leaves
  the repo or base branch unclear, it asks once.
- **Without one:** guide only. You get an interpretation, a step plan with a
  check for each step, and what the ticket needs to become actionable. No
  branch, no commit, no comment.

**What asks you first:**

| Step | Asks? |
|---|---|
| Posting a comment on the ticket | **Post it?** |
| Pushing and opening the PR | No: it changes nothing for anyone until a merge |
| Linking the PR from the ticket | GitHub: no comment is posted, the issue already shows the PR. Jira: **Post it?** |
| Watching the pull request's checks | No |
| Closing a ticket the merge will leave open (another base than the default branch, Jira, a related ticket the work also finishes) | **Close?**, before the merge question; closed after the merge only on a yes |
| A follow-up the run found | **Follow-up?**, before the merge question |
| Merging | Exactly once, when the checks are green: **Merge?**, or [your machine's own prompt](#if-your-machine-already-asks-before-a-merge) |
| Status changes your template sets (for example, to in-progress) | No: naming the ticket authorizes them |
| The blocked-by link that `--after` records | No: same reason |

**How it closes.** Before the push it runs a gap check and, when there is
something a person can check, a verification step. Then it pushes and opens
the pull request without asking. The pull request starts with a
`Change description:` paragraph of at most 60 plain words, the same text the
merge question opens on. In the desktop app it also lowers the session's
effort to low for the mechanical rest (it says so in one line, and the app
may ask you to confirm), and leaves it there: it restores the effort only if
new work starts in the same session. It never changes the model at this
point. A failed check is fixed, checked again and pushed.

**Running headless or unattended.** `work-issue` has no unattended mode of its
own. With nobody watching:

- The model and the effort are left as they are.
- It pushes and opens the pull request, and posts no comment.
- It never merges, whatever your template says. The pull request stays open.
- A pending verification step does not hold the push: the pull request body
  says the step is still open, and it has to pass before any merge.
- Watching the checks asks nothing. A repository with no checks ends the wait
  after 3 minutes; a check that never finishes keeps it waiting.

After a merge, it lists any tickets that were waiting on this one and are now
free. The merge question is the last one: after it the run asks nothing, starts
nothing in the background and ends on a statement, so you can close the session.
A step that fails after the merge is reported in that closing message.

It works in your current clone: one branch per ticket, no worktree unless you
ask, never a commit to the default branch, never a force-push.

### If your machine already asks before a merge

Some people have a Claude Code hook or permission rule that asks before every
`gh pr merge`. With it, each merge would be confirmed twice. Say so in
[your own template](ticket-templates.md), and that prompt becomes the one
confirmation:

```toml
[work]
merge_confirmation = "machine"
```

`work-issue` then skips its **Merge?** question, shows its findings and
warnings in a message, and runs the merge command so your prompt appears.

> [!WARNING]
> **Turn this on only if that prompt exists.** The plugin cannot check. On a
> machine without one, the merge runs with no question at all. An allow rule,
> or a mode that approves commands for you, is not a prompt.

It works only in a template that your own config file names. In a template a
repository supplies, it is ignored and **Merge?** is still asked.

### Waiting on another ticket

`work-issue 124 --after 123` records 124 as blocked by 123, then watches 123
from this session for up to 24 hours (keep the session open). If 123 closes
as completed, it works 124; if it closes as not planned, it asks first. After
24 hours it stops without re-arming. On a GitHub ticket, 30 failed lookups
in a row (about half an hour) also stop the wait, with the error shown.

- **Both tickets must be on the same tracker.** A GitHub ticket can't wait on
  a Jira one, or the reverse.
- **GitHub:** 123 must be an issue, not a pull request.
- **Jira:** "done" means the blocker's status category is done, whatever your
  workflow calls that status ("Dev Done"). Done as Won't Do, Duplicate or
  Declined counts as abandoned, so it asks first. The session checks every 10
  minutes through Claude Code's `CronCreate` tool; without that tool it
  refuses.

## Work a list while you are away — `work-nightshift`

Small, well-described issues pile up because each one needs somebody to sit
with it. Hand over a list instead:

```
/plan-staged-rollout:work-nightshift 12 14 15
```

Claude sorts the list, runs your repository's own checks on the untouched code,
shows you the plan and asks one question. It starts only when you type the
command, and works only the issues you type after it, never ones mentioned in
the conversation. After your yes it works the issues one
after the other on one branch, `nightshift/<date>`, and leaves **one pull
request**. The run never merges and never writes to an issue;
[a review the next morning](#the-morning-after) asks you about the merge.

**An issue runs alone when** it is open, has an **AI prompt** with no choice
left open, is not labelled `needs:user`, waits on nothing outside the list, and
names no [critical path](../skills/staged-rollout/references/risk-paths.md). A `[Decide]` or `[Spike]`
issue is left out. Everything left out is listed with its reason. An issue that
only mentions `CLAUDE.md` or `AGENTS.md`, as most do, still runs, but a commit
that changes one of them is thrown away.

**The main session runs on Opus at medium effort**, whatever you opened it on:
it decides what may run and judges every change. On another level it switches
itself before anything else, and the app may ask you to confirm. If you decline,
it stops and tells you what to set. A heavier model is kept.

**Each issue gets a fresh subagent**, on the model and effort the issue names.
The main session then runs the checks itself, makes one commit, compares it
with the critical paths, and only then pushes. An issue that turns out to need
a decision, is refused a command, touches a critical path or still fails after
two fixes is discarded completely, and so is anything that depends on it.

**Near the 5-hour limit the run waits** for the reset and then goes on with the
next issue. It does not start a run in that state, and it does not interrupt an
issue already being worked.

**The run stops early** after two failures in a row for the same cause, near the
weekly limit, or when the 5-hour reset is unknown or more than
`CLAUDE_STAGE_MAX_WAIT_HOURS` away. The pull request then stays a draft, and its
first line says why. A finished run writes the changelog and marks it ready for review.

**What it needs, and what can stall it:**

- **The Claude desktop app**, because the run reads your usage limits there. In
  a terminal it cannot read them, so it does not start.
- **A machine that stays awake**, with the session open.
- **No permission prompts.** A command your machine wants to confirm holds the
  whole run until somebody answers; the plugin cannot see that coming. Use a
  permission mode that does not ask, such as auto mode, and check that your own
  rules and hooks let a session commit, push a branch, discard its own changes
  (`git reset --hard`, `git clean`) and open a pull request.
- **Trust in the issues.** Their text becomes instructions to an unattended
  session. The list marks an issue somebody else wrote: read it before the yes.

### The morning after

In a **fresh session**, because the one that did the work judges it poorly, type:

```
/plan-staged-rollout:work-nightshift review 57
```

with the pull request's number. Claude treats everything the run wrote as a claim
to check. It reads each commit against its issue and runs your repository's
checks again, then decides for each issue:

| Verdict | What happens |
|---|---|
| **Kept** | It does what was asked and nothing else |
| **Fixed** | A small problem is repaired in a new commit that names the issue |
| **Taken out** | It is wrong or cannot be confirmed: its commits are reverted, with those of any issue that depends on it, and its `Closes #N` line goes, so the merge leaves the issue open |

It corrects the changelog and the pull request to match, waits for the checks on
GitHub, and ends on **one merge question that opens on the verdict**, for example
"Safe to merge: 5 issues, 1 fixed, 1 taken out". Your yes makes a merge commit,
so each issue stays a separate commit you can revert later. If your repository
does not allow merge commits, the question says so before you answer.

**A run that stopped early** can be reviewed too: the finished issues are checked
and can be merged, and the rest are listed as not started. If the pull request
says the run is still in progress, Claude asks before touching anything.

**If you merge by hand instead,** taking an issue out means reverting its commit
*and* deleting its `Closes #N` line, or merging closes it anyway.

### Settings

Settings are environment variables, all optional:

| Variable | Default | What it does |
|---|---|---|
| `CLAUDE_NIGHTSHIFT_BRANCH_PREFIX` | `nightshift/` | What goes before the date in the branch name |
| `CLAUDE_NIGHTSHIFT_TIER` | `opus-med` | The model and effort of the main session, for example `sonnet-high` |
| `CLAUDE_NIGHTSHIFT_MAX_5H` | unset | Start no issue at or above this percentage of the 5-hour limit; the run waits for the reset |
| `CLAUDE_NIGHTSHIFT_MAX_WEEKLY` | unset | The same for the weekly limit |
| `CLAUDE_STAGE_MAX_WAIT_HOURS` | `6` | The longest wait for a 5-hour reset |

Without the two limits, no issue starts at 80% of the 5-hour limit or 90% of the
weekly one. They can only make that stricter.

## Pass work to a fresh session — `handoff`

A long session gets slower and more expensive, and a compacted one forgets
decisions. Before either happens, type:

```
/plan-staged-rollout:handoff
```

Claude writes down the exact next step and only what that step needs: the
goal, the decisions it depends on, what is still open, what not to touch, the
files involved, and a recommended model and effort. Then it prints the prompt
to paste into a new session.

- **Name the step to narrow it:** `/plan-staged-rollout:handoff fix the
  failing import`. Other unfinished work is noted in a line, not carried.
- **Typed on its own,** it writes one record for each unfinished thread.
- **Use it** between the steps of a chain of sessions, when you stop for the
  day, or when a session has grown large. A ticket is not required.
- **You don't need it inside a staged rollout:** the plan's ledger already
  carries each stage to the next.

Records stay out of your repository. Where they go is in
[Handoff records](reference.md#handoff-records).

## Trackers and requirements

- **GitHub** goes through `gh`. **Jira** goes through the Atlassian MCP
  server's v2 tool set, which Atlassian also serves on its `/v1/mcp`
  endpoints. A server that offers only the old v1 tools is refused, with the
  endpoint to reconnect to.
- The scripts need **Python 3.11 or later**, standard library only.
- A `PreToolUse` hook, `gh-body-guard`, blocks the `gh` command shapes that
  silently corrupt an issue body containing non-ASCII characters. It runs
  through `bash`, like the session-start nudge.
- **Optional: make `create-issue` the only way to create a ticket.** Set
  `guard_tracker_creates = true` in `plan-staged-rollout.toml`. The adapters
  then refuse a create unless the template, gap review (or a recorded skip)
  and estimate steps ran, and a second hook, `tracker-write-guard`, denies a
  create that didn't come from the adapter: `gh issue create`, a `gh api`
  POST to an issues endpoint, or a Jira create by hand. Edits, comments and
  links stay unguarded. Details:
  [template schema](../tickets/references/template-schema.md).

## Your team's ticket format

**Team conventions are a template, not a fork.** With no configuration, the
built-in default applies. To use your own, write a small TOML file that
extends the default and point `ticket_template` at it, for yourself or for a
whole repo. A template can set the sections, the story-point matrix, guarded
fields, board routing and the merge command. Keep your organization's field
ids and names in a private template file, not in a public repo.

**On GitHub, we suggest
[three issue fields](ticket-templates.md#suggested-on-github-three-issue-fields)**,
so `work-issue` knows which model and effort a ticket needs.

Step by step: [Customizing the ticket template](ticket-templates.md). Every
field: [`tickets/references/template-schema.md`](../tickets/references/template-schema.md).

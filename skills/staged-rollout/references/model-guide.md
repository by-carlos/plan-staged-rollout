# Model guide: which job gets which model and effort

This file says which model and effort a job gets, for a plan's stages and for a
single ticket. It is the only place those assignments are defined:
`/plan-stages` fills the stage index's `model` and `effort` cells from it, and
`create-issue` and `handoff` pick their recommendation from it. What a weight
check counts as Opus-class or Sonnet-class is a separate list: the skill's
*Model weight tiers*.

## The assignments

| Job | Model / effort | Criterion | Evidence |
|---|---|---|---|
| Planning (`/plan-stages`), a `mode: brainstorm` stage, a ticket that ends in a decision or a design, building work with an open design question | Opus / `high` | The result is a plan, a design or a decision, or the design of the change is still open | **Weak.** Two planning tasks, ahead on both |
| Simple building work | Sonnet / `medium` | The task says what to change, and no trigger below holds | **Good.** Matched Sonnet `high` on four tickets, about a quarter cheaper |
| Small but subtle building work | Sonnet / `high` | A small, clearly described change that is easy to get wrong: concurrent code, a live system, or an area trigger 3 or 5 names, where the consequence test below keeps it off Opus | **Weak.** Judgement. 12 of 16 logged tickets on this tier merged, which does not show that a lighter one would have failed |
| Harder building work | Sonnet / `xhigh` | Trigger 1 | **Fair.** Ahead of Sonnet `high` on 7 of 8 tickets; a tie with Opus `high` at about a third less cost |
| Troubleshooting a fault | Opus / `medium`; Opus / `high` if it stalls | The root cause is not known | **Not tested.** The maintainer's experience; the model comparison did not cover it |
| Risky building work | Opus / `medium` when the work is otherwise simple, Opus / `high` when it is otherwise harder | Trigger 3, 4 or 5, past the consequence test, with the approach settled | **Not tested.** Judgement |
| A plan's final review (`SF`) | Opus / `medium`; Opus / `high` when a stage's `## Artifacts` name a risk path | Always | **Fair, in part.** A fresh Opus `medium` review that fixed what it found added about 9 points out of 100 to Sonnet `high` builds over seven tickets and never lowered a score. `SF` mostly files findings instead. The `high` case is judgement |
| Fix round after the final review | Sonnet | `run: to-end` plans | **Not tested.** Judgement |
| Second review after the fixes | The final review's own model | `run: to-end` plans | **Not tested.** Judgement |

Do not book Haiku for building work: it had serious faults on two of four simple
tickets, and nothing shows beforehand which ticket that will be.

Where two rows are arguable, take the lighter one, and move to the next stronger
one if the work stalls. Take the stronger one only when the doubt is whether the
work is risky, or whether its cause or design is known: there a mistake costs
more than the tier it saved.

A fault whose cause is already known, or that the stage or ticket describes
clearly, is ordinary building work. A fault that Sonnet failed to fix counts as
one whose cause is not known. After a stall, change the stage's `effort` cell or
the ticket's tier to the next stronger one these rows use before running it
again: the weight check refuses any effort but the booked one.

A stage with `exec: subagent(<model>)` builds in that subagent, so the subagent
gets the model these rows give.

## The triggers

One is enough.

1. Its parts depend on each other, in one module or across several, so a mistake
   in one breaks another. A list of separate simple changes does not count,
   however long it is.
2. The root cause or the design is not known yet.
3. It changes a shared contract: authentication, a data schema, a public API,
   shared configuration.
4. A wrong result is costly or hard to reverse: data, migrations, security.
5. It names a **risk path**, as defined once in
   [`risk-paths.md`](risk-paths.md) (plus any the plan adds on its own
   `Risk paths:` line).

Trigger 1, on clearly described work, makes it harder and leaves it on Sonnet.
Triggers 2 and 4 move it to Opus. Triggers 3 and 5 name an area, so they move it
to Opus only past the **consequence test**.

**The consequence test:** would a mistake in this change be costly, hard to
undo, or do harm before anyone noticed it? If so, the change passes the test and
goes to Opus. If not, the area alone does not raise it: a small change is
Sonnet / `high`, and one that trigger 1 makes harder is Sonnet / `xhigh`. For
example, changing how a queue worker hands out jobs passes; correcting a number
it only reports does not. These always pass, however small the change:
authentication and permissions, secrets and tokens, moving money, migrations,
and data that cannot be rebuilt.

Under trigger 2, an unknown cause takes the troubleshooting row, and an open
design is Opus / `high` however small the change. With the approach settled, a
change to a shared contract that passes the test is Opus / `medium`, and one
that trigger 1 also makes harder is Opus / `high`.

In a plan, name each stage a trigger moved on one `Tier raised:` line under the
stage index, for example
`Tier raised: S2 sonnet medium → opus medium — trigger 5, deploy/ in its Artifacts`.

## A single ticket

A ticket takes the same rows as a stage: its AI prompt stands for the stage
file, and the paths that prompt names stand for `## Artifacts`. Write the tier
with the value names of the ticket's template: in the default template's
suggested block, `sonnet-medium`, `sonnet-high`, `sonnet-xhigh`, `opus-medium`
or `opus-high`. When the template has no value for a tier, take the next
stronger one it has and say so. The final review rows do not apply: a ticket has no review stage.
`work-issue` checks the written tier against the session and does not choose
one. In a batch of issues each building stage keeps the tier its ticket
proposes.

## Not assigned here

Each of these has its own single home:

- Closeout: *Launch hint* in `commands/plan-close.md`.
- The local runner's own session: *Launch hint* in `commands/plan-run-local.md`.
- A nightshift's main session: `CLAUDE_NIGHTSHIFT_TIER`, in `docs/tickets.md`.
- The plan-review lenses: the table in [`plan-review.md`](plan-review.md).
- Any other subagent: the skill or command that starts it names its model.

## How far to trust this

Measured in December 2026 on rebuilds of single finished tickets and two
planning tasks, scored blind by Opus and by Sonnet. The evidence fits a ticket
more directly than a stage of a long plan, which was not tested. Read the
evidence column with these limits:

- The set is small, with one build per setup. Run twice on each of two tickets,
  the same setup moved by 17 and 19 points out of 100.
- Sonnet / `xhigh` against Opus / `high` is a **tie on quality**, not a win.
  Cost is the reason to choose Sonnet, and it took about 1.5 times as long.
- Planning rests on two tasks.
- Troubleshooting, risk paths, security, money and live systems were not
  tested. Neither was the consequence test, which rests on three tickets, two of
  them booked too high under the earlier wording. One of those two, a list of
  separate dashboard changes, was then built on Sonnet / `medium` and merged.
- Sonnet / `xhigh` followed by a review was not tested.
- A review is not a safety net: it once missed a serious fault.
- The saving is modest. Moving the Opus `high` or higher building stages, all
  but each plan's first, to Sonnet / `xhigh` in two past plans would have saved
  at most 16% and 24% of their cost at list prices, and less with risky stages
  staying on Opus.

# Handoff — rationale

Why the `handoff` skill is shaped the way it is. Cited from `SKILL.md`; not
loaded on invocation, so it can afford the argument the skill body only
states as rules.

## Why a handoff at all: the cache-rewrite cost

Forking a session or switching models mid-session pays a **full-context
cache rewrite** on the very next turn, which costs far more than reading the
same context from a live cache, and the cost grows with the context. It is
avoidable: pay once to write down where things stand, and let the next
session read it back cold.

## Why the record is scoped to the next step, not the session

Observed failure (7 Sep 2026): a session was asked to hand off one
unresolved warning. The record carried the full session — two dated Decisions
about an unrelated rename that was already applied and verified live, plus a
seven-file `git diff --stat`. None of it changed how the next session reads
a traceback. On a large session that dumps a lot of irrelevant context into
the very artifact whose purpose is to avoid paying for irrelevant context.

The fix names the next step first and admits every other field only if it
changes how that step is executed. The old "every field fully spelled out"
constraint survives as *complete within scope, silent outside it*: scope
decides what gets in, completeness governs what scope let in. The two act
on different sets and cannot conflict.

## Why next-step vs whole-session is decided without asking

A whole-session handoff ("stopping for the day, pick all of this up
tomorrow") is legitimate, but it is not an unscoped one: it is **one scoped
record per unfinished thread**, each with its own next step, and the
admission test runs inside each thread unchanged. Finished, verified work
enters neither mode except as a hazard line. So the two modes differ only
in how many next steps they carry, and on a session with a single
unfinished thread they produce the same record — which is why no question
is needed.

The only case where the choice changes the output is several unfinished
threads under a bare invocation, and there the answer is fixed: carry all
of them, because "pick this up tomorrow" cannot mean "drop the threads I
didn't name". The alternative line — bare invocation means the whole
session, unscoped — is exactly the observed failure above. Time-of-day and
"for the day" phrasing carry no signal either way: what the next session
needs depends on what is unfinished, not on when the record was written.

## Why the ledger path keeps the same scope

The fresh-session command on the ledger path is `project-summary`, which
reads the whole ledger back to every future fresh session on the project. A
Decision written out of scope is therefore paid for on every later handoff,
not once. The ledger does legitimately want every settled call the project
made — but capturing those at the moment they are made is `project-log`'s
own job, not this skill's, and a handoff is the wrong vehicle for
backfilling it. Hence the rule: out-of-scope settled calls the ledger lacks
get one conversational offer to log them separately, and never ride in the
handoff.

## Why `project-summary` and not `project-catchup`

`project-summary` is the deliberate choice over `project-catchup`:
`project-catchup` reads a delta since some prior checkpoint, which a
genuinely fresh session has no use for, while `project-summary` is
documented as the full-state overview for someone with no prior context —
exactly what a fresh session is.

## Why the record lives outside the repository

**Never a file inside the repository.** A `HANDOFF.md` at the project root
shows up in `git status` and gets swept into an unrelated commit; it also
forces a per-repo `.gitignore` edit on every project the skill is ever used
in. The record is session state, not project content, so it lives with the
rest of Claude's per-machine state.

## Why no overwrite guard and no `latest.md`

**No overwrite guard is needed, and none is added.** The timestamp and
session id make the filename unique per session per minute, so concurrent
handoffs — two sessions working the same repo at once, which is normal with
worktrees — cannot collide or silently clobber one another. Deliberately
*not* maintained: any `latest.md` or similar fixed-name pointer, since two
sessions handing off at once would race on it and one record would become
unreachable. The full path is printed in §5 instead, so nothing has to be
looked up.

## Why the handoff offers to archive the old session

**Each turn the new session ends wakes the old one, billed on its whole
context** (desktop app, verified 2026-12-11). The point of a handoff is to
stop paying for a large context, so leaving the old session linked and idle
defeats it. Archiving it leaves a card-started session running and unlinks
it; such a session cannot be detached, and does not need to be. The app
requires an explicit yes, so the skill asks once, in the end-of-turn question
it already shows, never a second dialog. The archive waits for the first wake
when a card was used, because before that the new session may not have
started; and it is the last call, because archiving `"self"` ends the
conversation before the call returns.

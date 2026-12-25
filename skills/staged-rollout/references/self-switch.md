# Offering to switch this session's model and effort

The one procedure every weight check in this plugin uses when the session it
runs in is on the wrong model or effort: `/stage-run`'s weight check,
`/plan-stages`' weight gate, `/plan-run-local`'s opening notice and
`work-issue`'s and `work-nightshift`'s model checks. Each caller decides **whether** there is a
mismatch and **what** the session should be on; this file says how the
session offers to fix it in place. The `RUNNER.md` template carries a compact
copy of the same steps, because a plan must run with no plugin installed.

## When it applies

- **Attended sessions only.** A session started with `--unattended`, by a
  driver, a schedule or any other launch with nobody to answer, never offers
  a switch: it stops as its caller says.
- **Only where the app can do it.** Load the two tools with one `ToolSearch`
  call, query
  `select:mcp__ccd_session_mgmt__set_session_model,mcp__ccd_session_mgmt__set_session_effort`.
  They exist in the Claude desktop app only. If the search returns neither,
  skip straight to **The fallback**; say nothing about the tools.

## The ask

One `AskUserQuestion`, header `Switch`. The question names what this session
is on and what it needs, in one plain sentence, for example *"This session is
on Opus / high; stage 2 needs Sonnet / low. Switch this session now?"*
Options, recommended first:

1. **"Switch to \<model> / \<effort> (Recommended)"**
2. **"Stop"**: the caller's stop, unchanged.

A caller whose check only advises (the `/plan-run-local` notice) may add one
more option between the two, such as "Run on \<current model> / \<effort>",
and says so where it calls this file.

**A caller that skips the ask** (`work-issue`'s and `work-nightshift`'s
model checks and `/stage-run`'s weight check, with the `PLAN.md` template's copy) has no
alternative to offer but its stop, so the app's own confirmations are the
question: asking first would cost the person one more click for the same
decision. It writes one plain line instead, naming what will switch and
why, for example *"Ticket needs Sonnet / low; this session is Haiku /
medium — the app may ask to approve each switch"*, then goes straight to
**The switch**. When the model and effort already match, it says so in one
line and makes no call. A denied confirmation is a declined switch: **The
re-check** finds the mismatch and goes to **The fallback**, the caller's
stop.

## The switch

On the first option (or straight after the line, for a caller that skips
the ask), in **one message**, call only what differs, model first, then
effort:

- `set_session_model` with `session_id: "self"` **only** when the model must
  change. The `model` argument is the app's id for that family, the newest
  one the system prompt names (for example `claude-sonnet-5-5` for Sonnet).
  When the result refuses the id and lists the valid ones, pick that
  family's newest and call once more.
- `set_session_effort` with `session_id: "self"` **only** when the effort
  must change (`med` is `medium`).

An effort-only mismatch never touches the model, and a model-only mismatch
never touches the effort; the ask's first option names only what will
change ("Switch effort to low (Recommended)" when a heavier model is
allowed to stay). A caller whose target is a model (the `/plan-run-local`
notice) names both. The app may ask the person to confirm each call, so
an unneeded call can cost them an extra confirmation.

## The re-check

Call `mcp__ccd_session_mgmt__get_session` with `session_id: "self"` and read
`model` and `effort`. The switch applies from the next request, mid-turn: the
system prompt's model line and `CLAUDE_EFFORT` both reflect it. Then run the
caller's check again from its start, as a **go** would. A match carries on
with no further question. Still a mismatch (the person declined a
confirmation, the app refused, or the read-back differs): go to **The
fallback**. Never offer the switch a second time in the same check.

## The fallback

The caller's existing manual line: name what the session is on and what it
needs, and tell the person to switch in this session's model menu (`/model`
in a terminal) and then type **go** (or just **.**). A **go** re-runs the
check; it never overrides it.

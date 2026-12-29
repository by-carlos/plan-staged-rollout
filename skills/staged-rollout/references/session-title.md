# Session titles

A skill or command that starts a piece of work names its session, so the
desktop app's sidebar tells one run from another.

## How

Load `mcp__ccd_session_mgmt__set_session_title` with `ToolSearch` when it is
deferred, and call it with `session_id: "self"` and the title. Where the tool
does not exist, or the call is refused or declined, carry on without a word:
never retry, never ask, and never mention it. A subagent never names a
session, and neither does a session launched with `--runner local` (the
driver names those with `claude -n`).

## Titles

| Run | Title |
|---|---|
| `work-issue` | `#<N> <ticket title>` (Jira: `<KEY> <ticket title>`) |
| `work-nightshift` | `Night shift <YYYY-MM-DD>` |
| `/stage-run` | `<slug> S<N>/<total>: <stage name>` (review stage: `<slug> SF: <stage name>`) |
| `/plan-stages` | `<slug>: planning` |
| `/plan-close` | `<slug>: closing` |
| `/plan-run-local` | `<slug> run: S<first>-S<last>` (one stage left: `<slug> run: S<N>`) |
| `/plan-run-cloud` | `<slug> cloud run: S<first>-S<last>` |

`<slug>` is the plan branch without `plan-`. A date is today's in the
operator's time zone (the session context names it when the machine's clock is
in another one). Drop a leading `[...]` tag from a ticket title.

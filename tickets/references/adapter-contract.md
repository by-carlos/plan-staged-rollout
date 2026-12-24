# Tracker adapter contract

One adapter per tracker (`github`, `jira`). Each is a Python script in
`tickets/scripts/`, standard library only, shared by `create-issue` and
`work-issue`. Both skills talk to a tracker **only** through its adapter.
This file is the contract the adapters implement and the skills rely on.

## Why a script sits between the model and the tracker

Posting is deterministic. The pipeline is fixed:

1. A script builds the payload and validates it.
2. The model passes the payload to the tracker unchanged.
3. A script reads the ticket back and diffs every field.
4. The script repairs once if needed.

The model never composes a tracker call by hand. It also never retypes a
field value that a script produced.

## Two transports

| Transport | Used by | Who performs the call |
|---|---|---|
| `direct` | GitHub | The adapter calls `gh api` itself, with the body sent as UTF-8 on stdin. |
| `relay` | Jira | The adapter prints a **call spec**. The model makes exactly that tool call and saves the raw result to a file. The adapter reads the file. |

A Jira call has to go through MCP because only the model can call an MCP
tool. The relay keeps it deterministic. A call spec is:

```json
{"tool": "<full tool name>", "arguments": { ... }, "result_file": "<path>"}
```

The model passes `arguments` verbatim. When a relayed call fails, the model
writes the error text to `result_file` the same way, so the adapter can
classify it.

## Shared data shapes (JSON, UTF-8)

**Ticket** is the normalized form that both directions use:

```json
{
  "tracker": "github | jira",
  "target": {"repo": "owner/name"} ,
  "key": "existing key or number, absent before create",
  "url": "...",
  "type": "Story",
  "title": "...",
  "body": "markdown",
  "sections": {"Context": "...", "Acceptance Criteria": "..."},
  "labels": ["..."],
  "priority": "Medium",
  "estimate": {"kind": "points", "value": 3},
  "fields": {"<template field key>": "<value name>"},
  "parent": "key",
  "links": [{"kind": "blocks", "direction": "outward", "target": "key"}],
  "state": "open",
  "assignee": null
}
```

A fetched Ticket also carries `has_ai_prompt`, `ai_prompt` (the AI prompt
section's text, or `null`) and `ai_prompt_section` (that section's title, or
`null`). Both adapters return these same three keys, filled by
`ticket_core.ai_prompt_of`; an empty section is no prompt. `work_core.py` reads
them as they are.

In a fetched GitHub Ticket a link's `target` is a bare number for an issue in
the ticket's own repository, and `owner/repo#N` for one elsewhere.

For Jira, `target` is `{"site": "...", "project": "KEY"}`.

A **draft** is a Ticket plus an optional `draft_notes` object, which is never
rendered or posted:

```json
"draft_notes": {
  "kind": "build",
  "open_choices": [],
  "confirmations": {"<field key>": "<value name the user explicitly chose>"},
  "waivers": ["<check>: <why the user waived it>"],
  "investigated": true,
  "read": ["src/report.sql", "the reports page"],
  "provenance": {"tool": "...", "session": "..."},
  "source_key": "ABC-123"
}
```

`kind` is required: `build`, `spike` or `decide`. `check` requires a title
that opens with `[Spike]` or `[Decide]` for those two (after a template's
`prefix_one_of`), and refuses both tags on a build ticket. `open_choices`
lists the choices only a person can make that nobody has made yet. `check`
refuses a build ticket while the list has an entry, so no adapter builds one;
`prepare`, `batch-review-prompt` and `render` carry on, because the user
answers the choice under the drafted ticket. No tracker is told the kind: the
title tag is all that lands.

The work counts as **investigated** when `investigated` is true or `read`
lists anything (`ticket_core.investigated`). `read` is how a delegated
drafter's reading reaches the session that posts: the drafter lists the
files, paths or systems it actually read, or that the asking session read
and listed as sources in `findings.md`, and both adapters and `estimate
--draft` honour it. A gate on `set_only_if = "investigated"` reads this and
nothing else.

`source_key` is optional: the key of the existing ticket this draft is a
rewrite or split of. Jira only; the GitHub adapter ignores it. When set,
`duplicates` also searches for that key in the Jira key and text fields.

`confirmations` is where `build` looks for the record that a guarded value
was confirmed. The tracker-independent checks and the body rendering live in
`scripts/ticket_core.py` (`check`, `render`); an adapter's `build` calls them
rather than re-implementing them. That includes the estimate's `ceiling` and
`split_above`: a draft above either fails `check` on every tracker.

A link's `direction` is from this ticket's side: `outward` means "this
ticket blocks the target", `inward` means "the target blocks this ticket".
A `relates` link has no direction: it is symmetric, and the draft may omit it.

**Batch references.** In a batch run every draft has its own subfolder of
one run folder, and a draft may name a sibling draft that has no key yet as
`@batch:<subfolder>`, where `<subfolder>` is the sibling's folder name
(letters, digits, `.`, `_` and `-`, starting and ending with a letter or
digit):

- as the whole value of `parent`, or of a link's `target`;
- anywhere in a section's text, for the link to the parent in the body.

`check` (with the draft's folder, which it takes from the `draft.json` path)
accepts a reference only when `<run folder>/<subfolder>/draft.json` exists,
is not the draft's own folder, and following the references from draft to
draft never leads back to this one. A creating adapter writes `posted.json`
in the draft's folder as soon as the ticket exists:
`{"key": "...", "url": "...", "repo": "owner/name"}` (`repo` on GitHub
only). `build` (`ticket_core.resolve_batch`) reads each referenced
sibling's record and puts its key in place of the reference: on GitHub the
number in `parent`, the number or `owner/name#N` in a link target, and
`#N` or `owner/name#N` in the text; on Jira the key everywhere. A GitHub
parent must be in the same repository. A sibling with no record yet stays
pending: `render` and the review prompts show it as `new: <its title>`, and
GitHub's `build` lists it in the payload's `batch_pending` with a warning so
the approval preview still builds; `create`, `update`, `link` and `post`
refuse such a payload with exit 1, naming the draft to post first. Jira's
`build` is the step before the create, so it refuses a pending reference
itself. The draft file is never rewritten: the references stay, and the
posting order follows them. A plain key or number behaves as before.

**Result** comes from every write operation:

```json
{"status": "VERIFIED | REPAIRED | FAILED", "key": "...", "url": "...",
 "fields": [{"name": "...", "expected": "...", "actual": "...", "ok": true}],
 "message": "one line for the user"}
```

## Operations

Each one is a subcommand: `python3 scripts/<tracker>_adapter.py <op> ...`.
Input comes as a JSON file path or on stdin; output goes to stdout as JSON.

| Op | Writes? | What it does |
|---|---|---|
| `detect` | no | Checks what this session can reach. GitHub: `gh auth status`, plus the repo's visibility (a public repo raises the publication warning). Jira: takes the list of tool names the session has, and returns the tool-name prefix and the v2 tools to call. With no Atlassian tools present, it returns `not-configured`; with only the retired v1 tool set, it returns `unsupported` and names the v2 endpoint to reconnect to. |
| `build` | no | Takes a draft Ticket and the resolved template, and returns the create payload: a call spec for relay, or the exact `gh api` input for direct. Returns every validation error at once: a missing required section, a value outside a scale, an unknown field, or a guarded value with no recorded confirmation. Batch references are resolved here (see **Batch references** above). |
| `duplicates` | no | Returns a search for likely duplicates (same title words, same source ticket, same external reference). Jira searches children first, then the draft's `source_key` in the key and text fields, then the title's keywords: every word longer than three letters that is not a common stop word, combined with OR. Hits come back with `words_matched` and are ranked source key first, then by words matched. The skill shows the hits and asks before creating. |
| `create` | **yes** | Posts the built payload. It needs `--confirm`, which the skill passes only after the user's yes. Once the ticket exists it writes `posted.json` in the draft's folder (GitHub: beside the payload), for a sibling's batch reference. |
| `post` | **yes** | GitHub only. A new ticket's whole write sequence in one call: `detect`, `build` (saved as `payload.json` beside the draft), `create`, `set-fields`, `link` when the draft has links or a parent, and `comment` when `--comment-file` is given. It takes `--template`, `--draft`, optional `--repo`, `--board` and `--comment-file`, and `--confirm`. Each step is the same op as its own subcommand, so each ends in its own read-back and diff. It stops at the first step that fails or does not verify and reports every step, with `remaining` naming the ops that did not run. |
| `update` | **yes** | GitHub: rewrites an existing issue's title and body from a `build` payload (`--payload`, `--number`, `--confirm`), reads it back, diffs title and body and makes at most one repair, like `create`. Labels, type, board fields and links are not touched. Jira has its own `update` (see below). |
| `set-fields` | **yes** | Sets fields that the create call cannot carry: GitHub issue fields and Projects board fields, or Jira fields that are not on the create screen. |
| `link` | **yes** | Creates links and the parent. It creates the first link, reads it back to confirm the direction, and only then creates the rest. |
| `comment` | **yes** | Adds a comment, such as the estimate attribution comment, then finds it on the ticket again and compares its text. |
| `pr-create` | **yes** | GitHub only. Opens a pull request from `--repo`, `--base`, `--head`, `--title` and a `--body-file` the adapter reads as UTF-8, then reads the pull request back and compares title, base, head and body (`VERIFIED` or `FAILED`, with `number` and `url`). Without `--confirm` it prints the payload and posts nothing. It is the body-safe replacement for `gh pr create --body-file`, which `gh-body-guard` denies. |
| `fetch` | no | Reads one ticket into a Ticket, sections parsed, with its comments as `thread`, for `work-issue`. Sections are parsed only outside `untrusted-evidence` marker blocks; GitHub also returns `author` and `author_is_bot` on the ticket and on each comment, and `updated_at` on the ticket. It also returns the AI prompt as `has_ai_prompt`, `ai_prompt` and `ai_prompt_section`. |
| `gather` | no | GitHub only. Reads every issue a run needs, named by `--issue` or found by `--search`, across one or more `--repo`s, in one invocation: body, labels, state, type and comments of each issue, plus each repo's label list. Writes one markdown file to `--out` and prints its path and counts. A run builds it once and hands the path to every drafting subagent. |
| `transition` | **yes** | Jira only. Moves a ticket to a named status through a workflow transition that leads there, then reads the status back. GitHub's status lives on the board and goes through `set-fields`. |
| `wait` | no | Jira only. One check of whether a blocking ticket is done, for `work-issue --after`; the session calls it again on each tick. GitHub's wait is a background `gh` loop in the skill. |
| `readback` | no | Like `fetch`, but asks for every field the payload set, **by explicit field id**. Create and edit responses do not echo custom fields, so a write is never confirmed from its own response. |
| `diff` | no | Compares the expected Ticket with the read-back one and returns the per-field list in the Result shape. Whitespace and markdown are normalized; any other difference is reported, not silently accepted. |
| `repair` | **yes** | Makes one corrective write for the mismatched fields, then runs `readback` and `diff` again. Fields with `repair.after_seconds` (automation overwrite) are read only after that wait. There is **one** repair, never a loop. A mismatch that is still there afterwards is `FAILED`, and the message names each field. |

Every write op ends with a read-back, `readback` + `diff` (Jira's
`comment` and `transition` read back the comment or status they wrote), and returns `VERIFIED`
(matched first time), `REPAIRED` (matched after the one repair) or `FAILED`.

## Safety rules every adapter follows

- **No write without `--confirm`.** The skill holds the gate. The flag is
  the record that the gate was passed.
- **Never retry a create blindly.** If a create's outcome is unknown (a
  timeout, or a lost result), run `duplicates` for the exact title before
  anything else. Post again only if it finds nothing and the user says yes.
- **Guarded fields:** `build` rejects a guarded value (`confirm_values`)
  unless the draft records the user's explicit answer for that field. A
  missing answer means unset, never the guarded value.
- **Encoding:** bodies are UTF-8. GitHub bodies go on stdin
  (`gh api --input -`), never through `--body-file`, `-F` or `@path`, which
  double-encode on Windows.
- **No secrets on disk or in output.** Adapters never read or print tokens.
  GitHub uses `gh`'s own login and Jira uses the MCP session's OAuth.

## When writes are denied

A write can be denied by a permission rule, a hook, a managed policy, a
read-only MCP server, or a missing scope. When that happens, the adapter
exits with code `3` and this message, filled in:

> Writes to <tracker> are blocked in this session (<what blocked it: hook,
> policy, permission, read-only server>). Nothing was posted. The validated
> payload is saved at <path>. Post it from a session where writes are
> allowed, or paste it in by hand.

Then the skill stops. **It never falls back** to curl, to the REST API, or
to a different tool or server. A denial is an answer, not an obstacle.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success (for writes: `VERIFIED` or `REPAIRED`) |
| 1 | Validation error in the input or the template; nothing was sent |
| 2 | Tracker error (a call failed or returned something unexpected), or `FAILED` after the repair |
| 3 | Write denied (message above) |
| 4 | Tracker not reachable, not configured, or an unsupported tool set (`detect`) |

## Jira specifics (S3)

- **Field placement.** `createJiraIssue` takes `summary`, `description`,
  `priority`, `labels`, `parent` and `assignee` (`{"id": <accountId>}`) at the
  top level and custom fields in `fields`, a list of `{"id", "value"}`.
  `editJiraIssue` puts everything the adapter sets in that same list, and a
  `null` value clears a field. Neither has `additional_fields`. The tests check
  both calls against a kept copy of the schemas,
  `scripts/tests/fixtures/jira/tool-schema-v2.json`.
- **v2 tools only.** `createJiraIssue` takes `issueType` and `assignee`,
  and the server adds `discover` and `executeRead` / `executeWrite` /
  `executeDestructive`. Atlassian serves these tools on the `/v1/mcp`
  endpoints too ("existing v1 connections automatically start to expose and
  use v2 tools", per the [Atlassian MCP server README](https://github.com/atlassian/atlassian-mcp-server#how-it-works)),
  so the retired v1 tool set (`issueTypeName`, `addCommentToJiraIssue`,
  `createIssueLink`) is not supported. `detect` refuses a server that offers
  only those tools, with exit 4 and status `unsupported` (issue #199).
- **Prefix:** at least three tool-name prefixes exist in the wild. `detect`
  finds the one present at runtime and never hard-codes one.
- **Body:** markdown with `contentFormat: "markdown"`, which applies only
  to `description`. Other rich-text fields need ADF and are out of scope
  unless a template declares one.
- **No REST path in this plan.** The contract leaves room for a REST
  backend: a third transport would reuse every op above, but none is built.
- **Not supported:** attachment upload (the OAuth token cannot do it).

### As built (S3): `scripts/jira_adapter.py`

- **The relay loop.** Every op works over a run directory (`--run`), which
  holds `payload.json`, `state.json` and `results/`. While an op needs
  calls made, it prints `{"status": "RELAY", "calls": [<call spec>...]}`
  with exit 0. The skill makes each call unchanged, writes each raw result
  (or the error text) to its `result_file`, and runs **the same command
  again**. Any other `status` is the op's answer. Re-running is always safe:
  an op resumes from the result files already present, and never re-emits
  a create whose result file exists.
- **`create` runs the whole write:** create, then the first link, a
  read-back of that link's direction, the remaining links, the estimate
  comment, the read-back (after the template's `repair.after_seconds`
  wait), the diff, and at most one repair edit. `repair` is the same driver.
  `set-fields`, `link` and `comment` prepare their own run and use it too.
- **`update`** (added in S7) rewrites an existing issue from a full draft:
  title, description, priority, labels, parent and template fields in one
  edit, then the estimate comment (`--no-comment` skips it when the points
  have not changed since it was posted) and the same read-back and diff. It never
  changes the issue type and never re-creates links. GitHub's `update` is
  smaller: it rewrites the title and body only (see GitHub specifics).
- **`fetch`** (comments added for issue 196) also reads the comments into
  `thread`, oldest first, through `listJiraIssueComments`. When they
  were cut off or could not be read, `thread_note` says so and the
  ticket is still returned. It also returns
  `status_category` (`new`, `indeterminate` or `done`) and `resolution`.
- **`comment`** finds the posted comment on the ticket again and compares
  its text before it reports `VERIFIED`.
- **`transition`** reads the current status and the transitions open to
  this user, and picks the one whose **target status** has the requested
  name, case-insensitive (a transition's own name often differs). It makes
  that transition only with `--confirm`, then reads the status back. A
  ticket already in that status is not moved (`changed: false`). When no
  transition leads there it exits 2, naming the statuses reachable now.
- **`wait`** makes one status read per call and answers `WAITING`,
  `CLEARED` (status category `done`), `ABANDONED` (done, with a resolution
  such as Won't Do or Duplicate) or `TIMEOUT` (after `--hours`, 24 by
  default, and at least one check). The status category is the only input.
  A failed read is retried on the next two calls before it stops the wait.
  No background process can call the MCP, so the session paces the calls.
- **The template it takes is the resolved one** (`ticket_template.py resolve`
  output, or a bare resolved template). The adapter does not resolve
  layering. Its tracker-independent checks and body rendering are
  `ticket_core.py`'s.
- **Verified live, v2, 2026-10-08:**
  - `getJiraIssue` with explicit `fields` honours custom field ids. They
    come back under `fields.customFields`, keyed by field **name**, each as
    `{"id": ..., "value": ...}`. An empty field has no `value`. A select is
    `{"value": ..., "id": <option id>}`.
  - The same explicit list silently drops `issuetype`, `labels`, `parent`
    and `issuelinks`, with or without `fieldsByKeys`. `executeRead` with
    `responseFields` returns scalars and string arrays (`issuetype.name`,
    `labels`) but not objects (`parent`, `issuelinks`). Only the `evidence`
    view returns parent and links, at roughly 5 KB per issue. So the
    read-back is one call by explicit ids plus one small `responseFields`
    call, and the large evidence call only when a parent or link was set.
  - Issue links go through `executeWrite` with `createJiraIssueLink`,
    which takes the link type **name** (`linkType`), `inwardIssue` and
    `outwardIssue`. "`inwardIssue` Blocks `outwardIssue`".
- **Denial classification** is by the error text the model saved: a hook,
  a read-only server, a policy, or a permission/scope refusal gives exit 3
  and the message above. Any other error gives exit 2. A create with an
  unknown outcome (timeout, empty or keyless result) searches for the exact
  title instead of posting again.

## GitHub specifics (S4)

Implemented in `scripts/github_adapter.py`; tests in `tests/`.

- **Read-back.** `create` and `comment` compare the body in the POST
  response, so a write costs no extra call, and PATCH once if it differs.
  The comparison normalizes only line endings (GitHub stores CRLF) and
  whitespace at the very end of the text. `readback` re-reads the title,
  body, labels and type, the issue fields over REST, and the board fields by
  field name through one GraphQL query on this issue. `gh issue view --json projectItems` omits
  custom fields and would report a correctly set field as empty.
- **Body guard.** `hooks/gh-body-guard` denies `gh issue|pr create|comment|edit`
  with `--body-file`, `-F` or `--body "@path"`. It fails open: anything it
  cannot parse is allowed. `gh api` is never touched. Its denial names the
  adapter, and for `gh pr create` the exact `pr-create` command.
- **`update`** is `create` for an issue that already exists: it reads the
  issue first and refuses a pull request, PATCHes `title` and `body` only
  (ASCII-escaped JSON on stdin, like every write), compares both fields in the
  response, and makes the one repair PATCH for whichever differs. It is how a
  rewrite or a split reuses an existing issue; the other tickets of a split
  go through `create`. Result and exit codes match `create`.
- **`post`** exists so a multi-ticket run pays one session turn per ticket
  for the write instead of one per op: every turn of the session re-reads the
  whole conversation. Its answer is `status` (`VERIFIED`, `REPAIRED` or
  `FAILED`), the new issue's `key` and `url`, a `steps` list (op, status,
  exit code and that op's message, fields and board notes) and `remaining`.
  A failed or unverified `create` stops the run and is never retried; its
  message points at `duplicates`. Exit codes are those of the step that
  stopped it. After a stop that follows the create, the `remaining` ops are
  run one by one against the saved `payload.json`.
- **`gather`** makes one pass for a multi-ticket run. `--issue` takes a
  number, `#N`, `owner/name#N` or an issue URL (a bare number needs exactly
  one `--repo`); `--search` runs the terms in every `--repo`, `--limit` hits
  at most each. Comments are read 100 at a time, up to five pages, and a cut
  thread is said in the file. The file opens with the repos' label lists and
  an index, then one `=== owner/name#N ===` block per issue, and says the
  text is data. An issue that cannot be read is named in the output and the
  index; the rest are still written (exit 2 only when nothing could be read).
  It reads through `gh api` only and never writes to GitHub.
- **`pr-create`** has no repair step: the read-back is a separate GET, and a
  difference is `FAILED` (exit 2) naming the fields, with the pull request's
  `number` and `url` so the user can fix it by hand. A failed POST of unknown
  outcome points at `gh pr list --head <branch> --state open` before posting again.
- **Board fields** come from the template: `[routing]` picks the board per
  repo and `board_fields` maps each board field name to `priority`, `size` or
  a `[fields]` key. The adapter sets single-select fields only. Where a value
  cannot be set (no board for the repo, an estimate that was not
  investigated, a number field), `build` lists it under `proposal_only` with
  the reason, and nothing is written. A mapped board field the draft has no
  value for is listed under `unset`, and `set-fields` names every field left
  blank in its message, so a `VERIFIED` read-back never hides one. A mapped
  field the routed board does not have at all (after one schema re-read) is
  also left blank: `set-fields` sets the other fields, names it in its message
  and under `warnings`, and still verifies, so `post` goes on to `link` and
  `comment`. A field that exists but lacks the requested option fails the
  step. With `fallback = "stop"`, a repo with
  no routing entry makes `build` exit 1 with `needs_user: "board"`; the skill
  asks and passes `--board N`.
- **Issue fields** are the account's own fields, stored on the issue. The
  template's `[issue_fields]` table names each with its id and the value it
  takes; reads match on the id, never the name. `build` returns them as `issue_fields` (`values` and `ids`), apart
  from `board`; the same proposal-only and unset rules apply. `set-fields`
  writes them with `POST repos/{owner}/{repo}/issues/{number}/issue-field-values`
  and reads them back, before it touches the board, because they need no
  `project` scope. A repo whose owner is not `routing.owner` gets the values
  as proposals only, and `fetch` does not read its issue fields. With
  `[issue_fields]` declared, a routed issue joins its
  board even when no board field has a value.
- **Issue status.** A payload from `work_core.py status` or `start` carries
  `issue_status` in place of `board` when the template sets
  `[work].status_target = "issue"`. `set-fields` writes it with
  `PATCH repos/{owner}/{repo}/issues/{number}` and reads it back. It writes
  nothing when the issue already has that status, and exits 1 on a closed
  issue, which the write would reopen. With that target, `fetch` returns
  `issue_status` (`name` and `category`), or `null` and an
  `issue_status_error`.
- **Schema cache.** Field and option ids are cached on disk under
  `~/.claude/cache/tickets/` (or `TICKETS_CACHE_DIR`). A miss re-reads the
  schema once before it is believed. `item-list` is never called.
- **Labels are never created.** GitHub creates an unknown label silently
  when an issue is posted with it, so `create` lists the repo's labels
  first and exits 1 if one is missing.
- **Type** is sent only when the repo offers an issue type of that name
  (`repos/{owner}/{repo}/issue-types`, which answers for user-owned and
  organization repos alike); otherwise `build` lists it as a proposal.
- **Links.** `blocks` links use the issue-dependencies endpoint, which works
  on older `gh` releases too: `inward` records the target as blocking this
  issue, `outward` records this issue as blocking the target. The first is
  read back before the rest. A target is a number, `#N`, `owner/name#N` or
  an issue URL. A `relates` link takes no direction: it goes through the
  GraphQL `addRelatesTo` mutation (both issues' node ids are read first, and
  the target may be in another repository) and is read back through the
  issue's `relatesTo` connection; the first one is verified before the rest.
  A parent uses the sub-issues endpoint. Other kinds exit 1.
- **`fetch`** returns the Ticket plus `thread` (the comments). Pass
  `--with-board` to include board fields. With `[issue_fields]` declared it
  also returns `issue_fields`, the values by field name, puts each into
  `priority`, `estimate` or `fields`, and drops a board column of the same
  name. When they cannot be read, `issue_fields` is `null` and
  `issue_fields_error` says why. On a `gh` too old for the type,
  parent and dependency fields, they are read through REST.
- **`detect`** warns on a public repo and exits 4 when issues are disabled.

## Not designed out: stage-to-issue linking

`fetch` returns every link, and `link` accepts any kind a template declares.
A future `stage` link kind (ticket ↔ stage file) needs no new op.

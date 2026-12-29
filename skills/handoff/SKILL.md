---
name: handoff
description: 'Writes a handoff record scoped to the exact next step so a fresh session can pick up cold. Use when the user runs /handoff, or after the user says yes in a dialog offering a handoff before auto-compaction. Never start it without that yes.'
---

# Handoff

Write down what the next session needs — nothing the current session merely
did — and print the command that starts it. The rationale and the failures
behind each rule: `docs/rationale.md` beside this file; read it when changing
the skill, not when running it.

## Reporting

**Deliverables:** the record (ledger entries through `daikenja:project-log`,
or the file under the Claude home's `handoffs/`, §5) and the fresh-session
prompt. They follow their own format: no conversation markers, no chat
phrasing, no session asides.

**Conversation:** the notices, the offers and the model/effort line use the
user's own conversational conventions.

## 1. The record

Fill this template, top to bottom. The first field decides every other one.

- **Next step** — one concrete action a fresh session can start typing a
  tool call from. Never "continue working on X".
- **Goal** — the outcome that step serves, one sentence, when the step alone
  doesn't say what "done" looks like.
- **Decisions** — dated settled calls the step would be done differently
  without, with the reason when the reason matters. A call already applied
  and verified is history: out.
- **Open items** — unresolved things the step depends on or must not
  silently close, plus **hazard lines**: out-of-scope state the next session
  could damage or be misled by, as one line each naming the state and the
  action to avoid — e.g. *uncommitted work on `main` from an unrelated
  rename, awaiting live sign-off — don't commit it*. Never its history.
- **Files touched** — the files the step reads or edits. Not the branch's
  `git diff --stat`.
- **Recommended model/effort** — always present, flagged certain / likely /
  guessing, picked from
  `${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/references/model-guide.md`.
  Design or open-tradeoff continuation wants more effort than a mechanical one.

Admission test for every candidate line: *does the next session act
differently for knowing this?* No → dropped, not summarized. A field left
empty by that test reads `none`, so it is seen as checked, not forgotten;
Next step and model/effort are never `none`. Every line that is admitted is
spelled out in full — no reference to this conversation.

**Say whose word a line is.** A decision, limit, name or number the user gave
says so (*the user chose the parent epic*). One this session concluded or
assumed says that instead, with its source when it has one. The next session
cannot tell them apart, and would treat a guess as something the user asked
for.

**Nothing to hand off** (no next step beyond "start") → say so in one line;
write nothing.

## 2. Mode

- `/handoff <named step>` → one record for that step. Other unfinished
  threads become hazard lines: *also unfinished: X — not carried here*.
- Bare `/handoff` → count unfinished threads (work the *next session* has a
  concrete action on; work awaiting only the user's own sign-off is a hazard
  line, not a thread). One → one record. Several → one record per thread,
  in resume order, each scoped by §1. Never ask which.

## 3. Destination

Read `~/.claude/daikenja/daikenja.yaml`. Missing or malformed → §5. Match the
working directory against each project's `paths` (or `path`), longest prefix
wins. Match → §4; none → §5.

## 4. Ledger path

Only `daikenja:project-log` writes a ledger. Hand it, via the Skill tool,
material already classified — so it labels the write `project-log via
handoff` — and let its own proposal-then-wait flow run; never assume
approval.

- Each admitted Decision → a proposed Decision.
- Each record → one proposed Open item: next step, then open items and
  hazard lines, then files, then model/effort.

Settled calls the ledger lacks but the step doesn't need: offer once, in one
line, to log them separately. They never ride in the handoff.

Fresh-session prompt, printed once the write is confirmed (§6 says how):

```
/daikenja:project-summary <project-key>
```

## 5. Plain-file path

`<claude-home>/handoffs/<repo-slug>/handoff-<YYMMDD>-<HHmm>-<sid8>.md`

`<claude-home>` is `$CLAUDE_CONFIG_DIR` when that variable is set, `~/.claude`
otherwise, resolved to its real absolute path before it is written anywhere:
forward slashes, never `~` or a variable name, and on Windows the drive-letter
form (`C:/...`), never `/c/...`. `<repo-slug>` is the basename of the
git toplevel (or the working directory); time is local; `<sid8>` is the first
8 characters of the session id. Create the directory if needed. Never a file
inside the repository; never a `latest.md` pointer.

Content: `<!-- written by plan-staged-rollout:handoff -->`, then per record
the §1 fields in order (Next step block first when there are several
records), then one provenance line: date, session id, project root.

Fresh-session prompt:

```
Read <that absolute path> and pick up the next step it names.
```

"Read", never "Execute".

**Next session's title.** Read this session's title
(`mcp__ccd_session_mgmt__get_session`, `"self"`) and add ` · part 2`, or raise
the number a title already ends in (`· part 2` becomes `· part 3`). Put
`Session title: <title>` in the record under the Next step block, followed by:
*name your session this with `mcp__ccd_session_mgmt__set_session_title`,
`session_id: "self"`; skip it silently where that fails.* Without those tools,
leave the line out.

## 6. Stop

The user is already inside Claude, so the prompt is printed **without** a
`claude` prefix — it is pasted into a new session, not a shell. Below the
prompt, one line gives the recommended model and effort from the record
(e.g. *Run it in Opus, medium effort — likely*). Then, when
`mcp__ccd_session__start_session` is available (load it with ToolSearch if
deferred), offer the same prompt as a session card: `initiation`
`own_initiative`, `title` the next session's title from §5 (when there is
one), `fresh` context, model and effort set to that
recommendation (the card cannot raise the model above the current
session's, so if the recommendation is higher, say so in the model line and
leave `model` unset). Without that tool, stop after the model/effort line. The card
(or that line) is the end of the response. Nothing follows — except the
archive question below.

**Archive this session once the next one takes over.** Where the app can
archive sessions (`mcp__ccd_session_mgmt__archive_session`, deferred), ask
once whether to archive this session when the new one takes over: an idle
session is woken, and billed on its whole context, each time a session it
started ends a turn. Put the question in the app's end-of-turn question box
when it has one, called after the card; otherwise it is one plain line after
the card, and that line ends the response. Never a second dialog. Archive
only on an explicit yes:

- **Card started** — archive on the first wake from the new session. Nothing
  needs detaching: archiving this session leaves the card-started session
  running and unlinks it.
- **No card, or the prompt pasted by hand** — nothing will wake this session,
  so archive on the yes.

Archiving `"self"` ends the conversation before the call returns, so write
the closing message first and make the archive the very last call of the
turn. Keep-alive never arms on the turn that asks or the turn that archives.

## Failure cases

| Situation | What to do |
|---|---|
| Not a git repository, or files can't be determined | Write `unknown` under Files touched; never guess. |
| Session id unavailable | Use a stable 8-character token (hash of the start time) and say so in one line, so the printed path matches the file. |
| A legacy `HANDOFF.md` sits at the project root | Leave it. Mention it in one line so the user can delete it. |
| A file already exists at the computed path | Same session, same minute: overwrite. Never add a suffix — it breaks the printed path. |
| `project-log` proposal rejected or partly approved | Write nothing more there. Ask whether to write the plain file (§5) instead. |
| Tempted to carry the diff or the session's history "for context" | Run the admission test. Bloat is the failure this skill exists to prevent. |

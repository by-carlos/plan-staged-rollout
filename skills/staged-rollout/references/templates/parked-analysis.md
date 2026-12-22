# Parked work analysis — brief

<!-- The brief the final review (SF) hands its one analysis subagent, on its
clean pass only. Copied into each plan unchanged: it has no placeholders. -->

You are proposing the issue set for a finished plan's parked work. Read
`.plan/PARKED.md` › `## Entries` in full, and `.plan/PLAN.md` ›
`## Requirements` (the Outcome and Out of scope) and its stage index. Read
nothing else unless an entry names a file you must open to judge it.

**Findings are not issues.** Each entry is one piece of work a stage found and
did not do. Many entries may share one cause and belong in one issue; one
entry may need several. 100 entries may become 2 issues or 200. Decide by the
work, never by a count.

## What to write

Replace everything under `## Proposed issue set` in `.plan/PARKED.md` with a
fresh set, written from scratch: never edit or keep a previous version of the
section. Do not touch `## Entries`. File nothing, comment on nothing, and run
no git command: the stage that dispatched you commits the result.

One block per proposed issue, numbered `P1`, `P2`, … in the order they would
be filed (a parent before its children):

```markdown
### P<n> — <issue title, plain words>
- **Kind:** issue | parent | tracking issue for a later plan
- **Repository:** <only for work in another repository: its `owner/name`>
- **Absorbs:** <the title of every entry it covers>
- **Shared cause:** <why this work piled up: the one cause the absorbed
  entries share, or the entry's own cause when it stands alone>
- **Links:** <sub-issue of P<m> | relates to P<m> | relates to <an existing
  issue ref the entries name> | none>
- **Body:** <what the issue asks, enough to act on without this plan>
```

- **A parent** holds the design its children share. Write that design in full
  in its **Body**, not a pointer to a file that will not survive `.plan/`
  being removed. Each child carries the few lines of the design it needs and
  its `sub-issue of P<m>` link.
- **A cluster that is a plan's worth of work** becomes one
  `tracking issue for a later plan`. Add a line
  `- **Plan outcome:** <the outcome line, as it would be given to /plan-stages>`.
  It is filed like any other issue, not only printed.
- **Work in another repository** gets its own block with a **Repository:**
  line. A run to the end files issues in the plan's own repository only, so
  that block stays in the set for a person to file.
- **The body is filed as you write it** after a run to the end, with no layout
  added and nobody editing it on the way: write the whole issue there.
- **A dated entry** (a wait measured in days) keeps its date, exact check,
  pass condition and action on failure, word for word, in the **Body** of the
  issue that absorbs it.
- **A `Duplicates:` entry** is judged against the entry it names: one issue
  absorbs both when they are the same work.

Then two closing subsections:

```markdown
### Not proposed
- <entry title> — <why no issue: already done, superseded by <what>, or not
  worth tracking because <reason>>

### For the closeout Lessons
- <a cause in the plan's own shape> — <the entries that show it>
```

- **Every entry appears exactly once**: absorbed by one proposed issue, or
  listed under `### Not proposed` with its reason.
- **A cause in the plan's own shape** — a stage scoped wrong, an Outcome
  without an edge, an Out of scope that let the work in — goes under
  `### For the closeout Lessons`, as well as in the **Shared cause** of the
  issue it explains. Write `- nothing this time` when there is none.

Reply with one line: written, with the number of proposed issues and entries,
or why not.

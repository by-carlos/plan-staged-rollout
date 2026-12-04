# Designs — where they are saved and when to link one

A **design** is the write-up of what was agreed about a solution: the choice,
the options rejected and why. This document is the whole convention for saving
one. It is self-contained, so a tool outside the repository that owns it can
carry an identical copy.

## A design is a dated snapshot

A design records what was agreed on its date and is **never updated
afterwards**. A later change of mind is a new design with its own date; the old
file stays as it was, and an existing file is never overwritten.

A design is therefore not a statement of what holds today. A repository's
`DECISIONS.md` holds the decisions in force.

## Where it is saved

The file is named `YYYY-MM-DD-<slug>.md`: the date it was agreed, then a short
lower-case, hyphenated name for the subject. It goes in the **first** of these
that applies:

1. **The repository's `docs/designs/`**, when the work belongs to a repository
   that already has that folder, or whose owner asks for the design to be saved
   there. The folder is never added to a repository unasked.
2. **The configured folder**, named by the `designs_folder` key in
   `plan-staged-rollout.toml`.
3. **The default folder:** `$CLAUDE_CONFIG_DIR/designs/`, else
   `~/.claude/designs/`.

The folder in the second or third place is created if it does not exist.

### The `designs_folder` setting

```toml
designs_folder = "path/to/designs"
```

| Level | Config file |
|---|---|
| User | `$CLAUDE_CONFIG_DIR/plan-staged-rollout.toml`, else `~/.claude/plan-staged-rollout.toml` |
| Project | `<repo root>/.claude/plan-staged-rollout.toml`; overrides the user file |

The value is one folder path. `~` expands, and a relative path resolves against
the directory of the config file that set it. When neither file sets the key,
use the default folder and say nothing. When a config file cannot be read, or
the value is not a non-empty string, say so in one line and use the default
folder.

## It outlives the plan

A design is never saved under `.plan/`. Closing a staged-rollout plan
(`plan-close`) deletes that folder, and the design has to survive it.

## When an issue may link a design

An issue links a design **only when the file is committed under a repository's
`docs/designs/`**, and the link points at that committed file.

In every other case (the configured folder, the default folder, a file not yet
committed), copy the lines the reader needs into the issue body and **link
nothing**. Do not write the local path into the issue either: it can publish a
personal folder name, and it opens on one machine only.

# Customizing the ticket template

[Home](../README.md) · [Install](install.md) · [How it works](staged-rollout.md) · [Brainstorming](superpowers-brainstorming.md) · [One or many sessions](single-vs-multi-session.md) · [Cloud runs](ON-THE-RUN.md) · [Tickets](tickets.md) · **Ticket template** · [FAQ](faq.md) · [Reference](reference.md) · [Why](why.md)

**In short:** you don't need a template. To change the ticket format, write a
small TOML file that says `extends = "default"` and states only what
differs, point `ticket_template` at it, and validate it.

`create-issue` and `work-issue` write and read tickets in the shape a
**template** describes: which sections a ticket has, the title rules, the
priority and size scales, and how a branch is named. You do not need one. With
no configuration the skills use the built-in default and say nothing.

This page is the short path to your own template. The full field list is in
[`tickets/references/template-schema.md`](../tickets/references/template-schema.md).

## Start from the default

The built-in default is not copied to your machine; the skills read it from
inside the plugin on every run. To change it, write a small file of your own
that **extends** it and states only what differs:

```toml
# ~/.claude/templates/my-team.toml
schema = 1
name = "my-team"
extends = "default"

[title]
max_length = 60

[types]
allowed = ["Story", "Task", "Bug"]
default = "Task"
```

Anything you do not set is inherited from the default. Two merge rules to
know:

- Tables merge key by key, so the example above changes two things and keeps
  the rest.
- Arrays and single values **replace**. To add a section to `body.sections`
  you restate the whole list; copy it from
  [`tickets/templates/default.toml`](../tickets/templates/default.toml) and edit.

## Point the skills at it

Set `ticket_template` in the plan-staged-rollout config file:

| Scope | File |
|---|---|
| You, on this machine | `$CLAUDE_CONFIG_DIR/plan-staged-rollout.toml`, else `~/.claude/plan-staged-rollout.toml` |
| A whole team, in one repo | `<repo>/.claude/plan-staged-rollout.toml` (commit it) |

```toml
ticket_template = "templates/my-team.toml"
```

A relative path resolves against the config file's own directory. Use a table
when you work with both trackers:

```toml
ticket_template = { github = "templates/mine.toml", jira = "templates/team.toml" }
```

The repo file overrides the user file key by key, so a repo can change one
tracker's template and inherit the other.

To choose who confirms a merge, set the `[work]` key `merge_confirmation` in your
template, after reading
[If your machine already asks before a merge](tickets.md#if-your-machine-already-asks-before-a-merge).

### A pull request body layout

The same two files, with the same precedence, take a `pr_template` key. It
is not a ticket-template setting: it names a plain text or Markdown file whose
headings `work-issue` fills when it opens a pull request, for someone who keeps
their own description layout (for example Why, What changed, Evidence, Least
sure about, Not exercised, Follow-ups).

```toml
pr_template = "templates/pr-body.md"
```

A relative path resolves against the config file's own directory, and it is
one path for both trackers, not a table. `work-issue` keeps its own required
lines whatever the layout says: the `Change description:` paragraph first, the
ticket reference (`Closes #N`, a plain `#N`, or the Jira key, by base branch),
the session's name, and the attribution footer last. A
layout never loosens the rule that a body claims only what ran. With the key
unset, the body is the built-in one and nothing is said; with the key set but
the file missing, unreadable or empty, `work-issue` says so in one line and
uses the built-in body. To see what a run will use:

```
python3 <plugin>/tickets/scripts/ticket_template.py pr-template
```

### The designs folder

The same two files, with the same precedence, take a `designs_folder` key. It
is not a template setting: it names the folder where an agreed design is saved
when it does not go into a repository's `docs/designs/`.

```toml
designs_folder = "path/to/designs"
```

A relative path resolves against the config file's own directory. The whole
convention, including the default folder and when an issue may link a design,
is in
[`skills/staged-rollout/references/designs.md`](../skills/staged-rollout/references/designs.md).

## Suggested on GitHub: three issue fields

GitHub can keep fields such as Priority on the issue itself, for every
repository of an account. You don't need them, but `work-issue` works better
with them, Effort above all. Effort names the model and effort a ticket needs,
for example `sonnet-high`. `create-issue` proposes it, and `work-issue` checks
it before starting, so a hard ticket doesn't start on a light model. Without
the field, that check relies on a line in the ticket's AI prompt. Which tier a
ticket takes is in the
[model guide](../skills/staged-rollout/references/model-guide.md). It gives no
job `sonnet-high` and no building work `haiku`; both stay as options for
tickets that already carry them.

1. **Create the fields** in your account or organization, as single-select
   fields ([GitHub's guide](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/managing-issue-fields-in-your-organization)):

   | Field | Options |
   |---|---|
   | Priority | `P0`, `P1`, `P2`, `P3`, `P4` |
   | Size | `XS`, `S`, `M`, `L`, `XL` |
   | Effort | `haiku`, `sonnet-medium`, `sonnet-high`, `sonnet-xhigh`, `opus-medium`, `opus-high` |

   The option names must match the template's values exactly. An organization
   already has a Priority and an Effort field with other options: change those
   options, change the template's values to match, or create fields under other
   names.
2. **Get their ids.** For a personal account:

   ```
   gh api user/issue-fields --jq '.[] | "\(.id) \(.name)"'
   ```

   For an organization, use `orgs/<org>/issue-fields` instead; `gh` may ask
   for the `admin:org` scope.
3. **Copy the suggested block** from the end of
   [`tickets/templates/default.toml`](../tickets/templates/default.toml) into
   your own template (one that says `tracker = "github"`), remove the leading
   `#`, and put in your owner and the ids.
4. [Validate it](#check-it).

`owner` is the account the ids belong to. In a repository of any other owner
the three values are only proposed, never written, and that repository's own
fields are not read. You can declare just one of the three.

## Check it

```
python3 <plugin>/tickets/scripts/ticket_template.py validate <your-template.toml>
```

Use `python` instead of `python3` on Windows. `<plugin>` is the installed
plugin's folder, under your Claude config folder in `plugins/cache/`. A template that is missing or invalid never stops a run: the
skill prints one notice that names the path and the first error, then uses the
built-in default.

## Keep private details private

Field ids, board names and internal project keys belong in a private template
file on your machine or in a private repo, not in a public one.

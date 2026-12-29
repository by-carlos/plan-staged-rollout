# Risk paths

A **risk path** is a file area where a wrong change is costly, hard to spot, or
hard to reverse. This file is the only place the list is defined. The
[model guide](model-guide.md) reads it: a stage whose `## Artifacts` name a
risk path is built on an Opus-class model when the change passes that guide's
consequence test. Other readers (the plan review, for one) point here rather
than keeping their own copy.

## How a stage is matched

- Only the backticked paths in a stage's `## Artifacts` are read. The section
  stays free prose; nothing about its format changes.
- A path matches when its name or one of its folders plainly belongs to an
  area below. Judge by what the file is, not by a single word in its name:
  `auth_test.py` is a test, not authentication code.
- **Never a risk path, whatever the name:** documentation (`*.md`, `docs/`),
  tests (`tests/`, `test_*`, `*_test.*`, `*.spec.*`, fixtures) and lockfiles
  (`package-lock.json`, `poetry.lock`, `Cargo.lock` and the like).

## The areas

- **Authentication and security:** authentication, crypto, permissions,
  tokens, secrets (`auth/`, `crypto/`, `permissions.py`, `secrets.*`, token
  handling).
- **Data:** migrations, schema files, SQL, ORM schema directories
  (`migrations/`, `schema.sql`, `*.sql`, `prisma/`, `alembic/`).
- **API contracts:** OpenAPI, protobuf, GraphQL schemas, public interface or
  type-declaration files (`openapi.yaml`, `*.proto`, `*.graphql`, `*.d.ts`,
  a package's public `__init__.py` or `index.ts`).
- **Deploy and infrastructure:** CI workflow files, Dockerfiles, Terraform,
  Helm, Kubernetes manifests, service and timer units (`.github/workflows/`,
  `Dockerfile`, `*.tf`, `charts/`, `k8s/`, `deploy/`).
- **Concurrency:** locks, queues, workers, schedulers (`worker.py`,
  `queue/`, `scheduler.*`, cron and timer definitions).

## Agent control

Files that steer the agent itself. They are not a tier trigger, but a run
to the end treats them as critical whatever the stage, the docs and
tests exclusion included: `.claude/` (in any folder), `.mcp.json`, hook
folders (`hooks/`, `.githooks/`, `.husky/`), `CLAUDE.md` and `AGENTS.md` in
any folder, and the run's approved command list (`.plan/RUN-TOOLS.md`).
A skill's SKILL.md is deliberately not one: this plugin's own runs edit it.
Every backticked text in this section is read as a pattern.

## The critical list of a run

A plan with `run: to-end` on its plan flags line never starts a critical unit
and never merges a stage whose diff touches a critical path (the skill's
*Unattended mode*). The driver reads this file mechanically, so for a run the
list is exactly:

- every backticked pattern under *The areas*, less the backticked
  *Never a risk path* exclusions;
- every backticked pattern under *Agent control*, with no exclusion;
- every backticked pattern on a `Critical:` line, with no exclusion.

**Patterns.** `name/` is a folder at any depth; a pattern with no `/` is a
file name in any folder (`*.sql`, `CLAUDE.md`); any other pattern is a path
glob that may start in any folder, or only at the repository root when it
starts with `/`. `*` stops at `/`, `**` does not.

**The one change let through.** The final review (`SF`) may add the decisions
pointer line (`decisions-format.md`, *The pointer line*) to a `CLAUDE.md` or an
`AGENTS.md`, and the driver still merges it: only when that one line is the
file's whole change, or a new file's whole content, and it names an existing
`DECISIONS.md` at the repository's root, or the document that a
``Decisions document: `<path>` `` line in the plan's `PLAN.md` named when the
run started. The line's wording is fixed; `critical_paths.py
pointer` writes it. Any other change to either file, the same line from
another stage, or a file that a `Critical:` line or a folder pattern such as
`.claude/` also covers, is held like the rest.

**The `Critical:` line.** One line, starting `Critical:`, listing backticked
patterns and, after them, the reason in prose:

```
Critical: `billing/`, `*.pem`, `/infra/prod/` — money moves and production keys
```

A run reads it from three places: the plan's `PLAN.md` (under the stage
index, beside the plan flags line), the repository's root `CLAUDE.md` on the
default branch, and the owner's user-level `CLAUDE.md` (an owner's own
patterns come from their payload; this plugin ships none). Several lines add
up. A line only adds to the list; nothing removes an area.

**Frozen at the start.** The list is fixed when the run starts: the driver
records the default branch's commit and the text of the plugin's, the plan's
and the owner's sources, and builds the list again from that record on every
check and on `--resume`. A `Critical:` line edited after the start, or a
default branch that moves, changes nothing until the next fresh run.

**One list per repository.** In a plan with a `## Repositories` table, a stage
is held to the list of the repository it changes: the plugin's, the plan's and
the owner's lines, and the root `CLAUDE.md` of that repository on its own
default branch. The home repository's `CLAUDE.md` never applies to another
one, because the paths differ. A repository whose list cannot be read has its
stages set aside as blockers, and nothing of theirs is merged.

**Classing a unit.** A unit's `gate` decides first: `live` or `human` is
critical; `auto` or `local` is standard unless a path its `## Artifacts`
names matches the list; anything else is unclear. An unclear unit defaults to
`human`: it is named in the run's start notice and not started, and one found
unclear mid-run is parked.

## Extending the list

The list is a starting point. A plan adds its own areas in its `PLAN.md`, as a
`Risk paths:` line under the stage index naming the extra paths or folders and
why they are risky (for example `Risk paths: billing/ — money moves`). A plan
never removes an area from this list. A `Risk paths:` line raises a stage's
tier only; to keep a path out of a run, use a `Critical:` line.

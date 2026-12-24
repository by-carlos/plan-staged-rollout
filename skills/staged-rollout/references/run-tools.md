# Extra commands for a run to the end

A stage session of a `run: to-end` plan may only use a fixed list of tools:
the file tools, `git`, `python3`, read-only `gh` and a few read-only shell
commands. A project whose checks need anything else, such as its own build
tool, names each command in `.plan/RUN-TOOLS.md`, and a person approves that
list before the run. This file is the format and the approval steps;
`scripts/run_tools.py` enforces them. A plan that needs nothing extra has no
such file and is asked nothing.

`driver` below is `scripts/plan_run_local.py`.

## The file

One table, tracked with the rest of the plan:

```
# Extra commands for this run

| Command | Why | Install if missing |
|---|---|---|
| `npm run` | builds the web app and runs its tests (S2, S4) | — |
| `npm ci` | restores the web app's packages in each worktree (S2, S4) | — |
| `make` | runs the repository's checks (S1, SF) | `sudo apt-get install make` |
```

- **Command** is the start of the command line, in plain words. It is allowed
  with anything after it: `npm run` allows `npm run test`, and `make` allows
  `make` alone and every target. Name the narrowest start that does the job.
- **Why** says what the run needs it for, and in which stages.
- **Install if missing** is the command that installs it, or `—`. It is run at
  the approval, by the attended session, never by the driver. It cannot hold
  a `|`.

## What is refused

The driver starts nothing while the list holds one of these, approved or not:

- `gh`, whatever follows it: the reads are on the fixed list, and every write
  waits for the final yes.
- Shells and wrappers that run any other command: `bash`, `pwsh`, `env`,
  `xargs`, `find`, `timeout`, `sudo` and the like.
- Network clients: `curl`, `wget`, `ssh` and the like.
- Tools that publish or change a live system with a stored login: `docker`,
  `kubectl`, `terraform`, the cloud command lines, `twine` and the like.
- A package manager named alone (`npm`, `cargo`, `gem`, `uv`), because it can
  publish: name the subcommand, such as `npm run`. Its publishing and account
  subcommands are refused, and so is a `publish`, `deploy` or `push` target of
  any other tool, except `dotnet publish`, which builds a folder.
- A runner with no program named (`npx`, `uv run`). With one, that program is
  judged: `npx tsc` passes, `npx wrangler` does not.
- Wildcards, quotes, variables, shell operators, and a path outside the
  repository.

A stage that needs a refused command is not one for a run to the end: give it
`gate: human` or `gate: live`.

**What this does not close.** The refusals are a list of names, so they miss
what they do not name, and an allowed build tool can run any script in the
project, one that publishes included. The person who approves the list is the
control for both, which is why the approval text says so.

## Asking for the approval

Always with the user present, and always in a turn of its own: nothing else is
asked in the same question. At bootstrap it comes right after the list of what
the plan needs from the user (`PLAN.md` › What this plan needs from you). An
install in this file is shown there as `asked next, with the extra commands`,
is not asked there, and reads `settled` once step 4 below has checked it. A
yes to that list is never an approval of this one.

1. Run `driver tools --repo <clone>`, adding `--plan-branch plan-<slug>` while
   the plan branch is not checked out yet. It prints the commands, what they
   allow, the installs and an **approval id**. When it names a refused
   command, change the plan first; never reword a command to get it past.
2. **Show that text in full**, as it was printed, then ask one question,
   header `Extra tools`: "This run will use these commands and may install
   them if missing. Approve this list?", naming the commands in the question
   itself. Options: "Approve this list" and "Change the list". Mark neither as
   recommended.
3. Only on an explicit yes, run the same command with `--approve <id>`, the id
   that was shown. It refuses when the file changed in between: show the new
   list and ask again. An unanswered question, or a yes to anything else, is
   not an approval.
4. Then check that each program is there, and run the install command of each
   one that is missing, now. Report an install that failed; it is the user's
   to settle before the run starts.

The approval is recorded on this machine, in the clone's git directory beside
the driver's status file. On another machine, or in a fresh clone, the list is
asked for again, and the installs with it.

## During and after the run

- The driver reads the approved list once, before the first stage, and keeps
  it in memory. Editing `RUN-TOOLS.md` during a run changes nothing in it.
- Every start compares the plan's list with the approved one, `--resume`
  included. When they differ, the run ends `tools-unapproved`, says what
  changed, and starts nothing until a person approves the new list.
- A session that changes the approval record has it put back when it ends, and
  the events file says so. `driver tools --approve` is refused inside a
  session of the run and while a run is in progress.
- `.plan/RUN-TOOLS.md` is on the critical list (`risk-paths.md`), so a stage
  PR that touches it is never merged by the driver.
- A hook (`hooks/run-tools-guard`) refuses a session's edits to both files.
  It is a second layer: `python3` and `git` can write a file without it
  seeing.
- **A stage that finds it needs another command** records itself as blocked
  and names the command. A person adds it to `RUN-TOOLS.md`, approves the new
  list, and resumes the run.

None of this is a sandbox. A session runs as the same user, so one that sets
out to forge both files after the driver has died could do it; the list shown
when the run is started again is where a person would see it.

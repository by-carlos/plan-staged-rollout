#!/usr/bin/env python3
"""Drive a plan's remaining stages as fresh local `claude -p` sessions.

`/plan-run-local` starts `run` in the background from an interactive session
-- the orchestrator -- and is woken when it exits. The driver holds the loop:
it reads the runnable set, runs `/plan-staged-rollout:stage-run <N>
--unattended --runner local` for each stage as its own headless session at
the model and effort the stage index books, re-reads the ledger as each one
ends, and carries on while stages land `done`. It exits only when a person
is needed, printing one `STATUS:` line that the orchestrator reads instead
of any stage output.

Subcommands:

  run     Run runnable stages, several side by side, until a person is needed.
  next    Say which stages `run` would start, and the exact command. Runs nothing.
  status  Print the status file: the stages run so far and those in flight.
  stop    Ask the running driver to stop once the stages in flight have ended.
          Exit 1, recording nothing, when no driver is running.
  watch   Wait, with no model involved, while a person runs the stages `run`
          left gated: polls the pushed plan and prints one `WATCH:` line when
          a stage that was open closes or blocks, or at the time limit.
  login   Check the launcher, its version and the stage sessions' login, the
          way `run` does before its first stage; starts nothing.
  close-gate  `/plan-close`'s completion gate over the status table: close,
          partial (under `run: to-end`) or refused. `--apply` carries a
          partial close's unfinished rows over. Starts nothing.

Stages side by side. Every stage whose `depends` are all `done` or `skipped`
is runnable, and the driver keeps several in flight, in index order. Each
session starts in the clone, which stays on the plan branch, and makes its
own stage worktree (the skill's Git model), so they never share a checkout.
A home stage repeated after a usage limit, or named by `--resume`, starts in
the worktree it already has, where its preflight resumes the work; a worktree
that is gone is made again from the stage's branch.
Under `run: to-end` the session may work only in folders it was given, so the
driver passes a home stage's worktree with `--add-dir`: the existing one, or
`../<repo>-s<N>`, made empty before the launch and removed if nothing was put
in it. A session that starts in the worktree is given the clone instead.
The ramp-up: before any stage's usage is measured, at most START_AT_ONCE run
at once; after that, one more starts only while, for each usage window, the
share plus the average measured increase of every stage in flight and of the
next stays within that window's side-by-side line (`usage_limits`). No cost
is assumed for a stage that has not been measured. Starts are START_STAGGER_SECONDS apart, so two stage preflights do
not run git in the clone together. A stage never starts beside one it
depends on, and never two `gate: live` stages at once (the driver fires no
`live` stage at all). When one stage needs a person, nothing more starts;
the stages in flight run to their end and the STATUS line names each stop.
Each session merges its own stage PR into the plan branch, so the merges
stay one at a time as the skill's Parallel stages section says -- except
under `run: to-end`, below, where the driver merges them, one at a time.

Run to the end (plan flag `run: to-end`, D-4). At the start the driver
freezes the critical list (`critical_paths`): the plugin's risk paths, the
agent-control class and the `Critical:` lines, anchored to the default
branch's commit in `critical.json` beside the status file and rebuilt from
that anchor on every check and on `--resume`. The start notice -- an events
line, the status file's `critical` entry and `next`'s `critical` key --
names every unclear unit: a stage whose `gate` is not one the driver knows,
or a standard gate whose `## Artifacts` name a critical path. Unclear units
are left for a person as `gate: human` and never started; one found unclear
mid-run is parked. A stage session opens its stage PR and leaves it; once
it ends, the driver checks the pushed branch (the newest `-redo-<K>` one when
the stage was done again) with `git diff --no-renames
--name-status <merge-base>..<head>` against the frozen list. A match leaves
the PR open and parks the stage with one result line naming the path; no
match and every check on the PR green, required or not, and the driver
squash-merges the PR into the plan branch itself (`--match-head-commit`, so only the checked head can
land) and schedules on as if the row read `done`; the next stage session's
preflight records that row. A stage in another repository is checked and
merged there the same way (`landing`), against that repository's own list,
anchored to its own default branch in `critical-<name>.json`; when that list
cannot be read its stages are blockers (`critical-unread`). The session is
told at launch: `PSR_DRIVER_MERGES=1` is in its environment exactly when the
driver will land the stage, so it never has to infer that from plan or plugin
files, which can describe another version than the driver that is running.

Running to the end (D-6). A plan whose flags line reads `run: to-end` (read
by `run_to_end()` alone) does not stop at a stage that ends short of `done`
-- blocked, stopped, dead, or unable to start in its repository. That stage
is set aside as a blocker, every stage that depends on it, directly or
through another, is left unstarted, and the driver carries on with the rest
of the runnable set. It stops only when nothing more is runnable or a limit
or another stop above is reached, and then the status file's `final` holds
the stages done, the blocked ones (this run's blockers first) and those not
run, each with what it waits on; the plan is left open, nothing is closed or
deleted. With blockers the run ends `run-blocked`. `run --resume`, which may
then be given bare, first sets aside every unfinished stage whose stage
branch holds commits (an open PR has one too) and that it does not name: an
earlier driver died with it in flight. A stage whose branch tip a PR into the
plan branch already landed is taken as done instead. Such a run writes one notice to the
events file and to `next` (`notice`): keep the machine awake until the run
ends. Without the flag every stop above works as it always has.

The run review (D-7). Under `run: to-end` the driver regenerates
`.plan/RUN-REVIEW.md` after every unit and once more as the run ends
(`run_review`): written atomically in the state folder, scanned for token
formats, then committed onto the plan branch and pushed with git plumbing,
so the clone's tree is never touched. Its header reads `RUN: running` or
`RUN: stopped:<status>` with an `UPDATED` line. As the run ends, `final`
gains `asks`: a complete run asks one `Merge?` per repository (the
`## Repositories` rows, home last), each with the full text of its queued
posts; a stopped run asks nothing. On a complete run the driver first
publishes the final review, then runs closeout itself as one more headless
session (`/plan-close --unattended`, at that command's launch hint, on the
same allow list and run marker), which opens the final PRs and merges none;
the orchestrator then asks the merges. This is the one closeout a driver
starts.

A batch of issues (D-12). A stage built from an issue carries a snapshot of
the issue's AI prompt with its hash (`issue_batch.py`). Before the first stage
of a run, and on `--resume`, the driver reads the issue of every unfinished
stage that has one and compares: a stage whose prompt changed is not started,
`--resume` naming it included. Under `run: to-end` it is set aside as a
blocker and an entry is added to `.plan/PARKED.md` on the plan branch; without
the flag the run ends `issue-check`. The issues must be readable: when one is
not, the run ends `issue-check` with nothing started. A plan with no snapshot
is not checked and reads no issue.

No GitHub login in a session (D-5). A to-end session gets a dummy GitHub
login, and its `gh` is a stand-in that asks this driver through a folder of
request files (`gh/<unit>/` in the state folder). The driver keeps the login
and runs only what `gh_proxy.py` allows that unit: reads, its own pull
request, its own issue's status fields. A refused call is one line in the
events file. Without the flag the session's environment is untouched.

Extra commands (#473). A to-end plan may name commands beyond ALLOWED_TOOLS in
`.plan/RUN-TOOLS.md` (`run_tools.py`; format in `references/run-tools.md`).
`tools` prints the list with its approval id, and `tools --approve <id>`, run
after a person's yes, records the approval beside the status file. The driver
reads both once, before the first stage of every start, `--resume` included,
and adds the approved commands to each session's allow list. A list with no
approval, or one that is not the approved one, ends the run
`tools-unapproved` with nothing started. During the run the driver's copy in
memory is the one used: an edit to the file changes nothing, and a changed
approval record is put back as each session ends.

Partial close (D-6). A stopped run never closes itself: `final` records
`close` -- an explicit `/plan-close` only -- and the driver never starts
closeout for it. `close-gate` is that command's completion gate. Every row `done`
or `skipped` closes as today. Under `run: to-end`, a plan stopped on
blocked or critical rows (a `blocked` row or a BLOCKED.md section; a
`human`, `live` or unknown gate) closes partially: those rows and every
stage waiting on them are carried over, listed first, each as a parked
entry added through `parked.py append`, and each row is recorded `skipped`
with a Result that starts `carried over` -- so the final review stage runs
over the done subset, and the gate reads the plan as partial from then on.
A stage still runnable or in flight, or any unfinished row without the
flag, is refused as today.

The machine's room. Beside stages in flight, one more also starts only while
fewer than CLAUDE_STAGE_MAX_PARALLEL are running and, when free memory can be
read (Windows GlobalMemoryStatusEx, Linux /proc/meminfo, macOS vm_stat), at
least STAGE_SESSION_MB × MEMORY_MARGIN is free. When it cannot be read, the
cap alone decides. A start held for room waits for a stage to end; the first
stage is never held, and a running stage is never stopped to make room. CPU
load is not read: the core count only sets the cap's default.

A stop on request. `stop` leaves STOP_FILE beside the status file; `run`
clears it as it starts, so a request never outlives the run it was made for.
The driver reads it each time round its loop, again right before it starts a
stage or closeout, and during a wait for a usage reset, which it cuts short.
From then on nothing new starts; the stages in flight run to their end and
merge as usual, and the run ends `stop-requested`, with no `Merge?` asks. A
stage is never stopped in the middle of its work.

A dead or hung driver. Every status-file write is the main loop's
heartbeat, refreshed at least every HEARTBEAT_SECONDS while stages run or
during a wait. A watchdog thread reads it: when it is older than
STALE_SECONDS, the watchdog prints `STATUS: driver-hung` naming the step the
loop was on, stops every stage session in flight, records it and exits the
process. Each git command is stopped after GIT_TIMEOUT_SECONDS
(`git-timeout`); sessions in flight then run to their end, unread. `status`
reports a `running` file with a stale heartbeat as a driver that is gone.
Each stage session's process id is recorded; `run` refuses to start while a
session an earlier driver recorded is still running (`stage-session-alive`),
and reports it rather than stopping it.

What it never does: write `.plan/LEDGER.md` or `.plan/BLOCKED.md` (a stage's
own push is the only completion signal; the one exception is the location
row of a stage in another repository, below), fire a stage whose `gate` is
`human`, `live` or unknown, open a pull request, merge one (except a stage
PR into the plan branch under `run: to-end`, above), or write or print a
secret. The one secret it reads is a long-lived login token saved at Windows
user scope: a desktop-app session does not pass that on to the commands it
runs, so when the stage sessions would not be logged in and no launcher is
set, the driver reads `CLAUDE_CODE_OAUTH_TOKEN` from the user's registry
environment, keeps it in memory and gives it to the stage sessions' environment
alone. It is never printed, logged or written to a file, and on other
platforms nothing changes. A launcher named by `CLAUDE_STAGE_LAUNCHER` keeps
supplying its own login.

The usage gate. Every stage session's stream carries `rate_limit_event`
lines with the account's 5-hour and weekly (all models) windows: the share
used and the reset time. The driver keeps the latest of each from any
session; `run --usage-percent P --usage-resets-at T` and
`--usage-weekly-percent P --usage-weekly-resets-at T` seed them for the first
stage (the orchestrator reads the desktop app's usage card). A stage's own
reading always replaces a seed, and when their reset times differ the run
says the seed came from another login or window. The thresholds and rules
live in `usage_limits.py`: with nothing in flight each window may hold the
next stage, judged on the share plus the average increase measured for that
stage's model this run (every model's average, and a lower cutoff, while its
model has none); beside stages in flight the ramp-up above applies instead,
and a stage it does not start waits for one to end. A held stage with
nothing in flight waits until the latest reset among the windows holding it
when that falls within CLAUDE_STAGE_MAX_WAIT_HOURS, and is checked again
after; further away the run ends `usage-held`. A wait clears only the
readings whose window has reset. A stage's increase is its share of the
account's change while its session streams: each time a reading arrives,
its change from the previous reading is split equally between the stages
streaming at that moment, and each stage adds up its parts. So stages
running beside it are not charged to it, but use by sessions outside the run
still counts: it can err high. A change across a reset is discarded, and a
stage cut short by the limit is left out of the averages. A weekly
share of 85% or more is written once to the events file and added to
`status` and the final STATUS line; it never holds anything by itself. With
no reading at all the gate does not hold, the ramp-up stays at
START_AT_ONCE, and the final STATUS line says once that the gate was
skipped. Nothing estimates tokens or turns them into a share.

`run --ignore-usage-gate` starts a stage the usage gate would hold, alone
(no wait for the reset, no `usage-held`) or beside stages in flight; the
gate's line says so, and the final STATUS line names once the stages it
started that way. It also sets `PSR_IGNORE_USAGE` for every stage, so the
in-stage check never tells one to wrap up. The machine's room still applies,
and a stage that hits the limit is still waited out and run again.

A stage session that ends short of `done` while a command it started in the
background is still running is `stage-background`, not `stage-dead` or
`stage-stopped`, and the message names the command (`BackgroundCommands`).

A stage session that ends on the usage limit (`stage-limited`) is waited out
the same way and the stage is run again, which `/stage-run` treats as a
resume; nothing new starts meanwhile, and the wait begins once the stages
in flight have ended. The run stops instead when no reset time can be
read, when the reset is more than CLAUDE_STAGE_MAX_WAIT_HOURS away (a weekly
limit), when the same stage hits the limit again right after a reset, or
when another stage has already stopped the run.

A home stage cut off with uncommitted changes in its worktree is not started
again: preflight would stop at the changes. The cut-off session itself is
continued (`claude --resume <session id>`), once, by the run that saw it end
(`Driver.cut_off`). A block, a finished row or an edit made during the wait
stops the stage instead, with the changes left where they are.

A multi-repository plan (#382). A plan whose `PLAN.md` has a
`## Repositories` table sends some stages, those with a `repo` cell, to the
sibling clone `../<name>` beside this one. Before any stage starts, the
driver checks every row: the clone is there and is a git repository, its
`origin` matches the row URL, and `origin/plan-<slug>` exists; every problem
found is named in one `repo-check` stop and nothing starts. A stage in
another repository is started through `multi_repo.py`'s `start` (the
`multi_repo` module): the home clone is fast-forwarded to
`origin/<plan branch>`, `start` cuts or resumes the stage branch and its
worktree `../<name>-<slug>-s<N>` from that repository's `plan-<slug>` and
writes the stage's `## Stage locations` row in `.plan/LEDGER.md`, and the
driver commits that row on the plan branch and pushes it. A failure there is
a `stage-location` stop for that stage. The session still starts in the home
clone, with `--add-dir` for the sibling clone and the worktree so it can
edit them; its own `start` resumes. The stage's branches are read in the
sibling clone, its events line and `status` row name the repository and
branch (and the PR once the ledger row has one), and a halt names them too,
with the PR's state from `gh` when a PR is recorded. A plan with no
`## Repositories` table runs exactly as before, with no extra git call.

The plan is the checked-out branch (D-8). On a protected or default branch
the run is refused (`protected-branch`); when the clone has several plan
branches it stops naming them (`several-plans`) instead of picking one, and
`next` exits 2 with the same message.

Settings, from the environment:

  CLAUDE_STAGE_LAUNCHER         One executable, no arguments, run in place of
                                `claude` with the same arguments (a wrapper
                                that supplies a login). Default `claude`.
  CLAUDE_STAGE_PERMISSION_MODE  `auto` (default), `manual`, `acceptEdits` or
                                `dontAsk`.
  CLAUDE_STAGE_IDLE_MINUTES     Minutes without a stream-json line before a
                                stage session is stopped. Default 15.
  CLAUDE_STAGE_MAX_BUDGET_USD   Passed as `--max-budget-usd`. Unset: no cap.
  CLAUDE_STAGE_MAX_WAIT_HOURS   The longest the driver waits for a usage
                                reset before stopping for a person. Default 6.
  CLAUDE_STAGE_MAX_PARALLEL     The most stages in flight at once, a whole
                                number from 1. Default half the cores, at
                                least 1. `1` runs stages one at a time.

The status file and the logs live outside `.plan/`, in the clone's git
directory: `<git common dir>/plan-run-local/<plan slug>/`.

The events file. Beside the status file, `events.log` gets one plain-text
line per progress event, appended and flushed as it happens, for the
orchestrator to pass on as notifications (`next` names its path as
`events_file`):

  S1 started (sonnet, low)
  S1 finished: done
  S2, S3 waiting for the usage reset at 2026-11-23 14:05 UTC

The outcome after `finished:` is the one the status file records. Runs append
to the same file, so a reader notes its length before it starts one. A line
that cannot be written is dropped: the file never stops a run, and nothing in
the driver reads it.

The history file. Beside the status file, `history.jsonl` gets one JSON line
per stage session that ended -- its id, session id, start and finish times,
outcome and result-event usage -- and, unlike the status file, a new run
never resets it. `estimates.py report` reads it at closeout to fill in a
stage whose session died before writing its own `Actuals:` line. Writing it
is best effort: a failed write never stops a run.

Invoke as `python3 <path>/plan_run_local.py <subcommand> [--repo <dir>]`.

Exit codes: 0 a STATUS line was printed (whatever it says), 2 usage/IO failure;
`stop` exits 1 when there is no running driver to ask.
`login` exits 0 when stage sessions can log in, 1 when they cannot, 2 as above.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import artifacts_check as ac  # noqa: E402
import critical_paths as cp  # noqa: E402
import gh_proxy  # noqa: E402
import multi_repo as mr  # noqa: E402
import parked as pk  # noqa: E402
import run_review as rr  # noqa: E402
import run_tools as rt  # noqa: E402
import usage_limits as ul  # noqa: E402
from usage_limits import (  # noqa: E402
    LABELS, MAX_WAIT_HOURS, RESET_MARGIN_SECONDS, START_AT_ONCE, WINDOWS, clock_text, current)

STAGE_RE = re.compile(r"^(S\d+[a-z]?|SF)\b")
DEP_RE = re.compile(r"S\d+[a-z]?|SF")
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
NO_VALUE = {"", "—", "-", "–"}
CLOSED = {"done", "skipped"}
FIRED_GATES = {"auto", "local"}  # an absent gate reads as auto
KNOWN_GATES = {"auto", "local", "human", "live"}
RUN_VALUES = {"to-end": True, "watch": False}  # the `run` plan flag (D-3); absent reads as off
EFFORTS = {"low": "low", "med": "medium", "medium": "medium", "high": "high",
           "xhigh": "xhigh", "max": "max"}
PERMISSION_MODES = {"auto", "manual", "acceptEdits", "dontAsk"}
MODE_ALIASES = {"default": "manual"}  # the SDK reports Manual as `default`
# Under `run: to-end` (D-5) a stage session is launched on an allow list, not a
# deny list: `dontAsk` refuses every tool call the list does not name, and the
# strict, empty MCP configuration loads no server. No `gh` write is listed: an
# issue comment, an edit, `gh api` and `gh pr merge` are all refused, and the
# driver merges stage PRs (D-4). The stage PR itself is opened through the
# ticket adapter, which `python3` reaches. `--allowedTools` adds to the allow
# rules of the settings files rather than replacing them -- a user-level
# `Bash(gh issue comment:*)` rule let a comment through in the denied-post
# check -- so no settings file is loaded (`--setting-sources ""`, managed
# settings still apply) and this plugin is loaded by its folder instead.
# `git` and `python3` can start any program, `gh` included, so the list alone
# does not hold a post back: the session also has no GitHub login, and its `gh`
# asks this driver, which runs only what the unit may do (gh_proxy.py).
# This tuple is the same for every plan. What one plan needs beyond it is
# approved by a person and added per run (`conf["tools"]`, run_tools.py).
TO_END_MODE = "dontAsk"
PLUGIN_ROOT = Path(__file__).resolve().parents[3]
ALLOWED_TOOLS = (
    "Read", "Edit", "Write", "Glob", "Grep", "NotebookEdit", "TodoWrite", "Skill", "Agent",
    "Bash(git *)", "Bash(python3 *)", "Bash(python *)",
    "Bash(gh pr view *)", "Bash(gh pr list *)", "Bash(gh pr checks *)", "Bash(gh pr diff *)",
    "Bash(gh issue view *)", "Bash(gh issue list *)", "Bash(gh auth status *)", "Bash(gh repo view *)",
    "Bash(ls *)", "Bash(cat *)", "Bash(head *)", "Bash(tail *)", "Bash(wc *)", "Bash(grep *)",
    "Bash(sort *)", "Bash(diff *)", "Bash(mkdir *)",
    # One variable each, matched exactly, for the three a stage's instructions read:
    # who merges the stage PR, the weight check's effort, and whether this is a cloud session.
    "Bash(printenv PSR_DRIVER_MERGES)", "Bash(printenv CLAUDE_EFFORT)", "Bash(printenv CLAUDE_CODE_REMOTE)",
)
EMPTY_MCP = '{"mcpServers":{}}'
RUN_MARKER_VAR = "PSR_RUN_MARKER"   # set in a to-end session: the ticket adapters queue their writes
SNAPSHOT_MARK = "\nSnapshot: sha256 `"  # a stage file built from an issue holds one (`issue_batch.stage_text`)
QUEUE_SPOOL_VAR = "PSR_QUEUE_SPOOL"  # where they append them, for the driver to read after the unit
DRIVER_MERGES_VAR = "PSR_DRIVER_MERGES"  # `1` when this driver lands the stage's PR (`driver_lands`)
PROTECTED = {"main", "master", "release", "trunk", "develop"}
MIN_VERSION = (2, 1, 268)
IDLE_MINUTES = 15
GRACE_SECONDS = 120     # a finished session's push settling before the dead-run read
INTERRUPT_SECONDS = 30  # SIGINT, then terminate (POSIX)
HEARTBEAT_SECONDS = 60  # status file refresh while a stage runs
STALE_SECONDS = 300     # an older heartbeat means the driver that wrote it is gone
EVENTS_FILE = "events.log"  # progress lines, beside the status file
STOP_FILE = "stop-request"  # left by `stop`, read by the running driver, cleared by the next run
STOP_REQUESTED = "stop-requested"  # the status such a run ends on
HISTORY_FILE = "history.jsonl"  # every finished stage record, never reset
HISTORY_KEYS = ("id", "session_id", "started", "finished", "outcome", "usage",
                "model", "effort", "exit_code", "killed")
WATCH_SECONDS = 15      # how often the watchdog reads the main loop's heartbeat
GIT_TIMEOUT_SECONDS = 120  # one git command; kept under STALE_SECONDS so a stuck fetch is named
PLAN_DIR = ".plan"
# The usage gate's thresholds, the wait margin and START_AT_ONCE live in
# usage_limits.py, shared with the in-stage check.
LIMIT_RETRIES = 1       # runs of one stage straight after a limit reset before stopping
# The ramp-up. Starting values: two sessions at once before anything is
# measured is the smallest step that is parallel at all, and a minute apart
# keeps their preflights' git commands in the shared clone from overlapping.
START_STAGGER_SECONDS = 60  # between two starts while a stage is in flight
# The room check. STAGE_SESSION_MB is one stage session's measured peak: the
# `claude` process and every process under it. The margin covers sessions in
# flight that have not reached their peak yet, since free memory is read as
# they stand now. Measured on Windows over six Sonnet stage sessions
# (#321): private bytes peaked at 529 MB, working set at 423 MB, summed
# over the process tree; rounded up to 600.
STAGE_SESSION_MB = 600   # one stage session's peak memory, measured
MEMORY_MARGIN = 1.5      # free memory needed before a start: STAGE_SESSION_MB × this
CRITICAL_FILE = "critical.json"  # the run's frozen critical list anchor (D-4), beside the status file
CHECKS_WAIT_SECONDS = 1800  # how long the driver waits for a stage PR's checks
CHECKS_POLL_SECONDS = 30
PENDING_CHARS = 160     # of each command a session left running, in the STATUS line
CHECKS_SETTLE_SECONDS = 60  # how long a PR that shows no check is given to show one
GREEN_CHECKS = {"SUCCESS", "NEUTRAL", "SKIPPED"}


class PlanError(Exception):
    pass


class GitTimeout(PlanError):
    """A git command gave no answer within GIT_TIMEOUT_SECONDS."""


class Hung(Exception):
    """The watchdog has reported the driver hung; the main loop stops here."""


# --- reading the plan --------------------------------------------------------

def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_index(text: str) -> list[dict]:
    """Stage rows of `## Stage index`, columns found by header name."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("## Stage index")), None)
    if start is None:
        raise PlanError("PLAN.md has no '## Stage index' section")
    header, stages = None, []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            if stages:
                break
            continue
        cells = split_row(line)
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if set(cells[0]) <= set("-: "):
            continue
        m = STAGE_RE.match(cells[0])
        if not m:
            continue
        row = dict(zip(header, cells))
        depends = row.get("depends", "")
        gate = row.get("gate", "").strip("` ").lower()
        stage = {
            "id": m.group(1),
            "name": cells[0],
            "depends": [] if depends in NO_VALUE else DEP_RE.findall(depends),
            "model": "" if row.get("model", "") in NO_VALUE else row["model"].strip("` "),
            "effort": "" if row.get("effort", "") in NO_VALUE else row["effort"].strip("` ").lower(),
            "gate": "auto" if gate in NO_VALUE else gate,
        }
        repo = row.get("repo", "").strip("` ")
        if repo not in NO_VALUE:  # a stage in another repository (#382); home stages carry no key
            stage["repo"] = repo
        stages.append(stage)
    if header is None or not stages:
        raise PlanError("the stage index has no rows")
    return stages


def index_files(text: str) -> dict[str, str]:
    """Stage id -> its `File` cell (backticks dropped), from the stage index."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("## Stage index")), None)
    out, header = {}, None
    for line in lines[(start or 0) + 1:] if start is not None else []:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            continue
        cells = split_row(line)
        if header is None:
            header = [c.lower() for c in cells]
            continue
        m = STAGE_RE.match(cells[0])
        if m and "file" in header:
            out[m.group(1)] = dict(zip(header, cells)).get("file", "").strip("` ")
    return out


def parse_plan_flags(text: str) -> dict[str, str]:
    """Entries of the `Plan flags:` line under the stage index, key -> value.

    The line reads `` Plan flags: `run: to-end` · `merge: auto` · ... ``;
    keys and values are lower-cased and backticks dropped. No line, or no
    entries on it, is an empty dict: every flag then takes its default.
    """
    for line in text.splitlines():
        if not line.startswith("Plan flags:"):
            continue
        flags = {}
        for entry in line[len("Plan flags:"):].split("·"):
            key, sep, value = entry.strip().strip("`").partition(":")
            if sep and key.strip():
                flags[key.strip().lower()] = value.strip().strip("`").lower()
        return flags
    return {}


def run_to_end(plan_text: str) -> bool:
    """Is this run opted in to run-to-the-end (the `run` plan flag, D-3)?

    `run: to-end` is on; `run: watch`, or no `run` entry -- every plan
    scaffolded before the flag existed -- is off and runs as today. An
    unknown value is refused and named, and so is `run: to-end` without
    `merge: auto`, which it needs. Later stages call this; none re-parses
    the line.
    """
    flags = parse_plan_flags(plan_text)
    value = flags.get("run", "")
    if value in NO_VALUE:
        return False
    if value not in RUN_VALUES:
        raise PlanError(f"plan flag `run: {value}` is not one of "
                        f"{', '.join(f'`run: {v}`' for v in sorted(RUN_VALUES))}")
    if not RUN_VALUES[value]:
        return False
    merge = flags.get("merge", "")
    if merge != "auto":
        found = "no `merge` entry" if merge in NO_VALUE else f"`merge: {merge}`"
        raise PlanError(f"plan flag `run: to-end` needs `merge: auto` on the plan flags "
                        f"line, which has {found}: the `merge: auto` flag is missing")
    return True


def parse_ledger(text: str) -> dict:
    """Stage id -> status, from `## Status`, plus the row's Result cell."""
    rows, section = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if section == "Status" and line.startswith("|"):
            cells = split_row(line)
            m = STAGE_RE.match(cells[0]) if len(cells) > 1 else None
            if m:
                words = cells[1].lower().split()
                rows[m.group(1)] = {
                    "status": words[0].strip("`") if words else "todo",
                    "verified": cells[2] if len(cells) > 2 else "",
                    "result": cells[4] if len(cells) > 4 else "",
                }
    return rows


def parse_blocked(text: str) -> dict:
    """Stage id -> first line of its `### S<N>` section in BLOCKED.md."""
    out, current = {}, None
    for line in text.splitlines():
        if line.startswith("### "):
            m = STAGE_RE.match(line[4:].strip())
            current = m.group(1) if m else None
            if current:
                out[current] = ""
            continue
        if line.startswith("## "):
            current = None
            continue
        if current and not out[current] and line.strip():
            out[current] = line.strip()
    return out


def stage_arg(stage_id: str) -> str:
    """`S3` -> `3`, `S3a` -> `3a`, `SF` -> `f`: what `/stage-run` takes."""
    return "f" if stage_id == "SF" else stage_id[1:]


def effort_flag(value: str) -> str:
    """Index effort -> `--effort` value; empty when the row books none."""
    if not value:
        return ""
    if value not in EFFORTS:
        raise PlanError(f"effort {value!r} is not one of {', '.join(sorted(EFFORTS))}")
    return EFFORTS[value]


def select(stages: list[dict], ledger: dict, blocked: dict | None = None) -> dict:
    """The runnable set, and why nothing else is.

    Returns {"runnable": [<row>, ...], "stage": <the first, or None>,
    "gated": [...], "waiting": [...], "complete": bool}. A stage is runnable
    when its row reads `todo` (or is missing) and every `depends` entry reads
    `done` or `skipped`; it is fired only when its gate is `auto`, absent or
    `local`. The set is in index order. A stage with a BLOCKED.md section
    reads `blocked` until a person deletes the section, whatever its row
    says, as it does for the cloud runner.
    """
    status = {s["id"]: ledger.get(s["id"], {}).get("status", "todo") for s in stages}
    for sid in blocked or {}:
        if sid in status and status[sid] not in CLOSED:
            status[sid] = "blocked"
    gated, waiting, runnable = [], [], []
    for s in stages:
        if status[s["id"]] != "todo":
            if status[s["id"]] not in CLOSED:
                waiting.append({"id": s["id"], "status": status[s["id"]]})
            continue
        if not all(status.get(d) in CLOSED for d in s["depends"]):
            continue
        if s["gate"] not in FIRED_GATES:
            gated.append({"id": s["id"], "gate": s["gate"],
                          "known": s["gate"] in KNOWN_GATES})
            continue
        runnable.append(s)
    complete = all(v in CLOSED for v in status.values())
    return {"runnable": runnable, "stage": runnable[0] if runnable else None,
            "gated": gated, "waiting": waiting, "complete": complete}


# Run to the end (D-6): what a stage that ends short of `done` becomes instead
# of a stop, and what the driver tells the operator when such a run starts.
BLOCKER_OUTCOMES = ("stage-blocked", "stage-stopped", "stage-dead", "stage-background", "stage-location",
                    "in-flight")
AWAKE_NOTICE = ("run to the end: a blocked stage is set aside and the run carries on with every "
                "stage that does not depend on it, so keep this machine awake until the run ends")


def dependents(stages: list[dict], ids: set[str]) -> set[str]:
    """Every stage that depends on one in `ids`, directly or through another."""
    out: set[str] = set()
    grew = True
    while grew:
        grew = False
        for s in stages:
            if s["id"] not in out and s["id"] not in ids and set(s["depends"]) & (ids | out):
                out.add(s["id"])
                grew = True
    return out


def final_state(stages: list[dict], ledger: dict, blocked: dict, blockers: list[dict]) -> dict:
    """Where a run to the end leaves the plan (D-6): the stages done, the
    blocked ones -- this run's blockers first, then rows or BLOCKED.md
    sections already there -- and the stages not run, each with the
    unfinished stages it waits on and, when it is not one a driver fires, its
    gate. The plan is always left open: nothing is closed or deleted."""
    status = {s["id"]: ledger.get(s["id"], {}).get("status", "todo") for s in stages}
    for sid in blocked:
        if sid in status and status[sid] not in CLOSED:
            status[sid] = "blocked"
    out_blocked = [{"id": b["stage"], "outcome": b["status"], "message": b["message"]} for b in blockers]
    seen = {b["id"] for b in out_blocked}
    for s in stages:
        if status[s["id"]] == "blocked" and s["id"] not in seen:
            reason = blocked.get(s["id"]) or ledger.get(s["id"], {}).get("result", "")
            out_blocked.append({"id": s["id"], "outcome": "blocked", "message": reason})
            seen.add(s["id"])
    not_run = []
    for s in stages:
        if status[s["id"]] in CLOSED or s["id"] in seen:
            continue
        entry = {"id": s["id"], "status": status[s["id"]],
                 "waits_on": [d for d in s["depends"] if status.get(d) not in CLOSED]}
        if s["gate"] not in FIRED_GATES:
            entry["gate"] = s["gate"]
        not_run.append(entry)
    return {"done": [s["id"] for s in stages if status[s["id"]] in CLOSED],
            "blocked": out_blocked, "not_run": not_run, "plan_open": True,
            "close": CLOSE_EXPLICIT if (out_blocked or not_run) else "ready"}


def final_text(final: dict) -> str:
    """The final state in one line, for the STATUS line."""
    def waits(entry: dict) -> str:
        why = [f"waits on {', '.join(entry['waits_on'])}"] if entry["waits_on"] else []
        if entry.get("gate"):
            why.append(f"gate {entry['gate']}")
        if not why and entry["status"] != "todo":
            why.append(entry["status"])
        return f"{entry['id']} ({'; '.join(why)})" if why else entry["id"]
    parts = [f"done: {', '.join(final['done']) or 'none'}",
             "blocked: " + (", ".join(f"{b['id']} ({b['outcome']})" for b in final["blocked"]) or "none"),
             "not run: " + (", ".join(waits(e) for e in final["not_run"]) or "none")]
    return "; ".join(parts) + "; the plan stays open"


# Partial close (D-6): what a stopped run records about closing, and the
# Result-cell prefix a partial close writes on each row it carries over.
RESUME_RUN = "a fresh `/plan-run-local` (`driver run --resume`)"
CLOSE_EXPLICIT = ("explicit: nothing closes this plan but a person's /plan-staged-rollout:plan-close, "
                  "which closes the finished stages partially and carries the rest over")
CARRIED = "carried over"
REVIEW_ID = "SF"


def close_gate(plan_text: str, ledger_text: str, blocked_text: str = "") -> dict:
    """`/plan-close`'s completion gate over the status table (D-6).

    Returns {"verdict": "close" | "partial" | "refused", "run_to_end",
    "partial": bool, "carried": [...], "pending": [...], "reason"}.

    - `close`: every row is `done` or `skipped`. `partial` is true when a
      partial close already carried rows over (their Result starts `carried
      over`), and `carried` lists them.
    - `partial` (only under `run: to-end`): the run stopped on blocked or
      critical rows. `carried` lists them first -- a `blocked` row or
      BLOCKED.md section, then a `human`, `live` or unknown gate -- and then
      every stage that waits on one, directly or through another, each with
      `why`. The final review stage is never carried: it runs over the done
      subset once the rest is carried over (`apply_partial`).
    - `refused`: an unfinished row without the flag, as today; under the flag,
      a stage still runnable or in flight (`doing` with no block), which the
      run or the stage itself finishes first. `pending` names each one.

    Raises PlanError on a bad `run` flag, as `run_to_end()` does.
    """
    stages = parse_index(plan_text)
    to_end = run_to_end(plan_text)
    ledger, blocked = parse_ledger(ledger_text), parse_blocked(blocked_text)
    status = {s["id"]: ledger.get(s["id"], {}).get("status", "todo") for s in stages}
    for sid in blocked:
        if sid in status and status[sid] not in CLOSED:
            status[sid] = "blocked"
    result = {sid: ledger.get(sid, {}).get("result", "") for sid in status}
    by_id = {s["id"]: s for s in stages}
    before = [{"id": sid, "name": by_id[sid]["name"], "why": result[sid]} for sid in status
              if status[sid] == "skipped" and result[sid].lower().startswith(CARRIED)]
    out = {"run_to_end": to_end, "partial": bool(before), "carried": before, "pending": [], "reason": ""}
    unfinished = [s for s in stages if status[s["id"]] not in CLOSED]
    if not unfinished:
        out["verdict"] = "close"
        out["reason"] = ("every row is done or skipped; " +
                         ("the plan closes partially: " + ", ".join(c["id"] for c in before) +
                          " were carried over" if before else "the plan closes in full"))
        return out

    def pending(ids) -> list[dict]:
        return [{"id": s["id"], "name": s["name"], "status": status[s["id"]]} for s in stages if s["id"] in ids]

    if not to_end:
        out.update(verdict="refused", pending=pending({s["id"] for s in unfinished}),
                   reason="a row is not done or skipped and the plan does not run to the end: "
                          "finish or resolve each pending stage first")
        return out
    roots_blocked = [s["id"] for s in unfinished if status[s["id"]] == "blocked" and s["id"] != REVIEW_ID]
    roots_critical = [s["id"] for s in unfinished if status[s["id"]] == "todo" and s["id"] != REVIEW_ID
                      and s["gate"] not in FIRED_GATES]
    roots = set(roots_blocked) | set(roots_critical)
    behind = dependents(stages, roots) - {REVIEW_ID} if roots else set()
    carried_ids = roots | behind
    rest = [s["id"] for s in unfinished if s["id"] not in carried_ids and s["id"] != REVIEW_ID]
    if rest:
        out.update(verdict="refused", pending=pending(set(rest)),
                   reason="a stage is still runnable or in flight: a partial close takes only a stopped "
                          "run, so finish it, or run /plan-run-local again, first")
        return out
    if not roots:  # only the final review is left: the ordinary refusal
        out.update(verdict="refused", pending=pending({REVIEW_ID}),
                   reason="only the final review stage is left: run it first")
        return out
    status_of = {s["id"]: s for s in stages}
    carried = []
    for sid in [s["id"] for s in stages if s["id"] in roots_blocked] + \
               [s["id"] for s in stages if s["id"] in roots_critical]:
        s = status_of[sid]
        if sid in roots_blocked:
            why = "blocked: " + (blocked.get(sid) or result[sid] or "no reason recorded")
        else:
            why = f"critical: gate `{s['gate']}`, never run unattended"
        carried.append({"id": sid, "name": s["name"], "status": status[sid], "why": why})
    for s in stages:
        if s["id"] in behind:
            waits = [d for d in s["depends"] if d in carried_ids]
            carried.append({"id": s["id"], "name": s["name"], "status": status[s["id"]],
                            "why": f"not run: waits on {', '.join(waits)}"})
    out.update(verdict="partial", partial=True, carried=before + carried,
               reason="the run stopped on blocked or critical stages: an explicit /plan-close carries "
                      "them over, then the final review runs over the done subset")
    out["to_carry"] = [c["id"] for c in carried]
    return out


def parked_entries(gate: dict, files: dict[str, str], day: str) -> str:
    """One `PARKED.md` entry per row the partial close carries over, in the
    shape `parked.py append` takes."""
    blocks = []
    for c in gate["carried"]:
        if c["id"] not in gate.get("to_carry", []):
            continue
        where = f" (stage file `{files[c['id']]}`)" if files.get(c["id"]) else ""
        blocks.append("\n".join([
            f"### Carried over by a partial close: {c['name']}",
            f"- **From:** {c['id']} · {day}",
            (f"- **What:** the stage {c['name']}{where} was not finished when the plan closed: "
             f"{c['why']}. Its Goal and unticked Steps are the work left, and its stage branch or "
             "PR, if one exists, holds what was done."),
            ("- **Why parked:** the run stopped short of it and a person closed the plan partially with "
             "an explicit /plan-close; it carries over to a later plan or a ticket."),
        ]))
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def carry_rows(ledger_text: str, gate: dict, day: str) -> str:
    """The ledger with each row the partial close carries over recorded
    `skipped`, unverified, with a Result that starts `carried over`."""
    why = {c["id"]: c["why"] for c in gate["carried"] if c["id"] in gate.get("to_carry", [])}
    out, section = [], None
    for line in ledger_text.splitlines(keepends=True):
        if line.startswith("## "):
            section = line[3:].strip()
        if section == "Status" and line.startswith("|"):
            cells = split_row(line)
            m = STAGE_RE.match(cells[0]) if len(cells) > 1 else None
            if m and m.group(1) in why:
                text = f"{CARRIED} ({why[m.group(1)]})".replace("|", "/")
                cells = [cells[0], "skipped", "no", day, text] + cells[5:]
                end = "\r\n" if line.endswith("\r\n") else "\n"
                line = "| " + " | ".join(cells) + " |" + end
        out.append(line)
    return "".join(out)


def next_to_start(candidates: list[dict], running: list[dict]) -> dict | None:
    """The first candidate that may start beside the stages in `running`.

    Skipped: a stage already running, one that depends on a running stage,
    and a second `gate: live` stage. The runnable set never holds the last
    two (its `depends` are closed, and `live` is never fired); a stage named
    by `--resume` or waiting out a limit is checked here all the same.
    """
    ids = {s["id"] for s in running}
    live = any(s["gate"] == "live" for s in running)
    for s in candidates:
        if s["id"] in ids or ids & set(s["depends"]):
            continue
        if live and s["gate"] == "live":
            continue
        return s
    return None


def outcome(before: str, after: str, blocked: bool, killed: bool, pushed: bool = False,
            limited: bool = False, pending: bool = False) -> str:
    """Classify a finished stage session by its ledger row and stage branch.

    `done`/`skipped` carry on; `blocked`, or `doing` with a BLOCKED.md
    section, is a block; a session that ended on the usage limit is
    `stage-limited`, whatever its row says; `doing` with none is a stop (a
    refused merge, the breaker). A row that never moved is a stop too when the
    session pushed its stage branch, since the `doing` flip rides that branch
    until it merges; with no push it is a dead run, as in remote-driver.md.
    Either of those two is `stage-background` instead when the session ended
    its last turn with a background command `pending` (`BackgroundCommands`).
    """
    if after in CLOSED:
        return "done"
    if after == "blocked" or (after == "doing" and blocked):
        return "stage-blocked"
    if limited:
        return "stage-limited"
    if pending:
        return "stage-background"
    if killed:
        return "stage-dead"
    if after == before:
        return "stage-stopped" if pushed else "stage-dead"
    if after == "doing":
        return "stage-stopped"
    return "stage-dead"


# --- the usage limit ------------------------------------------------------------

def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def windows_in(event: dict) -> dict:
    """Both windows in a `rate_limit_event` line, by window: {"five_hour",
    "weekly"} -> {"percent", "resets_at"}.

    `utilization` is a fraction and `resetsAt` epoch seconds. The windows sit
    under `unifiedWindows.five_hour` and `.seven_day`; an older line carries
    one at the top level with `rateLimitType` `five_hour` or `seven_day`. A
    window whose `utilization` is missing or not a number is left out.
    """
    if not isinstance(event, dict) or event.get("type") != "rate_limit_event":
        return {}
    info = event.get("rate_limit_info")
    if not isinstance(info, dict):
        return {}
    unified = info.get("unifiedWindows") if isinstance(info.get("unifiedWindows"), dict) else {}
    found = {}
    for window, name in (("five_hour", "five_hour"), ("weekly", "seven_day")):
        held = unified.get(name)
        if not isinstance(held, dict):
            held = info if info.get("rateLimitType") == name else None
        if held is None or _number(held.get("utilization")) is None:
            continue
        found[window] = {"percent": round(_number(held["utilization"]) * 100, 1),
                         "resets_at": _number(held.get("resetsAt"))}
    return found


def limit_hit(event: dict) -> dict | None:
    """{"resets_at", "type"} when a stream-json line says the session hit its limit.

    Two signs: a `rate_limit_event` whose status is `rejected` while no extra
    usage is being drawn, and an assistant line whose `error` is `rate_limit`
    (the CLI's own "You've hit your limit" message). Either may carry the
    reset; the prose is never parsed.
    """
    if not isinstance(event, dict):
        return None
    if event.get("type") == "rate_limit_event":
        info = event.get("rate_limit_info")
        if isinstance(info, dict) and info.get("status") == "rejected" and not info.get("isUsingOverage"):
            return {"resets_at": _number(info.get("resetsAt")), "type": info.get("rateLimitType")}
        return None
    if event.get("type") == "assistant" and event.get("error") == "rate_limit":
        for holder in (event, event.get("message")):
            params = holder.get("apiErrorParams") if isinstance(holder, dict) else None
            info = params.get("rate_limit_info") if isinstance(params, dict) else None
            if isinstance(info, dict):
                return {"resets_at": _number(info.get("resetsAt")), "type": info.get("rateLimitType")}
        return {"resets_at": None, "type": None}
    return None


def transcripts(session_id: str | None, env: dict) -> list[Path]:
    """The transcript files Claude Code keeps for a session; empty when none."""
    if not session_id or not re.fullmatch(r"[A-Za-z0-9-]+", session_id):
        return []
    base = Path(env.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return list(base.glob(f"*/{session_id}.jsonl"))


def written_at(event: dict) -> float:
    """When a transcript line was written, in epoch seconds; 0 when it does not say."""
    try:
        return datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00")).timestamp()
    except (KeyError, AttributeError, TypeError, ValueError):
        return 0.0


def transcript_limit(session_id: str | None, env: dict, since: float | None = None) -> dict | None:
    """The limit hit recorded in a stage session's own transcript, if any.

    The transcript keeps the CLI's limit message with `apiErrorParams`
    (`usage_limit_reached`, the reset in epoch seconds) even when the
    stream-json line did not carry it. Only the last hit counts. A continued
    session's transcript still holds the hit that cut it off, so `since`, its
    relaunch in epoch seconds, leaves out what was written before.
    """
    found = None
    for path in transcripts(session_id, env):
        try:
            with path.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if '"rate_limit"' not in line:
                        continue
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    hit = limit_hit(event)
                    if hit and (since is None or written_at(event) >= since):
                        found = hit
        except OSError:
            continue
    return found


def stage_jump(start: dict | None, end: dict | None) -> float | None:
    """Points of one window's share one stage moved, or None when unmeasurable:
    a reading missing, or the two in different windows (a reset between)."""
    if not start or not end or start.get("resets_at") is None or end.get("resets_at") is None:
        return None
    # Same window: the desktop app's reset carries milliseconds, the stream's does not.
    if abs(start["resets_at"] - end["resets_at"]) > 60 or end["percent"] < start["percent"]:
        return None
    return round(end["percent"] - start["percent"], 1)


def share_out(shares: dict, in_flight: list[str], window: str,
              before: dict | None, after: dict | None) -> None:
    """Split one window's change between two consecutive readings equally
    between the stages in flight when the second arrives, adding each part to
    that stage's total in `shares` (stage id -> window -> points). A change
    that cannot be measured (no earlier reading, a reset between) is dropped."""
    change = stage_jump(before, after)
    if change is None or not in_flight:
        return
    part = change / len(in_flight)
    for sid in in_flight:
        totals = shares.setdefault(sid, {})
        totals[window] = totals.get(window, 0.0) + part


def percent_of(reading: dict | None) -> float | None:
    return None if reading is None else reading["percent"]


def model_key(stage: dict) -> str:
    """The model a stage's increases are grouped under, as its record names it."""
    return stage["model"] or "session default"


def usage_text(window: str, reading: dict) -> str:
    return (f"{reading['percent']:g}% of the {LABELS[window]} limit used, "
            f"resets {clock_text(reading['resets_at'])}")


def ramp_line(stage_id: str, readings: dict, increases: dict, running: list[str], allowed: bool) -> str:
    """The ramp-up's one-line verdict for a stage beside stages in flight.
    `increases` holds, by window, the average counted for each stage in
    flight and for the next."""
    flight = f"{len(running)} in flight ({', '.join(running)})"
    if not readings:
        used, rule = "no 5-hour reading yet", f"no stage measured yet, so at most {START_AT_ONCE} at once"
    else:
        used = "; ".join(usage_text(w, readings[w]) for w in WINDOWS if w in readings)
        rules = []
        for w in WINDOWS:
            reading = readings.get(w)
            if reading is None:
                continue
            jumps = increases.get(w) or []
            if reading["percent"] >= ul.WRAP_AT[w]:
                rules.append(f"{LABELS[w]} at its {ul.WRAP_AT[w]:g}% wrap line")
            elif jumps and all(j is not None for j in jumps):
                total = round(reading["percent"] + sum(jumps), 1)
                rules.append(f"{LABELS[w]} {reading['percent']:g} + {' + '.join(f'{j:g}' for j in jumps)} "
                             f"= {total:g}% against {ul.BESIDE_SUM[w]:g}%")
            else:
                rules.append(f"{LABELS[w]}: not every stage measured yet, so at most {START_AT_ONCE} at once")
        rule = "; ".join(rules)
    verdict = f"{stage_id} starts beside them" if allowed else f"{stage_id} waits for a stage to end"
    return f"usage gate: {used}; {flight}; {rule}: {verdict}"


# --- the machine's room -------------------------------------------------------

def parse_meminfo(text: str) -> float | None:
    """`/proc/meminfo`'s MemAvailable, in MB."""
    m = re.search(r"^MemAvailable:\s+(\d+)\s*kB", text, re.M)
    return int(m.group(1)) / 1024 if m else None


def parse_vm_stat(text: str) -> float | None:
    """macOS `vm_stat`: free, inactive and speculative pages, in MB."""
    size = re.search(r"page size of (\d+) bytes", text)
    pages = [re.search(rf"^Pages {name}:\s+(\d+)", text, re.M) for name in ("free", "inactive", "speculative")]
    if not size or not pages[0]:
        return None
    return sum(int(m.group(1)) for m in pages if m) * int(size.group(1)) / 2**20


def free_memory_windows() -> float | None:
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    *((name, ctypes.c_ulonglong) for name in (
                        "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                        "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual"))]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return status.ullAvailPhys / 2**20


def free_memory_mb() -> float | None:
    """Free physical memory in MB, read from the platform; None when it
    cannot be read, and then the cap alone decides."""
    try:
        if sys.platform == "win32":
            return free_memory_windows()
        if sys.platform.startswith("linux"):
            return parse_meminfo(Path("/proc/meminfo").read_text(encoding="ascii", errors="replace"))
        if sys.platform == "darwin":
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=10)
            return parse_vm_stat(out.stdout) if out.returncode == 0 else None
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return None
    return None


def default_parallel(cores: int | None) -> int:
    """The cap when CLAUDE_STAGE_MAX_PARALLEL is unset: half the cores, at least one."""
    return max(1, (cores or 1) // 2)


def room_allows(free_mb: float | None, in_flight: int, cap: int) -> bool:
    """May one more stage start beside `in_flight` running ones, for the
    machine? The first stage is never held: with nothing in flight the run
    goes on as a serial run would. Beside running stages: under the cap, and
    with STAGE_SESSION_MB × MEMORY_MARGIN free when free memory can be read."""
    if in_flight == 0:
        return True
    if in_flight >= cap:
        return False
    return free_mb is None or free_mb >= STAGE_SESSION_MB * MEMORY_MARGIN


def room_line(stage_id: str, free_mb: float | None, running: list[str], cap: int,
              cap_from: str, allowed: bool) -> str:
    """The room check's one-line verdict, as the status file gives it."""
    flight = f"{len(running)} in flight ({', '.join(running)})" if running else "nothing in flight"
    need = STAGE_SESSION_MB * MEMORY_MARGIN
    if free_mb is None:
        memory = "free memory could not be read, so the cap alone decides"
    else:
        memory = (f"{free_mb:,.0f} MB free against {need:,.0f} MB needed "
                  f"({STAGE_SESSION_MB:,} MB a stage session × {MEMORY_MARGIN:g})")
    rule = f"at most {cap} at once ({cap_from})"
    if not running:
        verdict = f"{stage_id} starts (the first stage is never held for room)"
    elif allowed:
        verdict = f"{stage_id} starts beside them"
    else:
        short = "the cap is reached" if len(running) >= cap else "memory is short"
        verdict = f"{stage_id} is held for resources ({short}) and waits for a stage to end"
    return f"resources: {flight}; {rule}; {memory}: {verdict}"


def gate_line(stage_id: str, readings: dict, averages: dict, holding: list[str]) -> str:
    """The gate's one-line verdict, as the status file and `next` give it.
    `averages` holds, by window, the average increase counted for the stage."""
    if not readings:
        return f"usage gate: no 5-hour reading yet; {stage_id} starts unchecked"
    parts = []
    for w in WINDOWS:
        reading = readings.get(w)
        if reading is None:
            continue
        avg = averages.get(w)
        rule = (f"average stage increase {round(avg, 1):g} points" if avg is not None
                else "no stage measured yet")
        parts.append(f"{usage_text(w, reading)} ({rule})")
    verdict = (f"{stage_id} waits for the reset ({', '.join(LABELS[w] for w in holding)})" if holding
               else f"{stage_id} starts")
    return f"usage gate: {'; '.join(parts)}: {verdict}"


FIVE_HOUR_FLAGS = ("--usage-percent", "--usage-resets-at")
WEEKLY_FLAGS = ("--usage-weekly-percent", "--usage-weekly-resets-at")


def parse_reset(text: str, flag: str = "--usage-resets-at") -> float:
    """A reset flag: epoch seconds, or an ISO 8601 time such as the desktop
    app's `resetsAt` (`2026-11-23T16:00:00.885Z`)."""
    try:
        return ul.parse_time(text)
    except ValueError:
        raise PlanError(f"{flag} {text!r}: give epoch seconds or an ISO 8601 time") from None


def seed_reading(percent: float | None, resets_at: str | None,
                 flags: tuple[str, str] = FIVE_HOUR_FLAGS) -> dict | None:
    if percent is None and resets_at is None:
        return None
    if percent is None or resets_at is None:
        raise PlanError(f"{flags[0]} and {flags[1]} go together")
    if not 0 <= percent <= 100:
        raise PlanError(f"{flags[0]} {percent:g}: give 0 to 100")
    return {"percent": float(percent), "resets_at": parse_reset(resets_at, flags[1])}


def seed_readings(args: argparse.Namespace) -> dict:
    """The readings `run` and `next` are given, by window."""
    seeds = {"five_hour": seed_reading(args.usage_percent, args.usage_resets_at),
             "weekly": seed_reading(args.usage_weekly_percent, args.usage_weekly_resets_at, WEEKLY_FLAGS)}
    return {w: r for w, r in seeds.items() if r}


# --- the launcher -------------------------------------------------------------

def parse_version(text: str) -> tuple[int, int, int] | None:
    m = VERSION_RE.search(text or "")
    return tuple(int(g) for g in m.groups()) if m else None


def settings(env: dict) -> dict:
    mode = env.get("CLAUDE_STAGE_PERMISSION_MODE", "").strip() or "auto"
    if mode not in PERMISSION_MODES:
        raise PlanError(f"CLAUDE_STAGE_PERMISSION_MODE={mode!r}: use one of "
                        f"{', '.join(sorted(PERMISSION_MODES))}")
    idle = env.get("CLAUDE_STAGE_IDLE_MINUTES", "").strip() or str(IDLE_MINUTES)
    budget = env.get("CLAUDE_STAGE_MAX_BUDGET_USD", "").strip()
    wait = env.get("CLAUDE_STAGE_MAX_WAIT_HOURS", "").strip() or str(MAX_WAIT_HOURS)
    try:
        idle_min = float(idle)
        wait_hours = float(wait)
        if idle_min <= 0 or wait_hours < 0:
            raise ValueError
        if budget:
            float(budget)
    except ValueError:
        raise PlanError("CLAUDE_STAGE_IDLE_MINUTES must be a positive number, "
                        "CLAUDE_STAGE_MAX_WAIT_HOURS zero or more and "
                        "CLAUDE_STAGE_MAX_BUDGET_USD a number") from None
    parallel = env.get("CLAUDE_STAGE_MAX_PARALLEL", "").strip()
    if parallel:
        if not (parallel.isascii() and parallel.isdigit()) or int(parallel) < 1:
            raise PlanError(f"CLAUDE_STAGE_MAX_PARALLEL={parallel!r}: give a whole number, 1 or more")
        cap, cap_from = int(parallel), "CLAUDE_STAGE_MAX_PARALLEL"
    else:
        cores = os.cpu_count()
        cap = default_parallel(cores)
        cap_from = f"half of {cores} cores" if cores else "the core count could not be read"
    return {
        "max_parallel": cap,
        "max_parallel_from": cap_from,
        "launcher": env.get("CLAUDE_STAGE_LAUNCHER", "").strip() or "claude",
        "mode": mode,
        "idle_seconds": idle_min * 60,
        "max_wait_seconds": wait_hours * 3600,
        "budget": budget,
        "scrub": env.get("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB", "").strip().lower() not in ("", "0", "false"),
    }


TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"


def user_scope_token() -> str | None:
    """The long-lived login token saved at Windows user scope, or None.

    A desktop-app session does not pass it to the commands it runs, so the
    driver reads it from the registry. Windows only. The value is returned to
    the caller and goes nowhere else: never printed, logged or written.
    """
    if os.name != "nt":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, _kind = winreg.QueryValueEx(key, TOKEN_VAR)
    except (ImportError, OSError):
        return None
    return value.strip() if isinstance(value, str) and value.strip() else None


def auth_ok(launcher: list[str], env: dict) -> bool:
    auth = subprocess.run([*launcher, "auth", "status"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    try:
        logged_in = json.loads(auth.stdout).get("loggedIn") is True
    except (ValueError, AttributeError):
        logged_in = False
    return not auth.returncode and logged_in


NOT_LOGGED_IN = ("stage sessions are not logged in: run `claude auth login` in a terminal, set "
                 f"{TOKEN_VAR} (on Windows at user scope, which the driver reads), or point "
                 "CLAUDE_STAGE_LAUNCHER at a wrapper that supplies the login")


def check_launcher(conf: dict, env: dict, launcher_argv: list[str] | None = None,
                   token_reader=None) -> tuple[tuple[str, str] | None, list[str] | None, dict, str]:
    """The checks before the first stage: the launcher exists, its version is new
    enough, stage sessions are logged in.

    Returns (problem, launcher, env, login). `problem` is None or a
    (stop reason, detail) pair; `env` is what stage sessions run in, `env` plus
    the user-scope token when that is what makes them logged in; `login` says
    how they log in: `session` (they already are), `user-scope` (the token
    read from Windows user scope) or `launcher` (the wrapper's own, unchecked).
    """
    launcher = launcher_argv
    if not launcher:
        found = shutil.which(conf["launcher"])
        launcher = [found] if found else None
    if not launcher:
        return (("launcher-missing",
                 f"{conf['launcher']!r} is not on PATH (CLAUDE_STAGE_LAUNCHER names the command)"),
                None, env, "none")
    if launcher_argv:
        return None, launcher, env, "launcher"
    ver = subprocess.run([*launcher, "--version"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    found = parse_version(ver.stdout)
    if not found or found < MIN_VERSION:
        want = ".".join(map(str, MIN_VERSION))
        return (("version-too-old",
                 f"Claude Code {ver.stdout.strip() or 'unknown'}; {want} or later is needed"),
                launcher, env, "none")
    wrapped = bool(env.get("CLAUDE_STAGE_LAUNCHER", "").strip())
    if auth_ok(launcher, env):
        return None, launcher, env, "launcher" if wrapped else "session"
    # A wrapper supplies its own login, so the token is only tried without one,
    # and never over a token the session already carries.
    if not wrapped and not env.get(TOKEN_VAR, "").strip():
        token = (token_reader or user_scope_token)()
        if token:
            with_token = {**env, TOKEN_VAR: token}
            if auth_ok(launcher, with_token):
                return None, launcher, with_token, "user-scope"
    return ("not-logged-in", NOT_LOGGED_IN), launcher, env, "none"


def session_title(slug: str, stage: dict) -> str:
    """The name a launched session gets (`references/session-title.md`)."""
    if stage["id"] == "closeout":
        return f"{slug}: closing"
    name = re.sub(r"[`*]", "", stage.get("name") or "").strip()
    return f"{slug} {stage['id']}: {name}" if name else f"{slug} {stage['id']}"


def stage_command(launcher: list[str], stage: dict, conf: dict, prompt: str | None = None) -> list[str]:
    prompt = prompt or f"/plan-staged-rollout:stage-run {stage_arg(stage['id'])} --unattended --runner local"
    cmd = [*launcher, "-p", prompt]
    if conf.get("slug"):
        cmd += ["-n", session_title(conf["slug"], stage)]
    if stage["model"]:
        cmd += ["--model", stage["model"]]
    effort = effort_flag(stage["effort"])
    if effort:
        cmd += ["--effort", effort]
    cmd += ["--output-format", "stream-json", "--verbose",
            "--permission-prompts", "none", "--permission-mode", conf["mode"]]
    if conf.get("to_end"):  # the allow list (D-5); both list flags take several values, so a `--` flag follows each
        cmd += ["--setting-sources", "", "--plugin-dir", str(PLUGIN_ROOT),
                "--allowedTools", *ALLOWED_TOOLS, *conf.get("tools", ()),
                "--strict-mcp-config", "--mcp-config", EMPTY_MCP]
    if conf["budget"]:
        cmd += ["--max-budget-usd", conf["budget"]]
    return cmd


CONTINUE_PROMPT = (
    "A usage limit cut this session off in the middle of its stage, and it has reset since. Hours may have "
    "passed: the background commands, subagents and monitors you had started are gone, so run again what you "
    "still need. Your uncommitted work was left as it was. Go to your stage worktree by its absolute path, as "
    "a command of its own, and read `git status` there. Then fetch, and read the plan branch's ledger and "
    "`.plan/BLOCKED.md` as they stand on origin: on a block for this stage, stop and change nothing. "
    "Otherwise carry on with the stage from where it stopped, under the same instructions as before.")
CLOSE_PROMPT = "/plan-staged-rollout:plan-close --unattended"
CLOSE_HINT_RE = re.compile(r"^> \*\*model `([^`]+)`, effort `([^`]+)`\*\*", re.MULTILINE)


def closeout_stage() -> dict:
    """Closeout as the driver launches it (D-7): the model and effort of
    `commands/plan-close.md`'s launch hint, the one place they live."""
    try:
        m = CLOSE_HINT_RE.search((PLUGIN_ROOT / "commands" / "plan-close.md").read_text(encoding="utf-8"))
    except OSError:
        m = None
    model, effort = (m.group(1), m.group(2)) if m else ("sonnet", "medium")
    return {"id": "closeout", "name": "closeout", "depends": [], "model": model, "effort": effort,
            "gate": "auto"}


def driver_lands(stage: dict, to_end: bool) -> bool:
    """Whether this driver merges the stage's PR itself (`Driver.land`): every
    stage of a `run: to-end` plan, in the home repository or in another one of
    `## Repositories`. The one answer: the launch passes it to the session
    (`PSR_DRIVER_MERGES`), and `conclude` acts on it, so the two cannot
    disagree."""
    return to_end


def to_end_conf(conf: dict) -> dict:
    """The settings a `run: to-end` stage session launches with: the allow list
    in `dontAsk`, whatever CLAUDE_STAGE_PERMISSION_MODE says (D-5)."""
    return {**conf, "mode": TO_END_MODE, "to_end": True}


def check_init(init: dict, stage: dict, conf: dict) -> list[str]:
    """What in the session's opening line differs from what was asked."""
    problems = []
    mode = init.get("permissionMode") or ""
    if MODE_ALIASES.get(mode, mode) != conf["mode"]:
        problems.append(f"permission mode {mode or 'unreported'!r}, asked {conf['mode']!r}"
                        + ((" (CLAUDE_CODE_SUBPROCESS_ENV_SCRUB is set, which forces Manual)" if conf.get("scrub")
                            else " (auto mode is unavailable to this session)") if conf["mode"] == "auto" else ""))
    model = (init.get("model") or "").lower()
    if stage["model"] and stage["model"].lower() not in model:
        problems.append(f"model {init.get('model')!r}, asked {stage['model']!r}")
    effort = init.get("effort")
    want = effort_flag(stage["effort"])
    if want and effort and effort != want:
        problems.append(f"effort {effort!r}, asked {want!r}")
    return problems


# --- queued outward writes (D-5) -----------------------------------------------
# Token formats scanned for before anything is queued (D-16): a match refuses
# the item, and `scan` gives a pass/fail line for text a stage records.
TOKEN_FORMATS = (
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
)
stage_issue_target = mr.stage_issue_target


def token_hits(text: str) -> list[str]:
    """The token formats found in `text`, by name; empty when it is clean."""
    return [name for name, rx in TOKEN_FORMATS if rx.search(text or "")]


def plan_prs(prs: list[dict], branch: str) -> set[int]:
    """The plan's own pull requests: from the plan branch or a stage branch of
    it, or into the plan branch."""
    return {int(pr["number"]) for pr in prs
            if pr.get("baseRefName") == branch or pr.get("headRefName") == branch
            or str(pr.get("headRefName", "")).startswith(f"{branch}-s")}


def read_spool(path: Path) -> list:
    """The items one stage session's adapters queued, one JSON object per
    line; a line that is not one is kept as its raw text, to be refused."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return []
    items = []
    for line in lines:
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            item = None
        items.append(item if isinstance(item, dict) else line)
    return items


def queue_entry(item, unit: str, own: set[tuple[str, int]], home: str = "") -> tuple[dict | None, str | None]:
    """One queued write as the driver records it, or why it is refused. Only
    the plan's own issues and PRs can be targeted, and an item carrying a
    token format is never queued (D-16). The unit is the driver's, never the
    session's own claim. New issues (`create-issues`, #469) come from the
    driver alone (`queue_issues`), into `home`, the plan's own repository."""
    if not isinstance(item, dict):
        return None, "an unreadable queue line"
    op = str(item.get("op") or "write")
    if op == rr.CREATE_ISSUES:
        repo = str(item.get("repo") or "").lower()
        if not home or repo != home:
            return None, f"{op} in {repo or 'no named repository'}: new issues go into the plan's own repository only"
        text = rr.issues_text(item["issues"])
        hits = token_hits(text)
        if hits:
            return None, f"{op} in {repo}: carries a token format ({', '.join(hits)})"
        return {"unit": unit, "target": repo, "op": op, "text": text, "issues": item["issues"], "queued": now()}, None
    repo, number = str(item.get("repo") or "").lower(), item.get("number")
    try:
        number = int(number) if number is not None else None
    except (TypeError, ValueError):
        number = None
    if not repo or number is None:
        return None, f"{op} names no existing issue or PR, and only the plan's own can be targeted"
    if (repo, number) not in own:
        return None, f"{op} on {repo}#{number}: not one of the plan's own issues or PRs"
    hits = token_hits(json.dumps(item, ensure_ascii=False))
    if hits:
        return None, f"{op} on {repo}#{number}: carries a token format ({', '.join(hits)})"
    return {"unit": unit, "target": f"{repo}#{number}", "op": op, "text": str(item.get("text") or ""),
            "moment": item.get("moment"), "argv": item.get("argv") or [], "files": item.get("files") or {},
            "queued": now()}, None


def append_queue(path: Path, entries: list[dict]) -> None:
    """Add entries to the run's queue file, one JSON object per line."""
    if not entries:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for entry in entries:
            fh.write(json.dumps(entry, ensure_ascii=True) + "\n")


# --- git and files ------------------------------------------------------------

def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """One git command, stopped after GIT_TIMEOUT_SECONDS (raises GitTimeout).

    A child that keeps git's output pipe open after git is stopped (an ssh
    transport, on Windows) can still block the wait; the watchdog is the
    backstop for that.
    """
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=GIT_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        raise GitTimeout(f"`git {' '.join(args)}` gave no answer in {GIT_TIMEOUT_SECONDS:g} s") from None


def stage_heads(repo: Path, plan_branch: str, stage_id: str) -> dict[str, str]:
    """The stage's branches (`<plan>-s<N>`, `-redo-<K>`) as `{ref: sha}`, on
    origin when there is one, else local."""
    want = re.compile(rf"refs/heads/{re.escape(plan_branch)}-s{re.escape(stage_arg(stage_id).lower())}(-redo-\d+)?$")
    r = git(repo, "ls-remote", "--heads", "origin")
    if r.returncode:
        r = git(repo, "for-each-ref", "--format=%(objectname)\t%(refname)", "refs/heads")
    heads = (line.split("\t", 1) for line in r.stdout.splitlines() if "\t" in line)
    return {ref.strip(): sha for sha, ref in heads if want.match(ref.strip())}


def landing_branch(heads: dict[str, str], first: str) -> str:
    """The stage branch to land: the newest redo (`-redo-<K>`, highest K) among
    `stage_heads`, else `first`, the stage's own `<plan>-s<N>`."""
    redos = [(int(m.group(1)), ref) for ref in heads if (m := re.search(r"-redo-(\d+)$", ref))]
    return max(redos)[1].removeprefix("refs/heads/") if redos else first


def stage_clone(repo: Path, plan_branch: str, stage_id: str, plan_text: str | None,
                ledger_text: str | None) -> Path:
    """The clone a stage's branches live in: `repo` (home), or, for a stage in
    another repository, the sibling clone its `## Stage locations` row names
    (validated), else its `repo` cell. Raises mr.StageStop or
    mr.PlanFormatError when that cannot be told safely."""
    if not plan_text:
        return repo
    slug = plan_branch.removeprefix("plan-")
    where = mr.locate(repo, plan_text, ledger_text or "", slug, stage_id)
    return repo if where is None else Path(where["clone"])


STAGE_SUFFIX_RE = re.compile(r"-s(?:\d+[a-z]?|f)(?:-redo-\d+)?$")


def plan_branches(repo: Path) -> list[str]:
    """The plan branches (`plan-<slug>`) here and on origin, sorted; a stage
    branch of one of them (`plan-<slug>-s<N>`, `-redo-<K>`) is left out."""
    r = git(repo, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin")
    names = set()
    for ref in r.stdout.split():
        name = ref.split("/", 2)[2] if ref.startswith("refs/heads/") else ref.split("/", 3)[-1]
        if name.startswith("plan-"):
            names.add(name)
    return sorted(n for n in names if not (STAGE_SUFFIX_RE.search(n) and STAGE_SUFFIX_RE.sub("", n) in names))


def refuse_branch(repo: Path, branch: str) -> tuple[str, str] | None:
    """The plan is the checked-out branch (#382, D-8). A protected or default
    branch is refused; when several plan branches exist the refusal names
    them, since the driver never picks one."""
    if branch not in PROTECTED and branch != default_branch(repo):
        return None
    names = plan_branches(repo)
    if len(names) > 1:
        return ("several-plans", (f"{branch} is checked out and this clone has several plan branches "
                                  f"({', '.join(names)}); check out the one to run (`git switch <branch>`), "
                                  "then run /plan-run-local again"))
    return ("protected-branch", f"{branch} is protected; check out "
            + (names[0] if names else "the plan branch"))


def check_repos(home: Path, plan_text: str | None, slug: str) -> list[str]:
    """Every row of the plan's `## Repositories`, checked before anything
    starts (#382, D-4): the sibling clone `../<name>` is there and is a git
    repository, its `origin` matches the row, and `origin/plan-<slug>`
    exists. Returns every problem found, at most one per row; a plan with no
    table returns [] without a git call."""
    if not plan_text:
        return []
    try:
        repos = mr.parse_repos(plan_text)
    except mr.PlanFormatError as e:
        return [str(e)]
    problems = []
    for row in repos:
        try:
            clone = mr.check_clone(home, row)
        except (mr.StageStop, mr.PlanFormatError) as e:
            problems.append(str(e))
            continue
        r = git(clone, "fetch", "--quiet", "origin")
        if r.returncode:
            problems.append(f"repo {row['name']}: `git -C {clone} fetch origin` failed: {r.stderr.strip()}")
        elif git(clone, "rev-parse", "--verify", "--quiet",
                 f"refs/remotes/origin/plan-{slug}").returncode:
            problems.append(f"repo {row['name']}: {clone} has no origin/plan-{slug}; "
                            "bootstrap (/plan-stages) creates it")
    return problems


def where_text(rec: dict) -> str:
    """` in <repo> on <branch>[, PR <url>]` for a stage in another
    repository; '' for a home stage."""
    if not rec.get("repo"):
        return ""
    return (f" in {rec['repo']} on {rec.get('branch') or 'no branch yet'}"
            + (f", PR {rec['pr']}" if rec.get("pr") else ""))


FINAL_MESSAGE_CAP = 500       # characters of a session's final message the driver keeps
SHORTENED = " … [shortened]"  # ends a final message that was longer


def shortened(text: str, cap: int = FINAL_MESSAGE_CAP) -> str:
    """`text` whole when it fits in `cap` characters, else cut after its last
    whole word that leaves room for the mark. A single word longer than that
    is cut where it is."""
    if len(text) <= cap:
        return text
    room = cap - len(SHORTENED)
    head = text[:room + 1]  # one more, so a word ending exactly at the limit is kept
    if not head[-1].isspace():
        head = (head.rsplit(None, 1)[0] if len(head.split()) > 1 else head[:room])
    return head.rstrip() + SHORTENED


def last_words(result: str | None) -> str:
    """`; its session's last words: "<text>"` for a halt message, from the
    session's final message (already `shortened()`), or a note
    that it left none. Flattened to one line, since the STATUS line is one
    line, and the run's session reads this instead of the stage's log."""
    text = " ".join((result or "").split())
    if not text:
        return "; its session left no final message"
    return f'; its session\'s last words: "{text}"'


def add_dirs(placed: dict) -> list[str]:
    """`--add-dir` for the sibling clone and the stage's worktree there: the
    session stays in the home clone and edits them by absolute path."""
    return ["--add-dir", str(placed["clone"]), "--add-dir", str(placed["worktree"])]


def registered_trees(repo: Path, plan_branch: str, stage_id: str) -> dict[str, Path]:
    """The home stage's worktrees git knows, as `{branch: folder}`; a folder
    may be gone."""
    want = mr.branch_re(plan_branch.removeprefix("plan-"), stage_id)
    path, trees = None, {}
    for line in git(repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = Path(line[len("worktree "):])
        elif line.startswith("branch refs/heads/") and want.fullmatch(line[len("branch refs/heads/"):]):
            trees[line[len("branch refs/heads/"):]] = path
    return trees


def work_branches(repo: Path, plan_branch: str, stage_id: str, heads: dict[str, str]) -> set[str]:
    """The home stage's branches that hold commits the plan branch lacks: local
    ones, and those on origin (`heads`, from `stage_heads`)."""
    want = mr.branch_re(plan_branch.removeprefix("plan-"), stage_id)
    plan = f"refs/remotes/origin/{plan_branch}"
    if git(repo, "rev-parse", "--verify", "--quiet", plan).returncode:
        plan = f"refs/heads/{plan_branch}"
    local = git(repo, "for-each-ref", "--format=%(refname)\t%(objectname)", "refs/heads").stdout
    tips = [*heads.items(), *(line.split("\t", 1) for line in local.splitlines())]
    # A commit this clone has not fetched makes merge-base fail: it is not merged here either.
    return {ref.removeprefix("refs/heads/") for ref, sha in tips
            if want.fullmatch(ref.removeprefix("refs/heads/"))
            and git(repo, "merge-base", "--is-ancestor", sha, plan).returncode}


def resume_tree(repo: Path, plan_branch: str, stage_id: str, branches: set[str]) -> Path | None:
    """The worktree to start a home stage's repeat in, or None to start it in
    the clone.

    The newest attempt's worktree. A branch in `branches` that has none gets
    `../<repo>-s<N>` again. When git refuses that (a folder in the way, a
    worktree registered but gone), the session starts in the clone and its
    preflight reports what is there."""
    trees = registered_trees(repo, plan_branch, stage_id)
    known = {*trees, *branches}
    if not known:
        return None
    branch = landing_branch({f"refs/heads/{b}": "" for b in known},
                            f"{plan_branch}-s{stage_arg(stage_id).lower()}")
    if branch in trees:
        return trees[branch] if trees[branch].is_dir() else None
    folder = repo.parent / (repo.name + branch.removeprefix(plan_branch))
    if git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode:
        git(repo, "fetch", "--quiet", "origin", branch)  # only on origin: git then tracks it
    return folder if git(repo, "worktree", "add", str(folder), branch).returncode == 0 else None


def uncommitted(tree: Path) -> bool:
    """Whether a working tree has changes git would report, untracked files
    included. One git cannot read counts as having some."""
    cp = git(tree, "status", "--porcelain")
    return cp.returncode != 0 or bool(cp.stdout.strip())


def fingerprint(tree: Path) -> str | None:
    """A hash of a worktree's HEAD and of its uncommitted changes, the files'
    contents included: a file edited twice reads the same in `git status`.
    None when git or a file cannot be read."""
    head = git(tree, "rev-parse", "HEAD")
    status = git(tree, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    if head.returncode or status.returncode:
        return None
    digest = hashlib.sha256((head.stdout + status.stdout).encode("utf-8"))
    for entry in filter(None, status.stdout.split("\0")):
        path = tree / entry[3:]
        try:
            if path.is_symlink():
                digest.update(os.readlink(path).encode("utf-8", "surrogateescape"))
            elif path.is_file():
                with path.open("rb") as fh:
                    while chunk := fh.read(1 << 20):
                        digest.update(chunk)
        except OSError:
            return None
        digest.update(b"\0")
    return digest.hexdigest()


def home_worktrees(repo: Path, plan_branch: str, stage_id: str) -> tuple[list[Path], Path | None]:
    """The folders outside the clone that a home stage's session works in, for
    `--add-dir`, and the one that may be removed if the session leaves it empty.

    A stage that already has a worktree gets that. Otherwise the folder
    `../<repo>-s<N>` is made here, empty, for the session's `git worktree add`
    to fill: Claude Code ignores `--add-dir` for a folder that is not there at
    launch. A folder of that name holding anything else is left out."""
    trees = registered_trees(repo, plan_branch, stage_id)
    if trees:
        return [path for path in trees.values() if path.is_dir()], None
    new = repo.parent / f"{repo.name}-s{stage_arg(stage_id).lower()}"
    try:
        new.mkdir(exist_ok=True)
        if any(new.iterdir()):
            return [], None
    except OSError:
        return [], None
    return [new], new


def drop_if_empty(folder: Path | None) -> None:
    """Remove the folder `home_worktrees` made, when nothing was put in it."""
    if folder is not None:
        try:
            folder.rmdir()
        except OSError:  # it holds the stage's worktree, or is already gone
            pass


def current_branch(repo: Path) -> str:
    r = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if r.returncode:
        raise PlanError(f"{repo} is not a git clone")
    return r.stdout.strip()


def default_branch(repo: Path) -> str:
    r = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return r.stdout.strip().split("/", 1)[-1] if r.returncode == 0 else ""


USAGE_FILE = "usage.json"     # the stage sessions' latest readings, for the in-stage check
WRAP_SUFFIX = ".wrap.json"    # <id>.wrap.json: the in-stage check told that stage to wrap up
QUEUE_FILE = "queue.jsonl"    # the run's queued outward writes (D-5): driver-owned, outside `.plan/`
SPOOL_SUFFIX = ".spool.jsonl"  # <id>.spool.jsonl: the writes one stage session's adapters queued


def read_marker(path: Path) -> dict | None:
    """The wrap marker a stage's in-stage check left, or None when there is
    none or it cannot be read as one."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("windows"), list):
        return None
    resets_at = data.get("resets_at")
    if not (resets_at is None or (isinstance(resets_at, (int, float)) and not isinstance(resets_at, bool))):
        data["resets_at"] = None
    return data


def state_dir(repo: Path, branch: str) -> Path:
    r = git(repo, "rev-parse", "--git-common-dir")
    base = Path(r.stdout.strip())
    if not base.is_absolute():
        base = repo / base
    slug = branch[5:] if branch.startswith("plan-") else branch
    return base / "plan-run-local" / re.sub(r"[^A-Za-z0-9._-]", "-", slug)


class PlanSource:
    """Plan files as pushed: `origin/<branch>` when it exists, else the tree.

    A stage's own push is the completion signal, so the pushed copy is the
    one read; a clone with no remote branch reads its working tree.
    """

    def __init__(self, repo: Path, branch: str):
        self.repo, self.branch = repo, branch

    def refresh(self) -> None:
        git(self.repo, "fetch", "--quiet", "origin", self.branch)

    def remote(self) -> bool:
        ref = f"refs/remotes/origin/{self.branch}"
        return git(self.repo, "rev-parse", "--verify", "--quiet", ref).returncode == 0

    def read(self, name: str) -> str | None:
        if self.remote():
            r = git(self.repo, "show", f"origin/{self.branch}:{PLAN_DIR}/{name}")
            return r.stdout if r.returncode == 0 else None
        path = self.repo / PLAN_DIR / name
        return path.read_text(encoding="utf-8") if path.is_file() else None

    def load(self) -> tuple[list[dict], dict, dict]:
        plan = self.read("PLAN.md")
        if plan is None:
            raise PlanError(
                f"no {PLAN_DIR}/PLAN.md on {self.branch}: the plan folder must be at "
                "the repo root, and a plan folder nested in a subfolder is not supported")
        ledger = self.read("LEDGER.md") or ""
        blocked = self.read("BLOCKED.md") or ""
        return parse_index(plan), parse_ledger(ledger), parse_blocked(blocked)


def sibling_lists(home: Path, plan_text: str | None, env: dict, state: Path | None = None,
                  reuse: bool = False) -> dict[str, dict | str]:
    """The frozen critical list of each other repository (`## Repositories`),
    by name, or, as text, why there is none. Each is the repository's own: its
    default branch's commit and the `Critical:` lines of its root `CLAUDE.md`
    there, with the plan's and the owner's. With `state`, a run's folder, the
    repository is fetched first and its anchor kept there (`reuse` reads the
    kept one)."""
    out: dict[str, dict | str] = {}
    for row in mr.parse_repos(plan_text or ""):
        name = row["name"]
        path = sibling_anchor(state, name) if state else None
        try:
            clone = mr.check_clone(home, row)
            record = cp.load_anchor(path) if path and reuse else None
            if record is None:
                if path:
                    r = git(clone, "fetch", "--quiet", "origin")
                    if r.returncode:
                        raise cp.CriticalError(f"`git fetch origin` failed in {clone}: {r.stderr.strip()[:200]}")
                record = cp.anchor(clone, plan_text, env)
            if not record.get("commit"):
                raise cp.CriticalError(f"{clone} has no default branch to read it from "
                                       "(`git remote set-head origin --auto` sets one)")
            out[name] = cp.rebuild(clone, record)
            if path:
                cp.save_anchor(path, record)
        except (mr.StageStop, mr.PlanFormatError, cp.CriticalError, OSError, subprocess.SubprocessError) as e:
            out[name] = f"the critical list of {name} could not be read: {e}"
    return out


def sibling_anchor(state: Path, name: str) -> Path:
    """Where a run keeps another repository's anchor, beside `critical.json`."""
    return state / f"critical-{name}.json"


def unit_class(stage: dict, files: dict, source: PlanSource, frozen: dict, siblings: dict) -> dict:
    """A stage's class (`critical_paths.classify`) from its gate and the paths
    its `## Artifacts` names, against the list of the repository it lives in:
    `frozen` is home's, `siblings` the others' (`sibling_lists`). A repository
    whose list could not be read makes its stages `unread`. A stage file that
    cannot be read declares no paths, so its gate alone decides (D-4); the
    diff check still guards its merge."""
    if stage.get("repo"):
        frozen = siblings.get(stage["repo"], f"{stage['repo']} names no row of {mr.REPOS_HEADING}")
        if isinstance(frozen, str):
            return {"class": "unread", "why": frozen}
    name = files.get(stage["id"], "")
    text = source.read(name) if name else None
    return cp.classify(stage["gate"], ac.declared_paths(text) if text else [], frozen)


def unclear_units(stages: list[dict], ledger: dict, source: PlanSource, frozen: dict,
                  siblings: dict, kind: str = "unclear") -> dict[str, str]:
    """Every stage not yet closed, and not already gated critical, of class
    `kind` (`unclear`, or `unread`): id -> why. The run's start notice lists
    these."""
    files = index_files(source.read("PLAN.md") or "")
    out = {}
    for s in stages:
        if ledger.get(s["id"], {}).get("status", "todo") in CLOSED or s["gate"] in cp.CRITICAL_GATES:
            continue
        c = unit_class(s, files, source, frozen, siblings)
        if c["class"] == kind:
            out[s["id"]] = c["why"]
    return out


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def heartbeat_age(state: dict) -> float | None:
    """Seconds since a status file's `updated`, or None when unreadable."""
    try:
        seen = datetime.strptime(state["updated"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return None
    return (datetime.now(timezone.utc) - seen).total_seconds()


def pid_alive(pid) -> bool:
    """Whether a process with this id is running. It may be another process
    that reused the id; the caller says so rather than acting on it."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    if os.name == "nt":
        # os.kill(pid, 0) terminates the process on Windows: ask the kernel instead.
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def recorded_sessions(state: dict | None) -> list[dict]:
    """The stage sessions a status file records as in flight: its
    `in_flight` list, and the single `current` one a status file written
    before stages ran side by side carries."""
    state = state or {}
    records = list(state.get("in_flight") or [])
    if isinstance(state.get("current"), dict):
        records.append(state["current"])
    return [r for r in records if isinstance(r, dict) and r.get("id")
            and not r.get("waiting") and not r.get("finished")]


def live_stage_sessions(state: dict | None) -> list[dict]:
    """The stage sessions an earlier driver recorded as in flight whose
    process is still running."""
    return [r for r in recorded_sessions(state) if pid_alive(r.get("pid"))]


# --- running one stage --------------------------------------------------------

def stop(proc: subprocess.Popen) -> None:
    """An interrupt, then terminate; Windows has no SIGINT for a child."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        for sig, wait in ((signal.SIGINT, INTERRUPT_SECONDS), (signal.SIGTERM, 10)):
            try:
                os.killpg(proc.pid, sig)
                proc.wait(wait)
                return
            except ProcessLookupError:
                return
            except subprocess.TimeoutExpired:
                continue
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            return
    proc.wait()


class BackgroundCommands:
    """The background commands a session left running, read from its stream.

    A command counts when the session's own Bash call asked for
    `run_in_background`, or when it ran past its time limit and Claude Code
    moved it to the background. It is over when its `task_notification`
    arrives. `left` holds the commands still running at the last `result`
    event: a newer CLI keeps a headless session open and gives it another turn
    once the command ends, so any later turn clears it.
    """

    def __init__(self):
        self.calls: dict[str, str] = {}    # every main-session Bash call -> its command
        self.tasks: dict[str, str] = {}    # task id -> the call that started it
        self.running: dict[str, str] = {}  # background call -> its command
        self.left: list[str] = []

    def read(self, event: dict) -> None:
        kind, subtype = event.get("type"), event.get("subtype")
        if kind == "result":
            self.left = list(self.running.values())
        elif kind == "system" and subtype == "task_started":
            self.tasks[event.get("task_id")] = event.get("tool_use_id")
        elif kind == "system" and subtype == "task_updated":
            call = self.tasks.get(event.get("task_id"))
            if (event.get("patch") or {}).get("is_backgrounded") and call in self.calls:
                self.running[call] = self.calls[call]
        elif kind == "system" and subtype == "task_notification":
            self.running.pop(event.get("tool_use_id") or self.tasks.get(event.get("task_id")), None)
        elif kind in ("assistant", "user") and not event.get("parent_tool_use_id"):
            message = event.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict):
                    self.block(block)
            if kind == "assistant":
                self.left = []

    def block(self, block: dict) -> None:
        if block.get("type") == "tool_use" and block.get("name") == "Bash":
            asked = block.get("input") or {}
            self.calls[block.get("id")] = str(asked.get("command") or "")
            if asked.get("run_in_background") is True:
                self.running[block.get("id")] = self.calls[block.get("id")]
        elif block.get("type") == "tool_result" and block.get("is_error"):
            self.running.pop(block.get("tool_use_id"), None)  # refused: it never started


def pending_text(commands: list[str]) -> str:
    """The commands a session left running, on one line, for a halt message."""
    flat = [" ".join(c.split()) for c in commands]
    return ", ".join(f"`{c[:PENDING_CHARS]}{'…' if len(c) > PENDING_CHARS else ''}`" for c in flat)


def empty_result() -> dict:
    """What a stage session's watch returns before it has read anything."""
    return {"killed": None, "mismatch": [], "session_id": None, "result": None,
            "is_error": None, "usage": None, "window_first": {}, "window_last": {},
            "limit": None, "exit_code": None, "pending": []}


def spawn_stage(cmd: list[str], cwd: Path, env: dict | None = None) -> subprocess.Popen:
    """Start one stage session in its own process group. `cwd` is the clone,
    on the plan branch, where the session makes its own stage worktree, or that
    worktree when the stage is resumed (`Driver.tree_for`). `env` is the
    session's whole environment (None: this process's)."""
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", **kwargs)


def run_stage(cmd: list[str], cwd: Path, log: Path, stage: dict, conf: dict,
              beat, started=None, on_window=None) -> dict:
    """Start one stage session and watch it to its end (`watch_stage`).
    `started(proc)` is called once the session's process exists."""
    log.parent.mkdir(parents=True, exist_ok=True)
    proc = spawn_stage(cmd, cwd)
    if started:
        started(proc)
    return watch_stage(proc, log, stage, conf, beat, on_window)


def watch_stage(proc: subprocess.Popen, log: Path, stage: dict, conf: dict,
                beat, on_window=None) -> dict:
    """Watch one stage session to its end; never reads past what it needs.

    Every stream-json line goes to `log`. The opening `system/init` line is
    checked against what was asked and the session is stopped before any
    work on a mismatch. No line for the idle threshold stops it too.
    `on_window(windows)` is called with each reading, by window, as it arrives.
    """
    log.parent.mkdir(parents=True, exist_ok=True)
    lines: queue.Queue = queue.Queue()

    def pump():
        try:
            for line in proc.stdout:
                lines.put(line)
        except (OSError, ValueError):  # closed under it after a stop
            pass
        lines.put(None)

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    result = empty_result()
    background = BackgroundCommands()
    last = time.monotonic()
    with log.open("w", encoding="utf-8") as out:
        while True:
            try:
                line = lines.get(timeout=min(HEARTBEAT_SECONDS, conf["idle_seconds"]))
            except queue.Empty:
                beat()
                if time.monotonic() - last >= conf["idle_seconds"]:
                    result["killed"] = "idle"
                    stop(proc)
                    break
                continue
            if line is None:
                break
            last = time.monotonic()
            out.write(line)
            out.flush()
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            background.read(event)
            windows = windows_in(event)
            if windows:
                for w, reading in windows.items():
                    result["window_first"].setdefault(w, reading)
                    result["window_last"][w] = reading
                if on_window:
                    on_window(windows)
            hit = limit_hit(event)
            if hit:
                seen = result["limit"] or {}
                result["limit"] = {k: seen.get(k) if seen.get(k) is not None else hit[k] for k in hit}
            if event.get("type") == "system" and event.get("subtype") == "init":
                result["session_id"] = event.get("session_id")
                result["init"] = {k: event.get(k) for k in
                                  ("model", "permissionMode", "effort", "claude_code_version")}
                result["mismatch"] = check_init(event, stage, conf)
                if result["mismatch"]:
                    result["killed"] = "mismatch"
                    stop(proc)
                    break
            elif event.get("type") == "result":
                result["result"] = shortened(event.get("result") or "")
                result["is_error"] = event.get("is_error")
                result["usage"] = event.get("usage")
    try:
        proc.wait(30)
    except subprocess.TimeoutExpired:
        stop(proc)
    reader.join(5)
    proc.stdout.close()
    result["exit_code"] = proc.returncode
    result["pending"] = background.left
    return result


# --- the driver ---------------------------------------------------------------

class Driver:
    def __init__(self, repo: Path, env: dict, launcher_argv: list[str] | None = None,
                 grace_seconds: float = GRACE_SECONDS, usage: dict | None = None,
                 ignore_gate: bool = False):
        self.repo = repo
        self.env = env
        self.login = "none"
        self.launcher_argv = launcher_argv
        self.grace = grace_seconds
        self.branch = current_branch(repo)
        self.slug = self.branch.removeprefix("plan-")
        self.run_cmd = subprocess.run   # multi_repo's `gh` lookups; replaced in tests
        self.dir = state_dir(repo, self.branch)
        self.status_path = self.dir / "status.json"
        self.events_path = self.dir / EVENTS_FILE
        self.state: dict = {}
        # Readings by window ({"percent", "resets_at"}): `readings` drives the
        # start checks and holds the seed until a stage reports that window;
        # `stream` holds only what stage sessions reported.
        self.seeds = dict(usage or {})
        self.readings: dict = dict(self.seeds)
        self.stream: dict = {}
        self.pending_seeds = set(self.seeds)
        # Each finished stage's increase, by window: (model, points).
        self.samples: dict[str, list[tuple[str, float]]] = {w: [] for w in WINDOWS}
        # Each stage's share of the readings' changes, by window (`share_out`),
        # and the stages whose sessions are still streaming: each new reading's
        # change is split between those.
        self.shares: dict[str, dict[str, float]] = {}
        self.metering: list[str] = []
        # `run --ignore-usage-gate`: start what the gate would hold, and name it.
        self.ignore_gate = ignore_gate
        self.gate_held = False            # the last gate or ramp check would hold its stage
        self.past_gate: list[str] = []    # stages started although the gate held them
        self.warning: str | None = None   # the weekly warning, once found
        self.warned = False               # written to the events file
        self.seed_note: str | None = None
        self.clock = time.time    # replaced in tests, with `sleep`
        self.sleep = time.sleep
        self.stagger = START_STAGGER_SECONDS
        self.free_memory = free_memory_mb  # replaced in tests
        # Stages in flight: id -> {"stage", "record", "proc", "heads", "before", "start"}.
        # Their sessions are watched in threads that only read the stream;
        # every git command and every decision stays on the main loop.
        self.running: dict[str, dict] = {}
        self.finished: queue.Queue = queue.Queue()   # (stage id, watch result)
        self.stops: list[dict] = []     # why a person is needed, in the order found
        # `run: to-end` (D-6): stages that ended short of `done` are set aside
        # here instead of stopping the run; `view` is the plan as last read.
        self.to_end = False
        self.blockers: list[dict] = []
        self.source: PlanSource | None = None
        self.view: tuple[list[dict], dict, dict] | None = None
        self.retry: dict[str, float] = {}  # stage id -> when its limit reset is waited out
        self.resumable: set[str] = set()  # home stages whose earlier work a start may resume (`tree_for`)
        self.cutoffs: dict[str, dict] = {}  # stage id -> the cut-off session to continue (`cut_off`)
        self.ended: set[str] = set()    # stages that ended short of `done` this run
        # `run: to-end` (D-4): the frozen critical list, the units the start
        # notice named unclear, the units parked, the PRs the driver merged.
        self.frozen: dict | None = None
        self.siblings: dict[str, dict | str] = {}  # the other repositories' lists (`sibling_lists`)
        self.start_unclear: dict[str, str] = {}
        self.parked: dict[str, dict] = {}
        self.merged: set[str] = set()
        self.landed: set[str] = set()  # landed under an earlier driver, not yet `done` in the ledger
        self.reviewed = False           # the run's last review is published (before closeout)
        self.conf: dict = {}
        self.approval: dict | None = None  # the approved extra commands, as read at the start (#473)
        self.checks_wait = CHECKS_WAIT_SECONDS
        self.checks_poll = CHECKS_POLL_SECONDS
        self.checks_settle = CHECKS_SETTLE_SECONDS
        self.last_start: float | None = None
        # The watchdog: the main loop's heartbeat and what it is doing.
        # `emit` and `exit` are replaced in tests.
        self.lock = threading.RLock()
        self.beat_at = time.monotonic()
        self.doing = "starting"
        self.hung: str | None = None    # the driver-hung STATUS line, once reported
        self.done = threading.Event()
        self.stale = STALE_SECONDS
        self.watch_every = WATCH_SECONDS
        self.emit = lambda line: print(line, flush=True)
        self.exit = os._exit

    # status file
    def save(self) -> None:
        """Write the status file; every write is also the main loop's heartbeat."""
        with self.lock:
            if self.hung:
                raise Hung()
            self.beat_at = time.monotonic()
            self.state["updated"] = now()
            write_json(self.status_path, self.state)

    def step(self, doing: str) -> None:
        """Name what the main loop does next, for the watchdog's report."""
        self.doing = doing
        self.save()

    def running_text(self) -> str:
        parts = [f"{sid}'s session (process {e['proc'].pid})" for sid, e in self.running.items()]
        return "running " + " and ".join(parts) if parts else "running no stage session"

    def watch(self) -> None:
        """The watchdog thread: when the main loop has not beaten for
        `stale` seconds, report the driver hung, stop every stage session in
        flight, record it and exit the process, which wakes the orchestrator."""
        while not self.done.wait(self.watch_every):
            with self.lock:
                if self.done.is_set():
                    return
                quiet = time.monotonic() - self.beat_at
                if quiet < self.stale:
                    continue
                message = (f"the driver made no progress for {quiet / 60:.0f} min "
                           f"(the limit is {self.stale / 60:g}) while {self.doing}")
                stopped = []
                for sid, entry in list(self.running.items()):
                    proc = entry["proc"]
                    if proc.poll() is None:
                        stop(proc)
                        stopped.append(f"{sid}'s session (process {proc.pid})")
                if stopped:
                    message += "; stopped " + ", ".join(stopped)
                message += ("; nothing was written to the ledger. `driver status` and each stage's log "
                            "show where it stood")
                line = f"STATUS: driver-hung · {message}"
                self.hung = line
                # `in_flight` stays: a session that would not stop is found by the next run.
                self.state.update({"state": "exited", "status": "driver-hung", "message": message,
                                   "line": line, "updated": now()})
                write_json(self.status_path, self.state)
                self.emit(line)
                self.exit(0)
                return

    def finish(self, status: str, message: str, **extra) -> str:
        self.relay_warning()
        usage = self.state.get("usage") or {}
        if self.state.get("stages") and not usage.get("seen"):
            message += " · usage gate skipped: no stage session reported a 5-hour reading"
        if self.warning:
            message += f" · {self.warning}"
        if self.seed_note:
            message += f" · {self.seed_note}"
        if self.ignore_gate:
            past = ", ".join(dict.fromkeys(self.past_gate))
            message += (f" · --ignore-usage-gate: started {past} past the usage gate's hold" if past
                        else " · --ignore-usage-gate: the usage gate held nothing")
        if self.to_end:  # where the plan stands, whatever ended the run
            if self.source is not None:
                try:
                    self.view = self.source.load()
                except PlanError:  # a timeout or an unreadable plan: the last copy read stands
                    pass
            if self.view is not None:
                extra["final"] = final_state(*self.view, self.blockers)
                if status != "run-blocked" and extra["final"]["blocked"]:
                    message += f" · {final_text(extra['final'])}"
                # One Merge? per repository on a complete run, none on a stopped one (D-7).
                # Stopped on request, closeout never ran, so there is no final PR to ask about.
                extra["final"]["asks"] = [] if status == STOP_REQUESTED else rr.final_asks(
                    extra["final"], self.source.read("PLAN.md") or "", rr.load_jsonl(self.dir / QUEUE_FILE))
                if not self.reviewed:
                    self.review(f"stopped:{status}", extra["final"])
        line = f"STATUS: {status} · {message}"
        with self.lock:
            left = [e["record"] for e in self.running.values() if e["proc"].poll() is None]
        self.state.update({"state": "exited", "status": status, "message": message,
                           "line": line, "in_flight": left, "waiting": None, **extra})
        self.save()
        return line

    def halt(self, status: str, message: str, stage: str | None = None, **extra) -> None:
        """Record why a person is needed: nothing more starts, and the run
        ends once the stages in flight have ended."""
        self.stops.append({"status": status, "message": message, "stage": stage, **extra})
        self.state["stops"] = self.stops
        self.save()

    def block(self, status: str, message: str, stage: str | None = None, **extra) -> None:
        """Under `run: to-end` (D-6): set a stage that ended short of `done`
        aside as a blocker. The run carries on; every stage depending on it
        is left unstarted, and the final state lists it."""
        self.blockers.append({"status": status, "message": message, "stage": stage, **extra})
        self.state["blockers"] = self.blockers
        self.event(f"{stage} set aside ({status}); the run carries on with the stages that do not depend on it")
        self.save()

    def stop_stage(self, status: str, message: str, stage: str) -> None:
        """A stage ended short of `done`: a blocker under `run: to-end`, else a stop."""
        (self.block if self.to_end else self.halt)(status, message, stage=stage)

    def class_in_flight(self, source: PlanSource, named: list[str]) -> None:
        """`--resume` under `run: to-end` (D-6): an earlier driver died mid-run.
        Every unfinished stage with a stage branch holding commits -- an open
        PR has one too -- was in flight then, and is set aside as a blocker
        rather than run over, unless that branch tip already landed. Stages named by `--resume` are the operator's
        pick and run as asked."""
        self.step("looking for stages an earlier run left in flight")
        source.refresh()
        plan_text, ledger_text = source.read("PLAN.md"), source.read("LEDGER.md")
        stages, ledger, _ = source.load()
        ref = f"origin/{self.branch}" if source.remote() else self.branch
        tip = git(self.repo, "rev-parse", "--verify", "--quiet", ref).stdout.strip()
        for s in stages:
            sid = s["id"]
            if sid in named or ledger.get(sid, {}).get("status", "todo") in CLOSED:
                continue
            try:
                where = stage_clone(self.repo, self.branch, sid, plan_text, ledger_text)
            except (mr.StageStop, mr.PlanFormatError):
                continue  # where it lives cannot be told; its own session will say
            found = {r.removeprefix("refs/heads/"): sha
                     for r, sha in stage_heads(where, self.branch, sid).items() if sha != tip}
            heads = sorted(b for b, sha in found.items() if not self.merged_at(where, plan_text, b, sha))
            if found and not heads:  # a driver merged it and died before a preflight recorded `done`
                self.landed.add(sid)
                self.event(f"{sid} is already merged into {self.branch}; not set aside")
            if heads:
                self.ended.add(sid)
                self.block("in-flight", f"{sid} was in flight when an earlier run stopped: "
                           f"{', '.join(heads)} holds work no run saw end; finish or discard it "
                           "(its branch and any open PR), then resume the run", stage=sid)

    def merged_at(self, where: Path, plan_text: str | None, branch: str, sha: str) -> bool:
        """Whether a merged PR into the plan branch has exactly `sha` as the
        head of `branch`. False whenever that cannot be read."""
        args = []
        if where != self.repo:
            row = next((r for r in mr.parse_repos(plan_text or "") if r["name"] == where.name), None)
            if row is None:
                return False
            args = ["--repo", mr.gh_repo(row)]
        r = self.gh("pr", "list", *args, "--head", branch, "--base", self.branch, "--state", "merged",
                    "--json", "headRefOid", "--limit", "20")
        try:
            prs = json.loads(r.stdout or "[]") if r.returncode == 0 else []
        except ValueError:
            return False
        return any(pr.get("headRefOid") == sha for pr in prs)

    def snapshots(self, source: PlanSource) -> tuple[dict[str, str], dict[str, str]]:
        """The stage files of unfinished stages that hold an issue snapshot
        (id -> text), and every stage's file name (id -> name)."""
        files = index_files(source.read("PLAN.md") or "")
        stages, ledger, _ = source.load()
        texts = {}
        for sid in (s["id"] for s in stages):
            if sid in self.ended or ledger.get(sid, {}).get("status", "todo") in CLOSED:
                continue
            text = source.read(files[sid]) if files.get(sid) else None
            if text and SNAPSHOT_MARK in text:
                texts[sid] = text
        return texts, files

    def check_snapshots(self, source: PlanSource) -> str | None:
        """An issue-batch plan's snapshots against its issues, before anything
        starts (`issue_batch.compare`, the comparison of `check --park`). A
        stage whose issue's AI prompt changed is parked under `run: to-end`.
        Returns why the run must stop instead: an issue that cannot be read,
        or a changed one in a plan without the flag."""
        self.step("reading the plan's issue snapshots")
        if not self.snapshots(source)[0]:  # the copy as last fetched tells a batch plan from any other
            return None
        source.refresh()
        texts, files = self.snapshots(source)
        import issue_batch as ib  # only a batch plan needs the ticket adapter it loads

        def fetch(repo: str, number: int) -> dict:
            self.step(f"reading issue {repo}#{number} for its snapshot check")
            return ib.adapter_fetch(repo, number)

        try:
            results = ib.compare(texts, fetch)
        except (ib.BatchError, OSError, subprocess.SubprocessError) as e:
            return ("the plan's issues could not be checked against their snapshots, so no stage was "
                    f"started: {e}")
        self.event(f"issue snapshots checked: {len(results)} stage{'s' if len(results) != 1 else ''}, "
                   f"{sum(r['parked'] for r in results)} changed")
        changed = [r for r in results if r["parked"]]
        if not changed:
            return None
        if not self.to_end:
            return ("no stage was started: " + "; ".join(
                f"{r['id']}'s issue {r['issue']} changed after its snapshot was taken" for r in changed)
                + ". Approve the new prompt by building the stage again from the issue, or drop the stage")
        try:
            text = source.read("PARKED.md")
            new = None if text is None else ib.with_entries(text, changed)
        except ib.parked.ParkedError as e:
            self.event(f"PARKED.md not updated: {e}")
        else:
            if new is None:
                self.event("PARKED.md not updated: the plan has none")
            elif new != text:
                result = (rr.publish(self.repo, self.branch, new, f"{PLAN_DIR}/PARKED.md",
                                     "chore(plan): park the stages whose issue changed")
                          if source.remote() else "not pushed: the plan branch has no remote copy")
                if result.startswith("not "):
                    self.event(f"PARKED.md {result}")
        for r in changed:
            repo, number = r["issue"].split("#")
            self.park(r["id"], f"the AI prompt of {r['issue']} changed after its snapshot was taken, so the "
                      "stage was not started from the old text. Approve the new prompt by building the "
                      "stage again from the issue, or drop the stage", issue=r["issue"],
                      where=f"https://github.com/{repo}/issues/{number}, against the snapshot in "
                            f"`{PLAN_DIR}/{files[r['id']]}`")
        return None

    def stop_asked(self) -> bool:
        return (self.dir / STOP_FILE).exists()

    def heed_stop(self) -> bool:
        """Whether `stop` was asked for; the first time, record it as a stop,
        so nothing more starts and the stages in flight run to their end."""
        if not self.stop_asked():
            return False
        if not any(s["status"] == STOP_REQUESTED for s in self.stops):
            self.halt(STOP_REQUESTED, "asked to stop, so nothing more was started")
        return True

    def ran_text(self) -> str:
        ran = list(dict.fromkeys(s["id"] for s in self.state["stages"]))
        return f"ran {', '.join(ran)}; " if ran else ""

    def finish_stops(self) -> str:
        """End on the stops found, the first one's status leading the line."""
        for sid, until in list(self.retry.items()):  # a wait the stopping run will not make
            self.halt("stage-limited", f"{sid} hit the usage limit, which resets "
                      f"{clock_text(until - RESET_MARGIN_SECONDS)}; the run stopped "
                      f"instead of waiting, so after the reset run {resume_hint(sid)}"
                      + self.left_behind(sid, self.cutoffs.pop(sid, {}).get("session")), stage=sid)
        self.retry.clear()
        first, rest = self.stops[0], self.stops[1:]
        ran = self.ran_text() if first["status"] == STOP_REQUESTED else ""
        message = ran + first["message"] + "".join(f" · also {s['status']}: {s['message']}" for s in rest)
        extra = {k: v for k, v in first.items() if k not in ("status", "message")}
        return self.finish(first["status"], message, **extra)

    def event(self, line: str) -> None:
        """Append one progress line to the events file. Best effort."""
        try:
            with self.events_path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(line + "\n")
                fh.flush()
        except OSError:
            pass

    def remember(self, record: dict) -> None:
        """Append an ended stage's record to the history file. Best effort.

        The status file's stage list starts empty on every run, so a session
        that died before a restart would otherwise leave no trace of its id.
        """
        line = json.dumps({k: record.get(k) for k in HISTORY_KEYS}, ensure_ascii=False, default=str)
        try:
            with (self.dir / HISTORY_FILE).open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    # preflight
    def preflight(self, conf: dict) -> tuple[str, str] | None:
        problem, launcher, env, login = check_launcher(conf, self.env, self.launcher_argv)
        if launcher:
            self.cmd_prefix = launcher
        if problem:
            return problem
        # The stage sessions run in the env that logged them in: the session's
        # own, or with the user-scope token added. Neither is ever printed.
        self.env = env
        self.login = login
        return None

    def running_elsewhere(self) -> bool:
        old = read_json(self.status_path)
        if not old or old.get("state") != "running":
            return False
        age = heartbeat_age(old)
        return age is not None and age < STALE_SECONDS

    # the usage limit
    def now_readings(self) -> dict:
        """The readings as they stand now, by window: a window whose reset has
        passed reads 0%."""
        with self.lock:
            readings = dict(self.readings)
        at = self.clock()
        return {w: current(readings[w], at) for w in WINDOWS if readings.get(w) is not None}

    def saw_window(self, windows: dict) -> None:
        """A stage session's stream reported readings: the latest from any
        session is the account's share now, and it replaces a seed. Called
        from the watching threads, so it only records."""
        with self.lock:
            for w, reading in windows.items():
                seed = self.seeds.get(w)
                if w in self.pending_seeds:
                    self.pending_seeds.discard(w)
                    if (seed.get("resets_at") is not None and reading.get("resets_at") is not None
                            and abs(seed["resets_at"] - reading["resets_at"]) > 60):
                        self.seed_note = (
                            f"the {LABELS[w]} reading given to the run (resets {clock_text(seed['resets_at'])}) "
                            f"differs from the stage sessions' own (resets {clock_text(reading['resets_at'])}): "
                            "it came from another login or window, and the stages' reading replaced it")
                share_out(self.shares, self.metering, w, self.readings.get(w), reading)
                self.readings[w] = reading
                self.stream[w] = reading
            self.write_usage()
            text = ul.weekly_warning(windows.get("weekly"))
            if text and self.warning is None:
                self.warning = text

    def write_usage(self) -> None:
        """Share the stage sessions' own readings with every stage's in-stage
        check (PSR_USAGE_FILE). Never a seed: it may come from another login.
        Called under the lock; a failed write never stops the run."""
        try:
            ul.write_usage(self.dir / USAGE_FILE, dict(self.stream))
        except OSError:
            pass

    def relay_warning(self) -> None:
        """Write the weekly warning to the events file, once per run."""
        if self.warning and not self.warned:
            self.warned = True
            self.event(f"warning: {self.warning}")
            self.note_usage()

    def applicable(self, window: str, model: str) -> float | None:
        """The increase counted for a stage: its model's average, else every model's."""
        avg = ul.average(self.samples[window], model)
        return avg if avg is not None else ul.average(self.samples[window])

    def note_usage(self, **fields) -> None:
        usage = self.state.setdefault("usage", {})
        usage.update(fields)
        with self.lock:
            usage["readings"] = dict(self.readings)
        usage["increases"] = {w: {m: round(ul.average(self.samples[w], m), 1)
                                  for m in dict.fromkeys(name for name, _ in self.samples[w])}
                              for w in WINDOWS}
        usage["warning"], usage["seed_note"] = self.warning, self.seed_note

    def pause(self, until: float, heed_stop: bool = False) -> None:
        """Sleep to `until` on the driver's clock, keeping the heartbeat;
        with `heed_stop`, only until `stop` is asked for."""
        while (left := until - self.clock()) > 0 and not (heed_stop and self.stop_asked()):
            self.sleep(min(HEARTBEAT_SECONDS, left))
            self.save()

    def wait_until(self, until: float, stage_ids: list[str], why: str) -> None:
        """Sleep to `until`, or until `stop` is asked for, keeping the
        heartbeat so no second driver starts. Only ever called with nothing
        in flight; the caller goes round the loop, which reads the request."""
        wait = {"id": stage_ids[0], "ids": stage_ids, "why": why, "from": now(),
                "until": clock_text(until)}
        self.state.setdefault("waits", []).append(wait)
        self.state["waiting"] = {"ids": stage_ids, "why": why, "until": wait["until"]}
        self.step(f"waiting until {wait['until']} for the usage limit to reset before "
                  f"{', '.join(stage_ids)}")
        self.event(f"{', '.join(stage_ids)} waiting for the usage reset at "
                   f"{clock_text(until - RESET_MARGIN_SECONDS)}")
        self.pause(until, heed_stop=True)
        wait["ended"] = now()
        self.state["waiting"] = None
        # Only the windows that have reset lose their reading; the others still count.
        with self.lock:
            for store in (self.readings, self.stream):
                for w in [w for w, r in store.items()
                          if r.get("resets_at") is not None and r["resets_at"] <= self.clock()]:
                    del store[w]
        self.note_usage()
        self.save()

    def gate(self, stage: dict, conf: dict) -> tuple[str | None, bool]:
        """With nothing in flight: hold `stage` until the reset when either
        window says so. Returns (a STATUS line when the hold cannot be waited
        out, whether it waited); (None, False) means it may start now."""
        readings = self.now_readings()
        model = model_key(stage)
        holding, no_reset = [], []
        for w in WINDOWS:
            reading = readings.get(w)
            if ul.holds_alone(w, percent_of(reading), ul.average(self.samples[w], model),
                              ul.average(self.samples[w])):
                (holding if reading["resets_at"] is not None else no_reset).append(w)
        line = gate_line(stage["id"], readings, {w: self.applicable(w, model) for w in WINDOWS}, holding)
        if no_reset:
            # A window with no reset time has nothing to wait for: it does not hold.
            line += (f" ({', '.join(LABELS[w] for w in no_reset)}: the window has just reset or gave no "
                     "reset time, so there is no later reset to wait for)")
        self.gate_held = bool(holding)
        if holding and self.ignore_gate:
            line += "; --ignore-usage-gate starts it anyway"
        self.note_usage(gate=line)
        self.save()
        if not holding or self.ignore_gate:
            return None, False
        until = max(readings[w]["resets_at"] for w in holding) + RESET_MARGIN_SECONDS
        if until - self.clock() > conf["max_wait_seconds"]:
            return self.finish("usage-held", f"{line}, more than CLAUDE_STAGE_MAX_WAIT_HOURS away; "
                               "run /plan-run-local again then", stage=stage["id"]), False
        self.wait_until(until, [stage["id"]], "gate")
        return None, True

    def ramp(self, stage: dict) -> bool:
        """Beside stages in flight: may `stage` start now, for both windows?
        Records the line."""
        readings = self.now_readings()
        model = model_key(stage)
        entries = list(self.running.values())
        increases = {w: [self.applicable(w, model_key(e["stage"])) for e in entries]
                     + [self.applicable(w, model)] for w in WINDOWS}
        allowed = all(ul.allows_beside(w, percent_of(readings.get(w)), ul.average(self.samples[w], model),
                                       increases[w], len(entries)) for w in WINDOWS)
        line = ramp_line(stage["id"], readings, increases, list(self.running), allowed)
        self.gate_held = not allowed
        if not allowed and self.ignore_gate:
            line += "; --ignore-usage-gate starts it anyway"
        self.note_usage(gate=line)
        self.save()
        return allowed or self.ignore_gate

    def room(self, stage: dict, conf: dict) -> bool:
        """May `stage` start now, for the machine's memory and the cap?
        Records the line. A running stage is never stopped to make room."""
        running = list(self.running)
        free = self.free_memory()
        cap = conf["max_parallel"]
        allowed = room_allows(free, len(running), cap)
        self.state["resources"] = {
            "free_mb": None if free is None else round(free), "max_parallel": cap,
            "held": not allowed, "line": room_line(stage["id"], free, running, cap,
                                                   conf["max_parallel_from"], allowed)}
        self.save()
        return allowed

    def measure(self, record: dict, start: dict | None, ran: dict) -> None:
        """Record each window's increase for a finished stage: its share of
        the readings' changes while it streamed (`share_out`), so what stages
        beside it spent is not charged to it. The readings themselves are kept
        current by `saw_window` as lines arrive; the increase joins the
        averages once the outcome is known (`add_samples`)."""
        first, last = ran.get("window_first") or {}, ran.get("window_last") or {}
        if "five_hour" in last:
            self.state.setdefault("usage", {})["seen"] = True
        with self.lock:
            shares = self.shares.pop(record["id"], {})
        record["usage_window"] = {}
        for w in WINDOWS:
            share = shares.get(w)
            record["usage_window"][w] = {"start": (start or {}).get(w), "first": first.get(w),
                                         "last": last.get(w),
                                         "jump": None if share is None else round(share, 1)}
        self.note_usage()

    def add_samples(self, record: dict) -> None:
        """Count a classified stage's increases in the averages. A stage cut
        short by a limit is left out: its increase would pull the average down."""
        if record.get("outcome") in ("stage-limited", "launch-mismatch"):
            return
        for w, seen in (record.get("usage_window") or {}).items():
            if seen.get("jump") is not None:
                self.samples[w].append((record["model"], seen["jump"]))
        self.note_usage()

    def run(self, resume: str | list[str] | None = None) -> str:
        """Run until a person is needed; the one STATUS line. A hang ends in
        the watchdog's own line and exit instead (`driver-hung`)."""
        try:
            return self.loop(resume)
        except GitTimeout as e:
            message = f"{e} while {self.doing}; check the network and the remote, then run /plan-run-local again"
            if self.state.get("state") != "running":  # before this run owned the status file
                return f"STATUS: git-timeout · {message}"
            first = next(iter(self.running), None)
            try:
                unread = self.drain_unread()
            except Hung:
                return self.hung or "STATUS: driver-hung"
            if unread:
                message += (f"; {', '.join(unread)} ran on to {'their' if len(unread) > 1 else 'its'} end "
                            "unread, so `driver status` and the logs show where each stood")
            return self.finish("git-timeout", message, stage=first)
        except Hung:
            return self.hung or "STATUS: driver-hung"
        finally:
            self.done.set()

    def drain_unread(self) -> list[str]:
        """Git is not answering: let the sessions in flight end, recording
        them unread (classifying them needs git)."""
        unread = []
        while self.running:
            self.step(self.running_text() + " to their end; git is not answering")
            sid, ran = self.wait_any()
            with self.lock:
                entry = self.running.pop(sid)
                record = entry["record"]
                record.update({k: ran.get(k) for k in ("session_id", "exit_code", "killed", "result")})
                record.update({"finished": now(), "outcome": "unread"})
                self.state["in_flight"].remove(record)
                self.state["stages"].append(record)
            self.remember(record)
            self.event(f"{sid} finished: unread")
            unread.append(sid)
        self.save()
        return unread

    def wait_any(self) -> tuple[str, dict]:
        """Block until a stage in flight ends, beating the heartbeat."""
        self.step(self.running_text())
        while True:
            try:
                return self.finished.get(timeout=HEARTBEAT_SECONDS)
            except queue.Empty:
                self.save()

    def loop(self, resume: str | list[str] | None) -> str:
        refused = refuse_branch(self.repo, self.branch)
        if refused:
            return f"STATUS: {refused[0]} · {refused[1]}"
        if self.running_elsewhere():
            return f"STATUS: already-running · a driver for {self.branch} updated {self.status_path} within {STALE_SECONDS // 60} min"
        alive = live_stage_sessions(read_json(self.status_path))
        if alive:
            # The status file is left as it is, so the next run finds the sessions too.
            named = "; ".join(f"{a['id']}'s session from an earlier driver (process {a['pid']}), log "
                              f"{a.get('log')}," for a in alive)
            many = len(alive) > 1
            return (f"STATUS: stage-session-alive · {named} {'are' if many else 'is'} still running, so "
                    f"no second session was started. Let {'them' if many else 'it'} end or stop "
                    f"{'them' if many else 'it'} yourself, then run /plan-run-local again. If a log has "
                    "stopped growing, its process id may have been reused by another program")
        # Before the status file reads `running`: `stop` records nothing until it does.
        (self.dir / STOP_FILE).unlink(missing_ok=True)
        self.state = {"state": "running", "plan_branch": self.branch, "started": now(),
                      "status_file": str(self.status_path), "stages": [], "in_flight": [],
                      "waiting": None}
        self.save()
        threading.Thread(target=self.watch, name="watchdog", daemon=True).start()
        try:
            conf = settings(self.env)
        except PlanError as e:
            return self.finish("bad-setting", str(e))
        self.state["settings"] = {k: v for k, v in conf.items()
                                  if k not in ("idle_seconds", "max_wait_seconds")}
        self.state["settings"]["idle_minutes"] = conf["idle_seconds"] / 60
        self.state["settings"]["max_wait_hours"] = conf["max_wait_seconds"] / 3600
        self.state["settings"]["start_at_once"] = START_AT_ONCE
        self.state["settings"]["stage_session_mb"] = STAGE_SESSION_MB
        self.state["settings"]["memory_margin"] = MEMORY_MARGIN
        self.state["usage"] = {"seeded": dict(self.seeds), "seen": False}
        self.warning = ul.weekly_warning(current(self.seeds.get("weekly"), self.clock()))
        self.note_usage()
        self.step("checking the launcher's version and login")
        stopped = self.preflight(conf)
        if stopped:
            return self.finish(*stopped)
        source = PlanSource(self.repo, self.branch)
        # The table changes only in an attended bootstrap (D-2), so the copy as
        # last fetched is enough; the loop fetches before every start.
        self.step("checking the plan's other repositories")
        problems = check_repos(self.repo, source.read("PLAN.md"), self.slug)
        if problems:
            many = len(problems) > 1
            return self.finish("repo-check", f"{len(problems)} problem{'s' if many else ''} with the plan's "
                                             "other repositories, so no stage was started: " + "; ".join(problems))
        first = [sid for item in ([resume] if isinstance(resume, str) else resume or [])
                 for sid in item.replace(",", " ").split()]
        try:  # the one reader of the `run` flag (D-3); a bad value stops before any stage
            self.to_end = run_to_end(source.read("PLAN.md") or "")
        except PlanError as e:
            return self.finish("bad-plan-flag", str(e))
        self.source = source
        self.state["run_to_end"] = self.to_end
        if self.to_end:
            conf = to_end_conf(conf)  # the allow-list launch (D-5)
            self.step("checking the approved extra commands")
            try:
                entries, self.approval = rt.check(source.read(rt.FILE), self.dir / rt.RECORD)
            except rt.ToolsError as e:
                return self.finish("tools-unapproved", f"{e}; no stage was started. {APPROVE_HINT}")
            if entries:
                conf["tools"] = rt.rules(entries)
                self.state["tools"] = self.approval
                self.event(f"extra commands approved {self.approval['approved']}: "
                           + ", ".join(e["command"] for e in entries))
            conf = {**conf, "slug": self.slug}
            self.conf = conf
            self.state["settings"]["mode"] = conf["mode"]
            self.step("freezing the critical list")
            stopped = self.freeze(source, bool(first))
            if stopped:
                return self.finish("critical-list", stopped)
            self.state["notice"] = AWAKE_NOTICE
            self.event(AWAKE_NOTICE)
            self.save()
            if resume is not None:  # an earlier driver died: what it left in flight is a blocker (D-6)
                self.class_in_flight(source, first)
        try:
            stopped = self.check_snapshots(source)
        except GitTimeout:
            raise
        except PlanError as e:
            return self.finish("no-plan", str(e))
        if stopped:
            return self.finish("issue-check", stopped)
        first = [sid for sid in first if sid not in self.parked]  # a changed issue holds a named stage too
        self.resumable.update(first)
        limit_runs: dict[str, int] = {}
        while True:
            self.relay_warning()
            while True:  # classify every stage that has ended, without blocking
                try:
                    sid, ran = self.finished.get_nowait()
                except queue.Empty:
                    break
                self.conclude(sid, ran, source, conf, limit_runs)
            self.heed_stop()
            if self.stops:
                if self.running:
                    self.finished.put(self.wait_any())
                    continue
                return self.finish_stops()
            # A limit hit is waited out once nothing is in flight; nothing new starts meanwhile.
            pending = {sid: t for sid, t in self.retry.items() if t > self.clock()}
            if pending:
                if self.running:
                    self.finished.put(self.wait_any())
                    continue
                self.wait_until(max(pending.values()), sorted(pending), "limit")
                continue
            self.step(f"fetching origin/{self.branch} and reading the plan")
            if current_branch(self.repo) != self.branch:
                self.halt("branch-changed", f"the clone left {self.branch}; nothing more was started")
                continue
            source.refresh()
            try:
                stages, ledger, blocked = source.load()
            except PlanError as e:
                self.halt("no-plan", str(e))
                continue
            for sid in self.merged | self.landed:  # merged by a driver: the next preflight records `done`
                if ledger.get(sid, {}).get("status") not in CLOSED:
                    ledger[sid] = {"status": "done", "result": "stage PR merged by the driver"}
            by_id = {s["id"]: s for s in stages}
            named: list[dict] = []
            for sid in [*self.retry, *first]:  # limit retries, then `--resume`, before the runnable set
                stage = by_id.get(sid)
                if stage is None:
                    self.halt("bad-index", f"--resume {sid}: no such stage in the index")
                elif stage["gate"] not in FIRED_GATES:
                    self.halt("gated", f"{sid} has gate {stage['gate']!r}; run /stage-run {stage_arg(sid)} yourself",
                              gated=[{"id": sid, "gate": stage["gate"]}])
                elif stage not in named:
                    named.append(stage)
            if self.stops:
                first = []
                continue
            pick = select(stages, ledger, blocked)
            self.view = (stages, ledger, blocked)
            self.state["gated"] = pick["gated"]
            skip = {s["id"] for s in named} | self.ended
            if self.blockers:  # nothing that depends on a blocker starts, however far down (D-6)
                skip |= dependents(stages, {b["stage"] for b in self.blockers})
            candidates = named + [s for s in pick["runnable"] if s["id"] not in skip]
            if self.to_end:
                candidates = self.screen(candidates, source, pick)
            stage = next_to_start(candidates, [e["stage"] for e in self.running.values()])
            if stage is None:
                if self.running:
                    self.finished.put(self.wait_any())
                    continue
                if self.heed_stop():  # settling may start closeout
                    continue
                return self.settle(pick)
            try:
                cmd = stage_command(self.cmd_prefix, stage, conf)
            except PlanError as e:
                self.halt("bad-index", f"{stage['id']}: {e}", stage=stage["id"])
                continue
            roomy = self.room(stage, conf)
            if self.running:
                usable = self.ramp(stage)  # both are recorded, so `driver status` names either hold
                if not (roomy and usable):
                    self.finished.put(self.wait_any())
                    continue
                if self.last_start is not None and self.clock() < self.last_start + self.stagger:
                    self.step(f"waiting to start {stage['id']} {self.stagger:g} s after the last start")
                    self.pause(self.last_start + self.stagger)
                    continue  # whatever ended meanwhile is read first
            else:  # a stage rerun after its limit reset is checked too: a weekly hold still applies
                held, waited = self.gate(stage, conf)
                if held:
                    return held
                if waited:
                    continue  # read the plan again after the wait
            if self.heed_stop():  # asked while the plan was read or the start was held
                continue
            if self.gate_held:  # only reached with --ignore-usage-gate
                self.past_gate.append(stage["id"])
            first = [sid for sid in first if sid != stage["id"]]
            self.retry.pop(stage["id"], None)
            cut = self.cutoffs.pop(stage["id"], None)
            if cut:
                changed = self.changed_since(stage["id"], cut, ledger, blocked)
                if changed:
                    status, message = changed
                    self.stop_stage(status, message + self.left_behind(stage["id"], cut["session"]), stage["id"])
                    continue
                cmd = [*stage_command(self.cmd_prefix, stage, conf, CONTINUE_PROMPT), "--resume", cut["session"]]
            self.start(stage, cmd, conf, ledger, source, cut)

    def start(self, stage: dict, cmd: list[str], conf: dict, ledger: dict,
              source: PlanSource | None = None, cut: dict | None = None) -> None:
        """Start one stage session and hand its stream to a watching thread.
        `cut` is the cut-off session `cmd` continues: it starts in the folder
        it was first started in, which is where Claude Code files it."""
        sid = stage["id"]
        start = self.now_readings()
        record = {"id": sid, "model": model_key(stage),
                  "effort": effort_flag(stage["effort"]) or "session default",
                  "gate": stage["gate"], "started": now(),
                  "log": str(self.dir / f"{sid}.jsonl"), "wrapped": None}
        self.step(f"listing {sid}'s stage branches before it starts")
        try:  # a stage in another repository has its branches in that clone
            where = self.repo if source is None else stage_clone(
                self.repo, self.branch, sid, source.read("PLAN.md"), source.read("LEDGER.md"))
        except (mr.StageStop, mr.PlanFormatError) as e:
            self.ended.add(sid)
            self.stop_stage("stage-location", f"{sid}: {e}", sid)
            return
        heads = stage_heads(where, self.branch, sid)
        if stage.get("repo"):
            try:
                placed = self.place(stage, source)
            except (mr.StageStop, mr.PlanFormatError, OSError) as e:
                self.ended.add(sid)
                self.stop_stage("stage-location", f"{sid}: {e}", sid)
                return
            where = Path(placed["clone"])
            cmd = [*cmd, *add_dirs(placed)]
            record.update({"repo": placed["repo"], "branch": placed["branch"],
                           "worktree": placed["worktree"], "pr": ""})
        if cut:
            tree = cut["cwd"] if cut["cwd"] != self.repo else None
        else:
            tree = None if stage.get("repo") else self.tree_for(sid, heads, ledger)
        made = None
        if conf.get("to_end") and not stage.get("repo"):
            # The stage's worktree is beside the clone the session starts in, and
            # `dontAsk` refuses a command there unless the folder is added (#524).
            # A session started in that worktree needs the clone instead.
            dirs, made = home_worktrees(self.repo, self.branch, sid)
            if tree:
                dirs = [self.repo, *(d for d in dirs if d != tree)]
            cmd = [*cmd, *(arg for d in dirs for arg in ("--add-dir", str(d)))]
        self.doing = f"starting {sid}'s session"
        log = Path(record["log"])
        log.parent.mkdir(parents=True, exist_ok=True)
        # The in-stage check reads the shared readings and leaves a marker when
        # it tells the stage to wrap up; a marker from an earlier run must not count.
        marker = self.dir / f"{sid}{WRAP_SUFFIX}"
        try:
            marker.unlink()
        except FileNotFoundError:
            pass
        with self.lock:
            self.write_usage()
        env = {**self.env, "PSR_USAGE_FILE": str(self.dir / USAGE_FILE), "PSR_WRAP_FILE": str(marker)}
        env.pop("PSR_IGNORE_USAGE", None)  # only this run's flag decides it
        proxy = None
        env.pop(DRIVER_MERGES_VAR, None)   # nor may an inherited value say who merges
        if driver_lands(stage, bool(conf.get("to_end"))):
            env[DRIVER_MERGES_VAR] = "1"
        if self.ignore_gate:  # no wrap-up either: the stage runs to the real limit
            env["PSR_IGNORE_USAGE"] = "1"
        if conf.get("to_end"):  # its ticket adapters queue their writes there (D-5)
            spool = self.dir / f"{sid}{SPOOL_SUFFIX}"
            spool.unlink(missing_ok=True)
            env.update({RUN_MARKER_VAR: sid, QUEUE_SPOOL_VAR: str(spool)})
            # the final review's fix round classes fixes against the run's frozen list (D-11)
            env[rr.CRITICAL_VAR] = str(self.dir / CRITICAL_FILE)
            env, proxy = self.without_login(sid, env, self.gh_policy(stage, source))
        with self.lock:  # from here, each new reading's change is shared with this stage too
            self.shares.pop(sid, None)
            self.metering.append(sid)
        clean = not stage.get("repo") and not self.changed_trees(sid)
        launched = time.time()  # real time, to compare with the transcript's stamps
        try:
            proc = spawn_stage(cmd, tree or self.repo, env)
        except BaseException:
            with self.lock:
                self.metering.remove(sid)
            if proxy:
                proxy.stop()
            drop_if_empty(made)
            raise
        record["pid"] = proc.pid
        with self.lock:
            self.running[sid] = {"stage": stage, "record": record, "proc": proc, "heads": heads, "where": where,
                                 "before": ledger.get(sid, {}).get("status", "todo"), "start": start,
                                 "marker": marker, "cwd": tree or self.repo, "clean": clean,
                                 "since": launched if cut else None}
            self.state["in_flight"].append(record)
        self.last_start = self.clock()
        self.event(f"{sid} started ({record['model']}, {record['effort']}){where_text(record)}"
                   + (f", continuing session {cut['session']}, which the usage limit cut off" if cut
                      else f", resuming in {tree.name}" if tree else ""))
        self.step(self.running_text())

        def watch_one():
            try:
                ran = watch_stage(proc, log, stage, conf, lambda: None, self.saw_window)
            except Exception as e:  # the stream could not be read or logged
                stop(proc)
                ran = {**empty_result(), "killed": "error", "result": shortened(f"watching the session failed: {e}"),
                       "exit_code": proc.returncode}
            if proxy:
                proxy.stop()
            drop_if_empty(made)
            with self.lock:  # its stream has ended: later readings are no longer its own
                self.metering.remove(sid)
            self.finished.put((sid, ran))

        threading.Thread(target=watch_one, name=f"stage-{sid}", daemon=True).start()

    def tree_for(self, sid: str, heads: dict[str, str], ledger: dict) -> Path | None:
        """The worktree a home stage's session starts in, or None for the clone.

        A stage's `doing` row is on its own branch, so while the plan branch
        reads `todo`, preflight in the clone stops at that branch as a crashed
        attempt; in the stage's worktree it resumes. Which of the two it is,
        only the driver knows: it resumes a stage named by `--resume`, and one
        that had no earlier work when this run first started it (a repeat after
        a usage limit). Anything else is left for preflight to stop at."""
        if ledger.get(sid, {}).get("status", "todo") != "todo":
            return None  # preflight in the clone resumes a `doing` row, or records its merge
        branches = work_branches(self.repo, self.branch, sid, heads)
        if sid in self.resumable:
            return resume_tree(self.repo, self.branch, sid, branches)
        if not branches and not registered_trees(self.repo, self.branch, sid):
            self.resumable.add(sid)
        return None

    def cut_off(self, sid: str, ran: dict, entry: dict) -> dict | None:
        """The session to continue once the limit resets, or None to start the
        stage again as usual.

        Only a session that left uncommitted changes in the stage's worktree
        is continued, since preflight would stop a new one there. The changes
        are its own only when it started with none there (`entry["clean"]`):
        a crashed attempt's stay for a person, even if the limit came before
        this session's preflight could report them. With the clone changed
        too, or no transcript to continue from, a new session starts and its
        preflight reports it."""
        session = ran.get("session_id")
        if not entry["clean"] or not transcripts(session, self.env) or uncommitted(self.repo):
            return None
        changed = self.changed_trees(sid)
        mark = fingerprint(changed[0]) if len(changed) == 1 else None
        if mark is None:
            return None
        return {"session": session, "cwd": entry["cwd"], "tree": changed[0], "mark": mark}

    def changed_since(self, sid: str, cut: dict, ledger: dict, blocked: dict) -> tuple[str, str] | None:
        """Why a cut-off session must not be continued after all, as a status
        and its message: what a person did during the wait comes first."""
        row = ledger.get(sid, {}).get("status", "todo")
        if sid in blocked or row == "blocked":
            reason = blocked.get(sid) or ledger.get(sid, {}).get("result", "")
            return "stage-blocked", f"{sid} was blocked during the wait for its reset: {reason or 'see .plan/BLOCKED.md'}"
        if row != "todo":
            return "stage-limited", f"{sid} reads `{row}` on the plan branch since the wait for its reset"
        if uncommitted(self.repo):
            return "stage-limited", f"{sid} was not continued after its reset: the main clone has uncommitted changes"
        if fingerprint(cut["tree"]) != cut["mark"]:
            return "stage-limited", f"{sid} was not continued after its reset: its worktree changed during the wait"
        return None

    def changed_trees(self, sid: str) -> list[Path]:
        """The home stage's worktrees that hold uncommitted changes."""
        return [t for t in registered_trees(self.repo, self.branch, sid).values() if t.is_dir() and uncommitted(t)]

    def left_behind(self, sid: str, session: str | None) -> str:
        """Where a home stage's uncommitted work stands, for a halt text, so
        that nobody takes it for a leftover to remove. '' when there is none."""
        trees = self.changed_trees(sid)
        if not trees:
            return ""
        return (f"; its uncommitted work is in {', '.join(map(str, trees))}"
                + (f" (session {session})" if session else "")
                + ": commit it, or remove it, yourself before the stage runs again")

    def without_login(self, unit: str, env: dict, policy: gh_proxy.Policy) -> tuple[dict, gh_proxy.Proxy]:
        """The environment a to-end session gets, with no GitHub login, and the
        proxy that answers its `gh` calls until it is stopped (D-5)."""
        box = self.dir / "gh" / unit
        proxy = gh_proxy.Proxy(box, policy, self.env, self.repo, run=self.run_cmd,
                               note=lambda what: self.event(f"{unit}: the driver refused `{what}`"))
        out = gh_proxy.session_env(env, self.repo, box, gh_proxy.write_standin(self.dir / "gh-bin"))
        proxy.start()
        return out, proxy

    def origin_name(self) -> str:
        """This clone's `origin` as `owner/name`, '' when it names no hosted one."""
        slug = mr.repo_slug(git(self.repo, "remote", "get-url", "origin").stdout.strip())
        return "/".join(slug[1:]) if slug else ""

    def gh_policy(self, stage: dict, source: PlanSource | None) -> gh_proxy.Policy:
        """What a stage's session may have the driver run: its own stage PR
        into the plan branch, in its own repository, and its own issue's status."""
        sid, home = stage["id"], self.origin_name()
        plan = (source.read("PLAN.md") if source else None) or ""
        repo = home
        if stage.get("repo"):
            repo = next((n for name, n in self.sibling_names(plan) if name == stage["repo"]), "")
        name = index_files(plan).get(sid)
        issue = stage_issue_target((source.read(name) if source and name else None) or "", home)
        return gh_proxy.Policy(repos={repo} - {""}, head=f"{self.branch}-s{stage_arg(sid).lower()}",
                               base=self.branch, issue=issue, scan=token_hits)

    def closeout_policy(self) -> gh_proxy.Policy:
        """What closeout's session may have the driver run: the final PR from
        the plan branch, in each of the plan's repositories."""
        plan = (self.source.read("PLAN.md") if self.source is not None else None) or ""
        repos = {self.origin_name(), *(n for _, n in self.sibling_names(plan))} - {""}
        return gh_proxy.Policy(repos=repos, head=self.branch, scan=token_hits)

    @staticmethod
    def sibling_names(plan_text: str) -> list[tuple[str, str]]:
        """Each `## Repositories` row's name and its `owner/name`."""
        try:
            rows = mr.parse_repos(plan_text) or []
        except mr.PlanFormatError:
            return []
        slugs = ((row["name"], mr.repo_slug(row["url"])) for row in rows)
        return [(name, "/".join(slug[1:])) for name, slug in slugs if slug]

    def place(self, stage: dict, source: PlanSource | None) -> dict:
        """Start a stage in another repository the shared way (#382, D-4,
        D-17): `multi_repo.py start` checks its sibling clone, cuts or
        resumes its branch and worktree there and writes its row under the
        home ledger's `## Stage locations`. That row is committed on the home
        plan branch and pushed (D-6) before the session starts, whose own
        `start` then resumes. Raises mr.StageStop."""
        sid = stage["id"]
        remote = source is not None and source.remote()
        self.step(f"starting {sid} in {stage['repo']} (multi_repo.py start)")
        if remote:  # stage merges land on origin: the row goes on top of them
            r = git(self.repo, "merge", "--ff-only", "--quiet", f"origin/{self.branch}")
            if r.returncode:
                raise mr.StageStop(
                    f"the home clone's {self.branch} cannot fast-forward to origin/{self.branch}, so "
                    f"{sid}'s location row cannot be committed: {(r.stderr or r.stdout).strip()}")
        placed = mr.start_stage(self.repo, self.slug, sid)
        ledger = f"{PLAN_DIR}/LEDGER.md"
        if git(self.repo, "status", "--porcelain", "--", ledger).stdout.strip():
            r = git(self.repo, "commit", "--quiet", "-m",
                    f"chore(plan): {sid} starts in {placed['repo']} on {placed['branch']}", "--", ledger)
            if r.returncode:
                raise mr.StageStop(f"committing {sid}'s location row on {self.branch} failed: "
                                   f"{(r.stderr or r.stdout).strip()}")
            if remote:
                r = git(self.repo, "push", "--quiet", "origin", self.branch)
                if r.returncode:
                    raise mr.StageStop(f"sending {sid}'s location row to origin/{self.branch} failed: "
                                       f"{r.stderr.strip()}")
        return placed

    def located(self, source: PlanSource, record: dict) -> None:
        """Refresh a stage's branch and PR link from the pushed ledger's
        `## Stage locations` row (the session adds the PR when it opens)."""
        try:
            row = mr.parse_records(source.read("LEDGER.md") or "").get(record["id"])
        except mr.PlanFormatError:
            return
        if row:
            record.update({"branch": row["branch"], "pr": row["pr"]})

    def where_halt(self, record: dict, source: PlanSource) -> str:
        """Where a stage in another repository stands, for its halt text:
        the repo, the branch, and the PR with its state from `gh` (an
        unreadable state is said, never guessed). '' for a home stage."""
        if not record.get("repo"):
            return ""
        text = f"; it lives in {record['repo']} on {record.get('branch') or 'no branch yet'}"
        pr = record.get("pr")
        if not pr:
            return text + ", no PR opened"
        text += f", PR {pr}"
        try:
            row = next((r for r in mr.parse_repos(source.read("PLAN.md") or "")
                        if r["name"] == record["repo"]), None)
            if row is None:
                raise mr.StageStop(f"repo {record['repo']!r} names no row of the plan's repositories")
            state = mr.pr_state(row, pr, self.slug, record["branch"], run=self.run_cmd)
        except (mr.StageStop, mr.PlanFormatError) as e:
            return text + f" (its state is unknown: {e})"
        return text + (" (merged)" if state["merged"] else f" ({state['state'].lower() or 'state unknown'})")

    def conclude(self, sid: str, ran: dict, source: PlanSource, conf: dict,
                 limit_runs: dict[str, int]) -> None:
        """Classify a stage whose session has ended, from the pushed plan."""
        with self.lock:
            entry = self.running.pop(sid)
        record = entry["record"]
        record.update({k: ran.get(k) for k in
                       ("session_id", "exit_code", "killed", "mismatch", "is_error", "result", "usage",
                        "init", "limit", "pending")})
        record.update({"finished": now(), "outcome": "unread"})
        with self.lock:
            self.state["in_flight"].remove(record)
            self.state["stages"].append(record)
        try:
            if conf.get("to_end"):
                self.keep_approval(sid)
                self.drain_queue(sid, source)
            self.classify(sid, entry, ran, source, conf, limit_runs)
            self.review("running")
        finally:  # every way a stage ends, a git timeout while reading it included
            self.remember(record)
            self.event(f"{sid} finished: {record['outcome']}{where_text(record)}")

    def classify(self, sid: str, entry: dict, ran: dict, source: PlanSource, conf: dict,
                 limit_runs: dict[str, int]) -> None:
        """Read how an ended stage stands and record its outcome."""
        stage, record, heads, before = entry["stage"], entry["record"], entry["heads"], entry["before"]
        self.step(f"reading {sid}'s result from the pushed plan")
        self.measure(record, entry["start"], ran)
        if ran["limit"] is None or ran["limit"].get("resets_at") is None:
            logged = transcript_limit(ran.get("session_id"), self.env, entry.get("since"))
            if logged:
                ran["limit"] = {k: (ran["limit"] or {}).get(k) or logged[k] for k in logged}
                record["limit"] = ran["limit"]
        wrapped = read_marker(entry["marker"])
        record["wrapped"] = wrapped
        if wrapped:  # the stage wrapped itself up near a limit: a limit hit with the marker's reset
            seen = ran["limit"] or {}
            ran["limit"] = {"resets_at": seen.get("resets_at") if seen.get("resets_at") is not None
                            else wrapped.get("resets_at"),
                            "type": seen.get("type") or ("seven_day" if "weekly" in wrapped["windows"]
                                                         else "five_hour")}
            record["limit"] = ran["limit"]
        if ran["killed"] == "mismatch":
            record["outcome"] = "launch-mismatch"
            self.ended.add(sid)
            self.halt("launch-mismatch",
                      f"{sid} started with {'; '.join(ran['mismatch'])}; stopped before any work"
                      + (f"; its worktree is {record['worktree']}" if record.get("worktree") else ""), stage=sid)
            return
        source.refresh()
        after, now_blocked = self.read_row(source, sid)
        if record.get("repo"):
            self.located(source, record)
        pushed = stage_heads(entry.get("where", self.repo), self.branch, sid) not in ({}, heads)
        limited = ran["limit"] is not None
        pending = ran.get("pending") or []
        result = outcome(before, after, now_blocked, bool(ran["killed"]), pushed, limited, bool(pending))
        if result not in ("done", "stage-blocked") and self.grace:
            self.step(f"waiting {self.grace:g} s for {sid}'s push to settle")
            time.sleep(self.grace)
            self.step(f"reading {sid}'s result from the pushed plan again")
            source.refresh()
            after, now_blocked = self.read_row(source, sid)
            pushed = stage_heads(entry.get("where", self.repo), self.branch, sid) not in ({}, heads)
            result = outcome(before, after, now_blocked, bool(ran["killed"]), pushed, limited, bool(pending))
        record.update({"outcome": result, "pushed": pushed, "row": after})
        self.add_samples(record)
        self.save()
        if result == "done":
            limit_runs.pop(sid, None)
            self.ended.discard(sid)
            return
        # A command left running changes how the stop is reported, not whether the driver lands it.
        stopped_short = outcome(before, after, now_blocked, bool(ran["killed"]), pushed, limited) == "stage-stopped"
        if stopped_short and pushed and driver_lands(stage, self.to_end):
            landed = self.land(sid, record)
            if landed == "merged":
                record["outcome"] = "merged"
                limit_runs.pop(sid, None)
                self.ended.discard(sid)
                self.save()
                return
            if landed == "parked":
                record["outcome"] = "parked"
                self.ended.add(sid)
                self.save()
                return
            self.ended.add(sid)
            left = f"; its session ended with a background command still running: {pending_text(pending)}"
            self.stop_stage(result, f"{sid} opened its stage PR but the driver did not merge it: "
                            f"{landed}" + (left if pending else "") + self.where_halt(record, source), sid)
            return
        self.ended.add(sid)
        if result == "stage-limited":
            stopped = self.limited(stage, ran["limit"], conf, limit_runs, bool(wrapped))
            if stopped:
                self.halt("stage-limited", stopped + self.where_halt(record, source)
                          + ("" if record.get("repo") else self.left_behind(sid, ran.get("session_id"))), stage=sid)
            elif not wrapped:
                cut = self.cut_off(sid, ran, entry)
                if cut:
                    self.cutoffs[sid] = cut
                    self.event(f"{sid} left uncommitted work in {cut['tree'].name}; "
                               "its session is continued after the reset")
            return
        _, ledger, blocked = source.load()
        reason = blocked.get(sid) or ledger.get(sid, {}).get("result", "")
        msg = {
            "stage-blocked": f"{sid} is blocked: {reason or 'see .plan/BLOCKED.md'}",
            "stage-stopped": f"{sid} stopped short of `done` with no block recorded"
                             + (" after pushing its stage branch" if pushed else "")
                             + ": most often a merge that did not happen (a permission rule, red checks) "
                             "or the breaker",
            "stage-dead": f"{sid} ended with its row still `{after}`"
                          + (" after going quiet for the idle threshold" if ran["killed"] == "idle" else "")
                          + "; nothing was written on its behalf",
            "stage-background": f"{sid} ended its session while a command it had started in the background "
                                f"was still running: {pending_text(pending)}"
                                + (", and went quiet for the idle threshold" if ran["killed"] == "idle" else "")
                                + f"; its row is `{after}`"
                                + (" and its stage branch is pushed" if pushed else " and nothing was pushed"),
        }[result] + self.where_halt(record, source)
        if entry.get("since") is not None:
            msg += self.left_behind(sid, ran.get("session_id"))
        if result != "stage-blocked":  # a block has its runbook; a stop or a dead run has only these
            msg += last_words(ran.get("result"))
        self.stop_stage(result, msg, sid)

    def limited(self, stage: dict, limit: dict, conf: dict, runs: dict[str, int],
                wrapped: bool = False) -> str | None:
        """A stage ended on the usage limit, or wrapped itself up near it:
        queue it to run again once its reset is waited out (None), or say why
        a person is needed."""
        sid = stage["id"]
        hit = "wrapped up near" if wrapped else "hit"
        kind = f"the {limit['type'].replace('_', '-')} limit" if limit.get("type") else "the usage limit"
        if limit.get("resets_at") is None:
            return f"{sid} {hit} {kind} and no reset time could be read; once it resets, run {resume_hint(sid)}"
        if runs.get(sid, 0) >= LIMIT_RETRIES:
            return (f"{sid} {hit} {kind} again straight after waiting for its reset; the limit reads "
                    f"{clock_text(limit['resets_at'])} now. Run {resume_hint(sid)} when it has reset")
        until = max(limit["resets_at"], self.clock()) + RESET_MARGIN_SECONDS
        if until - self.clock() > conf["max_wait_seconds"]:
            return (f"{sid} {hit} {kind}, which resets {clock_text(limit['resets_at'])}, more than "
                    f"CLAUDE_STAGE_MAX_WAIT_HOURS away; then run {resume_hint(sid)}")
        if self.stops:
            return (f"{sid} {hit} {kind}, which resets {clock_text(limit['resets_at'])}; the run stopped "
                    f"instead of waiting, so after the reset run {resume_hint(sid)}")
        runs[sid] = runs.get(sid, 0) + 1
        self.retry[sid] = until
        return None

    def read_row(self, source: PlanSource, stage_id: str) -> tuple[str, bool]:
        try:
            _, ledger, blocked = source.load()
        except PlanError:
            return "unreadable", False
        return ledger.get(stage_id, {}).get("status", "todo"), stage_id in blocked

    # --- run to the end: the critical list and the driver's merge (D-4) -----------

    def freeze(self, source: PlanSource, resume: bool) -> str | None:
        """Anchor the critical list at the run's start (reuse the anchor on
        `--resume`), rebuild it from the anchor, and write the start notice.
        A reason to stop, or None."""
        path = self.dir / CRITICAL_FILE
        record = cp.load_anchor(path) if resume else None
        reused = record is not None
        try:
            if record is None:
                record = cp.anchor(self.repo, source.read("PLAN.md"), self.env)
                cp.save_anchor(path, record)
            self.frozen = cp.rebuild(self.repo, record)
            self.siblings = sibling_lists(self.repo, source.read("PLAN.md"), self.env, self.dir, resume)
            stages, ledger, _ = source.load()
        except (cp.CriticalError, PlanError, mr.PlanFormatError, OSError, subprocess.SubprocessError) as e:
            return f"the critical list could not be frozen, so nothing was started: {e}"
        unclear = unclear_units(stages, ledger, source, self.frozen, self.siblings)
        unread = unclear_units(stages, ledger, source, self.frozen, self.siblings, "unread")
        self.start_unclear = dict(unclear)
        commit = (self.frozen["commit"] or "")[:12] or "(no default branch found)"
        notice = (f"start notice: critical list frozen at {self.frozen['default_branch'] or 'the default branch'} "
                  f"{commit}, {len(self.frozen['entries'])} patterns"
                  + (", reused from the run's start" if reused else ""))
        for name, frozen in self.siblings.items():
            if isinstance(frozen, dict):
                notice += f"; {name}'s own at {frozen['default_branch']} {frozen['commit'][:12]}"
        if unclear:
            notice += ("; unclear, so left for a person (gate human) and not started: "
                       + "; ".join(f"{k} ({v})" for k, v in unclear.items()))
        if unread:
            notice += ("; not started, a blocker each, because there is no critical list to check them against: "
                       + "; ".join(f"{k} ({v})" for k, v in unread.items()))
        self.state["critical"] = {"anchor": str(path), "default_branch": self.frozen["default_branch"],
                                  "commit": self.frozen["commit"], "anchored": record.get("anchored"),
                                  "reused": reused, "patterns": len(self.frozen["entries"]),
                                  "unclear": [{"id": k, "why": v} for k, v in unclear.items()],
                                  "unread": [{"id": k, "why": v} for k, v in unread.items()],
                                  "notice": notice}
        self.event(notice)
        self.save()
        return None

    def screen(self, candidates: list[dict], source: PlanSource, pick: dict) -> list[dict]:
        """Keep only standard candidates. One the start notice named unclear is
        left for a person (gate human); one found unclear mid-run is parked;
        one whose repository has no readable critical list is a blocker."""
        files = index_files(source.read("PLAN.md") or "")
        kept = []
        for s in candidates:
            sid = s["id"]
            c = unit_class(s, files, source, self.frozen, self.siblings)
            if c["class"] == "standard":
                kept.append(s)
            elif c["class"] == "unread":
                self.ended.add(sid)
                self.stop_stage("critical-unread", f"{sid}: {c['why']}; not started", sid)
            elif sid in self.start_unclear:
                pick["gated"].append({"id": sid, "gate": "human", "known": True, "unclear": c["why"]})
                self.state["gated"] = pick["gated"]
            elif sid not in self.parked:
                self.park(sid, f"found unclear mid-run: {c['why']}; not started")
        return kept

    def keep_approval(self, unit: str) -> None:
        """Put the approval record back as it was read at the start when it
        changed while a session ran: the driver's copy is the approved one, and
        the next start compares the plan's list with this file (#473)."""
        path = self.dir / rt.RECORD
        try:
            same = rt.read_record(path) == self.approval
        except rt.ToolsError:
            same = False
        if same:
            return
        if self.approval is None:
            path.unlink(missing_ok=True)
        else:
            write_json(path, self.approval)
        self.event(f"{unit}: the approval of the run's extra commands was changed while it ran; put back as approved")

    def home_name(self) -> str:
        """The plan's own repository as `owner/name`, '' when `gh` cannot say."""
        r = self.gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
        return (r.stdout or "").strip().lower() if r.returncode == 0 else ""

    def queue_issues(self) -> None:
        """Queue the final review's proposed issue set as one `create-issues`
        item (#469), before closeout: the final ask shows each issue in full,
        and `run_review.py post` files them after the merge yes. An issue for
        another repository stays in the proposed set for a person to file. The
        copy of `PARKED.md` kept here is the one whose `Went to:` lines are
        filled, since closeout may remove `.plan/`."""
        text = self.source.read(rr.PARKED_FILE) if self.source is not None else None
        path = self.dir / QUEUE_FILE
        waiting = rr.load_jsonl(path)
        kept = [i for i in waiting if i.get("op") != rr.CREATE_ISSUES]
        if len(kept) != len(waiting):  # an earlier settling's copy: the set may have been rewritten since
            path.unlink()
            append_queue(path, kept)
        if text is None:
            return
        self.step("queuing the proposed issues")
        lines, refused, entry = text.splitlines(), [], None
        try:
            issues = pk.unfiled(lines, pk.proposed_issues(lines))
        except pk.ParkedError as e:
            issues, refused = [], [f"the proposed issue set could not be read, so none of it is queued: {e}"]
        home = self.home_name() if issues else ""
        filed = rr.filed_issues(rr.load_jsonl(self.dir / rr.POSTED_FILE))
        away = [i for i in issues if i["repository"] and i["repository"].lower() not in (home, rr.HOME)]
        refused += [f"new issue {i['id']} ({i['title']}) is for {i['repository']}: it stays in the proposed "
                    "set for a person to file" for i in away]
        mine = [i for i in issues if i not in away]
        if rr.left_to_file({"target": home, "issues": mine}, filed):
            gone = {i["id"] for i in away}  # nothing here can link to an issue that is not filed
            mine = [{**i, "parent": "" if i["parent"] in gone else i["parent"],
                     "relates": [r for r in i["relates"] if r not in gone]} for i in mine]
            entry, why = queue_entry({"op": rr.CREATE_ISSUES, "repo": home, "issues": mine}, "closeout", set(), home)
            refused += [why] if why else []
        if entry:
            append_queue(path, [entry])
            rr.write_atomic(self.dir / rr.PARKED_FILE, text)
            self.state["queue_file"] = str(path)
            self.event(f"queued {len(mine)} proposed issue{'s' if len(mine) > 1 else ''} for the final ask")
        self.state.setdefault("queue_refused", []).extend({"unit": "closeout", "why": w} for w in refused)
        for w in refused:
            self.event(f"queue refused: {w}")

    def own_targets(self, source: PlanSource) -> set[tuple[str, int]]:
        """The plan's own issues (stage `Issue:` lines) and PRs, as (repo, number)."""
        repo = self.home_name()
        own: set[tuple[str, int]] = set()
        for name in index_files(source.read("PLAN.md") or "").values():
            target = stage_issue_target(source.read(name) or "", repo)
            if target:
                own.add(target)
        if repo:
            r = self.gh("pr", "list", "--state", "all", "--limit", "500",
                        "--json", "number,headRefName,baseRefName")
            try:
                prs = json.loads(r.stdout or "[]") if r.returncode == 0 else []
            except ValueError:
                prs = []
            own |= {(repo, n) for n in plan_prs(prs, self.branch)}
        return own

    def drain_queue(self, sid: str, source: PlanSource) -> None:
        """Move what a finished session's adapters queued into the run's queue
        file, tagged with its unit; refuse what targets anything but the
        plan's own issues and PRs, or carries a token format (D-5, D-16)."""
        spool = self.dir / f"{sid}{SPOOL_SUFFIX}"
        items = read_spool(spool)
        if not items:
            spool.unlink(missing_ok=True)
            return
        self.step(f"queuing {sid}'s outward writes")
        own = self.own_targets(source)
        queued, refused = [], []
        for item in items:
            entry, why = queue_entry(item, sid, own)
            if entry:
                queued.append(entry)
            else:
                refused.append({"unit": sid, "why": why})
        append_queue(self.dir / QUEUE_FILE, queued)
        spool.unlink(missing_ok=True)
        self.state.setdefault("queue_refused", []).extend(refused)
        self.state["queue_file"] = str(self.dir / QUEUE_FILE)
        if queued:
            self.event(f"{sid} queued {len(queued)} outward write{'s' if len(queued) > 1 else ''}")
        for r in refused:
            self.event(f"{sid} queue refused: {r['why']}")

    def defaults(self, stages: list[dict]) -> dict[str, str]:
        """Each stage's defaults file as pushed (D-9): its decision cards."""
        read = ((s["id"], self.source.read(f"{rr.DEFAULTS_DIR}/{s['id']}.md")) for s in stages)
        return {sid: text for sid, text in read if text is not None}

    def review(self, run: str, final: dict | None = None) -> None:
        """Regenerate `.plan/RUN-REVIEW.md` under `run: to-end` (D-7): written
        atomically in the state folder, scanned for token formats (D-16), then
        committed onto the plan branch and pushed without touching the clone's
        tree (`run_review.publish`). Never stops the run: a failure is noted."""
        if not self.to_end or self.source is None:
            return
        self.step("regenerating the run review")
        try:
            if final is None or self.view is None:
                self.view = self.source.load()
            stages, ledger, _ = self.view
            if final is None:
                final = final_state(*self.view, self.blockers)
            text = rr.render(rr.facts(
                slug=self.slug, run=run, updated=now(), stages=stages, ledger=ledger, final=final,
                records=self.state.get("stages", []), parked=list(self.parked.values()),
                queue=rr.load_jsonl(self.dir / QUEUE_FILE), refused=self.state.get("queue_refused", []),
                resume=RESUME_RUN, defaults=self.defaults(stages),
                findings=self.source.read(rr.FINDINGS_NAME)))
        except PlanError as e:
            self.state["review"] = {"published": f"not written: {e}"}
            return
        path = self.dir / rr.REVIEW_NAME
        rr.write_atomic(path, text)
        hits = token_hits(text)
        if hits:
            result = f"not pushed: it carries a token format ({', '.join(hits)})"
        else:
            try:  # a git timeout here is noted, never a stop
                result = (rr.publish(self.repo, self.branch, text) if self.source.remote()
                          else "not pushed: the plan branch has no remote copy")
            except (PlanError, OSError, subprocess.SubprocessError) as e:
                result = f"not pushed: {e}"
        self.state["review"] = {"file": str(path), "run": run, "updated": now(), "published": result}
        if result.startswith("not "):
            self.event(f"run review {result}")
        self.save()

    def closeout(self) -> str:
        """Run closeout as one more headless session at its launch hint, with
        the plan's declared defaults (`/plan-close --unattended`, D-7): the
        same allow list, run marker and queue as a stage. It opens the final
        PRs and merges none. Returns one clause for the STATUS line."""
        stage = closeout_stage()
        conf = self.conf
        if self.source is not None:  # the final ask reads the plan after closeout removed `.plan/`
            rr.write_atomic(self.dir / "PLAN.md", self.source.read("PLAN.md") or "")
        cmd = stage_command(self.cmd_prefix, stage, conf, prompt=CLOSE_PROMPT)
        log = self.dir / "closeout.jsonl"
        spool = self.dir / f"closeout{SPOOL_SUFFIX}"
        spool.unlink(missing_ok=True)
        env, proxy = self.without_login("closeout", {**self.env, RUN_MARKER_VAR: "closeout",
                                                     QUEUE_SPOOL_VAR: str(spool)}, self.closeout_policy())
        self.event(f"closeout started ({stage['model']}, {stage['effort']}) with the plan's declared defaults")
        self.step("running closeout")
        try:
            proc = spawn_stage(cmd, self.repo, env)
        except OSError as e:
            proxy.stop()
            self.state["closeout"] = {"log": str(log), "result": f"could not start: {e}"}
            return f"closeout could not start ({e}); run /plan-staged-rollout:plan-close yourself"
        ended: queue.Queue = queue.Queue()

        def watch_one():
            try:
                ended.put(watch_stage(proc, log, stage, conf, lambda: None))
            except Exception as e:  # the stream could not be read or logged
                stop(proc)
                ended.put({**empty_result(), "killed": "error", "result": f"watching closeout failed: {e}"[:500]})

        threading.Thread(target=watch_one, name="closeout", daemon=True).start()
        while True:
            try:
                ran = ended.get(timeout=HEARTBEAT_SECONDS)
                break
            except queue.Empty:
                self.save()
        proxy.stop()
        self.keep_approval("closeout")
        code = proc.returncode
        self.state["closeout"] = {"log": str(log), "exit_code": code, "killed": ran.get("killed"),
                                  "result": ran.get("result")}
        if self.source is not None:
            self.drain_queue("closeout", self.source)
        ok = code == 0 and not ran.get("killed") and not ran.get("is_error")
        self.event(f"closeout finished: {'ok' if ok else 'not ok'}")
        self.save()
        said = (ran.get("result") or "").strip().replace("\n", " ")[:300]
        if ok:
            return f"closeout ran with the plan's declared defaults ({said or 'no last words'})"
        why = ran.get("killed") or f"exit {code}"
        return (f"closeout did not finish ({why}: {said or 'no last words'}); its log is {log}; "
                "run /plan-staged-rollout:plan-close yourself")

    def park(self, sid: str, why: str, **extra) -> None:
        """Set a unit aside for the run's review: never started or merged again
        this run, and a blocker (D-6), so nothing depending on it starts and
        the final state lists it."""
        self.parked[sid] = {"id": sid, "why": why, **extra}
        self.ended.add(sid)
        self.state["parked"] = list(self.parked.values())
        self.block("parked", f"{sid} parked: {why}", stage=sid)

    def gh(self, *args: str) -> subprocess.CompletedProcess:
        return self.run_cmd(["gh", *args], cwd=str(self.repo), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=GIT_TIMEOUT_SECONDS)

    def landing(self, sid: str, record: dict) -> dict:
        """Where a stage's PR is found, checked and merged: its clone, branch,
        frozen-list anchor and `gh --repo` arguments (none at home). A stage
        in another repository is placed by its validated `## Stage locations`
        row and lands from the branch and PR recorded there. Raises
        mr.StageStop or mr.PlanFormatError."""
        if not record.get("repo"):
            return {"clone": self.repo, "anchor": self.dir / CRITICAL_FILE, "gh": [], "pr": "", "in": "",
                    "branch": landing_branch(stage_heads(self.repo, self.branch, sid),
                                             f"{self.branch}-s{stage_arg(sid).lower()}"),
                    "prefix": "origin/" if PlanSource(self.repo, self.branch).remote() else ""}
        plan = self.source.read("PLAN.md") or ""
        at = mr.locate(self.repo, plan, self.source.read("LEDGER.md") or "", self.slug, sid)
        if at is None or not at["pr"]:
            raise mr.StageStop(f"the ledger records no PR for it in {record['repo']}")
        row = next(r for r in mr.parse_repos(plan) if r["name"] == at["repo"])
        return {"clone": mr.check_clone(self.repo, row), "anchor": sibling_anchor(self.dir, row["name"]),
                "gh": ["--repo", mr.gh_repo(row)], "pr": at["pr"], "in": f" in {row['name']}",
                "branch": at["branch"], "prefix": "origin/"}

    def land(self, sid: str, record: dict) -> str:
        """Check a stage's pushed branch against the frozen list of the
        repository it lives in, then squash-merge its stage PR into that
        repository's plan branch when the check passes and the PR's checks are
        all green. A stage done again lands from its newest redo branch.
        `merged`, `parked`, or why neither."""
        self.step(f"finding {sid}'s stage PR")
        try:
            at = self.landing(sid, record)
        except (mr.StageStop, mr.PlanFormatError) as e:
            return str(e)
        clone, branch, prefix = at["clone"], at["branch"], at["prefix"]
        r = self.gh("pr", "list", *at["gh"], "--head", branch, "--base", self.branch, "--state", "open",
                    "--json", "number,url,headRefOid", "--limit", "5")
        try:
            prs = json.loads(r.stdout or "[]") if r.returncode == 0 else None
        except ValueError:
            prs = None
        if prs is None:
            return f"`gh pr list` failed: {(r.stderr or '').strip()[:200]}"
        if not prs:
            return f"no open stage PR from {branch} into {self.branch}{at['in']} was found"
        pr = prs[0]
        url = pr.get("url", "")
        if at["pr"] and url != at["pr"]:
            return f"the open stage PR from {branch}{at['in']} is {url}, but the ledger records {at['pr']}"
        record["pr"] = url
        head = pr.get("headRefOid") or ""
        if prefix:
            git(clone, "fetch", "--quiet", "origin", self.branch, branch)
        tip = git(clone, "rev-parse", "--verify", "--quiet", f"{prefix}{branch}^{{commit}}").stdout.strip()
        if not head or tip != head:
            return f"its PR's head ({head[:12] or 'unknown'}) is not the pushed branch tip ({tip[:12] or 'none'})"
        self.step(f"checking {sid}'s diff against the frozen critical list")
        try:  # rebuilt from the anchor on every check, never from the default branch's tip
            frozen = cp.rebuild(clone, cp.load_anchor(at["anchor"]) or {})
            checked = cp.check_diff(clone, f"{prefix}{self.branch}", head, frozen, final_review=sid == REVIEW_ID)
        except (cp.CriticalError, OSError, subprocess.SubprocessError) as e:
            return f"the diff check could not run: {e}"
        record["diff_check"] = checked["line"]
        if checked["matches"]:
            self.park(sid, f"{checked['line']}; its PR stays open: {url}", pr=url,
                      path=checked["matches"][0]["path"])
            return "parked"
        self.event(f"{sid} {checked['line']}")
        waited = self.await_checks(sid, pr, at["gh"])
        if waited:
            return waited
        self.step(f"merging {sid}'s stage PR into {self.branch}{at['in']}")
        r = self.gh("pr", "merge", str(pr["number"]), *at["gh"], "--squash", "--match-head-commit", head)
        if r.returncode != 0:
            return f"`gh pr merge` refused: {((r.stderr or '') + (r.stdout or '')).strip()[:300]}"
        self.merged.add(sid)
        self.event(f"{sid} merged by the driver into {self.branch}{at['in']}: {url}")
        return "merged"

    def await_checks(self, sid: str, pr: dict, where: list[str]) -> str | None:
        """Wait for the PR's checks: None once it may merge, else why not.
        Every check counts, required or not: rules seldom cover a plan branch,
        and there GitHub reads a PR with red or running checks UNSTABLE, which
        it would merge. `where` holds the `gh --repo` arguments, none at home."""
        began = self.clock()
        until = began + self.checks_wait
        while True:
            self.step(f"waiting for {sid}'s checks")
            r = self.gh("pr", "view", str(pr["number"]), *where, "--json", "mergeStateStatus,statusCheckRollup")
            try:
                view = json.loads(r.stdout or "{}") if r.returncode == 0 else None
            except ValueError:
                view = None
            if not isinstance(view, dict):
                return f"`gh pr view` failed: {(r.stderr or '').strip()[:200]}"
            state = str(view.get("mergeStateStatus") or "UNKNOWN").upper()
            checks = view.get("statusCheckRollup") or []
            running, red = [], []
            for c in checks:  # a check run has a status and a conclusion, a commit status only a state
                result = str(c.get("conclusion") or c.get("state") or "").upper()
                if str(c.get("status") or "COMPLETED").upper() != "COMPLETED" or result in ("PENDING", "EXPECTED"):
                    running.append(c)
                elif result not in GREEN_CHECKS:
                    red.append(str(c.get("name") or c.get("context") or "a check"))
            if red:
                return f"not every check on it is green: {', '.join(sorted(set(red)))}"
            settled = began + self.checks_settle
            waiting = running or (not checks and self.clock() < settled)
            mergeable = state in ("CLEAN", "UNSTABLE", "HAS_HOOKS")
            if mergeable and not waiting:
                return None
            if not mergeable and state != "UNKNOWN" and not (state == "BLOCKED" and waiting):
                return (f"GitHub reads the PR {state}, not mergeable: red or missing required checks, "
                        "a review rule or a conflict")
            if self.clock() >= until:
                return f"its checks were still running after {self.checks_wait / 60:g} min"
            self.pause(min(until, self.clock() + self.checks_poll, *([] if checks else [max(settled, self.clock() + 1)])))

    def settle(self, pick: dict) -> str:
        done = self.ran_text()
        if self.merged:
            done += f"merged {', '.join(sorted(self.merged))} into {self.branch}; "
        if self.parked:
            done += "parked " + "; ".join(f"{p['id']} ({p['why']})" for p in self.parked.values()) + "; "
        if pick["complete"] and self.to_end:  # closeout runs by itself, then one Merge? per repository (D-7)
            repos = [r["repo"] for r in rr.repositories(self.source.read("PLAN.md") or "")]
            self.queue_issues()
            # The final review is published before closeout, which copies it into the PR body.
            self.review("stopped:plan-complete", final_state(*self.view, self.blockers) if self.view else None)
            self.reviewed = True
            closed = self.closeout()
            return self.finish("plan-complete", f"{done}every stage is done or skipped; {closed}; now one "
                               f"Merge? per repository ({', '.join(repos)}), as `plan-close.md` › *The run's "
                               "final ask* says; queued posts wait for that yes")
        if pick["complete"]:
            return self.finish("plan-complete", f"{done}every stage is done or skipped; close the plan "
                                                "with /plan-staged-rollout:plan-close")
        if self.to_end and self.view is not None:
            final = final_state(*self.view, self.blockers)
            if final["blocked"]:  # the run stops with the plan open; nothing is closed (D-6)
                return self.finish("run-blocked", f"{done}nothing more is runnable; {final_text(final)}. "
                                   "Clear each blocked stage, then run /plan-run-local again "
                                   "(`driver run --resume`) to carry on, or close what is done "
                                   "with an explicit /plan-staged-rollout:plan-close (a partial close)")
        if pick["gated"]:
            named = ", ".join(f"{g['id']} (gate {g['gate']})" for g in pick["gated"])
            return self.finish("gated", f"{done}left for a person: {named}")
        named = ", ".join(f"{w['id']} ({w['status']})" for w in pick["waiting"]) or "nothing"
        return self.finish("waiting", f"{done}nothing runnable; the rest waits on {named}")


APPROVE_HINT = "Run /plan-run-local again: it shows the list and asks you to approve it"


def cmd_tools(args: argparse.Namespace) -> int:
    """Show the plan's extra commands, or record a person's approval of them.
    The working tree's copy is read: bootstrap asks before the first commit."""
    repo = Path(args.repo).resolve()
    state = state_dir(repo, args.plan_branch or current_branch(repo))
    path = repo / PLAN_DIR / rt.FILE
    try:
        entries = rt.rows(path.read_text(encoding="utf-8") if path.is_file() else None)
        if not args.approve:
            print(rt.approval_text(entries))
            return 0
        if os.environ.get(RUN_MARKER_VAR, "").strip():
            raise rt.ToolsError("a session of the run cannot approve its own commands")
        old = read_json(state / "status.json") or {}
        age = heartbeat_age(old) if old.get("state") == "running" else None
        if age is not None and age < STALE_SECONDS:
            raise rt.ToolsError("the run is in progress and keeps the list it started with; approve once it has ended")
        if args.approve != rt.list_id(entries):
            raise rt.ToolsError(f"the list is no longer the one shown as {args.approve}; show it and ask again")
    except rt.ToolsError as e:
        raise PlanError(str(e)) from e
    write_json(state / rt.RECORD, rt.make_record(entries, now()))
    print(f"approved: {', '.join(e['command'] for e in entries) or 'no extra command'} (id {args.approve})")
    return 0


def resume_hint(stage_id: str) -> str:
    return f"`driver run --resume {stage_id}` (from /plan-run-local) to pick the stage up"


# --- commands -----------------------------------------------------------------

def cmd_run(args: argparse.Namespace) -> int:
    usage = seed_readings(args)
    driver = Driver(Path(args.repo).resolve(), dict(os.environ), usage=usage,
                    ignore_gate=args.ignore_usage_gate)
    print(driver.run(resume=args.resume))
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    branch = current_branch(repo)
    refused = refuse_branch(repo, branch)
    if refused and refused[0] == "several-plans":
        raise PlanError(refused[1])
    source = PlanSource(repo, branch)
    stages, ledger, blocked = source.load()
    to_end = run_to_end(source.read("PLAN.md") or "")
    pick = select(stages, ledger, blocked)
    critical = tools = None
    extra: tuple[str, ...] = ()
    if to_end:  # the start notice's list, as it would be frozen now
        try:
            frozen = cp.rebuild(repo, cp.anchor(repo, source.read("PLAN.md"), dict(os.environ)))
        except cp.CriticalError as e:
            raise PlanError(f"the critical list could not be built: {e}") from e
        siblings = sibling_lists(repo, source.read("PLAN.md"), dict(os.environ))
        unclear = {**unclear_units(stages, ledger, source, frozen, siblings),
                   **unclear_units(stages, ledger, source, frozen, siblings, "unread")}
        pick["runnable"] = [s for s in pick["runnable"] if s["id"] not in unclear]
        pick["stage"] = pick["runnable"][0] if pick["runnable"] else None
        pick["gated"] += [{"id": k, "gate": "human", "known": True, "unclear": v} for k, v in unclear.items()]
        critical = {"default_branch": frozen["default_branch"], "commit": frozen["commit"],
                    "patterns": len(frozen["entries"]),
                    "unclear": [{"id": k, "why": v} for k, v in unclear.items()]}
        try:
            entries, _ = rt.check(source.read(rt.FILE), state_dir(repo, branch) / rt.RECORD)
            tools, extra = {"commands": [e["command"] for e in entries], "problem": None}, rt.rules(entries)
        except rt.ToolsError as e:
            tools = {"commands": [], "problem": str(e)}
    conf = settings(dict(os.environ))
    if to_end:
        conf = {**to_end_conf(conf), "tools": extra}
    at = time.time()
    usage = {w: current(r, at) for w, r in seed_readings(args).items()}
    out = {"plan_branch": branch, "gated": pick["gated"], "waiting": pick["waiting"],
           "complete": pick["complete"], "runnable": pick["runnable"],
           "start_together": [], "stage": None, "command": None, "usage_gate": None,
           "usage_warning": ul.weekly_warning(usage.get("weekly")),
           "resources": None, "events_file": (state_dir(repo, branch) / EVENTS_FILE).as_posix(),
           "run_to_end": to_end, "notice": AWAKE_NOTICE if to_end else None, "critical": critical,
           "tools": tools}
    if pick["stage"]:
        out["stage"] = pick["stage"]
        out["command"] = stage_command([conf["launcher"]], pick["stage"],
                                       {**conf, "slug": branch.removeprefix("plan-")})
        holding = [w for w in WINDOWS if ul.holds_alone(w, percent_of(usage.get(w)), None, None)]
        hold = bool(holding)
        out["usage_gate"] = {"hold": hold, "line": gate_line(pick["stage"]["id"], usage, {}, holding)}
        free = free_memory_mb()
        out["resources"] = {"free_mb": None if free is None else round(free),
                            "max_parallel": conf["max_parallel"], "from": conf["max_parallel_from"]}
        together: list[dict] = []
        while not hold:  # nothing is measured before the run, so the ramp-up's opening step
            stage = next_to_start(pick["runnable"], together)
            if (stage is None
                    or not all(ul.allows_beside(w, percent_of(usage.get(w)), None,
                                                [None] * (len(together) + 1), len(together)) for w in WINDOWS)
                    or not room_allows(free, len(together), conf["max_parallel"])):
                break
            together.append(stage)
        out["start_together"] = [s["id"] for s in together]
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


LOGIN_LINES = {
    "session": "ready · stage sessions are logged in",
    "launcher": "ready · CLAUDE_STAGE_LAUNCHER supplies the login",
    "user-scope": (f"ready · stage sessions are not logged in as they stand, but the {TOKEN_VAR} "
                   "saved in your Windows user environment logs them in: the driver reads it "
                   "into the stage sessions' environment only, and never prints or writes it"),
}


WATCH_INTERVAL_SECONDS = 60
WATCH_TIMEOUT_MINUTES = 360


def watch_plan(source: PlanSource, interval: float, timeout: float,
               clock=time.time, sleep=time.sleep) -> tuple[str, str]:
    """Wait for a person's stage to end: (reason, message).

    The baseline is the plan as pushed when the wait starts. Stages open then
    (`todo` or `doing`) are watched; the wait ends when one is `done` or
    `skipped` (reason `done`) or blocked (`blocked`), or after `timeout`
    seconds (`timeout`). A row moving from `todo` to `doing` is a person
    starting a card, not an end. A failed fetch or read is tried again at the
    next poll.
    """
    def read() -> dict[str, str]:
        stages, ledger_rows, blocked = source.load()
        status = {s["id"]: ledger_rows.get(s["id"], {}).get("status", "todo") for s in stages}
        for sid in blocked:
            if sid in status and status[sid] not in CLOSED:
                status[sid] = "blocked"
        return status

    try:
        source.refresh()
    except GitTimeout:
        pass
    base = read()
    if all(v in CLOSED for v in base.values()):
        return "complete", "every stage is done or skipped"
    watched = sorted(sid for sid, v in base.items() if v in ("todo", "doing"))
    if not watched:
        return "nothing-to-watch", "every open stage is blocked, so there is nothing to wait for"
    until = clock() + timeout
    while clock() < until:
        sleep(min(interval, max(until - clock(), 0)))
        try:
            source.refresh()
            now_ = read()
        except (GitTimeout, PlanError):
            continue
        closed = [sid for sid in watched if now_.get(sid) in CLOSED]
        blocked_now = [sid for sid in watched if now_.get(sid) == "blocked"]
        if closed or blocked_now:
            parts = ([f"{', '.join(closed)} done"] if closed else []) + \
                    ([f"{', '.join(blocked_now)} blocked"] if blocked_now else [])
            return ("done" if closed else "blocked"), "; ".join(parts)
    return "timeout", f"no stage ended in {timeout / 60:g} min; watching again is safe"


def cmd_watch(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    branch = current_branch(repo)
    refused = refuse_branch(repo, branch)
    if refused:
        raise PlanError(refused[1])
    reason, message = watch_plan(PlanSource(repo, branch), args.interval, args.timeout_minutes * 60)
    print(f"WATCH: {reason} \u00b7 {message}")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    """The token-format scan (D-16) over files: one pass/fail line, naming
    only the file and the format on a failure, never the text."""
    found = []
    for name in args.files:
        try:
            text = Path(name).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            print(f"token-scan: fail · {name} could not be read ({e.strerror})")
            return 1
        found += [f"{name}: {fmt}" for fmt in token_hits(text)]
    if found:
        print("token-scan: fail · " + "; ".join(found))
        return 1
    print(f"token-scan: pass · {len(args.files)} file{'s' if len(args.files) != 1 else ''}, no token format found")
    return 0


def cmd_login(args: argparse.Namespace) -> int:
    env = dict(os.environ)
    problem, _launcher, _env, login = check_launcher(settings(env), env)
    if problem:
        print(f"LOGIN: {problem[0]} · {problem[1]}")
        return 1
    print(f"LOGIN: {login} · {LOGIN_LINES[login]}")
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    """Leave the running driver a request to stop; never touches a stage session."""
    repo = Path(args.repo).resolve()
    folder = state_dir(repo, current_branch(repo))
    state = read_json(folder / "status.json") or {}
    age = heartbeat_age(state)
    if state.get("state") != "running" or age is None or age >= STALE_SECONDS:
        print("No driver is running for this plan, so there is nothing to stop.")
        return 1
    (folder / STOP_FILE).write_text(now() + "\n", encoding="utf-8")
    flying = [r["id"] for r in recorded_sessions(state)]
    print("Stop requested: nothing new starts; "
          + (f"{', '.join(flying)} {'run' if len(flying) > 1 else 'runs'} to the end first, then " if flying else "")
          + f"the driver ends with `STATUS: {STOP_REQUESTED}`.")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    path = state_dir(repo, current_branch(repo)) / "status.json"
    state = read_json(path)
    if state is None:
        print(f"No run recorded for this plan ({path}).")
        return 0
    age = heartbeat_age(state)
    gone = state.get("state") == "running" and (age is None or age >= STALE_SECONDS)
    if gone:
        since = f"{age / 60:.0f} min ago" if age is not None else "at an unreadable time"
        lines = [f"Driver gone · the status file still reads running, but it was last updated "
                 f"{state.get('updated')} ({since}): the driver crashed or was stopped without a "
                 f"STATUS line, so nothing is running these stages · started {state.get('started')}"]
    else:
        lines = [f"Driver {state.get('state')} · started {state.get('started')} · updated {state.get('updated')}"]
        if state.get("state") == "running" and (path.parent / STOP_FILE).exists():
            lines.append("  stop requested: nothing new starts; the driver ends once the stages in flight have")
    for s in state.get("stages", []):
        lines.append(f"  {s['id']}: {s.get('outcome')} · model {s['model']}, effort {s['effort']} · "
                     f"{s['started']} → {s.get('finished')}" + (f" ·{where_text(s)}" if s.get("repo") else ""))
    waiting = state.get("waiting")
    legacy = state.get("current")  # a status file from before stages ran side by side
    if not waiting and isinstance(legacy, dict) and legacy.get("waiting"):
        waiting = {"ids": [legacy["id"]], "why": legacy["waiting"], "until": legacy.get("until")}
    if waiting:
        why = "the usage gate held it" if waiting["why"] == "gate" else "it hit the usage limit"
        then = "; it starts then" if state.get("state") == "running" and not gone else ", when the driver stopped"
        lines.append(f"  {', '.join(waiting['ids'])}: waiting until {waiting['until']} ({why}){then}")
    for cur in recorded_sessions(state):
        lines.append(f"  {cur['id']}: {'running' if not gone else 'was running'} since {cur['started']} · "
                     f"model {cur['model']}, effort {cur['effort']}"
                     + (f" ·{where_text(cur)}" if cur.get("repo") else ""))
        if cur.get("pid"):
            alive = pid_alive(cur["pid"])
            lines.append(f"  {cur['id']}'s session, process {cur['pid']}: "
                         + ("still running" if alive else "no longer running")
                         + f" · log {cur.get('log')}")
    gate = (state.get("usage") or {}).get("gate")
    if gate:
        lines.append(f"  last {gate}")
    for note in ("warning", "seed_note"):
        if (state.get("usage") or {}).get(note):
            lines.append(f"  {state['usage'][note]}")
    room = (state.get("resources") or {}).get("line")
    if room:
        lines.append(f"  last {room}")
    if state.get("line"):
        lines.append(state["line"])
    print("\n".join(lines))
    return 0


def cmd_close_gate(args: argparse.Namespace) -> int:
    """Print `close_gate()`'s verdict as JSON; with `--apply`, carry a
    partial close's rows over: the parked entries through `parked.py
    append` first (nothing else is written when it refuses), then the
    ledger rows. Exit 0 close or partial, 1 refused, 2 a failure."""
    plan_dir = Path(args.repo) / PLAN_DIR
    read = lambda name: (plan_dir / name).read_text(encoding="utf-8") if (plan_dir / name).is_file() else ""
    plan_text, ledger_text = read("PLAN.md"), read("LEDGER.md")
    if not plan_text or not ledger_text:
        raise PlanError(f"{plan_dir} has no PLAN.md or LEDGER.md")
    gate = close_gate(plan_text, ledger_text, read("BLOCKED.md"))
    if args.apply:
        if gate["verdict"] != "partial":
            print(json.dumps(gate, indent=2))
            print(f"plan_run_local.py: nothing to carry over: the verdict is {gate['verdict']}", file=sys.stderr)
            return 1 if gate["verdict"] == "refused" else 2
        day = args.date or datetime.now().strftime("%Y-%m-%d")
        entries = parked_entries(gate, index_files(plan_text), day)
        parked = plan_dir / "parked.py"
        if not parked.is_file():
            parked = Path(__file__).resolve().parent / "parked.py"
        done = subprocess.run([sys.executable, str(parked), "append", "--plan-dir", str(plan_dir),
                               "--file", "-"], check=False, input=entries, capture_output=True, text=True,
                              encoding="utf-8")
        if done.returncode != 0:
            print(json.dumps(gate, indent=2))
            print(f"plan_run_local.py: parked.py append refused, nothing written: "
                  f"{(done.stderr or done.stdout).strip()}", file=sys.stderr)
            return 2
        (plan_dir / "LEDGER.md").write_bytes(carry_rows(ledger_text, gate, day).encode("utf-8"))
        gate["applied"] = {"parked": gate["to_carry"], "skipped": gate["to_carry"], "date": day}
    print(json.dumps(gate, indent=2))
    return 1 if gate["verdict"] == "refused" else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="plan_run_local.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    login = sub.add_parser("login", help="check the launcher and the stage sessions' login; runs nothing")
    login.set_defaults(fn=cmd_login)
    scan = sub.add_parser("scan", help="scan files for token formats (D-16): one pass/fail line; exit 1 on a find")
    scan.add_argument("files", nargs="+", help="the files to scan: a queue file, a notes block, a PR body")
    scan.set_defaults(fn=cmd_scan)
    tools = sub.add_parser("tools", help="show the plan's extra commands (.plan/RUN-TOOLS.md) and their approval id")
    tools.add_argument("--repo", default=".", help="the clone")
    tools.add_argument("--plan-branch", metavar="plan-<slug>",
                       help="the plan's branch, when it is not checked out yet (bootstrap)")
    tools.add_argument("--approve", metavar="ID",
                       help="record a person's yes to the list shown with this id; never run without that yes")
    tools.set_defaults(fn=cmd_tools)
    for name, fn, help_ in (("run", cmd_run, "run stages until a person is needed"),
                            ("next", cmd_next, "say what run would start; runs nothing"),
                            ("status", cmd_status, "print the status file"),
                            ("stop", cmd_stop, "ask the running driver to stop after the stages in flight"),
                            ("watch", cmd_watch, "wait while a person runs the gated stages; one WATCH: line")):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("--repo", default=".", help="the clone, on the plan branch")
        sp.set_defaults(fn=fn)
        if name in ("run", "next"):
            sp.add_argument("--usage-percent", type=float, metavar="P",
                            help="the 5-hour limit's share used now, 0-100 (the desktop app's usage card)")
            sp.add_argument("--usage-resets-at", metavar="TIME",
                            help="when that window resets: ISO 8601 or epoch seconds")
            sp.add_argument("--usage-weekly-percent", type=float, metavar="P",
                            help="the weekly (all models) limit's share used now, 0-100")
            sp.add_argument("--usage-weekly-resets-at", metavar="TIME",
                            help="when the weekly window resets: ISO 8601 or epoch seconds")
        if name == "watch":
            sp.add_argument("--interval", type=float, default=WATCH_INTERVAL_SECONDS, metavar="SECONDS",
                            help="seconds between polls of the pushed plan")
            sp.add_argument("--timeout-minutes", type=float, default=WATCH_TIMEOUT_MINUTES, metavar="MIN",
                            help="end the wait after this long with `WATCH: timeout`")
        if name == "run":
            sp.add_argument("--resume", metavar="S<N>", action="append", nargs="?", const="",
                            help="run this stage first: a `doing` row whose PR was merged outside "
                                 "the run, which the stage's preflight records `done`. Repeat it, "
                                 "or separate ids with commas, for several. Under `run: to-end` it "
                                 "may be given bare, and every stage an earlier run left in flight "
                                 "and that it does not name is set aside as a blocker")
            sp.add_argument("--ignore-usage-gate", action="store_true",
                            help="start stages the usage gate would hold; the final STATUS line "
                                 "names them. The machine's room still applies")
    gate = sub.add_parser("close-gate", help="/plan-close's completion gate: close, partial or refused")
    gate.add_argument("--repo", default=".", help="the clone, on the plan branch")
    gate.add_argument("--apply", action="store_true",
                      help="carry a partial close's rows over: a parked entry each, then the row skipped")
    gate.add_argument("--date", metavar="YYYY-MM-DD", help="the date written on the rows and entries")
    gate.set_defaults(fn=cmd_close_gate)
    return p


def main(argv: list[str] | None = None) -> int:
    # The STATUS line carries `·`; a Windows console code page would mangle it.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (PlanError, OSError) as e:
        print(f"plan_run_local.py: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

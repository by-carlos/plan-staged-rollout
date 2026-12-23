#!/usr/bin/env python3
"""Runaway-spend circuit breaker, and the one-line run record it leaves behind.

Two jobs, deliberately kept in a script rather than in skill prose:

  check  Read *this* session's own transcript, total the current context, and
         say whether it has blown a generous budget for the declared scope.
         First, it reads the account's usage (the `--usage-*` flags, else the
         file `PSR_USAGE_FILE` names) and says when the stage should wrap up
         before a usage limit; the rules live in `usage_limits.py`.
  log    Append one NDJSON row describing how the run went.
  tally  Append one NDJSON row for a create-issue run: what the gap review
         produced and whether it changed the tickets, summed over the run's
         drafts. Same log, same switch.
  usage  Print this session's actuals -- wall-clock span and summed tokens,
         subagents included -- and the `Actuals:` line a stage's ledger notes
         carry; `--session <id>` measures another session's transcript.
         Reads only; never gated by `CLAUDE_EFFORT_LOG`.
  report Summarize the log's work-issue rows for calibrating effort tiers.
         Reads `--log <path>` (default: `CLAUDE_EFFORT_LOG`) and never
         writes. Prints one Markdown table grouped by the effort the run
         worked at (`actual_effort`, with `estimated_tier` beside it), then
         one per board field found under the rows' `board`, no field name
         assumed. Each group gives its row count, outcomes, total and median
         active minutes, tokens (every kind summed) and the raw operator
         message and dialog counts. A row missing the grouped field joins an
         `unlogged` group. `--min-rows N` leaves out smaller groups; without
         it every group is shown. Judging a tier stays with the reader.

Why a script. A skill could in principle instruct the model to do the same
arithmetic inline, but the session that most needs this check is the one that
has already lost the thread — exactly the session least likely to do careful
bookkeeping. The measurement has to work without the model's cooperation, so
it reads a file and returns a number.

Why the transcript and not a usage tool. `CLAUDE_CODE_SESSION_ID` is always in
the environment and Claude Code always writes `<id>.jsonl` under some
`projects/` directory, so this works identically in an attended desktop session
and an unattended cloud run. A host-provided usage tool does not: it may be
absent from the very unattended runs this exists to stop. Note that the two do
not agree to the token -- they sample at different moments and may account
differently -- so a budget is only meaningful in the unit that `check` reports.

This is a BREAKER, not a classifier. The budgets carry 2-3x headroom over a
healthy run: blowing one means something has gone wrong, not that the work was
merely chunky. Nothing here tries to decide whether a model tier was correct --
that judgement needs many rows and belongs to whatever reads the log later.

Invoke as `python3 <path>/effortlog.py <subcommand> ...` -- one native command
that behaves identically in PowerShell 5.1, pwsh and git-bash.

Logging is opt-in and silent when off: with `CLAUDE_EFFORT_LOG` unset, `log`
writes nothing and still exits 0. A plugin distributed to other people must
not start appending files to their home directory because it was installed.

Exit codes
----------
  check   0 under budget, 3 over budget (the trip), 4 wrap up before a usage
          limit (wins over 3 and over a failed measurement), 2 usage/IO failure
  log     0 written or deliberately skipped, 2 usage/IO failure
  tally   0 written or deliberately skipped, 2 usage/IO failure
  usage   0 printed, 2 no session id, transcript or usage
  report  0 printed (an empty log included), 2 no log named, or it cannot be read
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import usage_limits as ul  # noqa: E402

# Generous by design -- see the module docstring. Units are the context total
# that `check` reports, which is NOT interchangeable with a host usage tool's
# figure. Starting values, expected to be revised once the log has rows.
BUDGETS = {
    "XS": 150_000,
    "S": 250_000,
    "M": 400_000,
    "L": 600_000,
    "XL": 800_000,
}
DEFAULT_BUDGET = 400_000  # scopes with no declared size (e.g. a plan stage)

CONTEXT_KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def fail(message: str) -> "int":
    print(f"effortlog: {message}", file=sys.stderr)
    return 2


def session_id() -> str | None:
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def is_attended() -> bool:
    """Whether a human is watching. The harness states this outright.

    Absent means unattended: the safe reading, since a cloud run that lost the
    variable should still be stopped rather than left to burn.
    """
    return os.environ.get("CLAUDE_CODE_SESSION_ATTENDED", "") == "1"


def profile_roots() -> list[Path]:
    """`~/.claude` plus every `~/.claude-*` profile that holds transcripts."""
    home = Path.home()
    roots = []
    for candidate in [home / ".claude"] + sorted(home.glob(".claude-*")):
        projects = candidate / "projects"
        if projects.is_dir():
            roots.append(projects)
    return roots


def find_transcript(sid: str) -> Path | None:
    """Locate `<sid>.jsonl` by search rather than by rebuilding the slug.

    The project directory name is a mangled form of the working directory, and
    re-deriving that mangling here would be a second implementation of someone
    else's rule -- one that breaks silently the day it changes.
    """
    for projects in profile_roots():
        for path in projects.glob(f"*/{sid}.jsonl"):
            return path
        direct = projects / f"{sid}.jsonl"
        if direct.is_file():
            return direct
    return None


def read_transcript(transcript: Path) -> tuple[int | None, str | None]:
    """Context total and model name, as of the last assistant turn with usage.

    Deliberately the LAST turn's figure, not a sum across turns: context is a
    working-set size, and summing would double-count every cached read.

    The model is taken from the same row rather than from the environment,
    which carries no model variable -- and reading it here means the caller
    cannot misreport what it was actually running on.
    """
    latest_usage = None
    latest_model = None
    with transcript.open(encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") != "assistant":
                continue
            message = row.get("message") or {}
            usage = message.get("usage") or {}
            if usage:
                latest_usage = usage
                latest_model = message.get("model") or latest_model
    if latest_usage is None:
        return None, latest_model
    total = sum(int(latest_usage.get(key, 0) or 0) for key in CONTEXT_KEYS)
    return total, latest_model


def measure_subagents() -> int | None:
    """Summed context of this session's subagents, or None when it had none.

    Claude Code writes each subagent's transcript under `<sid>/subagents/`
    beside the session's own `<sid>.jsonl`. Each one contributes its last
    turn's figure -- the same unit `read_transcript` reports -- so a bootstrap
    row can carry its review lenses' share without the model adding it up.
    """
    sid = session_id()
    if not sid:
        return None
    transcript = find_transcript(sid)
    if transcript is None:
        return None
    totals = []
    for path in sorted((transcript.parent / sid / "subagents").glob("*.jsonl")):
        total, _ = read_transcript(path)
        if total is not None:
            totals.append(total)
    return sum(totals) if totals else None


USAGE_KEYS = {
    "in": "input_tokens",
    "out": "output_tokens",
    "cache_read": "cache_read_input_tokens",
    "cache_write": "cache_creation_input_tokens",
}


def sum_usage(transcript: Path) -> dict:
    """Running token totals, first and last timestamp of one transcript.

    Unlike `read_transcript`, this is a SUM: it answers "what did this run
    spend", not "how big is the context now". Streaming writes one assistant
    message as several lines that repeat the same usage, so each message id is
    counted once -- summing lines would double or triple the figure.
    """
    tokens = {name: 0 for name in USAGE_KEYS}
    seen: set[str] = set()
    first = last = None
    with transcript.open(encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            stamp = row.get("timestamp")
            if isinstance(stamp, str):
                first = first or stamp
                last = stamp
            if row.get("type") != "assistant":
                continue
            message = row.get("message") or {}
            usage = message.get("usage") or {}
            if not usage:
                continue
            key = message.get("id") or row.get("uuid")
            if key in seen:
                continue
            if key:
                seen.add(key)
            for name, field in USAGE_KEYS.items():
                tokens[name] += int(usage.get(field, 0) or 0)
    return {"start": first, "finish": last, "tokens": tokens}


def parse_stamp(stamp: str | None) -> datetime | None:
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None


# Active time sums the gaps between consecutive transcript events, each gap
# capped here, so a long wait on CI or on the operator counts as at most this
# much work. 5 minutes is a starting value with no measured basis; revise it
# once logged rows can be compared with how long runs really took.
ACTIVE_GAP_CAP_SECONDS = 5 * 60

# The tool that puts a question dialog in front of the operator.
DIALOG_TOOL = "AskUserQuestion"


def row_text(content) -> str | None:
    """A user row's text, or None when it carries a tool result."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return None
    return " ".join(
        b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
    )


def looks_typed(text: str) -> bool:
    """Fallback for transcripts that predate the `origin` field: harness-written
    rows open with a tag (`<task-notification>`, `<local-command-stdout>`,
    `<command-name>` for a built-in such as /compact) or an interruption
    marker. A typed skill command opens with `<command-message>` and counts,
    as it does where `origin` exists. Approximate: a prompt another session
    started this one with also counts here."""
    text = text.lstrip()
    if text.startswith("<command-message>"):
        return True
    return not text.startswith("<") and not text.startswith("[Request interrupted")


def read_activity(transcript: Path) -> dict:
    """Active minutes, operator messages and dialogs in one transcript.

    An operator message is a user row the operator wrote: never a tool result,
    a skill or reminder injected as `isMeta`, or a compaction summary. Where
    the transcript carries `origin` on its user rows (newer Claude Code), the
    rule is exact: `origin.kind == "human"`; background-task notifications and
    messages from other sessions carry other kinds. Older transcripts fall back
    to `looks_typed`. The opening request counts, so a run nobody stepped into
    reads 1.

    A dialog is one `AskUserQuestion` call, counted once per tool-use id since
    streaming can repeat a message across lines.
    """
    active = 0.0
    previous = None
    dialogs: set[str] = set()
    by_origin = fallback = 0
    origin_seen = False
    with transcript.open(encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            stamp = parse_stamp(row.get("timestamp")) if isinstance(row.get("timestamp"), str) else None
            if stamp is not None:
                if previous is not None:
                    gap = (stamp - previous).total_seconds()
                    active += min(max(gap, 0.0), ACTIVE_GAP_CAP_SECONDS)
                previous = stamp
            message = row.get("message") or {}
            if row.get("type") == "assistant":
                for block in message.get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "tool_use" \
                            and block.get("name") == DIALOG_TOOL:
                        dialogs.add(block.get("id") or f"{row.get('uuid')}:{len(dialogs)}")
                continue
            if row.get("type") != "user" or row.get("isMeta") or row.get("isCompactSummary") \
                    or row.get("toolUseResult"):
                continue
            text = row_text(message.get("content"))
            if text is None:
                continue
            origin = row.get("origin")
            if isinstance(origin, dict):
                origin_seen = True
                by_origin += origin.get("kind") == "human"
            fallback += looks_typed(text)
    return {
        "active_minutes": round(active / 60) if previous is not None else None,
        "operator_messages": by_origin if origin_seen else fallback,
        "dialogs": len(dialogs),
    }


def measure_usage(sid: str | None = None) -> dict:
    """A session's actuals: wall-clock span and tokens, subagents included.

    `sid` defaults to this session. The span runs from the transcript's first
    timestamp to its last, so it includes any time spent waiting on the user
    -- an estimate leaves that out, and a reader comparing the two should
    know it. `active_minutes` is the same span with each idle gap capped
    (`ACTIVE_GAP_CAP_SECONDS`); it and the operator message and dialog counts
    come from the session's own transcript only, since subagents run inside
    its time and never talk to the operator.
    """
    sid = sid or session_id()
    if not sid:
        raise RuntimeError("CLAUDE_CODE_SESSION_ID is not set")
    transcript = find_transcript(sid)
    if transcript is None:
        raise RuntimeError(f"no transcript found for session {sid}")
    main = sum_usage(transcript)
    subagents = sorted((transcript.parent / sid / "subagents").glob("*.jsonl"))
    tokens = dict(main["tokens"])
    for path in subagents:
        for name, value in sum_usage(path)["tokens"].items():
            tokens[name] += value
    start, finish = parse_stamp(main["start"]), parse_stamp(main["finish"])
    minutes = round((finish - start).total_seconds() / 60) if start and finish else None
    activity = read_activity(transcript)
    return {
        "start": main["start"],
        "finish": main["finish"],
        "elapsed_minutes": minutes,
        "active_minutes": activity["active_minutes"],
        "operator_messages": activity["operator_messages"],
        "dialogs": activity["dialogs"],
        "tokens": tokens,
        "subagents": len(subagents),
        "session_id": sid,
    }


def actuals_line(usage: dict) -> str:
    """The one line `/stage-run` pastes into a ledger notes block.

    Fixed shape, raw integers: `estimates.py report` parses it back, so a
    rounded "3.6k" here would be a number nobody can add up later.
    """
    t = usage["tokens"]
    return (
        f"Actuals: {usage['start']} → {usage['finish']} · "
        f"{usage['elapsed_minutes']} min · "
        f"tokens in={t['in']} out={t['out']} cache_read={t['cache_read']} "
        f"cache_write={t['cache_write']} · subagents={usage['subagents']}"
    )


def cmd_usage(args: argparse.Namespace) -> int:
    try:
        usage = measure_usage(args.session)
    except RuntimeError as exc:
        return fail(str(exc))
    usage["line"] = actuals_line(usage)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(usage, indent=2, ensure_ascii=False))
    return 0


def measure() -> tuple[int, str | None]:
    sid = session_id()
    if not sid:
        raise RuntimeError("CLAUDE_CODE_SESSION_ID is not set")
    transcript = find_transcript(sid)
    if transcript is None:
        raise RuntimeError(f"no transcript found for session {sid}")
    total, model = read_transcript(transcript)
    if total is None:
        raise RuntimeError(f"no assistant usage recorded yet in {transcript}")
    return total, model


USAGE_FLAGS = (("five_hour", "usage_5h", "resets_5h", "--usage-5h", "--resets-5h"),
               ("weekly", "usage_weekly", "resets_weekly", "--usage-weekly", "--resets-weekly"))


def usage_readings(args: argparse.Namespace) -> dict | str:
    """The readings to check: from the flags when any is given, else from
    `PSR_USAGE_FILE`. A string is a usage error. None at all under
    `PSR_IGNORE_USAGE`, which the driver sets for `--ignore-usage-gate`."""
    if os.environ.get("PSR_IGNORE_USAGE"):
        return {}
    readings, given = {}, False
    for window, pct_attr, reset_attr, pct_flag, reset_flag in USAGE_FLAGS:
        pct, reset = getattr(args, pct_attr), getattr(args, reset_attr)
        if pct is None and reset is None:
            continue
        given = True
        if pct is None or reset is None:
            return f"{pct_flag} and {reset_flag} go together"
        try:
            readings[window] = {"percent": pct, "resets_at": ul.parse_time(reset)}
        except ValueError:
            return f"{reset_flag}: not a time: {reset!r}"
    if given:
        return readings
    path = os.environ.get("PSR_USAGE_FILE")
    return ul.read_usage(Path(path)) if path else {}


def usage_verdict(readings: dict) -> bool:
    """Print the usage lines; True when the stage should wrap up."""
    now = datetime.now(timezone.utc).timestamp()
    warning = ul.weekly_warning(ul.current(readings.get("weekly"), now))
    if warning:
        print(f"usage: warning {warning}")
    wrap = ul.wrap_check(readings, now)
    if wrap is None:
        return False
    marker = os.environ.get("PSR_WRAP_FILE")
    if marker:
        action = "end"  # the runner does the waiting
        try:
            Path(marker).write_text(json.dumps(wrap), encoding="utf-8")
        except OSError as exc:
            print(f"effortlog: could not write the wrap marker {marker}: {exc}", file=sys.stderr)
    elif ul.can_wait(wrap["resets_at"], now, ul.max_wait_seconds(os.environ)):
        action = "wait"
    else:
        action = "end"
    until = ("unknown" if wrap["resets_at"] is None else
             datetime.fromtimestamp(wrap["resets_at"], timezone.utc).isoformat(timespec="seconds"))
    print(f"usage: {wrap['line']} action={action} until={until}")
    return True


def cmd_check(args: argparse.Namespace) -> int:
    readings = usage_readings(args)
    if isinstance(readings, str):
        return fail(readings)
    if usage_verdict(readings):
        return 4
    try:
        total, _ = measure()
    except RuntimeError as exc:
        return fail(str(exc))

    if args.budget is not None:
        budget = args.budget
    elif args.size:
        budget = BUDGETS.get(args.size.upper(), DEFAULT_BUDGET)
    else:
        budget = DEFAULT_BUDGET

    over = total > budget
    print(
        f"context={total} budget={budget} "
        f"attended={'yes' if is_attended() else 'no'} "
        f"verdict={'OVER' if over else 'ok'}"
    )
    if over:
        action = "warn and continue" if is_attended() else "STOP and report"
        print(f"effortlog: over budget -- {action}", file=sys.stderr)
        return 3
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    destination = os.environ.get("CLAUDE_EFFORT_LOG")
    if not destination:
        print("effortlog: CLAUDE_EFFORT_LOG unset, nothing logged")
        return 0

    try:
        total, model = measure()
    except RuntimeError:
        # A record without a measurement still beats no record at all.
        total, model = None, None
    try:
        usage = measure_usage()
    except (RuntimeError, OSError):
        usage = {}

    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": args.source,
        "repo": args.repo,
        "target": args.target,
        "estimated_tier": args.estimated_tier,
        "actual_model": args.model or model,
        # The caller's captured effort wins: by log time a run may have
        # lowered the session's effort for its close.
        "actual_effort": args.effort or os.environ.get("CLAUDE_EFFORT"),
        "size": args.size,
        "estimate": args.estimate,
        "estimate_scale": args.estimate_scale,
        "board": dict(args.board_field) if args.board_field else None,
        "elapsed_minutes": usage.get("elapsed_minutes"),
        "active_minutes": usage.get("active_minutes"),
        "operator_messages": usage.get("operator_messages"),
        "dialogs": usage.get("dialogs"),
        "tokens": usage.get("tokens"),
        "context_tokens": total,
        "subagent_tokens": measure_subagents(),
        "tripped": bool(args.tripped),
        "attended": is_attended(),
        "outcome": args.outcome,
        "note": args.note,
        "session_id": session_id(),
    }

    return append_row(Path(destination), row)


def append_row(path: Path, row: dict) -> int:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")
    except OSError as exc:
        return fail(f"could not append to {path}: {exc}")

    print(f"effortlog: appended to {path}")
    return 0


def read_json(path: Path) -> dict | None:
    """The file's object, or None when it does not exist. A file that exists
    but cannot be read raises, so a corrupt run record is reported, not hidden."""
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} is not a JSON object")
    return data


def project_of(draft: dict | None) -> str | None:
    """`owner/repo` for GitHub, `site/KEY` for Jira, from the draft's target."""
    target = (draft or {}).get("target") or {}
    if target.get("repo"):
        return target["repo"]
    if target.get("project"):
        return "/".join(part for part in (target.get("site"), target["project"]) if part)
    return None


def read_draft_run(work: Path) -> tuple[dict | None, dict | None, dict | None]:
    """One draft's work folder: the draft, its review and its recorded skip."""
    return (
        read_json(work / "draft.json"),
        read_json(work / "review-filtered.json"),
        read_json(work / "review-skipped.json"),
    )


def joined(values, separator: str = ", ") -> str | None:
    """The distinct non-empty values in first-seen order, or None."""
    return separator.join(dict.fromkeys(value for value in values if value)) or None


def cmd_tally(args: argparse.Namespace) -> int:
    destination = os.environ.get("CLAUDE_EFFORT_LOG")
    if not destination:
        print("effortlog: CLAUDE_EFFORT_LOG unset, nothing logged")
        return 0

    drafts = []
    for folder in args.work:
        work = Path(folder)
        try:
            drafts.append(read_draft_run(work))
        except (OSError, ValueError) as exc:
            return fail(f"could not read the run folder {work}: {exc}")

    reviews = [filtered for _, filtered, _ in drafts if filtered is not None]
    skips = [skipped for _, _, skipped in drafts if skipped is not None]
    questions = [q for review in reviews for q in review.get("questions") or []]
    nits = sum(len(review.get("nits") or []) for review in reviews)
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "create-issue",
        "project": joined(project_of(draft) for draft, _, _ in drafts),
        "ticket": joined(args.ticket or []) or "not posted",
        "review": "ran" if reviews else "skipped" if skips else "none",
        "skip_reason": joined((skipped.get("reason") for skipped in skips), "; "),
        "blockers": sum(int(review.get("blockers") or 0) for review in reviews),
        "gaps": sum(1 for q in questions if q.get("severity") == "gap"),
        "questions_asked": len(questions) if args.asked is None else args.asked,
        "nits_applied": nits,
        "gaps_dropped": sum(len(review.get("gaps_dropped") or []) for review in reviews),
        "gate": args.gate,
        "changed_text": bool(nits) or bool(args.answers_edited),
        "session_id": session_id(),
    }
    return append_row(Path(destination), row)


# The group a row joins when it lacks the field being grouped on.
UNLOGGED = "unlogged"


def read_log(path: Path) -> tuple[list[dict], int]:
    """Every object row in the log, and how many lines could not be read.

    Opened for reading only: `report` must leave the log byte-identical.
    """
    rows: list[dict] = []
    skipped = 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                skipped += 1
                continue
            if isinstance(row, dict):
                rows.append(row)
            else:
                skipped += 1
    return rows, skipped


def group_key(value) -> str:
    """A row's group under one field: its value as text, or `unlogged`."""
    if value is None or value == "":
        return UNLOGGED
    return str(value)


def counts_text(values) -> str:
    """`a 3, b 1`: each distinct value with its count, most frequent first."""
    tally: dict[str, int] = {}
    for value in values:
        key = group_key(value)
        tally[key] = tally.get(key, 0) + 1
    ordered = sorted(tally.items(), key=lambda item: (-item[1], item[0] == UNLOGGED, item[0]))
    return ", ".join(f"{name} {count}" for name, count in ordered)


def number_text(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.1f}"
    return str(int(value))


def numbers(rows: list[dict], key: str) -> list[int | float]:
    """The row values under `key` that are numbers; a missing one is left out."""
    return [row[key] for row in rows
            if isinstance(row.get(key), (int, float)) and not isinstance(row.get(key), bool)]


def row_tokens(row: dict) -> int | None:
    """The row's tokens, every kind summed, or None when it logged none."""
    tokens = row.get("tokens")
    if not isinstance(tokens, dict):
        return None
    values = [v for v in tokens.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return int(sum(values)) if values else None


def group_line(name: str, rows: list[dict]) -> str:
    """One table row: a group's count, outcomes, time, cost and operator load."""
    active = numbers(rows, "active_minutes")
    tokens = [t for t in (row_tokens(row) for row in rows) if t is not None]
    messages = numbers(rows, "operator_messages")
    dialogs = numbers(rows, "dialogs")
    cells = [
        name,
        str(len(rows)),
        counts_text(row.get("estimated_tier") for row in rows),
        counts_text(row.get("outcome") for row in rows),
        number_text(sum(active)) if active else "-",
        number_text(statistics.median(active)) if active else "-",
        number_text(sum(tokens)) if tokens else "-",
        number_text(sum(messages)) if messages else "-",
        number_text(sum(dialogs)) if dialogs else "-",
    ]
    return "| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |"


REPORT_HEADER = (
    "| group | rows | estimated tier | outcomes | active min total | active min median "
    "| tokens | operator messages | dialogs |\n"
    "|---|---:|---|---|---:|---:|---:|---:|---:|"
)


def report_section(title: str, groups: dict[str, list[dict]], min_rows: int | None) -> list[str]:
    """A titled table, one line per group, `unlogged` last; with `min_rows`,
    a group with fewer rows is left out and the count of those is said."""
    shown = {name: rows for name, rows in groups.items()
             if min_rows is None or len(rows) >= min_rows}
    order = sorted(shown, key=lambda name: (name == UNLOGGED, name))
    lines = [f"## {title}", ""]
    if order:
        lines.append(REPORT_HEADER)
        lines.extend(group_line(name, shown[name]) for name in order)
    else:
        lines.append("No group has enough rows.")
    hidden = len(groups) - len(shown)
    if hidden:
        lines.extend(["", f"{hidden} group(s) with fewer than {min_rows} rows left out."])
    lines.append("")
    return lines


def cmd_report(args: argparse.Namespace) -> int:
    source = args.log or os.environ.get("CLAUDE_EFFORT_LOG")
    if not source:
        return fail("no log to read: pass --log or set CLAUDE_EFFORT_LOG")
    if args.min_rows is not None and args.min_rows < 1:
        return fail("--min-rows must be 1 or more")
    path = Path(source)
    try:
        rows, skipped = read_log(path)
    except OSError as exc:
        return fail(f"could not read {path}: {exc}")

    runs = [row for row in rows if row.get("source") == "work-issue"]
    lines = [
        f"# Effort calibration: {path.name}",
        "",
        f"{len(runs)} work-issue row(s) of {len(rows)} in the log.",
    ]
    if skipped:
        lines.append(f"{skipped} unreadable line(s) skipped.")
    lines.append("")
    if not runs:
        print("\n".join(lines).rstrip())
        return 0

    by_tier: dict[str, list[dict]] = {}
    for row in runs:
        by_tier.setdefault(group_key(row.get("actual_effort")), []).append(row)
    lines.extend(report_section("Effort tier (actual_effort)", by_tier, args.min_rows))

    # Field names come from the rows: the board decides them, not this script.
    fields = dict.fromkeys(
        name for row in runs if isinstance(row.get("board"), dict) for name in row["board"]
    )
    for field in sorted(fields):
        groups: dict[str, list[dict]] = {}
        for row in runs:
            board = row.get("board") if isinstance(row.get("board"), dict) else {}
            groups.setdefault(group_key(board.get(field)), []).append(row)
        lines.extend(report_section(f"Board: {field}", groups, args.min_rows))
    if not fields:
        lines.extend(["No row carries board values.", ""])

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines).rstrip())
    return 0


def board_field(text: str) -> tuple[str, str]:
    """`NAME=VALUE` -> (name, value), split at the first `=`. No field name is
    known here: the board decides them, and the row keeps them as given."""
    name, sep, value = text.partition("=")
    if not sep or not name.strip():
        raise argparse.ArgumentTypeError(f"expected NAME=VALUE, got {text!r}")
    return name.strip(), value.strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="effortlog.py")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="context total vs a scope budget")
    check.add_argument("--size", help="XS|S|M|L|XL; omitted uses the default budget")
    check.add_argument("--budget", type=int, help="explicit token budget, overrides --size")
    for _, pct_attr, reset_attr, pct_flag, reset_flag in USAGE_FLAGS:
        label = "5-hour" if pct_attr == "usage_5h" else "weekly (all models)"
        check.add_argument(pct_flag, dest=pct_attr, type=float, metavar="P",
                           help=f"the {label} limit's share used now, 0-100; overrides PSR_USAGE_FILE")
        check.add_argument(reset_flag, dest=reset_attr, metavar="TIME",
                           help=f"when the {label} window resets: ISO 8601 or epoch seconds")
    check.set_defaults(func=cmd_check)

    log = subparsers.add_parser("log", help="append one run record")
    log.add_argument("--source", required=True, choices=["work-issue", "stage-run", "plan-stages"])
    log.add_argument("--repo", help="owner/repo")
    log.add_argument("--target", help="issue number, <plan-slug>/S<n>, or <plan-slug> for a bootstrap")
    log.add_argument("--estimated-tier", dest="estimated_tier", help="the Effort the run was launched on")
    log.add_argument("--model", help="override; by default read from the transcript")
    log.add_argument("--size", help="declared scope, when there is one")
    log.add_argument("--estimate", help="the stage's estimate from the index, e.g. 1-2h")
    log.add_argument("--estimate-scale", dest="estimate_scale", type=float,
                     help="the number on the plan's `Estimate scale:` line, which the estimate was multiplied by")
    log.add_argument(
        "--effort",
        help="the effort the run worked at, captured before any close lowered it; "
             "defaults to CLAUDE_EFFORT",
    )
    log.add_argument(
        "--board-field",
        dest="board_field",
        action="append",
        type=board_field,
        metavar="NAME=VALUE",
        help="one of the ticket's board values, under the board's own field name; repeat per field",
    )
    log.add_argument(
        "--outcome",
        help="merged | pr-open | abandoned | stage-done | stage-blocked | plan-scaffolded",
    )
    log.add_argument("--tripped", action="store_true", help="the breaker fired during this run")
    log.add_argument("--note", help="one free-text line for a human reading this later")
    log.set_defaults(func=cmd_log)

    usage = subparsers.add_parser("usage", help="this session's elapsed time and token totals")
    usage.add_argument("--session", help="measure this session id instead; defaults to CLAUDE_CODE_SESSION_ID")
    usage.set_defaults(func=cmd_usage)

    tally = subparsers.add_parser("tally", help="append one create-issue gap-review row")
    tally.add_argument(
        "--work",
        required=True,
        action="append",
        help="a draft's work folder; repeat once per draft, and the counts are summed",
    )
    tally.add_argument("--gate", required=True, choices=["posted", "edited-first", "not-posted", "dry-run"])
    tally.add_argument(
        "--ticket",
        action="append",
        help="key or number of a posted ticket; repeat per ticket; omitted means not posted",
    )
    tally.add_argument(
        "--answers-edited",
        dest="answers_edited",
        action="store_true",
        help="an answered question changed the draft (applied nits are counted from the review itself)",
    )
    tally.add_argument(
        "--asked",
        type=int,
        help="questions put to the user once the session settled the rest; default: all the review raised",
    )
    tally.set_defaults(func=cmd_tally)

    report = subparsers.add_parser("report", help="summarize work-issue rows by effort tier and board value")
    report.add_argument("--log", help="the log to read; defaults to CLAUDE_EFFORT_LOG")
    report.add_argument(
        "--min-rows",
        dest="min_rows",
        type=int,
        metavar="N",
        help="leave out groups with fewer than N rows; omitted shows every group",
    )
    report.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

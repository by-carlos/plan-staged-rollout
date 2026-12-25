#!/usr/bin/env python3
"""The usage-limit rules shared by the local runner and the in-stage check.

Two windows are watched: the 5-hour limit (`five_hour`) and the weekly limit
across all models (`weekly`). A reading is `{"percent": float, "resets_at":
float | None}`, the reset in epoch seconds. Every threshold and decision lives
here; command files only say what to run and what each exit means.

| Percent of the window                                   | 5-hour | Weekly |
|---------------------------------------------------------|--------|--------|
| Warn (message only)                                     |   --   |   85   |
| Always start, when nothing else is running              |  <= 60 |   --   |
| Don't start: no increase measured yet for this model    |  >= 80 |  >= 90 |
| Don't start: current + average increase, alone          |  > 95  |  > 92  |
| Don't start: the same sum, beside running stages        |  > 90  |  > 92  |
| Don't start in any case, and wrap up a running stage    |  >= 90 |  >= 92 |

The 5-hour sum alone may pass the wrap line, up to 95, because a running
stage wraps itself up. An "increase" is one stage's share of how far a window
moved while it ran (the driver splits each rise between the stages in flight);
use outside the run still counts in it, so it errs high.

Run as a command, it waits for a reset, so a desktop stage can sleep in a
background command and resume when it returns:

  python3 usage_limits.py wait --until T [--for SECONDS]

T is ISO 8601 or epoch seconds. `--for` sleeps at most that long, for a caller
that must wait in pieces. Exit codes: 0 the reset (plus RESET_MARGIN_SECONDS)
has passed; 2 T cannot be read or is further away than
CLAUDE_STAGE_MAX_WAIT_HOURS; 3 the `--for` piece ended before the reset.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

WINDOWS = ("five_hour", "weekly")
LABELS = {"five_hour": "5-hour", "weekly": "weekly"}
WRAP_AT = {"five_hour": 90.0, "weekly": 92.0}
UNMEASURED_CUTOFF = {"five_hour": 80.0, "weekly": 90.0}
ALONE_SUM = {"five_hour": 95.0, "weekly": 92.0}
BESIDE_SUM = {"five_hour": 90.0, "weekly": 92.0}
ALWAYS_START_AT = {"five_hour": 60.0}
WEEKLY_WARN_AT = 85.0
START_AT_ONCE = 2           # stages in flight before any increase is measured
MAX_WAIT_HOURS = 6          # default for CLAUDE_STAGE_MAX_WAIT_HOURS
RESET_MARGIN_SECONDS = 60   # start this long after the reset, not on its second


# --- readings -----------------------------------------------------------------

def current(reading: dict | None, now: float) -> dict | None:
    """The reading as it stands at `now`: a window whose reset has passed is at 0%."""
    if reading is None:
        return None
    resets_at = reading.get("resets_at")
    if resets_at is not None and resets_at <= now:
        return {"percent": 0.0, "resets_at": None}
    return reading


def average(samples: list[tuple[str, float]], model: str | None = None) -> float | None:
    """Mean increase of `(model, increase)` samples, of one model when given."""
    points = [jump for name, jump in samples if model is None or name == model]
    return sum(points) / len(points) if points else None


# --- the start check ----------------------------------------------------------

def holds_alone(window: str, percent: float | None, model_avg: float | None,
                overall_avg: float | None) -> bool:
    """Whether the next stage waits, with nothing else running."""
    if percent is None:
        return False
    if percent >= WRAP_AT[window]:
        return True
    floor = ALWAYS_START_AT.get(window)
    if floor is not None and percent <= floor:
        return False
    if model_avg is not None:
        return percent + model_avg > ALONE_SUM[window]
    return (percent >= UNMEASURED_CUTOFF[window]
            or (overall_avg is not None and percent + overall_avg > ALONE_SUM[window]))


def allows_beside(window: str, percent: float | None, model_avg: float | None,
                  increases: list[float | None], in_flight: int) -> bool:
    """Whether the next stage may start beside `in_flight` running ones.

    `model_avg` is the next stage's own model average; `increases` holds the
    applicable average (the model's, else the overall one) of each running
    stage and of the next.
    """
    if percent is None:
        return in_flight < START_AT_ONCE
    if percent >= WRAP_AT[window]:
        return False
    if model_avg is None and percent >= UNMEASURED_CUTOFF[window]:
        return False
    if any(jump is None for jump in increases):
        return in_flight < START_AT_ONCE
    return percent + sum(increases) <= BESIDE_SUM[window]


def weekly_warning(reading: dict | None) -> str | None:
    if reading is None or reading["percent"] < WEEKLY_WARN_AT:
        return None
    return (f"weekly limit at {reading['percent']:g}% of all models, "
            f"resets {clock_text(reading.get('resets_at'))}")


# --- wrapping up and waiting --------------------------------------------------

def wrap_check(readings: dict, now: float) -> dict | None:
    """Which windows are at their wrap line, and when the last of them resets.

    `resets_at` is None when any wrapping window has no reset time.
    """
    windows, parts, resets = [], [], []
    for window in WINDOWS:
        reading = current(readings.get(window), now)
        if reading is None or reading["percent"] < WRAP_AT[window]:
            continue
        windows.append(window)
        resets.append(reading.get("resets_at"))
        parts.append(f"{LABELS[window]} limit at {reading['percent']:g}% "
                     f"(resets {clock_text(reading.get('resets_at'))})")
    if not windows:
        return None
    resets_at = None if any(r is None for r in resets) else max(resets)
    return {"windows": windows, "resets_at": resets_at, "line": ", ".join(parts)}


def can_wait(resets_at: float | None, now: float, max_wait_seconds: float) -> bool:
    """Whether the reset, plus the margin, falls within the longest wait."""
    if resets_at is None:
        return False
    return resets_at + RESET_MARGIN_SECONDS - now <= max_wait_seconds


def max_wait_seconds(env: dict) -> float:
    """CLAUDE_STAGE_MAX_WAIT_HOURS in seconds; unreadable or negative means the default."""
    text = (env.get("CLAUDE_STAGE_MAX_WAIT_HOURS") or "").strip()
    try:
        hours = float(text) if text else MAX_WAIT_HOURS
    except ValueError:
        hours = MAX_WAIT_HOURS
    if hours < 0:
        hours = MAX_WAIT_HOURS
    return hours * 3600


# --- times --------------------------------------------------------------------

def parse_time(text: str) -> float:
    """Epoch seconds, or an ISO 8601 time such as `2026-11-23T16:00:00.885Z`
    (a time with no zone is UTC). Raises ValueError."""
    try:
        return float(text)
    except ValueError:
        pass
    when = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp()


def clock_text(epoch: float | None) -> str:
    if epoch is None:
        return "an unknown time"
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


# --- the shared usage file ----------------------------------------------------

def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def write_usage(path: Path, readings: dict) -> None:
    """Write readings whole: a reader never sees a half-written file."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(readings, fh)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_usage(path: Path) -> dict:
    """The readings in the usage file; `{}` when it is missing or unreadable.
    An entry that is not a valid reading for a known window is dropped."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    readings = {}
    for window in WINDOWS:
        entry = data.get(window)
        if not isinstance(entry, dict) or not _number(entry.get("percent")):
            continue
        resets_at = entry.get("resets_at")
        if resets_at is not None and not _number(resets_at):
            continue
        readings[window] = {"percent": float(entry["percent"]),
                            "resets_at": None if resets_at is None else float(resets_at)}
    return readings


# --- the wait command ---------------------------------------------------------

WAIT_STEP_SECONDS = 60


def main(argv: list[str] | None = None, clock=time.time, sleep=time.sleep) -> int:
    parser = argparse.ArgumentParser(prog="usage_limits.py")
    sub = parser.add_subparsers(dest="command", required=True)
    wait = sub.add_parser("wait", help="sleep until a usage window has reset")
    wait.add_argument("--until", required=True, metavar="TIME",
                      help="the reset: ISO 8601 or epoch seconds")
    wait.add_argument("--for", dest="piece", type=float, metavar="SECONDS",
                      help="sleep at most this long")
    args = parser.parse_args(argv)
    try:
        resets_at = parse_time(args.until)
    except ValueError:
        print(f"usage_limits: --until: not a time: {args.until!r}", file=sys.stderr)
        return 2
    longest = max_wait_seconds(os.environ)
    if not can_wait(resets_at, clock(), longest):
        print(f"usage_limits: the reset at {clock_text(resets_at)} is more than "
              f"{longest / 3600:g} hours away (CLAUDE_STAGE_MAX_WAIT_HOURS)", file=sys.stderr)
        return 2
    until = resets_at + RESET_MARGIN_SECONDS
    stop = until if args.piece is None else min(until, clock() + args.piece)
    while (left := stop - clock()) > 0:
        sleep(min(WAIT_STEP_SECONDS, left))
    if clock() < until:
        print(f"still waiting: {(until - clock()) / 60:.0f} minutes left")
        return 3
    print("usage reset reached")
    return 0


if __name__ == "__main__":
    sys.exit(main())

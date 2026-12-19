#!/usr/bin/env python3
"""The critical list a `run: to-end` run is frozen to, and what it classes.

Plan `run-to-end`, decision D-4. A run never starts a critical unit and never
merges a unit whose diff touches a frozen critical path. This module builds
that list, anchors it, and answers the two questions the local driver asks:

- **What class is this unit?** `classify(gate, paths, frozen)`: `standard`
  when its `gate` is `auto` or `local` and none of the paths it declares
  matches the list; `critical` when its `gate` is `live` or `human`;
  `unclear` otherwise (no gate, an unknown one, or a standard gate whose
  declared paths match the list). An unclear unit defaults to `human`.
- **Does this diff touch the list?** `check_diff(repo, base, head, frozen)`:
  `git diff --no-renames --name-status <merge-base>..<head>`, so a rename
  shows as a delete of the old path plus an add of the new one, and a
  file-mode change (`M`) or a symlink replacing a file (`T`) is listed too.

The list has four sources (the format is `references/risk-paths.md`):

1. the plugin's risk paths -- the backticked patterns of that file's
   *The areas* section, less its *Never a risk path* exclusions;
2. the agent-control class -- the backticked patterns of its *Agent control*
   section, always critical, exclusions or not;
3. `Critical:` lines in the plan's `PLAN.md`;
4. `Critical:` lines in the repository's root `CLAUDE.md` on the default
   branch, and in the owner's user-level `CLAUDE.md`
   (`$CLAUDE_CONFIG_DIR/CLAUDE.md`, else `~/.claude/CLAUDE.md`).

**Frozen at the start.** `anchor()` records the default branch's commit and
the text of every source that is not in the repository (the plugin's
patterns, the plan's and the owner's lines) at the run's start. `rebuild()`
builds the list again from that record, reading the repository's own
`CLAUDE.md` at the recorded commit: the driver calls it on every check and
on `--resume`, so neither a moved default branch nor a stage that edits a
`Critical:` line changes the list mid-run.

Standard library only. Exit codes when run as a script: 0 printed, 2 failure.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

RISK_PATHS = Path(__file__).resolve().parents[1] / "references" / "risk-paths.md"
STANDARD_GATES = {"auto", "local"}
CRITICAL_GATES = {"live", "human"}
TICK_RE = re.compile(r"`([^`\n]+)`")
CRITICAL_RE = re.compile(r"^\s*(?:[-*]\s+)?Critical:\s*(.*)$")
SOURCES = {"risk": "the plugin's risk paths", "agent": "the agent-control class",
           "plan": "the plan's `Critical:` line", "repo": "the repository's `Critical:` line",
           "owner": "the owner's `Critical:` line"}


class CriticalError(Exception):
    """The list cannot be built or rebuilt; the run must not go on without it."""


# --- patterns ------------------------------------------------------------------

def _glob_re(glob: str) -> re.Pattern:
    """A path glob over a whole slash-separated path: `**/` is any number of
    folders, `**` anything, `*` anything but `/`, `?` one character."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def matches(path: str, pattern: str) -> bool:
    """Does a repository path fall under a pattern?

    `name/` is a folder at any depth; a pattern with no `/` is a file name in
    any folder (`*.sql`, `CLAUDE.md`); any other pattern is a path glob that
    may start in any folder, or only at the root when it starts with `/`.
    """
    path = path.strip().strip("/")
    pat = pattern.strip()
    if not path or not pat:
        return False
    if pat.endswith("/"):
        lead = "" if pat.startswith("/") else "**/"
        return bool(_glob_re(lead + pat.strip("/") + "/**").match(path))
    if "/" not in pat:
        return bool(_glob_re(pat).match(path.rsplit("/", 1)[-1]))
    if pat.startswith("/"):
        return bool(_glob_re(pat.lstrip("/")).match(path))
    return bool(_glob_re("**/" + pat).match(path))


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
    return m.group(1) if m else ""


def parse_risk_paths(text: str) -> dict[str, list[str]]:
    """The machine-read parts of `references/risk-paths.md`.

    `risk`: every backticked pattern of *The areas*; `agent`: of *Agent
    control*; `never`: of the *Never a risk path* bullet. A file missing
    either list is refused: a silently empty list would let everything run.
    """
    risk = [p for p in TICK_RE.findall(_section(text, "The areas")) if p.strip()]
    agent = [p for p in TICK_RE.findall(_section(text, "Agent control")) if p.strip()]
    never: list[str] = []
    for line in _section(text, "How a stage is matched").split("\n- "):
        if "Never a risk path" in line:
            never = TICK_RE.findall(line)
    if not risk or not agent:
        missing = "The areas" if not risk else "Agent control"
        raise CriticalError(f"risk-paths.md has no backticked patterns under `## {missing}`")
    return {"risk": risk, "agent": agent, "never": never}


def critical_lines(text: str | None) -> list[str]:
    """The `Critical:` lines of a file, verbatim, in order."""
    return [line.strip() for line in (text or "").splitlines() if CRITICAL_RE.match(line)]


def line_patterns(lines: list[str]) -> list[str]:
    """Each backticked pattern on `Critical:` lines; the prose is the reason."""
    out = []
    for line in lines:
        m = CRITICAL_RE.match(line)
        if m:
            out.extend(p.strip() for p in TICK_RE.findall(m.group(1)) if p.strip())
    return out


# --- the frozen list -----------------------------------------------------------

def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)


def default_ref(repo: Path) -> str:
    """The default branch as a ref: `origin/HEAD`'s target, else a local
    `main` or `master`; empty when none can be found."""
    r = _git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip()
    for name in ("main", "master"):
        if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}").returncode == 0:
            return name
    return ""


def owner_file(env: dict) -> Path:
    base = env.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    return Path(base) / "CLAUDE.md"


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def anchor(repo: Path, plan_text: str | None, env: dict, ref: str | None = None,
           risk_text: str | None = None) -> dict:
    """The record the run is frozen to: the default branch's commit and the
    sources outside the repository, as they stand now."""
    ref = default_ref(repo) if ref is None else ref
    commit = ""
    if ref:
        r = _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        commit = r.stdout.strip() if r.returncode == 0 else ""
    text = risk_text if risk_text is not None else _read(RISK_PATHS)
    if text is None:
        raise CriticalError(f"the plugin's risk paths file could not be read ({RISK_PATHS})")
    return {"anchored": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "default_branch": ref, "commit": commit, "plugin": parse_risk_paths(text),
            "plan": critical_lines(plan_text), "owner": critical_lines(_read(owner_file(env)))}


def rebuild(repo: Path, record: dict) -> dict:
    """The frozen list from an anchor record: the stored sources, plus the
    repository's root `CLAUDE.md` read at the anchored commit (never at the
    default branch's tip). A commit that cannot be read is refused."""
    plugin = record.get("plugin") or {}
    if not plugin.get("risk") or not plugin.get("agent"):
        raise CriticalError("the anchor record holds no plugin risk paths")
    repo_lines: list[str] = []
    commit = record.get("commit") or ""
    if commit:
        if _git(repo, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            raise CriticalError(f"the anchored default-branch commit {commit[:12]} is not in this clone")
        shown = _git(repo, "show", f"{commit}:CLAUDE.md")
        repo_lines = critical_lines(shown.stdout) if shown.returncode == 0 else []
    entries = [{"pattern": p, "source": "agent"} for p in plugin["agent"]]
    for source, lines in (("plan", record.get("plan") or []), ("repo", repo_lines),
                          ("owner", record.get("owner") or [])):
        entries += [{"pattern": p, "source": source} for p in line_patterns(lines)]
    entries += [{"pattern": p, "source": "risk"} for p in plugin["risk"]]
    return {"commit": commit, "default_branch": record.get("default_branch", ""),
            "entries": entries, "never": list(plugin.get("never") or [])}


def save_anchor(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_anchor(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


# --- classing ------------------------------------------------------------------

def match(path: str, frozen: dict) -> dict | None:
    """The first list entry a path falls under, or None. Risk-path areas skip
    the *never* exclusions (docs, tests, lockfiles); agent-control patterns
    and `Critical:` lines do not."""
    excluded = any(matches(path, n) for n in frozen.get("never", []))
    for entry in frozen["entries"]:
        if entry["source"] == "risk" and excluded:
            continue
        if matches(path, entry["pattern"]):
            return entry
    return None


def why(path: str, entry: dict) -> str:
    return f"`{path}` matches `{entry['pattern']}` ({SOURCES.get(entry['source'], entry['source'])})"


def classify(gate: str | None, paths: list[str], frozen: dict) -> dict:
    """{"class": "standard" | "critical" | "unclear", "why": str} for one unit."""
    gate = (gate or "").strip("` ").lower()
    if gate in CRITICAL_GATES:
        return {"class": "critical", "why": f"gate `{gate}`"}
    if gate not in STANDARD_GATES:
        return {"class": "unclear", "why": f"gate `{gate}` is not one of auto, local, live, human"
                if gate else "it has no gate"}
    for path in paths:
        entry = match(path, frozen)
        if entry:
            return {"class": "unclear", "why": f"gate `{gate}`, but {why(path, entry)}"}
    return {"class": "standard", "why": f"gate `{gate}`"}


def diff_paths(repo: Path, base: str, head: str) -> list[tuple[str, str]]:
    """(status, path) for every path the head changed since its merge base with
    `base`: `git diff --no-renames --name-status`, so renames are a delete plus
    an add, and mode and type changes are listed."""
    mb = _git(repo, "merge-base", base, head)
    if mb.returncode != 0 or not mb.stdout.strip():
        raise CriticalError(f"no merge base between {base} and {head}: {mb.stderr.strip()[:200]}")
    r = _git(repo, "diff", "--no-renames", "--name-status", "-z", mb.stdout.strip(), head)
    if r.returncode != 0:
        raise CriticalError(f"git diff {base}..{head} failed: {r.stderr.strip()[:200]}")
    tokens = [t for t in r.stdout.split("\0") if t]
    return [(tokens[i], tokens[i + 1]) for i in range(0, len(tokens) - 1, 2)]


def check_diff(repo: Path, base: str, head: str, frozen: dict) -> dict:
    """{"paths": [(status, path)], "matches": [{"path", "status", "pattern",
    "source"}], "line": str}: the one result line names the first match."""
    paths = diff_paths(repo, base, head)
    found = []
    for status, path in paths:
        entry = match(path, frozen)
        if entry:
            found.append({"path": path, "status": status, **entry})
    if found:
        first = found[0]
        more = f" (and {len(found) - 1} more)" if len(found) > 1 else ""
        line = (f"diff check: touches a frozen critical path: {why(first['path'], first)}"
                f"{more}; not merged")
    else:
        line = f"diff check: no frozen critical path among {len(paths)} changed path(s)"
    return {"paths": paths, "matches": found, "line": line}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    show = sub.add_parser("list", help="print the list as it would be frozen now")
    show.add_argument("--repo", default=".")
    show.add_argument("--plan", help="the plan's PLAN.md")
    diff = sub.add_parser("check", help="check a branch's diff against the list as it stands now")
    diff.add_argument("--repo", default=".")
    diff.add_argument("--plan", help="the plan's PLAN.md")
    diff.add_argument("--base", required=True)
    diff.add_argument("--head", required=True)
    args = p.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        plan = _read(Path(args.plan)) if args.plan else None
        frozen = rebuild(repo, anchor(repo, plan, dict(os.environ)))
        if args.cmd == "list":
            print(json.dumps(frozen, indent=2, ensure_ascii=False))
        else:
            print(check_diff(repo, args.base, args.head, frozen)["line"])
    except (CriticalError, OSError, subprocess.SubprocessError) as e:
        print(f"critical-paths: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""The critical list a `run: to-end` run is frozen to, and what it classes.

Plan `run-to-end`, decision D-4. A run never starts a critical unit and never
merges a unit whose diff touches a frozen critical path. This module builds
that list, anchors it, and answers three questions, two for the local driver
and one for the run's final ask:

- **What class is this unit?** `classify(gate, paths, frozen)`: `standard`
  when its `gate` is `auto` or `local` and none of the paths it declares
  matches the list; `critical` when its `gate` is `live` or `human`;
  `unclear` otherwise (no gate, an unknown one, or a standard gate whose
  declared paths match the list). An unclear unit defaults to `human`.
- **Does this diff touch the list?** `check_diff(repo, base, head, frozen)`:
  `git diff --no-renames --name-status <merge-base>..<head>`, so a rename
  shows as a delete of the old path plus an add of the new one, and a
  file-mode change (`M`) or a symlink replacing a file (`T`) is listed too.
  One change to a listed file is let through (#527): the final review adding
  the decisions pointer line, and nothing else, to a `CLAUDE.md` or an
  `AGENTS.md` (`pointer_only()`). The caller says it is the final review.
  `pointer` writes that line, so its wording cannot drift from what is let
  through. The line may name the root `DECISIONS.md`, or the document the
  plan's own `Decisions document:` line named when the run started.
- **Which agent instructions did the whole run change?**
  `instruction_changes(repo, base, head, frozen)`: every `CLAUDE.md` and
  `AGENTS.md` the final PR changes, by any route, bar that pointer line. It
  blocks nothing; the final ask names them (#544).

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

Standard library only. Exit codes when run as a script: 0 printed, 2 failure;
`pointer`: 0 written or already there, 3 when a person has to add the line.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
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
# The decisions pointer line (`references/decisions-format.md`, *The pointer
# line*; a test holds the two together). Kept here, not read from that file, so
# a file edited during a run cannot change what the driver lets through.
POINTER_LINE = ("- **Decisions in force live in [`{doc}`]({doc}).** Read the area covering a path before changing "
                "it, and add or edit an entry in the same pull request when a change settles something future work "
                "must respect.")
POINTER_FILES = ("CLAUDE.md", "AGENTS.md")
DECISIONS_FILE = "DECISIONS.md"  # the document the line may always name
MAX_LINKS = 40  # symlinks followed before a chain is taken for a loop, as Linux does
DECISIONS_RE = re.compile(r"^\s*(?:[-*]\s+)?Decisions document:\s*`([^`\n]+)`", re.MULTILINE)
DOC_RE = r"[A-Za-z0-9._/-]+"  # plain relative paths only: no web address, no words
POINTER_RE = re.compile(re.escape(POINTER_LINE).replace(re.escape("{doc}"), f"(?P<doc>{DOC_RE})", 1)
                        .replace(re.escape("{doc}"), "(?P=doc)").encode())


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


def decision_docs(plan_text: str | None) -> list[str]:
    """The adopted decisions documents a plan names on a `Decisions document:`
    line, as paths from the repository's root."""
    return [posixpath.normpath(p.strip()) for p in DECISIONS_RE.findall(plan_text or "")]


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
            "plan": critical_lines(plan_text), "decisions": decision_docs(plan_text),
            "owner": critical_lines(_read(owner_file(env)))}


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
            "entries": entries, "never": list(plugin.get("never") or []),
            "decisions": [DECISIONS_FILE, *(record.get("decisions") or [])]}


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

def every_match(path: str, frozen: dict) -> list[dict]:
    """Every list entry a path falls under, in the list's order. Risk-path
    areas skip the *never* exclusions (docs, tests, lockfiles); agent-control
    patterns and `Critical:` lines do not."""
    excluded = any(matches(path, n) for n in frozen.get("never", []))
    return [e for e in frozen["entries"]
            if not (e["source"] == "risk" and excluded) and matches(path, e["pattern"])]


def match(path: str, frozen: dict) -> dict | None:
    """The first list entry a path falls under, or None (`every_match()`)."""
    return next(iter(every_match(path, frozen)), None)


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


# --- the decisions pointer line -------------------------------------------------

def _lines(data: bytes) -> list[bytes]:
    """The lines as git counts them, each with its line break."""
    return re.findall(rb"[^\n]*\n|[^\n]+", data)


def pointer_doc(line: bytes) -> str | None:
    """The document a pointer line names, or None when `line` is not exactly
    that line (its line break aside)."""
    m = POINTER_RE.fullmatch(line.removesuffix(b"\n").removesuffix(b"\r"))
    return m["doc"].decode() if m else None


def added_pointer(before: bytes | None, after: bytes) -> str | None:
    """The document named by the pointer line when adding that one line is all
    that turned `before` (None: no file) into `after`; else None. A line above
    it that gained a line break was changed, so that is None too."""
    old, new = _lines(before or b""), _lines(after)
    if len(new) != len(old) + 1 or any(pointer_doc(x) for x in old):
        return None
    at = next((i for i, x in enumerate(old) if new[i] != x), len(old))
    return pointer_doc(new[at]) if new[at + 1:] == old[at:] else None


def _file_at(repo: Path, commit: str, path: str) -> tuple[str, bytes] | None:
    """(mode, content) of a path at a commit, or None when it is not a plain
    file there (missing, a symlink, a folder, a submodule)."""
    row = _git(repo, "ls-tree", "--full-tree", "-z", commit, "--", path).stdout.split("\0")[0]
    mode, _, rest = row.partition(" ")
    if mode not in ("100644", "100755") or row.partition("\t")[2] != path:
        return None
    r = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", rest.split()[1]], check=False,
                       capture_output=True, timeout=120)
    return (mode, r.stdout) if r.returncode == 0 else None


def pointer_only(repo: Path, base: str, head: str, status: str, path: str, frozen: dict) -> bool:
    """Whether the change to `path` between the commits `base` and `head` is
    the decisions pointer line and nothing else. Only for a file the list holds
    solely as a `CLAUDE.md` or an `AGENTS.md`: a `Critical:` line naming it, or
    a folder pattern such as `.claude/`, still holds it. The document the line
    names has to be the run's decisions document (`frozen["decisions"]`) and a
    file in the repository."""
    if not all(e["source"] == "agent" and e["pattern"] in POINTER_FILES for e in every_match(path, frozen)):
        return False
    after = _file_at(repo, head, path)
    if after is None or status not in ("A", "M"):
        return False
    before = _file_at(repo, base, path) if status == "M" else ("100644", None)
    if before is None or before[0] != after[0]:
        return False
    doc = added_pointer(before[1], after[1])
    if doc is None:
        return False
    target = posixpath.normpath(posixpath.join(posixpath.dirname(path), doc))
    return not doc.startswith("/") and target in frozen["decisions"] and _file_at(repo, head, target) is not None


def write_pointer(repo: Path, rel: str, doc: str) -> str:
    """Add the pointer line to the instructions file `rel`, naming the
    decisions document `doc` (both relative to the repository's root), and say
    what was done. Refuses, changing nothing, wherever the driver would not let
    the change through."""
    path, name = repo / rel, posixpath.basename(rel)
    for given in (rel, doc):
        if given.startswith("/") or ".." in given.split("/") or Path(given).is_absolute():
            raise CriticalError(f"give {given} as a path from the repository's root")
    if name not in POINTER_FILES:
        raise CriticalError(f"{rel} is not a {' or an '.join(POINTER_FILES)}; add the line by hand")
    if path.is_symlink():
        raise CriticalError(f"{rel} is a symlink; name the file it points at")
    allowed = [DECISIONS_FILE, *decision_docs(_read(repo / ".plan" / "PLAN.md"))]
    if posixpath.normpath(doc) not in allowed:
        raise CriticalError(f"{doc} is not this plan's decisions document ({', '.join(allowed)}); a person adds the "
                            "line, or names the document on a `Decisions document:` line in PLAN.md before the run")
    if not (repo / doc).is_file():
        raise CriticalError(f"there is no {doc} in the repository to point at")
    shown = posixpath.relpath(doc, posixpath.dirname(rel) or ".")
    if not re.fullmatch(DOC_RE, shown):
        raise CriticalError(f"the path {shown} holds characters the line may not carry")
    before = path.read_bytes() if path.exists() else None
    lines = _lines(before or b"")
    if any(pointer_doc(x) for x in lines):
        return f"{rel} already carries the pointer line"
    eol = b"\r\n" if lines and lines[0].endswith(b"\r\n") else b"\n"
    at = len(lines)
    if lines and not lines[-1].endswith(b"\n"):  # appending would change the last line: go to the top
        if lines[0].startswith(b"---"):
            raise CriticalError(f"{rel} opens with front matter and its last line has no line break; "
                                "a person adds the line")
        at = 1 if lines[0].startswith(b"#") and len(lines) > 1 else 0
    lines.insert(at, POINTER_LINE.format(doc=shown).encode() + eol)
    after = b"".join(lines)
    if added_pointer(before, after) != shown:
        raise CriticalError(f"the line could not be added to {rel} without changing another; a person adds it")
    path.write_bytes(after)
    return f"added the pointer line to {rel}, naming {shown}"


# --- the diff check ---------------------------------------------------------------

def merge_base(repo: Path, base: str, head: str) -> str:
    mb = _git(repo, "merge-base", base, head)
    if mb.returncode != 0 or not mb.stdout.strip():
        raise CriticalError(f"no merge base between {base} and {head}: {mb.stderr.strip()[:200]}")
    return mb.stdout.strip()


def diff_paths(repo: Path, base: str, head: str) -> list[tuple[str, str]]:
    """(status, path) for every path the head changed since its merge base with
    `base`: `git diff --no-renames --name-status`, so renames are a delete plus
    an add, and mode and type changes are listed."""
    r = _git(repo, "diff", "--no-renames", "--name-status", "-z", merge_base(repo, base, head), head)
    if r.returncode != 0:
        raise CriticalError(f"git diff {base}..{head} failed: {r.stderr.strip()[:200]}")
    tokens = [t for t in r.stdout.split("\0") if t]
    return [(tokens[i], tokens[i + 1]) for i in range(0, len(tokens) - 1, 2)]


def check_diff(repo: Path, base: str, head: str, frozen: dict, final_review: bool = False) -> dict:
    """{"paths": [(status, path)], "matches": [{"path", "status", "pattern",
    "source"}], "line": str}: the one result line names the first match. With
    `final_review`, a file that only gained the decisions pointer line is no
    match, and the line names it (`pointer_only()`)."""
    paths = diff_paths(repo, base, head)
    since = merge_base(repo, base, head) if final_review else ""
    found, pointed = [], []
    for status, path in paths:
        entry = match(path, frozen)
        if entry and final_review and pointer_only(repo, since, head, status, path, frozen):
            pointed.append(path)
        elif entry:
            found.append({"path": path, "status": status, **entry})
    if found:
        first = found[0]
        more = f" (and {len(found) - 1} more)" if len(found) > 1 else ""
        line = (f"diff check: touches a frozen critical path: {why(first['path'], first)}"
                f"{more}; not merged")
    else:
        line = f"diff check: no frozen critical path among {len(paths)} changed path(s)"
        if pointed:
            line += f", bar the decisions pointer line added to {', '.join(f'`{p}`' for p in pointed)}"
    return {"paths": paths, "matches": found, "line": line}


# --- the instructions a whole run changed -------------------------------------------

def _tree(repo: Path, commit: str) -> dict[str, tuple[str, str]]:
    """path -> (mode, object) of every file in a commit, a submodule as one entry."""
    r = _git(repo, "ls-tree", "-r", "-z", "--full-tree", commit)
    if r.returncode != 0:
        raise CriticalError(f"git ls-tree {commit} failed: {r.stderr.strip()[:200]}")
    rows = (row.partition("\t") for row in r.stdout.split("\0") if row)
    return {path: (meta.split()[0], meta.split()[2]) for meta, _, path in rows}


def _link_route(repo: Path, tree: dict[str, tuple[str, str]], link: str) -> list[str]:
    """The paths a symlink leads through, in order: every further link (a
    linked folder too) and, last, the file it ends at, whether or not that
    file exists. It ends early where the link leaves the repository, enters a
    submodule or loops."""
    route, at, left, hops = [], [], link.split("/"), 0
    while left:
        part = left.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if not at:
                return route
            at.pop()
            continue
        at.append(part)
        path = "/".join(at)
        mode, obj = tree.get(path, ("", ""))
        if mode == "160000":
            return [*route, path]
        if mode == "120000":
            if path != link:
                route.append(path)
            r = _git(repo, "cat-file", "blob", obj)
            if r.returncode != 0:
                raise CriticalError(f"the symlink {path} could not be read: {r.stderr.strip()[:200]}")
            hops += 1
            if r.stdout.startswith("/") or hops > MAX_LINKS:
                return route
            at.pop()
            left = r.stdout.split("/") + left
    return [*route, "/".join(at)]


def instruction_changes(repo: Path, base: str, head: str, frozen: dict) -> list[dict]:
    """Every `CLAUDE.md` and `AGENTS.md`, in any folder, that `head` changed
    since its merge base with `base`, as {"path", "through"}. `through` is
    empty when the file itself changed; for a symlink that did not, it names
    the changed path it leads to. A file whose whole change is the decisions
    pointer line (`pointer_only()`) is left out. Raises CriticalError when the
    comparison cannot be made."""
    since = merge_base(repo, base, head)
    changed = {path for status, path in diff_paths(repo, base, head)
               if not pointer_only(repo, since, head, status, path, frozen)}
    out = {path: "" for path in changed if posixpath.basename(path) in POINTER_FILES}
    tree = _tree(repo, head)
    for path, (mode, _) in tree.items():
        if mode == "120000" and path not in out and posixpath.basename(path) in POINTER_FILES:
            through = next((p for p in _link_route(repo, tree, path) if p in changed), None)
            if through:
                out[path] = through
    return [{"path": path, "through": out[path]} for path in sorted(out)]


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
    point = sub.add_parser("pointer", help="add the decisions pointer line to an agent instructions file")
    point.add_argument("--repo", default=".")
    point.add_argument("--file", required=True, help="the CLAUDE.md or AGENTS.md, from the repository's root")
    point.add_argument("--doc", default="DECISIONS.md", help="the decisions document, from the repository's root")
    args = p.parse_args(argv)
    repo = Path(args.repo).resolve()
    if args.cmd == "pointer":
        try:
            print(write_pointer(repo, Path(args.file).as_posix(), Path(args.doc).as_posix()))
        except (CriticalError, OSError) as e:
            print(f"critical-paths: {e}", file=sys.stderr)
            return 3
        return 0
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

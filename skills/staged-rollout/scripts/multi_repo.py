#!/usr/bin/env python3
"""The shared multi-repository module of a staged-rollout plan (issue #382).

A plan kept in a home repository may send stages to other repositories. It
names them in PLAN.md's `## Repositories` table (`repo | url | final-merge`)
and marks each stage's repository in the stage index's trailing `repo`
column (empty = home). This module is the one place that parses and
validates both, so the plugin validator and every runtime reader share one
check.

Usage:
    multi_repo.py validate <PLAN.md> [--home <home clone>]
    multi_repo.py repos <PLAN.md>          # rows as JSON
    multi_repo.py strip-userinfo <url>

`validate` prints each problem and exits 1 when there is any, 0 otherwise.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

REPOS_HEADING = "## Repositories"
INDEX_HEADING = "## Stage index"
# One safe path segment: no separator, drive colon, `..`, or leading `-`/`.`.
NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]*")
FINAL_MERGE_VALUES = {"merge", "squash", "squash-rule", "unchecked"}
NO_VALUE = {"", "—", "-", "–"}
STAGE_RE = re.compile(r"^(S\d+[a-z]?|SF)\b")
# scp-style git URL: user@host:path (no scheme).
SCP_RE = re.compile(r"^(?P<user>[^@/:]+)@(?P<rest>[^/:]+:.*)$")


class PlanFormatError(ValueError):
    """A `repos` table or `repo` cell outside the format."""


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _section_rows(text, heading):
    """(header, rows) of the first table under `heading`, or (None, [])."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith(heading)), None)
    if start is None:
        return None, []
    header, rows = None, []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            if header is not None:
                break
            continue
        cells = split_row(line)
        if header is None:
            header = [c.strip("` ").lower() for c in cells]
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append(cells)
    return header, rows


def has_userinfo(url):
    """True when `url` carries a user or password (`user:token@`)."""
    parts = urlsplit(url)
    if parts.scheme and parts.netloc:
        return "@" in parts.netloc
    return bool(SCP_RE.match(url))


def strip_userinfo(url):
    """`url` without any `user[:password]@` part, for bootstrap to record."""
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme and parts.netloc:
        host = parts.netloc.rsplit("@", 1)[-1]
        return urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment))
    m = SCP_RE.match(url)
    return m.group("rest") if m else url


def check_name(name):
    """Raise PlanFormatError unless `name` is one safe path segment."""
    if not NAME_RE.fullmatch(name or "") or ".." in name:
        raise PlanFormatError(
            f"repo name {name!r} is not one safe path segment (letters, digits, "
            "`.`, `_`, `-`; not starting with `-` or `.`; no `/`, `\\`, `:` or `..`)"
        )


def sibling_path(home, name):
    """The clone path `../<name>` beside `home`, checked to be a child of
    home's parent. Raises PlanFormatError otherwise."""
    check_name(name)
    parent = Path(home).resolve().parent
    path = (parent / name).resolve()
    if path.parent != parent:
        raise PlanFormatError(f"repo {name!r} resolves outside {parent}: {path}")
    return path


def parse_repos(text):
    """Rows of `## Repositories` as dicts {name, url, final_merge}, in order.
    An absent or empty table is []. Raises PlanFormatError on a bad row."""
    header, rows = _section_rows(text, REPOS_HEADING)
    if header is None:
        return []
    for col in ("repo", "url", "final-merge"):
        if col not in header:
            raise PlanFormatError(f"{REPOS_HEADING} table has no `{col}` column")
    repos, seen = [], set()
    for cells in rows:
        row = dict(zip(header, (c.strip("` ") for c in cells)))
        name, url = row.get("repo", ""), row.get("url", "")
        fm = row.get("final-merge", "").lower() or "unchecked"
        check_name(name)
        if name in seen:
            raise PlanFormatError(f"repo {name!r} appears twice in {REPOS_HEADING}")
        seen.add(name)
        if not url:
            raise PlanFormatError(f"repo {name!r} has no url")
        if has_userinfo(url):
            raise PlanFormatError(
                f"repo {name!r}: url carries userinfo (`user:token@`); record it without"
            )
        if fm not in FINAL_MERGE_VALUES:
            raise PlanFormatError(
                f"repo {name!r}: final-merge {fm!r} is not one of "
                + ", ".join(sorted(FINAL_MERGE_VALUES))
            )
        repos.append({"name": name, "url": url, "final_merge": fm})
    return repos


def stage_repos(text):
    """Stage id -> repo name ('' = home), from the stage index's `repo`
    column. A plan without the column maps every stage to ''."""
    header, rows = _section_rows(text, INDEX_HEADING)
    if header is None:
        return {}
    col = header.index("repo") if "repo" in header else None
    out = {}
    for cells in rows:
        m = STAGE_RE.match(cells[0])
        if not m:
            continue
        value = cells[col].strip("` ") if col is not None and col < len(cells) else ""
        out[m.group(1)] = "" if value in NO_VALUE else value
    return out


def validate_plan(text, home=None):
    """Every problem with the plan's multi-repository format, as strings."""
    problems = []
    try:
        repos = parse_repos(text)
    except PlanFormatError as e:
        return [str(e)]
    names = {r["name"] for r in repos}
    header, _ = _section_rows(text, INDEX_HEADING)
    if header and "repo" in header and header[-1] != "repo":
        problems.append("the stage index's `repo` column must be the last column")
    for sid, repo in stage_repos(text).items():
        if repo and repo not in names:
            problems.append(f"{sid}: repo {repo!r} names no row of {REPOS_HEADING}")
    if home is not None:
        for name in sorted(names):
            try:
                sibling_path(home, name)
            except PlanFormatError as e:
                problems.append(str(e))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("plan")
    v.add_argument("--home")
    r = sub.add_parser("repos")
    r.add_argument("plan")
    s = sub.add_parser("strip-userinfo")
    s.add_argument("url")
    args = ap.parse_args(argv)
    if args.cmd == "strip-userinfo":
        print(strip_userinfo(args.url))
        return 0
    text = Path(args.plan).read_text(encoding="utf-8")
    if args.cmd == "repos":
        try:
            print(json.dumps(parse_repos(text), indent=2))
        except PlanFormatError as e:
            print(f"multi-repo: {e}", file=sys.stderr)
            return 1
        return 0
    problems = validate_plan(text, home=args.home)
    for p in problems:
        print(f"multi-repo: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

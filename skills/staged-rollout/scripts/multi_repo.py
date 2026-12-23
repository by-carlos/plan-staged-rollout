#!/usr/bin/env python3
"""The shared multi-repository module of a staged-rollout plan (issue #382).

A plan kept in a home repository may send stages to other repositories. It
names them in PLAN.md's `## Repositories` table (`repo | url | final-merge`)
and marks each stage's repository in the stage index's trailing `repo`
column (empty = home). This module is the one place that parses and
validates both, so the plugin validator and every runtime reader share one
check.

It also holds where a stage outside home lives: the `## Stage locations`
record in the home LEDGER.md, its validation, and the X-stage start.

Usage:
    multi_repo.py validate <PLAN.md> [--home <home clone>]
    multi_repo.py repos <PLAN.md>          # rows as JSON
    multi_repo.py strip-userinfo <url>
    multi_repo.py start --slug <slug> --stage S<N> [--home <clone>] [--redo <K>]
    multi_repo.py locate --slug <slug> --stage S<N> [--home <clone>]
    multi_repo.py pr-state --slug <slug> --stage S<N> [--home <clone>]
    multi_repo.py record-pr --slug <slug> --stage S<N> --pr <url> [--home <clone>]

`validate` prints each problem and exits 1 when there is any, 0 otherwise.
`start`, `locate`, `pr-state` and `record-pr` print JSON (`locate` and
`pr-state` print `null` for a home stage; `pr-state` adds the stage PR's
`state` and `merged`) and exit 1 with a `STOP ·` line naming what a person
must fix.
"""

import argparse
import json
import os
import re
import subprocess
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
# The same without its user: host:path. Two letters at least before the colon,
# so a Windows path (`C:/work`) is not one, and no `//` after it, so neither
# is any URL with a scheme.
SCP_HOST_RE = re.compile(r"^(?P<host>[A-Za-z0-9][A-Za-z0-9.-]+):(?!//)/?(?P<path>[^\\]+)$")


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


def https_form(url):
    """`url` without userinfo, an scp-style one (`[user@]host:owner/repo`)
    rewritten to the `https://host/owner/repo` it names; any other form as it
    is. For comparing only: the plan and git keep the URL as written."""
    url = strip_userinfo(url)
    m = SCP_HOST_RE.match(url)
    return f"https://{m.group('host')}/{m.group('path')}" if m else url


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


def stage_files(text):
    """Stage id -> stage file name, from the stage index's `File` column."""
    header, rows = _section_rows(text, INDEX_HEADING)
    if header is None or "file" not in header:
        return {}
    col = header.index("file")
    ids = ((STAGE_RE.match(cells[0]), cells) for cells in rows)
    return {m.group(1): cells[col].strip("` ") for m, cells in ids if m and col < len(cells)}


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


# --- where a stage lives (D-5, D-14) -----------------------------------------
#
# LEDGER.md keeps one row per stage that lives in another repository, in its
# own `## Stage locations` section between `## Status` and `## Notes`:
#
#   | Stage | Repo | Branch | PR |
#   |---|---|---|---|
#   | S0 | notify-client | plan-notify-hub-s0 | — |
#
# The X-stage start writes the row (repo and branch; PR `—` means in flight),
# the finish adds the PR link, and the row stays after the stage ends. A home
# stage has no row. Every reader validates a row before using it.

class StageStop(RuntimeError):
    """A stage outside home cannot be found or started; the message names the
    repository, the path or the call, for a person to act on."""


RECORD_HEADING = "## Stage locations"
RECORD_COLUMNS = ("stage", "repo", "branch", "pr")
RECORD_INTRO = (
    "One row per stage that lives in another repository (PLAN.md's\n"
    "`## Repositories`), written when the stage starts; `—` in PR means the\n"
    "stage is in flight. A stage in this repository has no row.\n"
)
PR_RE = re.compile(r"https://(?P<host>[^/\s]+)/(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+)/pull/(?P<num>\d+)")


def stage_arg(sid):
    """`S3` -> `3`, `S3a` -> `3a`, `SF` -> `f`: the branch and worktree suffix."""
    return "f" if sid == "SF" else sid[1:].lower()


def branch_re(slug, sid):
    return re.compile(rf"plan-{re.escape(slug)}-s{re.escape(stage_arg(sid))}(-redo-\d+)?")


def stage_branch(slug, sid, redo=None):
    return f"plan-{slug}-s{stage_arg(sid)}" + (f"-redo-{redo}" if redo else "")


def parse_records(ledger_text):
    """Stage id -> {repo, branch, pr} from `## Stage locations`; an absent
    section is {}. `pr` is '' while the stage is in flight."""
    header, rows = _section_rows(ledger_text, RECORD_HEADING)
    if header is None:
        return {}
    for col in RECORD_COLUMNS:
        if col not in header:
            raise PlanFormatError(f"{RECORD_HEADING} table has no `{col}` column")
    out = {}
    for cells in rows:
        row = dict(zip(header, (c.strip("` ") for c in cells)))
        m = STAGE_RE.match(row.get("stage", ""))
        if not m:
            raise PlanFormatError(f"{RECORD_HEADING}: {row.get('stage', '')!r} is not a stage id")
        sid = m.group(1)
        if sid in out:
            raise PlanFormatError(f"{RECORD_HEADING}: {sid} has two rows")
        pr = row.get("pr", "")
        out[sid] = {"repo": row.get("repo", ""), "branch": row.get("branch", ""),
                    "pr": "" if pr in NO_VALUE else pr}
    return out


ISSUE_VALUE_RE = re.compile(r"^(?:#|([\w.-]+/[\w.-]+)#|https://github\.com/([\w.-]+/[\w.-]+)/issues/)(\d+)/?$")


def stage_issue_target(text, repo):
    """A stage file's GitHub `Issue:` line as (repo, number): the first line
    above the first `##` heading that starts with `Issue:`. None without one,
    and for a Jira URL (Jira is reached only through MCP, which a to-end
    session does not load)."""
    for line in text.splitlines():
        if line.startswith("## "):
            return None
        if line.startswith("Issue:"):
            m = ISSUE_VALUE_RE.match(line[len("Issue:"):].strip())
            if not m:
                return None
            return ((m.group(1) or m.group(2) or repo).lower(), int(m.group(3)))
    return None


def repo_slug(url):
    """(host, owner, repo) of a hosted https or scp-style URL, lower-cased,
    `.git` dropped; None when the URL names no such repository (a local path,
    say)."""
    parts = urlsplit(https_form(url))
    bits = [b for b in parts.path.split("/") if b]
    if parts.scheme not in ("https", "http") or not parts.netloc or len(bits) != 2:
        return None
    name = bits[1].removesuffix(".git")
    return parts.netloc.lower(), bits[0].lower(), name.lower()


def gh_repo(row):
    """`host/owner/name` for `gh --repo`, from the row URL."""
    slug = repo_slug(row["url"])
    if slug is None:
        raise StageStop(f"repo {row['name']}: cannot tell a PR's repository from url {row['url']!r}")
    return "/".join(slug)


def check_pr_link(row, pr_url):
    """Raise StageStop unless `pr_url` is a pull request of the row's repo."""
    m = PR_RE.fullmatch(pr_url)
    if not m:
        raise StageStop(f"repo {row['name']}: PR link {pr_url!r} is not a pull request URL")
    want = repo_slug(row["url"])
    got = (m.group("host").lower(), m.group("owner").lower(), m.group("repo").lower())
    if want is None:
        raise StageStop(f"repo {row['name']}: cannot tell a PR's repository from url {row['url']!r}")
    if got != want:
        raise StageStop(
            f"repo {row['name']}: PR {pr_url} belongs to {'/'.join(got)}, not {'/'.join(want)}")


def check_record(record, sid, slug, repos, stage_repo):
    """Raise StageStop unless `record` (one parse_records value) is sound for
    stage `sid`: its repo is a `repos` row and the stage's own `repo` cell,
    its branch is the stage's, and its PR link (if any) is that repo's."""
    rows = {r["name"]: r for r in repos}
    repo = record["repo"]
    if repo not in rows:
        raise StageStop(f"{sid}: the ledger records repo {repo!r}, which names no row of {REPOS_HEADING}")
    if repo != stage_repo:
        raise StageStop(
            f"{sid}: the ledger records repo {repo!r}, but the stage index says {stage_repo or 'home'!r}")
    if not branch_re(slug, sid).fullmatch(record["branch"]):
        raise StageStop(
            f"{sid}: the ledger records branch {record['branch']!r}, not {stage_branch(slug, sid)}"
            " (or a -redo-<K> of it)")
    if record["pr"]:
        check_pr_link(rows[repo], record["pr"])


def _run(cmd, run):
    if cmd[0] == "gh" and os.environ.get("PSR_GH"):  # a `run: to-end` session asks the driver (gh_proxy.py)
        cmd = [sys.executable, os.environ["PSR_GH"], *cmd[1:]]
    return run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _git(clone, *args, run=subprocess.run):
    return _run(["git", "-C", str(clone), *args], run)


def has_ref(clone, ref, run=subprocess.run):
    return _git(clone, "rev-parse", "--verify", "--quiet", ref, run=run).returncode == 0


def find_branch(clone, slug, sid, run=subprocess.run):
    """The stage's branch in `clone` (local or origin), the highest redo when
    several exist, or None."""
    r = _git(clone, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin", run=run)
    if r.returncode:
        raise StageStop(f"cannot list branches in {clone}: `git for-each-ref` failed: {r.stderr.strip()}")
    want = branch_re(slug, sid)
    found = set()
    for ref in r.stdout.split():
        name = ref.split("/", 2)[2] if ref.startswith("refs/heads/") else ref.split("/", 3)[-1]
        if want.fullmatch(name):
            found.add(name)
    if not found:
        return None
    return max(found, key=lambda b: int(b.rsplit("-", 1)[1]) if "-redo-" in b else 0)


def same_remote(a, b):
    """True when two remote URLs name the same repository: userinfo, case of
    scheme and host, a trailing `/` and `.git` ignored; an scp-style URL is
    the https one it names; local paths resolved."""
    def norm(url):
        url = https_form(url).rstrip("/")
        url = url.removesuffix(".git")
        parts = urlsplit(url)
        if parts.scheme and parts.netloc:
            return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, "", ""))
        if parts.scheme == "file":
            url = parts.path
        return os.path.normcase(os.path.realpath(url))
    return norm(a) == norm(b)


def home_clone(path, run=subprocess.run):
    """The main clone of the repository `path` is in (a worktree's too)."""
    r = _git(path, "rev-parse", "--path-format=absolute", "--git-common-dir", run=run)
    if r.returncode:
        raise StageStop(f"{path} is not in a git clone")
    common = Path(r.stdout.strip())
    return common.parent if common.name == ".git" else common


def check_clone(home, row, run=subprocess.run):
    """The sibling clone `../<name>` of a `repos` row, after checking it
    exists, is a git repository and has an `origin` matching the row URL."""
    clone = sibling_path(home, row["name"])
    if not clone.is_dir():
        raise StageStop(f"repo {row['name']}: no clone at {clone}; clone {row['url']} there")
    if _git(clone, "rev-parse", "--git-dir", run=run).returncode:
        raise StageStop(f"repo {row['name']}: {clone} is not a git repository")
    r = _git(clone, "remote", "get-url", "origin", run=run)
    if r.returncode:
        raise StageStop(f"repo {row['name']}: {clone} has no `origin` remote")
    origin = r.stdout.strip()
    if not same_remote(origin, row["url"]):
        raise StageStop(
            f"repo {row['name']}: {clone} has origin {strip_userinfo(origin)}, "
            f"but {REPOS_HEADING} says {row['url']}")
    return clone


def locate(home, plan_text, ledger_text, slug, sid, run=subprocess.run):
    """Where stage `sid` lives, or None for a home stage (the caller searches
    home as it always has).

    With a ledger row: that row, validated. With none and a non-empty `repo`
    cell: the stage's branch in the sibling clone `../<name>`, local or
    origin (`branch` is None when it has none yet). Returns {source:
    record|sibling, repo, branch, pr, clone}. Raises StageStop."""
    repos = parse_repos(plan_text)
    stage_repo = stage_repos(plan_text).get(sid, "")
    record = parse_records(ledger_text).get(sid)
    if record:
        check_record(record, sid, slug, repos, stage_repo)
        clone = sibling_path(home, record["repo"])
        return {"source": "record", "clone": clone, **record}
    if not stage_repo:
        return None
    row = next((r for r in repos if r["name"] == stage_repo), None)
    if row is None:
        raise StageStop(f"{sid}: repo {stage_repo!r} names no row of {REPOS_HEADING}")
    clone = check_clone(home, row, run=run)
    return {"source": "sibling", "clone": clone, "repo": stage_repo,
            "branch": find_branch(clone, slug, sid, run=run), "pr": ""}


def pr_state(row, pr_url, slug, branch, run=subprocess.run):
    """The stage PR's state, after checking it is the row repo's PR from
    `branch` into `plan-<slug>`. An unreachable or unauthorised lookup is a
    StageStop naming the repo and the call -- never read as merged or not.
    Returns {state, merged}."""
    check_pr_link(row, pr_url)
    cmd = ["gh", "pr", "view", pr_url, "--json",
           "state,baseRefName,headRefName,headRepositoryOwner,mergedAt"]
    try:
        r = _run(cmd, run)
    except OSError as e:
        raise StageStop(f"repo {row['name']}: `{' '.join(cmd)}` could not run: {e}") from None
    if r.returncode:
        raise StageStop(
            f"repo {row['name']}: `{' '.join(cmd)}` failed, so the PR's state is unknown: "
            + (r.stderr.strip() or f"exit {r.returncode}"))
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise StageStop(f"repo {row['name']}: `{' '.join(cmd)}` gave no JSON") from None
    owner = (data.get("headRepositoryOwner") or {}).get("login", "")
    want_owner = (repo_slug(row["url"]) or ("", "", ""))[1]
    if data.get("baseRefName") != f"plan-{slug}" or data.get("headRefName") != branch \
            or (owner and owner.lower() != want_owner):
        raise StageStop(
            f"repo {row['name']}: PR {pr_url} runs {owner or '?'}:{data.get('headRefName')} -> "
            f"{data.get('baseRefName')}, not {branch} -> plan-{slug}")
    state = str(data.get("state", "")).upper()
    return {"state": state, "merged": state == "MERGED" or bool(data.get("mergedAt"))}


def stage_state(home, slug, sid, run=subprocess.run):
    """locate() for stage `sid` plus its stage PR's state, for the preflight
    heal, the dependency gate and teardown: None for a home stage; else the
    location with `state` ('' while no PR is recorded) and `merged`.
    Raises StageStop."""
    home = Path(home).resolve()
    plan_text = (home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
    loc = locate(home, plan_text, (home / ".plan" / "LEDGER.md").read_text(encoding="utf-8"),
                 slug, sid, run=run)
    if loc is None:
        return None
    out = {**loc, "clone": str(loc["clone"]), "state": "", "merged": False}
    if loc["pr"]:
        row = next(r for r in parse_repos(plan_text) if r["name"] == loc["repo"])
        out.update(pr_state(row, loc["pr"], slug, loc["branch"], run=run))
    return out


def write_record(ledger_text, sid, repo, branch, pr=""):
    """`ledger_text` with stage `sid`'s location row set (added, or replaced
    in place). The section is created before `## Notes` when absent."""
    row = f"| {sid} | {repo} | {branch} | {pr or '—'} |"
    lines = ledger_text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith(RECORD_HEADING)), None)
    if start is None:
        block = [RECORD_HEADING, "", *RECORD_INTRO.splitlines(), "",
                 "| Stage | Repo | Branch | PR |", "|---|---|---|---|", row, ""]
        at = next((i for i, l in enumerate(lines) if l.startswith("## Notes")), len(lines))
        if at == len(lines) and lines and lines[-1].strip():
            block.insert(0, "")
        lines[at:at] = block
        return "\n".join(lines) + "\n"
    last = None
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if line.startswith("## "):
            break
        if line.startswith("|"):
            last = i
            m = STAGE_RE.match(split_row(line)[0].strip("` "))
            if m and m.group(1) == sid:
                lines[i] = row
                return "\n".join(lines) + "\n"
    if last is None:
        raise PlanFormatError(f"{RECORD_HEADING} has no table to add {sid}'s row to")
    lines.insert(last + 1, row)
    return "\n".join(lines) + "\n"


def start_stage(home, slug, sid, redo=None, run=subprocess.run):
    """Start (or resume) stage `sid` in the repository it lives in (D-4).

    Checks the sibling clone, fetches it, cuts `plan-<slug>-s<N>` from
    `origin/plan-<slug>` (stopping when the local `plan-<slug>` has
    diverged), makes the worktree `../<name>-<slug>-s<N>` and writes the
    location row to the home `.plan/LEDGER.md`. A branch the stage already
    has (local or origin) is resumed instead. The caller commits the ledger
    on the home `plan-<slug>` (D-6). Returns {repo, clone, worktree, branch,
    base, resumed, ledger}. Raises StageStop."""
    home = Path(home).resolve()
    plan_path, ledger_path = home / ".plan" / "PLAN.md", home / ".plan" / "LEDGER.md"
    plan_text = plan_path.read_text(encoding="utf-8")
    ledger_text = ledger_path.read_text(encoding="utf-8")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        raise StageStop(f"plan slug {slug!r} is outside [a-z0-9-]")
    if redo is not None and not str(redo).isdigit():
        raise StageStop(f"redo {redo!r} is not a number")
    repos = parse_repos(plan_text)
    stage_repo = stage_repos(plan_text).get(sid)
    if stage_repo is None:
        raise StageStop(f"{sid} is not in the stage index")
    if not stage_repo:
        raise StageStop(f"{sid} lives in the home repository; start it as any stage")
    row = next((r for r in repos if r["name"] == stage_repo), None)
    if row is None:
        raise StageStop(f"{sid}: repo {stage_repo!r} names no row of {REPOS_HEADING}")
    record = parse_records(ledger_text).get(sid)
    if record:
        check_record(record, sid, slug, repos, stage_repo)
    clone = check_clone(home, row, run=run)
    r = _git(clone, "fetch", "--quiet", "origin", run=run)
    if r.returncode:
        raise StageStop(f"repo {row['name']}: `git -C {clone} fetch origin` failed: {r.stderr.strip()}")
    plan_branch = f"plan-{slug}"
    base = f"refs/remotes/origin/{plan_branch}"
    if not has_ref(clone, base, run=run):
        raise StageStop(
            f"repo {row['name']}: origin has no {plan_branch}; bootstrap (/plan-stages) creates it")
    local = f"refs/heads/{plan_branch}"
    if has_ref(clone, local, run=run) and \
            _git(clone, "merge-base", "--is-ancestor", local, base, run=run).returncode:
        raise StageStop(
            f"repo {row['name']}: local {plan_branch} in {clone} has diverged from origin/{plan_branch}; "
            "reconcile it before the stage starts")
    if redo is not None:
        branch = stage_branch(slug, sid, redo)
    elif record:
        branch = record["branch"]
    else:
        branch = find_branch(clone, slug, sid, run=run) or stage_branch(slug, sid)
    suffix = branch[len(plan_branch) + 1:]           # s<N>[-redo-<K>]
    worktree = sibling_path(home, f"{row['name']}-{slug}-{suffix}")
    resumed = False
    if worktree.exists():
        r = _git(worktree, "rev-parse", "--abbrev-ref", "HEAD", run=run)
        if r.returncode or r.stdout.strip() != branch or home_clone(worktree, run=run) != clone:
            raise StageStop(f"{sid}: {worktree} exists and is not {row['name']}'s worktree on {branch}")
        resumed = True
    elif has_ref(clone, f"refs/heads/{branch}", run=run):
        r = _git(clone, "worktree", "add", "--", str(worktree), branch, run=run)
        resumed = True
    elif has_ref(clone, f"refs/remotes/origin/{branch}", run=run):
        r = _git(clone, "worktree", "add", "--no-track", "-b", branch, "--", str(worktree),
                 f"refs/remotes/origin/{branch}", run=run)
        resumed = True
    else:
        r = _git(clone, "worktree", "add", "--no-track", "-b", branch, "--", str(worktree), base, run=run)
    if not worktree.exists():
        raise StageStop(f"repo {row['name']}: `git worktree add {worktree}` failed: {r.stderr.strip()}")
    new_text = write_record(ledger_text, sid, row["name"], branch, record["pr"] if record and
                            record["branch"] == branch else "")
    if new_text != ledger_text:
        ledger_path.write_text(new_text, encoding="utf-8")
    return {"repo": row["name"], "clone": str(clone), "worktree": str(worktree), "branch": branch,
            "base": f"origin/{plan_branch}", "resumed": resumed, "ledger": str(ledger_path)}


def record_pr(home, slug, sid, pr_url):
    """Add the stage PR's link to its location row in the home ledger, after
    checking the link is the row repo's. Returns the new row's values."""
    home = Path(home).resolve()
    plan_text = (home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
    ledger_path = home / ".plan" / "LEDGER.md"
    ledger_text = ledger_path.read_text(encoding="utf-8")
    record = parse_records(ledger_text).get(sid)
    if not record:
        raise StageStop(f"{sid} has no row in {RECORD_HEADING}; start it with `multi_repo.py start`")
    repos = parse_repos(plan_text)
    check_record({**record, "pr": pr_url}, sid, slug, repos, stage_repos(plan_text).get(sid, ""))
    ledger_path.write_text(write_record(ledger_text, sid, record["repo"], record["branch"], pr_url),
                           encoding="utf-8")
    return {**record, "pr": pr_url}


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
    for name in ("start", "locate", "pr-state", "record-pr"):
        p = sub.add_parser(name)
        p.add_argument("--home", default=".", help="the home clone (default: here)")
        p.add_argument("--slug", required=True)
        p.add_argument("--stage", required=True)
        if name == "start":
            p.add_argument("--redo", help="the redo number K, for plan-<slug>-s<N>-redo-<K>")
        if name == "record-pr":
            p.add_argument("--pr", required=True, help="the stage PR's URL")
    args = ap.parse_args(argv)
    if args.cmd == "strip-userinfo":
        print(strip_userinfo(args.url))
        return 0
    if args.cmd in ("start", "locate", "pr-state", "record-pr"):
        sid = args.stage.upper() if args.stage.lower() != "f" else "SF"
        sid = sid if sid.startswith("S") else f"S{sid}"
        try:
            if args.cmd == "start":
                out = start_stage(args.home, args.slug, sid, redo=args.redo)
            elif args.cmd == "record-pr":
                out = record_pr(args.home, args.slug, sid, args.pr)
            elif args.cmd == "pr-state":
                out = stage_state(args.home, args.slug, sid)
            else:
                home = Path(args.home).resolve()
                out = locate(home, (home / ".plan" / "PLAN.md").read_text(encoding="utf-8"),
                             (home / ".plan" / "LEDGER.md").read_text(encoding="utf-8"), args.slug, sid)
                if out:
                    out = {**out, "clone": str(out["clone"])}
        except (StageStop, PlanFormatError, OSError) as e:
            print(f"multi-repo: STOP · {e}", file=sys.stderr)
            return 1
        print(json.dumps(out, indent=2))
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

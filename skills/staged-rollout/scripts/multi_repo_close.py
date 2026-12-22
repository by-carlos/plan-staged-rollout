#!/usr/bin/env python3
"""Closeout of a multi-repository staged-rollout plan, and the cloud runner's
checks (issue #382, D-7, D-8, D-9).

A plan whose PLAN.md has a non-empty `## Repositories` table closes with one
plan->default-branch PR per touched repository, in the table's row order with
home last. This script decides; it never merges and never opens a PR. The
`/plan-close` command opens each PR (the adapter's `pr-create`) and records
its link with `record`.

Usage:
    multi_repo_close.py plan   --slug <slug> [--home <clone>] [--no-fetch]
    multi_repo_close.py record --slug <slug> --repo <name> --pr <url> [--home <clone>]
    multi_repo_close.py cloud-check <PLAN.md>
    multi_repo_close.py pick-plan [--plan <slug>] <branch>...

`plan` prints JSON: {multi, ready, blockers, repos}. `repos` lists every
`## Repositories` row in order, then home last; each row's `action` is
`no-changes` (its plan-<slug> is not ahead of its default branch: no PR),
`open` (open a PR), `reuse` (one is open: `pr`) or `merged` (skip it), and
`closes`, the `Closes owner/repo#N` lines its final PR's body carries.
`ready` is false while a stage PR is open or a stage is in flight in any
repository (`blockers`). A plan without the table prints {multi: false}.
`record` writes the link to `## Closeout PRs` in the home LEDGER.md; the
caller commits it on the home plan-<slug>.
`cloud-check` exits 1 with the refusal when the table is not empty.
`pick-plan` prints the plan branch to drive, or stops naming the candidates.
Every stop exits 1 with a `multi-repo: STOP ·` line.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_repo as mr

CLOSE_HEADING = "## Closeout PRs"
CLOSE_INTRO = (
    "One row per other repository whose plan branch has a PR into its default\n"
    "branch, written by `/plan-close`. The home repository's PR is the one from\n"
    "this branch and has no row.\n"
)
FLAG_RE = re.compile(r"final-merge:\s*([A-Za-z-]+)")
CLOUD_REFUSAL = (
    "this plan lists other repositories in PLAN.md's `## Repositories`, and "
    "/plan-run-cloud does not run multi-repository plans: a cloud session holds "
    "one repository only. Run it on this machine with /plan-run-local, or stage "
    "by stage with /stage-run."
)


def closing_lines(plan_dir, plan_text, home_repo=""):
    """The `Closes <owner/repo>#<N>` lines of each final PR, by repository
    name ('' = home), from the stage files' `Issue:` lines. An issue goes in
    the PR of another repository only when it is that repository's own and
    every stage linked to it changes that repository; any other goes in the
    home PR, which merges last, so nothing closes before its work lands.
    `home_repo` (`owner/name`) resolves a bare `#N`. Jira is not listed."""
    slugs = {r["name"]: "/".join((mr.repo_slug(r["url"]) or ("", "", ""))[1:]) for r in mr.parse_repos(plan_text)}
    where = mr.stage_repos(plan_text)
    places = {}  # (owner/repo, number) -> the repositories whose stages link to it, in stage order
    for sid, name in mr.stage_files(plan_text).items():
        path = Path(plan_dir) / name
        target = mr.stage_issue_target(path.read_text(encoding="utf-8"), home_repo) if path.is_file() else None
        if target:
            places.setdefault(target, []).append(where.get(sid, ""))
    out = {"": [], **{name: [] for name in slugs}}
    for (repo, number), at in places.items():
        own = len(set(at)) == 1 and at[0] and slugs.get(at[0]) == repo
        out[at[0] if own else ""].append(f"Closes {repo}#{number}")
    return out


def home_final_merge(plan_text):
    """The home repository's `final-merge` from the plan flags line."""
    for line in plan_text.splitlines():
        if line.startswith("Plan flags:"):
            m = FLAG_RE.search(line)
            return m.group(1).lower() if m else "unchecked"
    return "unchecked"


def parse_closeout(ledger_text):
    """Repo name -> PR link from `## Closeout PRs`; absent section is {}."""
    header, rows = mr._section_rows(ledger_text, CLOSE_HEADING)
    if header is None:
        return {}
    for col in ("repo", "pr"):
        if col not in header:
            raise mr.PlanFormatError(f"{CLOSE_HEADING} table has no `{col}` column")
    out = {}
    for cells in rows:
        row = dict(zip(header, (c.strip("` ") for c in cells)))
        pr = row.get("pr", "")
        if row.get("repo") and pr not in mr.NO_VALUE:
            out[row["repo"]] = pr
    return out


def write_closeout(ledger_text, repo, pr):
    """`ledger_text` with `repo`'s closeout PR row set (added or replaced).
    The section is created before `## Notes` when absent."""
    row = f"| {repo} | {pr} |"
    lines = ledger_text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith(CLOSE_HEADING)), None)
    if start is None:
        block = [CLOSE_HEADING, "", *CLOSE_INTRO.splitlines(), "", "| Repo | PR |", "|---|---|", row, ""]
        at = next((i for i, l in enumerate(lines) if l.startswith("## Notes")), len(lines))
        if at == len(lines) and lines and lines[-1].strip():
            block.insert(0, "")
        lines[at:at] = block
        return "\n".join(lines) + "\n"
    last = None
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("## "):
            break
        if lines[i].startswith("|"):
            last = i
            if mr.split_row(lines[i])[0].strip("` ") == repo:
                lines[i] = row
                return "\n".join(lines) + "\n"
    if last is None:
        raise mr.PlanFormatError(f"{CLOSE_HEADING} has no table to add {repo}'s row to")
    lines.insert(last + 1, row)
    return "\n".join(lines) + "\n"


def _gh_json(row, cmd, run):
    """Run a `gh` call for a repository and parse its JSON. A failed or missing
    `gh` is a StageStop naming the repo and the call, never an empty answer."""
    try:
        r = mr._run(cmd, run)
    except OSError as e:
        raise mr.StageStop(f"repo {row['name']}: `{' '.join(cmd)}` could not run: {e}") from None
    if r.returncode:
        raise mr.StageStop(f"repo {row['name']}: `{' '.join(cmd)}` failed, so its PRs are unknown: "
                           + (r.stderr.strip() or f"exit {r.returncode}"))
    try:
        return json.loads(r.stdout or "null")
    except ValueError:
        raise mr.StageStop(f"repo {row['name']}: `{' '.join(cmd)}` gave no JSON") from None


def default_branch(row, clone, run=subprocess.run):
    """The default branch of the clone's `origin`: `origin/HEAD` when set,
    else asked of the remote. Raises StageStop when neither answers."""
    r = mr._git(clone, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", run=run)
    if r.returncode == 0 and r.stdout.strip().startswith("origin/"):
        return r.stdout.strip()[len("origin/"):]
    r = mr._git(clone, "ls-remote", "--symref", "origin", "HEAD", run=run)
    m = re.search(r"^ref: refs/heads/(\S+)\s+HEAD", r.stdout or "", re.MULTILINE)
    if r.returncode or not m:
        raise mr.StageStop(f"repo {row['name']}: cannot tell origin's default branch "
                           f"(`git -C {clone} ls-remote --symref origin HEAD`)")
    return m.group(1)


def ahead(row, clone, slug, default, run=subprocess.run):
    """How many commits origin/plan-<slug> has that origin/<default> lacks."""
    plan_ref, base_ref = f"refs/remotes/origin/plan-{slug}", f"refs/remotes/origin/{default}"
    for ref in (plan_ref, base_ref):
        if not mr.has_ref(clone, ref, run=run):
            raise mr.StageStop(f"repo {row['name']}: {clone} has no {ref}; fetch it, or bootstrap "
                               "(/plan-stages) creates the plan branch")
    r = mr._git(clone, "rev-list", "--count", f"{base_ref}..{plan_ref}", run=run)
    if r.returncode:
        raise mr.StageStop(f"repo {row['name']}: `git rev-list` failed in {clone}: {r.stderr.strip()}")
    return int(r.stdout.strip() or 0)


def closeout_pr_state(row, pr_url, slug, default, run=subprocess.run):
    """State of a plan->default PR, after checking it is the row repo's PR
    from plan-<slug> into `default`. Returns {state, merged}."""
    mr.check_pr_link(row, pr_url)
    data = _gh_json(row, ["gh", "pr", "view", pr_url, "--json",
                          "state,baseRefName,headRefName,headRepositoryOwner,mergedAt"], run) or {}
    owner = (data.get("headRepositoryOwner") or {}).get("login", "")
    want_owner = mr.repo_slug(row["url"])[1]
    if data.get("baseRefName") != default or data.get("headRefName") != f"plan-{slug}" \
            or (owner and owner.lower() != want_owner):
        raise mr.StageStop(
            f"repo {row['name']}: PR {pr_url} runs {owner or '?'}:{data.get('headRefName')} -> "
            f"{data.get('baseRefName')}, not plan-{slug} -> {default}")
    state = str(data.get("state", "")).upper()
    return {"state": state, "merged": state == "MERGED" or bool(data.get("mergedAt"))}


def stage_blockers(home, plan_text, ledger_text, slug, repos, run=subprocess.run):
    """Why closeout cannot run yet, from the other repositories: a stage
    recorded in flight (no PR), a recorded stage PR not merged, or any PR
    still open into a repository's plan-<slug>."""
    rows = {r["name"]: r for r in repos}
    index = mr.stage_repos(plan_text)
    out = []
    for sid, rec in mr.parse_records(ledger_text).items():
        mr.check_record(rec, sid, slug, repos, index.get(sid, ""))
        if not rec["pr"]:
            out.append(f"{sid}: in flight in repo {rec['repo']} (branch {rec['branch']}, no PR yet)")
            continue
        st = mr.pr_state(rows[rec["repo"]], rec["pr"], slug, rec["branch"], run=run)
        if not st["merged"]:
            out.append(f"{sid}: its PR {rec['pr']} in repo {rec['repo']} is {st['state'].lower()}, not merged")
    for row in repos:
        listed = _gh_json(row, ["gh", "pr", "list", "--repo", mr.gh_repo(row), "--base", f"plan-{slug}",
                                "--state", "open", "--json", "url,headRefName"], run) or []
        for pr in listed:
            out.append(f"repo {row['name']}: stage PR {pr.get('url')} ({pr.get('headRefName')}) "
                       f"is still open into plan-{slug}")
    return out


def repo_action(row, clone, slug, recorded, run=subprocess.run):
    """What closeout does for one other repository (D-7)."""
    default = default_branch(row, clone, run=run)
    item = {"name": row["name"], "url": row["url"], "final_merge": row["final_merge"],
            "clone": str(clone), "default": default, "head": f"plan-{slug}", "pr": ""}
    if recorded:
        st = closeout_pr_state(row, recorded, slug, default, run=run)
        if st["merged"]:
            return {**item, "action": "merged", "pr": recorded}
        if st["state"] == "OPEN":
            return {**item, "action": "reuse", "pr": recorded}
        raise mr.StageStop(f"repo {row['name']}: the ledger's closeout PR {recorded} is "
                           f"{st['state'].lower()} without a merge; reopen it, or delete its "
                           f"{CLOSE_HEADING} row to open a new one")
    n = ahead(row, clone, slug, default, run=run)
    item["ahead"] = n
    listed = _gh_json(row, ["gh", "pr", "list", "--repo", mr.gh_repo(row), "--head", f"plan-{slug}",
                            "--base", default, "--state", "all", "--json", "url,state,mergedAt"], run) or []
    open_ = [p for p in listed if str(p.get("state", "")).upper() == "OPEN"]
    merged = [p for p in listed if str(p.get("state", "")).upper() == "MERGED" or p.get("mergedAt")]
    if open_:
        return {**item, "action": "reuse", "pr": open_[0]["url"]}
    if merged:
        return {**item, "action": "merged", "pr": merged[0]["url"]}
    if n == 0:
        return {**item, "action": "no-changes"}
    return {**item, "action": "open"}


def closeout_plan(home, slug, run=subprocess.run, fetch=True):
    """The closeout of plan `slug` from the home clone, decided and never
    acted on: every `repos` row in order, then home last. Raises StageStop
    when a clone is missing or its `origin` does not match (all named at
    once), or a `gh` lookup fails."""
    home = Path(home).resolve()
    plan_text = (home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
    ledger_text = (home / ".plan" / "LEDGER.md").read_text(encoding="utf-8")
    repos = mr.parse_repos(plan_text)
    if not repos:
        return {"multi": False}
    clones, problems = {}, []
    for row in repos:
        try:
            clones[row["name"]] = mr.check_clone(home, row, run=run)
        except (mr.StageStop, mr.PlanFormatError) as e:
            problems.append(str(e))
    if problems:
        raise mr.StageStop("; ".join(problems))
    if fetch:
        for row in repos:
            r = mr._git(clones[row["name"]], "fetch", "--quiet", "origin", run=run)
            if r.returncode:
                raise mr.StageStop(f"repo {row['name']}: `git -C {clones[row['name']]} fetch origin` "
                                   f"failed: {r.stderr.strip()}")
    blockers = stage_blockers(home, plan_text, ledger_text, slug, repos, run=run)
    recorded = parse_closeout(ledger_text)
    items = []
    if not blockers:
        items = [repo_action(row, clones[row["name"]], slug, recorded.get(row["name"]), run=run)
                 for row in repos]
    origin = mr._git(home, "remote", "get-url", "origin", run=run)
    home_repo = "/".join((mr.repo_slug(origin.stdout.strip()) or ("", "", ""))[1:]) if origin.returncode == 0 else ""
    closes = closing_lines(home / ".plan", plan_text, home_repo.strip("/"))
    for item in items:
        item["closes"] = [] if item["action"] == "no-changes" else closes[item["name"]]
        if item["action"] == "no-changes":  # it gets no PR to close them from
            closes[""] += closes[item["name"]]
    items.append({"name": home.name, "home": True, "final_merge": home_final_merge(plan_text),
                  "head": f"plan-{slug}", "action": "home", "closes": closes[""]})
    return {"multi": True, "ready": not blockers, "blockers": blockers, "repos": items}


def record_closeout(home, slug, repo, pr_url, run=subprocess.run):
    """Check `pr_url` is `repo`'s PR from plan-<slug> into its default branch
    and write it to `## Closeout PRs` in the home ledger."""
    home = Path(home).resolve()
    plan_text = (home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
    ledger_path = home / ".plan" / "LEDGER.md"
    row = next((r for r in mr.parse_repos(plan_text) if r["name"] == repo), None)
    if row is None:
        raise mr.StageStop(f"repo {repo!r} names no row of {mr.REPOS_HEADING}")
    clone = mr.check_clone(home, row, run=run)
    closeout_pr_state(row, pr_url, slug, default_branch(row, clone, run=run), run=run)
    text = ledger_path.read_text(encoding="utf-8")
    ledger_path.write_text(write_closeout(text, repo, pr_url), encoding="utf-8")
    return {"repo": repo, "pr": pr_url, "ledger": str(ledger_path)}


def cloud_refusal(plan_text):
    """The refusal message when the plan lists other repositories, else None."""
    return CLOUD_REFUSAL if mr.parse_repos(plan_text) else None


def pick_plan(branches, plan=None):
    """The plan branch to drive from `branches` (names, `origin/` dropped).
    `plan` names one by slug; without it exactly one candidate is needed."""
    names = sorted({b.removeprefix("origin/") for b in branches if b.removeprefix("origin/").startswith("plan-")})
    if plan:
        want = plan if plan.startswith("plan-") else f"plan-{plan}"
        if want not in names:
            raise mr.StageStop(f"no branch {want} here or on origin" +
                               (f"; plan branches: {', '.join(names)}" if names else ""))
        return want
    if not names:
        raise mr.StageStop("no plan-* branch here or on origin; bootstrap one with /plan-stages")
    if len(names) > 1:
        raise mr.StageStop(f"several plan branches ({', '.join(names)}); name one with --plan <slug>")
    return names[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--home", default=".")
    p.add_argument("--slug", required=True)
    p.add_argument("--no-fetch", action="store_true")
    r = sub.add_parser("record")
    r.add_argument("--home", default=".")
    r.add_argument("--slug", required=True)
    r.add_argument("--repo", required=True)
    r.add_argument("--pr", required=True)
    c = sub.add_parser("cloud-check")
    c.add_argument("plan")
    k = sub.add_parser("pick-plan")
    k.add_argument("--plan")
    k.add_argument("branches", nargs="*")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "plan":
            out = closeout_plan(args.home, args.slug, fetch=not args.no_fetch)
        elif args.cmd == "record":
            out = record_closeout(args.home, args.slug, args.repo, args.pr)
        elif args.cmd == "cloud-check":
            msg = cloud_refusal(Path(args.plan).read_text(encoding="utf-8"))
            if msg:
                print(f"multi-repo: STOP · {msg}", file=sys.stderr)
                return 1
            return 0
        else:
            print(pick_plan(args.branches, args.plan))
            return 0
    except (mr.StageStop, mr.PlanFormatError, OSError) as e:
        print(f"multi-repo: STOP · {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

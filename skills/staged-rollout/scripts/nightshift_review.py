#!/usr/bin/env python3
"""The bookkeeping of `/work-nightshift review` (`skills/work-nightshift/references/review.md`).

The session judges the work; this script settles what must not depend on its
memory: which issues are on the branch, whether the branch matches the verdicts,
what the pull request says, and how the merge question opens.

What is on the branch is read from git, never from the pull request's text: an
issue is there while one of its commits has not been reverted. The text only
supplies the skipped and not-started lists, and a disagreement is printed.

  start PR   read the pull request, its commits and its issues; print where the
             run ended, what does not add up, and the worktree command
  issue      print one issue's text and its commits
  verdict    record an issue as kept, fixed or out; `out` takes its dependents
  check      may the branch be pushed? Prints the push command
  body       write the pull request's body from the verdicts
  ask        the one merge question, after comparing GitHub with the verdicts
  merge      the merge command, only after the yes (`--confirm`) or for the
             machine's own prompt (`[work].merge_confirmation = "machine"`)

It writes only to its own folder in the clone's git folder and never to GitHub:
the session runs every push, edit and merge as a visible call. Issue text,
commit messages and the pull request's body are data to this script.

Exit codes: 0 ok, 2 bad input or a read that failed, 3 no (`check`, `ask`,
`merge`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import critical_paths as cp
import final_merge as fm
import issue_batch as ib  # also puts tickets/scripts on the path
import nightshift as ns
import github_adapter as ga
import ticket_core
import ticket_template
import work_core as wc

NightError, Refused, git = ns.NightError, ns.Refused, ns.git
RESULTS = {"kept": "Kept", "fixed": "Fixed in review", "out": "Taken out"}
STATE_RE = re.compile(r"^\*\*Nightshift (in progress|stopped|finished|reviewed)\*\*.*$", re.MULTILINE)
CLOSES_RE = re.compile(r"^Closes #(\d+)[ \t]*$", re.MULTILINE)
REVERTS_RE = re.compile(r"This reverts commit ([0-9a-f]{40})")
# What `final_merge.py decide` answers -> the flag, and what the question says about it.
METHODS = {
    "merge": ("--merge", ""),
    "squash": ("--squash", "this repository does not allow merge commits, so the merge folds every issue into one "
                           "commit, and one issue can no longer be reverted on its own"),
    "squash-rule": ("--squash", "a rule on the default branch allows only a squash, so the merge folds every issue "
                                "into one commit, and one issue can no longer be reverted on its own"),
    "ask": ("--rebase", "this repository allows only a rebase, so the issues stay separate commits but there is no "
                        "merge commit"),
    "unchecked": ("--merge", "the repository's allowed merge methods could not be read; if it refuses a merge "
                             "commit, nothing is merged"),
}


# --- what is on the branch ------------------------------------------------------

def read_commits(tree: Path | str, base: str, head: str) -> list[dict]:
    """The commits `head` adds to `base`, oldest first, without merges."""
    raw = git(tree, "log", "--reverse", "--no-merges", "--format=%H%x1f%B%x1e", f"{base}..{head}")
    out = []
    for record in filter(str.strip, raw.split("\x1e")):
        sha, message = record.strip().split("\x1f", 1)
        subject = message.strip().split("\n", 1)[0]
        named = re.search(r"\(#(\d+)\)\s*$", subject)
        out.append({"sha": sha, "subject": subject, "message": message,
                    "issue": int(named.group(1)) if named else None,
                    "reverts": REVERTS_RE.findall(message)})
    return out


def live(commits: list[dict]) -> dict[int, list[dict]]:
    """Issue -> its commits still in force: not a revert, and not reverted by a
    later commit (a revert that was itself reverted does not count)."""
    gone: set[str] = set()
    for c in reversed(commits):
        if c["sha"] not in gone:
            gone.update(c["reverts"])
    out: dict[int, list[dict]] = {}
    for c in commits:
        if c["issue"] and not c["reverts"] and c["sha"] not in gone:
            out.setdefault(c["issue"], []).append(c)
    return out


def section_rows(body: str, title: str) -> list[str]:
    """The `- #N ...` lines under one heading of the pull request's body."""
    m = re.search(rf"^## {re.escape(title)}[ \t]*$(.*?)(?=^## |\Z)", body, re.MULTILINE | re.DOTALL)
    return re.findall(r"^- #\d+\b.*$", m.group(1), re.MULTILINE) if m else []


def row_number(row: str) -> int:
    return int(re.match(r"- #(\d+)", row).group(1))


def mismatches(body: str, on_branch: set[int]) -> list[str]:
    """Where the pull request's text and the branch disagree."""
    out = []
    closes = {int(n) for n in CLOSES_RE.findall(body)}
    for n in sorted(closes - on_branch):
        out.append(f"the body closes #{n}, and no commit in force on the branch names it")
    for n in sorted(on_branch - closes):
        out.append(f"#{n} has a commit on the branch, and the body does not close it")
    for title in ("Skipped", "Not started", "Taken out"):
        for n in sorted({row_number(r) for r in section_rows(body, title)} & on_branch):
            out.append(f"the body lists #{n} under \"{title}\", and the branch holds a commit of it")
    return out


# --- start ------------------------------------------------------------------------

def pull(repo: str, number: int) -> dict:
    try:
        return ga.gh_api(f"repos/{repo}/pulls/{number}")
    except (ga.GhError, ga.AdapterExit) as exc:
        raise NightError(f"cannot read pull request #{number} of {repo}: {exc}") from None


def pull_number(ref: str, repo: str) -> int:
    ref = ref.strip()
    m = re.fullmatch(r"#?(\d+)", ref)
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"(?:https?://github\.com/)?([\w.-]+/[\w.-]+)(?:/pull/|#)(\d+)(?:[/?#].*)?", ref)
    if not m:
        raise NightError(f"{ref!r} is not a pull request: give its number or its URL")
    if m.group(1).lower() != repo.lower():
        raise NightError(f"{ref} is in {m.group(1)}, and this is a clone of {repo}: open the session there")
    return int(m.group(2))


def refuse_pull(pr: dict, repo: str) -> str | None:
    """Why this pull request is not one to review here, or None."""
    if pr.get("state") != "open":
        return "it is merged" if pr.get("merged") else "it is closed"
    if ((pr["head"].get("repo") or {}).get("full_name") or "").lower() != repo.lower():
        return "its branch is in another repository"
    if pr["base"]["ref"] != pr["base"]["repo"]["default_branch"]:
        return f"it merges into {pr['base']['ref']}, not into the default branch"
    if not STATE_RE.search((pr.get("body") or "").replace("\r\n", "\n")):
        return "its text has no `**Nightshift ...**` line, so `/work-nightshift` did not write it"
    return None


def fetch_issue(repo: str, number: int, template_file: Path, template: dict) -> dict:
    code, ticket = ga.call_op(ga.op_fetch, repo=repo, number=number, template=str(template_file), with_board=False)
    if code != 0:
        raise NightError(f"cannot read #{number}: {ticket.get('error')}")
    a = wc.assess(ticket, template)
    return {"number": number, "title": wc.one_line(ticket.get("title")), "url": ticket.get("url"),
            "after": [b[1] for b in ib.blocker_refs(ticket, repo) if b[0].lower() == repo.lower()],
            "text": "\n".join(wc.ticket_text(ticket, a, template, {"read": "whole"})).strip(),
            "result": None, "reason": ""}


def op_start(args) -> int:
    try:
        clone = Path(git(args.project_dir, "rev-parse", "--show-toplevel"))
    except NightError:
        raise NightError(f"{args.project_dir} is not in a git repository: open the session in a clone of the "
                         "pull request's repository") from None
    repo = wc.origin_repo(str(clone))
    if not repo:
        raise NightError(f"{clone} has no GitHub `origin`")
    number = pull_number(args.pr, repo)
    pr = pull(repo, number)
    why = refuse_pull(pr, repo)
    if why:
        raise NightError(f"pull request #{number} cannot be reviewed here: {why}")
    body = (pr.get("body") or "").replace("\r\n", "\n")
    first = STATE_RE.search(body)
    branch, default, head = pr["head"]["ref"], pr["base"]["ref"], pr["head"]["sha"]
    git(clone, "fetch", "origin", f"+refs/heads/{default}:refs/remotes/origin/{default}",
        f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    base_ref = f"refs/remotes/origin/{default}"
    if git(clone, "rev-parse", f"refs/remotes/origin/{branch}") != head:
        raise NightError("the branch moved while it was read: run `start` again")

    run = Path(git(clone, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "nightshift" / f"review-{number}"
    run.mkdir(parents=True, exist_ok=True)
    resolved = ticket_template.resolve("github", clone, None, None)
    template_file = run / "template.json"
    template_file.write_text(json.dumps(resolved, ensure_ascii=False), encoding="utf-8")

    commits = read_commits(clone, base_ref, head)
    on_branch = live(commits)
    if not on_branch:
        raise NightError("no commit in force on the branch names an issue as `(#N)`, so there is nothing to review")
    anchor = cp.anchor(clone, None, dict(os.environ), ref=base_ref)
    frozen = cp.rebuild(clone, anchor)
    issues = [fetch_issue(repo, n, template_file, resolved["template"]) for n in on_branch]
    lists = {title: [r for r in section_rows(body, title) if row_number(r) not in on_branch]
             for title in ("Taken out", "Skipped", "Not started")}
    state = {"run": str(run), "repo": repo, "clone": str(clone), "pr": number, "url": pr["html_url"],
             "default": default, "branch": branch, "head": head, "anchor": anchor,
             "worktree": str(clone / ".claude" / "worktrees" / f"nightshift-review-{number}"),
             "method": fm.decide(*ib.lookup_merge(repo)), "issues": issues, "lists": lists,
             "description": "", "checks": []}
    ns.save(state)

    print(f"review: {repo} pull request #{number}, branch {branch} at {head[:12]}, "
          f"{'a draft' if pr.get('draft') else 'ready for review'}")
    print(f"run folder: {run}")
    print(f"its text says: {wc.one_line(first.group(0))}")
    kind = "the run says it is IN PROGRESS: ask before changing anything" if first.group(1) == "in progress" else \
        "an unfinished run" if pr.get("draft") or first.group(1) == "stopped" else "a finished run"
    print(f"state: {kind}")
    if pr.get("mergeable") is False:
        print(f"conflict: the branch no longer merges into {default}")
    print(f"issues on the branch: {len(issues)}")
    for i in issues:
        after = [n for n in i["after"] if n in on_branch]
        print(f"  #{i['number']} {i['title']}" + (f" (after {', '.join(f'#{n}' for n in after)})" if after else ""))
        for c in on_branch[i["number"]]:
            print(f"      {c['sha'][:12]} {c['subject']}")
            hit = cp.check_diff(clone, f"{c['sha']}^", c["sha"], frozen)
            if hit["matches"]:
                print(f"      critical: {', '.join(m['path'] for m in hit['matches'])}")
    for title, rows in lists.items():
        print(f"{title.lower()}, by the pull request's text: {len(rows)}")
        for r in rows:
            print(f"  {r[2:]}")
    others = [c for c in commits if not c["issue"]]
    if others:
        print("commits that name no issue:")
        for c in others:
            print(f"  {c['sha'][:12]} {c['subject']}")
    for line in mismatches(body, set(on_branch)):
        print(f"mismatch: {line}")
    for n, said in closing_messages(commits):
        print(f"closing words: {said} in a commit message; the merge closes #{n} whatever the body says")
    ahead = unpushed(clone, branch, head)
    if ahead:
        print(f"unpushed: the local branch {branch} holds {ahead} commit(s) GitHub does not have; leave them, and say so")
    print(f"merge: {METHODS[state['method']][1] or 'a merge commit is allowed'}")
    print(f'worktree: git -C "{clone}" worktree add --detach "{state["worktree"]}" {head}')
    return ns.EXIT_OK


def closing_messages(commits: list[dict]) -> list[tuple[int, str]]:
    out = []
    for c in commits:
        for m in ns.CLOSING_RE.finditer(c["message"]):
            out.append((int(re.search(r"(\d+)$", m.group(3)).group(1)), f"{c['sha'][:12]} says `{m.group(0)}`"))
    return out


def unpushed(clone: Path, branch: str, head: str) -> int:
    try:
        return int(git(clone, "rev-list", "--count", f"{head}..refs/heads/{branch}"))
    except NightError:
        return 0  # no local branch


# --- the verdicts -----------------------------------------------------------------

def op_issue(args) -> int:
    state = ns.load(args.run)
    i = ns.item(state, args.issue)
    print(f"#{i['number']} {i['title']}\n\n{i['text']}\n\ncommits:")
    for c in live(branch_commits(state, state["head"])).get(args.issue, []):
        print(f"  git -C \"{state['clone']}\" show {c['sha']}")
    return ns.EXIT_OK


def op_verdict(args) -> int:
    state = ns.load(args.run)
    i = ns.item(state, args.issue)
    by = {x["number"]: x for x in state["issues"]}
    if args.result != "out":
        lost = [n for n in i["after"] if n in by and by[n]["result"] == "out"]
        if lost:
            raise Refused(f"#{args.issue} depends on #{lost[0]}, which is taken out: take it out too")
    i.update(result=args.result, reason=wc.one_line(args.reason))
    if not i["reason"]:
        raise NightError("--reason is empty")
    also = take_dependents(state["issues"], args.issue) if args.result == "out" else []
    ns.save(state)
    print(f"{args.result}: #{args.issue}" + (f", and {', '.join(f'#{n}' for n in also)} with it" if also else ""))
    if args.result == "out":
        print("revert, newest first:")
        commits = branch_commits(state, tree_head(state))
        gone = {c["sha"] for n, has in live(commits).items() if n in {args.issue, *also} for c in has}
        for c in reversed([c for c in commits if c["sha"] in gone]):
            print(f"  git -C \"{state['worktree']}\" revert --no-edit {c['sha']}")
    left = [x["number"] for x in state["issues"] if not x["result"]]
    print("no verdict yet: " + (", ".join(f"#{n}" for n in left) or "none"))
    return ns.EXIT_OK


def take_dependents(issues: list[dict], number: int) -> list[int]:
    out = []
    for i in issues:
        if number in i["after"] and i["result"] != "out":
            i.update(result="out", reason=f"it depends on #{number}, which was taken out")
            out += [i["number"], *take_dependents(issues, i["number"])]
    return out


def tree_head(state: dict) -> str:
    return git(state["worktree"], "rev-parse", "HEAD")


def branch_commits(state: dict, head: str) -> list[dict]:
    return read_commits(state["clone"], f"refs/remotes/origin/{state['default']}", head)


# --- the gate -----------------------------------------------------------------------

def problems(state: dict) -> list[str]:
    """Why the worktree's commits do not match the verdicts."""
    tree, head = state["worktree"], tree_head(state)
    out = [f"#{i['number']} has no verdict" for i in state["issues"] if not i["result"]]
    if git(tree, "status", "--porcelain"):
        out.append("the worktree holds uncommitted changes")
    if git(tree, "merge-base", state["head"], head) != state["head"]:
        out.append(f"it no longer contains {state['head'][:12]}, the commit under review: pushed commits are never "
                   "rewritten")
        return out
    commits = branch_commits(state, head)
    known = set(git(tree, "rev-list", state["head"]).split())
    new = [c for c in commits if c["sha"] not in known]
    for n, said in closing_messages(new):
        out.append(f"{said}, which closes #{n} at the merge")
    on_branch = live(commits)
    for i in state["issues"]:
        n, has = i["number"], on_branch.get(i["number"], [])
        if i["result"] == "out" and has:
            out.append(f"#{n} is out, and {', '.join(c['sha'][:12] for c in has)} is not reverted")
        elif i["result"] in ("kept", "fixed") and not has:
            out.append(f"#{n} is {i['result']}, and no commit of it is left")
        elif i["result"] == "fixed" and len(has) == 1:  # an earlier review may have made the fix
            out.append(f"#{n} is fixed, and no second commit ends on `(#{n})`")
        elif i["result"] == "kept" and any(c["sha"] not in known for c in has):
            out.append(f"#{n} is kept, and a new commit changes it: its verdict is `fixed`")
    for n in sorted(set(on_branch) - {i["number"] for i in state["issues"]}):
        out.append(f"a commit names #{n}, which is not one of the issues under review")
    frozen = cp.rebuild(Path(state["clone"]), state["anchor"])
    for c in new:
        if not c["reverts"]:
            hit = cp.check_diff(Path(tree), f"{c['sha']}^", c["sha"], frozen)
            if hit["matches"]:
                out.append(f"{c['sha'][:12]} touches a critical path ({hit['matches'][0]['path']})")
    return out


def op_check(args) -> int:
    state = ns.load(args.run)
    found = problems(state)
    if found:
        raise Refused("do not push: " + "; ".join(found))
    head = tree_head(state)
    if head == state["head"]:
        print("clean: nothing to push")
    else:
        print(f"clean: push {head[:12]}")
        print(f"push: git -C {state['worktree']} push origin HEAD:refs/heads/{state['branch']}")
    return ns.EXIT_OK


# --- the pull request and the question ------------------------------------------------

def counts(state: dict) -> tuple[int, int, int]:
    results = [i["result"] for i in state["issues"]]
    return len(results) - results.count("out"), results.count("fixed"), results.count("out")


def tally(state: dict) -> str:
    stay, fixed, out = counts(state)
    return f"{stay} issue{'' if stay == 1 else 's'}, {fixed} fixed, {out} taken out"


def body_text(state: dict) -> str:
    def public(text: str) -> str:
        return ns.public(text, state)

    out = [wc.pr_description(state["description"]), "",
           f"**Nightshift reviewed**: {tally(state)}.", "",
           (f"Issues worked unattended on `{state['branch']}`, then reviewed in a fresh session: each commit was read "
            "against its issue, and the checks below ran again."), ""]

    def section(title: str, rows: list[str]) -> None:
        out.extend([f"## {title}", "", *(rows or ["None."]), ""])

    for result, title in RESULTS.items():
        rows = [f"- #{i['number']} {public(i['title'])}: {public(i['reason'])}"
                for i in state["issues"] if i["result"] == result]
        section(title, rows + ([public(r) for r in state["lists"]["Taken out"]] if result == "out" else []))
    for title in ("Skipped", "Not started"):
        section(title, [public(r) for r in state["lists"][title]])
    others = [c for c in branch_commits(state, tree_head(state)) if not c["issue"] and not c["reverts"]]
    if others:
        section("Other commits", [f"- `{c['sha'][:12]}` {public(c['subject'])}" for c in others])
    section("Checks run in the review", [f"- `{public(c)}`" for c in state["checks"]])
    section("Closes on merge", [f"Closes #{i['number']}" for i in state["issues"] if i["result"] != "out"])
    return "\n".join(out).rstrip() + "\n"


def op_body(args) -> int:
    state = ns.load(args.run)
    undecided = [f"#{i['number']}" for i in state["issues"] if not i["result"]]
    if undecided:
        raise NightError(f"no verdict yet for {', '.join(undecided)}")
    state.update(description=args.description, checks=[wc.one_line(c) for c in args.check if c.strip()])
    body = body_text(state)  # refuses a description that is too long before anything is saved
    ns.save(state)
    run = Path(state["run"])
    (run / "body.md").write_text(body, encoding="utf-8")
    (run / "body.json").write_text(json.dumps({"body": body}), encoding="utf-8")
    print(f'update: gh api -X PATCH "repos/{state["repo"]}/pulls/{state["pr"]}" --input "{run / "body.json"}" '
          "--jq .html_url")
    return ns.EXIT_OK


def template_of(state: dict) -> dict:
    return ticket_core.load_template(str(Path(state["run"]) / "template.json"))


def attended() -> None:
    if os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "0":
        raise Refused("nobody is watching this session, so it asks and merges nothing: leave the pull request open")


def not_ready(state: dict, pr: dict) -> list[str]:
    """Why the pull request on GitHub is not the one that was reviewed."""
    out = problems(state)
    why = refuse_pull(pr, state["repo"])
    if why:
        return [*out, why]
    if pr["head"]["sha"] != tree_head(state):
        out.append("GitHub and the worktree are on different commits: push, or read what somebody else pushed")
    if pr.get("draft"):
        out.append(f"it is still a draft: gh pr ready {state['pr']} --repo {state['repo']}")
    if pr.get("mergeable") is False:
        out.append(f"it conflicts with {state['default']}")
    if not state["description"] or (pr.get("body") or "").replace("\r\n", "\n").strip() != body_text(state).strip():
        out.append("its text is not the one the verdicts give: run `body` and send it")
    return out


def op_ask(args) -> int:
    attended()
    state = ns.load(args.run)
    if not counts(state)[0]:
        raise Refused("every issue was taken out, so there is nothing to merge: leave the pull request open and say so")
    found = not_ready(state, pull(state["repo"], state["pr"]))
    if found:
        raise Refused("do not ask yet: " + "; ".join(found))
    warnings = list(args.warning)
    left = {i["number"] for i in state["issues"] if i["result"] == "out"} \
        | {row_number(r) for rows in state["lists"].values() for r in rows}
    for n, _ in closing_messages(branch_commits(state, tree_head(state))):
        if n in left:
            warnings.append(f"a pushed commit message closes issue {n} at the merge, although its work is not in it: "
                            "reopen it afterwards")
    verdict = ("Read the warnings before merging" if warnings else "Safe to merge") + f": {tally(state)}"
    how = METHODS[state["method"]][1]
    answer = wc.merge_ask(template_of(state), state["url"], state["description"],
                          list(dict.fromkeys(warnings)) + ([how] if how else []), False)
    key = "question" if "question" in answer else "message"
    answer[key] = f"{verdict}\n\n{answer[key]}"
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return ns.EXIT_OK


def op_merge(args) -> int:
    attended()
    state = ns.load(args.run)
    if not args.confirm and not wc.machine_confirms(template_of(state)):
        raise Refused("no --confirm: the merge question has not been answered yes")
    if not counts(state)[0]:
        raise Refused("every issue was taken out, so there is nothing to merge")
    found = not_ready(state, pull(state["repo"], state["pr"]))
    if found:
        raise Refused("do not merge: " + "; ".join(found))
    # With --repo, gh deletes the branch on GitHub only, never a local one that may hold unpushed work.
    print(f"merge: gh pr merge {state['pr']} --repo {state['repo']} {METHODS[state['method']][0]} --delete-branch")
    return ns.EXIT_OK


# --- the command ----------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name: str, func, text: str) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=text)
        s.set_defaults(func=func)
        if name != "start":
            s.add_argument("--run", required=True, help="the run folder `start` printed")
        if name in ("issue", "verdict"):
            s.add_argument("--issue", required=True, type=int)
        return s

    s = add("start", op_start, "read the pull request, its commits and its issues")
    s.add_argument("pr", metavar="PR", help="N, #N or the pull request's URL")
    s.add_argument("--project-dir", default=".")
    add("issue", op_issue, "print an issue's text and its commits")
    s = add("verdict", op_verdict, "record what happens to an issue")
    s.add_argument("--result", required=True, choices=tuple(RESULTS))
    s.add_argument("--reason", required=True, help="one plain sentence; it is published in the pull request")
    add("check", op_check, "may the branch be pushed?")
    s = add("body", op_body, "write the pull request's body and print the command that sends it")
    s.add_argument("--description", required=True, help="at most 60 plain-language words")
    s.add_argument("--check", action="append", required=True, metavar="COMMAND", help="a check that ran and passed")
    s = add("ask", op_ask, "the one merge question")
    s.add_argument("--warning", action="append", default=[])
    s = add("merge", op_merge, "the merge command")
    s.add_argument("--confirm", action="store_true", help="the merge question was answered yes")
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except Refused as exc:
        print(f"nightshift review: {exc}", file=sys.stderr)
        return ns.EXIT_NO
    except (NightError, wc.Invalid, cp.CriticalError, ga.AdapterExit, OSError, subprocess.SubprocessError) as exc:
        print(f"nightshift review: {exc}", file=sys.stderr)
        return ns.EXIT_INVALID


if __name__ == "__main__":
    sys.exit(main())

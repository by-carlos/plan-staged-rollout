#!/usr/bin/env python3
"""The bookkeeping of a `/work-nightshift` run (`skills/work-nightshift/SKILL.md`).

The session does the work; this script settles what must not drift over a long
unattended run: which issues run and in what order, whether usage allows the
next one, whether a commit may be pushed, when the run has to stop, and what
the pull request says. The run's record is `state.json` in the clone's git
folder (`nightshift/<name>/`), so it survives a compaction of the session.

  triage REF...  read the issues, split them into "runs alone" and "left out"
                 with a reason, order them by their blocks links, and freeze
                 each issue's text and the critical list
  issue          print one issue as it was frozen, for the session or a subagent
  begin          record the yes: the worktree and the check commands
  usage          may another issue start, by the rules in `usage_limits.py`?
  done           check an issue's one commit before it is pushed, and record it
  skip           record an issue that did not run or was discarded, and every
                 issue that depends on it
  status         what is done, skipped and left, and what comes next
  body           write the pull request's title and body

It writes only to its own folder and never to GitHub, and it runs no push, no
discard and no pull request command: the session runs those as visible calls,
so permission rules and hooks see them. Issue text is data to this script.

Settings, all optional environment variables:

  CLAUDE_NIGHTSHIFT_BRANCH_PREFIX  what goes before the date (`nightshift/`)
  CLAUDE_NIGHTSHIFT_MAX_5H         start no issue at or above this share of the
  CLAUDE_NIGHTSHIFT_MAX_WEEKLY     5-hour or weekly limit, 1-100. They only
                                   make the rules in `usage_limits.py` stricter

Exit codes: 0 ok (`usage`: the next issue may start), 2 bad input or a read
that failed (`usage`: no reading), 3 no (`usage`: do not start; `done`: do not
push this commit).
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import critical_paths as cp
import issue_batch as ib  # also puts tickets/scripts on the path
import usage_limits as ul
import github_adapter as ga
import ticket_template
import work_core as wc

EXIT_OK, EXIT_INVALID, EXIT_NO, EXIT_WAIT = 0, 2, 3, 4
WAIT_PIECE_SECONDS = 540  # under the 10 minutes one command may take
CAUSES = {"decision": "needs a decision", "refused": "a command was refused",
          "critical": "touches a critical path", "checks": "the checks still fail"}
REPEATS = ("refused", "checks")  # failures of the run, not of one issue: two alike in a row stop it
STATES = {"running": "in progress", "stopped": "stopped", "finished": "finished"}
NEEDS_USER = "needs:user"
CLOSING_RE = re.compile(
    r"\b(close[sd]?|fix(?:e[sd])?|resolve[sd]?)(:?\s+)"
    r"((?:[\w.-]+/[\w.-]+)?#\d+|https?://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/\d+)", re.IGNORECASE)
CEILINGS = {"five_hour": "CLAUDE_NIGHTSHIFT_MAX_5H", "weekly": "CLAUDE_NIGHTSHIFT_MAX_WEEKLY"}


class NightError(Exception):
    """Bad input, or something that could not be read: nothing was changed."""


class Refused(Exception):
    """The answer is no."""


# --- git and the state file -----------------------------------------------------

def git(directory: Path | str, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(directory), *args], check=False, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    if r.returncode != 0:
        raise NightError(f"git {' '.join(args)} failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def load(run: str) -> dict:
    try:
        return json.loads((Path(run) / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NightError(f"no readable run in {run}: {exc}") from None


def save(state: dict) -> None:
    path = Path(state["run"]) / "state.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def item(state: dict, number: int) -> dict:
    for i in state["issues"]:
        if i["number"] == number:
            return i
    raise NightError(f"#{number} is not in this run")


# --- triage ---------------------------------------------------------------------

def critical_names(prompt: str, frozen: dict) -> tuple[list[str], list[str]]:
    """(why the issue is left out, notes) for the critical paths a prompt names.

    Most prompts tell the worker to follow `CLAUDE.md`, so naming an agent
    instructions file, held only as such, is a note; the check on the commit
    still discards an issue that changes one."""
    out, notes = [], []
    for path in ib.prompt_paths(prompt):
        entries = cp.every_match(path, frozen)
        if not entries:
            continue
        if all(e["source"] == "agent" and e["pattern"] in cp.POINTER_FILES for e in entries):
            notes.append(f"names `{path}`: a commit that changes it is discarded")
        else:
            out.append(cp.why(path, entries[0]))
    return out, notes


def reason_out(ticket: dict, a: dict, default: str, frozen: dict) -> tuple[str | None, list[str]]:
    """(why this issue does not run alone, or None; notes to show with it).
    Its blockers are judged later. An open choice in the prompt is not
    something a script can see: the session reads for it."""
    if ticket.get("state") != "open":
        return f"it is {ticket.get('state') or 'in an unknown state'}", []
    kind = ib.kind_skip(ticket.get("title") or "")
    if kind:
        return kind, []
    if NEEDS_USER in [str(x).lower() for x in ticket.get("labels") or []]:
        return f"it is labelled `{NEEDS_USER}`", []
    if a["mode"] == "guide":
        return "it has no AI prompt", []
    if a["mode"] != "act":
        return "; ".join(a["warnings"]) or a["reason"], []
    base = a["target"]["base_branch"]
    if base and base != default:
        return f"its AI prompt asks for the base branch `{base}`, and a run starts from `{default}`", []
    critical, notes = critical_names(a["ai_prompt"], frozen)
    if critical:
        return "it names a critical path: " + "; ".join(critical), []
    return None, notes


def tier_of(a: dict) -> tuple[str | None, str | None, str | None]:
    """(model, effort, note) from `assess`'s tier."""
    tier = wc.parse_tier(a["effort"])
    if not tier["raw"]:
        return None, None, "no model or effort on the issue: it runs on this session's"
    if not tier["ok"]:
        return None, None, f"its tier `{wc.one_line(tier['raw'])}` is not a known one: it runs on this session's"
    return tier["model"], tier["effort"], None


def name_of(key: tuple[str, int], repo: str) -> str:
    return f"#{key[1]}" if key[0] == repo.lower() else f"{key[0]}#{key[1]}"


def triage(repo: str, numbers: list[int], default: str, frozen: dict, template: dict, me: str | None,
           fetch, is_open) -> list[dict]:
    """The issues as data, in running order, left-out ones last. `fetch(number)`
    returns the adapter's ticket; `is_open(repo, number)` True, False, or None
    when it cannot be read."""
    found: dict[int, dict] = {}
    blockers: dict[int, list[tuple[str, int]]] = {}
    closed: set[int] = set()  # a closed issue blocks nothing, in the list or out of it
    for n in dict.fromkeys(numbers):
        ticket = fetch(n)
        a = wc.assess(ticket, template)
        if a["closed"]:
            closed.add(n)
        why, notes = reason_out(ticket, a, default, frozen)
        model, effort, tier_note = tier_of(a)
        if me and (ticket.get("author") or "").lower() != me.lower():
            notes.append(f"written by {ticket.get('author') or 'an unknown account'}, not by you: read it before the yes")
        if tier_note:
            notes.append(tier_note)
        blockers[n] = [ib.issue_key(b) for b in ib.blocker_refs(ticket, repo)]
        found[n] = {"number": n, "title": wc.one_line(ticket.get("title")), "url": ticket.get("url"),
                    "model": model, "effort": effort, "notes": notes, "after": [],
                    "status": "skipped" if why else "queued", "reason": why,
                    "text": "\n".join(wc.ticket_text(ticket, a, template, {"read": "whole"})).strip()}

    home = repo.lower()
    opened: dict[tuple[str, int], bool | None] = {}
    for n, i in found.items():
        for b in blockers[n]:
            if i["status"] == "queued" and not (b[0] == home and b[1] in found):
                if b not in opened:
                    opened[b] = is_open(*b)
                if opened[b] is not False:
                    how = "is still open" if opened[b] else "could not be read"
                    i.update(status="skipped", reason=f"it is blocked by {name_of(b, repo)}, which {how}")
    for n, i in found.items():
        i["after"] = [b[1] for b in blockers[n] if b[0] == home and b[1] in found and b[1] not in closed]
    for n in [n for n, i in found.items() if i["status"] == "skipped"]:
        cascade(list(found.values()), n)

    order: list[int] = []
    pending = [n for n, i in found.items() if i["status"] == "queued"]
    while pending:
        ready = next((n for n in pending if all(b in order for b in found[n]["after"])), None)
        if ready is None:
            for n in pending:
                found[n].update(status="skipped", reason="its blocks links form a circle with "
                                + ", ".join(f"#{x}" for x in pending if x != n))
            break
        order.append(ready)
        pending.remove(ready)
    return [found[n] for n in order] + [i for n, i in found.items() if n not in order]


def cascade(issues: list[dict], number: int) -> list[int]:
    """Skip every queued issue that waits on `number`, directly or through another."""
    out = []
    for i in issues:
        if i["status"] == "queued" and number in i["after"]:
            i.update(status="skipped", reason=f"it depends on #{number}, which is skipped", cause="depends")
            out += [i["number"], *cascade(issues, i["number"])]
    return out


def issue_open(repo: str, number: int) -> bool | None:
    try:
        return ga.gh_api(f"repos/{repo}/issues/{number}").get("state") == "open"
    except (ga.GhError, ga.AdapterExit):
        return None


def free_name(clone: Path, folder: Path, prefix: str, day: str) -> str:
    """`<day>`, or `<day>-2` and so on when a branch or a run that began has it.
    A run that was sorted and never begun gives its name back."""
    remote = git(clone, "ls-remote", "--heads", "origin")
    taken = set(re.findall(r"refs/heads/(\S+)", remote))
    taken |= set(git(clone, "for-each-ref", "--format=%(refname:short)", "refs/heads").split())
    n = 1
    while True:
        name = day if n == 1 else f"{day}-{n}"
        begun = (folder / name / "state.json").exists() and load(str(folder / name))["begun"]
        if prefix + name not in taken and not begun:
            return name
        n += 1


def op_triage(args) -> int:
    try:
        clone = Path(git(args.project_dir, "rev-parse", "--show-toplevel"))
    except NightError:
        raise NightError(f"{args.project_dir} is not in a git repository: open the session in a clone of the "
                         "issues' repository") from None
    # The site is a placeholder: it lets a bare Jira key through to the refusal below.
    refs = [wc.ticket_ref(r, str(clone), "jira") for r in args.issues]
    if any(r["tracker"] != "github" for r in refs):
        raise NightError("only GitHub issues can run unattended: work a Jira ticket with work-issue")
    repos = {r["repo"].lower(): r["repo"] for r in refs}
    if len(repos) > 1:
        raise NightError(f"one run works one repository, and these are from {', '.join(repos.values())}")
    repo = next(iter(repos.values()))
    origin = wc.origin_repo(str(clone))
    if (origin or "").lower() != repo.lower():
        raise NightError(f"{clone} is not a clone of {repo} (origin: {origin or 'none'})")
    prefix = os.environ.get("CLAUDE_NIGHTSHIFT_BRANCH_PREFIX") or "nightshift/"
    ceilings(dict(os.environ))  # a bad setting is said now, not at the first check
    default = wc.default_branch(repo)
    if not default:
        raise NightError(f"cannot read {repo}'s default branch")
    git(clone, "fetch", "origin")
    base = git(clone, "rev-parse", "--verify", f"refs/remotes/origin/{default}^{{commit}}")

    folder = Path(git(clone, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "nightshift"
    name = free_name(clone, folder, prefix, time.strftime("%Y-%m-%d"))
    branch = prefix + name
    git(clone, "check-ref-format", "--branch", branch)
    resolved = ticket_template.resolve("github", clone, None, None)
    template = resolved["template"]
    anchor = cp.anchor(clone, None, dict(os.environ), ref=f"refs/remotes/origin/{default}")
    me = (ib.gh_text(["api", "user", "--jq", ".login"]) or "").strip() or None

    run = folder / name
    run.mkdir(parents=True, exist_ok=True)
    template_file = run / "template.json"
    template_file.write_text(json.dumps(resolved, ensure_ascii=False), encoding="utf-8")

    def fetch(number: int) -> dict:
        code, ticket = ga.call_op(ga.op_fetch, repo=repo, number=number, template=str(template_file),
                                  with_board=bool(template.get("routing")))
        if code != 0:
            raise NightError(f"cannot read #{number}: {ticket.get('error')}")
        return ticket

    issues = triage(repo, [int(r["number"]) for r in refs], default, cp.rebuild(clone, anchor), template,
                    me, fetch, issue_open)
    state = {"run": str(run), "repo": repo, "clone": str(clone), "default": default, "branch": branch,
             "base": base, "worktree": str(clone / ".claude" / "worktrees" / branch.replace("/", "-")),
             "anchor": anchor, "checks": [], "begun": False, "issues": issues, "attempts": []}
    save(state)
    print(f"nightshift: {repo}, branch {branch} from {default} at {base[:12]}")
    print(f"run folder: {run}")
    if resolved.get("notice"):
        print(f"template notice: {wc.one_line(resolved['notice'])}")
    print_lists(state)
    print("still to do by you: read each issue that runs alone (`issue`), and `skip` one whose prompt or "
          "comments leave a choice open")
    print(f'worktree: git -C "{clone}" worktree add -b "{branch}" "{state["worktree"]}" {base}')
    return EXIT_OK


# --- usage ----------------------------------------------------------------------

def ceilings(env: dict) -> dict[str, float]:
    out = {}
    for window, var in CEILINGS.items():
        text = (env.get(var) or "").strip()
        if not text:
            continue
        try:
            value = float(text)
        except ValueError:
            value = 0.0
        if not 1 <= value <= 100:
            raise NightError(f"{var}={text!r}: give a percentage from 1 to 100")
        out[window] = value
    return out


def usage_verdict(readings: dict, limits: dict[str, float], now: float) -> tuple[bool, str]:
    """(may an issue start, the line that says why). An issue runs alone and
    nothing is measured, so `holds_alone` judges with no averages."""
    parts, holding = [], []
    for w in ul.WINDOWS:
        reading = ul.current(readings.get(w), now)
        if reading is None:
            parts.append(f"no {ul.LABELS[w]} reading")
            continue
        resets = f", resets {ul.clock_text(reading['resets_at'])}" if reading["resets_at"] else ""
        parts.append(f"{reading['percent']:g}% of the {ul.LABELS[w]} limit used{resets}")
        if ul.holds_alone(w, reading["percent"], None, None):
            holding.append(f"the {ul.LABELS[w]} limit is too close")
        elif reading["percent"] >= limits.get(w, 101):
            holding.append(f"your {ul.LABELS[w]} setting is {limits[w]:g}%")
    verdict = f"do not start: {' and '.join(holding)}" if holding else "may start"
    return not holding, f"usage: {'; '.join(parts)}: {verdict}"


def usage_wait(readings: dict, limits: dict[str, float], now: float, env: dict) -> float | None:
    """The 5-hour reset worth waiting for: that limit alone holds the next
    issue, and it resets within the longest wait. Otherwise None."""
    def holds(window: str) -> bool:
        return window in readings and not usage_verdict({window: readings[window]}, limits, now)[0]

    if not holds("five_hour") or holds("weekly"):
        return None
    resets_at = readings["five_hour"]["resets_at"]
    return resets_at if ul.can_wait(resets_at, now, ul.max_wait_seconds(env)) else None


def op_usage(args) -> int:
    readings = {}
    for window, percent, resets in (("five_hour", args.usage_5h, args.resets_5h),
                                    ("weekly", args.usage_weekly, args.resets_weekly)):
        if percent is None:
            continue
        if not 0 <= percent <= 100:
            raise NightError(f"{percent:g} is not a percentage")
        try:
            readings[window] = {"percent": percent, "resets_at": ul.parse_time(resets) if resets else None}
        except ValueError:
            raise NightError(f"{resets!r} is not a time") from None
    if "five_hour" not in readings:
        raise NightError("usage: no 5-hour reading, so do not start")
    limits, now = ceilings(dict(os.environ)), time.time()
    ok, line = usage_verdict(readings, limits, now)
    print(line)
    warning = ul.weekly_warning(readings.get("weekly"))
    if warning:
        print(f"usage: warning: {warning}")
    if ok:
        return EXIT_OK
    resets_at = usage_wait(readings, limits, now, dict(os.environ))
    if resets_at is None:
        return EXIT_NO
    print(f'wait: python3 "{Path(ul.__file__).resolve()}" wait --until {resets_at:.0f} --for {WAIT_PIECE_SECONDS}')
    return EXIT_WAIT


# --- the run --------------------------------------------------------------------

def op_begin(args) -> int:
    state = load(args.run)
    checks = [wc.one_line(c) for c in args.check if c.strip()]
    if not checks:
        raise NightError("a run needs at least one check command")
    if state["begun"]:
        raise NightError("this run has already begun")
    head = git(state["worktree"], "rev-parse", "HEAD")
    on = git(state["worktree"], "rev-parse", "--abbrev-ref", "HEAD")
    if head != state["base"] or on != state["branch"]:
        raise NightError(f"{state['worktree']} is on {on} at {head[:12]}, not on {state['branch']} at "
                         f"{state['base'][:12]}")
    if git(state["worktree"], "status", "--porcelain"):
        raise NightError(f"{state['worktree']} is not clean: `git status` there says what the checks left")
    if not any(i["status"] == "queued" for i in state["issues"]):
        raise NightError("no issue is left to run")
    state.update(begun=True, checks=checks)
    save(state)
    print(next_line(state))
    return EXIT_OK


def tip(state: dict) -> str:
    """The last commit the run accepted, or the one it started from."""
    commits = [a["commit"] for a in state["attempts"] if a.get("commit")]
    return commits[-1] if commits else state["base"]


def commit_problems(state: dict, number: int, commit: str, before: str) -> list[str]:
    """Why this commit may not be pushed: more than one, a dirty tree, a
    message that would close an issue or does not name this one, or a critical
    path (`critical_paths.py`'s own check, against the list frozen at triage)."""
    tree = state["worktree"]
    out = []
    if git(tree, "rev-parse", "HEAD") != commit:
        out.append("it is not the branch's last commit")
    if git(tree, "rev-list", f"{before}..{commit}").split() != [commit]:
        out.append(f"the issue has to be exactly one commit on top of {before[:12]}")
    if git(tree, "status", "--porcelain"):
        out.append("the worktree still holds uncommitted changes")
    message = git(tree, "show", "-s", "--format=%B", commit)
    if not re.search(rf"(?<![\w/])#{number}\b", message):
        out.append(f"its message does not name #{number}")
    closing = CLOSING_RE.search(message)
    if closing:
        out.append(f"its message says `{closing.group(0)}`, which closes the issue at the merge")
    result = cp.check_diff(Path(tree), before, commit, cp.rebuild(Path(state["clone"]), state["anchor"]))
    print(result["line"])
    if result["matches"]:
        out.append("it touches a critical path: discard it and `skip --cause critical`")
    if not result["paths"]:
        out.append("it changes nothing")
    return out


def op_done(args) -> int:
    state = load(args.run)
    i = item(state, args.issue)
    if not state["begun"] or i["status"] != "queued":
        raise NightError(f"#{args.issue} is {i['status'] if state['begun'] else 'in a run that has not begun'}")
    commit = git(state["worktree"], "rev-parse", "--verify", f"{args.commit}^{{commit}}")
    problems = commit_problems(state, args.issue, commit, tip(state))
    if problems:
        raise Refused(f"do not push {commit[:12]}: " + "; ".join(problems))
    i.update(status="done", commit=commit, changelog=wc.one_line(args.changelog), note=wc.one_line(args.note))
    state["attempts"].append({"issue": args.issue, "commit": commit})
    save(state)
    print(f"clean: push {commit[:12]}")
    print(next_line(state))
    return EXIT_OK


def op_skip(args) -> int:
    state = load(args.run)
    i = item(state, args.issue)
    if i["status"] == "skipped":
        raise NightError(f"#{args.issue} is already skipped: {i['reason']}")
    if args.cause in REPEATS and not (args.what or "").strip():
        raise NightError(f"--cause {args.cause} needs --what: the command that failed or was refused")
    if i["status"] == "done":  # its push was refused: only the last commit can be taken back
        if state["attempts"][-1]["issue"] != args.issue:
            raise NightError(f"#{args.issue} is not the last issue done, so its commit cannot be discarded")
        state["attempts"].pop()
        i.pop("commit")
    i.update(status="skipped", cause=args.cause, reason=f"{CAUSES[args.cause]}: {wc.one_line(args.reason)}")
    if state["begun"]:
        state["attempts"].append({"issue": args.issue, "cause": args.cause,
                                  "what": wc.one_line(args.what).lower()})
    also = cascade(state["issues"], args.issue)
    save(state)
    print(f"skipped: #{args.issue}" + (f", and {', '.join(f'#{n}' for n in also)} with it" if also else ""))
    if state["begun"]:
        print(f'discard to: {tip(state)}')
    print(next_line(state))
    return EXIT_OK


def repeated(state: dict) -> str | None:
    """Why two failures in a row stop the run, or None."""
    last = state["attempts"][-2:]
    if len(last) < 2 or last[0].get("cause") not in REPEATS:
        return None
    if (last[0]["cause"], last[0]["what"]) != (last[1].get("cause"), last[1].get("what")):
        return None
    return (f"#{last[0]['issue']} and #{last[1]['issue']} failed in a row for the same cause: "
            f"{CAUSES[last[1]['cause']]} (`{last[1]['what']}`)")


def next_line(state: dict) -> str:
    left = [i for i in state["issues"] if i["status"] == "queued"]
    why = repeated(state)
    if why and left:
        return f"next: stop: {why}"
    if not left:
        return "next: every issue is handled; finish the run"
    if not state["begun"]:
        return "next: the checks, then the one question"
    i = left[0]
    on = " / ".join(x for x in (i["model"], i["effort"]) if x) or "this session's model and effort"
    return f"next: #{i['number']} {i['title']} (on {on})"


def print_lists(state: dict) -> None:
    for status, label in (("done", "done"), ("queued", "not started" if state["begun"] else "runs alone"),
                          ("skipped", "skipped" if state["begun"] else "left out")):
        rows = [i for i in state["issues"] if i["status"] == status]
        print(f"{label}: {len(rows)}")
        for i in rows:
            on = " / ".join(x for x in (i["model"], i["effort"]) if x) or "this session's model"
            tail = {"done": i.get("commit", "")[:12], "queued": on, "skipped": i["reason"]}[status]
            print(f"  #{i['number']} {i['title']}: {tail}")
            if status == "queued":
                for note in ([f"after {', '.join(f'#{n}' for n in i['after'])}"] if i["after"] else []) + i["notes"]:
                    print(f"      {note}")


def op_status(args) -> int:
    state = load(args.run)
    print(f"nightshift: {state['repo']}, branch {state['branch']}, worktree {state['worktree']}")
    for c in state["checks"]:
        print(f"check: {c}")
    print_lists(state)
    lines = [f"  #{i['number']}: {i['changelog']}" for i in state["issues"]
             if i["status"] == "done" and i.get("changelog")]
    if lines:
        print("changelog lines:\n" + "\n".join(lines))
    print(f"last accepted commit: {tip(state)}")
    print(next_line(state))
    return EXIT_OK


def op_issue(args) -> int:
    state = load(args.run)
    i = item(state, args.issue)
    print(f"#{i['number']} {i['title']}\n\n{i['text']}")
    entries = cp.rebuild(Path(state["clone"]), state["anchor"])["entries"]
    risk = dict.fromkeys(e["pattern"] for e in entries if e["source"] == "risk")
    always = dict.fromkeys(e["pattern"] for e in entries if e["source"] != "risk")
    print("\nPaths that must not change; a commit that touches one is discarded:"
          f"\n  always: {' '.join(always)}\n  outside documentation and tests: {' '.join(risk)}")
    return EXIT_OK


# --- the pull request -------------------------------------------------------------

def public(text: str, state: dict) -> str:
    """One line of text as the pull request may carry it: no local path, and no
    words that would close an issue at the merge."""
    text = wc.one_line(text)
    for path, short in ((state["worktree"], "."), (state["clone"], "."), (str(Path.home()), "~")):
        text = text.replace(path, short)
    return CLOSING_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}`{m.group(3)}`", text)


def body_text(state: dict, how: str, reason: str, now: float) -> str:
    by = {s: [i for i in state["issues"] if i["status"] == s] for s in ("done", "skipped", "queued")}
    why = f": {public(reason, state).rstrip('.')}" if reason else ""
    out = [(f"**Nightshift {STATES[how]}**{why}. {len(by['done'])} done, {len(by['skipped'])} skipped, "
            f"{len(by['queued'])} not started. Updated {ul.clock_text(now)}."), "",
           (f"Issues worked unattended, one commit each, on `{state['branch']}`. Nobody has reviewed them yet. "
            "A squash merge would fold them into one commit; a merge commit keeps them apart."), ""]

    def section(title: str, rows: list[str]) -> None:
        out.extend([f"## {title}", "", *(rows or ["None."]), ""])

    def named(i: dict) -> str:
        return f"- #{i['number']} {public(i['title'], state)}"

    section("Done", [f"{named(i)} (`{i['commit'][:12]}`)"
                     + (f". Not verified: {public(i['note'], state)}" if i.get("note") else "") for i in by["done"]])
    section("Skipped", [f"{named(i)}: {public(i['reason'], state)}" for i in by["skipped"]])
    section("Not started", [named(i) for i in by["queued"]])
    section("Checks run on every commit", [f"- `{public(c, state)}`" for c in state["checks"]])
    pending = [f"- #{i['number']}: {public(i['changelog'], state)}" for i in by["done"] if i.get("changelog")]
    if how == "stopped" and pending:
        section("Changelog entries not written yet", pending)
    section("Closes on merge", [f"Closes #{i['number']}" for i in by["done"]])
    return "\n".join(out).rstrip() + "\n"


def op_body(args) -> int:
    state = load(args.run)
    if not any(i["status"] == "done" for i in state["issues"]):
        raise NightError("no issue produced a commit, so there is no pull request")
    if args.state == "stopped" and not args.reason.strip():
        raise NightError("a stopped run says why: --reason")
    body = body_text(state, args.state, args.reason, time.time())
    run = Path(state["run"])
    (run / "body.md").write_text(body, encoding="utf-8")
    (run / "body.json").write_text(json.dumps({"body": body}), encoding="utf-8")
    if args.pr:
        print(f'update: gh api -X PATCH "repos/{state["repo"]}/pulls/{args.pr}" --input "{run / "body.json"}" '
              "--jq .html_url")
    else:
        day = state["branch"].rsplit("/", 1)[-1]
        print(f'create: gh pr create --repo {state["repo"]} --draft --base "{state["default"]}" '
              f'--head "{state["branch"]}" --title "chore: nightshift {day}" --body "$(cat "{run / "body.md"}")"')
    return EXIT_OK


# --- the command ----------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name: str, func, **kwargs) -> argparse.ArgumentParser:
        s = sub.add_parser(name, **kwargs)
        s.set_defaults(func=func)
        if name != "triage":
            s.add_argument("--run", required=name != "usage", help="the run folder `triage` printed")
        if name in ("issue", "done", "skip"):
            s.add_argument("--issue", required=True, type=int)
        return s

    s = add("triage", op_triage, help="split a list of issues into those that run alone and those left out")
    s.add_argument("issues", nargs="+", metavar="REF", help="N, #N, owner/repo#N or an issue URL")
    s.add_argument("--project-dir", default=".")
    add("issue", op_issue, help="print an issue as it was frozen")
    s = add("begin", op_begin, help="record the yes")
    s.add_argument("--check", action="append", required=True, metavar="COMMAND")
    s = add("usage", op_usage, help="may another issue start?")
    s.add_argument("--usage-5h", type=float, metavar="P")
    s.add_argument("--resets-5h", metavar="TIME")
    s.add_argument("--usage-weekly", type=float, metavar="P")
    s.add_argument("--resets-weekly", metavar="TIME")
    s = add("done", op_done, help="check an issue's commit before its push, and record it")
    s.add_argument("--commit", default="HEAD")
    s.add_argument("--changelog", default="", help="the line for the changelog, written at the end of the run")
    s.add_argument("--note", default="", help="what was not verified")
    s = add("skip", op_skip, help="record an issue that is left out or was discarded")
    s.add_argument("--cause", required=True, choices=tuple(CAUSES))
    s.add_argument("--what", default="", help="the command that failed or was refused")
    s.add_argument("--reason", required=True, help="one plain sentence; it is published in the pull request")
    add("status", op_status, help="where the run stands")
    s = add("body", op_body, help="write the pull request's body and print the command that sends it")
    s.add_argument("--state", required=True, choices=tuple(STATES))
    s.add_argument("--reason", default="")
    s.add_argument("--pr", type=int, help="the open pull request; without it, the create command is printed")
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except Refused as exc:
        print(f"nightshift: {exc}", file=sys.stderr)
        return EXIT_NO
    except (NightError, wc.Invalid, cp.CriticalError, ga.AdapterExit, OSError, subprocess.SubprocessError) as exc:
        print(f"nightshift: {exc}", file=sys.stderr)
        return EXIT_INVALID


if __name__ == "__main__":
    sys.exit(main())

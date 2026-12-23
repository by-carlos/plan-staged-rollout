#!/usr/bin/env python3
"""The extra commands a `run: to-end` plan may use, and the approval behind them (#473).

A to-end session runs on a fixed allow list (`ALLOWED_TOOLS` in
`plan_run_local.py`). A project whose checks need more, its own build tool for
one, names each command in `.plan/RUN-TOOLS.md`; `references/run-tools.md` is
the format. This module answers three questions:

- **Is the list well formed and allowed?** `rows()` reads the table and
  refuses a command that could post outward directly or start any other
  program (`refuse()`). Every problem is named; no row is dropped silently.
- **Did a person approve exactly this list?** `check()` compares it with the
  approval record, which `plan_run_local.py tools --approve <id>` writes
  beside the driver's status file, in the clone's git directory.
- **Is a session trying to change either file?** `hook` is the PreToolUse
  guard's decision (`hooks/run-tools-guard`), for sessions that carry the
  driver's run marker only.

What holds the list closed is the driver, not the files: it reads the approved
list once, before the first stage, keeps it in memory, puts a changed record
back, and refuses a list that no longer matches on the next start. The hook is
a second layer, since `python3` and `git` can write any file the user can.

Standard library only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

FILE = "RUN-TOOLS.md"               # in the plan folder, tracked with the plan
RECORD = "run-tools-approved.json"  # beside the driver's status file, never tracked
RUN_MARKER_VAR = "PSR_RUN_MARKER"   # set by the driver in every to-end session
HEADER = ["command", "why", "install if missing"]
NONE = {"", "—", "-", "–", "none"}
WORD_RE = re.compile(r"[A-Za-z0-9._:/=@+-]+")
SUFFIXES = (".exe", ".cmd", ".bat", ".ps1", ".com")

# Refused whatever follows them. Not a complete list of what can reach the
# network: the person who reads and approves the list is the other half.
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "csh", "tcsh", "fish", "cmd", "powershell", "pwsh", "wsl", "busybox"}
WRAPPERS = {"env", "xargs", "find", "timeout", "nohup", "nice", "ionice", "time", "watch", "exec", "eval", "command",
            "source", ".", "sudo", "su", "doas", "setsid", "stdbuf", "parallel", "script", "tmux", "screen", "start"}
NETWORK = {"curl", "wget", "http", "https", "xh", "nc", "ncat", "netcat", "socat", "telnet", "ssh", "scp", "sftp",
           "rsync", "ftp", "mail", "mailx", "sendmail", "msmtp", "mutt"}
LIVE = {"docker", "podman", "aws", "az", "gcloud", "gsutil", "bq", "kubectl", "helm", "terraform", "tofu", "pulumi",
        "ansible", "ansible-playbook", "vercel", "netlify", "fly", "flyctl", "heroku", "wrangler", "firebase",
        "serverless", "sls", "sam", "cdk", "twine", "jira", "acli", "slack", "hub", "glab", "claude"}
REFUSED = {
    **{name: "a shell, which can run any other command" for name in SHELLS},
    **{name: "a wrapper, which can run any other command" for name in WRAPPERS},
    **{name: "a network client, which can post anywhere" for name in NETWORK},
    **{name: "a tool that can publish or change a live system with a stored login" for name in LIVE},
    "gh": "GitHub's command line: the reads a session needs are on the fixed list, and nothing else may post",
}
# Tools with a publishing command of their own, so the entry has to name a
# subcommand (`npm run`, not `npm`), and not one of these.
_JS = {"publish", "unpublish", "deprecate", "dist-tag", "access", "owner", "team", "token", "login", "adduser", "npm",
       "workspace", "workspaces"}
PUBLISHES = {
    "npm": _JS, "pnpm": _JS, "yarn": _JS, "bun": _JS,
    "cargo": {"publish", "yank", "owner", "login"},
    "dotnet": {"nuget"}, "nuget": {"push", "delete", "setapikey"},
    "gem": {"push", "yank", "owner", "signin"},
    "poetry": {"publish", "config"}, "uv": {"publish", "auth"}, "hatch": {"publish"}, "flit": {"publish"},
    "pdm": {"publish"}, "mix": {"hex.publish", "hex.user"},
}
OUTWARD = {"publish", "deploy", "push"}  # a target of these names, except `dotnet publish`, which only builds a folder
# Commands that run the program named after them: that program is judged instead.
RUNNERS = (("npx",), ("bunx",), ("uvx",), ("pipx", "run"), ("npm", "exec"), ("npm", "x"), ("pnpm", "exec"),
           ("pnpm", "dlx"), ("yarn", "exec"), ("yarn", "dlx"), ("bun", "x"), ("uv", "run"), ("uv", "tool", "run"),
           ("poetry", "run"), ("pdm", "run"), ("hatch", "run"), ("pipenv", "run"), ("bundle", "exec"),
           ("dotnet", "tool", "run"), ("dotnet", "tool", "exec"), ("dotnet", "exec"), ("mix", "cmd"))


class ToolsError(Exception):
    """The list cannot be used as it stands."""


def _name(word: str) -> str:
    """The program a command's first word starts, whatever its case, folder or
    Windows suffix: `./tools/GH.exe` is `gh`."""
    name = word.replace("\\", "/").rsplit("/", 1)[-1].lower()
    for suffix in SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def refuse(command: str) -> str | None:
    """Why `command` cannot be on the list, or None when it can."""
    words = command.split(" ")
    if not command or not all(WORD_RE.fullmatch(w) for w in words):
        return "only plain words separated by single spaces are allowed: no wildcard, quote, variable or shell operator"
    first = words[0]
    if first.startswith(("/", "-")) or "=" in first or ":" in first or ".." in first.split("/"):
        return "name a command, or a script by its path inside the repository"
    names = [_name(first), *(w.lower() for w in words[1:])]
    if names[0] in REFUSED:
        return REFUSED[names[0]]
    for runner in RUNNERS:
        if tuple(names[: len(runner)]) == runner:
            rest = words[len(runner):]
            if not rest or rest[0].startswith("-"):
                return f"`{' '.join(runner)}` runs any program: name the program right after it"
            return refuse(" ".join(rest))
    publishing = PUBLISHES.get(names[0])
    if publishing is not None:
        if len(names) < 2 or names[1].startswith("-"):
            return f"`{names[0]}` can publish: name the subcommand right after it, such as `{names[0]} test`"
        if names[1] in publishing:
            return f"`{names[0]} {names[1]}` can publish or change an account"
    outward = OUTWARD.intersection(names[1:])
    if outward and names[0] != "dotnet":
        return f"`{sorted(outward)[0]}` sends work outward, which waits for a person"
    return None


def rows(text: str | None) -> list[dict]:
    """The list's entries, `{"command", "why", "install"}`, in file order.
    No file, or no table row, is an empty list. Raises ToolsError naming every
    problem at once."""
    header, out, problems = None, [], []
    for line in re.sub(r"<!--.*?-->", "", text or "", flags=re.DOTALL).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().removeprefix("|").removesuffix("|").split("|")]
        if header is None:
            header = [c.lower() for c in cells]
            if header != HEADER:
                raise ToolsError(f"{FILE}: the table's columns must be Command, Why, Install if missing")
            continue
        if all(set(c) <= set("-: ") and c for c in cells):
            continue
        if len(cells) != len(HEADER):
            problems.append(f"row {line.strip()!r} does not have three cells")
            continue
        command, why, install = cells[0].strip("`").strip(), cells[1], cells[2].strip("`").strip()
        reason = refuse(command) or (None if why not in NONE else "say why the run needs it")
        if reason:
            problems.append(f"`{command}`: {reason}")
        elif command in (r["command"] for r in out):
            problems.append(f"`{command}` is listed twice")
        else:
            out.append({"command": command, "why": why, "install": "" if install.lower() in NONE else install})
    if header is None and (text or "").strip():
        problems.append("it holds no table; remove the file when the run needs no extra command")
    if problems:
        raise ToolsError(f"{FILE}: " + "; ".join(problems))
    return out


def list_id(entries: list[dict]) -> str:
    """The id a person's approval is tied to: any change to the list changes it."""
    return hashlib.sha256(json.dumps(entries, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def rules(entries: list[dict]) -> tuple[str, ...]:
    """The allow rules the entries add to a session's launch."""
    return tuple(f"Bash({e['command']} *)" for e in entries)


def make_record(entries: list[dict], at: str) -> dict:
    return {"id": list_id(entries), "approved": at, "tools": entries}


def read_record(path: Path) -> dict | None:
    """The approval record; None when there is none. One that cannot be read,
    or whose id does not fit its own list, raises."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise ToolsError(f"the approval record {path} could not be read ({e})") from e
    try:
        record = json.loads(text)
        if record["id"] != list_id(record["tools"]):
            raise ValueError("its id does not fit its list")
    except (ValueError, KeyError, TypeError) as e:
        raise ToolsError(f"the approval record {path} is damaged ({e})") from e
    return record


def difference(approved: list[dict], listed: list[dict]) -> str:
    """What changed between the approved list and the plan's, in words."""
    old, new = ({e["command"]: e for e in entries} for entries in (approved, listed))
    said = [f"{word} {', '.join(f'`{c}`' for c in found)}" for word, found in (
        ("added", [c for c in new if c not in old]),
        ("removed", [c for c in old if c not in new]),
        ("reworded", [c for c in new if c in old and new[c] != old[c]])) if found]
    return "; ".join(said) or "the order changed"


def check(text: str | None, path: Path) -> tuple[list[dict], dict | None]:
    """The plan's list and its approval record, when a person approved exactly
    that list on this machine. Raises ToolsError otherwise. A plan with no list
    and no record adds nothing and needs no approval."""
    entries = rows(text)
    record = read_record(path)
    if record is None:
        if entries:
            raise ToolsError(f"the plan lists extra commands nobody has approved on this machine: "
                             f"{', '.join(e['command'] for e in entries)}")
    elif record["id"] != list_id(entries):
        raise ToolsError("the plan's extra commands are not the ones approved on this machine "
                         f"({difference(record['tools'], entries)})")
    return entries, record


def approval_text(entries: list[dict]) -> str:
    """What a person reads before approving, with the id their yes is tied to."""
    if not entries:
        return f"This plan adds no command to the fixed list.\nApproval id: {list_id(entries)}"
    lines = ["This run will use these commands on top of its fixed list, and may install them if missing:", ""]
    for e in entries:
        install = f"; if missing, installed now with `{e['install']}`" if e["install"] else ""
        lines.append(f"- `{e['command']}`: {e['why']}{install}")
    lines += ["", ("Each one is allowed with any arguments, in every stage session, with nobody watching. A build "
                   "tool can run any script in the project, including one a stage has just written, so approving "
                   "it also approves whatever those scripts do."),
              "Installs happen now, while you are here, not during the run.",
              "", f"Approval id: {list_id(entries)}"]
    return "\n".join(lines)


# --- the hook ------------------------------------------------------------------

LISTED_RE = re.compile(r"[^\s'\"`;|&<>()=]*" + re.escape(FILE), re.IGNORECASE)
DENIED = ("The run's approved command list cannot be changed by one of its sessions. Read it with the Read tool. When "
          "this stage needs a command that is not on it, record the stage as blocked and name the command: a person "
          "adds it and approves the new list before the run is resumed.")


def protected(path: str) -> bool:
    """Whether a path is the plan's list or the approval record. A file of the
    same name anywhere else, this plugin's own docs included, is not."""
    parts = [p for p in path.replace("\\", "/").lower().split("/") if p not in ("", ".")]
    if not parts:
        return False
    if parts[-1] == RECORD:
        return True
    return parts[-1] == FILE.lower() and (len(parts) == 1 or parts[-2].endswith(".plan"))


def denies(event: dict) -> bool:
    given = event.get("tool_input") or {}
    if event.get("tool_name") == "Bash":
        command = str(given.get("command") or "")
        return RECORD in command.lower() or any(protected(m) for m in LISTED_RE.findall(command))
    path = str(given.get("file_path") or given.get("notebook_path") or "")
    return bool(path) and protected(os.path.normpath(os.path.join(str(event.get("cwd") or ""), path)))


def hook() -> int:
    """Deny or say nothing: an allow would skip the session's own rules."""
    if not os.environ.get(RUN_MARKER_VAR, "").strip():
        return 0
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        denied = denies(event)
    except (ValueError, AttributeError, TypeError):
        return 0
    if denied:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": DENIED}}))
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["hook"]:
        sys.exit("run_tools.py: only `hook` runs here; the list is shown and approved with "
                 "`plan_run_local.py tools`")
    sys.exit(hook())

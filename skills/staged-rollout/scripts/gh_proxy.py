"""The driver's side of `gh` under `run: to-end` (D-5): the session has no login, the driver does.

A to-end session's allow list holds `git` and `python3`, and either can start
any program, `gh` included. So the login is taken away instead: the session
gets a dummy `GH_TOKEN`, which the real `gh` prefers over a stored login on
every platform, and every call it makes fails with "Bad credentials". A
stand-in `gh` (`gh_standin.py`) passes the session's calls to the driver
through a folder of request files, and the driver runs only what `Policy`
allows, with its own login:

  - reads: the `gh pr|issue|repo|auth|project` reads in READS, a REST GET, a
    GraphQL query with no mutation;
  - this unit's own pull request, in the exact form the ticket adapter sends;
  - the status fields of this unit's own issue, for the `on_start` write.

Everything else is refused, and a call in a shape not listed here is refused
rather than guessed at.

What it does not close: this is not a sandbox. The session runs as the same
user, so one that sets out to recover the stored login (clears `GH_TOKEN`, or
asks git's credential helper) still can, and `git push` still publishes what
it pushes. Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import gh_standin

BOX_VAR = gh_standin.BOX_VAR
GH_VAR = "PSR_GH"                 # the stand-in's path, for the plugin's own Python scripts
GIT_LOGIN_VAR = "PSR_GIT_LOGIN"   # a login the driver got from the environment, for git's helper alone
DUMMY_LOGIN = "run-to-end-sessions-have-no-github-login"
TOKEN_VARS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
DUMMY_VARS = ("GH_TOKEN", "GH_ENTERPRISE_TOKEN")  # gh reads these two first
CALL_SECONDS = 600
POLL_SECONDS = 0.05

READS = {("pr", "list"), ("pr", "view"), ("pr", "checks"), ("pr", "diff"), ("issue", "view"), ("issue", "list"),
         ("repo", "view"), ("auth", "status"), ("project", "list"), ("project", "view"), ("project", "field-list")}
API_VALUE_FLAGS = {"-X": "--method", "-f": "--raw-field", "-F": "--field", "-H": "--header", "-q": "--jq",
                   "-t": "--template", "--cache": "--cache"}
API_SWITCHES = {"--paginate", "--slurp", "--include", "-i", "--silent"}
API_HEADERS = {"accept", "x-github-api-version"}
REFUSED = ("refused: a run to the end posts nothing by itself. Queue the write through the plugin's ticket "
           "adapter; it is sent after the final merge yes.")


class Refused(Exception):
    """The call is not one a to-end session may have the driver make."""


@dataclass
class Policy:
    """What one unit's session may have the driver run. `repos` are the
    repositories (`owner/name`) it may open its pull request in, `head` its
    branch (a redo's `-redo-<K>` included), `base` where that PR goes (None:
    anywhere but `head`, for closeout's final PR), `issue` its own issue."""
    repos: set[str] = field(default_factory=set)
    head: str = ""
    base: str | None = None
    issue: tuple[str, int] | None = None
    scan: Callable[[str], list[str]] = lambda text: []
    items: set[str] = field(default_factory=set)  # board items the driver added for `issue`

    def check(self, argv: list[str], stdin: str | None) -> str | None:
        """The stdin to run `gh <argv>` with; raises Refused when it may not run."""
        if tuple(argv[:2]) in READS:
            return self._read(argv)
        if argv[:1] == ["api"]:
            return self._api(argv[1:], stdin)
        if argv[:2] == ["project", "item-add"]:
            return self._item_add(argv[2:])
        if argv[:2] == ["project", "item-edit"]:
            return self._item_edit(argv[2:])
        raise Refused(REFUSED)

    def ran(self, argv: list[str], stdout: str) -> None:
        """Note the board item an allowed `item-add` returned: only it may be edited."""
        if argv[:2] == ["project", "item-add"]:
            try:
                self.items.add(str(json.loads(stdout)["id"]))
            except (ValueError, KeyError, TypeError):
                pass

    @staticmethod
    def _read(argv: list[str]) -> None:
        for arg in argv[2:]:
            if arg.split("=", 1)[0] in ("--web", "--show-token") or re.fullmatch(r"-[a-z]*w[a-z]*", arg):
                raise Refused("refused: only a plain read, with no browser and no token shown")
        if argv[:2] == ["auth", "status"] and any(re.fullmatch(r"-[a-z]*t[a-z]*", a) for a in argv[2:]):
            raise Refused("refused: the login's token is not shown")

    def _api(self, args: list[str], stdin: str | None) -> str | None:
        if len(args) == 5 and args[1] == "--method" and args[3:] == ["--input", "-"]:
            return self._api_write(args[0], args[2], stdin)
        endpoint, method, fields = "", "", []
        rest = list(args)
        while rest:
            arg = rest.pop(0)
            if arg in API_SWITCHES:
                continue
            if not arg.startswith("-"):
                if endpoint:
                    raise Refused(REFUSED)
                endpoint = arg
                continue
            name, eq, value = arg.partition("=")
            name = API_VALUE_FLAGS.get(name, name)
            if name not in API_VALUE_FLAGS.values() or (not eq and not rest):
                raise Refused(f"refused: `gh api` with {arg.split('=')[0]} is not a plain read")
            value = value if eq else rest.pop(0)
            if name == "--method":
                method = value.upper()
            elif name in ("--raw-field", "--field"):
                fields.append((name, value))
            elif name == "--header" and value.split(":", 1)[0].strip().lower() not in API_HEADERS:
                raise Refused("refused: only the Accept and API version headers are passed on")
        if endpoint.strip("/") == "graphql":
            return self._graphql(method, fields)
        # fields with no method make gh send a POST
        if not endpoint or "://" in endpoint or (method or ("POST" if fields else "GET")) != "GET":
            raise Refused(REFUSED)
        return None

    @staticmethod
    def _graphql(method: str, fields: list[tuple[str, str]]) -> None:
        queries = [(flag, v.split("=", 1)[1]) for flag, v in fields if v.startswith("query=")]
        if method not in ("", "POST") or len(queries) != 1:
            raise Refused(REFUSED)
        flag, query = queries[0]
        if (flag == "--field" and query.startswith("@")) or re.search(r"\b(mutation|subscription)\b", query):
            raise Refused(REFUSED)

    def _api_write(self, endpoint: str, method: str, stdin: str | None) -> str:
        try:
            body = json.loads(stdin or "")
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise Refused(REFUSED)
        pulls = re.fullmatch(r"repos/([\w.-]+/[\w.-]+)/pulls", endpoint)
        issue = re.fullmatch(r"repos/([\w.-]+/[\w.-]+)/issues/(\d+)(/issue-field-values)?", endpoint)
        if pulls and method == "POST":
            self._own_pull(pulls.group(1), body)
        elif issue and self._own_issue(issue.group(1), issue.group(2)) and (
                (method, issue.group(3), set(body)) in (("PATCH", None, {"status"}),
                                                        ("POST", "/issue-field-values", {"issue_field_values"}))):
            pass
        else:
            raise Refused(REFUSED)
        return json.dumps(body, ensure_ascii=True)  # what was checked is what is sent

    def _own_pull(self, repo: str, body: dict) -> None:
        if set(body) != {"title", "head", "base", "body"} or not all(isinstance(v, str) for v in body.values()):
            raise Refused(REFUSED)
        if repo.lower() not in {r.lower() for r in self.repos}:
            raise Refused(f"refused: {repo} is not where this unit opens its pull request")
        if not self.head or not re.fullmatch(re.escape(self.head) + r"(-redo-\d+)?", body["head"]):
            raise Refused(f"refused: this unit opens a pull request from {self.head or 'no branch'} only")
        if body["base"] in ("", body["head"]) or (self.base and body["base"] != self.base):
            raise Refused(f"refused: this unit's pull request goes into {self.base or 'another branch'}")
        hits = self.scan(body["title"] + "\n" + body["body"])
        if hits:
            raise Refused(f"refused: the pull request text carries a token format ({', '.join(hits)})")

    def _own_issue(self, repo: str, number: str) -> bool:
        return self.issue is not None and (repo.lower(), int(number)) == (self.issue[0].lower(), int(self.issue[1]))

    def _item_add(self, args: list[str]) -> None:
        url = re.fullmatch(r"https://[^/]+/([\w.-]+/[\w.-]+)/issues/(\d+)", args[4]) if len(args) == 7 else None
        if not url or args[1] != "--owner" or args[3] != "--url" or args[5:] != ["--format", "json"] \
                or not self._own_issue(url.group(1), url.group(2)):
            raise Refused(REFUSED)

    def _item_edit(self, args: list[str]) -> None:
        if len(args) != 8 or args[0::2] != ["--id", "--project-id", "--field-id", "--single-select-option-id"] \
                or args[1] not in self.items:
            raise Refused(REFUSED)


class Proxy:
    """Answers one session's requests, from `start` until `stop`."""

    def __init__(self, box: Path, policy: Policy, env: dict, cwd: Path, run=subprocess.run,
                 note: Callable[[str], None] = lambda line: None):
        self.box, self.policy, self.cwd, self.run, self.note = box, policy, cwd, run, note
        self.env = {**env, "GH_PROMPT_DISABLED": "1"}
        self.gh = shutil.which("gh", path=env.get("PATH")) or "gh"
        self.ended = threading.Event()

    def start(self) -> None:
        shutil.rmtree(self.box, ignore_errors=True)  # an earlier run's requests are not answered
        self.box.mkdir(parents=True)
        threading.Thread(target=self._serve, name=f"gh-{self.box.name}", daemon=True).start()

    def stop(self) -> None:
        self.ended.set()

    def _serve(self) -> None:
        while not self.ended.is_set():
            for path in self.box.glob("*.req"):
                try:
                    asked = json.loads(path.read_text(encoding="utf-8"))
                    path.unlink()
                except (OSError, ValueError):
                    path.unlink(missing_ok=True)
                    continue
                # its own thread: a long `gh pr checks --watch` holds up no other call
                threading.Thread(target=self._answer, args=(path.with_suffix(".res"), asked), daemon=True).start()
            self.ended.wait(POLL_SECONDS)

    def _answer(self, path: Path, asked) -> None:
        try:
            out = self.call(asked)
        except Exception as e:  # the session is told, never left waiting
            out = {"code": 1, "stdout": "", "stderr": f"gh: the run's driver could not make this call: {e}\n"}
        draft = path.with_suffix(".out")
        try:
            draft.write_text(json.dumps(out), encoding="utf-8")
            os.replace(draft, path)
        except OSError:
            pass

    def call(self, asked) -> dict:
        argv, stdin = asked.get("argv"), asked.get("stdin")
        if not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
            raise ValueError("unreadable request")
        try:
            stdin = self.policy.check(argv, stdin)
        except Refused as e:
            self.note(f"gh {' '.join(argv[:2])}")
            return {"code": 1, "stdout": "", "stderr": f"gh: {e}\n"}
        cwd = asked.get("cwd")
        r = self.run([self.gh, *argv], cwd=cwd if isinstance(cwd, str) and os.path.isdir(cwd) else str(self.cwd),
                     env=self.env, input=stdin or "", capture_output=True, text=True, encoding="utf-8",
                     errors="replace", timeout=CALL_SECONDS)
        if r.returncode == 0:
            self.policy.ran(argv, r.stdout or "")
        return {"code": r.returncode, "stdout": r.stdout or "", "stderr": r.stderr or ""}


def git_login(env: dict, repo: Path, run=subprocess.run) -> dict:
    """The environment that keeps git's HTTPS login working under the dummy one.

    `gh auth setup-git` makes `gh auth git-credential` git's helper, and that
    would hand git the dummy login. When it is in use, the clone's credential
    helpers are given again in the same order through git's environment
    configuration, each `gh` one started without the dummy. Any other helper
    (Git Credential Manager, the macOS keychain) never reads `GH_TOKEN`, so
    nothing is changed for it."""
    r = run(["git", "-C", str(repo), "config", "-z", "--get-regexp", r"^credential(\..*)?\.helper$"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    helpers = [entry.partition("\n")[::2] for entry in (r.stdout or "").split("\0") if entry]
    if not any("auth git-credential" in value for _, value in helpers):
        return {}
    login = next((env[v] for v in TOKEN_VARS if env.get(v, "").strip()), "")
    clear = "!env " + " ".join(f"-u {v}" for v in DUMMY_VARS) + (f' GH_TOKEN="${GIT_LOGIN_VAR}"' if login else "")
    entries = [("credential.helper", "")]  # empties the list the files built
    entries += [(key, f"{clear} {value.lstrip('!')}" if "auth git-credential" in value else value)
                for key, value in helpers]
    try:
        first = int(env.get("GIT_CONFIG_COUNT") or 0)
    except ValueError:
        first = 0
    out = {"GIT_CONFIG_COUNT": str(first + len(entries))}
    for i, (key, value) in enumerate(entries, first):
        out[f"GIT_CONFIG_KEY_{i}"], out[f"GIT_CONFIG_VALUE_{i}"] = key, value
    if login:
        out[GIT_LOGIN_VAR] = login
    return out


def write_standin(folder: Path) -> Path:
    """Put the stand-in in `folder` under the name `gh`; returns the folder."""
    folder.mkdir(parents=True, exist_ok=True)
    python, client = (Path(p).as_posix() for p in (sys.executable, gh_standin.__file__))
    script = folder / "gh"
    script.write_text(f'#!/bin/sh\nexec "{python}" "{client}" "$@"\n', encoding="utf-8", newline="\n")
    script.chmod(0o755)
    return folder


def session_env(env: dict, repo: Path, box: Path, standin: Path, run=subprocess.run) -> dict:
    """`env` as a to-end session gets it: no GitHub login, and `gh` asking the driver."""
    out = {k: v for k, v in env.items() if k not in TOKEN_VARS}
    out.update(git_login(env, repo, run))
    out.update({v: DUMMY_LOGIN for v in DUMMY_VARS})
    out.update({BOX_VAR: str(box), GH_VAR: str(Path(gh_standin.__file__).resolve()),
                "PATH": str(standin) + os.pathsep + env.get("PATH", "")})
    return out

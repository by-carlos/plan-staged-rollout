"""A `run: to-end` session cannot post through an interpreter (#467, D-5).

The session gets a dummy GitHub login and a stand-in `gh` that asks the
driver, which runs reads, the unit's own pull request and its own issue's
status, and refuses the rest. The route tests run the real routes, a Python
one-liner and a git alias with `!`, against a fake `gh` that behaves as the
real one does with a login it does not know: it fails with a 401.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_gh_proxy*.py' -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills" / "staged-rollout" / "scripts"))
import gh_proxy as gp  # noqa: E402
import plan_run_local as prl  # noqa: E402

REPO = "owner/name"
POST = ["issue", "comment", "7", "--repo", REPO, "--body", "hello"]
PULL = ["api", f"repos/{REPO}/pulls", "--method", "POST", "--input", "-"]
FAKE_TOKEN = "gh" + "p_" + "A1b2C3d4" * 5


def pull_body(**changes):
    return json.dumps({"title": "t", "head": "plan-x-s2", "base": "plan-x", "body": "b", **changes})


def write(path, method):
    return ["api", path, "--method", method, "--input", "-"]


class PolicyRules(unittest.TestCase):
    def setUp(self):
        self.policy = gp.Policy(repos={REPO}, head="plan-x-s2", base="plan-x", issue=(REPO, 7), scan=prl.token_hits)

    def allowed(self, argv, stdin=None):
        return self.policy.check(argv, stdin)

    def refused(self, argv, stdin=None):
        with self.assertRaises(gp.Refused, msg=" ".join(argv)):
            self.policy.check(argv, stdin)

    def test_reads_run(self):
        for argv in (["pr", "list", "--repo", REPO, "--json", "number"], ["issue", "view", "7", "--comments"],
                     ["auth", "status"], ["api", f"repos/{REPO}/issues/7"],
                     ["api", "--paginate", f"repos/{REPO}/labels?per_page=100", "-q", ".[].name"],
                     ["api", "search/issues", "--method", "GET", "-f", "q=x"],
                     ["api", "graphql", "-f", "query={ viewer { login } }", "-F", "num=7"],
                     ["project", "field-list", "3", "--owner", "owner", "--format", "json"]):
            self.assertIsNone(self.allowed(argv), argv)

    def test_posts_are_refused(self):
        body = json.dumps({"body": "hello"})
        for argv, stdin in ((POST, None), (["pr", "comment", "9", "--body", "x"], None),
                            (["pr", "merge", "9", "--squash"], None), (["issue", "create", "--title", "x"], None),
                            (["pr", "create", "--title", "x"], None), (["workflow", "run", "x"], None), ([], None),
                            (["api", f"repos/{REPO}/issues/7/comments", "-f", "body=hello"], None),
                            (write(f"repos/{REPO}/issues/7/comments", "POST"), body),
                            (["api", f"repos/{REPO}/issues/7", "-XDELETE"], None),
                            (["api", f"repos/{REPO}/issues/7", "--method=PATCH"], None),
                            (["api", f"repos/{REPO}/issues", "--method", "GET", "-H",
                              "X-HTTP-Method-Override: POST"], None),
                            (["api", "graphql", "-f", "query=mutation { addComment { x } }"], None),
                            (["api", "graphql", "-F", "query=@q.graphql"], None),
                            (["api", "graphql", "--input", "-"], json.dumps({"query": "mutation { x }"}))):
            self.refused(argv, stdin)

    def test_reads_open_no_browser_and_show_no_token(self):
        for argv in (["pr", "view", "9", "--web"], ["pr", "view", "9", "-w"], ["pr", "view", "9", "-cw"],
                     ["auth", "status", "-t"], ["auth", "status", "--show-token"]):
            self.refused(argv)

    def test_only_the_units_own_pull_request(self):
        self.assertEqual(json.loads(self.allowed(PULL, pull_body())), json.loads(pull_body()))
        self.allowed(PULL, pull_body(head="plan-x-s2-redo-1"))
        for changes in ({"head": "plan-x-s3"}, {"head": "plan-x"}, {"base": "main"}, {"body": FAKE_TOKEN},
                        {"title": 3}, {"extra": "x"}):
            self.refused(PULL, pull_body(**changes))
        self.refused(write("repos/other/repo/pulls", "POST"), pull_body())
        self.refused(PULL, "not json")

    def test_closeout_opens_only_the_plan_branch(self):
        self.policy = gp.Policy(repos={REPO}, head="plan-x")
        self.allowed(PULL, pull_body(head="plan-x", base="main"))
        self.refused(PULL, pull_body(head="plan-x", base="plan-x"))
        self.refused(PULL, pull_body(head="plan-x-s2", base="main"))

    def test_only_the_units_own_issue_status(self):
        path, status = f"repos/{REPO}/issues/7", json.dumps({"status": "In progress"})
        self.allowed(write(path, "PATCH"), status)
        self.allowed(write(path + "/issue-field-values", "POST"), json.dumps({"issue_field_values": []}))
        self.refused(write(f"repos/{REPO}/issues/8", "PATCH"), status)
        self.refused(write(path, "PATCH"), json.dumps({"status": "In progress", "body": "hello"}))
        self.refused(write(path, "PATCH"), json.dumps({"body": "hello"}))

    def test_only_the_board_item_it_added(self):
        add = ["project", "item-add", "3", "--owner", "owner", "--url", f"https://github.com/{REPO}/issues/7",
               "--format", "json"]
        edit = ["project", "item-edit", "--id", "ITEM", "--project-id", "P", "--field-id", "F",
                "--single-select-option-id", "O"]
        self.refused(edit)
        self.allowed(add)
        self.policy.ran(add, '{"id": "ITEM"}')
        self.allowed(edit)
        self.refused([*add[:6], f"https://github.com/{REPO}/issues/8", *add[7:]])

    def test_without_an_issue_no_status_is_written(self):
        self.policy.issue = None
        self.refused(write(f"repos/{REPO}/issues/7", "PATCH"), json.dumps({"status": "Done"}))


@unittest.skipIf(os.name == "nt", "the fake gh is a shell script; Windows is checked by hand")
class Routes(unittest.TestCase):
    """The ticket's routes, run for real from a session's environment."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.repo, self.log = self.dir / "clone", self.dir / "posted.log"
        self.real = self.dir / "bin" / "gh"
        self.real.parent.mkdir()
        self.log.write_text("")
        self.real.write_text("#!/bin/sh\n"
                             f'if [ "$GH_TOKEN" = "{gp.DUMMY_LOGIN}" ]; then\n'
                             '  echo "HTTP 401: Bad credentials" >&2; exit 1\nfi\n'
                             'if [ "$1 $2" = "auth git-credential" ]; then\n'
                             '  echo "username=x"; echo "password=${GH_TOKEN:-stored}"; exit 0\nfi\n'
                             f'echo "$@" >> "{self.log}"\necho "ran $1 $2"\n')
        self.real.chmod(0o755)
        (self.dir / "gitconfig").write_text(
            f'[credential "https://github.com"]\n\thelper =\n\thelper = !{self.real} auth git-credential\n')
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.driver_env = {k: v for k, v in os.environ.items() if k not in gp.TOKEN_VARS
                           and not k.startswith(("GIT_CONFIG", "PSR_"))}
        self.driver_env.update({"PATH": f"{self.real.parent}{os.pathsep}{os.environ['PATH']}",
                                "GIT_CONFIG_GLOBAL": str(self.dir / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"})

    def session(self, **extra):
        self.notes = []
        self.driver_env.update(extra)
        policy = gp.Policy(repos={REPO}, head="plan-x-s2", base="plan-x")
        proxy = gp.Proxy(self.dir / "box", policy, self.driver_env, self.repo, note=self.notes.append)
        proxy.start()
        self.addCleanup(proxy.stop)
        self.env = gp.session_env(self.driver_env, self.repo, self.dir / "box",
                                  gp.write_standin(self.dir / "standin"))

    def run_in(self, *cmd, **kwargs):
        return subprocess.run(cmd, cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60,
                              check=False, **kwargs)

    def python(self, program):
        return self.run_in(sys.executable, "-c", "import subprocess, sys; "
                           f"sys.exit(subprocess.run({[program, *POST]!r}).returncode)")

    def test_python_one_liner_is_refused(self):
        self.session()
        for program, said in (("gh", "refused"), (str(self.real), "401")):
            r = self.python(program)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(said, r.stderr)
        self.assertEqual(self.log.read_text(), "")
        self.assertEqual(self.notes, ["gh issue comment"])

    def test_git_alias_is_refused(self):
        self.session()
        for program, said in (("gh", "refused"), (str(self.real), "401")):
            r = self.run_in("git", "-c", f"alias.psr=!{program} {' '.join(POST)}", "psr")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(said, r.stderr)
        self.assertEqual(self.log.read_text(), "")

    def test_the_same_routes_post_without_the_change(self):
        """The control: with the driver's own environment both routes get out."""
        self.env = self.driver_env
        self.assertEqual(self.python("gh").returncode, 0)
        self.assertEqual(self.run_in("git", "-c", f"alias.psr=!gh {' '.join(POST)}", "psr").returncode, 0)
        self.assertEqual(len(self.log.read_text().splitlines()), 2)

    def test_reads_and_the_own_pull_request_go_through(self):
        self.session()
        self.assertEqual(self.run_in("gh", "pr", "list").stdout, "ran pr list\n")
        r = self.run_in("gh", *PULL, input=pull_body())
        self.assertEqual((r.returncode, r.stdout), (0, f"ran api repos/{REPO}/pulls\n"))

    def test_plugin_scripts_ask_the_driver_too(self):
        self.session()
        code = (f"import sys; sys.path[:0] = [{str(ROOT / 'skills/staged-rollout/scripts')!r}, "
                f"{str(ROOT / 'tickets/scripts')!r}]\n"
                "import github_adapter, multi_repo, preflight, subprocess\n"
                "print(preflight.run(['gh', 'pr', 'list']).stdout.strip(), "
                "multi_repo._run(['gh', 'pr', 'view'], subprocess.run).stdout.strip(), "
                "github_adapter.gh(['issue', 'view']).strip(), sep='|')")
        self.env["PATH"] = os.environ["PATH"]  # as on Windows: by name they would not find the stand-in
        r = self.run_in(sys.executable, "-c", code)
        self.assertEqual(r.stdout.strip(), "ran pr list|ran pr view|ran issue view", r.stderr)

    def credential(self):
        return self.run_in("git", "credential", "fill", input="protocol=https\nhost=github.com\n\n").stdout

    def test_git_keeps_its_login(self):
        self.session()
        self.assertIn("password=stored", self.credential())

    def test_git_keeps_a_login_given_in_the_environment(self):
        self.session(GITHUB_TOKEN="from-env")
        self.assertNotIn("GITHUB_TOKEN", self.env)
        self.assertIn("password=from-env", self.credential())

    def test_another_credential_helper_is_left_alone(self):
        (self.dir / "gitconfig").write_text("[credential]\n\thelper = manager\n")
        self.session()
        self.assertNotIn("GIT_CONFIG_COUNT", self.env)

    def test_a_stopped_driver_is_said(self):
        self.session()
        out = gp.gh_standin.ask(self.dir / "clone", ["pr", "list"], None, wait=0.1)
        self.assertEqual(out["code"], 1)
        self.assertIn("did not answer", out["stderr"])


PLAN = """# Plan

## Stage index

| Stage | File |
|---|---|
| S2 — one | `stage-2-one.md` |
| S3 — two | `stage-3-two.md` |

## Repositories

| Repo | URL | Final-merge |
|---|---|---|
| `tools` | https://github.com/owner/tools.git | squash |
"""


class DriverPolicies(unittest.TestCase):
    def setUp(self):
        files = {"PLAN.md": PLAN, "stage-2-one.md": "# S2\nIssue: #7\n\n## Goal\n", "stage-3-two.md": "# S3\n"}
        self.source = mock.Mock()
        self.source.read.side_effect = files.get
        self.driver = mock.Mock(branch="plan-x", source=self.source)
        self.driver.origin_name.return_value = REPO
        self.driver.sibling_names = prl.Driver.sibling_names

    def test_a_stage_gets_its_own_branch_and_issue(self):
        p = prl.Driver.gh_policy(self.driver, {"id": "S2"}, self.source)
        self.assertEqual((p.repos, p.head, p.base, p.issue), ({REPO}, "plan-x-s2", "plan-x", (REPO, 7)))

    def test_a_stage_in_another_repository_opens_its_pull_request_there(self):
        p = prl.Driver.gh_policy(self.driver, {"id": "S3", "repo": "tools"}, self.source)
        self.assertEqual((p.repos, p.issue), ({"owner/tools"}, None))

    def test_closeout_opens_the_plan_branch_in_every_repository(self):
        p = prl.Driver.closeout_policy(self.driver)
        self.assertEqual((p.repos, p.head, p.base), ({REPO, "owner/tools"}, "plan-x", None))


if __name__ == "__main__":
    unittest.main()

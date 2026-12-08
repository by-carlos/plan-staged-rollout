"""End to end: two stages of the `examples/multi-repo/` plan run in another
repository through `scripts/multi_repo.py` itself (issue #382, D-4, D-5,
D-6, D-17; Done check 5).

Two temp repositories, each with a local bare remote: the home clone
`notify-hub` holding the plan, and its sibling clone `notify-client`, whose
`origin` is the plan's hosted-looking row URL (the test's `run` rewrites it
to the bare remote). The example's S1 is moved into `notify-client` in the
copy, so the second stage in that repository can be shown starting from the
first stage's merged work. PR creation and `gh` are stubbed; a merge is a
squash commit pushed to the bare remote, as GitHub would make it.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
SCRIPTS = SKILL / "scripts"
EXAMPLE = ROOT / "examples" / "multi-repo" / ".plan"
SLUG = "notify-hub"
PLAN_BRANCH = f"plan-{SLUG}"
CLIENT = "notify-client"
CLIENT_URL = f"https://git.example.invalid/acme/{CLIENT}.git"
GIT_ENV = {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
           "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mr = load("multi_repo")


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, **GIT_ENV})
    if r.returncode:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


class Runner:
    """A `run` for the module: git runs for real with the row URL rewritten
    to the local bare remote (except `remote get-url`, which expands
    `insteadOf`, so the `origin` check sees the hosted URL); `gh pr view`
    answers from `self.views`. Nothing here can create or merge a PR."""

    def __init__(self, bare):
        self.bare = bare
        self.views = {}
        self.fail = False
        self.calls = []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        if cmd[0] == "gh":
            if self.fail:
                return SimpleNamespace(returncode=1, stdout="", stderr="HTTP 401: Bad credentials")
            assert cmd[1:3] == ["pr", "view"], cmd
            return SimpleNamespace(returncode=0, stdout=json.dumps(self.views.get(cmd[3], {})), stderr="")
        if "get-url" not in cmd:
            cmd = [cmd[0], "-c", f"url.{self.bare}.insteadOf={CLIENT_URL}", *cmd[1:]]
        return subprocess.run(cmd, check=False, capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, **GIT_ENV})

    def git(self, repo, *args):
        r = self(["git", "-C", str(repo), *args])
        if r.returncode:
            raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout.strip()


def view(branch, state):
    return {"state": state, "baseRefName": PLAN_BRANCH, "headRefName": branch,
            "headRepositoryOwner": {"login": "acme"},
            "mergedAt": "2026-12-08T00:00:00Z" if state == "MERGED" else None}


class E2ECase(unittest.TestCase):
    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("git is not available")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name).resolve()
        self.work = self.top / "work"
        self.work.mkdir()
        remotes = self.top / "remotes"

        # notify-client: main and plan-notify-hub on its bare remote.
        self.client_bare = remotes / f"{CLIENT}.git"
        self.client_bare.mkdir(parents=True)
        git(self.client_bare, "init", "-q", "--bare")
        git(self.client_bare, "symbolic-ref", "HEAD", "refs/heads/main")
        self.run_ = Runner(self.client_bare)
        self.client = self.work / CLIENT
        git(self.top, "clone", "-q", str(self.client_bare), str(self.client))
        git(self.client, "checkout", "-q", "-b", "main")
        (self.client / "notify_client").mkdir()
        (self.client / "notify_client" / "__init__.py").write_text("", encoding="utf-8")
        git(self.client, "add", "-A")
        git(self.client, "commit", "-q", "-m", "init")
        git(self.client, "push", "-q", "origin", "main", f"main:refs/heads/{PLAN_BRANCH}")
        git(self.client, "remote", "set-url", "origin", CLIENT_URL)
        self.run_.git(self.client, "fetch", "-q", "origin")

        # notify-hub (home): the example plan on plan-notify-hub, pushed.
        hub_bare = remotes / "notify-hub.git"
        hub_bare.mkdir()
        git(hub_bare, "init", "-q", "--bare")
        self.home = self.work / "notify-hub"
        git(self.top, "clone", "-q", str(hub_bare), str(self.home))
        git(self.home, "checkout", "-q", "-b", PLAN_BRANCH)
        shutil.copytree(EXAMPLE, self.home / ".plan")
        plan = self.home / ".plan" / "PLAN.md"
        text = plan.read_text(encoding="utf-8")
        s1 = "| S1 Webhook sender in the hub | `stage-1-webhook-sender.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h | |"
        self.assertIn(s1, text)
        plan.write_text(text.replace(s1, s1[:-2] + f" {CLIENT} |"), encoding="utf-8")
        git(self.home, "add", "-A")
        git(self.home, "commit", "-q", "-m", "chore(plan): scaffold")
        git(self.home, "push", "-q", "-u", "origin", PLAN_BRANCH)
        self.ledger = self.home / ".plan" / "LEDGER.md"
        self.prs = 0

    # -- what a stage session does, by the protocol ---------------------------

    def commit_home(self, message):
        """A ledger write: a direct commit on the home plan-<slug>, pushed (D-6)."""
        git(self.home, "add", ".plan/LEDGER.md")
        git(self.home, "commit", "-q", "-m", message)
        git(self.home, "push", "-q", "origin", PLAN_BRANCH)

    def start(self, sid):
        out = mr.start_stage(self.home, SLUG, sid, run=self.run_)
        self.commit_home(f"chore(plan): {sid} starts in {CLIENT}")
        return out

    def work_in(self, out, files):
        wt = Path(out["worktree"])
        for rel, body in files.items():
            (wt / rel).parent.mkdir(parents=True, exist_ok=True)
            (wt / rel).write_text(body, encoding="utf-8")
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", "feat: stage work")
        self.run_.git(wt, "push", "-q", "origin", out["branch"])

    def artifacts_check(self, out, stage_file):
        r = subprocess.run([sys.executable, str(SCRIPTS / "artifacts_check.py"), "--stage-file",
                            str(self.home / ".plan" / stage_file), "--base", f"origin/{PLAN_BRANCH}"],
                           check=False, cwd=out["worktree"], capture_output=True, text=True,
                           encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def open_pr(self, sid, out):
        """Stubbed PR creation: the URL the adapter would print, then the
        protocol's `record-pr` and its ledger commit."""
        self.prs += 1
        url = f"https://git.example.invalid/acme/{CLIENT}/pull/{self.prs}"
        self.run_.views[url] = view(out["branch"], "OPEN")
        mr.record_pr(self.home, SLUG, sid, url)
        self.commit_home(f"chore(plan): {sid} PR")
        return url

    def evidence(self, sid, line):
        text = self.ledger.read_text(encoding="utf-8")
        self.ledger.write_text(text + f"\n### {sid}\n\n{line}\n", encoding="utf-8")
        self.commit_home(f"chore(plan): {sid} evidence")

    def squash_merge(self, url, branch):
        """What GitHub does on a squash merge into the client's plan branch."""
        merger = self.top / f"merger-{branch}"
        git(self.top, "clone", "-q", "--branch", PLAN_BRANCH, str(self.client_bare), str(merger))
        git(merger, "merge", "-q", "--squash", f"origin/{branch}")
        git(merger, "commit", "-q", "-m", f"{branch} (squash)")
        git(merger, "push", "-q", "origin", PLAN_BRANCH)
        self.run_.views[url] = view(branch, "MERGED")

    def teardown(self, out):
        self.run_.git(self.client, "worktree", "remove", out["worktree"])
        self.run_.git(self.client, "branch", "-D", out["branch"])

    def run_s0(self):
        out = self.start("S0")
        self.work_in(out, {"notify_client/payload.py": "class FailurePayload: ...\n",
                           "tests/test_payload.py": "def test_ok():\n    pass\n"})
        line = self.artifacts_check(out, "stage-0-payload-type.md")
        url = self.open_pr("S0", out)
        self.evidence("S0", line)
        return out, url, line


class TwoStagesInAnotherRepositoryTest(E2ECase):
    def test_first_stage_lives_in_the_sibling_and_its_record_and_evidence_at_home(self):
        base = self.run_.git(self.client, "rev-parse", f"refs/remotes/origin/{PLAN_BRANCH}")
        out, url, line = self.run_s0()

        # Worktree from the sibling clone ../notify-client, at ../<name>-<slug>-s<N>.
        self.assertEqual(Path(out["worktree"]), self.work / f"{CLIENT}-{SLUG}-s0")
        self.assertEqual(Path(out["clone"]), self.client)
        self.assertEqual(mr.home_clone(out["worktree"]), self.client)
        # Branch plan-<slug>-s<N> cut from the client's origin/plan-<slug>.
        self.assertEqual(out["branch"], f"{PLAN_BRANCH}-s0")
        self.assertEqual(out["base"], f"origin/{PLAN_BRANCH}")
        self.assertEqual(git(out["worktree"], "rev-parse", "HEAD~1"), base)
        # The stage branch carries only the client's code, never .plan/.
        changed = git(out["worktree"], "diff", "--name-only", base, "HEAD").split()
        self.assertEqual(sorted(changed), ["notify_client/payload.py", "tests/test_payload.py"])
        # The Artifacts check ran with the home stage file and the client's base.
        self.assertEqual(line, "Artifacts check: match")

        # The home ledger, as pushed: repository, branch and PR link.
        git(self.home, "fetch", "-q", "origin")
        pushed = git(self.home, "show", f"origin/{PLAN_BRANCH}:.plan/LEDGER.md")
        self.assertEqual(mr.parse_records(pushed)["S0"],
                         {"repo": CLIENT, "branch": f"{PLAN_BRANCH}-s0", "pr": url})
        self.assertIn("Artifacts check: match", pushed)
        # The evidence commits are on the home plan-<slug>, not in the client.
        subjects = git(self.home, "log", "--format=%s", f"origin/{PLAN_BRANCH}").splitlines()
        self.assertEqual(subjects[:3], ["chore(plan): S0 evidence", "chore(plan): S0 PR",
                                        f"chore(plan): S0 starts in {CLIENT}"])
        self.assertEqual(git(self.home, "status", "--porcelain"), "")
        client_log = self.run_.git(self.client, "log", "--all", "--name-only", "--format=")
        self.assertNotIn(".plan/", client_log)

    def test_second_stage_starts_from_the_first_stages_merged_work(self):
        s0, url, _ = self.run_s0()

        # Dependency gate: S0's PR is open, so S1 may not start yet.
        state = mr.stage_state(self.home, SLUG, "S0", run=self.run_)
        self.assertEqual((state["state"], state["merged"]), ("OPEN", False))

        self.squash_merge(url, s0["branch"])
        state = mr.stage_state(self.home, SLUG, "S0", run=self.run_)
        self.assertEqual((state["repo"], state["state"], state["merged"]), (CLIENT, "MERGED", True))
        self.teardown(s0)
        self.assertFalse(Path(s0["worktree"]).exists())

        s1 = self.start("S1")
        self.assertEqual(Path(s1["worktree"]), self.work / f"{CLIENT}-{SLUG}-s1")
        self.assertEqual(s1["branch"], f"{PLAN_BRANCH}-s1")
        self.assertFalse(s1["resumed"])
        # Cut from the client's origin/plan-<slug>, which now holds S0's squash.
        self.assertEqual(git(s1["worktree"], "rev-parse", "HEAD"),
                         self.run_.git(self.client, "rev-parse", f"refs/remotes/origin/{PLAN_BRANCH}"))
        self.assertEqual((Path(s1["worktree"]) / "notify_client" / "payload.py").read_text(encoding="utf-8"),
                         "class FailurePayload: ...\n")

        records = mr.parse_records(self.ledger.read_text(encoding="utf-8"))
        self.assertEqual(records["S0"]["pr"], url)
        self.assertEqual(records["S1"], {"repo": CLIENT, "branch": f"{PLAN_BRANCH}-s1", "pr": ""})
        # Every gh call was a lookup: nothing created or merged a PR.
        for cmd in self.run_.calls:
            if cmd[0] == "gh":
                self.assertEqual(cmd[1:3], ["pr", "view"])

    def test_artifacts_check_names_a_file_outside_the_list(self):
        out = self.start("S0")
        self.work_in(out, {"notify_client/payload.py": "x\n", "setup.cfg": "[x]\n"})
        self.assertEqual(self.artifacts_check(out, "stage-0-payload-type.md"),
                         "Artifacts check: outside: setup.cfg")

    def test_restart_resumes_the_same_branch_and_worktree(self):
        first = self.start("S0")
        again = mr.start_stage(self.home, SLUG, "S0", run=self.run_)
        self.assertTrue(again["resumed"])
        self.assertEqual((again["worktree"], again["branch"]), (first["worktree"], first["branch"]))


class PrStateTest(E2ECase):
    def test_failed_lookup_is_a_stop_never_merged_or_not(self):
        self.run_s0()
        self.run_.fail = True
        with self.assertRaises(mr.StageStop) as cm:
            mr.stage_state(self.home, SLUG, "S0", run=self.run_)
        self.assertIn(CLIENT, str(cm.exception))
        self.assertIn("gh pr view", str(cm.exception))

    def test_in_flight_stage_has_no_state(self):
        self.start("S0")
        state = mr.stage_state(self.home, SLUG, "S0", run=self.run_)
        self.assertEqual((state["pr"], state["state"], state["merged"]), ("", "", False))
        self.assertEqual(state["source"], "record")

    def test_cli_prints_null_for_a_home_stage(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = mr.main(["pr-state", "--home", str(self.home), "--slug", SLUG, "--stage", "f"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(buf.getvalue()), None)


if __name__ == "__main__":
    unittest.main()

"""Closeout of a multi-repository plan and the cloud runner's checks
(issue #382, D-7, D-8, D-9), in `scripts/multi_repo_close.py`: which
repositories were touched, their order (`repos` rows, home last), the
re-run (skip merged, reuse open, links in the home ledger), the `origin`
check, the stage-PR gate, the cloud refusal and `--plan`.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import importlib.util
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
HOST = "https://git.example.invalid/acme"
CLIENT_URL = f"{HOST}/notify-client.git"
DOCS_URL = f"{HOST}/notify-docs.git"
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
mc = load("multi_repo_close")


def pr_url(repo, n):
    return f"{HOST}/{repo}/pull/{n}"


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, **GIT_ENV})
    if r.returncode:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


class Runner:
    """A `run` for the module: git runs for real, with the hosted row URLs
    rewritten to local bare remotes (except `remote get-url`, so the
    `origin` check sees the hosted URL); `gh` answers from `self.gh`."""

    def __init__(self, rewrites):
        self.rewrites = rewrites
        self.calls = []
        self.gh = {}           # (repo, "stages"|"head") -> list; pr url -> view dict
        self.fail = None       # a substring: a gh call containing it fails

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        if cmd[0] == "gh":
            return self.gh_call(cmd)
        if "get-url" not in cmd:
            extra = []
            for local, hosted in self.rewrites.items():
                extra += ["-c", f"url.{local}.insteadOf={hosted}"]
            cmd = [cmd[0], *extra, *cmd[1:]]
        return subprocess.run(cmd, check=False, capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, **GIT_ENV})

    def gh_call(self, cmd):
        joined = " ".join(cmd)
        if self.fail and self.fail in joined:
            return SimpleNamespace(returncode=1, stdout="", stderr="HTTP 401: Bad credentials")
        if cmd[1:3] == ["pr", "view"]:
            return SimpleNamespace(returncode=0, stdout=json.dumps(self.gh.get(cmd[3], {})), stderr="")
        repo = cmd[cmd.index("--repo") + 1].rsplit("/", 1)[-1]
        kind = "head" if "--head" in cmd else "stages"
        return SimpleNamespace(returncode=0, stdout=json.dumps(self.gh.get((repo, kind), [])), stderr="")

    def gh_calls(self):
        return [c for c in self.calls if c[0] == "gh"]


def view(base, head, state, owner="acme"):
    return {"state": state, "baseRefName": base, "headRefName": head,
            "headRepositoryOwner": {"login": owner}, "mergedAt": "2026-12-08T00:00:00Z" if state == "MERGED" else None}


class CloseoutCase(unittest.TestCase):
    """Home `notify-hub` on `plan-notify-hub` with two sibling clones,
    `notify-client` and `notify-docs`, each with a local bare remote whose
    default branch is `main` and which holds `plan-notify-hub`. The plan's
    `## Repositories` lists client first, then docs."""

    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("git is not available")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name).resolve()
        self.work = self.top / "work"
        self.work.mkdir()
        self.run_ = Runner({})
        self.clients = {}
        for name, url in (("notify-client", CLIENT_URL), ("notify-docs", DOCS_URL)):
            bare = self.top / "remotes" / f"{name}.git"
            bare.mkdir(parents=True)
            git(bare, "init", "-q", "--bare")
            git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
            self.run_.rewrites[str(bare)] = url
            clone = self.work / name
            git(self.top, "clone", "-q", str(bare), str(clone))
            git(clone, "checkout", "-q", "-b", "main")
            (clone / "README.md").write_text(f"{name}\n", encoding="utf-8")
            git(clone, "add", "-A")
            git(clone, "commit", "-q", "-m", "init")
            git(clone, "push", "-q", "origin", "main", f"main:refs/heads/plan-{SLUG}")
            git(clone, "remote", "set-url", "origin", url)
            self.clients[name] = clone
        self.home = self.work / "notify-hub"
        self.home.mkdir()
        git(self.home, "init", "-q", "-b", f"plan-{SLUG}")
        shutil.copytree(EXAMPLE, self.home / ".plan")
        self.plan_path = self.home / ".plan" / "PLAN.md"
        self.ledger_path = self.home / ".plan" / "LEDGER.md"
        text = self.plan_path.read_text(encoding="utf-8")
        row = f"| notify-client | {CLIENT_URL} | squash |"
        self.plan_path.write_text(text.replace(row, row + f"\n| notify-docs | {DOCS_URL} | merge |"),
                                  encoding="utf-8")

    def advance(self, name):
        """One commit on the repository's origin plan-<slug>: it is touched."""
        clone = self.clients[name]
        git(clone, "checkout", "-q", f"plan-{SLUG}")
        (clone / "change.txt").write_text("change\n", encoding="utf-8")
        git(clone, "add", "-A")
        git(clone, "commit", "-q", "-m", "stage work")
        self.run_(["git", "-C", str(clone), "push", "-q", "origin", f"plan-{SLUG}"])
        git(clone, "checkout", "-q", "main")

    def plan(self):
        return mc.closeout_plan(self.home, SLUG, run=self.run_)

    def record_location(self, sid, repo, branch, pr=""):
        text = self.ledger_path.read_text(encoding="utf-8")
        self.ledger_path.write_text(mr.write_record(text, sid, repo, branch, pr), encoding="utf-8")


class TouchedAndOrderTest(CloseoutCase):
    def test_one_pr_per_touched_repository_in_row_order_home_last_none_merged(self):
        self.advance("notify-client")
        self.advance("notify-docs")
        out = self.plan()
        self.assertTrue(out["ready"])
        self.assertEqual([r["name"] for r in out["repos"]], ["notify-client", "notify-docs", "notify-hub"])
        self.assertEqual([r["action"] for r in out["repos"]], ["open", "open", "home"])
        self.assertEqual([r["final_merge"] for r in out["repos"]], ["squash", "merge", "merge"])
        self.assertEqual({r["default"] for r in out["repos"][:2]}, {"main"})
        for cmd in self.run_.gh_calls():
            self.assertNotIn(cmd[2], ("merge", "create"), cmd)

    def link(self, name, ref):
        path = self.home / ".plan" / name
        title, rest = path.read_text(encoding="utf-8").split("\n", 1)
        path.write_text(f"{title}\n\nIssue: {ref}\n{rest}", encoding="utf-8")

    def closes(self):
        return {r["name"]: r["closes"] for r in self.plan()["repos"]}

    def test_each_pr_carries_the_closing_lines_of_its_own_repository(self):
        git(self.home, "remote", "add", "origin", "https://git.example.invalid/acme/notify-hub.git")
        self.advance("notify-client")
        self.link("stage-0-payload-type.md", "acme/notify-client#4")
        self.link("stage-1-webhook-sender.md", "#7")
        self.assertEqual(self.closes(), {"notify-client": ["Closes acme/notify-client#4"], "notify-docs": [],
                                         "notify-hub": ["Closes acme/notify-hub#7"]})

    def test_an_issue_whose_work_is_not_all_in_its_repository_closes_with_home(self):
        self.advance("notify-client")
        self.link("stage-0-payload-type.md", "acme/notify-client#4")
        self.link("stage-1-webhook-sender.md", "acme/notify-client#4")  # home work for the same issue
        self.assertEqual(self.closes()["notify-hub"], ["Closes acme/notify-client#4"])

    def test_a_repository_without_a_pr_leaves_its_lines_to_home(self):
        self.link("stage-0-payload-type.md", "acme/notify-client#4")
        out = self.closes()
        self.assertEqual((out["notify-client"], out["notify-hub"]), ([], ["Closes acme/notify-client#4"]))

    def test_untouched_repository_is_no_changes_no_pr(self):
        self.advance("notify-client")
        out = self.plan()
        docs = out["repos"][1]
        self.assertEqual((docs["name"], docs["action"], docs["ahead"], docs["pr"]),
                         ("notify-docs", "no-changes", 0, ""))
        self.assertEqual(out["repos"][0]["action"], "open")

    def test_plan_without_repositories_is_single_repository(self):
        text = self.plan_path.read_text(encoding="utf-8")
        start = text.index("## Repositories")
        self.plan_path.write_text(text[:start] + text[text.index("## Stage index"):], encoding="utf-8")
        self.assertEqual(self.plan(), {"multi": False})
        self.assertEqual(self.run_.calls, [])


class RerunTest(CloseoutCase):
    def test_rerun_skips_the_merged_repository_and_opens_the_failed_one(self):
        self.advance("notify-client")
        self.advance("notify-docs")
        client_pr = pr_url("notify-client", 11)
        self.run_.gh[client_pr] = view("main", f"plan-{SLUG}", "OPEN")
        mc.record_closeout(self.home, SLUG, "notify-client", client_pr, run=self.run_)
        self.assertEqual(mc.parse_closeout(self.ledger_path.read_text(encoding="utf-8")),
                         {"notify-client": client_pr})
        # The docs PR failed to open; later the client PR is merged.
        self.run_.gh[client_pr] = view("main", f"plan-{SLUG}", "MERGED")
        out = self.plan()
        self.assertEqual([(r["name"], r["action"], r["pr"]) for r in out["repos"][:2]],
                         [("notify-client", "merged", client_pr), ("notify-docs", "open", "")])

    def test_rerun_reuses_an_open_pr(self):
        self.advance("notify-docs")
        docs_pr = pr_url("notify-docs", 4)
        self.run_.gh[("notify-docs", "head")] = [{"url": docs_pr, "state": "OPEN", "mergedAt": None}]
        self.assertEqual(self.plan()["repos"][1]["action"], "reuse")
        self.run_.gh[docs_pr] = view("main", f"plan-{SLUG}", "OPEN")
        mc.record_closeout(self.home, SLUG, "notify-docs", docs_pr, run=self.run_)
        docs = self.plan()["repos"][1]
        self.assertEqual((docs["action"], docs["pr"]), ("reuse", docs_pr))

    def test_record_rejects_a_pr_that_is_not_plan_to_default(self):
        bad = pr_url("notify-client", 12)
        self.run_.gh[bad] = view(f"plan-{SLUG}", f"plan-{SLUG}-s0", "OPEN")
        with self.assertRaises(mr.StageStop) as cm:
            mc.record_closeout(self.home, SLUG, "notify-client", bad, run=self.run_)
        self.assertIn("not plan-notify-hub -> main", str(cm.exception))
        self.assertNotIn("Closeout PRs", self.ledger_path.read_text(encoding="utf-8"))

    def test_recorded_pr_closed_without_merge_stops(self):
        self.advance("notify-client")
        closed = pr_url("notify-client", 13)
        self.ledger_path.write_text(mc.write_closeout(self.ledger_path.read_text(encoding="utf-8"),
                                                      "notify-client", closed), encoding="utf-8")
        self.run_.gh[closed] = view("main", f"plan-{SLUG}", "CLOSED")
        with self.assertRaises(mr.StageStop) as cm:
            self.plan()
        self.assertIn("closed without a merge", str(cm.exception))


class OriginAndGateTest(CloseoutCase):
    def test_origin_mismatch_stops_naming_both_and_every_problem(self):
        git(self.clients["notify-client"], "remote", "set-url", "origin", f"{HOST}/elsewhere.git")
        shutil.rmtree(self.clients["notify-docs"])
        with self.assertRaises(mr.StageStop) as cm:
            self.plan()
        msg = str(cm.exception)
        self.assertIn(f"{HOST}/elsewhere.git", msg)
        self.assertIn(CLIENT_URL, msg)
        self.assertIn(str(self.clients["notify-docs"]), msg)
        self.assertEqual(self.run_.gh_calls(), [])

    def test_open_stage_pr_in_another_repository_blocks_closeout(self):
        self.advance("notify-client")
        stage_pr = pr_url("notify-client", 7)
        self.record_location("S0", "notify-client", f"plan-{SLUG}-s0", stage_pr)
        self.run_.gh[stage_pr] = view(f"plan-{SLUG}", f"plan-{SLUG}-s0", "OPEN")
        self.run_.gh[("notify-client", "stages")] = [{"url": stage_pr, "headRefName": f"plan-{SLUG}-s0"}]
        out = self.plan()
        self.assertFalse(out["ready"])
        self.assertEqual(len(out["blockers"]), 2)
        self.assertIn("S0", out["blockers"][0])
        self.assertIn("still open", out["blockers"][1])
        self.assertEqual([r["action"] for r in out["repos"]], ["home"])

    def test_stage_in_flight_blocks_closeout(self):
        self.record_location("S0", "notify-client", f"plan-{SLUG}-s0")
        out = self.plan()
        self.assertFalse(out["ready"])
        self.assertIn("in flight in repo notify-client", out["blockers"][0])

    def test_merged_stage_pr_does_not_block(self):
        self.advance("notify-client")
        stage_pr = pr_url("notify-client", 7)
        self.record_location("S0", "notify-client", f"plan-{SLUG}-s0", stage_pr)
        self.run_.gh[stage_pr] = view(f"plan-{SLUG}", f"plan-{SLUG}-s0", "MERGED")
        self.assertTrue(self.plan()["ready"])

    def test_failed_gh_lookup_stops_naming_repo_and_call(self):
        self.run_.fail = "--base plan-notify-hub"
        with self.assertRaises(mr.StageStop) as cm:
            self.plan()
        msg = str(cm.exception)
        self.assertIn("repo notify-client", msg)
        self.assertIn("gh pr list", msg)


class LedgerSectionTest(unittest.TestCase):
    def test_section_goes_before_notes_and_rows_replace_in_place(self):
        text = (EXAMPLE / "LEDGER.md").read_text(encoding="utf-8")
        out = mc.write_closeout(text, "notify-client", pr_url("notify-client", 1))
        self.assertLess(out.index(mc.CLOSE_HEADING), out.index("## Notes"))
        self.assertGreater(out.index(mc.CLOSE_HEADING), out.index("## Status"))
        out = mc.write_closeout(out, "notify-client", pr_url("notify-client", 2))
        out = mc.write_closeout(out, "notify-docs", pr_url("notify-docs", 3))
        self.assertEqual(mc.parse_closeout(out), {"notify-client": pr_url("notify-client", 2),
                                                  "notify-docs": pr_url("notify-docs", 3)})
        self.assertEqual(mr.parse_records(out), {})


class CloudTest(unittest.TestCase):
    def test_refuses_a_plan_with_other_repositories(self):
        msg = mc.cloud_refusal((EXAMPLE / "PLAN.md").read_text(encoding="utf-8"))
        self.assertIn("/plan-run-cloud does not run multi-repository plans", msg)
        self.assertEqual(mc.main(["cloud-check", str(EXAMPLE / "PLAN.md")]), 1)

    def test_accepts_a_single_repository_plan(self):
        single = [p for p in sorted((ROOT / "examples").glob("*/.plan/PLAN.md"))
                  if not mr.parse_repos(p.read_text(encoding="utf-8"))]
        self.assertTrue(single)
        for path in single:
            self.assertIsNone(mc.cloud_refusal(path.read_text(encoding="utf-8")), path)
        self.assertEqual(mc.main(["cloud-check", str(single[0])]), 0)

    def test_pick_plan(self):
        self.assertEqual(mc.pick_plan(["main", "origin/plan-a"]), "plan-a")
        self.assertEqual(mc.pick_plan(["plan-a", "origin/plan-a"]), "plan-a")
        with self.assertRaises(mr.StageStop) as cm:
            mc.pick_plan(["plan-a", "origin/plan-b"])
        self.assertIn("--plan", str(cm.exception))
        self.assertEqual(mc.pick_plan(["plan-a", "origin/plan-b"], plan="b"), "plan-b")
        self.assertEqual(mc.pick_plan(["plan-a", "plan-b"], plan="plan-a"), "plan-a")
        with self.assertRaises(mr.StageStop):
            mc.pick_plan(["plan-a"], plan="c")
        with self.assertRaises(mr.StageStop):
            mc.pick_plan(["main"])


if __name__ == "__main__":
    unittest.main()

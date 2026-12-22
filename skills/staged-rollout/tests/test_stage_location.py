"""Where a stage of a multi-repository plan lives (issue #382, D-5, D-14):
the `## Stage locations` record in the home ledger, its validation, the
fallback search in the sibling clone, the PR lookup's stop, the X-stage start
in `scripts/multi_repo.py`, the checks that read the record
(`plan_run_local.py`'s stage heads, `renumber_stages.py`'s live-stage check),
and the four ledger readers over a ledger that carries the section.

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
HOOK = ROOT / "hooks" / "session-start"
SLUG = "notify-hub"
URL = "https://git.example.invalid/acme/notify-client.git"
PR = "https://git.example.invalid/acme/notify-client/pull/7"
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
prl = load("plan_run_local")
rn = load("renumber_stages")
ls = load("ledger_slice")


def plan_text():
    return (EXAMPLE / "PLAN.md").read_text(encoding="utf-8")


def ledger_text():
    return (EXAMPLE / "LEDGER.md").read_text(encoding="utf-8")


def git(repo, *args, check=True):
    env = {**os.environ, **GIT_ENV}
    r = subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True, text=True,
                       encoding="utf-8", env=env)
    if check and r.returncode:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def fake_gh(returncode=0, stdout="", stderr=""):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    run.calls = calls
    return run


class RecordFormatTest(unittest.TestCase):
    def test_absent_section_reads_as_no_records(self):
        self.assertEqual(mr.parse_records(ledger_text()), {})

    def test_write_creates_the_section_before_notes_and_reads_back(self):
        text = mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0")
        self.assertLess(text.index(mr.RECORD_HEADING), text.index("## Notes"))
        self.assertGreater(text.index(mr.RECORD_HEADING), text.index("## Status"))
        self.assertEqual(mr.parse_records(text),
                         {"S0": {"repo": "notify-client", "branch": f"plan-{SLUG}-s0", "pr": ""}})

    def test_write_replaces_the_row_in_place(self):
        text = mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0")
        text = mr.write_record(text, "S0", "notify-client", f"plan-{SLUG}-s0", PR)
        self.assertEqual(text.count("| S0 | notify-client |"), 1)
        self.assertEqual(mr.parse_records(text)["S0"]["pr"], PR)

    def test_template_section_parses_and_takes_a_row(self):
        template = (SKILL / "references" / "templates" / "LEDGER.md").read_text(encoding="utf-8")
        self.assertEqual(mr.parse_records(template), {})
        text = mr.write_record(template, "S0", "x", "plan-p-s0")
        self.assertEqual(list(mr.parse_records(text)), ["S0"])
        self.assertLess(text.index("| S0 | x |"), text.index("## Notes"))

    def test_duplicate_row_is_a_format_error(self):
        text = mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0")
        text = text.replace("| S0 | notify-client |", "| S0 | notify-client | plan-notify-hub-s0 | — |\n"
                            "| S0 | notify-client |", 1)
        with self.assertRaises(mr.PlanFormatError):
            mr.parse_records(text)


class RecordValidationTest(unittest.TestCase):
    def setUp(self):
        self.repos = mr.parse_repos(plan_text())

    def check(self, **record):
        base = {"repo": "notify-client", "branch": f"plan-{SLUG}-s0", "pr": ""}
        mr.check_record({**base, **record}, "S0", SLUG, self.repos, "notify-client")

    def test_sound_record_passes(self):
        self.check()
        self.check(branch=f"plan-{SLUG}-s0-redo-2", pr=PR)

    def test_forged_branch_is_rejected(self):
        for branch in ("main", f"plan-{SLUG}-s1", "plan-other-s0", f"plan-{SLUG}-s0;rm",
                       "--upload-pack=x", f"plan-{SLUG}-s0-redo-x"):
            with self.subTest(branch=branch), self.assertRaises(mr.StageStop):
                self.check(branch=branch)

    def test_foreign_pr_is_rejected(self):
        for pr in ("https://git.example.invalid/evil/notify-client/pull/7",
                   "https://github.com/acme/notify-client/pull/7",
                   "https://git.example.invalid/acme/notify-hub/pull/7",
                   "https://git.example.invalid/acme/notify-client/issues/7"):
            with self.subTest(pr=pr), self.assertRaises(mr.StageStop):
                self.check(pr=pr)

    def test_repo_that_is_not_a_row_is_rejected(self):
        with self.assertRaisesRegex(mr.StageStop, "names no row"):
            self.check(repo="notify-hub")

    def test_repo_other_than_the_index_cell_is_rejected(self):
        with self.assertRaisesRegex(mr.StageStop, "stage index says"):
            mr.check_record({"repo": "notify-client", "branch": f"plan-{SLUG}-s1", "pr": ""},
                            "S1", SLUG, self.repos, "")


class RemoteUrlTest(unittest.TestCase):
    """The forms one repository's URL is written in (#424)."""
    HTTPS = "https://git.example.invalid/acme/notify-client"
    SLUG = ("git.example.invalid", "acme", "notify-client")

    def test_repo_slug_reads_https_and_scp_forms(self):
        for url in (self.HTTPS, self.HTTPS + ".git", "https://tok@git.example.invalid/acme/notify-client.git",
                    "git.example.invalid:acme/notify-client", "git.example.invalid:acme/notify-client.git",
                    "git@git.example.invalid:acme/notify-client.git", "git@Git.Example.invalid:/Acme/notify-client"):
            with self.subTest(url=url):
                self.assertEqual(mr.repo_slug(url), self.SLUG)

    def test_repo_slug_of_other_forms_is_none(self):
        for url in ("ssh://git@git.example.invalid/acme/notify-client.git", "/srv/git/notify-client.git",
                    "C:/work/notify-client", "C:\\work\\notify-client", "file:///srv/acme/notify-client",
                    "git@git.example.invalid:notify-client.git"):
            with self.subTest(url=url):
                self.assertIsNone(mr.repo_slug(url))

    def test_an_scp_origin_matches_an_https_row_and_the_reverse(self):
        for scp in ("git@git.example.invalid:acme/notify-client.git", "git.example.invalid:acme/notify-client",
                    "GIT.example.invalid:acme/notify-client.git"):
            for https in (self.HTTPS, self.HTTPS + ".git", self.HTTPS + "/"):
                with self.subTest(scp=scp, https=https):
                    self.assertTrue(mr.same_remote(scp, https))
                    self.assertTrue(mr.same_remote(https, scp))
        self.assertTrue(mr.same_remote("git@git.example.invalid:acme/x.git", "git.example.invalid:acme/x"))

    def test_another_repository_or_host_does_not_match(self):
        scp = "git@git.example.invalid:acme/notify-client.git"
        for other in ("https://git.example.invalid/evil/notify-client", "https://github.com/acme/notify-client",
                      "git.example.invalid:acme/notify-hub", "/acme/notify-client"):
            with self.subTest(other=other):
                self.assertFalse(mr.same_remote(scp, other))

    def test_ssh_urls_match_each_other_only(self):
        ssh = "ssh://git@git.example.invalid/acme/notify-client.git"
        self.assertTrue(mr.same_remote(ssh, "ssh://git.example.invalid/acme/notify-client"))
        self.assertFalse(mr.same_remote(ssh, self.HTTPS))

    def test_a_windows_path_is_still_a_path(self):
        self.assertEqual(mr.https_form("C:/work/notify-client"), "C:/work/notify-client")


class PrLookupTest(unittest.TestCase):
    def setUp(self):
        self.row = mr.parse_repos(plan_text())[0]
        self.branch = f"plan-{SLUG}-s0"

    def test_failing_lookup_stops_naming_repo_and_call(self):
        run = fake_gh(returncode=1, stderr="HTTP 401: Bad credentials")
        with self.assertRaises(mr.StageStop) as ctx:
            mr.pr_state(self.row, PR, SLUG, self.branch, run=run)
        msg = str(ctx.exception)
        self.assertIn("notify-client", msg)
        self.assertIn("gh pr view", msg)
        self.assertIn("unknown", msg)
        self.assertNotIn("merged", msg.lower().replace("mergedat", ""))

    def test_missing_gh_stops(self):
        def run(cmd, **kw):
            raise FileNotFoundError("gh")
        with self.assertRaisesRegex(mr.StageStop, "notify-client.*gh pr view"):
            mr.pr_state(self.row, PR, SLUG, self.branch, run=run)

    def test_pr_with_another_base_or_head_is_rejected(self):
        for base, head in (("main", self.branch), (f"plan-{SLUG}", "evil")):
            out = json.dumps({"state": "MERGED", "baseRefName": base, "headRefName": head})
            with self.subTest(base=base, head=head), self.assertRaises(mr.StageStop):
                mr.pr_state(self.row, PR, SLUG, self.branch, run=fake_gh(stdout=out))

    def test_pr_from_a_fork_is_rejected(self):
        out = json.dumps({"state": "OPEN", "baseRefName": f"plan-{SLUG}", "headRefName": self.branch,
                          "headRepositoryOwner": {"login": "evil"}})
        with self.assertRaises(mr.StageStop):
            mr.pr_state(self.row, PR, SLUG, self.branch, run=fake_gh(stdout=out))

    def test_matching_pr_reports_its_state(self):
        out = json.dumps({"state": "MERGED", "baseRefName": f"plan-{SLUG}", "headRefName": self.branch,
                          "headRepositoryOwner": {"login": "acme"}})
        self.assertEqual(mr.pr_state(self.row, PR, SLUG, self.branch, run=fake_gh(stdout=out)),
                         {"state": "MERGED", "merged": True})
        out = json.dumps({"state": "OPEN", "baseRefName": f"plan-{SLUG}", "headRefName": self.branch})
        self.assertFalse(mr.pr_state(self.row, PR, SLUG, self.branch, run=fake_gh(stdout=out))["merged"])


class TwoReposCase(unittest.TestCase):
    """A home clone `notify-hub` on `plan-notify-hub` and a sibling clone
    `notify-client`, each with a local bare remote; the client's origin has
    `plan-notify-hub`, as bootstrap leaves it."""

    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("git is not available")
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.top = Path(self._tmp.name).resolve()
        self.remotes = self.top / "remotes"
        self.work = self.top / "work"
        self.work.mkdir()
        self.client_url = self.make_bare("notify-client")
        self.client = self.work / "notify-client"
        git(self.top, "clone", "-q", self.client_url, str(self.client))
        (self.client / "README.md").write_text("client\n", encoding="utf-8")
        git(self.client, "add", "-A")
        git(self.client, "commit", "-q", "-m", "init")
        git(self.client, "push", "-q", "origin", f"HEAD:refs/heads/plan-{SLUG}")
        git(self.client, "fetch", "-q", "origin")
        self.home = self.work / "notify-hub"
        self.home.mkdir()
        git(self.home, "init", "-q", "-b", f"plan-{SLUG}")
        shutil.copytree(EXAMPLE, self.home / ".plan")
        self.plan_path = self.home / ".plan" / "PLAN.md"
        self.ledger_path = self.home / ".plan" / "LEDGER.md"
        self.plan_path.write_text(plan_text().replace(URL, self.client_url), encoding="utf-8")
        git(self.home, "add", "-A")
        git(self.home, "commit", "-q", "-m", "plan")

    def make_bare(self, name):
        path = self.remotes / f"{name}.git"
        path.mkdir(parents=True)
        git(path, "init", "-q", "--bare")
        return str(path)

    def start(self, sid="S0", **kw):
        return mr.start_stage(self.home, SLUG, sid, **kw)


class StartStageTest(TwoReposCase):
    def test_fresh_start_cuts_the_branch_and_records_it(self):
        out = self.start()
        branch = f"plan-{SLUG}-s0"
        self.assertEqual(out["branch"], branch)
        self.assertFalse(out["resumed"])
        self.assertEqual(Path(out["worktree"]), self.work / f"notify-client-{SLUG}-s0")
        self.assertEqual(git(out["worktree"], "rev-parse", "--abbrev-ref", "HEAD"), branch)
        self.assertEqual(git(self.client, "rev-parse", f"refs/heads/{branch}"),
                         git(self.client, "rev-parse", f"refs/remotes/origin/plan-{SLUG}"))
        # No upstream: a bare `git push` must not land on plan-<slug>.
        self.assertEqual(git(self.client, "config", f"branch.{branch}.merge", check=False), "")
        rec = mr.parse_records(self.ledger_path.read_text(encoding="utf-8"))
        self.assertEqual(rec, {"S0": {"repo": "notify-client", "branch": branch, "pr": ""}})

    def test_second_start_resumes_without_a_second_row(self):
        self.start()
        again = self.start()
        self.assertTrue(again["resumed"])
        text = self.ledger_path.read_text(encoding="utf-8")
        self.assertEqual(text.count("| S0 | notify-client |"), 1)

    def test_branch_only_on_origin_is_resumed(self):
        branch = f"plan-{SLUG}-s0"
        git(self.client, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
        out = self.start()
        self.assertTrue(out["resumed"])
        self.assertEqual(git(out["worktree"], "rev-parse", "--abbrev-ref", "HEAD"), branch)

    def test_local_branch_without_a_worktree_is_resumed(self):
        branch = f"plan-{SLUG}-s0"
        git(self.client, "branch", "-q", branch, f"origin/plan-{SLUG}")
        out = self.start()
        self.assertTrue(out["resumed"])
        self.assertEqual(git(out["worktree"], "rev-parse", "--abbrev-ref", "HEAD"), branch)

    def test_redo_gets_its_own_branch_and_worktree(self):
        out = self.start(redo="2")
        self.assertEqual(out["branch"], f"plan-{SLUG}-s0-redo-2")
        self.assertEqual(Path(out["worktree"]).name, f"notify-client-{SLUG}-s0-redo-2")

    def test_mismatched_origin_stops_naming_both(self):
        other = self.make_bare("elsewhere")
        git(self.client, "remote", "set-url", "origin", other)
        with self.assertRaises(mr.StageStop) as ctx:
            self.start()
        self.assertIn(other, str(ctx.exception))
        self.assertIn(self.client_url, str(ctx.exception))
        self.assertEqual(mr.parse_records(self.ledger_path.read_text(encoding="utf-8")), {})

    def test_diverged_local_plan_branch_stops(self):
        git(self.client, "switch", "-q", "-c", f"plan-{SLUG}", f"origin/plan-{SLUG}")
        (self.client / "local.txt").write_text("x\n", encoding="utf-8")
        git(self.client, "add", "-A")
        git(self.client, "commit", "-q", "-m", "local only")
        with self.assertRaisesRegex(mr.StageStop, "diverged"):
            self.start()

    def test_missing_clone_stops_naming_the_path(self):
        shutil.rmtree(self.client)
        with self.assertRaises(mr.StageStop) as ctx:
            self.start()
        self.assertIn(str(self.client), str(ctx.exception))

    def test_missing_origin_plan_branch_stops(self):
        git(self.client, "push", "-q", "origin", f":refs/heads/plan-{SLUG}")
        git(self.client, "fetch", "-q", "--prune", "origin")
        with self.assertRaisesRegex(mr.StageStop, "bootstrap"):
            self.start()

    def test_home_stage_is_refused(self):
        with self.assertRaisesRegex(mr.StageStop, "home repository"):
            self.start("S1")

    def test_forged_record_stops_the_start(self):
        self.ledger_path.write_text(
            mr.write_record(ledger_text(), "S0", "notify-client", "main"), encoding="utf-8")
        with self.assertRaisesRegex(mr.StageStop, "branch"):
            self.start()

    def test_record_pr_adds_the_link_after_checking_it(self):
        self.start()
        with self.assertRaises(mr.StageStop):  # a local-path URL names no hosted repo
            mr.record_pr(self.home, SLUG, "S0", PR)


class RecordPrTest(unittest.TestCase):
    def test_link_is_added_to_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "notify-hub"
            shutil.copytree(EXAMPLE, home / ".plan")
            ledger = home / ".plan" / "LEDGER.md"
            ledger.write_text(mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0"),
                              encoding="utf-8")
            mr.record_pr(home, SLUG, "S0", PR)
            self.assertEqual(mr.parse_records(ledger.read_text(encoding="utf-8"))["S0"]["pr"], PR)
            with self.assertRaises(mr.StageStop):
                mr.record_pr(home, SLUG, "S0", "https://git.example.invalid/evil/notify-client/pull/7")
            with self.assertRaisesRegex(mr.StageStop, "no row"):
                mr.record_pr(home, SLUG, "S1", PR)


class ScpRowTest(TwoReposCase):
    """A clone made over SSH, with the table's row in either form (#424)."""
    SCP = "git.example.invalid:acme/notify-client.git"

    def plan_with(self, url):
        self.plan_path.write_text(plan_text().replace(URL, url), encoding="utf-8")
        return mr.parse_repos(self.plan_path.read_text(encoding="utf-8"))[0]

    def test_the_opening_check_and_record_pr_accept_the_same_row(self):
        git(self.client, "remote", "set-url", "origin", f"git@{self.SCP}")
        self.ledger_path.write_text(mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0"),
                                    encoding="utf-8")
        for url in (self.SCP, URL):
            with self.subTest(url=url):
                self.assertEqual(mr.check_clone(self.home, self.plan_with(url)), self.client)
                mr.record_pr(self.home, SLUG, "S0", PR)
                recorded = mr.parse_records(self.ledger_path.read_text(encoding="utf-8"))["S0"]["pr"]
                self.assertEqual(recorded, PR)

    def test_an_scp_row_still_refuses_another_repositorys_pr(self):
        self.plan_with(self.SCP)
        self.ledger_path.write_text(mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0"),
                                    encoding="utf-8")
        with self.assertRaisesRegex(mr.StageStop, "belongs to"):
            mr.record_pr(self.home, SLUG, "S0", "https://git.example.invalid/evil/notify-client/pull/7")


class LocateTest(TwoReposCase):
    def test_record_names_the_sibling_clone(self):
        self.start()
        where = mr.locate(self.home, self.plan_path.read_text(encoding="utf-8"),
                          self.ledger_path.read_text(encoding="utf-8"), SLUG, "S0")
        self.assertEqual(where["source"], "record")
        self.assertEqual(where["clone"], self.client)
        self.assertEqual(where["branch"], f"plan-{SLUG}-s0")

    def test_home_stage_has_no_location(self):
        self.assertIsNone(mr.locate(self.home, self.plan_path.read_text(encoding="utf-8"),
                                    ledger_text(), SLUG, "S1"))

    def test_no_record_finds_the_branch_in_the_sibling_clone(self):
        git(self.client, "branch", "-q", f"plan-{SLUG}-s0", f"origin/plan-{SLUG}")
        git(self.client, "push", "-q", "origin", f"HEAD:refs/heads/plan-{SLUG}-s0-redo-3")
        git(self.client, "fetch", "-q", "origin")
        where = mr.locate(self.home, self.plan_path.read_text(encoding="utf-8"), ledger_text(), SLUG, "S0")
        self.assertEqual(where["source"], "sibling")
        self.assertEqual(where["branch"], f"plan-{SLUG}-s0-redo-3")

    def test_no_record_and_no_branch_yet(self):
        where = mr.locate(self.home, self.plan_path.read_text(encoding="utf-8"), ledger_text(), SLUG, "S0")
        self.assertIsNone(where["branch"])

    def test_no_record_and_missing_clone_stops(self):
        shutil.rmtree(self.client)
        with self.assertRaises(mr.StageStop):
            mr.locate(self.home, self.plan_path.read_text(encoding="utf-8"), ledger_text(), SLUG, "S0")

    def test_cli_locate_prints_the_record(self):
        self.start()
        r = subprocess.run([sys.executable, str(SCRIPTS / "multi_repo.py"), "locate", "--home",
                            str(self.home), "--slug", SLUG, "--stage", "0"],
                           check=False, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["clone"], str(self.client))


class RunnerHeadsTest(TwoReposCase):
    def test_parse_index_carries_the_repo(self):
        stages = {s["id"]: s for s in prl.parse_index(plan_text())}
        self.assertEqual(stages["S0"]["repo"], "notify-client")
        self.assertNotIn("repo", stages["S1"])

    def test_stage_heads_found_in_the_other_repository_from_the_record(self):
        out = self.start()
        git(out["worktree"], "push", "-q", "origin", f"HEAD:refs/heads/{out['branch']}")
        plan = self.plan_path.read_text(encoding="utf-8")
        ledger = self.ledger_path.read_text(encoding="utf-8")
        where = prl.stage_clone(self.home, f"plan-{SLUG}", "S0", plan, ledger)
        self.assertEqual(where, self.client)
        heads = prl.stage_heads(where, f"plan-{SLUG}", "S0")
        self.assertEqual(list(heads), [f"refs/heads/{out['branch']}"])
        self.assertEqual(prl.stage_heads(self.home, f"plan-{SLUG}", "S0"), {})

    def test_no_record_home_stage_reads_home_as_today(self):
        plan = self.plan_path.read_text(encoding="utf-8")
        self.assertEqual(prl.stage_clone(self.home, f"plan-{SLUG}", "S1", plan, ledger_text()), self.home)
        self.assertEqual(prl.stage_clone(self.home, f"plan-{SLUG}", "S1", None, None), self.home)

    def test_forged_record_stops(self):
        ledger = mr.write_record(ledger_text(), "S0", "notify-client", "main")
        with self.assertRaises(mr.StageStop):
            prl.stage_clone(self.home, f"plan-{SLUG}", "S0", self.plan_path.read_text(encoding="utf-8"), ledger)


class RenumberLiveStageTest(TwoReposCase):
    def test_record_marks_the_stage_started(self):
        ledger = mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0")
        found = rn.located_stage_ids(self.home, SLUG, self.plan_path.read_text(encoding="utf-8"), ledger)
        self.assertEqual(found, {"S0"})

    def test_no_record_branch_in_sibling_marks_it_started(self):
        plan = self.plan_path.read_text(encoding="utf-8")
        self.assertEqual(rn.located_stage_ids(self.home, SLUG, plan, ledger_text()), set())
        git(self.client, "push", "-q", "origin", f"HEAD:refs/heads/plan-{SLUG}-s0")
        git(self.client, "fetch", "-q", "origin")
        self.assertEqual(rn.located_stage_ids(self.home, SLUG, plan, ledger_text()), {"S0"})

    def test_single_repository_plan_needs_nothing(self):
        single = (SKILL / "tests" / "fixtures" / "live-plan" / ".plan" / "PLAN.md").read_text(encoding="utf-8")
        self.assertEqual(rn.located_stage_ids(self.top, SLUG, single, ""), set())

    def test_forged_record_is_a_refusal(self):
        ledger = mr.write_record(ledger_text(), "S0", "notify-client", "plan-x-s0")
        with self.assertRaises(rn.Refusal):
            rn.located_stage_ids(self.home, SLUG, self.plan_path.read_text(encoding="utf-8"), ledger)

    def test_renumber_from_a_stage_worktree_reads_the_record(self):
        ledger = mr.write_record(ledger_text(), "S0", "notify-client", f"plan-{SLUG}-s0")
        self.ledger_path.write_text(ledger, encoding="utf-8")
        git(self.home, "commit", "-q", "-am", "record")
        tree = self.work / "notify-hub-s1"
        git(self.home, "worktree", "add", "-q", "-b", f"plan-{SLUG}-s1", str(tree))
        self.assertEqual(rn.renumber(tree / ".plan", SLUG), [])


class LedgerReadersTest(unittest.TestCase):
    """All four ledger readers over a ledger with S0 done and S0's location
    row: none reads the row as a status."""

    def ledger(self):
        text = ledger_text().replace("| S0 Payload type in the client | todo |",
                                     "| S0 Payload type in the client | done |")
        return mr.write_record(text, "S0", "notify-client", f"plan-{SLUG}-s0", PR)

    def test_plan_run_local(self):
        rows = prl.parse_ledger(self.ledger())
        self.assertEqual({k: v["status"] for k, v in rows.items()}, {"S0": "done", "S1": "todo", "SF": "todo"})

    def test_renumber_stages(self):
        self.assertEqual(rn.parse_ledger(self.ledger()), {"S0": "done", "S1": "todo", "SF": "todo"})

    def test_ledger_slice(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan_dir = Path(tmp) / ".plan"
            shutil.copytree(EXAMPLE, plan_dir)
            (plan_dir / "LEDGER.md").write_text(self.ledger(), encoding="utf-8")
            out = ls.build(plan_dir, "S1")
        status = out.split("=== Status")[1].split("===", 2)[2].split("=== Notes")[0]
        self.assertNotIn("notify-client", status)
        wide = out.split("=== Plan-wide (verbatim) ===")[1]
        self.assertIn(mr.RECORD_HEADING, wide)
        self.assertIn(f"| S0 | notify-client | plan-{SLUG}-s0 | {PR} |", wide)
        self.assertIn("BLOCKED: no", out)

    def test_session_start_hook(self):
        bash = shutil.which("bash")
        if bash is None or shutil.which("git") is None:
            self.skipTest("bash or git is not available")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
            shutil.copytree(EXAMPLE, repo / ".plan")
            (repo / ".plan" / "LEDGER.md").write_text(self.ledger(), encoding="utf-8")
            env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(ROOT))
            env.pop("COPILOT_CLI", None)
            env.pop("CURSOR_PLUGIN_ROOT", None)
            out = subprocess.run([bash, str(HOOK)], cwd=str(repo), env=env, capture_output=True,
                                 text=True, check=True, encoding="utf-8").stdout
        context = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Exactly one stage is runnable", context)
        self.assertIn("S1", context)


if __name__ == "__main__":
    unittest.main()

"""Scripted check for `scripts/nightshift.py`, the bookkeeping of `/work-nightshift`.

Issues are stubbed in the shape of `github_adapter.py fetch` output; commits
are made in a throwaway git repository. Covers: which issues run alone and
why the rest are left out; the blocker order; what a skip takes with it; the
two-failures stop; the usage answer; the gate before a push; the pull request
body, `Closes` lines included. The fixtures use generic values only.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_nightshift*.py' -v
"""

import contextlib
import importlib.util
import io
import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("nightshift", SKILL / "scripts" / "nightshift.py")
ns = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ns)

REPO, ME = "example-org/example-repo", "maintainer"
FROZEN = {"commit": "", "default_branch": "main", "never": ["*.md"],
          "entries": [{"pattern": "CLAUDE.md", "source": "agent"}, {"pattern": "hooks/", "source": "agent"},
                      {"pattern": ".github/workflows/", "source": "risk"}]}


def ticket(number, title="Tidy the parser", prompt="Fix `src/app.py`. Verify: run the tests.", after=(), **over):
    return {"tracker": "github", "target": {"repo": REPO}, "key": str(number), "title": title, "author": ME,
            "url": f"https://github.com/{REPO}/issues/{number}", "state": "open", "labels": [], "body": "",
            "sections": {}, "fields": {}, "thread": [], "ai_prompt": prompt, "ai_prompt_section": "AI prompt",
            "links": [{"kind": "blocks", "direction": "inward", "target": str(b)} for b in after], **over}


def sort(*tickets, opened=None, template=None):
    by = {int(t["key"]): t for t in tickets}
    issues = ns.triage(REPO, list(by), "main", FROZEN, template or {}, ME, by.__getitem__,
                       lambda repo, n: (opened or {}).get((repo, n), True))
    return [i["number"] for i in issues if i["status"] == "queued"], {i["number"]: i for i in issues}


def quiet(func, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = func(*args)
    return code, out.getvalue() + err.getvalue()


class Triage(unittest.TestCase):
    def test_a_wrong_start_says_what_to_do(self):
        with tempfile.TemporaryDirectory() as folder:
            code, said = quiet(ns.main, ["triage", "1", "--project-dir", folder])
            self.assertEqual(code, 2)
            self.assertIn("open the session in a clone", said)
            subprocess.run(["git", "init", "-q", folder], check=True)
            code, said = quiet(ns.main, ["triage", "ABC-12", "--project-dir", folder])
            self.assertEqual(code, 2)
            self.assertIn("work-issue", said)

    def test_an_issue_with_nothing_against_it_runs(self):
        run, by = sort(ticket(1, prompt="Proposed model/effort: sonnet-med\nFix `src/app.py`."))
        self.assertEqual(run, [1])
        self.assertEqual((by[1]["model"], by[1]["effort"], by[1]["notes"]), ("sonnet", "medium", []))

    def test_each_reason_to_leave_one_out(self):
        cases = {
            "closed": (ticket(1, state="closed"), "it is closed"),
            "decide": (ticket(1, "[Decide] Pick a format"), "decide ticket"),
            "spike": (ticket(1, "[Spike] Try a format"), "spike"),
            "label": (ticket(1, labels=["needs:user"]), "needs:user"),
            "no prompt": (ticket(1, prompt=None), "no AI prompt"),
            "other repo": (ticket(1, prompt="Repository `other-org/tool`. Fix it."), "other-org/tool"),
            "other base": (ticket(1, prompt="Base branch: develop\nFix it."), "develop"),
            "critical": (ticket(1, prompt="Edit `.github/workflows/ci.yml`."), "critical path"),
            "agent folder": (ticket(1, prompt="Edit `hooks/start.sh`."), "critical path"),
        }
        for name, (t, reason) in cases.items():
            with self.subTest(name):
                run, by = sort(t)
                self.assertEqual(run, [])
                self.assertIn(reason, by[1]["reason"])

    def test_naming_the_instructions_file_is_a_note(self):
        run, by = sort(ticket(1, prompt="Follow the repository's `CLAUDE.md`. Fix `src/app.py`."))
        self.assertEqual(run, [1])
        self.assertIn("a commit that changes it is discarded", by[1]["notes"][0])

    def test_another_author_and_a_missing_tier_are_shown(self):
        _, by = sort(ticket(1, author="someone-else"))
        self.assertIn("written by someone-else", by[1]["notes"][0])
        self.assertIn("no model or effort", by[1]["notes"][1])

    def test_the_tier_is_the_one_assess_gives(self):
        t = ticket(1, prompt="Proposed model/effort: haiku-low\nFix it.", issue_fields={"Driver": "opus-high"})
        _, by = sort(t, template={"issue_fields": {"Driver": {"source": "effort"}}})
        self.assertEqual((by[1]["model"], by[1]["effort"]), ("opus", "high"))

    def test_blockers_run_first(self):
        self.assertEqual(sort(ticket(1, after=[3]), ticket(2), ticket(3))[0], [2, 3, 1])

    def test_a_blocker_outside_the_list(self):
        for state, runs in ((True, []), (None, []), (False, [1])):
            with self.subTest(state):
                self.assertEqual(sort(ticket(1, after=[9]), opened={(REPO, 9): state})[0], runs)
        _, by = sort(ticket(1, after=["other-org/tool#4"]))
        self.assertIn("other-org/tool#4", by[1]["reason"])

    def test_a_left_out_blocker_takes_the_chain_with_it(self):
        run, by = sort(ticket(1, prompt=None), ticket(2, after=[1]), ticket(3, after=[2]), ticket(4))
        self.assertEqual(run, [4])
        self.assertIn("depends on #2", by[3]["reason"])

    def test_a_closed_blocker_in_the_list_blocks_nothing(self):
        self.assertEqual(sort(ticket(1, state="closed"), ticket(2, after=[1]))[0], [2])

    def test_a_circle_is_left_out(self):
        run, by = sort(ticket(1, after=[2]), ticket(2, after=[1]), ticket(3))
        self.assertEqual(run, [3])
        self.assertIn("circle", by[1]["reason"])


class Usage(unittest.TestCase):
    def verdict(self, five, weekly=None, limits=None):
        readings = {w: {"percent": p, "resets_at": 2000.0} for w, p in (("five_hour", five), ("weekly", weekly))
                    if p is not None}
        return ns.usage_verdict(readings, limits or {}, 1000.0)[0]

    def test_the_rules_are_the_shared_ones(self):
        self.assertTrue(self.verdict(79, 89))
        self.assertFalse(self.verdict(80, 10))
        self.assertFalse(self.verdict(10, 90))

    def test_a_setting_only_makes_them_stricter(self):
        self.assertFalse(self.verdict(50, limits={"five_hour": 50}))
        self.assertFalse(self.verdict(85, limits={"five_hour": 99}))

    def test_only_the_5_hour_limit_is_waited_for(self):
        def reset(five, weekly, resets=2000.0, limits=None):
            readings = {"five_hour": {"percent": five, "resets_at": resets},
                        "weekly": {"percent": weekly, "resets_at": 9000.0}}
            return ns.usage_wait(readings, limits or {}, 1000.0, {})

        self.assertEqual(reset(85, 10), 2000.0)
        self.assertEqual(reset(50, 10, limits={"five_hour": 50}), 2000.0)
        self.assertIsNone(reset(10, 10))                     # nothing holds
        self.assertIsNone(reset(85, 90))                     # the weekly limit holds too
        self.assertIsNone(reset(10, 90))
        self.assertIsNone(reset(85, 10, resets=None))        # no reset time
        self.assertIsNone(reset(85, 10, resets=10**6))       # longer than the longest wait

    def test_a_wait_says_how(self):
        later = str(time.time() + 600)
        with mock.patch.dict("os.environ", clear=True):
            code, out = quiet(ns.main, ["usage", "--usage-5h", "85", "--resets-5h", later])
        self.assertEqual(code, 4)
        self.assertIn("usage_limits.py", out)
        self.assertIn(" wait --until ", out)
        self.assertIn(" --for 540", out)

    def test_exit_codes(self):
        with mock.patch.dict("os.environ"):
            for var in ns.CEILINGS.values():
                ns.os.environ.pop(var, None)
            self.assertEqual(quiet(ns.main, ["usage", "--usage-5h", "5", "--usage-weekly", "5"])[0], 0)
            self.assertEqual(quiet(ns.main, ["usage", "--usage-5h", "95"])[0], 3)
            self.assertEqual(quiet(ns.main, ["usage"])[0], 2)
            self.assertEqual(quiet(ns.main, ["usage", "--usage-weekly", "5"])[0], 2)
            ns.os.environ["CLAUDE_NIGHTSHIFT_MAX_5H"] = "lots"
            self.assertEqual(quiet(ns.main, ["usage", "--usage-5h", "5"])[0], 2)


class Run(unittest.TestCase):
    """A run over a throwaway repository, which stands in for the worktree."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tree, self.run_dir = Path(tmp.name) / "tree", Path(tmp.name) / "run"
        self.run_dir.mkdir()
        self.tree.mkdir()
        self.git("init", "-q", "-b", "nightshift/2026-01-02")
        for key, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false")):
            self.git("config", key, value)
        (self.tree / "app.py").write_text("one\n", encoding="utf-8")
        self.git("add", "app.py")
        self.git("commit", "-qm", "start")
        self.base = self.git("rev-parse", "HEAD")
        _, by = sort(ticket(1), ticket(2), ticket(3, after=[2]), ticket(4, "Fix #9 for good"))
        anchor = {"commit": self.base, "plugin": {"risk": ["*.sql"], "agent": ["CLAUDE.md"], "never": []}}
        ns.save({"run": str(self.run_dir), "repo": REPO, "clone": str(self.tree), "default": "main",
                 "branch": "nightshift/2026-01-02", "base": self.base, "worktree": str(self.tree), "anchor": anchor,
                 "checks": [], "begun": False, "issues": [by[n] for n in (1, 2, 3, 4)], "attempts": []})
        self.assertEqual(self.night("begin", "--check", "make test")[0], 0)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.tree), *args], check=True, capture_output=True,
                              text=True).stdout.strip()

    def night(self, cmd, *args):
        return quiet(ns.main, [cmd, "--run", str(self.run_dir), *args])

    def commit(self, message, path="app.py", text="two\n"):
        (self.tree / path).write_text(text, encoding="utf-8")
        self.git("add", path)
        self.git("commit", "-qm", message)

    def test_a_day_s_name_is_reused_until_a_run_begins_or_a_branch_has_it(self):
        day, folder = "2026-01-02", self.run_dir.parent / "runs"
        (folder / day).mkdir(parents=True)
        state = {"run": str(folder / day), "begun": False}
        ns.save(state)

        def name(branches=""):
            with mock.patch.object(ns, "git", lambda _, *args: branches if args[0] == "ls-remote" else ""):
                return ns.free_name(self.tree, folder, "night/", day)
        self.assertEqual(name(), day)
        self.assertEqual(name(f"abc\trefs/heads/night/{day}"), f"{day}-2")
        ns.save({**state, "begun": True})
        self.assertEqual(name(), f"{day}-2")

    def test_a_clean_commit_is_let_through_and_the_next_issue_follows(self):
        self.commit("feat: change it (#1)")
        code, out = self.night("done", "--issue", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("clean: push", out)
        self.assertIn("next: #2", out)

    def test_what_is_not_let_through(self):
        cases = {
            "closing word": (("fix: it, closes #1",), "closes the issue"),
            "closing colon": (("Fix: #1",), "closes the issue"),
            "another number": (("feat: change it (#12)",), "does not name #1"),
            "critical": (("feat: rules (#1)", "CLAUDE.md"), "critical path"),
        }
        for name, (commit, why) in cases.items():
            with self.subTest(name):
                self.commit(*commit)
                code, out = self.night("done", "--issue", "1")
                self.assertEqual(code, 3, out)
                self.assertIn(why, out)
                self.git("reset", "-q", "--hard", self.base)
        self.commit("feat: a (#1)")
        self.commit("feat: b (#1)", text="three\n")
        self.assertIn("exactly one commit", self.night("done", "--issue", "1")[1])
        self.git("reset", "-q", "--hard", "HEAD~1")
        (self.tree / "left.txt").write_text("x", encoding="utf-8")
        self.assertIn("uncommitted", self.night("done", "--issue", "1")[1])
        self.assertEqual(ns.load(str(self.run_dir))["issues"][0]["status"], "queued")

    def test_a_skip_names_the_commit_to_go_back_to_and_takes_dependents(self):
        self.commit("feat: change it (#1)")
        self.night("done", "--issue", "1")
        code, out = self.night("skip", "--issue", "2", "--cause", "decision", "--reason", "two formats are named")
        self.assertEqual(code, 0)
        self.assertIn("and #3 with it", out)
        self.assertIn(f"discard to: {self.git('rev-parse', 'HEAD')}", out)
        self.assertIn("next: #4", out)

    def fail_twice(self, first, second):
        for n, (cause, what) in (("1", first), ("2", second)):
            out = self.night("skip", "--issue", n, "--cause", cause, "--what", what, "--reason", "r")[1]
        return out

    def test_two_failures_alike_stop_the_run(self):
        self.assertIn("next: stop: #1 and #2", self.fail_twice(("checks", "make test"), ("checks", "Make  test")))

    def test_two_different_failures_do_not(self):
        self.assertIn("next: #4", self.fail_twice(("checks", "make test"), ("checks", "make lint")))

    def test_two_decisions_do_not(self):
        self.assertIn("next: #4", self.fail_twice(("decision", ""), ("decision", "")))

    def test_a_failure_needs_its_command(self):
        self.assertEqual(self.night("skip", "--issue", "1", "--cause", "checks", "--reason", "red")[0], 2)

    def test_an_issue_that_could_not_be_published_is_taken_back(self):
        self.commit("feat: change it (#1)")
        self.night("done", "--issue", "1")
        out = self.night("skip", "--issue", "1", "--cause", "refused", "--what", "publish", "--reason", "no")[1]
        self.assertIn(f"discard to: {self.base}", out)

    def test_the_body(self):
        self.assertEqual(self.night("body", "--state", "running")[0], 2)  # no commit, no pull request
        self.commit("feat: change it (#1)")
        self.night("done", "--issue", "1", "--changelog", "Better.", "--note", f"not run in {self.tree}/app.py")
        self.night("skip", "--issue", "2", "--cause", "checks", "--what", "t", "--reason", "it would resolve #7 only")
        out = self.night("body", "--state", "running")[1]
        self.assertIn("--draft", out)
        body = (self.run_dir / "body.md").read_text(encoding="utf-8")
        self.assertTrue(body.startswith("**Nightshift in progress**. 1 done, 2 skipped, 1 not started."), body)
        self.assertEqual([m.group(0) for m in ns.CLOSING_RE.finditer(body)], ["Closes #1"])
        self.assertNotIn(str(self.tree), body)
        self.assertIn("- #3", body.split("## Skipped")[1].split("## Not started")[0])
        self.assertNotIn("Better.", body)

        self.assertEqual(self.night("body", "--state", "stopped", "--pr", "5")[0], 2)  # it says why
        out = self.night("body", "--state", "stopped", "--reason", "the usage limit is close", "--pr", "5")[1]
        self.assertIn(f"repos/{REPO}/pulls/5", out)
        sent = json.loads((self.run_dir / "body.json").read_text(encoding="utf-8"))["body"]
        self.assertTrue(sent.startswith("**Nightshift stopped**: the usage limit is close."), sent)
        self.assertIn("Better.", sent)


if __name__ == "__main__":
    unittest.main()

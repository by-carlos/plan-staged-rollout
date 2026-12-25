"""Scripted check for `scripts/nightshift_review.py`, the bookkeeping of
`/work-nightshift review`.

A throwaway repository holds a branch of three issues; GitHub is a dictionary.
Covers: what counts as on the branch; which pull requests are refused; taking an
issue out with its dependents; the gate before a push; the rebuilt body, closing
lines included; the question's first line and the merge method. The fixtures use
generic values only.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_nightshift*.py' -v
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("nightshift_review", SKILL / "scripts" / "nightshift_review.py")
nr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nr)

REPO, BRANCH = "example-org/example-repo", "nightshift/2026-01-02"
BODY = """**Nightshift {state}**. 3 done, 1 skipped, 1 not started. Updated now.

## Done

- #1 One (`abc`)

## Skipped

- #8 Eight: needs a decision: which format

## Not started

- #9 Nine

## Closes on merge

Closes #1
Closes #2
Closes #3
"""


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.origin, self.clone = root / "origin.git", root / "clone"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.clone)], check=True, capture_output=True)
        self.tree = self.clone
        for key, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false")):
            self.git("config", key, value)
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.commit("start", "app.py")
        self.git("push", "-q", "origin", "HEAD:main")
        self.git("switch", "-qc", BRANCH)
        self.shas = {n: self.commit(f"feat: {word} (#{n})", f"{word}.py")
                     for n, word in ((1, "one"), (2, "two"), (3, "three"))}
        self.publish()
        self.git("switch", "-q", "main")
        self.after = {}
        self.pr = {"number": 5, "state": "open", "draft": False, "mergeable": True, "html_url": "https://example.com/5",
                   "body": BODY.format(state="finished"),
                   "head": {"ref": BRANCH, "sha": self.shas[3], "repo": {"full_name": REPO}},
                   "base": {"ref": "main", "repo": {"default_branch": "main"}}}
        self.settings = {"allow_merge_commit": True, "allow_squash_merge": True, "allow_rebase_merge": False}
        for target, name, value in (
                (nr.wc, "origin_repo", lambda _: REPO), (nr.ga, "gh_api", lambda _: self.pr),
                (nr.ib, "lookup_merge", lambda _: (self.settings, [])),
                (nr, "fetch_issue", lambda repo, n, *_: {"number": n, "title": f"Issue {n}", "url": "", "text": "do it",
                                                         "after": self.after.get(n, []), "result": None, "reason": ""})):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CLAUDE_CODE_SESSION_ATTENDED", None)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.tree), *args], check=True, capture_output=True,
                              text=True).stdout.strip()

    def commit(self, message, path, text="x = 1\n"):
        (self.tree / path).write_text(text, encoding="utf-8")
        self.git("add", path)
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def publish(self):
        self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}")

    def call(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = nr.main(list(args))
        return code, out.getvalue()

    def review(self, cmd, *args):
        return self.call(cmd, "--run", str(self.run_dir), *args)

    def start(self):
        code, out = self.call("start", "5", "--project-dir", str(self.clone))
        self.assertEqual(code, 0, out)
        self.run_dir = Path(re.search(r"^run folder: (.*)$", out, re.MULTILINE).group(1))
        state = nr.ns.load(str(self.run_dir))
        if not Path(state["worktree"]).exists():
            self.git("worktree", "add", "-q", "--detach", state["worktree"], state["head"])
        self.tree = Path(state["worktree"])
        return out

    def verdicts(self, **results):
        for n, result in results.items():
            code, out = self.review("verdict", "--issue", n[1:], "--result", result, "--reason", f"was {result}")
            self.assertEqual(code, 0, out)
        return out

    def send(self):
        """Publish the review's commits and its text, as the session would."""
        self.publish()
        code, out = self.review("body", "--description", "Three small things.", "--check", "make test")
        self.assertEqual(code, 0, out)
        self.pr["body"] = json.loads((self.run_dir / "body.json").read_text(encoding="utf-8"))["body"].strip()
        self.pr["head"]["sha"] = self.git("rev-parse", "HEAD")

    def test_a_finished_run_is_read_from_its_commits(self):
        out = self.start()
        self.assertIn("state: a finished run", out)
        self.assertIn("issues on the branch: 3", out)
        self.assertIn("#8 Eight: needs a decision", out)
        self.assertNotIn("mismatch", out)
        self.assertNotIn("critical", out)

    def test_where_the_run_ended(self):
        self.pr.update(draft=True, body=BODY.format(state="stopped"))
        self.assertIn("state: an unfinished run", self.start())
        self.pr.update(body="Change description: x\n\n" + BODY.format(state="in progress"))
        self.assertIn("IN PROGRESS", self.call("start", "#5", "--project-dir", str(self.clone))[1])

    def test_what_is_not_reviewed(self):
        for change, why in (({"state": "closed"}, "closed"), ({"body": "Closes #1"}, "did not write it"),
                            ({"base": {"ref": "dev", "repo": {"default_branch": "main"}}}, "default branch"),
                            ({"head": {**self.pr["head"], "repo": {"full_name": "a/b"}}}, "another repository")):
            with self.subTest(why), mock.patch.dict(self.pr, change):
                code, out = self.call("start", "5", "--project-dir", str(self.clone))
                self.assertEqual(code, 2)
                self.assertIn(why, out)
        out = self.call("start", "https://github.com/other/repo/pull/5", "--project-dir", str(self.clone))[1]
        self.assertIn("open the session there", out)

    def test_the_text_and_the_branch_disagree(self):
        self.pr["body"] = BODY.format(state="finished").replace("Closes #3", "Closes #4").replace("#8 Eight", "#2 Two")
        out = self.start()
        self.assertIn("the body closes #4", out)
        self.assertIn("the body does not close it", out)
        self.assertIn('lists #2 under "Skipped"', out)

    def test_taking_one_out_takes_its_dependents(self):
        self.after = {3: [2]}
        self.start()
        out = self.verdicts(i1="kept", i2="out")
        self.assertIn("and #3 with it", out)
        self.assertLess(out.index(self.shas[3]), out.index(self.shas[2]))  # newest first
        self.assertEqual(self.review("verdict", "--issue", "3", "--result", "kept", "--reason", "r")[0], 3)
        self.assertIn("#2 is out, and", self.review("check")[1])
        for n in (3, 2):
            self.git("revert", "--no-edit", self.shas[n])
        self.assertIn("clean: push", self.review("check")[1])
        self.send()
        self.assertEqual(nr.CLOSES_RE.findall(self.pr["body"]), ["1"])
        self.assertIn("- #3 Issue 3: it depends on #2", self.pr["body"].split("## Taken out")[1])
        # A second review finds the issues gone, and keeps the reason.
        self.assertIn("issues on the branch: 1", self.start())
        self.verdicts(i1="kept")
        self.send()
        self.assertIn("- #2 Issue 2: was out", self.pr["body"])

    def test_the_gate(self):
        self.start()
        self.assertIn("#3 has no verdict", self.review("check")[1])
        self.verdicts(i1="kept", i2="fixed", i3="kept")
        self.assertIn("#2 is fixed, and no second commit", self.review("check")[1])
        self.commit("fix: two, fixes #2 (#2)", "two.py", "x = 2\n")
        self.assertIn("closes #2 at the merge", self.review("check")[1])
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.commit("fix: two (#2)", "CLAUDE.md")
        self.assertIn("critical path", self.review("check")[1])
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.commit("fix: two (#2)", "two.py", "x = 2\n")
        code, out = self.review("check")
        self.assertEqual(code, 0, out)
        self.assertIn(f"origin HEAD:refs/heads/{BRANCH}", out)
        self.commit("fix: one (#1)", "one.py", "x = 2\n")
        self.assertIn("its verdict is `fixed`", self.review("check")[1])
        self.git("reset", "-q", "--hard", self.shas[2])
        self.assertIn("never rewritten", self.review("check")[1])

    def test_the_question_opens_on_the_verdict(self):
        self.start()
        self.verdicts(i1="kept", i2="fixed", i3="out")
        self.commit("fix: two (#2)", "two.py", "x = 2\n")
        self.git("revert", "--no-edit", self.shas[3])
        self.assertEqual(self.review("ask")[0], 3)  # GitHub still has the old text and commits
        self.commit("docs: correct the changelog", "CHANGELOG.md")
        self.send()
        others = self.pr["body"].split("## Other commits")[1].split("##")[0]
        self.assertIn("docs: correct the changelog", others)
        self.assertEqual(others.count("- "), 1)  # not the revert, which "Taken out" tells
        self.pr["draft"] = True
        self.assertIn("gh pr ready 5", self.review("ask")[1])
        self.pr["draft"] = False
        code, out = self.review("ask")
        self.assertEqual(code, 0, out)
        ask = json.loads(out)
        self.assertEqual(ask["question"].split("\n")[0], "Safe to merge: 2 issues, 1 fixed, 1 taken out")
        self.assertIn("Merge now", [o["label"] for o in ask["options"]])
        warned = json.loads(self.review("ask", "--warning", "one check needs a phone")[1])["question"]
        self.assertTrue(warned.startswith("Read the warnings before merging: 2 issues"))
        self.assertEqual(self.review("merge")[0], 3)  # no yes yet
        self.assertIn(f"5 --repo {REPO} --merge --delete-branch", self.review("merge", "--confirm")[1])
        os.environ["CLAUDE_CODE_SESSION_ATTENDED"] = "0"
        for cmd in (("ask",), ("merge", "--confirm")):
            self.assertIn("nobody is watching", self.review(*cmd)[1])

    def test_no_merge_commit_is_said_in_the_question(self):
        self.settings["allow_merge_commit"] = False
        self.start()
        self.verdicts(i1="kept", i2="kept", i3="kept")
        self.send()
        question = json.loads(self.review("ask")[1])["question"]
        self.assertTrue(question.startswith("Safe to merge: 3 issues"))
        self.assertIn("does not allow merge commits", question)
        self.assertIn("--squash", self.review("merge", "--confirm")[1])

    def test_nothing_left_to_merge(self):
        self.start()
        self.verdicts(i1="out", i2="out", i3="out")
        for n in (3, 2, 1):
            self.git("revert", "--no-edit", self.shas[n])
        self.send()
        self.assertEqual(nr.CLOSES_RE.findall(self.pr["body"]), [])
        self.assertIn("nothing to merge", self.review("ask")[1])


if __name__ == "__main__":
    unittest.main()

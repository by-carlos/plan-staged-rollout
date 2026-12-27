"""A home stage repeated after a usage limit passes the real preflight.

The driver and the preflight are each tested alone elsewhere: the driver's
stand-in session never runs preflight, and preflight's tests start it by hand.
Here the stand-in session runs the real `preflight.py` from the folder the
driver starts it in, so a launch folder that preflight refuses fails the test.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_limit_repeat*.py' -v
"""

import json
import sys
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_plan_run_local as loop
import test_preflight as pre

SESSION = textwrap.dedent('''\
    """Stands in for `claude -p`: preflight for real, then a limit or the work."""
    import json, os, re, subprocess, sys
    from pathlib import Path

    args = sys.argv[1:]
    prompt = args[args.index("-p") + 1]
    def say(**line):
        print(json.dumps(line), flush=True)
    def git(cwd, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=cwd,
                       check=True, capture_output=True)
    def row(tree, status):
        path = Path(tree) / ".plan" / "LEDGER.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"^(\\| " + stage + r" [^|]*\\| )\\w+", r"\\g<1>" + status, text, flags=re.M),
                        encoding="utf-8")
    model = args[args.index("--model") + 1]
    say(type="system", subtype="init", session_id="fake", model="claude-" + model + "-5-5",
        permissionMode=args[args.index("--permission-mode") + 1])
    if "stage-run" not in prompt:  # closeout
        say(type="result", subtype="success", is_error=False, result="closed", session_id="fake")
        sys.exit(0)
    stage = "S" + prompt.split()[1].upper()
    clone = Path(os.environ["TEST_CLONE"])
    log = Path(os.environ["TEST_LOG"])
    seen = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    first = stage == "S1" and not any(s["stage"] == "S1" for s in seen)
    how = os.environ.get("TEST_LIMIT", "") if first else ""
    entry = {"stage": stage, "cwd": os.getcwd(), "verdict": "", "out": "",
             "dirs": [args[i + 1] for i, a in enumerate(args) if a == "--add-dir"]}
    if how != "before-preflight":
        cp = subprocess.run([sys.executable, os.environ["TEST_PREFLIGHT"], "--slug", "demo", "--stage", stage],
                            capture_output=True, text=True)
        entry.update(verdict=(cp.stdout or cp.stderr).splitlines()[0], out=cp.stdout + cp.stderr)
    with log.open("a") as fh:
        fh.write(json.dumps(entry) + "\\n")
    if how:
        if how not in ("before-preflight", "before-branch"):  # it has started: branch, worktree, a commit
            tree, branch = clone.parent / "repo-s1", "plan-demo-s1"
            git(clone, "worktree", "add", str(tree), "-b", branch, "plan-demo")
            row(tree, "doing")
            (tree / "work.txt").write_text("half\\n", encoding="utf-8")
            git(tree, "add", ".")
            git(tree, "commit", "-m", "half the stage")
            if how != "unpushed":
                git(tree, "push", "-u", "origin", branch)
            if how == "uncommitted":
                (tree / "work.txt").write_text("more\\n", encoding="utf-8")
            if how in ("no-worktree", "origin-only"):
                git(clone, "worktree", "remove", str(tree))
            if how == "origin-only":
                git(clone, "branch", "-D", branch)
        say(type="rate_limit_event", rate_limit_info={
            "status": "rejected", "rateLimitType": "five_hour", "isUsingOverage": False,
            "resetsAt": int(os.environ["TEST_RESET"])})
        say(type="result", subtype="success", is_error=True, result="You've hit your session limit",
            session_id="fake")
        sys.exit(1)
    if entry["verdict"].startswith(("OK", "REPORT")):
        row(clone, "done")
        git(clone, "commit", "-am", stage + " done")
        git(clone, "push")
    say(type="result", subtype="success", is_error=False, result=entry["verdict"], session_id="fake")
''')


class RepeatCase(pre.PreflightCase):
    flags = ""

    def setUp(self):
        super().setUp()
        self.tmp, self.repo = self._tmp, self.clone  # the names `LoopBase.drive` reads
        self.fake = self.root / "session.py"
        self.fake.write_text(SESSION, encoding="utf-8")
        self.tree = self.root / "repo-s1"
        if self.flags:
            plan = self.clone / ".plan" / "PLAN.md"
            plan.write_text(plan.read_text(encoding="utf-8").replace(
                "## Frozen decisions", f"Plan flags: {self.flags}\n\n## Frozen decisions"), encoding="utf-8")
            pre.git(self.clone, "commit", "-am", "flags")
            pre.git(self.clone, "push")

    def run_driver(self, limit="", resume=None):
        clock = loop.FakeClock()
        log = self.root / "sessions.jsonl"
        env = {"PATH": self.env["PATH"], "FAKE_GH_PRS": str(self.prs_file), "TEST_LOG": str(log),
               "TEST_CLONE": str(self.clone), "TEST_PREFLIGHT": str(pre.SCRIPT), "TEST_LIMIT": limit,
               "TEST_RESET": str(int(clock.now + 3600)), "CLAUDE_STAGE_MAX_PARALLEL": "1"}
        line, state = loop.LoopBase.drive(self, env, resume=resume, clock=clock)
        self.sessions = [json.loads(entry) for entry in log.read_text().splitlines()]
        return line, [(s["id"], s["outcome"]) for s in state["stages"]]

    def starts(self, stage="S1"):
        return [s for s in self.sessions if s["stage"] == stage]

    def assert_in(self, session, folder):
        self.assertEqual(Path(session["cwd"]).resolve(), folder.resolve())

    def assert_resumed(self, session):
        self.assertTrue(session["verdict"].startswith("REPORT"), session["out"])
        self.assertIn("resume: S1's branch plan-demo-s1 already has commits", session["out"])
        self.assert_in(session, self.tree)


class AfterALimit(RepeatCase):
    def check_repeat(self, limit):
        line, outcomes = self.run_driver(limit)
        first, repeat = self.starts()
        self.assertEqual(first["verdict"], "OK", first["out"])
        self.assert_in(first, self.clone)
        self.assert_resumed(repeat)
        self.assertEqual(repeat["dirs"], [])
        self.assertEqual(outcomes[:2], [("S1", "stage-limited"), ("S1", "done")], line)
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual((self.tree / "work.txt").read_text(encoding="utf-8"), "half\n")

    def test_the_repeat_resumes_pushed_work(self):
        self.check_repeat("pushed")

    def test_the_repeat_resumes_work_that_was_only_committed(self):
        self.check_repeat("unpushed")

    def test_a_branch_whose_worktree_is_gone_gets_one_again(self):
        self.check_repeat("no-worktree")

    def test_a_branch_left_only_on_origin_gets_a_worktree(self):
        self.check_repeat("origin-only")

    def test_a_limit_before_any_branch_starts_over_in_the_clone(self):
        _, outcomes = self.run_driver("before-branch")
        repeat = self.starts()[1]
        self.assertEqual(repeat["verdict"], "OK", repeat["out"])
        self.assert_in(repeat, self.clone)
        self.assertEqual(outcomes[1], ("S1", "done"))

    def test_uncommitted_work_still_stops_and_is_left_as_it_is(self):
        self.run_driver("uncommitted")
        repeat = self.starts()[1]
        self.assertIn("has uncommitted changes", repeat["verdict"])
        self.assertIn("work.txt", repeat["out"])
        self.assertEqual((self.tree / "work.txt").read_text(encoding="utf-8"), "more\n")


class ACrashedAttempt(RepeatCase):
    """Work this run did not see made is resumed only when a person names the stage."""

    def test_it_still_stops_the_stage(self):
        self.stage_branch("1", worktree=True)
        self.run_driver()
        (only,) = self.starts()
        self.assertTrue(only["verdict"].startswith("STOP: drift: this session's stage S1"), only["out"])
        self.assert_in(only, self.clone)

    def test_a_limit_before_its_preflight_does_not_hide_it(self):
        self.stage_branch("1", worktree=True)
        self.run_driver("before-preflight")
        repeat = self.starts()[1]
        self.assertTrue(repeat["verdict"].startswith("STOP: drift: this session's stage S1"), repeat["out"])
        self.assert_in(repeat, self.clone)

    def test_naming_it_with_resume_resumes_it(self):
        self.stage_branch("1", worktree=True)
        _, outcomes = self.run_driver(resume="S1")
        self.assert_resumed(self.starts()[0])
        self.assertEqual(outcomes[0], ("S1", "done"))

    def test_resume_makes_the_worktree_when_only_the_branch_is_left(self):
        self.stage_branch("1")
        self.run_driver(resume="S1")
        self.assert_resumed(self.starts()[0])


class ToTheEnd(RepeatCase):
    flags = "`merge: auto` · `run: to-end` · `plan-dir: delete`"

    def test_the_repeat_is_given_the_clone_as_well(self):
        self.run_driver("pushed")
        first, repeat = self.starts()
        self.assert_in(first, self.clone)
        self.assertEqual([Path(d).resolve() for d in first["dirs"]], [self.tree.resolve()])
        self.assert_resumed(repeat)
        self.assertEqual([Path(d).resolve() for d in repeat["dirs"]], [self.clone.resolve()])


if __name__ == "__main__":
    unittest.main()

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
    from datetime import datetime, timezone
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
    def hit_limit():
        say(type="rate_limit_event", rate_limit_info={
            "status": "rejected", "rateLimitType": "five_hour", "isUsingOverage": False,
            "resetsAt": int(os.environ["TEST_RESET"])})
        say(type="result", subtype="success", is_error=True, result="You've hit your session limit",
            session_id="fake")
        sys.exit(1)
    if "--resume" in args:  # the cut-off session itself, continued
        clone, stage = Path(os.environ["TEST_CLONE"]), "S1"
        tree, how = clone.parent / "repo-s1", os.environ.get("TEST_CONTINUE", "")
        with open(os.environ["TEST_LOG"], "a") as fh:
            fh.write(json.dumps({"stage": stage, "cwd": os.getcwd(), "prompt": prompt, "verdict": "", "out": "",
                                 "continued": args[args.index("--resume") + 1],
                                 "dirs": [args[i + 1] for i, a in enumerate(args) if a == "--add-dir"]}) + "\\n")
        if how == "limit":
            hit_limit()
        if how == "crash":
            sys.exit(1)
        git(tree, "commit", "-am", "the rest of the stage")
        row(clone, "done")
        git(clone, "commit", "-am", "S1 done")
        git(clone, "push")
        say(type="result", subtype="success", is_error=False, result="finished", session_id="fake")
        sys.exit(0)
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
        if "TEST_NO_TRANSCRIPT" not in os.environ:  # as Claude Code keeps it, the limit message included
            kept = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "p" / "fake.jsonl"
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps({
                "type": "assistant", "error": "rate_limit", "timestamp": datetime.now(timezone.utc).isoformat(),
                "apiErrorParams": {"rate_limit_info": {"resetsAt": int(os.environ["TEST_RESET"]),
                                                       "rateLimitType": "five_hour"}}}) + "\\n")
        hit_limit()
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

    def run_driver(self, limit="", resume=None, during=None, **more):
        """`during` runs once, while the driver waits for the reset."""
        clock = loop.FakeClock()
        if during:
            sleep, todo = clock.sleep, [during]
            clock.sleep = lambda seconds: (todo and todo.pop()(), sleep(seconds))
        log = self.root / "sessions.jsonl"
        env = {"PATH": self.env["PATH"], "FAKE_GH_PRS": str(self.prs_file), "TEST_LOG": str(log),
               "TEST_CLONE": str(self.clone), "TEST_PREFLIGHT": str(pre.SCRIPT), "TEST_LIMIT": limit,
               "TEST_RESET": str(int(clock.now + 3600)), "CLAUDE_STAGE_MAX_PARALLEL": "1", **more}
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


class WithUncommittedWork(RepeatCase):
    """A cut-off session that left uncommitted work is continued itself, once."""

    def work(self):
        return (self.tree / "work.txt").read_text(encoding="utf-8")

    def assert_left_alone(self, line):
        """No second session, the work still there, and a stop that says where it is."""
        self.assertEqual(len(self.starts()), 1)
        self.assertEqual(self.work(), "more\n")
        self.assertIn("repo-s1", line)
        self.assertIn("uncommitted", line)

    def test_the_same_session_is_continued_where_it_was_started(self):
        line, outcomes = self.run_driver("uncommitted")
        first, repeat = self.starts()
        self.assertEqual(repeat["continued"], "fake")
        self.assertNotIn("stage-run", repeat["prompt"])
        self.assert_in(repeat, self.clone)
        self.assertEqual(repeat["dirs"], first["dirs"])
        self.assertEqual(outcomes[:2], [("S1", "stage-limited"), ("S1", "done")], line)
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual(self.work(), "more\n")

    def test_a_crash_after_continuing_stops_and_is_not_read_as_the_old_limit(self):
        line, outcomes = self.run_driver("uncommitted", TEST_CONTINUE="crash")
        self.assertEqual(outcomes, [("S1", "stage-limited"), ("S1", "stage-dead")], line)
        self.assertEqual(len(self.starts()), 2)
        self.assertEqual(self.work(), "more\n")
        self.assertIn("repo-s1", line)
        self.assertIn("session fake", line)

    def test_a_second_limit_stops(self):
        line, outcomes = self.run_driver("uncommitted", TEST_CONTINUE="limit")
        self.assertEqual(outcomes, [("S1", "stage-limited"), ("S1", "stage-limited")], line)
        self.assertEqual(len(self.starts()), 2)
        self.assertIn("uncommitted", line)

    def test_a_block_recorded_during_the_wait_stops_it(self):
        def block():
            (self.clone / ".plan" / "BLOCKED.md").write_text("# Blocked\n\n### S1 Parser\n\nStop here.\n",
                                                             encoding="utf-8")
            pre.git(self.clone, "add", ".plan")
            pre.git(self.clone, "commit", "-m", "block")
            pre.git(self.clone, "push")
        line, _ = self.run_driver("uncommitted", during=block)
        self.assertTrue(line.startswith("STATUS: stage-blocked"), line)
        self.assert_left_alone(line)

    def test_a_worktree_edited_during_the_wait_stops_it(self):
        def edit():  # the same file stays modified, so only its content tells
            (self.tree / "work.txt").write_text("mine\n", encoding="utf-8")
        line, _ = self.run_driver("uncommitted", during=edit)
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("changed during the wait", line)
        self.assertEqual((len(self.starts()), self.work()), (1, "mine\n"))

    def test_a_clone_edited_during_the_wait_stops_it(self):
        def edit():
            (self.clone / "README.md").write_text("mine\n", encoding="utf-8")
        line, _ = self.run_driver("uncommitted", during=edit)
        self.assertIn("main clone", line)
        self.assert_left_alone(line)

    def test_without_a_transcript_preflight_still_stops(self):
        self.run_driver("uncommitted", TEST_NO_TRANSCRIPT="1")
        repeat = self.starts()[1]
        self.assertNotIn("continued", repeat)
        self.assertIn("has uncommitted changes", repeat["verdict"])
        self.assertEqual(self.work(), "more\n")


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

    def test_a_limit_before_its_preflight_does_not_continue_over_its_uncommitted_work(self):
        self.stage_branch("1", worktree=True)
        (self.tree / "left.txt").write_text("from the crash\n", encoding="utf-8")
        self.run_driver("before-preflight")
        repeat = self.starts()[1]
        self.assertNotIn("continued", repeat)
        self.assertTrue(repeat["verdict"].startswith("STOP"), repeat["out"])
        self.assertEqual((self.tree / "left.txt").read_text(encoding="utf-8"), "from the crash\n")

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

    def test_a_continued_session_keeps_the_folders_it_had(self):
        self.run_driver("uncommitted")
        repeat = self.starts()[1]
        self.assertEqual(repeat["continued"], "fake")
        self.assert_in(repeat, self.clone)
        self.assertEqual([Path(d).resolve() for d in repeat["dirs"]], [self.tree.resolve()])


if __name__ == "__main__":
    unittest.main()

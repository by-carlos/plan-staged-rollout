"""A home stage's worktree is given to its session with `--add-dir` (#524).

Under `run: to-end` a session runs in `dontAsk` and may work only in the folders
it was given, so without this every command aimed at `../<repo>-s<N>` was
refused. Claude Code ignores `--add-dir` for a folder that is not there at
launch, so the driver makes it first, empty, for `git worktree add` to fill.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_home_worktree*.py' -v
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_plan_run_local import LoopBase, prl  # noqa: E402
from test_run_continue import FIXTURE_LEDGER, TO_END_PLAN, WATCH_PLAN  # noqa: E402

IDENTITY = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")


class HomeWorktrees(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name).resolve()
        self.repo = self.top / "hive"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "plan-demo")
        self.git(*IDENTITY, "commit", "-q", "--allow-empty", "-m", "plan")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def found(self, sid):
        dirs, made = prl.home_worktrees(self.repo, "plan-demo", sid)
        return [Path(d).resolve() for d in dirs], made

    def test_a_fresh_stage_gets_an_empty_folder_that_git_can_fill(self):
        folder = self.top / "hive-s1"
        self.assertEqual(self.found("S1"), ([folder], folder))
        self.assertEqual(list(folder.iterdir()), [])
        self.git("worktree", "add", "-q", str(folder), "-b", "plan-demo-s1")
        prl.drop_if_empty(folder)
        self.assertTrue((folder / ".git").is_file())

    def test_the_folder_is_named_as_the_stage_branch_is(self):
        self.assertEqual(self.found("SF")[1], self.top / "hive-sf")
        self.assertEqual(self.found("S12b")[1], self.top / "hive-s12b")

    def test_an_unused_folder_is_removed_and_a_leftover_one_reused(self):
        folder = self.top / "hive-s1"
        folder.mkdir()
        self.assertEqual(self.found("S1"), ([folder], folder))
        prl.drop_if_empty(folder)
        self.assertFalse(folder.exists())
        prl.drop_if_empty(folder)  # already gone
        prl.drop_if_empty(None)

    def test_someone_elses_folder_is_neither_given_nor_touched(self):
        folder = self.top / "hive-s1"
        folder.mkdir()
        (folder / "notes.txt").write_text("mine", encoding="utf-8")
        self.assertEqual(self.found("S1"), ([], None))
        self.assertEqual((folder / "notes.txt").read_text(encoding="utf-8"), "mine")
        (self.top / "hive-s2").write_text("a file", encoding="utf-8")
        self.assertEqual(self.found("S2"), ([], None))

    def test_a_resumed_stage_gets_the_worktree_it_has_wherever_it_is(self):
        elsewhere = self.top / "kept"
        redo = self.top / "hive-s1-redo-1"
        self.git("worktree", "add", "-q", str(elsewhere), "-b", "plan-demo-s1")
        self.git("worktree", "add", "-q", str(redo), "-b", "plan-demo-s1-redo-1")
        self.git("worktree", "add", "-q", str(self.top / "other"), "-b", "plan-demo-s12")
        dirs, made = self.found("S1")
        self.assertEqual(sorted(dirs), [redo, elsewhere])
        self.assertIsNone(made)
        self.assertFalse((self.top / "hive-s1").exists())

    def test_a_registered_worktree_whose_folder_is_gone_is_left_to_preflight(self):
        gone = self.top / "hive-s1"
        self.git("worktree", "add", "-q", str(gone), "-b", "plan-demo-s1")
        (gone / ".git").unlink()
        gone.rmdir()
        self.assertEqual(self.found("S1"), ([], None))
        self.assertFalse(gone.exists())

    def test_a_repeat_starts_in_the_newest_attempts_worktree(self):
        redo = self.top / "hive-s1-redo-1"
        self.git("worktree", "add", "-q", str(self.top / "hive-s1"), "-b", "plan-demo-s1")
        self.git("worktree", "add", "-q", str(redo), "-b", "plan-demo-s1-redo-1")
        self.assertEqual(prl.resume_tree(self.repo, "plan-demo", "S1", set()).resolve(), redo)

    def test_a_repeat_starts_in_the_clone_when_the_worktree_cannot_be_made(self):
        self.git("branch", "plan-demo-s1")
        folder = self.top / "hive-s1"
        folder.mkdir()
        (folder / "notes.txt").write_text("mine", encoding="utf-8")
        self.assertIsNone(prl.resume_tree(self.repo, "plan-demo", "S1", {"plan-demo-s1"}))
        self.assertEqual([p.name for p in folder.iterdir()], ["notes.txt"])


class Launched(LoopBase):
    """What the driver really starts a session with."""

    def launches(self):
        seen = {}
        real = prl.spawn_stage

        def spawn(cmd, cwd, env=None):
            stage = cmd[cmd.index("-p") + 1].split()[1]
            dirs = [Path(cmd[i + 1]) for i, a in enumerate(cmd) if a == "--add-dir"]
            seen[stage] = [(d, d.is_dir()) for d in dirs]  # as they stand at launch
            return real(cmd, cwd, env)

        with mock.patch.object(prl, "spawn_stage", spawn):
            line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        return seen


class ToEndLaunch(Launched):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def test_each_home_stage_is_given_its_worktree_folder(self):
        seen = self.launches()
        repo = self.repo.resolve()
        for stage in ("0", "1"):
            folder = repo.parent / f"{repo.name}-s{stage}"
            self.assertEqual([(d.resolve(), there) for d, there in seen[stage]], [(folder, True)])
            self.assertFalse(folder.exists(), "the fake session made no worktree, so it is removed")


class WithoutTheFlagLaunch(Launched):
    plan = WATCH_PLAN
    ledger = FIXTURE_LEDGER

    def test_a_stage_is_launched_as_before(self):
        seen = self.launches()
        self.assertEqual(sorted(seen), ["0", "1", "2", "3", "4"])
        self.assertEqual([d for dirs in seen.values() for d in dirs], [])


del LoopBase  # imported as a base class only: not to be collected a second time

if __name__ == "__main__":
    unittest.main()

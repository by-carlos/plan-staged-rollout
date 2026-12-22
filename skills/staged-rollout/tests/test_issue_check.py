"""Scripted check for the driver's issue snapshot check (D-12, #474).

A plan built from a batch of issues keeps each issue's AI prompt with its
hash. As a run starts or resumes, the local driver compares every unfinished
stage's snapshot with its issue: a changed one is set aside before anything
launches, and an issue that cannot be read stops the run. Runs the driver end
to end against the fake launcher of `test_plan_run_local.py`; the ticket
adapter is stubbed.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_issue_check*.py' -v
"""

import importlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import LoopBase, prl
from test_run_continue import FIXTURE_LEDGER, TO_END_PLAN, WATCH_PLAN

ib = importlib.import_module("issue_batch")  # on the path once the driver is loaded

REPO = "example-org/example-repo"
PARKED = "# Parked\n\n## Entries\n\n## Proposed issue set\n"
PROMPTS = {n: f"Do the work of issue {n}." for n in range(10, 15)}  # S0 is issue 10, S1 is 11, ...


def stage_file(sid, number):
    ticket = {"key": str(number), "title": f"Issue {number}", "updated_at": "2026-12-01T00:00:00Z"}
    return ib.stage_text(sid, ticket, REPO, PROMPTS[number], [], "2026-12-02T00:00:00Z")


class BatchPlan(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def setUp(self):
        super().setUp()
        self.live = dict(PROMPTS)     # the issues as they read now
        self.read = []                # the issue numbers read, in order
        self.unreadable = None
        plan_dir = self.repo / ".plan"
        for sid, name in prl.index_files(self.plan).items():
            (plan_dir / name).write_text(stage_file(int(sid[1:]), 10 + int(sid[1:])), encoding="utf-8")
        (plan_dir / "PARKED.md").write_text(PARKED, encoding="utf-8")
        self.commit("the batch's stage files")
        patch = mock.patch.object(ib, "adapter_fetch", self.fetch)
        patch.start()
        self.addCleanup(patch.stop)

    def commit(self, message):
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", message)

    def fetch(self, repo, number):
        self.assertEqual(repo, REPO)
        self.read.append(number)
        if number == self.unreadable:
            raise ib.BatchError(f"cannot read {repo}#{number}: HTTP 401")
        return {"ai_prompt": self.live[number]}

    def with_origin(self):
        """Give the clone a bare remote holding the plan branch."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        origin = Path(tmp.name) / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.invalid")
        self.git("remote", "add", "origin", str(origin))
        self.git("push", "-q", "-u", "origin", "plan-demo")
        return origin


class ToEnd(BatchPlan):
    def test_a_changed_issue_parks_its_stage_before_anything_launches(self):
        self.live[10] += "\nAlso drop the table."
        with mock.patch.object(prl, "spawn_stage", wraps=prl.spawn_stage) as spawned:
            line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        self.assertEqual(dict(self.outcomes(state)), {"S2": "done", "S4": "done"})  # S0 and what waits on it did not run
        self.assertEqual(len(spawned.call_args_list), 2)
        self.assertEqual([(b["stage"], b["status"]) for b in state["blockers"]], [("S0", "parked")])
        self.assertEqual([(b["id"], b["outcome"]) for b in state["final"]["blocked"]], [("S0", "parked")])
        events = self.events()
        aside = next(i for i, e in enumerate(events) if e.startswith("S0 set aside (parked)"))
        first_start = next(i for i, e in enumerate(events) if " started (" in e)
        self.assertLess(aside, first_start)

    def test_the_run_review_names_the_changed_issue_as_a_blocker(self):
        self.live[10] += "\nAlso drop the table."
        self.drive()
        text = (prl.state_dir(self.repo, "plan-demo") / "RUN-REVIEW.md").read_text(encoding="utf-8")
        blockers = text.split("## What was built")[0]
        self.assertIn(f"the AI prompt of {REPO}#10 changed after its snapshot", blockers)
        self.assertIn(f"Where to look: https://github.com/{REPO}/issues/10", blockers)

    def test_an_unchanged_batch_runs_to_the_end(self):
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual(self.read, [10, 11, 12, 13, 14])
        self.assertNotIn("blockers", state)
        self.assertIn("issue snapshots checked: 5 stages, 0 changed", self.events())

    def test_an_unreadable_issue_stops_the_run_with_nothing_started(self):
        self.unreadable = 12
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: issue-check"), line)
        self.assertIn("HTTP 401", line)
        self.assertIn("no stage was started", line)
        self.assertEqual(state["stages"], [])

    def test_resume_checks_again_and_holds_a_stage_named_by_it(self):
        self.live[12] += "\nChanged since."
        line, state = self.drive(resume=["S2"])
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        self.assertEqual(dict(self.outcomes(state)), {"S0": "done", "S1": "done", "S3": "done"})
        self.assertEqual([b["id"] for b in state["final"]["blocked"]], ["S2"])

    def test_a_finished_stage_is_not_checked(self):
        ledger = self.repo / ".plan" / "LEDGER.md"
        ledger.write_text(FIXTURE_LEDGER.replace("| S0 Blocker | todo", "| S0 Blocker | done"), encoding="utf-8")
        self.live[10] += "\nEdited after it was worked."
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertNotIn(10, self.read)

    def test_the_parked_entry_reaches_the_plan_branch_once(self):
        origin = self.with_origin()
        self.live[10] += "\nAlso drop the table."
        driver = prl.Driver(self.repo, {}, launcher_argv=["unused"], grace_seconds=0)
        driver.to_end, driver.state = True, {"stages": []}
        source = prl.PlanSource(self.repo, "plan-demo")
        show = ["git", "-C", str(origin), "show", "plan-demo:.plan/PARKED.md"]
        for _ in range(2):  # a run, then a resume with the issue still changed
            driver.ended.clear()
            self.assertIsNone(driver.check_snapshots(source))
            text = subprocess.run(show, check=True, capture_output=True, text=True, encoding="utf-8").stdout
            entries, proposed = text.split("## Proposed issue set")
            self.assertEqual(entries.count(f"### S0: issue {REPO}#10 changed after its snapshot"), 1)
            self.assertEqual(proposed.strip(), "")
        self.assertEqual((self.repo / ".plan" / "PARKED.md").read_text(encoding="utf-8"), PARKED)  # clone untouched


class WithoutTheFlag(BatchPlan):
    plan = WATCH_PLAN

    def test_a_changed_issue_stops_the_run_before_any_stage(self):
        self.live[13] += "\nChanged since."
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: issue-check"), line)
        self.assertIn(f"S3's issue {REPO}#13 changed", line)
        self.assertEqual(state["stages"], [])


class OtherPlans(LoopBase):
    def test_a_plan_with_no_snapshot_reads_no_issue(self):
        with mock.patch.object(ib, "adapter_fetch", side_effect=AssertionError("read an issue")):
            line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)


class CheckCommand(BatchPlan):
    def test_park_run_twice_adds_one_entry(self):
        self.live[11] += "\nChanged since."
        plan_dir = self.repo / ".plan"
        for _ in range(2):
            with mock.patch("builtins.print"):
                self.assertEqual(ib.main(["check", "--plan-dir", str(plan_dir), "--park"]), 1)
        text = (plan_dir / "PARKED.md").read_text(encoding="utf-8")
        self.assertEqual(text.count(f"### S1: issue {REPO}#11 changed after its snapshot"), 1)

    def test_a_missing_parked_file_is_named(self):
        self.live[11] += "\nChanged since."
        (self.repo / ".plan" / "PARKED.md").unlink()
        with mock.patch("builtins.print"):
            self.assertEqual(ib.main(["check", "--plan-dir", str(self.repo / ".plan"), "--park"]), 2)


if __name__ == "__main__":
    unittest.main()

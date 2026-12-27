"""Scripted check for running to the end past a blocked stage (D-6).

Under `run: to-end`, the local driver sets a stage that ends short of `done`
aside, leaves every stage depending on it unstarted, and carries on with the
rest; without the flag it stops at the blocker as it always has. `--resume`
sets aside what an earlier driver left in flight. Runs the driver end to end
against the fake launcher of `test_plan_run_local.py`, over the fixture plan
`fixtures/run-to-end-blocked-plan/`.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_run_continue*.py' -v
"""

import contextlib
import io
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import LoopBase, prl

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "run-to-end-blocked-plan"
TO_END_PLAN = (FIXTURE / "PLAN.md").read_text(encoding="utf-8")
WATCH_PLAN = TO_END_PLAN.replace("`run: to-end` · ", "")
FIXTURE_LEDGER = (FIXTURE / "LEDGER.md").read_text(encoding="utf-8")
# S0 blocks at once; S2 takes a second, so S0's block is read while S2 is in flight.
BLOCK_S0 = {"FAKE_MODES": json.dumps({"S0": "block"}), "FAKE_SLEEP": json.dumps({"S2": 1})}


class Helpers(unittest.TestCase):
    def setUp(self):
        self.stages = prl.parse_index(TO_END_PLAN)

    def test_dependents_reach_through_other_stages(self):
        self.assertEqual(prl.dependents(self.stages, {"S0"}), {"S1", "S3"})
        self.assertEqual(prl.dependents(self.stages, {"S2"}), {"S4"})
        self.assertEqual(prl.dependents(self.stages, {"S3", "S4"}), set())

    def test_final_state_lists_done_blocked_and_not_run(self):
        ledger = prl.parse_ledger(FIXTURE_LEDGER.replace("| S2 Independent | todo", "| S2 Independent | done")
                                  .replace("| S4 After independent | todo", "| S4 After independent | done"))
        blockers = [{"status": "stage-blocked", "message": "S0 is blocked: x", "stage": "S0"}]
        final = prl.final_state(self.stages, ledger, {"S0": "x"}, blockers)
        self.assertEqual(final["done"], ["S2", "S4"])
        self.assertEqual([(b["id"], b["outcome"]) for b in final["blocked"]], [("S0", "stage-blocked")])
        self.assertEqual([(e["id"], e["waits_on"]) for e in final["not_run"]], [("S1", ["S0"]), ("S3", ["S1"])])
        self.assertTrue(final["plan_open"])
        self.assertEqual(prl.final_text(final), "done: S2, S4; blocked: S0 (stage-blocked); "
                                                "not run: S1 (waits on S0), S3 (waits on S1); the plan stays open")

    def test_a_block_recorded_before_the_run_counts_as_blocked(self):
        final = prl.final_state(self.stages, prl.parse_ledger(FIXTURE_LEDGER), {"S2": "Waiting on a key."}, [])
        self.assertEqual(final["blocked"], [{"id": "S2", "outcome": "blocked", "message": "Waiting on a key."}])


class RunToEnd(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def test_the_independent_stages_run_and_the_dependents_do_not(self):
        line, state = self.drive(BLOCK_S0)
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        ran = dict(self.outcomes(state))
        self.assertEqual(ran, {"S0": "stage-blocked", "S2": "done", "S4": "done"})
        self.assertNotIn("S1", ran)
        self.assertNotIn("S3", ran)
        final = state["final"]
        self.assertEqual(final["done"], ["S2", "S4"])
        self.assertEqual([b["id"] for b in final["blocked"]], ["S0"])
        self.assertEqual([e["id"] for e in final["not_run"]], ["S1", "S3"])
        self.assertTrue(final["plan_open"])
        self.assertIn("not run: S1 (waits on S0), S3 (waits on S1); the plan stays open", line)
        self.assertIn("staging host is unreachable", state["blockers"][0]["message"])
        self.assertEqual(self.ledger_now()["S1"]["status"], "todo")

    def test_the_start_notice_says_to_keep_the_machine_awake(self):
        self.drive(BLOCK_S0)
        self.assertIn(prl.AWAKE_NOTICE, self.events())
        self.assertTrue(any(e.startswith("S0 set aside (stage-blocked)") for e in self.events()))

    def test_no_blocker_ends_as_before(self):
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual(state["final"]["blocked"], [])
        self.assertEqual(state["final"]["done"], ["S0", "S1", "S2", "S3", "S4"])

    def test_a_bad_run_value_stops_before_any_stage(self):
        (self.repo / ".plan" / "PLAN.md").write_text(TO_END_PLAN.replace("run: to-end", "run: sometimes"),
                                                    encoding="utf-8")
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: bad-plan-flag"), line)
        self.assertIn("run: sometimes", line)
        self.assertEqual(state["stages"], [])


class WithoutTheFlag(LoopBase):
    plan = WATCH_PLAN
    ledger = FIXTURE_LEDGER

    def test_the_run_stops_at_the_blocker(self):
        line, state = self.drive(BLOCK_S0)
        self.assertTrue(line.startswith("STATUS: stage-blocked"), line)
        ran = dict(self.outcomes(state))
        # S2 was in flight beside S0 and ran to its end; nothing started after the block.
        self.assertEqual(ran, {"S0": "stage-blocked", "S2": "done"})
        self.assertNotIn("final", state)
        self.assertNotIn("blockers", state)
        self.assertNotIn(prl.AWAKE_NOTICE, self.events())


class ResumeInFlight(LoopBase):
    """An earlier driver died while S2 was in flight: its stage branch holds a commit."""
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def setUp(self):
        super().setUp()
        sha = subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                              "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "wip"],
                             check=True, capture_output=True, text=True).stdout.strip()
        self.git("branch", "plan-demo-s2", sha)
        self.sha = sha

    def test_resume_sets_the_in_flight_stage_aside(self):
        line, state = self.drive(resume=[""])
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        ran = dict(self.outcomes(state))
        self.assertEqual(ran, {"S0": "done", "S1": "done", "S3": "done"})
        self.assertEqual([(b["id"], b["outcome"]) for b in state["final"]["blocked"]], [("S2", "in-flight")])
        self.assertIn("plan-demo-s2", state["final"]["blocked"][0]["message"])
        self.assertEqual([e["id"] for e in state["final"]["not_run"]], ["S4"])

    def test_a_stage_that_already_landed_is_not_set_aside(self):
        def gh(_driver, *args):
            prs = [{"headRefOid": self.sha}] if "merged" in args and "plan-demo-s2" in args else []
            return subprocess.CompletedProcess(args, 0, json.dumps(prs), "")

        with mock.patch.object(prl.Driver, "gh", gh):
            line, state = self.drive(resume=[""])
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual(state["final"]["blocked"], [])
        self.assertNotIn("S2", dict(self.outcomes(state)))  # not run a second time
        self.assertIn("S4", dict(self.outcomes(state)))  # what waited on it runs

    def test_a_stage_named_by_resume_runs_as_asked(self):
        # its session starts in a worktree of the branch, made beside the clone
        self.addCleanup(shutil.rmtree, f"{self.repo}-s2", ignore_errors=True)
        line, state = self.drive(resume=["S2"])
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual(dict(self.outcomes(state))["S2"], "done")

    def test_a_run_without_resume_does_not_class_it(self):
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)

    def test_a_branch_at_the_plan_tip_is_not_in_flight(self):
        self.git("branch", "-f", "plan-demo-s2", "plan-demo")
        line, _ = self.drive(resume=[""])
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)


class NextReportsTheFlag(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def next_out(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(prl.main(["next", "--repo", str(self.repo)]), 0)
        return json.loads(out.getvalue())

    def test_next_carries_the_notice(self):
        out = self.next_out()
        self.assertTrue(out["run_to_end"])
        self.assertEqual(out["notice"], prl.AWAKE_NOTICE)

    def test_next_without_the_flag_has_none(self):
        (self.repo / ".plan" / "PLAN.md").write_text(WATCH_PLAN, encoding="utf-8")
        out = self.next_out()
        self.assertFalse(out["run_to_end"])
        self.assertIsNone(out["notice"])


if __name__ == "__main__":
    unittest.main()

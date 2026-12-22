"""Scripted check for stopping a local run on request (#482).

`plan_run_local.py stop` asks the running driver to stop: the stages in
flight run to their end, nothing new starts -- closeout included -- and the
run ends on its own status. Runs the driver end to end against the fake
launcher of `test_plan_run_local.py`, asking through the real subcommand.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_run_stop*.py' -v
"""

import contextlib
import io
import json
import unittest
from unittest import mock

from test_plan_run_local import WIDE_PLAN, FakeClock, LoopBase, prl, wide_ledger
from test_run_continue import FIXTURE_LEDGER, TO_END_PLAN


class StopBase(LoopBase):
    def ask(self):
        """`plan_run_local.py stop`: its exit code and what it printed."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = prl.main(["stop", "--repo", str(self.repo)])
        return code, out.getvalue()

    def status(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            prl.main(["status", "--repo", str(self.repo)])
        return out.getvalue()

    def request_file(self):
        return prl.state_dir(self.repo, "plan-demo") / prl.STOP_FILE

    def drive_asking_after(self, sid, *args, **kwargs):
        """`drive`, with `stop` asked for as soon as `sid`'s session has started."""
        start, self.asked = prl.Driver.start, []

        def then_ask(driver, stage, *rest):
            start(driver, stage, *rest)
            if stage["id"] == sid:
                self.asked.append((*self.ask(), self.status()))
        with mock.patch.object(prl.Driver, "start", then_ask):
            return self.drive(*args, **kwargs)


class StopOnRequest(StopBase):
    def test_the_stage_in_flight_ends_and_nothing_new_starts(self):
        line, state = self.drive_asking_after("S0")
        self.assertTrue(line.startswith("STATUS: stop-requested · ran S0; asked to stop"), line)
        self.assertEqual(self.outcomes(state), [("S0", "done")])
        self.assertEqual(self.ledger_now()["S1"]["status"], "todo")
        self.assertEqual((state["state"], state["status"]), ("exited", "stop-requested"))
        code, said, status = self.asked[0]
        self.assertEqual(code, 0)
        self.assertIn("S0 runs to the end first", said)
        self.assertIn("stop requested", status)

    def test_a_request_left_from_an_earlier_run_does_not_stop_the_next(self):
        self.drive_asking_after("S0")
        self.assertTrue(self.request_file().exists())
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(self.outcomes(state), [("S1", "done")])

    def test_a_request_made_while_the_plan_is_read_stops_the_next_start(self):
        refresh = prl.PlanSource.refresh

        def then_ask(source):
            refresh(source)
            self.ask()
        with mock.patch.object(prl.PlanSource, "refresh", then_ask):
            line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: stop-requested"), line)
        self.assertEqual(state["stages"], [])

    def test_a_wait_for_a_usage_reset_is_cut_short(self):
        clock = FakeClock()
        reset, sleep = clock.now + 3600, clock.sleep

        def sleep_then_ask(seconds):
            sleep(seconds)
            self.ask()
        clock.sleep = sleep_then_ask
        line, state = self.drive({"FAKE_MODE": "limit", "FAKE_STAGE": "S0", "FAKE_RESET": str(int(reset))},
                                 clock=clock)
        self.assertTrue(line.startswith("STATUS: stop-requested"), line)
        self.assertLess(clock.now, reset)
        self.assertIn("also stage-limited: S0 hit the usage limit", line)
        self.assertIn("--resume S0", line)
        self.assertEqual(self.outcomes(state), [("S0", "stage-limited")])

    def test_a_stage_that_blocks_after_the_request_is_named_too(self):
        line, _ = self.drive_asking_after("S0", {"FAKE_MODE": "block", "FAKE_STAGE": "S0"})
        self.assertIn("asked to stop", line)
        self.assertIn("staging host is unreachable", line)

    def test_with_no_driver_running_nothing_is_recorded(self):
        code, said = self.ask()
        self.assertEqual(code, 1)
        self.assertIn("No driver is running", said)
        self.assertFalse(self.request_file().exists())
        self.drive()  # its status file now reads `exited`
        self.assertEqual(self.ask()[0], 1)

    def test_a_dead_driver_is_not_asked(self):
        path = prl.state_dir(self.repo, "plan-demo") / "status.json"
        prl.write_json(path, {"state": "running", "updated": "2026-01-01T00:00:00Z"})
        self.assertEqual(self.ask()[0], 1)
        self.assertFalse(self.request_file().exists())


class StopSideBySide(StopBase):
    plan = WIDE_PLAN
    ledger = wide_ledger()

    def test_every_stage_in_flight_runs_to_its_end(self):
        line, state = self.drive_asking_after("S2", {"FAKE_AWAIT": json.dumps({"S1": "S2"}),
                                                     "FAKE_SLEEP": json.dumps({"S2": 1})})
        self.assertTrue(line.startswith("STATUS: stop-requested"), line)
        self.assertEqual(sorted(self.outcomes(state)), [("S1", "done"), ("S2", "done")])


class StopToEnd(StopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def test_the_run_stops_with_no_merge_asks(self):
        line, state = self.drive_asking_after("S2")
        self.assertTrue(line.startswith("STATUS: stop-requested"), line)
        self.assertEqual(sorted(self.outcomes(state)), [("S0", "done"), ("S2", "done")])
        self.assertEqual(state["final"]["asks"], [])

    def test_a_finished_plan_does_not_go_on_to_closeout(self):
        rows = [f"| {n} | todo" for n in ("S0 Blocker", "S1 Dependent", "S2 Independent", "S3 After dependent")]
        text = FIXTURE_LEDGER
        for row in rows:
            self.assertIn(row, text)
            text = text.replace(row, row.replace("todo", "done"))
        (self.repo / ".plan" / "LEDGER.md").write_text(text, encoding="utf-8")
        with mock.patch.object(prl.Driver, "closeout") as closeout:
            line, state = self.drive_asking_after("S4")
        self.assertTrue(line.startswith("STATUS: stop-requested"), line)
        closeout.assert_not_called()
        self.assertEqual(state["final"]["not_run"], [])
        self.assertEqual(state["final"]["asks"], [])


if __name__ == "__main__":
    unittest.main()

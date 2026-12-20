"""Scripted check for `plan_run_local.py watch` (the orchestrator's wait while
a person runs a gated stage from a card).

`watch` polls the pushed plan, with no model involved, and prints one
`WATCH:` line when a stage that was open (`todo` or `doing`) when it started
is closed or blocked. A row moving from `todo` to `doing` is not a change:
that is the person clicking the card.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_plan_watch*.py' -v
"""

import contextlib
import io
import unittest

from test_plan_run_local import LEDGER, LoopBase, prl

# S0 and S1 are done; S2 (gate human) is the stage a person runs; SF waits on it.
OPEN_LEDGER = LEDGER.format(S0="done", S1="done", S2="todo", SF="todo")


class Watch(LoopBase):
    ledger = OPEN_LEDGER

    def source(self):
        return prl.PlanSource(self.repo, "plan-demo")

    def write_ledger(self, **rows):
        statuses = {"S0": "done", "S1": "done", "S2": "todo", "SF": "todo", **rows}
        (self.repo / ".plan" / "LEDGER.md").write_text(LEDGER.format(**statuses), encoding="utf-8")

    def watch(self, steps, timeout=3600):
        """Run `watch_plan`; `steps` are the edits made at each sleep, in order."""
        pending = list(steps)
        slept = []

        def sleep(seconds):
            slept.append(seconds)
            clock[0] += seconds
            if pending:
                pending.pop(0)()

        clock = [0.0]
        result = prl.watch_plan(self.source(), 60, timeout, clock=lambda: clock[0], sleep=sleep)
        return result, slept

    def test_a_gated_stage_that_turns_done_ends_the_wait(self):
        (reason, message), slept = self.watch([lambda: self.write_ledger(S2="done")])
        self.assertEqual(reason, "done")
        self.assertIn("S2", message)
        self.assertEqual(slept, [60])

    def test_a_row_moving_to_doing_is_not_a_change(self):
        (reason, message), slept = self.watch([lambda: self.write_ledger(S2="doing"),
                                               lambda: self.write_ledger(S2="doing"),
                                               lambda: self.write_ledger(S2="done")])
        self.assertEqual(reason, "done")
        self.assertEqual(slept, [60, 60, 60])

    def test_a_blocked_section_ends_the_wait(self):
        block = lambda: (self.repo / ".plan" / "BLOCKED.md").write_text(
            "### S2\nNeeds a credential.\n", encoding="utf-8")
        (reason, message), _ = self.watch([block])
        self.assertEqual(reason, "blocked")
        self.assertIn("S2", message)

    def test_a_stage_skipped_by_hand_ends_the_wait(self):
        (reason, _), _ = self.watch([lambda: self.write_ledger(S2="skipped")])
        self.assertEqual(reason, "done")

    def test_the_wait_ends_at_the_time_limit(self):
        (reason, message), slept = self.watch([], timeout=150)
        self.assertEqual(reason, "timeout")
        self.assertEqual(slept, [60, 60, 30])

    def test_a_finished_plan_has_nothing_to_wait_for(self):
        self.write_ledger(S2="done", SF="done")
        (reason, _), slept = self.watch([])
        self.assertEqual(reason, "complete")
        self.assertEqual(slept, [])

    def test_only_blocked_stages_have_nothing_to_wait_for(self):
        self.write_ledger(S2="blocked", SF="blocked")
        (reason, _), slept = self.watch([])
        self.assertEqual(reason, "nothing-to-watch")
        self.assertEqual(slept, [])

    def test_the_command_prints_one_watch_line(self):
        self.write_ledger(S2="done", SF="done")
        with contextlib.redirect_stdout(out := io.StringIO()):
            code = prl.main(["watch", "--repo", str(self.repo)])
        self.assertEqual(code, 0)
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertTrue(out.getvalue().startswith("WATCH: complete · "), out.getvalue())

    def test_the_command_refuses_a_protected_branch(self):
        self.git("switch", "-q", "-c", "main")
        self.assertEqual(prl.main(["watch", "--repo", str(self.repo)]), 2)


if __name__ == "__main__":
    unittest.main()

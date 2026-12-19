"""Scripted check for the partial close (D-6).

A run to the end that stops on a blocked stage leaves the plan open and never
starts closeout itself. An explicit `/plan-close` of that plan -- its gate is
`plan_run_local.py close-gate` -- closes it partially: the blocked stage and
the stages waiting on it are carried over, listed first, each as a parked
entry added through `parked.py append` and recorded `skipped`, so the final
review runs over the done subset. A plan without `run: to-end` is refused as
before. Runs over the fixture plan `fixtures/run-to-end-blocked-plan/`.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_partial_close*.py' -v
"""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from test_plan_run_local import LoopBase, prl

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "run-to-end-blocked-plan"
TO_END_PLAN = (FIXTURE / "PLAN.md").read_text(encoding="utf-8")
WATCH_PLAN = TO_END_PLAN.replace("`run: to-end` · ", "")
FIXTURE_LEDGER = (FIXTURE / "LEDGER.md").read_text(encoding="utf-8")
BLOCK_S0 = {"FAKE_MODES": json.dumps({"S0": "block"}), "FAKE_SLEEP": json.dumps({"S2": 1})}
PARKED_SCRIPT = Path(prl.__file__).resolve().parent / "parked.py"
PARKED = "# Parked work\n\n## Entries\n\n## Proposed issue set\n"


def stopped_ledger(blocked_row: bool = True) -> str:
    """The fixture ledger as a run to the end leaves it: S2 and S4 done, S0
    blocked (a `blocked` row, or a `todo` row plus a BLOCKED.md section)."""
    text = (FIXTURE_LEDGER.replace("| S2 Independent | todo", "| S2 Independent | done")
            .replace("| S4 After independent | todo", "| S4 After independent | done"))
    if blocked_row:
        text = text.replace("| S0 Blocker | todo | — | — | — |",
                            "| S0 Blocker | blocked | no | 2026-12-20 | staging host is unreachable |")
    return text


class StoppedRunStaysOpen(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def test_the_stopped_run_is_not_closed(self):
        line, state = self.drive(BLOCK_S0)
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        self.assertIn("explicit /plan-staged-rollout:plan-close (a partial close)", line)
        final = state["final"]
        self.assertTrue(final["plan_open"])
        self.assertEqual(final["close"], prl.CLOSE_EXPLICIT)
        # Nothing closed or carried over: the plan folder and the unfinished rows stand.
        self.assertTrue((self.repo / ".plan" / "PLAN.md").is_file())
        ledger = self.ledger_now()
        self.assertEqual(ledger["S1"]["status"], "todo")
        self.assertEqual(ledger["S3"]["status"], "todo")
        self.assertNotIn(prl.CARRIED, (self.repo / ".plan" / "LEDGER.md").read_text(encoding="utf-8"))
        # Only stage sessions were launched: no closeout session.
        self.assertEqual({s["id"] for s in state["stages"]}, {"S0", "S2", "S4"})

    def test_a_finished_run_says_it_is_ready(self):
        _, state = self.drive()
        self.assertEqual(state["final"]["close"], "ready")


class Gate(unittest.TestCase):
    def test_the_flagged_plan_with_one_blocked_stage_closes_partially(self):
        gate = prl.close_gate(TO_END_PLAN, stopped_ledger())
        self.assertEqual(gate["verdict"], "partial")
        self.assertTrue(gate["partial"])
        # The blocker first, then the stages waiting on it.
        self.assertEqual([c["id"] for c in gate["carried"]], ["S0", "S1", "S3"])
        self.assertEqual(gate["carried"][0]["why"], "blocked: staging host is unreachable")
        self.assertEqual(gate["carried"][1]["why"], "not run: waits on S0")

    def test_a_blocked_md_section_counts_as_blocked(self):
        gate = prl.close_gate(TO_END_PLAN, stopped_ledger(blocked_row=False),
                              "# Blocked\n\n### S0\nWaiting on a key.\n")
        self.assertEqual(gate["verdict"], "partial")
        self.assertEqual(gate["carried"][0]["why"], "blocked: Waiting on a key.")

    def test_a_critical_stage_is_carried_over(self):
        plan = TO_END_PLAN.replace("| S0 Blocker | `stage-0-blocker.md` | — | direct | inline | sonnet | low | auto |",
                                   "| S0 Blocker | `stage-0-blocker.md` | — | direct | inline | sonnet | low | live |")
        ledger = stopped_ledger(blocked_row=False)
        gate = prl.close_gate(plan, ledger)
        self.assertEqual(gate["verdict"], "partial")
        self.assertEqual(gate["carried"][0], {"id": "S0", "name": "S0 Blocker", "status": "todo",
                                              "why": "critical: gate `live`, never run unattended"})

    def test_a_runnable_stage_is_refused(self):
        ledger = stopped_ledger().replace("| S4 After independent | done", "| S4 After independent | todo")
        gate = prl.close_gate(TO_END_PLAN, ledger)
        self.assertEqual(gate["verdict"], "refused")
        self.assertEqual([p["id"] for p in gate["pending"]], ["S4"])

    def test_the_unflagged_plan_is_refused_as_today(self):
        gate = prl.close_gate(WATCH_PLAN, stopped_ledger())
        self.assertEqual(gate["verdict"], "refused")
        self.assertFalse(gate["run_to_end"])
        self.assertEqual([p["id"] for p in gate["pending"]], ["S0", "S1", "S3"])
        self.assertEqual(gate["carried"], [])

    def test_a_finished_plan_closes_in_full(self):
        ledger = FIXTURE_LEDGER.replace("| todo |", "| done |")
        gate = prl.close_gate(TO_END_PLAN, ledger)
        self.assertEqual(gate["verdict"], "close")
        self.assertFalse(gate["partial"])


class ExplicitClose(unittest.TestCase):
    """`close-gate --apply` over a plan folder, as `/plan-close` runs it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        plan_dir = self.repo / ".plan"
        plan_dir.mkdir()
        (plan_dir / "PLAN.md").write_text(TO_END_PLAN, encoding="utf-8")
        (plan_dir / "LEDGER.md").write_text(stopped_ledger(), encoding="utf-8")
        (plan_dir / "PARKED.md").write_text(PARKED, encoding="utf-8")
        shutil.copy(PARKED_SCRIPT, plan_dir / "parked.py")
        self.plan_dir = plan_dir

    def gate(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = prl.main(["close-gate", "--repo", str(self.repo), "--date", "2026-12-20", *extra])
        text = out.getvalue()
        return code, json.loads(text[:text.rindex("}") + 1]) if "{" in text else None, err.getvalue()

    def test_the_blocked_row_becomes_a_parked_entry_and_the_plan_closes_partially(self):
        code, gate, _ = self.gate("--apply")
        self.assertEqual(code, 0)
        self.assertEqual(gate["applied"]["parked"], ["S0", "S1", "S3"])
        parked = (self.plan_dir / "PARKED.md").read_text(encoding="utf-8")
        entries, _, proposed = parked.partition("## Proposed issue set")
        self.assertIn("### Carried over by a partial close: S0 Blocker", entries)
        self.assertIn("- **From:** S0 · 2026-12-20", entries)
        self.assertIn("staging host is unreachable", entries)
        self.assertNotIn("Carried over", proposed)
        ledger = self.plan_dir.joinpath("LEDGER.md").read_text(encoding="utf-8")
        rows = prl.parse_ledger(ledger)
        for sid in ("S0", "S1", "S3"):
            self.assertEqual(rows[sid]["status"], "skipped")
            self.assertTrue(rows[sid]["result"].startswith(prl.CARRIED), rows[sid])
        # Every row is settled now: the gate reads a close, and a partial one.
        code, gate, _ = self.gate()
        self.assertEqual(code, 0)
        self.assertEqual(gate["verdict"], "close")
        self.assertTrue(gate["partial"])
        self.assertEqual([c["id"] for c in gate["carried"]], ["S0", "S1", "S3"])

    def test_a_refused_append_writes_nothing(self):
        (self.plan_dir / "PARKED.md").unlink()
        before = (self.plan_dir / "LEDGER.md").read_text(encoding="utf-8")
        code, _, err = self.gate("--apply")
        self.assertEqual(code, 2)
        self.assertIn("parked.py append refused", err)
        self.assertEqual((self.plan_dir / "LEDGER.md").read_text(encoding="utf-8"), before)

    def test_the_unflagged_plan_is_refused(self):
        (self.plan_dir / "PLAN.md").write_text(WATCH_PLAN, encoding="utf-8")
        code, gate, _ = self.gate("--apply")
        self.assertEqual(code, 1)
        self.assertEqual(gate["verdict"], "refused")
        self.assertNotIn(prl.CARRIED, (self.plan_dir / "LEDGER.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

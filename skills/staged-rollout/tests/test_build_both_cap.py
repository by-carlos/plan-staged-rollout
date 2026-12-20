#!/usr/bin/env python3
"""The build-both cap: max(2, 15% of the run's units) (D-10).

    python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_build_both_cap*.py' -v
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_review as rr  # noqa: E402
from test_decision_cards import SIDE, review  # noqa: E402


def plan_text(units: int) -> str:
    rows = "".join(f"| S{i} step {i} | `stage-{i}-x.md` | — | direct | inline | sonnet | low | auto |\n"
                   for i in range(units))
    return ("## Stage index & dependencies\n\n| Stage | File | Depends | mode | exec | model | effort | gate |\n"
            "|---|---|---|---|---|---|---|---|\n" + rows)


class Cap(unittest.TestCase):
    def test_the_formula_below_and_above_the_floor(self):
        self.assertEqual(rr.build_both_cap(3), 2)    # 15% is under the floor
        self.assertEqual(rr.build_both_cap(19), 2)
        self.assertEqual(rr.build_both_cap(20), 3)   # 15% takes over
        self.assertEqual(rr.build_both_cap(40), 6)

    def test_the_command_allows_within_the_cap_and_blocks_beyond(self):
        for units, cap in ((4, 2), (40, 6)):
            with tempfile.TemporaryDirectory() as tmp:
                plan = Path(tmp)
                (plan / "PLAN.md").write_text(plan_text(units), encoding="utf-8")
                (plan / "defaults").mkdir()
                (plan / "defaults" / "S0.md").write_text("\n".join([SIDE] * (cap - 1)), encoding="utf-8")
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(rr.main(["cap", "--plan-dir", tmp]), 0, out.getvalue())
                    self.assertEqual(rr.main(["cap", "--plan-dir", tmp, "--mine", "1"]), 3)
                    (plan / "defaults" / "S1.md").write_text(SIDE, encoding="utf-8")
                    self.assertEqual(rr.main(["cap", "--plan-dir", tmp]), 3)
                self.assertIn(f"the cap is {cap} for a run of {units} stages", out.getvalue())

    def test_the_review_marks_only_the_card_beyond_the_cap(self):
        self.assertNotIn("Over the build-both cap", review({"S2": "\n".join([SIDE] * 2)}))
        text = review({"S2": "\n".join([SIDE] * 3)})
        self.assertEqual(text.count("Over the build-both cap of 2"), 1)
        self.assertEqual(rr.card_errors(text), [])


if __name__ == "__main__":
    unittest.main()

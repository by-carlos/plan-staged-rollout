"""Scripted check for the `run` plan flag (D-3 of the run-to-the-end plan).

`plan_run_local.run_to_end` is the one question later code asks: is this
run opted in to run-to-the-end? A plan with no `run` entry -- every plan
scaffolded before the flag -- must read as off, so it behaves as today.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_run_flag*.py' -v
"""

import importlib.util
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prl = load("plan_run_local")


def plan(flags_line):
    """A minimal PLAN.md with one stage row and the given flags line (None: no line)."""
    text = (
        "# plan\n\n## Stage index & dependencies\n\n"
        "| Stage | File | Depends | model | effort | gate |\n"
        "|---|---|---|---|---|---|\n"
        "| S0 first | `stage-0-first.md` | — | sonnet | low | auto |\n\n"
    )
    if flags_line is not None:
        text += flags_line + "\n\n"
    return text + "## Operating protocol\n"


class RunFlagTest(unittest.TestCase):
    def test_absent_is_off(self):
        self.assertFalse(prl.run_to_end(plan(None)))
        self.assertFalse(prl.run_to_end(plan("Plan flags: `merge: manual` · `plan-dir: delete`")))
        self.assertFalse(prl.run_to_end(plan("Plan flags: `run: —` · `merge: auto`")))

    def test_watch_is_off(self):
        self.assertFalse(prl.run_to_end(plan("Plan flags: `run: watch` · `merge: manual`")))
        self.assertFalse(prl.run_to_end(plan("Plan flags: `run: watch`")))

    def test_to_end_with_merge_auto_is_on(self):
        line = "Plan flags: `run: to-end` · `merge: auto` · `plan-dir: delete` · `final-merge: squash-rule`"
        self.assertTrue(prl.run_to_end(plan(line)))
        self.assertTrue(prl.run_to_end(plan("Plan flags: merge: Auto · run: To-End")))

    def test_to_end_with_merge_manual_is_refused(self):
        with self.assertRaises(prl.PlanError) as cm:
            prl.run_to_end(plan("Plan flags: `run: to-end` · `merge: manual`"))
        msg = str(cm.exception)
        self.assertIn("`merge: auto`", msg)
        self.assertIn("`merge: manual`", msg)
        self.assertIn("missing", msg)

    def test_to_end_without_merge_is_refused(self):
        with self.assertRaises(prl.PlanError) as cm:
            prl.run_to_end(plan("Plan flags: `run: to-end` · `plan-dir: keep`"))
        self.assertIn("no `merge` entry", str(cm.exception))

    def test_unknown_value_is_refused_and_named(self):
        with self.assertRaises(prl.PlanError) as cm:
            prl.run_to_end(plan("Plan flags: `run: forever` · `merge: auto`"))
        msg = str(cm.exception)
        self.assertIn("`run: forever`", msg)
        self.assertIn("`run: to-end`", msg)
        self.assertIn("`run: watch`", msg)

    def test_parse_plan_flags(self):
        line = "Plan flags: `run: to-end` · `merge: auto` · `plan-dir: delete` · `final-merge: squash-rule`"
        self.assertEqual(prl.parse_plan_flags(plan(line)), {
            "run": "to-end", "merge": "auto", "plan-dir": "delete", "final-merge": "squash-rule"})
        self.assertEqual(prl.parse_plan_flags(plan(None)), {})

    def test_existing_fixtures_unchanged(self):
        """Every fixture plan scaffolded before the flag reads as off and parses as before."""
        plans = sorted(FIXTURES.glob("*/.plan/PLAN.md"))
        self.assertTrue(plans, "no fixture plans found")
        for path in plans:
            with self.subTest(fixture=path.parent.parent.name):
                text = path.read_text(encoding="utf-8")
                self.assertFalse(prl.run_to_end(text))
                prl.parse_index(text)


if __name__ == "__main__":
    unittest.main()

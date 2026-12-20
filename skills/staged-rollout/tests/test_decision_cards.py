#!/usr/bin/env python3
"""Decision cards in the run review (D-8, D-9).

    python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_decision_cards*.py' -v
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import plan_run_local as prl  # noqa: E402
import run_review as rr  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "run-to-end-blocked-plan"

DEFAULT = """## Default: the log format
- Taken: one line per event
- Alternatives: JSON lines
- Touches: none
- Where to look: `docs/log.md`
"""
SIDE = """## Side by side: the status page layout
- A: the table
- B: the card list
- Touches: none
- Where to look A: `preview/a.html`
- Where to look B: `preview/b.html`
- A changes: one dense row per stage
- B changes: one card per stage
- Recommendation: the table, it fits a phone
- How to answer: reply `keep A` or `keep B`
- After the pick: delete the other preview and the `--layout` switch
"""


def review(defaults: dict | None = None) -> str:
    """The run review of S1's fixture plan: S0 blocked, S2 done."""
    stages = prl.parse_index((FIXTURE / "PLAN.md").read_text(encoding="utf-8"))
    ledger = prl.parse_ledger((FIXTURE / "LEDGER.md").read_text(encoding="utf-8"))
    final = prl.final_state(stages, ledger, {}, [{"stage": "S0", "status": "stage-blocked", "message": "no key"}])
    return rr.render(rr.facts(slug="demo", run="stopped:run-blocked", updated="now", stages=stages, ledger=ledger,
                              final=final, records=[], parked=[], queue=[], refused=[], resume="`resume`",
                              defaults=defaults))


class Cards(unittest.TestCase):
    def test_the_fixture_review_passes_the_card_rule(self):
        text = review({"S2": DEFAULT + "\n" + SIDE})
        self.assertEqual(rr.card_errors(text), [])
        self.assertIn("I built the table and the card list. You need to decide which to keep.", text)
        for line in ("Where to look for A (the table): `preview/a.html`",
                     "Where to look for B (the card list): `preview/b.html`", "Where to look: `docs/log.md`",
                     "After the pick: delete the other preview"):
            self.assertIn(line, text)
        self.assertLess(text.index("## Defaults taken"), text.index("## Side-by-side decisions"))

    def test_a_blocker_without_where_to_look_is_rejected_on_the_fixture(self):
        text = "\n".join(x for x in review().splitlines() if "Where to look" not in x)
        errors = rr.card_errors(text)
        self.assertEqual(len(errors), 1)
        self.assertIn("no `Where to look` line", errors[0])

    def test_a_card_missing_where_to_look_is_rejected(self):
        for source, gone in ((DEFAULT, "Where to look"), (SIDE, "Where to look B")):
            cut = "\n".join(x for x in source.splitlines() if not x.startswith(f"- {gone}:"))
            self.assertIn(f"`{gone}:`", rr.parse_cards(cut)[0]["errors"][0])
            text = review({"S2": cut})
            self.assertIn(rr.REJECTED, text)
            self.assertEqual(len(rr.card_errors(text)), 1)
            self.assertNotIn("You need to decide", text)

    def test_an_empty_value_is_a_missing_one(self):
        self.assertTrue(rr.parse_cards(DEFAULT.replace("`docs/log.md`", ""))[0]["errors"])

    def test_a_file_without_a_card_is_not_silently_dropped(self):
        self.assertIn(rr.REJECTED, review({"S2": "I took the first option.\n"}))

    def test_a_hard_stop_question_is_never_defaulted(self):
        for touches in (*rr.HARD_STOPS, "not sure"):
            self.assertFalse(rr.may_default(touches))
            for source in (DEFAULT, SIDE):
                card = source.replace("Touches: none", f"Touches: {touches}")
                self.assertIn("never defaulted", rr.parse_cards(card)[0]["errors"][0])
                self.assertNotIn("took:", review({"S2": card}))
        self.assertTrue(rr.may_default("none"))

    def test_the_stage_template_format_parses(self):
        template = (SKILL / "references" / "templates" / "stage-N.md").read_text(encoding="utf-8")
        block = template.split("```markdown\n", 1)[1].split("```", 1)[0]
        # `Touches: none` is literal in the template, so both placeholders stand.
        self.assertEqual([(c["kind"], c["errors"]) for c in rr.parse_cards(block)],
                         [("default", []), ("side", [])])

    def test_the_driver_reads_each_stage_defaults_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / ".plan" / "defaults"
            folder.mkdir(parents=True)
            (folder / "S2.md").write_text(DEFAULT, encoding="utf-8")
            driver = types.SimpleNamespace(source=prl.PlanSource(Path(tmp), "plan-demo"))
            self.assertEqual(prl.Driver.defaults(driver, [{"id": "S0"}, {"id": "S2"}]), {"S2": DEFAULT})

    def test_check_command_reads_sources_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp)
            (plan / "defaults").mkdir()
            (plan / "defaults" / "S2.md").write_text(DEFAULT, encoding="utf-8")
            (plan / "RUN-REVIEW.md").write_text(review({"S2": DEFAULT}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rr.main(["check", "--plan-dir", tmp]), 0)
            (plan / "defaults" / "S2.md").write_text("## Default: x\n- Taken: y\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(rr.main(["check", "--plan-dir", tmp]), 1)
            self.assertIn("defaults/S2.md", out.getvalue())


if __name__ == "__main__":
    unittest.main()

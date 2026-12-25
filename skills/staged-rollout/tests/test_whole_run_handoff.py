"""Scripted check for the run-to-end default and the whole-run handoff
(D-3 and D-17 of the run-to-the-end plan).

The end announcements are prose the session follows, so this checks the
wording itself: a `run: to-end` plan's announcement names
`/plan-staged-rollout:plan-run-local` (bootstrap and every stage), and a plan
with no `run` entry keeps today's wording, word for word.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_whole_run_handoff*.py' -v
"""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "staged-rollout" / "scripts"
PLAN_STAGES = ROOT / "commands" / "plan-stages.md"
STAGE_RUN = ROOT / "commands" / "stage-run.md"
CARDS = ROOT / "skills" / "staged-rollout" / "references" / "next-stage-cards.md"
SKILL = ROOT / "skills" / "staged-rollout" / "SKILL.md"

WHOLE_RUN = "`/plan-staged-rollout:plan-run-local`"
QUESTION = "Watch each stage, or run to the end (default)?"

# Bootstrap's whole-plan offer as it read before the run flag existed; a plan
# with no `run` entry must still get exactly this.
TODAY_BOOTSTRAP = (
    "to run every remaining stage without starting each one, "
    "**`/plan-staged-rollout:plan-run-local`** runs them as fresh sessions on "
    "this machine from one session, and **`/plan-staged-rollout:plan-run-cloud`** "
    "does the same in the cloud (it may use additional credits); both stop when "
    "a stage needs a person."
)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prl = load("plan_run_local")


def flat(text):
    """Collapse whitespace so line wrapping never decides a match."""
    return re.sub(r"\s+", " ", text)


def step(text, number, title):
    """The body of a numbered top-level step, up to the next one."""
    start = re.search(rf"^{number}\. \*\*{re.escape(title)}", text, re.MULTILINE)
    assert start, f"step {number} ({title}) not found"
    nxt = re.search(r"^\d+\. \*\*", text[start.end():], re.MULTILINE)
    end = start.end() + nxt.start() if nxt else len(text)
    return text[start.start():end]


def bullet(section, opening):
    """One `- **…**` bullet of a section, up to the next bullet or blank-line paragraph."""
    start = section.find(opening)
    assert start >= 0, f"bullet not found: {opening}"
    rest = section[start + len(opening):]
    nxt = re.search(r"\n\s*- \*\*|\n\s*\n\s*\S", rest)
    return flat(section[start:start + len(opening) + (nxt.start() if nxt else len(rest))])


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        self.text = PLAN_STAGES.read_text(encoding="utf-8")

    def test_creation_question_is_asked_once_in_the_batch(self):
        triage = flat(step(self.text, 3, "Decision triage"))
        self.assertIn(QUESTION, triage)
        self.assertIn("`run: to-end`", triage)
        self.assertIn("`run: watch`", triage)

    def test_example_flags_line_runs_to_the_end(self):
        line = re.search(r"``(Plan flags: [^`]*(?:`[^`]*`[^`]*)*)``", self.text)
        self.assertTrue(line, "no example plan flags line in plan-stages.md")
        self.assertTrue(prl.run_to_end(line.group(1)), line.group(1))
        self.assertTrue(line.group(1).startswith("Plan flags: `run: to-end` · `merge: auto`"))

    def test_to_end_announcement_offers_the_whole_run(self):
        end = step(self.text, 11, "End announcement")
        to_end = bullet(end, "- **`run: to-end` — the whole run is the handoff.**")
        self.assertIn(WHOLE_RUN, to_end)
        self.assertIn("card", to_end)
        self.assertIn("no `human` or `live` stage", to_end)
        self.assertIn("starts the whole run right away", to_end)

    def test_no_run_entry_keeps_todays_wording(self):
        end = step(self.text, 11, "End announcement")
        watch = bullet(end, "- **No `run` entry, or `run: watch` — today's wording, unchanged.**")
        self.assertIn(TODAY_BOOTSTRAP, watch)


class StageEndTest(unittest.TestCase):
    def setUp(self):
        self.end = step(STAGE_RUN.read_text(encoding="utf-8"), 7, "End announcement")
        self.cards = CARDS.read_text(encoding="utf-8")

    def test_stage_end_reads_the_cards_file(self):
        pointer = flat(self.end)
        self.assertIn("references/next-stage-cards.md", pointer)
        self.assertIn("*The whole run*", pointer)
        self.assertIn("- **Desktop-app chips", self.cards)

    def test_to_end_announcement_offers_the_whole_run(self):
        whole = bullet(self.cards, "- **The whole run, in a `run: to-end` plan.**")
        self.assertIn(WHOLE_RUN, whole)
        self.assertIn("next to the next-stage chips", whole)
        self.assertIn("A plan with no `run` entry, or `run: watch`, gets no whole-run offer", whole)

    def test_without_the_flag_nothing_else_names_the_whole_run(self):
        # Outside the `run: to-end` bullet, the stage announcement never
        # offered plan-run-local, so a plan with no `run` entry still does not.
        whole = bullet(self.cards, "- **The whole run, in a `run: to-end` plan.**")
        rest = flat(self.end) + flat(self.cards).replace(whole, "")
        self.assertNotIn("plan-run-local`", rest.replace("`/plan-run-local` follow", ""))


class SkillTest(unittest.TestCase):
    def test_documented(self):
        text = flat(SKILL.read_text(encoding="utf-8"))
        self.assertIn("A new plan runs to the end unless its author chooses to watch.", text)
        self.assertIn(QUESTION, text)
        self.assertIn(WHOLE_RUN, text)


if __name__ == "__main__":
    unittest.main()

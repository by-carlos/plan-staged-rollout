"""Scripted check for the "What this plan needs from you" list (#521).

`/plan-stages` collects every decision, install, login and live approval into
one list in `PLAN.md`, puts the `live` stage last, and has every stage before
it name the stand-in it works against. The rules live in prose, in the command,
the skill and the templates; this pins them there, and checks that the
`live-last` example keeps them.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import re
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
TEMPLATES = SKILL / "references" / "templates"
COMMAND = ROOT / "commands" / "plan-stages.md"
EXAMPLE = ROOT / "examples" / "live-last" / ".plan"
sys.path.insert(0, str(SKILL / "scripts"))

import plan_run_local as prl  # noqa: E402

HEADING = "## What this plan needs from you"
KINDS = {"decision", "install", "login", "live approval"}
STATE = re.compile(r"settled|agreed|open — blocks S\d+(, S\d+)*")
WORKS = re.compile(r"^Works against: (.+)$", re.M)


def flat(path):
    """The file's text with line wraps folded to single spaces."""
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def section(text, heading):
    match = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return match.group(1) if match else ""


def needs_rows(text):
    rows = [prl.split_row(l) for l in section(text, HEADING).splitlines() if l.startswith("|")]
    return rows[2:]  # after the header and the divider


class NeedsListRulesTest(unittest.TestCase):
    def test_command_collects_every_kind(self):
        text = flat(COMMAND)
        for kind in KINDS:
            self.assertIn(f"- **{kind}** —", text)
        self.assertIn("**Show the whole list in one message**", text)

    def test_a_live_approval_is_not_the_yes(self):
        self.assertIn("**A live approval is not the yes to make the change.**", flat(COMMAND))
        self.assertIn("still asks for its yes", flat(SKILL / "SKILL.md"))
        self.assertIn("still asks for its yes", flat(TEMPLATES / "PLAN.md"))

    def test_the_list_never_approves_the_extra_commands(self):
        self.assertIn("a yes to the list never approves these commands", flat(COMMAND))
        run_tools = flat(SKILL / "references" / "run-tools.md")
        self.assertIn("A yes to that list is never an approval of this one.", run_tools)
        self.assertIn("Only on an explicit yes", run_tools)

    def test_live_goes_last_everywhere(self):
        for path in (COMMAND, SKILL / "SKILL.md"):
            text = flat(path)
            self.assertRegex(text, r"\*\*last\*\*, just before the review stage")
            self.assertNotRegex(text, r"\*\*front\*\* or the \*\*end\*\*|front or the \*\*end\*\*")

    def test_a_shared_default_is_settled_in_s0(self):
        self.assertIn("(Default for now — S0 settles it)", flat(COMMAND))
        self.assertIn("(Default for now — S0 settles it)", flat(TEMPLATES / "PLAN.md"))

    def test_templates_carry_the_list_and_the_stand_in_line(self):
        rows = needs_rows((TEMPLATES / "PLAN.md").read_text(encoding="utf-8"))
        self.assertEqual({r[1] for r in rows}, KINDS)
        self.assertIn(HEADING, (TEMPLATES / "BRIEF.md").read_text(encoding="utf-8"))
        for name in ("stage-N.md", "stage-decision-carry.md"):
            self.assertRegex((TEMPLATES / name).read_text(encoding="utf-8"), WORKS)

    def test_an_open_item_stops_only_the_stages_it_names(self):
        text = flat(TEMPLATES / "PLAN.md")
        self.assertIn("a row that names only other stages never does", text)


class LiveLastExampleTest(unittest.TestCase):
    def setUp(self):
        self.text = (EXAMPLE / "PLAN.md").read_text(encoding="utf-8")
        self.stages = prl.parse_index(self.text)
        self.ids = [s["id"] for s in self.stages]

    def test_the_list_is_well_formed(self):
        rows = needs_rows(self.text)
        self.assertEqual({r[1] for r in rows}, KINDS)
        for item, _kind, stages, state in rows:
            self.assertRegex(state, rf"^(?:{STATE.pattern})$", item)
            named = set(re.findall(r"S\d+", stages))
            self.assertTrue(named and named <= set(self.ids), item)
            self.assertLessEqual(set(re.findall(r"S\d+", state)), named, item)

    def test_the_live_stage_is_last_before_the_review(self):
        self.assertEqual(self.ids[-1], "SF")
        self.assertEqual([s["id"] for s in self.stages if s["gate"] == "live"], [self.ids[-2]])
        self.assertEqual(self.stages[-2]["depends"], self.ids[:-2])
        self.assertIn(self.ids[-2], self.stages[-1]["depends"])

    def test_every_earlier_stage_file_names_its_stand_in(self):
        files = prl.index_files(self.text)
        shown = [i for i in self.ids[:-2] if (EXAMPLE / files[i]).is_file()]
        self.assertEqual(shown, ["S0", "S1"])  # the carry stage is left out of the example
        for sid in shown:
            self.assertRegex((EXAMPLE / files[sid]).read_text(encoding="utf-8"), WORKS)

    def test_the_live_stage_asks_before_it_changes_anything(self):
        text = (EXAMPLE / prl.index_files(self.text)[self.ids[-2]]).read_text(encoding="utf-8")
        self.assertIn("ask for the user's yes", text)
        self.assertNotRegex(text, WORKS)


if __name__ == "__main__":
    unittest.main()

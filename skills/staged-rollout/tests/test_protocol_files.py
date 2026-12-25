"""The parts of the operating protocol a stage opens only when it needs them
(issue #431): `PLAN.md` keeps each heading with a pointer, the text lives in a
`protocol-*.md` file copied into every plan, and a plan made before the split
still finds the full text under the same heading."""

import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
TEMPLATES = SKILL / "references" / "templates"
EXAMPLES = [ROOT / "examples" / name / ".plan" / "PLAN.md" for name in ("feed-digest", "uptime-page")]

# heading in PLAN.md -> (its file, a sentence only the full text holds)
MOVED = {
    "### Recording a block": ("protocol-block.md", "is the one file no stage branch ever edits"),
    "### Adding a stage": ("protocol-add-stage.md", "Ask the referee before writing the new row."),
    "### A stage in another repository": ("protocol-other-repository.md", "What lives where."),
}


def read(path):
    return path.read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def section(text, heading):
    """A section's text, from its heading to the next one."""
    start = re.search(rf"^{re.escape(heading)}.*$", text, re.MULTILINE)
    assert start, f"no heading {heading}"
    nxt = re.search(r"^##+ ", text[start.end():], re.MULTILINE)
    return text[start.start():start.end() + nxt.start() if nxt else len(text)]


class TemplateTest(unittest.TestCase):
    def test_each_heading_stays_and_names_its_file(self):
        plan = read(TEMPLATES / "PLAN.md")
        for heading, (name, sentence) in MOVED.items():
            with self.subTest(heading):
                self.assertIn(f".plan/{name}", section(plan, heading))
                self.assertNotIn(sentence, flat(plan))
                self.assertIn(sentence, flat(read(TEMPLATES / name)))

    def test_read_scope_covers_the_files(self):
        plan = flat(read(TEMPLATES / "PLAN.md"))
        self.assertIn("**Protocol files.**", plan)
        self.assertIn("**Protocol files.**", flat(read(ROOT / "commands" / "stage-run.md")))

    def test_repositories_table_stays_where_scripts_parse_it(self):
        self.assertIn("| repo | url | final-merge |", section(read(TEMPLATES / "PLAN.md"), "## Repositories"))


def step(text, number):
    """One numbered step of the operating protocol, up to the next one."""
    body = section(text, "## Operating protocol")
    start = re.search(rf"^{number}\. ", body, re.MULTILINE)
    nxt = re.search(r"^\d+\. ", body[start.end():], re.MULTILINE)
    return body[start.start():start.end() + nxt.start() if nxt else len(body)]


def reported_classes(script):
    """The class each REPORT line of a script opens with."""
    text = read(SKILL / "scripts" / script)
    return set(re.findall(r"(?:report\.append\(|line = \()\s*f?\"([A-Za-z][A-Za-z #-]*?)(?=:| ?\{)", text))


class ByHandTest(unittest.TestCase):
    """The steps the two scripts run (issue #562): `PLAN.md` keeps the calls,
    the action for every class, and the rules for writes no script makes."""

    def setUp(self):
        self.plan = read(TEMPLATES / "PLAN.md")
        self.hand = flat(read(TEMPLATES / "protocol-by-hand.md"))

    def test_both_steps_name_the_file_and_its_conditions(self):
        zero, seven = flat(step(self.plan, 0)), flat(step(self.plan, 7))
        self.assertIn("Where no copy will run, read `.plan/protocol-by-hand.md`", zero)
        self.assertIn("Read `.plan/protocol-by-hand.md` and finish by hand in two cases only: no copy will run, "
                      "or this stage's `repo` cell names another repository", seven)
        self.assertIn("`.plan/protocol-by-hand.md`", read(TEMPLATES / "protocol-other-repository.md"))

    def test_moved_mechanics_are_only_in_the_file(self):
        for sentence in ("git ls-files --error-unmatch .plan/PLAN.md", "git rev-parse --git-dir",
                         "scripts/estimates.py check", "scripts/artifacts_check.py --stage-file",
                         "parked.py append --file"):
            with self.subTest(sentence):
                self.assertIn(sentence, self.hand)
                self.assertNotIn(sentence, flat(step(self.plan, 0) + step(self.plan, 7)))

    def test_every_class_a_script_reports_has_its_action(self):
        for script, number, least in (("preflight.py", 0, 8), ("finish.py", 7, 7)):
            classes = reported_classes(script)
            self.assertGreaterEqual(len(classes), least, classes)
            for name in classes:
                with self.subTest(f"{script}: {name}"):
                    self.assertIn(f"`{name}", step(self.plan, number))

    def test_shared_write_rules_stay(self):
        seven, zero = flat(step(self.plan, 7)), flat(step(self.plan, 0))
        for rule in ("Any direct commit on the plan branch races", "touch only your own row", "wait and retry",
                     "git pull --rebase origin plan-<slug>", "Never force-push the plan branch", "keeping **both**"):
            with self.subTest(rule):
                self.assertIn(rule, seven)
        self.assertIn("Regenerate it before anything reads it", zero)
        self.assertIn("git hash-object .plan/PLAN.md", zero)


class PointerTest(unittest.TestCase):
    def test_every_named_file_exists(self):
        sources = [*TEMPLATES.glob("*.md"), *(ROOT / "commands").glob("*.md"), SKILL / "SKILL.md"]
        for source in sources:
            for name in re.findall(r"\bprotocol-[a-z-]+\.md", read(source)):
                with self.subTest(f"{source.name} -> {name}"):
                    self.assertTrue((TEMPLATES / name).is_file())

    def test_a_plan_without_the_section_gets_the_full_text(self):
        text = flat(read(ROOT / "commands" / "stage-run.md"))
        self.assertIn("references/templates/protocol-other-repository.md", text)
        self.assertNotIn("references/templates/PLAN.md", text)


class OlderPlanTest(unittest.TestCase):
    def test_older_copies_hold_the_full_text_under_the_same_heading(self):
        for path in EXAMPLES:
            with self.subTest(path.parent.parent.name):
                text = read(path)
                self.assertNotIn("protocol-", text)
                self.assertIn(MOVED["### Recording a block"][1], flat(section(text, "### Recording a block")))


if __name__ == "__main__":
    unittest.main()

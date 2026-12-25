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

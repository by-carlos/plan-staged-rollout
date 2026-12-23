"""Script tests for ticket_template.py's config lookup (`resolve`).

No network and no git: each test writes a throwaway config directory and
points `resolve` at it. Run from anywhere:

    python -m unittest discover -s tickets/tests -v
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ticket_template

GH_TEMPLATE = 'extends = "default"\ntracker = "github"\n'
JIRA_TEMPLATE = 'extends = "default"\ntracker = "jira"\n'


class ConfigLookup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.cfg = self.tmp / "cfg"
        self.cfg.mkdir()
        self.project = self.tmp / "project"
        self.project.mkdir()
        (self.cfg / "gh.toml").write_text(GH_TEMPLATE, encoding="utf-8")
        (self.cfg / "jira.toml").write_text(JIRA_TEMPLATE, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def config(self, body: str) -> None:
        (self.cfg / ticket_template.CONFIG_NAME).write_text(body, encoding="utf-8")

    def resolve(self, tracker: str | None) -> dict:
        return ticket_template.resolve(tracker, self.project, self.cfg, None)

    def test_default_has_an_optional_open_points_section_after_the_criteria(self):
        sections = self.resolve("github")["template"]["body"]["sections"]
        titles = [s["title"] for s in sections]
        self.assertEqual(titles.index("To be confirmed"), titles.index("Acceptance Criteria") + 1)
        self.assertFalse(sections[titles.index("To be confirmed")]["required"])

    def test_default_types_differ_by_tracker(self):
        github = self.resolve("github")["template"]["types"]
        self.assertEqual((github["allowed"], github["default"]), (["Task", "Bug", "Feature"], "Task"))
        jira = self.resolve("jira")["template"]["types"]
        self.assertEqual((jira["allowed"], jira["default"]), (["Story", "Task", "Bug"], "Story"))

    def test_string_applies_to_every_tracker(self):
        self.config('ticket_template = "gh.toml"\n')
        out = self.resolve("github")
        self.assertEqual(out["source"], str(self.cfg / "gh.toml"))
        self.assertIsNone(out["notice"])

    def test_string_for_the_other_tracker_falls_back_with_notice(self):
        self.config('ticket_template = "gh.toml"\n')
        out = self.resolve("jira")
        self.assertEqual(out["source"], "default")
        self.assertIn("template is for 'github'", out["notice"])

    def test_table_picks_the_requested_tracker(self):
        self.config('[ticket_template]\ngithub = "gh.toml"\njira = "jira.toml"\n')
        self.assertEqual(self.resolve("github")["source"], str(self.cfg / "gh.toml"))
        jira = self.resolve("jira")
        self.assertEqual(jira["source"], str(self.cfg / "jira.toml"))
        self.assertEqual(jira["tracker"], "jira")
        self.assertIsNone(jira["notice"])

    def test_table_without_the_tracker_is_a_missing_key(self):
        self.config('ticket_template = { github = "gh.toml" }\n')
        out = self.resolve("jira")
        self.assertEqual(out["source"], "default")
        self.assertIsNone(out["notice"])

    def test_table_with_unknown_tracker_is_a_notice(self):
        self.config('ticket_template = { gitlab = "gh.toml" }\n')
        out = self.resolve("github")
        self.assertEqual(out["source"], "default")
        self.assertIn("table of tracker = path", out["notice"])

    def test_table_without_a_tracker_argument_is_a_notice(self):
        self.config('ticket_template = { github = "gh.toml", jira = "jira.toml" }\n')
        out = self.resolve(None)
        self.assertEqual(out["source"], "default")
        self.assertIn("no tracker was given", out["notice"])

    def test_only_your_own_config_can_hand_the_merge_confirmation_to_the_machine(self):
        machine = 'extends = "default"\n[work]\nmerge_confirmation = "machine"\n'
        (self.cfg / "mine.toml").write_text(machine, encoding="utf-8")
        self.config('ticket_template = "mine.toml"\n')
        own = self.resolve("github")
        self.assertEqual(own["template"]["work"]["merge_confirmation"], "machine")
        self.assertIsNone(own["notice"])

        subprocess.run(["git", "-C", str(self.project), "init", "-q"], check=True)
        repo_cfg = self.project / ".claude"
        repo_cfg.mkdir()
        (repo_cfg / "team.toml").write_text(machine, encoding="utf-8")
        (repo_cfg / ticket_template.CONFIG_NAME).write_text('ticket_template = "team.toml"\n', encoding="utf-8")
        for user_config in ('ticket_template = "mine.toml"\n', ""):
            self.config(user_config)
            team = self.resolve("github")
            self.assertEqual(team["source"], str(repo_cfg / "team.toml"))
            self.assertEqual(team["template"]["work"]["merge_confirmation"], "dialog")
            self.assertIn("the merge dialog stays", team["notice"])

        # Naming the same template in your own config is your word for this machine.
        self.config(f"ticket_template = '{repo_cfg / 'team.toml'}'\n")
        both = self.resolve("github")
        self.assertEqual(both["template"]["work"]["merge_confirmation"], "machine")
        self.assertIsNone(both["notice"])

    def test_merge_confirmation_takes_only_its_two_values(self):
        (self.cfg / "bad.toml").write_text(
            'extends = "default"\n[work]\nmerge_confirmation = "none"\n', encoding="utf-8")
        with self.assertRaises(ticket_template.TemplateError) as caught:
            ticket_template.validate_template(self.cfg / "bad.toml", "github")
        self.assertIn("work.merge_confirmation", str(caught.exception.errors))

    def test_empty_string_is_a_notice(self):
        self.config('ticket_template = ""\n')
        self.assertIn("must be a file path", self.resolve("github")["notice"])


class PrTemplateLookup(unittest.TestCase):
    """`pr_template`: the optional pull request body layout."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.cfg = self.tmp / "cfg"
        self.cfg.mkdir()
        self.project = self.tmp / "project"
        self.project.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def config(self, body: str) -> None:
        (self.cfg / ticket_template.CONFIG_NAME).write_text(body, encoding="utf-8")

    def resolve(self) -> dict:
        return ticket_template.resolve_pr_template(self.project, self.cfg)

    def test_key_unset_means_the_built_in_body_and_no_notice(self):
        self.config('ticket_template = "gh.toml"\n')
        self.assertEqual(self.resolve(), {"source": None, "content": None, "notice": None})

    def test_no_config_file_is_the_same_as_unset(self):
        self.assertEqual(self.resolve(), {"source": None, "content": None, "notice": None})

    def test_readable_file_is_returned_with_its_headings(self):
        layout = (ROOT / "fixtures" / "pr-layout.md").read_text(encoding="utf-8")
        (self.cfg / "layout.md").write_text(layout, encoding="utf-8")
        self.config('pr_template = "layout.md"\n')
        out = self.resolve()
        self.assertEqual(out["source"], str(self.cfg / "layout.md"))
        self.assertEqual(out["content"], layout)
        self.assertIsNone(out["notice"])
        for heading in ("## Why", "## Evidence", "## Not exercised"):
            self.assertIn(heading, out["content"])

    def test_missing_file_gives_one_line_notice_and_no_content(self):
        self.config('pr_template = "nope.md"\n')
        out = self.resolve()
        self.assertEqual(out["source"], str(self.cfg / "nope.md"))
        self.assertIsNone(out["content"])
        self.assertIn("could not be read", out["notice"])
        self.assertNotIn("\n", out["notice"])

    def test_empty_file_gives_a_notice(self):
        (self.cfg / "layout.md").write_text("  \n", encoding="utf-8")
        self.config('pr_template = "layout.md"\n')
        out = self.resolve()
        self.assertIsNone(out["content"])
        self.assertIn("is empty", out["notice"])

    def test_non_text_value_gives_a_notice(self):
        self.config('pr_template = { github = "layout.md" }\n')
        out = self.resolve()
        self.assertIsNone(out["content"])
        self.assertIn("must be a file path", out["notice"])

    def test_project_config_overrides_user_config(self):
        (self.cfg / "user.md").write_text("## User\n", encoding="utf-8")
        self.config('pr_template = "user.md"\n')
        repo = self.tmp / "repo"
        (repo / ".claude").mkdir(parents=True)
        (repo / ".claude" / ticket_template.CONFIG_NAME).write_text(
            'pr_template = "team.md"\n', encoding="utf-8")
        (repo / ".claude" / "team.md").write_text("## Team\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
        out = ticket_template.resolve_pr_template(repo, self.cfg)
        self.assertEqual(out["content"], "## Team\n")


if __name__ == "__main__":
    unittest.main()

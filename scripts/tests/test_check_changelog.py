"""Tests for scripts/check_changelog.py, run against throwaway git repositories."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_changelog  # noqa: E402

UNRELEASED = "# Changelog\n\n## [Unreleased]\n\n- first entry\n\n## [0.1.0] - 2026-01-01\n\n- old entry\n"
RELEASED = "# Changelog\n\n## [0.2.0] - 2026-02-01\n\n- first entry\n\n## [0.1.0] - 2026-01-01\n\n- old entry\n"


class CheckChangelogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("CHANGELOG.md", UNRELEASED)
        self.write(".claude-plugin/plugin.json", json.dumps({"version": "0.1.0"}))
        self.write("skills/a.md", "a\n")
        self.commit("base")

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True
        ).stdout

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def run_check(self, override=""):
        return check_changelog.check(self.root, "main", "HEAD", override)

    def test_edit_under_unreleased_passes(self):
        self.git("switch", "-q", "-c", "feat")
        self.write("CHANGELOG.md", UNRELEASED.replace("- first entry", "- first entry\n- second"))
        self.write("skills/a.md", "b\n")
        self.commit("feat")
        self.assertEqual(self.run_check()[0], 0)

    def test_released_section_edit_fails(self):
        self.git("switch", "-q", "-c", "fix")
        self.write("CHANGELOG.md", UNRELEASED.replace("- old entry", "- changed"))
        self.commit("fix")
        code, lines = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("released section [0.1.0] differs", lines[0])

    def test_shipped_change_without_entry_fails(self):
        self.git("switch", "-q", "-c", "feat")
        self.write("skills/a.md", "changed\n")
        self.commit("feat")
        code, lines = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("skills/a.md", lines[0])

    def test_unshipped_change_without_entry_passes(self):
        self.git("switch", "-q", "-c", "docs")
        self.write("docs/x.md", "x\n")
        self.write("skills/tests/t.py", "t\n")
        self.commit("docs")
        self.assertEqual(self.run_check()[0], 0)

    def test_override_passes_and_is_reported(self):
        self.git("switch", "-q", "-c", "fix")
        self.write("CHANGELOG.md", UNRELEASED.replace("- old entry", "- changed"))
        self.commit("fix")
        code, lines = self.run_check("Changelog-override: fixing a typo")
        self.assertEqual(code, 0)
        self.assertIn("OVERRIDDEN", lines[0])
        self.assertIn("fixing a typo", lines[-1])

    def test_release_pull_request_is_exempt(self):
        self.git("switch", "-q", "-c", "release")
        self.write("CHANGELOG.md", RELEASED)
        self.write(".claude-plugin/plugin.json", json.dumps({"version": "0.2.0"}))
        self.commit("chore(release): 0.2.0")
        code, lines = self.run_check()
        self.assertEqual(code, 0)
        self.assertIn("release pull request", lines[0])

    def test_incident_entry_merged_under_a_released_heading(self):
        """A branch cut before a release, then main merged in after the rename."""
        self.git("switch", "-q", "-c", "feat")
        self.write("CHANGELOG.md", UNRELEASED.replace("- first entry", "- first entry\n- late"))
        self.commit("feat")
        self.git("switch", "-q", "main")
        self.write("CHANGELOG.md", RELEASED)
        self.write(".claude-plugin/plugin.json", json.dumps({"version": "0.2.0"}))
        self.commit("chore(release): 0.2.0")
        self.git("switch", "-q", "feat")
        # The textual merge puts the late entry under the renamed heading.
        self.git("merge", "-q", "main", "--no-edit", "-X", "ours")
        self.assertIn("- late", (self.root / "CHANGELOG.md").read_text())
        code, lines = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("released section [0.2.0] differs", lines[0])


if __name__ == "__main__":
    unittest.main()

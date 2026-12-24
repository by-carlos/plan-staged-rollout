"""Tests for a draft's kind (build, spike or decide) and its open choices
(issue 519). `check_draft` is pure: no network, no tracker.

Run from the repo root:

    python -m unittest discover -s tickets/scripts/tests -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import ticket_core as core


def draft(title: str, **notes) -> dict:
    return {"title": title, "draft_notes": notes}


class KindRules(unittest.TestCase):
    def errors(self, title: str, **notes) -> list[str]:
        errors, _ = core.check_draft({}, draft(title, **notes))
        return [e for e in errors if e.startswith(("title", "draft_notes.kind",
                                                   "draft_notes.open_choices"))]

    def test_build_without_tag_passes(self):
        self.assertEqual(self.errors("Add the export button", kind="build"), [])

    def test_spike_needs_its_tag(self):
        self.assertTrue(self.errors("Try whether the cache helps", kind="spike"))
        self.assertEqual(self.errors("[Spike] Try whether the cache helps", kind="spike"), [])

    def test_decide_needs_its_tag(self):
        self.assertTrue(self.errors("Should we split the cache", kind="decide"))
        self.assertEqual(self.errors("[Decide] Should we split the cache", kind="decide"), [])

    def test_build_refuses_a_spike_or_decide_tag(self):
        self.assertTrue(self.errors("[Spike] Add the export", kind="build"))
        self.assertTrue(self.errors("[Decide] Add the export", kind="build"))

    def test_unknown_kind_is_refused(self):
        self.assertTrue(self.errors("Add the export", kind="design"))

    def test_build_with_open_choice_is_refused(self):
        found = self.errors("Add the export", kind="build",
                            open_choices=["CSV or JSON output"])
        self.assertEqual(len(found), 1)
        self.assertIn("build ticket cannot carry an open choice", found[0])

    def test_spike_and_decide_may_carry_open_choices(self):
        self.assertEqual(self.errors("[Spike] Compare the two stores", kind="spike",
                                     open_choices=["which store"]), [])
        self.assertEqual(self.errors("[Decide] Pick the store", kind="decide",
                                     open_choices=["which store"]), [])

    def test_open_choice_without_kind_needs_a_kind(self):
        self.assertTrue(self.errors("Add the export", open_choices=["CSV or JSON"]))

    def test_no_kind_and_no_tag_still_passes(self):
        # Drafts written before the kind existed keep working.
        self.assertEqual(self.errors("Add the export"), [])

    def test_no_kind_with_a_tag_is_refused(self):
        self.assertTrue(self.errors("[Spike] Try the cache"))

    def test_open_choices_must_be_strings(self):
        self.assertTrue(self.errors("[Decide] Pick it", kind="decide", open_choices=[""]))


class FullCheck(unittest.TestCase):
    def test_check_draft_reports_the_kind_error(self):
        errors, _ = core.check_draft({}, draft("Add the export", kind="build",
                                               open_choices=["CSV or JSON"]))
        self.assertTrue(any("build ticket cannot carry an open choice" in e for e in errors))


if __name__ == "__main__":
    unittest.main()

"""Script tests for the `tally` line of a multi-issue create-issue run.

The single-draft cases live in tickets/tests/test_effortlog.py. No network.
Run from anywhere:

    python3 -m unittest discover -s skills/staged-rollout/tests -v
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import effortlog

DRAFT = {"tracker": "github", "target": {"repo": "owner/repo"}, "title": "t"}


class BatchTallyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.log = self.root / "effort.ndjson"

    def folder(self, name: str, files: dict) -> str:
        work = self.root / name
        work.mkdir()
        for filename, data in files.items():
            (work / filename).write_text(json.dumps(data), encoding="utf-8")
        return str(work)

    def tally(self, folders: list[str], *extra: str) -> int:
        work = [arg for folder in folders for arg in ("--work", folder)]
        with mock.patch.dict(os.environ, {"CLAUDE_EFFORT_LOG": str(self.log)}), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return effortlog.main(["tally", *work, *extra])

    def test_three_ticket_run_writes_one_line_with_every_key(self):
        review = {
            "questions": [{"severity": "blocker"}, {"severity": "gap"}],
            "nits": [{"severity": "nit"}],
            "blockers": 1,
            "gaps_dropped": [{"severity": "gap"}],
        }
        folders = [
            self.folder("t1", {"draft.json": DRAFT, "review-filtered.json": review}),
            self.folder("t2", {"draft.json": DRAFT, "review-filtered.json": review}),
            self.folder("t3", {"draft.json": DRAFT, "review-skipped.json": {"reason": "typo"}}),
        ]
        code = self.tally(folders, "--gate", "posted", "--ticket", "201", "--ticket", "202", "--ticket", "203")
        self.assertEqual(code, 0)
        (line,) = self.log.read_text(encoding="utf-8").splitlines()
        row = json.loads(line)
        self.assertEqual(row["ticket"], "201, 202, 203")
        self.assertEqual(row["project"], "owner/repo")
        self.assertEqual(row["gate"], "posted")
        self.assertEqual(row["review"], "ran")
        self.assertEqual(row["skip_reason"], "typo")
        self.assertEqual(row["blockers"], 2)
        self.assertEqual(row["gaps"], 2)
        self.assertEqual(row["questions_asked"], 4)
        self.assertEqual(row["nits_applied"], 2)
        self.assertEqual(row["gaps_dropped"], 2)
        self.assertTrue(row["changed_text"])

    def test_distinct_projects_and_skip_reasons_are_each_listed_once(self):
        other = {"tracker": "github", "target": {"repo": "owner/other"}}
        folders = [
            self.folder("t1", {"draft.json": DRAFT, "review-skipped.json": {"reason": "typo"}}),
            self.folder("t2", {"draft.json": other, "review-skipped.json": {"reason": "typo"}}),
            self.folder("t3", {"draft.json": DRAFT, "review-skipped.json": {"reason": "bump"}}),
        ]
        self.tally(folders, "--gate", "not-posted")
        row = json.loads(self.log.read_text(encoding="utf-8"))
        self.assertEqual(row["project"], "owner/repo, owner/other")
        self.assertEqual(row["skip_reason"], "typo; bump")
        self.assertEqual(row["review"], "skipped")
        self.assertEqual(row["ticket"], "not posted")
        self.assertFalse(row["changed_text"])

    def test_one_unreadable_folder_writes_no_partial_line(self):
        good = self.folder("t1", {"draft.json": DRAFT})
        bad = self.folder("t2", {})
        (Path(bad) / "draft.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(self.tally([good, bad], "--gate", "posted"), 2)
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()

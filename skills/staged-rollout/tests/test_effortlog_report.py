"""Script tests for effortlog.py's read-only `report` subcommand.

No network. Run from anywhere:

    python3 -m unittest discover -s skills/staged-rollout/tests -v
"""

from __future__ import annotations

import contextlib
import hashlib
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


def run_row(**fields) -> dict:
    row = {
        "ts": "2026-12-01T10:00:00+00:00",
        "source": "work-issue",
        "repo": "owner/repo",
        "target": "1",
        "estimated_tier": "sonnet-high",
        "actual_effort": "high",
        "board": {"Size": "M", "Priority": "P2"},
        "active_minutes": 10,
        "operator_messages": 2,
        "dialogs": 1,
        "tokens": {"in": 100, "out": 50, "cache_read": 800, "cache_write": 50},
        "outcome": "merged",
    }
    row.update(fields)
    return row


FIXTURE = [
    run_row(target="1"),
    run_row(target="2", active_minutes=30, outcome="pr-open", operator_messages=4, dialogs=3),
    run_row(target="3", actual_effort="medium", estimated_tier="opus-med",
            board={"Size": "S", "Priority": "P1"}, active_minutes=5),
    # Logged before #404: no effort, board, active minutes or counts.
    {"ts": "2026-11-01T10:00:00+00:00", "source": "work-issue", "target": "4",
     "estimated_tier": "sonnet-high", "outcome": "abandoned", "tokens": None},
    # Other sources share the log and are not work-issue runs.
    {"ts": "2026-12-02T10:00:00+00:00", "source": "create-issue", "ticket": "9"},
    {"ts": "2026-12-02T10:00:00+00:00", "source": "stage-run", "actual_effort": "high"},
]


class ReportTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.log = Path(self._tmp.name) / "effort.ndjson"
        lines = [json.dumps(row) for row in FIXTURE] + ["not json"]
        self.log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def report(self, *extra: str, env: dict | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env or {}, clear=False), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = effortlog.main(["report", *extra])
        return code, out.getvalue(), err.getvalue()

    @staticmethod
    def section(text: str, title: str) -> list[str]:
        """The table lines under `## <title>`, up to the next section."""
        lines = text.splitlines()
        start = lines.index(f"## {title}") + 1
        body = []
        for line in lines[start:]:
            if line.startswith("## "):
                break
            body.append(line)
        return [line for line in body if line.startswith("| ") and not line.startswith("| group")]

    @staticmethod
    def cells(line: str) -> list[str]:
        return [cell.strip() for cell in line.strip("|").split("|")]

    def group(self, text: str, title: str, name: str) -> list[str]:
        for line in self.section(text, title):
            cells = self.cells(line)
            if cells[0] == name:
                return cells
        self.fail(f"no group {name!r} under {title!r}")

    def test_groups_by_effort_tier_with_estimated_beside_it(self):
        code, out, _ = self.report("--log", str(self.log))
        self.assertEqual(code, 0)
        self.assertIn("4 work-issue row(s) of 6 in the log.", out)
        self.assertIn("1 unreadable line(s) skipped.", out)
        high = self.group(out, "Effort tier (actual_effort)", "high")
        # group, rows, estimated, outcomes, active total, active median, tokens, messages, dialogs
        self.assertEqual(high, ["high", "2", "sonnet-high 2", "merged 1, pr-open 1",
                                "40", "20", "2000", "6", "4"])
        medium = self.group(out, "Effort tier (actual_effort)", "medium")
        self.assertEqual(medium[:3], ["medium", "1", "opus-med 1"])

    def test_groups_by_every_board_field_found(self):
        _, out, _ = self.report("--log", str(self.log))
        self.assertIn("## Board: Priority", out)
        self.assertIn("## Board: Size", out)
        size_m = self.group(out, "Board: Size", "M")
        self.assertEqual(size_m[1], "2")
        size_s = self.group(out, "Board: Size", "S")
        self.assertEqual(size_s[:2], ["S", "1"])

    def test_a_board_field_name_comes_from_the_rows(self):
        self.log.write_text(json.dumps(run_row(board={"Story points": 5})) + "\n", encoding="utf-8")
        _, out, _ = self.report("--log", str(self.log))
        self.assertEqual(self.group(out, "Board: Story points", "5")[1], "1")
        self.assertNotIn("Board: Size", out)

    def test_a_row_missing_the_field_joins_unlogged_last(self):
        _, out, _ = self.report("--log", str(self.log))
        tier = self.section(out, "Effort tier (actual_effort)")
        self.assertEqual(self.cells(tier[-1])[0], "unlogged")
        unlogged = self.cells(tier[-1])
        self.assertEqual(unlogged[:4], ["unlogged", "1", "sonnet-high 1", "abandoned 1"])
        # Nothing to add up: the metrics read "-", not 0.
        self.assertEqual(unlogged[4:], ["-", "-", "-", "-", "-"])
        self.assertEqual(self.group(out, "Board: Size", "unlogged")[1], "1")

    def test_min_rows_leaves_out_smaller_groups(self):
        _, out, _ = self.report("--log", str(self.log), "--min-rows", "2")
        names = [self.cells(line)[0] for line in self.section(out, "Effort tier (actual_effort)")]
        self.assertEqual(names, ["high"])
        self.assertIn("2 group(s) with fewer than 2 rows left out.", out)

    def test_without_min_rows_every_group_shows(self):
        _, out, _ = self.report("--log", str(self.log))
        names = [self.cells(line)[0] for line in self.section(out, "Effort tier (actual_effort)")]
        self.assertEqual(names, ["high", "medium", "unlogged"])
        self.assertNotIn("left out", out)

    def test_min_rows_below_one_is_refused(self):
        code, _, err = self.report("--log", str(self.log), "--min-rows", "0")
        self.assertEqual(code, 2)
        self.assertIn("--min-rows", err)

    def test_the_log_is_byte_identical_after_a_run(self):
        before = hashlib.sha256(self.log.read_bytes()).hexdigest()
        stamp = self.log.stat().st_mtime_ns
        self.report("--log", str(self.log), "--min-rows", "1")
        self.assertEqual(hashlib.sha256(self.log.read_bytes()).hexdigest(), before)
        self.assertEqual(self.log.stat().st_mtime_ns, stamp)

    def test_defaults_to_claude_effort_log(self):
        code, out, _ = self.report(env={"CLAUDE_EFFORT_LOG": str(self.log)})
        self.assertEqual(code, 0)
        self.assertIn("## Effort tier (actual_effort)", out)

    def test_no_log_named_fails(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            code, _, err = self.report()
        self.assertEqual(code, 2)
        self.assertIn("CLAUDE_EFFORT_LOG", err)

    def test_a_missing_log_fails(self):
        code, _, err = self.report("--log", str(self.log.with_name("absent.ndjson")))
        self.assertEqual(code, 2)
        self.assertIn("could not read", err)

    def test_a_log_with_no_work_issue_rows_says_so(self):
        self.log.write_text(json.dumps({"source": "create-issue"}) + "\n", encoding="utf-8")
        code, out, _ = self.report("--log", str(self.log))
        self.assertEqual(code, 0)
        self.assertIn("0 work-issue row(s) of 1 in the log.", out)
        self.assertNotIn("## ", out)


if __name__ == "__main__":
    unittest.main()

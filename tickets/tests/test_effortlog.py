"""Script tests for effortlog.py's create-issue `tally` subcommand and the
work-issue `log` row.

The script lives under skills/staged-rollout, but these tests sit here so the
CI step that already runs tickets/tests covers them. No network. Run from
anywhere:

    python -m unittest discover -s tickets/tests -v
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

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "skills" / "staged-rollout" / "scripts"))

import effortlog

FILTERED = {
    "questions": [
        {"check": "guarded-field", "severity": "blocker", "question": "q1"},
        {"check": "scope", "severity": "gap", "question": "q2"},
        {"check": "links", "severity": "gap", "question": "q3"},
    ],
    "nits": [{"check": "title", "severity": "nit"}],
    "blockers": 1,
    "gaps_dropped": [{"check": "x", "severity": "gap"}, {"check": "y", "severity": "gap"}],
    "errors": [],
}
GITHUB_DRAFT = {"tracker": "github", "target": {"repo": "owner/repo"}, "title": "t"}
JIRA_DRAFT = {"tracker": "jira", "target": {"site": "acme.atlassian.net", "project": "WID"}, "title": "t"}


class TallyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.work = Path(self._tmp.name) / "work"
        self.work.mkdir()
        self.log = Path(self._tmp.name) / "logs" / "effort.ndjson"

    def write(self, name: str, data: dict) -> None:
        (self.work / name).write_text(json.dumps(data), encoding="utf-8")

    def tally(self, *extra: str, log: str | None = None) -> tuple[int, str, str]:
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_EFFORT_LOG"}
        if log is not None:
            env["CLAUDE_EFFORT_LOG"] = log
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = effortlog.main(["tally", "--work", str(self.work), *extra])
        return code, out.getvalue(), err.getvalue()

    def rows(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def test_unset_writes_nothing(self):
        self.write("draft.json", GITHUB_DRAFT)
        self.write("review-filtered.json", FILTERED)
        code, out, _ = self.tally("--gate", "posted")
        self.assertEqual(code, 0)
        self.assertIn("nothing logged", out)
        self.assertFalse(self.log.parent.exists())
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["draft.json", "review-filtered.json"])

    def test_empty_value_counts_as_unset(self):
        self.write("draft.json", GITHUB_DRAFT)
        code, _, _ = self.tally("--gate", "posted", log="")
        self.assertEqual(code, 0)
        self.assertFalse(self.log.exists())

    def test_set_appends_one_row_with_every_field(self):
        self.write("draft.json", GITHUB_DRAFT)
        self.write("review-filtered.json", FILTERED)
        code, _, _ = self.tally("--gate", "posted", "--ticket", "205", log=str(self.log))
        self.assertEqual(code, 0)
        (row,) = self.rows()
        self.assertEqual(row["source"], "create-issue")
        self.assertEqual(row["project"], "owner/repo")
        self.assertEqual(row["ticket"], "205")
        self.assertEqual(row["review"], "ran")
        self.assertIsNone(row["skip_reason"])
        self.assertEqual(row["blockers"], 1)
        self.assertEqual(row["gaps"], 2)
        self.assertEqual(row["questions_asked"], 3)
        self.assertEqual(row["nits_applied"], 1)
        self.assertEqual(row["gaps_dropped"], 2)
        self.assertEqual(row["gate"], "posted")
        self.assertTrue(row["changed_text"])
        self.assertIn("ts", row)
        self.assertIn("session_id", row)

    def test_asked_counts_the_questions_left_after_settling(self):
        self.write("draft.json", GITHUB_DRAFT)
        self.write("review-filtered.json", FILTERED)
        self.tally("--gate", "posted", "--asked", "0", log=str(self.log))
        self.tally("--gate", "posted", "--asked", "2", log=str(self.log))
        self.assertEqual([r["questions_asked"] for r in self.rows()], [0, 2])
        self.assertEqual([r["gaps"] for r in self.rows()], [2, 2])  # what the review raised

    def test_rows_append(self):
        self.write("draft.json", GITHUB_DRAFT)
        self.tally("--gate", "posted", log=str(self.log))
        self.tally("--gate", "not-posted", log=str(self.log))
        self.assertEqual([r["gate"] for r in self.rows()], ["posted", "not-posted"])

    def test_not_posted_has_no_ticket(self):
        self.write("draft.json", GITHUB_DRAFT)
        self.write("review-filtered.json", FILTERED)
        self.tally("--gate", "not-posted", log=str(self.log))
        self.assertEqual(self.rows()[0]["ticket"], "not posted")

    def test_skipped_review(self):
        self.write("draft.json", JIRA_DRAFT)
        self.write("review-skipped.json", {"reason": "trivial typo fix"})
        self.tally("--gate", "edited-first", log=str(self.log))
        (row,) = self.rows()
        self.assertEqual(row["review"], "skipped")
        self.assertEqual(row["skip_reason"], "trivial typo fix")
        self.assertEqual(row["project"], "acme.atlassian.net/WID")
        self.assertEqual(row["questions_asked"], 0)
        self.assertEqual(row["gate"], "edited-first")
        self.assertFalse(row["changed_text"])

    def test_changed_text_rules(self):
        self.write("draft.json", GITHUB_DRAFT)
        no_nits = dict(FILTERED, nits=[])
        self.write("review-filtered.json", no_nits)
        self.tally("--gate", "posted", log=str(self.log))
        self.tally("--gate", "posted", "--answers-edited", log=str(self.log))
        self.write("review-filtered.json", FILTERED)
        self.tally("--gate", "posted", log=str(self.log))
        self.assertEqual([r["changed_text"] for r in self.rows()], [False, True, True])

    def test_failure_is_one_line_and_never_raises(self):
        self.write("draft.json", GITHUB_DRAFT)
        (self.work / "review-filtered.json").write_text("{not json", encoding="utf-8")
        code, _, err = self.tally("--gate", "posted", log=str(self.log))
        self.assertEqual(code, 2)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertFalse(self.log.exists())

    def test_unwritable_destination_is_one_line(self):
        self.write("draft.json", GITHUB_DRAFT)
        blocker = Path(self._tmp.name) / "file"
        blocker.write_text("x", encoding="utf-8")
        code, _, err = self.tally("--gate", "posted", log=str(blocker / "sub" / "log.ndjson"))
        self.assertEqual(code, 2)
        self.assertEqual(len(err.strip().splitlines()), 1)

    def test_bad_gate_is_rejected(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.tally("--gate", "maybe", log=str(self.log))


def _row(kind, stamp, **extra):
    return {"type": kind, "timestamp": stamp, **extra}


HUMAN = {"kind": "human"}
USAGE = {"input_tokens": 1, "output_tokens": 10}
ASK = {"type": "tool_use", "id": "ask-1", "name": "AskUserQuestion", "input": {}}

# A run with a 60-minute idle wait: 65 minutes wall-clock, 10 minutes active
# (gaps 5+1+54+60+30+30 s, the 60-minute wait capped at 300 s, then 60+60 s),
# two operator messages and two dialogs (the first streamed twice).
TRANSCRIPT = [
    _row("user", "2026-12-01T10:00:00Z", origin=HUMAN, message={"role": "user", "content": "Work issue 7"}),
    _row("assistant", "2026-12-01T10:00:05Z", message={"id": "m1", "usage": USAGE, "content": [ASK]}),
    _row("assistant", "2026-12-01T10:00:06Z", message={"id": "m1", "usage": USAGE, "content": [ASK]}),
    _row("user", "2026-12-01T10:01:00Z", toolUseResult={"answers": {}},
         message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "ask-1"}]}),
    _row("assistant", "2026-12-01T10:02:00Z", message={"id": "m2", "usage": USAGE, "content": []}),
    _row("user", "2026-12-01T10:02:30Z", isMeta=True,
         message={"role": "user", "content": [{"type": "text", "text": "Base directory for this skill"}]}),
    _row("user", "2026-12-01T10:03:00Z", origin={"kind": "task-notification"},
         message={"role": "user", "content": "<task-notification>done</task-notification>"}),
    _row("user", "2026-12-01T11:03:00Z", origin=HUMAN,
         message={"role": "user", "content": [{"type": "text", "text": "yes, merge"}]}),
    _row("assistant", "2026-12-01T11:04:00Z", message={"id": "m3", "usage": USAGE, "content": [
        {"type": "tool_use", "id": "ask-2", "name": "AskUserQuestion", "input": {}}]}),
    _row("user", "2026-12-01T11:05:00Z", isCompactSummary=True,
         message={"role": "user", "content": "This session is being continued"}),
]


class LogTest(unittest.TestCase):
    SID = "sess-404"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.log = self.home / "effort.ndjson"
        self.transcript(TRANSCRIPT)

    def transcript(self, rows: list[dict]) -> Path:
        folder = self.home / ".claude" / "projects" / "demo"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self.SID}.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        return path

    def log_run(self, *extra: str, effort_env: str | None = "low") -> int:
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_EFFORT_LOG", "CLAUDE_EFFORT")}
        env.update({"CLAUDE_EFFORT_LOG": str(self.log), "CLAUDE_CODE_SESSION_ID": self.SID})
        if effort_env is not None:
            env["CLAUDE_EFFORT"] = effort_env
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch("pathlib.Path.home", return_value=self.home), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return effortlog.main(["log", "--source", "work-issue", "--target", "7", *extra])

    def row(self) -> dict:
        (row,) = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        return row

    def test_board_round_trips_with_any_field_names(self):
        code = self.log_run("--board-field", "Story points=3", "--board-field", "Tshirt=M",
                            "--board-field", "Note=a=b", "--board-field", "Blank=")
        self.assertEqual(code, 0)
        self.assertEqual(self.row()["board"], {"Story points": "3", "Tshirt": "M", "Note": "a=b", "Blank": ""})

    def test_no_board_field_leaves_board_empty(self):
        self.log_run()
        self.assertIsNone(self.row()["board"])

    def test_malformed_board_field_is_rejected(self):
        for bad in ("Size", "=M"):
            with self.subTest(bad=bad), self.assertRaises(SystemExit) as caught:
                self.log_run("--board-field", bad)
            self.assertEqual(caught.exception.code, 2)
        self.assertFalse(self.log.exists())

    def test_effort_flag_wins_over_environment(self):
        self.log_run("--effort", "high", effort_env="low")
        self.assertEqual(self.row()["actual_effort"], "high")

    def test_effort_falls_back_to_environment(self):
        self.log_run(effort_env="medium")
        self.assertEqual(self.row()["actual_effort"], "medium")

    def test_active_minutes_drop_the_long_wait(self):
        self.log_run()
        row = self.row()
        self.assertEqual(row["elapsed_minutes"], 65)
        self.assertEqual(row["active_minutes"], 10)
        self.assertLess(row["active_minutes"], row["elapsed_minutes"])

    def test_operator_messages_and_dialogs_match_the_fixture(self):
        self.log_run()
        row = self.row()
        self.assertEqual((row["operator_messages"], row["dialogs"]), (2, 2))

    def test_existing_keys_are_kept(self):
        self.log_run("--estimated-tier", "sonnet-high", "--outcome", "merged")
        row = self.row()
        for key in ("ts", "source", "repo", "target", "estimated_tier", "actual_model", "actual_effort",
                    "size", "estimate", "elapsed_minutes", "tokens", "context_tokens", "subagent_tokens",
                    "tripped", "attended", "outcome", "note", "session_id"):
            self.assertIn(key, row)
        self.assertEqual((row["estimated_tier"], row["outcome"]), ("sonnet-high", "merged"))
        self.assertEqual(row["tokens"]["out"], 30)  # m1, m2, m3; m1 streamed twice counts once

    def test_unset_log_writes_nothing(self):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_EFFORT_LOG"}
        with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(io.StringIO()):
            code = effortlog.main(["log", "--source", "work-issue", "--board-field", "Size=M"])
        self.assertEqual(code, 0)
        self.assertFalse(self.log.exists())

    def test_transcript_without_origin_falls_back_to_text_shape(self):
        rows = [dict(r) for r in TRANSCRIPT if r["type"] == "user" or r["type"] == "assistant"]
        for r in rows:
            r.pop("origin", None)
        rows.insert(1, _row("user", "2026-12-01T10:00:01Z",
                            message={"role": "user", "content": "<command-message>work-issue</command-message>"}))
        rows.insert(2, _row("user", "2026-12-01T10:00:02Z",
                            message={"role": "user", "content": [{"type": "text", "text": "[Request interrupted by user]"}]}))
        rows.insert(3, _row("user", "2026-12-01T10:00:03Z",
                            message={"role": "user", "content": "<command-name>/compact</command-name>"}))
        got = effortlog.read_activity(self.transcript(rows))
        # "Work issue 7", the typed skill command and "yes, merge"; the task
        # notification, interruption and /compact do not count.
        self.assertEqual(got["operator_messages"], 3)
        self.assertEqual(got["dialogs"], 2)


if __name__ == "__main__":
    unittest.main()

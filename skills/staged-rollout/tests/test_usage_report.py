"""Script tests for usage_report.py, run on the made-up logs in
`fixtures/usage-home/` (regenerate them with its `make_fixtures.py`).

No network. Run from anywhere:

    python3 -m unittest discover -s skills/staged-rollout/tests -v
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import usage_report  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "usage-home"
SESSION_IDS = [f"{d * 8}-{d * 4}-4{d * 3}-8{d * 3}-{d * 12}" for d in "1234567"]
SECRETS = ("SECRET", "/home/", "alpha", "beta", "brave-otter", "fixture-market/", ".jsonl")


def run(home: Path, out: Path, *extra: str) -> tuple[int, dict | None]:
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
        code = usage_report.main(["--home", str(home), "--out-dir", str(out), *extra])
    return code, (json.loads(stdout.getvalue()) if code == 0 else None)


class UsageReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.home = cls.tmp / "home"
        shutil.copytree(FIXTURE, cls.home)
        plugin = cls.home / ".claude" / "plugins" / "cache" / "fixture-market" / "plan-staged-rollout" / "0.25.3"
        (cls.home / ".claude" / "plugins" / "installed_plugins.json").write_text(json.dumps({
            "version": 2, "plugins": {"plan-staged-rollout@fixture-market": [
                {"scope": "user", "installPath": str(plugin), "version": "0.25.3"}]}}), encoding="utf-8")
        cls.code, cls.summary = run(cls.home, cls.tmp / "out")
        cls.markdown = (cls.tmp / "out" / "usage-report.md").read_text(encoding="utf-8")
        cls.raw = (cls.tmp / "out" / "usage-report.json").read_text(encoding="utf-8")
        cls.report = json.loads(cls.raw)
        cls.rows = {(r["kind"], r["launch"]): r for r in cls.report["session_rows"]}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_writes_both_files_and_a_summary(self):
        self.assertEqual(self.code, 0)
        self.assertEqual(self.summary["sessions"], 7)
        self.assertEqual(self.summary["plugin_sessions"], 5)
        self.assertEqual(self.report["report_version"], usage_report.REPORT_VERSION)

    def test_kinds(self):
        kinds = {k: v["sessions"] for k, v in self.report["by_kind"].items()}
        self.assertEqual(kinds, {"planning": 1, "stage": 3, "runner": 1, "close": 0, "other": 0, "baseline": 2})

    def test_runner_link(self):
        self.assertEqual(self.report["stage_launch"], {"by hand": 1, "runner, linked": 2})
        [runner] = self.report["runners"]
        self.assertEqual(runner["stages_launched"], 2)
        launched = [r for r in self.report["session_rows"] if r["runner"] == runner["runner"]]
        self.assertEqual(len(launched), 2)
        self.assertEqual(runner["stage_tokens"], sum(r["total_tokens"] for r in launched))

    def test_tokens_count_each_message_once(self):
        # The launched stage's first message is streamed over three rows.
        stage = next(r for r in self.report["session_rows"] if r["launch"] == "runner, linked")
        self.assertEqual(stage["tokens"], {"in": 15, "out": 400, "cache_read": 8000, "cache_write": 2400})
        self.assertEqual(stage["requests"], 2)
        self.assertEqual(stage["first_context"], 5010)
        self.assertEqual(stage["peak_context"], 5405)

    def test_subagent_tokens(self):
        planning = self.rows[("planning", None)]
        self.assertEqual(planning["subagents"], 1)
        self.assertEqual(planning["subagent_tokens"], 1111)

    def test_question_source(self):
        self.assertEqual(self.report["questions_by_source"], {
            "plan-staged-rollout:stage-run": 1,
            "no skill or plugin (output style Fixture active)": 1,
            "fixture-tools:helper": 1,
        })
        self.assertEqual(self.report["questions_source_method"],
                         {"attribution field": 2, "last skill or command invoked": 1})
        self.assertEqual(self.report["questions_by_category"], {"merge": 1, "go-ahead or confirm": 1, "other": 1})

    def test_hook_denial(self):
        self.assertEqual(self.report["denials_by_group"], {"hook": 1})
        [hook] = self.report["hooks"]
        self.assertTrue(hook["hook"].startswith("PreToolUse:Bash #"))
        self.assertEqual((hook["denials"], hook["retries"], hook["unresolved"]), (1, 1, 0))
        self.assertEqual(hook["defined_by"], ["plugin plan-staged-rollout", "user settings"])
        self.assertEqual(hook["by_kind"], {"stage": 1})

    def test_go_ahead_and_operator_messages(self):
        hand = self.rows[("stage", "by hand")]
        self.assertEqual((hand["operator_messages"], hand["go_ahead"], hand["questions"]), (2, 1, 1))

    def test_missing_fields_are_unmeasured(self):
        old = next(r for r in self.report["session_rows"] if r["kind"] == "baseline" and r["tokens"] is None)
        self.assertIsNone(old["denials"])
        self.assertIsNone(old["total_tokens"])
        self.assertEqual(self.report["coverage"]["permission"], 6)
        self.assertIn("unmeasured", self.markdown)

    def test_bookkeeping(self):
        planning = self.report["by_kind"]["planning"]
        self.assertEqual(planning["plan_call_share"], 0.5)
        self.assertEqual(self.rows[("planning", None)]["bookkeeping_tokens"], 6210)

    def test_version_and_inventory(self):
        self.assertEqual({r["version"] for r in self.report["session_rows"] if r["kind"] != "baseline"}, {"0.25.3"})
        env = self.report["environment"]
        self.assertEqual([p["name"] for p in env["plugins"]], ["plan-staged-rollout"])
        self.assertTrue(env["plugins"][0]["enabled"])
        self.assertEqual({m["name"] for m in env["mcp_servers"]}, {"fixture-docs", "fixture-search"})
        self.assertEqual(env["settings"]["cleanupPeriodDays"], 30)
        self.assertEqual(env["memory_files"], 1)

    def test_first_turn_breakdown(self):
        breakdown = self.report["first_turn_tokens_estimated"]
        self.assertEqual(breakdown["skill listing"], 500)
        self.assertEqual(breakdown["memory"], 100)
        self.assertEqual(breakdown["CLAUDE.md"], 500)
        self.assertIn("remainder (not attributed)", breakdown)

    def test_projects_are_labels(self):
        self.assertEqual(self.report["projects"], {"P1": {"sessions": 5, "plugin_sessions": 5},
                                                   "P2": {"sessions": 2, "plugin_sessions": 0}})

    def test_no_paths_quotes_or_project_names(self):
        for text in (self.markdown, self.raw):
            for secret in SECRETS + tuple(SESSION_IDS):
                self.assertNotIn(secret, text)

    def test_same_input_same_output(self):
        code, _ = run(self.home, self.tmp / "again")
        self.assertEqual(code, 0)
        for name in ("usage-report.md", "usage-report.json"):
            self.assertEqual((self.tmp / "out" / name).read_bytes(), (self.tmp / "again" / name).read_bytes())

    def test_since_filters_sessions(self):
        code, summary = run(self.home, self.tmp / "since", "--since", "2026-12-03")
        self.assertEqual(code, 0)
        self.assertEqual(summary["sessions"], 2)

    def test_privacy_guard(self):
        sessions = [{"dir": "-home-dev-work-alpha", "sid": SESSION_IDS[0], "cwds": {"/srv/x/alpha"}}]
        self.assertTrue(usage_report.privacy_problems("see /home/dev", []))
        self.assertTrue(usage_report.privacy_problems("in /srv/x/alpha it", sessions))
        self.assertEqual(usage_report.privacy_problems("P1 used 10 tokens", sessions), [])

    def test_no_logs_is_an_error(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        code, _ = run(empty, self.tmp / "none")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()

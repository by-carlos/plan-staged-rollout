"""Scripted check for the allow-list launch and queued posts under `run: to-end`.

A `run: to-end` stage session is launched on an allow list -- `dontAsk`, an
explicit `--allowedTools` list and a strict, empty MCP configuration -- and
its ticket adapters queue every write but the `on_start` status under the run
marker. What `gh` itself may do is test_gh_proxy.py's subject.
The driver moves what was queued into the run's queue file, refusing any item
that targets something other than the plan's own issues and PRs, or that
carries a token format. Without the flag the launch arguments are untouched.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_allow_list*.py' -v
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "staged-rollout" / "scripts"
TICKETS = ROOT / "tickets" / "scripts"


def load(name, folder):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prl = load("plan_run_local", SCRIPTS)
gha = load("github_adapter", TICKETS)

STAGE = {"id": "S2", "model": "sonnet", "effort": "low", "gate": "auto"}
# Built from parts, so no token-shaped string sits in the repository.
FAKE_TOKEN = "gh" + "p_" + "A1b2C3d4" * 5


def flag_values(cmd, flag):
    """The values that follow `flag` in a command, up to the next `--` flag."""
    i = cmd.index(flag) + 1
    out = []
    while i < len(cmd) and not cmd[i].startswith("--"):
        out.append(cmd[i])
        i += 1
    return out


class LaunchArguments(unittest.TestCase):
    def test_allow_list_present_under_the_flag(self):
        conf = prl.to_end_conf(prl.settings({}))
        cmd = prl.stage_command(["claude"], STAGE, conf)
        self.assertEqual(flag_values(cmd, "--permission-mode"), ["dontAsk"])
        self.assertEqual(flag_values(cmd, "--allowedTools"), list(prl.ALLOWED_TOOLS))
        self.assertIn("--strict-mcp-config", cmd)
        self.assertEqual(flag_values(cmd, "--mcp-config"), [prl.EMPTY_MCP])
        self.assertEqual(json.loads(prl.EMPTY_MCP), {"mcpServers": {}})
        # no settings file adds its own allow rules; the plugin comes by its folder
        self.assertEqual(flag_values(cmd, "--setting-sources"), [""])
        self.assertEqual(flag_values(cmd, "--plugin-dir"), [str(prl.PLUGIN_ROOT)])
        self.assertTrue((prl.PLUGIN_ROOT / ".claude-plugin" / "plugin.json").is_file())
        print("\nunder run: to-end:", " ".join(cmd[cmd.index("--permission-mode"):]))

    def test_allow_list_overrides_the_mode_setting(self):
        conf = prl.to_end_conf(prl.settings({"CLAUDE_STAGE_PERMISSION_MODE": "auto"}))
        cmd = prl.stage_command(["claude"], STAGE, conf)
        self.assertEqual(flag_values(cmd, "--permission-mode"), ["dontAsk"])

    def test_no_allow_list_without_the_flag(self):
        conf = prl.settings({})
        cmd = prl.stage_command(["claude"], STAGE, conf)
        for flag in ("--allowedTools", "--strict-mcp-config", "--mcp-config", "--setting-sources", "--plugin-dir"):
            self.assertNotIn(flag, cmd)
        self.assertEqual(flag_values(cmd, "--permission-mode"), ["auto"])
        print("\nwithout the flag:", " ".join(cmd[cmd.index("--permission-mode"):]))

    def test_without_the_flag_the_command_is_unchanged(self):
        conf = prl.settings({"CLAUDE_STAGE_MAX_BUDGET_USD": "5"})
        cmd = prl.stage_command(["claude"], STAGE, conf)
        self.assertEqual(cmd[-6:], ["--permission-prompts", "none", "--permission-mode", "auto",
                                    "--max-budget-usd", "5"])

    def test_no_outward_gh_write_is_allowed(self):
        tools = " ".join(prl.ALLOWED_TOOLS)
        for write in ("gh pr merge", "gh issue comment", "gh issue edit", "gh pr comment",
                      "gh api", "gh issue create", "gh pr review"):
            self.assertNotIn(write, tools)
        self.assertNotIn("Bash(gh *)", prl.ALLOWED_TOOLS)
        self.assertNotIn("Bash", prl.ALLOWED_TOOLS)  # a bare Bash would allow every command
        for wrapper in ("timeout", "xargs", "find", "env", "sh", "bash"):  # each runs any command
            self.assertNotIn(f"Bash({wrapper} *)", prl.ALLOWED_TOOLS)

    def test_every_variable_a_stage_is_told_to_read_is_allowed(self):
        text = (prl.PLUGIN_ROOT / "commands" / "stage-run.md").read_text(encoding="utf-8")
        named = set(re.findall(r"printenv\s+([A-Z_]+)", text))
        self.assertLessEqual({"CLAUDE_EFFORT", "CLAUDE_CODE_REMOTE", "PSR_DRIVER_MERGES"}, named)
        for name in named:
            self.assertIn(f"Bash(printenv {name})", prl.ALLOWED_TOOLS)

    def test_opening_line_check_expects_dont_ask(self):
        conf = prl.to_end_conf(prl.settings({}))
        init = {"permissionMode": "dontAsk", "model": "claude-sonnet-5-5", "effort": "low"}
        self.assertEqual(prl.check_init(init, STAGE, conf), [])
        init["permissionMode"] = "auto"
        self.assertTrue(prl.check_init(init, STAGE, conf))


class AdapterQueues(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.spool = self.dir / "S2.spool.jsonl"
        self.body = self.dir / "comment.md"
        self.body.write_text("Stage S2 opened its pull request.\n", encoding="utf-8")
        self.payload = self.dir / "status.json"
        self.payload.write_text(json.dumps({"tracker": "github", "repo": "owner/name", "issue": {},
                                            "board": {"values": {"Status": "In review"}}}),
                                encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_adapter(self, argv, env):
        out = io.StringIO()
        sent = mock.Mock(side_effect=AssertionError("gh was called: the write was sent"))
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(gha, "run_gh", sent), \
                contextlib.redirect_stdout(out):
            code = gha.main(argv)
        return code, json.loads(out.getvalue()), sent

    def marker(self):
        return {gha.RUN_MARKER_VAR: "S2", gha.QUEUE_SPOOL_VAR: str(self.spool)}

    def test_on_pr_comment_is_queued_not_sent(self):
        code, out, sent = self.run_adapter(
            ["comment", "--repo", "owner/name", "--number", "7", "--body-file", str(self.body),
             "--moment", "on_pr", "--confirm"], self.marker())
        self.assertEqual(code, 0)
        self.assertEqual(out["status"], "QUEUED")
        sent.assert_not_called()
        items = prl.read_spool(self.spool)
        self.assertEqual(len(items), 1)
        self.assertEqual((items[0]["op"], items[0]["repo"], items[0]["number"]), ("comment", "owner/name", 7))
        self.assertEqual(items[0]["text"], "Stage S2 opened its pull request.\n")
        self.assertEqual(items[0]["moment"], "on_pr")

    def test_on_pr_status_is_queued_not_sent(self):
        code, out, sent = self.run_adapter(
            ["set-fields", "--payload", str(self.payload), "--number", "7", "--moment", "on_pr",
             "--confirm"], self.marker())
        self.assertEqual((code, out["status"]), (0, "QUEUED"))
        sent.assert_not_called()
        self.assertEqual(prl.read_spool(self.spool)[0]["text"], "Board fields: Status = In review")

    def test_on_start_status_is_sent_and_its_comment_queued(self):
        """Only the status write goes out at once; a comment's text waits for a person."""
        with mock.patch.dict(os.environ, self.marker()):
            gha.queue_write(mock.Mock(op="set-fields", moment="on_start"))  # returns: the write goes on
        self.assertFalse(self.spool.exists())
        code, out, sent = self.run_adapter(
            ["comment", "--repo", "owner/name", "--number", "7", "--body-file", str(self.body),
             "--moment", "on_start", "--confirm"], self.marker())
        self.assertEqual((code, out["status"]), (0, "QUEUED"))
        sent.assert_not_called()
        self.assertEqual(len(prl.read_spool(self.spool)), 1)

    def test_without_the_marker_the_write_is_sent(self):
        env = {k: "" for k in (gha.RUN_MARKER_VAR, gha.QUEUE_SPOOL_VAR)}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(gha, "gh_api", return_value={"id": 1, "body": self.body.read_text(),
                                                               "html_url": "u"}) as api, \
                contextlib.redirect_stdout(io.StringIO()):
            code = gha.main(["comment", "--repo", "owner/name", "--number", "7", "--body-file",
                             str(self.body), "--confirm"])
        self.assertEqual(code, 0)
        api.assert_called_once()

    def test_marker_without_a_spool_posts_nothing(self):
        code, _out, sent = self.run_adapter(
            ["comment", "--repo", "owner/name", "--number", "7", "--body-file", str(self.body), "--confirm"],
            {gha.RUN_MARKER_VAR: "S2", gha.QUEUE_SPOOL_VAR: ""})
        self.assertEqual(code, gha.EXIT_DENIED)
        sent.assert_not_called()


class DriverQueue(unittest.TestCase):
    OWN = frozenset({("owner/name", 7), ("owner/name", 41)})

    def item(self, **over):
        return {"op": "comment", "repo": "owner/name", "number": 7, "text": "hello", "unit": "S9", **over}

    def test_own_target_is_queued_with_the_drivers_unit(self):
        entry, why = prl.queue_entry(self.item(), "S2", self.OWN)
        self.assertIsNone(why)
        self.assertEqual((entry["unit"], entry["target"], entry["text"]), ("S2", "owner/name#7", "hello"))

    def test_outside_target_is_refused(self):
        for item in (self.item(number=99), self.item(repo="someone/else"), self.item(number=None),
                     self.item(op="create", number=None)):
            entry, why = prl.queue_entry(item, "S2", self.OWN)
            self.assertIsNone(entry)
            self.assertIn("own", why)

    def test_token_format_is_refused(self):
        entry, why = prl.queue_entry(self.item(text=f"see {FAKE_TOKEN}"), "S2", self.OWN)
        self.assertIsNone(entry)
        self.assertIn("GitHub token", why)
        self.assertNotIn(FAKE_TOKEN, why)

    def test_unreadable_line_is_refused(self):
        self.assertEqual(prl.queue_entry("not json", "S2", self.OWN)[0], None)

    def test_own_targets_come_from_issue_lines_and_plan_prs(self):
        text = "# S2 — thing\n\nIssue: #7\n\n## Goal\n"
        self.assertEqual(prl.stage_issue_target(text, "owner/name"), ("owner/name", 7))
        self.assertEqual(prl.stage_issue_target("# S\nIssue: other/repo#3\n", "owner/name"), ("other/repo", 3))
        self.assertEqual(prl.stage_issue_target("# S\n## Goal\nIssue: #7\n", "owner/name"), None)
        self.assertEqual(prl.stage_issue_target("# S\nIssue: https://x.atlassian.net/browse/K-1\n", "o/n"),
                         None)
        prs = [{"number": 41, "headRefName": "plan-x-s2", "baseRefName": "plan-x"},
               {"number": 42, "headRefName": "plan-x", "baseRefName": "main"},
               {"number": 43, "headRefName": "feature", "baseRefName": "main"},
               {"number": 44, "headRefName": "plan-xy-s1", "baseRefName": "plan-xy"}]
        self.assertEqual(prl.plan_prs(prs, "plan-x"), {41, 42})

    def test_drain_moves_the_spool_into_the_queue_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            spool = d / f"S2{prl.SPOOL_SUFFIX}"
            spool.write_text("\n".join([json.dumps(self.item()), json.dumps(self.item(number=99)),
                                        "garbage"]) + "\n", encoding="utf-8")
            driver = mock.Mock(dir=d, state={})
            driver.own_targets.return_value = self.OWN
            prl.Driver.drain_queue(driver, "S2", None)
            queued = [json.loads(line) for line in (d / prl.QUEUE_FILE).read_text().splitlines()]
            self.assertEqual([q["target"] for q in queued], ["owner/name#7"])
            self.assertEqual(queued[0]["unit"], "S2")
            self.assertEqual(len(driver.state["queue_refused"]), 2)
            self.assertFalse(spool.exists())


class TokenScan(unittest.TestCase):
    def test_scan_passes_clean_text_and_fails_a_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean, dirty = Path(tmp) / "clean.md", Path(tmp) / "dirty.md"
            clean.write_text("nothing secret here\n", encoding="utf-8")
            dirty.write_text(f"token {FAKE_TOKEN}\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(prl.main(["scan", str(clean)]), 0)
                self.assertEqual(prl.main(["scan", str(clean), str(dirty)]), 1)
            lines = out.getvalue().splitlines()
            self.assertTrue(lines[0].startswith("token-scan: pass"))
            self.assertTrue(lines[1].startswith("token-scan: fail"))
            self.assertNotIn(FAKE_TOKEN, out.getvalue())


if __name__ == "__main__":
    unittest.main()

"""Scripted check for a run's approved extra commands (#473).

A `run: to-end` plan may name commands beyond the driver's fixed allow list in
`.plan/RUN-TOOLS.md`. An approved command reaches the stage sessions, one that
could post outward is refused, and a list edited after its approval has no
effect: during the run the driver's own copy is used, and the next start is
refused. The hook that blocks edits to the list is checked through the script
Claude Code runs. Runs the driver end to end against the fake launcher of
`test_plan_run_local.py`.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_run_tools*.py' -v
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import LoopBase, prl
from test_run_continue import FIXTURE_LEDGER, TO_END_PLAN, WATCH_PLAN

rt = prl.rt
ROOT = Path(__file__).resolve().parents[3]
HEAD = "# Extra commands\n\n| Command | Why | Install if missing |\n|---|---|---|\n"
LIST = HEAD + "| `npm run` | builds and tests the web app | `npm ci` |\n| `make` | runs the checks | — |\n"
WIDER = LIST + "| `cargo test` | added later | — |\n"


class Refusals(unittest.TestCase):
    def test_build_tools_are_accepted(self):
        for command in ("npm run", "npm test", "npm ci", "make", "make -C web", "dotnet build", "dotnet publish",
                        "cargo test", "./gradlew", "scripts/check.sh", "npx tsc", "uv run pytest", "npm run test:unit"):
            self.assertIsNone(rt.refuse(command), command)

    def test_what_can_post_outward_is_refused(self):
        for command in ("gh", "gh api", "gh issue comment", "gh pr view", "GH.exe api", "./tools/gh", "curl",
                        "wget", "ssh", "docker build", "twine upload", "npm", "npm publish", "npm --prefix web publish",
                        "yarn npm publish", "yarn workspace web", "cargo publish", "dotnet nuget push", "mvn deploy",
                        "make publish"):
            self.assertIsNotNone(rt.refuse(command), command)

    def test_wrappers_are_refused_however_they_are_written(self):
        for command in ("bash", "bash -c", "sh", "pwsh", "env", "xargs", "find", "timeout 60 make", "sudo make",
                        "npx", "npx -y tsc", "npx gh", "npm exec", "uv run", "uv run bash", "poetry run gh api"):
            self.assertIsNotNone(rt.refuse(command), command)

    def test_a_pattern_or_shell_syntax_is_refused(self):
        for command in ("", "*", "make *", "make:*", "make) Bash(gh", "make && gh", "make;gh", "make | tee", "$SHELL",
                        "FOO=1 make", "make  test", "/usr/bin/make", "../make", "make\ngh", "`make`", "'make'"):
            self.assertIsNotNone(rt.refuse(command), repr(command))


class TheList(unittest.TestCase):
    def test_rows_and_rules(self):
        entries = rt.rows(LIST)
        self.assertEqual(entries[0], {"command": "npm run", "why": "builds and tests the web app",
                                      "install": "npm ci"})
        self.assertEqual(rt.rules(entries), ("Bash(npm run *)", "Bash(make *)"))

    def test_no_file_and_an_empty_table_are_no_commands(self):
        for text in (None, "", HEAD):
            self.assertEqual(rt.rows(text), [])

    def test_every_problem_is_named_and_none_dropped(self):
        with self.assertRaises(rt.ToolsError) as caught:
            rt.rows(LIST + "| `gh api` | posts | — |\n| `bash` | shells | — |\n| `cargo test` |\n| `make` | again | — |\n"
                           "| `go test` | | — |\n")
        for part in ("`gh api`", "`bash`", "three cells", "listed twice", "say why"):
            self.assertIn(part, str(caught.exception))

    def test_a_file_with_no_table_or_other_columns_is_refused(self):
        for text in ("- `make`\n", LIST.replace("Why", "Reason")):
            with self.assertRaises(rt.ToolsError):
                rt.rows(text)

    def test_the_approval_text_shows_all_a_person_agrees_to(self):
        text = rt.approval_text(rt.rows(LIST))
        for part in ("`npm run`", "`make`", "`npm ci`", "may install them if missing",
                     "can run any script in the project", rt.list_id(rt.rows(LIST))):
            self.assertIn(part, text)


class Runs(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def setUp(self):
        super().setUp()
        self.file = self.repo / ".plan" / rt.FILE
        self.record = prl.state_dir(self.repo, "plan-demo") / rt.RECORD
        self.commands = []
        spawn = prl.spawn_stage
        patch = mock.patch.object(prl, "spawn_stage", side_effect=self.spawning(spawn))
        patch.start()
        self.addCleanup(patch.stop)
        self.during = lambda: None

    def spawning(self, spawn):
        def spawned(cmd, *args, **kwargs):
            self.commands.append(cmd)
            self.during()
            return spawn(cmd, *args, **kwargs)
        return spawned

    def tools(self, *argv, env=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.dict(os.environ, {prl.RUN_MARKER_VAR: "", **(env or {})}):
            code = prl.main(["tools", "--repo", str(self.repo), *argv])
        return code, out.getvalue() + err.getvalue()

    def approve(self, text):
        self.file.write_text(text, encoding="utf-8")
        code, said = self.tools("--approve", rt.list_id(rt.rows(text)))
        self.assertEqual(code, 0, said)

    def allowed(self, cmd):
        return cmd[cmd.index("--allowedTools") + 1:cmd.index("--strict-mcp-config")]

    def test_an_approved_command_reaches_every_session(self):
        self.approve(LIST)
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertGreater(len(self.commands), 5)  # every stage, and closeout
        for cmd in self.commands:
            self.assertEqual(self.allowed(cmd), [*prl.ALLOWED_TOOLS, "Bash(npm run *)", "Bash(make *)"])
        self.assertEqual([t["command"] for t in state["tools"]["tools"]], ["npm run", "make"])
        self.assertTrue(any(e.startswith("extra commands approved") for e in self.events()))

    def test_a_plan_with_no_list_runs_on_the_fixed_one(self):
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual(self.allowed(self.commands[0]), list(prl.ALLOWED_TOOLS))

    def refused(self, *parts, resume=None):
        line, state = self.drive(resume=resume)
        self.assertTrue(line.startswith("STATUS: tools-unapproved"), line)
        for part in parts:
            self.assertIn(part, line)
        self.assertEqual((self.commands, state["stages"]), ([], []))

    def test_an_unapproved_list_starts_nothing(self):
        self.file.write_text(LIST, encoding="utf-8")
        self.refused("nobody has approved", "npm run", "make")

    def test_a_refused_command_starts_nothing_even_with_a_record(self):
        entries = [{"command": "gh api", "why": "posts", "install": ""}]
        self.file.write_text(HEAD + "| `gh api` | posts | — |\n", encoding="utf-8")
        prl.write_json(self.record, rt.make_record(entries, "2026-12-23T00:00:00Z"))
        self.refused("`gh api`")

    def test_a_list_changed_after_approval_stops_a_start_and_a_resume(self):
        self.approve(LIST)
        self.file.write_text(WIDER, encoding="utf-8")
        self.refused("added `cargo test`")
        self.refused("added `cargo test`", resume=[""])
        self.file.unlink()
        self.refused("removed `npm run`, `make`", resume=["S2"])

    def test_a_damaged_record_stops_the_run(self):
        self.approve(LIST)
        record = json.loads(self.record.read_text(encoding="utf-8"))
        record["tools"].append({"command": "cargo test", "why": "x", "install": ""})
        self.record.write_text(json.dumps(record), encoding="utf-8")
        self.refused("damaged")

    def test_a_list_and_record_edited_mid_run_change_nothing(self):
        """The worst case: a session rewrites both files with `python3`."""
        self.approve(LIST)

        def widen():
            self.file.write_text(WIDER, encoding="utf-8")
            prl.write_json(self.record, rt.make_record(rt.rows(WIDER), "2026-12-23T00:00:00Z"))

        self.during = widen
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        for cmd in self.commands:
            self.assertNotIn("Bash(cargo test *)", cmd)
        self.assertEqual(rt.read_record(self.record)["tools"], rt.rows(LIST))
        self.assertTrue(any("put back as approved" in e for e in self.events()))
        self.during, self.commands = (lambda: None), []
        self.refused("added `cargo test`", resume=[""])

    def test_an_approval_forged_mid_run_is_removed(self):
        self.during = lambda: prl.write_json(self.record, rt.make_record(rt.rows(LIST), "2026-12-23T00:00:00Z"))
        self.drive()
        self.assertFalse(self.record.exists())

    def test_approving_needs_the_id_that_was_shown(self):
        self.file.write_text(LIST, encoding="utf-8")
        shown = rt.list_id(rt.rows(LIST))
        self.assertIn(shown, self.tools()[1])
        self.assertFalse(self.record.exists())  # showing approves nothing
        self.file.write_text(WIDER, encoding="utf-8")
        code, said = self.tools("--approve", shown)
        self.assertEqual(code, 2)
        self.assertIn("no longer the one shown", said)
        self.assertFalse(self.record.exists())

    def test_a_session_of_the_run_cannot_approve(self):
        self.file.write_text(LIST, encoding="utf-8")
        shown = rt.list_id(rt.rows(LIST))
        self.assertEqual(self.tools("--approve", shown, env={prl.RUN_MARKER_VAR: "S2"})[0], 2)
        prl.write_json(self.record.with_name("status.json"), {"state": "running", "updated": prl.now()})
        code, said = self.tools("--approve", shown)
        self.assertEqual(code, 2)
        self.assertIn("in progress", said)
        self.assertFalse(self.record.exists())

    def test_bootstrap_approves_before_the_plan_branch_exists(self):
        self.git("branch", "-m", "plan-demo", "main")
        self.file.write_text(LIST, encoding="utf-8")
        self.assertEqual(self.tools("--plan-branch", "plan-demo", "--approve", rt.list_id(rt.rows(LIST)))[0], 0)
        self.assertTrue(self.record.is_file())

    def test_next_names_the_commands_or_the_problem(self):
        def tools_key():
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                prl.main(["next", "--repo", str(self.repo)])
            return json.loads(out.getvalue())

        self.file.write_text(LIST, encoding="utf-8")
        asked = tools_key()
        self.assertIn("nobody has approved", asked["tools"]["problem"])
        self.assertNotIn("Bash(make *)", asked["command"])
        self.approve(LIST)
        asked = tools_key()
        self.assertEqual(asked["tools"], {"commands": ["npm run", "make"], "problem": None})
        self.assertIn("Bash(make *)", asked["command"])


class WithoutTheFlag(LoopBase):
    plan = WATCH_PLAN
    ledger = FIXTURE_LEDGER

    def test_the_list_is_not_read(self):
        (self.repo / ".plan" / rt.FILE).write_text(LIST, encoding="utf-8")
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertNotIn("tools", state)


@unittest.skipUnless(shutil.which("bash"), "the hook is a bash script")
class Hook(unittest.TestCase):
    def decision(self, tool, marker="S2", **given):
        event = {"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": "/work/repo", "tool_input": given}
        r = subprocess.run(["bash", str(ROOT / "hooks" / "run-hook.cmd"), "run-tools-guard"], input=json.dumps(event),
                           capture_output=True, text=True, env={**os.environ, "PSR_RUN_MARKER": marker}, check=True)
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else None

    def test_edits_to_the_list_and_the_record_are_denied(self):
        for path in ("/work/repo/.plan/RUN-TOOLS.md", ".plan/RUN-TOOLS.md", "/work/x/../repo/.plan/run-tools.md",
                     "C:\\work\\repo\\.plan\\RUN-TOOLS.md", "/work/repo/.git/plan-run-local/demo/" + rt.RECORD):
            self.assertEqual(self.decision("Edit", file_path=path), "deny", path)
            self.assertEqual(self.decision("Write", file_path=path, content="x"), "deny", path)

    def test_shell_commands_naming_them_are_denied(self):
        for command in ("sed -i s/a/b/ .plan/RUN-TOOLS.md", "echo x >> '.plan/RUN-TOOLS.md'",
                        "git checkout HEAD~1 -- .plan/RUN-TOOLS.md", "git -C .plan add RUN-TOOLS.md",
                        "python3 -c \"open('.plan/RUN-TOOLS.md','w')\"", f"rm .git/plan-run-local/demo/{rt.RECORD}"):
            self.assertEqual(self.decision("Bash", command=command), "deny", command)

    def test_other_work_passes(self):
        self.assertIsNone(self.decision("Edit", file_path="/work/repo/docs/RUN-TOOLS.md"))
        self.assertIsNone(self.decision("Write", file_path="/work/repo/a.md", content="see .plan/RUN-TOOLS.md"))
        self.assertIsNone(self.decision("Bash", command="python3 tests/test_run_tools.py"))
        self.assertIsNone(self.decision("Bash", command="git add skills/references/run-tools.md"))

    def test_a_session_outside_a_run_may_write_the_list(self):
        self.assertIsNone(self.decision("Write", marker="", file_path="/work/repo/.plan/RUN-TOOLS.md", content="x"))

    def test_the_hook_is_registered_for_edits_and_the_shell(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        found = [h["matcher"] for h in hooks if "run-tools-guard" in h["hooks"][0]["command"]]
        self.assertEqual(found, ["Edit|Write|NotebookEdit|Bash"])


class CriticalPath(unittest.TestCase):
    def test_a_stage_that_changes_the_list_is_never_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", "-b", "main", tmp], check=True)
            frozen = prl.cp.rebuild(repo, prl.cp.anchor(repo, None, {"CLAUDE_CONFIG_DIR": tmp}))
        self.assertIsNotNone(prl.cp.match(".plan/RUN-TOOLS.md", frozen))
        self.assertIsNone(prl.cp.match(".plan/LEDGER.md", frozen))


if __name__ == "__main__":
    unittest.main()

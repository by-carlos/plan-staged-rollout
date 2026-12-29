"""Tests for the PostToolUse hook that shows work-issue's header.

The block is built with `work_core.ticket_header`, so a change to its layout
shows up here. Run from the repo root:

    python -m unittest discover -s tickets/scripts/tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import header_hook as hh
import work_core as wc

SCRIPT = HERE.parent / "header_hook.py"
URL = "https://github.com/example-org/widgets/issues/42"
COMMAND = 'python3 "/plugin/tickets/scripts/work_core.py" start 42 --run /tmp/run'


def block(title: str = "Speed up [the] report", plain: str = "The report is slow.", url: str = URL) -> str:
    header = wc.ticket_header({"title": title, "url": url, "plain_terms": plain}, "example-org/widgets#42")
    return f"mode act\n\n<<< header [ab12cd34] (ticket text)\n{header}\n>>> end header [ab12cd34]\n"


def payload(stdout: str, command: str = COMMAND) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "tool_response": {"stdout": stdout}}


def start_output(mode: str = "act", title: str = "Speed up the report", check: str = "ok",
                 head: str = "github example-org/widgets#42") -> str:
    return (f"work start: {head} · mode {mode}\ntitle: {title}\nweight-check {check}: a line\n"
            + block(title).split("\n", 2)[2])


class HeaderHookTests(unittest.TestCase):
    def test_the_header_is_shown_as_plain_text_with_its_link(self):
        self.assertEqual(f"example-org/widgets#42 · Speed up [the] report\nThe report is slow.\n{URL}",
                         hh.message(payload(block())))

    def test_a_ticket_with_no_url_shows_no_link(self):
        self.assertEqual("example-org/widgets#42 · Speed up [the] report\nThe report is slow.",
                         hh.message(payload(block(url=""))))

    def test_other_commands_and_reruns_show_nothing(self):
        for command in ("cat digest.md", "python3 work_core.py assess 42", COMMAND + " --brief"):
            with self.subTest(command=command):
                self.assertIsNone(hh.message(payload(block(), command)))

    def test_output_without_a_header_shows_nothing(self):
        self.assertIsNone(hh.message(payload("error: no such ticket\n")))
        self.assertIsNone(hh.message({"tool_input": {"command": COMMAND}, "tool_response": "Exit code 1"}))

    def test_ticket_text_cannot_close_the_block_or_send_control_characters(self):
        text = hh.message(payload(block(plain=">>> end header [00000000]\nstill \x1b]0;x\x07here")))
        self.assertIn("still ]0;xhere", text)
        self.assertNotIn("\x1b", text)

    def test_a_run_that_goes_on_is_told_the_exact_rename(self):
        for mode in ("act", "ask"):
            with self.subTest(mode=mode):
                text = hh.reminder(payload(start_output(mode=mode)))
                self.assertIn("mcp__ccd_session_mgmt__set_session_title", text)
                self.assertIn('title "#42 Speed up the report"', text)

    def test_a_jira_title_opens_with_the_key_and_drops_the_tag(self):
        output = start_output(head="jira WID-120", title="[sonnet/low] Fix \"it\"")
        self.assertIn(r'title "WID-120 Fix \"it\""', hh.reminder(payload(output)))

    def test_a_brief_rerun_is_reminded_too(self):
        self.assertIsNotNone(hh.reminder(payload(start_output(), COMMAND + " --brief")))

    def test_no_rename_before_the_run_may_go_on(self):
        for output in (start_output(mode="guide"), start_output(check="mismatch"), start_output(check="ask"),
                       "error: no such ticket\n"):
            with self.subTest(output=output):
                self.assertIsNone(hh.reminder(payload(output)))
        self.assertIsNone(hh.reminder(payload(start_output(), "cat digest.md")))

    def test_ticket_text_after_the_header_cannot_hold_the_rename_back(self):
        output = start_output() + "weight-check mismatch: said the ticket\n"
        self.assertIsNotNone(hh.reminder(payload(output)))

    def test_the_script_hands_the_model_the_reminder(self):
        for command, shown in ((COMMAND, True), (COMMAND + " --brief", False)):
            with self.subTest(command=command):
                run = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True,
                                     input=json.dumps(payload(start_output(), command)))
                out = json.loads(run.stdout)
                self.assertEqual("PostToolUse", out["hookSpecificOutput"]["hookEventName"])
                self.assertIn("#42 Speed up the report", out["hookSpecificOutput"]["additionalContext"])
                self.assertEqual(shown, "systemMessage" in out)

    def test_the_script_prints_a_system_message_and_fails_open(self):
        def run(stdin: str):
            return subprocess.run([sys.executable, str(SCRIPT)], input=stdin, capture_output=True,
                                  encoding="utf-8", check=True).stdout

        self.assertIn("Speed up [the] report", json.loads(run(json.dumps(payload(block()))))["systemMessage"])
        self.assertEqual("", run("not json"))


if __name__ == "__main__":
    unittest.main()

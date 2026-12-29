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

    def test_the_script_prints_a_system_message_and_fails_open(self):
        def run(stdin: str):
            return subprocess.run([sys.executable, str(SCRIPT)], input=stdin, capture_output=True,
                                  encoding="utf-8", check=True).stdout

        self.assertIn("Speed up [the] report", json.loads(run(json.dumps(payload(block()))))["systemMessage"])
        self.assertEqual("", run("not json"))


if __name__ == "__main__":
    unittest.main()

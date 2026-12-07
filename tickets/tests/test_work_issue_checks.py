"""Tests for the checks wait printed in skills/work-issue/SKILL.md.

The script is run exactly as the skill prints it, against a stand-in `gh` and a
`sleep` that returns at once. Run from anywhere:

    python3 -m unittest discover -s tickets/tests -v
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "work-issue" / "SKILL.md"
NONE_YET = 'echo "no checks reported on the \'feat/x\' branch" >&2; exit 1'


def checks_wait() -> str:
    section = SKILL.read_text(encoding="utf-8").split("**Wait for the checks**", 1)[1]
    block = re.search(r"```bash\n(.*?)\n *```", section, re.DOTALL).group(1)
    return block.replace("<owner/repo>", "example-org/widgets").replace("<PR>", "7")


@unittest.skipIf(os.name == "nt", "stands in for gh with a shell script on PATH")
class ChecksWaitTests(unittest.TestCase):
    def run_wait(self, gh: str) -> tuple[int, str, list[str]]:
        """Run the wait with `gh` as the body of the stand-in; `$n` there is the
        number of the call. Returns exit code, output and each call's args."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        log = tmp / "calls"
        counting = f'echo "$*" >> "{log}"\nn=$(wc -l < "{log}")\n'
        for name, body in (("gh", counting + gh), ("sleep", "exit 0")):
            (tmp / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
            (tmp / name).chmod(0o755)
        env = {**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ['PATH']}"}
        proc = subprocess.run(["bash", "-c", checks_wait()], env=env, capture_output=True,
                              text=True, timeout=60, check=False)
        return proc.returncode, proc.stdout.strip(), log.read_text().splitlines()

    def test_green_is_reported_without_watching(self):
        code, out, calls = self.run_wait('echo "test pass"')
        self.assertEqual((code, out), (0, "test pass"))
        self.assertEqual(calls, ["pr checks 7 --repo example-org/widgets"])

    def test_pending_checks_are_watched_then_read_again(self):
        code, out, calls = self.run_wait(
            'case "$n" in *1) echo "test pending"; exit 8 ;; *) echo "test pass" ;; esac')
        self.assertEqual((code, out), (0, "test pass"))
        self.assertIn("--watch", calls[1])
        self.assertEqual(len(calls), 3)

    def test_a_failed_check_keeps_its_exit_code(self):
        code, out, _ = self.run_wait(
            'case "$n" in *1) exit 8 ;; *) echo "test fail"; exit 1 ;; esac')
        self.assertEqual((code, out), (1, "test fail"))

    def test_waits_for_checks_that_have_not_registered_yet(self):
        code, out, calls = self.run_wait(
            f'if [ "$n" -lt 3 ]; then {NONE_YET}; else echo "test pass"; fi')
        self.assertEqual((code, out, len(calls)), (0, "test pass", 3))

    def test_a_repo_with_no_checks_ends_the_wait(self):
        code, out, calls = self.run_wait(NONE_YET)
        self.assertEqual((code, len(calls)), (0, 12), out)
        self.assertEqual(out, "no checks on pull request 7 after 3 minutes")


if __name__ == "__main__":
    unittest.main()

"""Tests for scripts/close_stale_release.py, with gh replaced by a fake."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import close_stale_release

REPO = "owner/name"


class FakeGh:
    """Answers the three reads the script makes and records every close."""

    def __init__(self, main, pulls):
        self.main = main
        self.pulls = pulls
        self.closed = []

    def __call__(self, *args):
        if args[:2] == ("pr", "list"):
            return json.dumps(
                [
                    {
                        "number": number,
                        "headRefName": pull["head"],
                        "isCrossRepository": pull.get("fork", False),
                    }
                    for number, pull in self.pulls.items()
                ]
            )
        if args[:2] == ("pr", "close"):
            self.closed.append(args)
            return ""
        if args[1] == f"repos/{REPO}/git/ref/heads/main":
            return self.main + "\n"
        number = int(args[1].split("/")[-2])
        return self.pulls[number]["prepared_from"] + "\n"


class CloseStaleReleaseTest(unittest.TestCase):
    def run_script(self, pulls, main="new"):
        gh = FakeGh(main, pulls)
        return close_stale_release.close_stale(REPO, gh), gh

    def test_release_prepared_before_main_moved_is_closed(self):
        closed, gh = self.run_script(
            {7: {"head": "chore/release-1.2.3", "prepared_from": "old"}}
        )
        self.assertEqual(closed, [7])
        self.assertIn("--delete-branch", gh.closed[0])
        self.assertIn("--comment", gh.closed[0])

    def test_release_prepared_from_current_main_stays_open(self):
        closed, gh = self.run_script(
            {7: {"head": "chore/release-1.2.3", "prepared_from": "new"}}
        )
        self.assertEqual(closed, [])
        self.assertEqual(gh.closed, [])

    def test_other_pull_requests_and_forks_are_left_alone(self):
        closed, gh = self.run_script(
            {
                8: {"head": "feat/thing", "prepared_from": "old"},
                9: {
                    "head": "chore/release-9.9.9",
                    "prepared_from": "old",
                    "fork": True,
                },
            }
        )
        self.assertEqual(closed, [])
        self.assertEqual(gh.closed, [])


if __name__ == "__main__":
    unittest.main()

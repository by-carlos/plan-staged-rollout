#!/usr/bin/env python3
"""Close a release pull request that main has moved past.

Run by .github/workflows/release-stale.yml on every push to main. A release
pull request takes its version number and changelog section from main as it was
when release-prepare.yml ran. Anything merged afterwards would still ship in
that release, under a number and notes chosen without it, so the pull request
is closed and its branch deleted for release-prepare.yml to be run again.

The test is the parent of the pull request's first commit, not how far the
branch is behind: updating the branch with main leaves the number as it was,
and a later hand-added codename commit is not a reason to close.

Usage: close_stale_release.py --repo <owner>/<name>
Needs `gh` with a token that can write contents and pull requests. Standard
library only.
"""

import argparse
import json
import subprocess
import sys

PREFIX = "chore/release-"
COMMENT = (
    "Closed automatically: `main` moved after this release was prepared, so its "
    "version number and notes no longer match what it would ship. Run "
    "`release-prepare.yml` again."
)


def gh(*args):
    return subprocess.run(
        ["gh", *args], check=True, capture_output=True, text=True
    ).stdout


def close_stale(repo, run=gh):
    """Close every stale release pull request and return their numbers."""
    pulls = json.loads(
        run(
            "pr",
            "list",
            "--repo",
            repo,
            "--base",
            "main",
            "--state",
            "open",
            "--limit",
            "100",
            "--json",
            "number,headRefName,isCrossRepository",
        )
    )
    # Read after the list, so a pull request prepared from a newer main than the
    # push that started this run is not mistaken for a stale one.
    main = run("api", f"repos/{repo}/git/ref/heads/main", "--jq", ".object.sha").strip()

    closed = []
    for pull in pulls:
        if pull["isCrossRepository"] or not pull["headRefName"].startswith(PREFIX):
            continue
        number = pull["number"]
        prepared_from = run(
            "api", f"repos/{repo}/pulls/{number}/commits", "--jq", ".[0].parents[0].sha"
        ).strip()
        if prepared_from == main:
            continue
        run(
            "pr",
            "close",
            str(number),
            "--repo",
            repo,
            "--delete-branch",
            "--comment",
            COMMENT,
        )
        closed.append(number)
    return closed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    args = parser.parse_args()

    closed = close_stale(args.repo)
    print(
        f"close-stale-release: closed {closed}"
        if closed
        else "close-stale-release: nothing to close"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Checks a pull request's CHANGELOG.md against its base. Run in CI (validate.yml,
`validate` job, pull requests only) and by hand; exits 1 naming each failure.

A release pull request -- one that changes `version` in
.claude-plugin/plugin.json -- is exempt: renaming `## [Unreleased]` and
adding a link line is its job. Every other pull request must:

(a) leave every released section (`## [x.y.z] ...`) exactly as it is on the
    base. This catches an entry that lands in a released section, which is
    what a merge does to a branch opened before a release renamed
    `## [Unreleased]` underneath it.
(b) add or change an entry under `## [Unreleased]` when it changes a path
    that ships to users (SHIPPED below).

A pull request that has to break a rule on purpose -- correcting an entry
in a released section, or a shipped change with nothing for users to read --
puts a line `Changelog-override: <reason>` in its description. CI passes the
description in CHANGELOG_OVERRIDE_TEXT; the failures are then printed as
overridden and the check passes.

Usage: check_changelog.py [--base <ref>] [--head <ref>]
The base defaults to origin/$GITHUB_BASE_REF, else origin/main; the
comparison is against its merge base with the head. Needs full history
(actions/checkout with fetch-depth: 0). Standard library only.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CHANGELOG = "CHANGELOG.md"
PLUGIN = ".claude-plugin/plugin.json"
# Paths a user of the installed plugin receives. A change to one needs a
# changelog entry; tests under any of them do not ship behaviour.
SHIPPED = (
    "skills/",
    "commands/",
    "hooks/",
    "tickets/",
    PLUGIN,
)
HEADING = re.compile(r"^## \[([^\]]+)\]", re.MULTILINE)
OVERRIDE = re.compile(r"^Changelog-override:[ \t]*(\S.*)$", re.MULTILINE)


def is_shipped(path):
    return path.startswith(SHIPPED) and "/tests/" not in path and "/fixtures/" not in path


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout


def show(root, ref, path):
    try:
        return git(root, "show", f"{ref}:{path}")
    except subprocess.CalledProcessError:
        return ""


def sections(text):
    """Map each `## [name]` heading to the text up to the next one."""
    marks = list(HEADING.finditer(text))
    out = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out[m.group(1)] = text[m.end() : end]
    return out


def version(text):
    try:
        return json.loads(text).get("version")
    except ValueError:
        return None


def check(root, base_ref, head_ref, override_text=""):
    """Return (exit code, printed lines) for head_ref against base_ref."""
    base = git(root, "merge-base", base_ref, head_ref).strip()

    if version(show(root, base, PLUGIN)) != version(show(root, head_ref, PLUGIN)):
        return 0, ["check-changelog: release pull request, skipped"]

    changed = git(root, "diff", "--name-only", base, head_ref).split("\n")
    old = sections(show(root, base, CHANGELOG))
    new = sections(show(root, head_ref, CHANGELOG))
    failures = []

    for name in sorted((set(old) | set(new)) - {"Unreleased"}):
        if old.get(name) != new.get(name):
            failures.append(
                f"released section [{name}] differs from the base; new "
                "entries go under ## [Unreleased] (a release removes that "
                "heading: add it back above the newest version)"
            )

    shipped = [p for p in changed if is_shipped(p)]
    if shipped and old.get("Unreleased", "").strip() == new.get("Unreleased", "").strip():
        failures.append(
            "shipped paths changed with no entry under ## [Unreleased]: " + ", ".join(shipped)
        )

    override = OVERRIDE.search(override_text)
    lines = [f"check-changelog: {'OVERRIDDEN' if override else 'FAIL'} {f}" for f in failures]
    if failures and override:
        lines.append(f"check-changelog: override reason: {override.group(1).strip()}")
        return 0, lines
    if failures:
        return 1, lines
    return 0, ["check-changelog: changelog matches the change"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/" + (os.environ.get("GITHUB_BASE_REF") or "main"))
    ap.add_argument("--head", default="HEAD")
    a = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    code, lines = check(root, a.base, a.head, os.environ.get("CHANGELOG_OVERRIDE_TEXT", ""))
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())

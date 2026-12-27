"""Tests for scripts/finish.py — the stage finish bookkeeping in two calls.

Each test builds a throwaway bare origin, a clone parked on the plan branch
and a stage worktree, runs `pre-merge` from the worktree (the PR step as the
adapter's dry run, so nothing reaches GitHub), simulates the stage PR's
squash merge with a local `git merge --squash`, and runs `after-merge`.

`CLAUDE_CODE_SESSION_ID` is removed from the environment, so the real
`effortlog.py usage` cannot measure and the script writes its waiver; the
tests that need an `Actuals:` line point `--plugin-root` at a fake plugin
whose `effortlog.py` prints a fixed one.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
PLUGIN = SKILL.parents[1]
SCRIPT = SKILL / "scripts" / "finish.py"
TEMPLATES = SKILL / "references" / "templates"
SLUG = "demo"
PLAN_BRANCH = f"plan-{SLUG}"
STAGE_BRANCH = f"{PLAN_BRANCH}-s1"

PLAN = """\
# demo — plan & protocol

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate | repo |
|---|---|---|---|---|---|---|---|---|---|
| S0 Keystone | `stage-0-keystone.md` | — | direct | inline | opus | high | auto | 1–2h | |
| S1 Parser | `stage-1-parser.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h | |
| S2 Writer | `stage-2-writer.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h | |
| S3 Elsewhere | `stage-3-elsewhere.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h | api |
| SF Plan review | `stage-f-review.md` | S1, S2 | direct | inline | opus | high | auto | 0.5–1h | |
"""

LEDGER = """\
# demo — build ledger

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Keystone | done | yes | 2026-12-01 | keystone |
| S1 Parser | todo | — | — | — |
| S2 Writer | todo | — | — | — |
| S3 Elsewhere | todo | — | — | — |
| SF Plan review | todo | — | — | — |

## Notes

### S0 Keystone

S0 evidence.

### S1 Parser
_(empty)_

### S2 Writer
_(empty)_

### S3 Elsewhere
_(empty)_

### SF Plan review
_(empty)_
"""

ACTUALS = ("Actuals: 2026-12-18T01:00:00Z → 2026-12-18T02:00:00Z · 60 min · tokens in=1 out=2 "
           "cache_read=3 cache_write=4 · subagents=0")

FAKE_EFFORTLOG = f"""\
import json, sys
print(json.dumps({{"line": {ACTUALS!r}}}))
"""

ENTRY = """\
### CSV reader

- **From:** S1
- **What:** read CSV input too.
- **Why parked:** out of scope.
"""


IDENTITY = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=check,
                          env={**os.environ, **IDENTITY})


class FinishCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_PLUGIN_ROOT", "CLAUDE_CODE_REMOTE")}
        self.env.update(IDENTITY)
        self.origin = self.root / "origin.git"
        self.clone = self.root / "repo"
        git(self.root, "init", "--bare", "-b", "main", str(self.origin))
        git(self.root, "clone", str(self.origin), str(self.clone))
        (self.clone / "README.md").write_text("demo\n", encoding="utf-8")
        git(self.clone, "add", "README.md")
        git(self.clone, "commit", "-m", "init")
        git(self.clone, "push", "-u", "origin", "main")
        git(self.clone, "checkout", "-b", PLAN_BRANCH)
        plan = self.clone / ".plan"
        plan.mkdir()
        (plan / "PLAN.md").write_text(PLAN, encoding="utf-8")
        (plan / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
        (plan / "stage-1-parser.md").write_text("# S1\n\n## Artifacts\n\n- `src/parser.py`\n", encoding="utf-8")
        (plan / "PARKED.md").write_text((TEMPLATES / "PARKED.md").read_text(encoding="utf-8"), encoding="utf-8")
        git(self.clone, "add", ".plan")
        git(self.clone, "commit", "-m", "plan")
        git(self.clone, "push", "-u", "origin", PLAN_BRANCH)
        self.wt = self.root / "repo-s1"
        git(self.clone, "worktree", "add", str(self.wt), "-b", STAGE_BRANCH, PLAN_BRANCH)
        (self.wt / "src").mkdir()
        (self.wt / "src" / "parser.py").write_text("x = 1\n", encoding="utf-8")
        git(self.wt, "add", "src")
        git(self.wt, "commit", "-m", "feat: parser")
        self.body = self.root / "body.md"
        self.body.write_text("S1: parser — résumé\n", encoding="utf-8")

    # helpers -------------------------------------------------------------
    def fake_plugin(self) -> Path:
        """A plugin root whose effortlog.py prints a fixed Actuals line; the
        other scripts are the real ones."""
        fake = self.root / "plugin"
        scripts = fake / "skills" / "staged-rollout" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "effortlog.py").write_text(FAKE_EFFORTLOG, encoding="utf-8")
        for name in ("artifacts_check.py", "estimates.py"):
            (scripts / name).symlink_to(SKILL / "scripts" / name)
        (fake / "tickets").mkdir()
        (fake / "tickets" / "scripts").symlink_to(PLUGIN / "tickets" / "scripts")
        return fake

    def notes(self, sid, text, where=None):
        p = (where or self.wt) / ".plan" / "LEDGER.md"
        t = p.read_text(encoding="utf-8").replace(f"### {sid} ", f"@@{sid}@@", 1)
        head, rest = t.split(f"@@{sid}@@", 1)
        name, rest = rest.split("\n", 1)
        rest = rest.replace("_(empty)_\n", text, 1)
        p.write_text(f"{head}### {sid} {name}\n{rest}", encoding="utf-8")

    def pre(self, *extra, stage="S1", cwd=None, root=None):
        args = [sys.executable, str(SCRIPT), "pre-merge", "--slug", SLUG, "--stage", stage,
                "--verified", "yes", "--result", "parser in", "--title", "S1: parser",
                "--body-file", str(self.body), "--repo", "local/demo", "--dry-run-pr",
                "--plan-dir", ".plan", "--plugin-root", str(root or PLUGIN), *extra]
        return subprocess.run(args, cwd=cwd or self.wt, capture_output=True, text=True, env=self.env)

    def after(self, *extra, stage="S1", cwd=None, root=None):
        args = [sys.executable, str(SCRIPT), "after-merge", "--slug", SLUG, "--stage", stage,
                "--plan-dir", ".plan", "--plugin-root", str(root or PLUGIN), *extra]
        return subprocess.run(args, cwd=cwd or self.wt, capture_output=True, text=True, env=self.env)

    def squash_merge(self):
        git(self.clone, "merge", "--squash", STAGE_BRANCH)
        git(self.clone, "commit", "-m", "S1: parser (#1)")
        git(self.clone, "push", "origin", PLAN_BRANCH)

    def plan_ledger(self) -> str:
        return git(self.clone, "show", f"origin/{PLAN_BRANCH}:.plan/LEDGER.md").stdout

    def row(self, text, sid="S1"):
        return next(l for l in text.splitlines() if l.startswith(f"| {sid} "))

    def first(self, cp):
        return cp.stdout.splitlines()[0] if cp.stdout else cp.stderr


class PreMerge(FinishCase):
    def test_writes_lines_row_commits_and_pushes(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        cp = self.pre(root=self.fake_plugin())
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertTrue(self.first(cp).startswith("REPORT: 1"), cp.stdout)
        self.assertIn("--dry-run-pr", cp.stdout)
        led = git(self.clone, "show", f"origin/{STAGE_BRANCH}:.plan/LEDGER.md").stdout
        self.assertIn(ACTUALS, led)
        self.assertIn("Artifacts check: match", led)
        self.assertIn("Acceptance: 3 passed.", led)
        row = self.row(led)
        self.assertIn("| doing | yes |", row)
        self.assertTrue(row.endswith("| parser in |"), row)
        self.assertEqual(git(self.wt, "log", "-1", "--format=%s").stdout.strip(),
                         "chore(plan): record S1 finish evidence")

    def test_rerun_replaces_instead_of_duplicating(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        root = self.fake_plugin()
        self.pre(root=root)
        cp = self.pre(root=root)
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        led = (self.wt / ".plan" / "LEDGER.md").read_text(encoding="utf-8")
        self.assertEqual(led.count("Actuals:"), 1, led)
        self.assertEqual(led.count("Artifacts check:"), 1, led)

    def test_unmeasurable_usage_is_waived_and_reported(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        cp = self.pre()
        self.assertIn("actuals waived:", cp.stdout)
        led = (self.wt / ".plan" / "LEDGER.md").read_text(encoding="utf-8")
        self.assertIn("Actuals waived: effortlog.py usage could not measure", led)

    def test_from_the_clone_stops(self):
        cp = self.pre(cwd=self.clone)
        self.assertEqual(cp.returncode, 1)
        self.assertIn("not S1's stage branch", self.first(cp))

    def test_uncommitted_work_outside_the_plan_stops(self):
        (self.wt / "src" / "more.py").write_text("y\n", encoding="utf-8")
        cp = self.pre()
        self.assertEqual(cp.returncode, 1)
        self.assertIn("outside the plan folder", self.first(cp))
        self.assertIn("src/more.py", cp.stdout)

    def test_a_sibling_merge_asks_for_a_resync(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        other = self.root / "other"
        git(self.root, "clone", "-b", PLAN_BRANCH, str(self.origin), str(other))
        (other / "w.txt").write_text("w\n", encoding="utf-8")
        git(other, "add", "w.txt")
        git(other, "commit", "-m", "S2: writer (#2)")
        git(other, "push", "origin", PLAN_BRANCH)
        cp = self.pre()
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertIn("re-sync: origin/plan-demo has 1 commit(s)", cp.stdout)

    def test_a_result_with_a_pipe_is_refused(self):
        args = [sys.executable, str(SCRIPT), "pre-merge", "--slug", SLUG, "--stage", "S1",
                "--verified", "yes", "--result", "a | b", "--title", "t", "--body-file", str(self.body)]
        cp = subprocess.run(args, cwd=self.wt, capture_output=True, text=True, env=self.env)
        self.assertEqual(cp.returncode, 2)

    def test_a_stage_in_another_repository_stops(self):
        cp = self.pre(stage="S3")
        self.assertEqual(cp.returncode, 1)
        self.assertIn("lives in repository api", self.first(cp))
        self.assertIn(".plan/protocol-by-hand.md", cp.stdout)


class Evidence(FinishCase):
    def assert_stops(self, text=None):
        if text is not None:
            self.notes("S1", text)
        ledger = self.wt / ".plan" / "LEDGER.md"
        before = ledger.read_text(encoding="utf-8")
        head = git(self.wt, "rev-parse", "HEAD").stdout
        cp = self.pre(root=self.fake_plugin())
        self.assertEqual(cp.returncode, 1, cp.stdout + cp.stderr)
        self.assertTrue(self.first(cp).startswith("STOP: S1"), cp.stdout)
        self.assertIn("`### S1` notes block", cp.stdout)
        self.assertIn("Done before the stop: nothing", cp.stdout)
        self.assertEqual(ledger.read_text(encoding="utf-8"), before)
        self.assertEqual(git(self.wt, "rev-parse", "HEAD").stdout, head)
        self.assertEqual(git(self.clone, "ls-remote", "origin", STAGE_BRANCH).stdout, "")

    def assert_passes(self, *extra):
        cp = self.pre(*extra, root=self.fake_plugin())
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)

    def test_an_empty_block_stops(self):
        self.assert_stops()

    def test_only_the_bookkeeping_lines_stops(self):
        self.assert_stops(f"{ACTUALS}\nArtifacts check: match\n")

    def test_only_a_waiver_stops(self):
        self.assert_stops("Actuals waived: no transcript\n")

    def test_only_an_added_by_line_stops(self):
        self.assert_stops("Added by S0 — a gap — referee: add\n")

    def test_only_a_parked_list_stops(self):
        self.assert_stops("#### Parked\n- a CSV reader\n\n- a TSV reader\n")

    def test_only_a_bare_heading_stops(self):
        self.assert_stops("#### Acceptance\n")

    def test_a_line_of_evidence_passes(self):
        self.notes("S1", "3 passed.\n")
        self.assert_passes()

    def test_evidence_under_a_heading_after_the_parked_list_passes(self):
        self.notes("S1", "#### Parked\n- a CSV reader\n\n#### Acceptance\n3 passed.\n")
        self.assert_passes()

    def test_an_empty_block_passes_unverified(self):
        self.assert_passes("--verified", "no")


class AfterMerge(FinishCase):
    def test_before_the_merge_stops_and_writes_nothing(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        self.pre(root=self.fake_plugin())
        cp = self.after()
        self.assertEqual(cp.returncode, 1)
        self.assertIn("reads `todo`, not `doing`", self.first(cp))
        self.assertIn("| todo |", self.row(self.plan_ledger()))

    def test_records_done_with_parked_entries(self):
        root = self.fake_plugin()
        self.notes("S1", "Evidence.\n\n#### Parked\n- a CSV reader\n")
        self.pre(root=root)
        self.squash_merge()
        cp = self.after(root=root)
        self.assertEqual(cp.returncode, 1, cp.stdout)
        self.assertIn("no --parked-file", self.first(cp))
        entry = self.root / "entry.md"
        entry.write_text(ENTRY, encoding="utf-8")
        cp = self.after("--parked-file", str(entry), root=root)
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertEqual(self.first(cp), "OK", cp.stdout)
        self.assertIn("| done | yes |", self.row(self.plan_ledger()))
        parked = git(self.clone, "show", f"origin/{PLAN_BRANCH}:.plan/PARKED.md").stdout
        self.assertLess(parked.index("\n### CSV reader\n"), parked.index("\n## Proposed issue set\n"))
        self.assertIn(f"git worktree remove {self.wt}", cp.stdout)
        self.assertTrue(self.wt.exists(), "the script never removes a worktree")
        again = self.after("--parked-file", str(entry), root=root)
        self.assertIn("already reads `done`", again.stdout)
        self.assertEqual(parked, git(self.clone, "show", f"origin/{PLAN_BRANCH}:.plan/PARKED.md").stdout)

    def test_no_actuals_line_stops_before_done(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        self.pre(root=self.fake_plugin())
        led = self.wt / ".plan" / "LEDGER.md"
        led.write_text("\n".join(l for l in led.read_text(encoding="utf-8").splitlines()
                                 if not l.startswith("Actuals")) + "\n", encoding="utf-8")
        git(self.wt, "commit", "-am", "drop actuals")
        git(self.wt, "push", "origin", STAGE_BRANCH)
        self.squash_merge()
        cp = self.after()
        self.assertEqual(cp.returncode, 1)
        self.assertIn("estimates check failed", self.first(cp))
        self.assertIn("| doing |", self.row(self.plan_ledger()))

    def test_a_sibling_winning_the_push_race_is_replayed(self):
        self.notes("S1", "Acceptance: 3 passed.\n")
        root = self.fake_plugin()
        self.pre(root=root)
        self.squash_merge()
        other = self.root / "other"
        git(self.root, "clone", "-b", PLAN_BRANCH, str(self.origin), str(other))
        hook = self.clone / ".git" / "hooks" / "pre-push"
        marker = self.root / "raced"
        hook.write_text(
            "#!/bin/sh\n"
            f"[ -e '{marker}' ] && exit 0\n"
            f"touch '{marker}'\n"
            f"cd '{other}' && echo s > s2.txt && git add s2.txt && git commit -qm 'S2 (#2)' "
            f"&& git push -q origin {PLAN_BRANCH}\n",
            encoding="utf-8")
        hook.chmod(0o755)
        cp = self.after(root=root)
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertIn("after 1 replay(s)", cp.stdout)
        log = git(self.clone, "log", "--format=%s", f"origin/{PLAN_BRANCH}", "-3").stdout.splitlines()
        self.assertEqual(log[:2], ["chore(plan): record S1 done", "S2 (#2)"])

    def test_sf_ignores_a_parked_file(self):
        sf = self.root / "repo-sf"
        git(self.clone, "worktree", "add", str(sf), "-b", f"{PLAN_BRANCH}-sf", PLAN_BRANCH)
        self.notes("SF", "Acceptance: 3 passed.\n", where=sf)
        self.pre(cwd=sf, stage="SF", root=self.fake_plugin())
        git(self.clone, "merge", "--squash", f"{PLAN_BRANCH}-sf")
        git(self.clone, "commit", "-m", "SF (#9)")
        git(self.clone, "push", "origin", PLAN_BRANCH)
        entry = self.root / "entry.md"
        entry.write_text(ENTRY, encoding="utf-8")
        cp = self.after("--parked-file", str(entry), stage="SF", cwd=sf)
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertIn("parked file ignored", cp.stdout)
        self.assertIn("| done |", self.row(self.plan_ledger(), "SF"))


if __name__ == "__main__":
    unittest.main()

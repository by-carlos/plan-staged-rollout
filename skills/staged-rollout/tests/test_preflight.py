"""Tests for scripts/preflight.py — the stage preflight in one call.

Each test builds a throwaway bare origin and a clone parked on the plan
branch, puts a fake `gh` first on PATH (it answers `gh pr list` from a JSON
file), runs the script from the clone or a stage worktree, and checks the
verdict line and the reason or report lines under it.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "preflight.py"
TEMPLATES = SKILL / "references" / "templates"
SLUG = "demo"
PLAN_BRANCH = f"plan-{SLUG}"

PLAN = """\
# demo — plan & protocol

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate |
|---|---|---|---|---|---|---|---|---|
| S0 Keystone | `stage-0-keystone.md` | — | direct | inline | opus | high | auto | 1–2h |
| S1 Parser | `stage-1-parser.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h |
| S2 Writer | `stage-2-writer.md` | S0 | direct | inline | sonnet | medium | auto | 1–2h |
| SF Plan review | `stage-f-review.md` | S1, S2 | direct | inline | opus | high | auto | 0.5–1h |

## Frozen decisions

D-1 keep it small.
"""

LEDGER = """\
# demo — build ledger

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Keystone | {S0} | yes | 2026-12-01 | keystone |
| S1 Parser | {S1} | — | — | — |
| S2 Writer | {S2} | — | — | — |
| SF Plan review | todo | — | — | — |

## Notes

### S0 Keystone

S0 evidence.

### S1 Parser

### S2 Writer
"""

FAKE_GH = """\
#!/usr/bin/env python3
import json, os, sys
if os.environ.get("FAKE_GH_FAIL"):
    print("gh: not logged in", file=sys.stderr)
    sys.exit(1)
args = sys.argv[1:]
def opt(name):
    return args[args.index(name) + 1] if name in args else None
prs = json.load(open(os.environ["FAKE_GH_PRS"], encoding="utf-8"))
base, state = opt("--base"), opt("--state") or "open"
out = [p for p in prs
       if (base is None or p["baseRefName"] == base)
       and (state == "all" or p["state"].lower() == state)]
print(json.dumps(out))
"""


def git(cwd, *args, check=True):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd, capture_output=True, text=True, check=check,
    )


class PreflightCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.origin = self.root / "origin.git"
        self.clone = self.root / "repo"
        git(self.root, "init", "--bare", "-b", "main", str(self.origin))
        git(self.root, "clone", str(self.origin), str(self.clone))
        (self.clone / "README.md").write_text("demo\n", encoding="utf-8")
        git(self.clone, "add", "README.md")
        git(self.clone, "commit", "-m", "init")
        git(self.clone, "push", "-u", "origin", "main")
        git(self.clone, "checkout", "-b", PLAN_BRANCH)
        self.write_plan(S0="done", S1="todo", S2="todo")
        git(self.clone, "push", "-u", "origin", PLAN_BRANCH)
        bindir = self.root / "bin"
        bindir.mkdir()
        gh = bindir / "gh"
        gh.write_text(FAKE_GH, encoding="utf-8")
        gh.chmod(0o755)
        self.prs_file = self.root / "prs.json"
        self.set_prs([])
        self.env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
                        FAKE_GH_PRS=str(self.prs_file))

    # helpers -------------------------------------------------------------
    def write_plan(self, commit_msg="plan", **rows):
        plan = self.clone / ".plan"
        plan.mkdir(exist_ok=True)
        (plan / "PLAN.md").write_text(PLAN, encoding="utf-8")
        (plan / "LEDGER.md").write_text(LEDGER.format(**rows), encoding="utf-8")
        git(self.clone, "add", ".plan")
        git(self.clone, "commit", "-m", commit_msg)

    def set_prs(self, prs):
        self.prs_file.write_text(json.dumps(prs), encoding="utf-8")

    def pr(self, number, head, state, base=PLAN_BRANCH):
        return {"number": number, "headRefName": head, "baseRefName": base,
                "state": state, "url": f"https://example.invalid/pull/{number}"}

    def stage_branch(self, sid_suffix, *, worktree=False, push=False, commit=True):
        branch = f"{PLAN_BRANCH}-s{sid_suffix}"
        if worktree:
            path = self.root / f"repo-s{sid_suffix}"
            git(self.clone, "worktree", "add", str(path), "-b", branch, PLAN_BRANCH)
        else:
            path = None
            git(self.clone, "branch", branch, PLAN_BRANCH)
        if commit:
            where = path or self.clone
            if path is None:
                tmp = self.root / f"tmp-s{sid_suffix}"
                git(self.clone, "worktree", "add", str(tmp), branch)
                where = tmp
            (where / f"work-{sid_suffix}.txt").write_text("w\n", encoding="utf-8")
            git(where, "add", ".")
            git(where, "commit", "-m", f"work {sid_suffix}")
            if push:
                git(where, "push", "-u", "origin", branch)
            if path is None:
                git(self.clone, "worktree", "remove", str(tmp))
        return branch, path

    def run_pf(self, stage="S1", cwd=None, script=SCRIPT):
        cp = subprocess.run(
            [sys.executable, str(script), "--slug", SLUG, "--stage", stage],
            cwd=cwd or self.clone, capture_output=True, text=True, env=self.env,
        )
        return cp

    def first(self, cp):
        return cp.stdout.splitlines()[0] if cp.stdout else cp.stderr


class Verdicts(PreflightCase):
    def test_ok_prints_the_slice(self):
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertEqual(self.first(cp), "OK")
        self.assertIn("LEDGER SLICE for S1", cp.stdout)
        self.assertIn("Checked:", cp.stdout)

    def test_fast_forwards_a_behind_plan_branch(self):
        other = self.root / "other"
        git(self.root, "clone", "-b", PLAN_BRANCH, str(self.origin), str(other))
        (other / "x.txt").write_text("x\n", encoding="utf-8")
        git(other, "add", "x.txt")
        git(other, "commit", "-m", "remote")
        git(other, "push", "origin", PLAN_BRANCH)
        cp = self.run_pf()
        self.assertEqual(self.first(cp), "OK", cp.stdout)
        self.assertTrue((self.clone / "x.txt").exists())

    def test_ahead_plan_branch_stops(self):
        (self.clone / "y.txt").write_text("y\n", encoding="utf-8")
        git(self.clone, "add", "y.txt")
        git(self.clone, "commit", "-m", "unpushed")
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 1)
        self.assertTrue(self.first(cp).startswith("STOP:"), cp.stdout)
        self.assertIn("1 unpushed commit", self.first(cp))
        # The check the protocol documents is the one the script runs.
        self.assertIn('"rev-list", "--count", f"origin/{self.branch}..{self.branch}"',
                      SCRIPT.read_text(encoding="utf-8"))

    def test_untracked_plan_stops(self):
        git(self.clone, "rm", "-r", "--cached", "-q", ".plan")
        (self.clone / ".gitignore").write_text(".plan/\n", encoding="utf-8")
        git(self.clone, "add", ".gitignore")
        git(self.clone, "commit", "-m", "ignore plan")
        git(self.clone, "push")
        cp = self.run_pf()
        self.assertTrue(self.first(cp).startswith("STOP: .plan/PLAN.md is not tracked"), cp.stdout)
        self.assertIn(".gitignore", cp.stdout)

    def test_no_upstream_stops_with_the_push(self):
        git(self.clone, "branch", "--unset-upstream", PLAN_BRANCH)
        cp = self.run_pf()
        self.assertIn("has no upstream", self.first(cp))
        self.assertIn(f"git push -u origin {PLAN_BRANCH}", cp.stdout)

    def test_dirty_clone_stops(self):
        (self.clone / "README.md").write_text("changed\n", encoding="utf-8")
        cp = self.run_pf()
        self.assertTrue(self.first(cp).startswith("STOP: this tree"), cp.stdout)
        self.assertIn("README.md", cp.stdout)

    def test_clone_on_a_stage_branch_stops(self):
        git(self.clone, "checkout", "-q", "-b", f"{PLAN_BRANCH}-s1")
        git(self.clone, "push", "-q", "-u", "origin", f"{PLAN_BRANCH}-s1")
        cp = self.run_pf()
        self.assertIn("S1's stage branch", self.first(cp))

    def test_gh_failure_stops(self):
        self.env["FAKE_GH_FAIL"] = "1"
        cp = self.run_pf()
        self.assertIn("cannot read pull request state", self.first(cp))

    def test_unknown_stage_is_a_usage_error(self):
        cp = self.run_pf(stage="S9")
        self.assertEqual(cp.returncode, 2)
        self.assertIn("not in PLAN.md's stage index", cp.stderr)


class Reconcile(PreflightCase):
    def test_done_row_with_open_pr_is_drift(self):
        self.set_prs([self.pr(5, f"{PLAN_BRANCH}-s0", "OPEN")])
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 1)
        self.assertIn("drift: S0's row reads `done` but its PR #5 is open", self.first(cp))

    def test_pr_based_on_main_is_drift(self):
        self.set_prs([self.pr(6, f"{PLAN_BRANCH}-s2", "OPEN", base="main")])
        cp = self.run_pf()
        self.assertIn("is based on main", self.first(cp))

    def test_doing_row_with_merged_pr_self_heals(self):
        self.write_plan(S0="done", S1="todo", S2="doing", commit_msg="s2 doing")
        git(self.clone, "push")
        self.set_prs([self.pr(7, f"{PLAN_BRANCH}-s2", "MERGED")])
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 0, cp.stdout)
        self.assertTrue(self.first(cp).startswith("REPORT: 1 item"), cp.stdout)
        self.assertIn("self-healing: S2's row reads `doing` and its PR #7 is merged", cp.stdout)
        self.assertNotIn("skip to finish step 6", cp.stdout)

    def test_own_stage_self_heal_says_it_is_finished(self):
        self.write_plan(S0="done", S1="doing", S2="todo", commit_msg="s1 doing")
        git(self.clone, "push")
        self.set_prs([self.pr(8, f"{PLAN_BRANCH}-s1", "MERGED")])
        cp = self.run_pf()
        self.assertIn("skip to finish step 6", cp.stdout)

    def test_other_stage_branch_is_a_live_sibling(self):
        self.stage_branch("2", worktree=True)
        self.set_prs([self.pr(9, f"{PLAN_BRANCH}-s2", "OPEN")])
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 0, cp.stdout)
        self.assertIn("live sibling: S2 (row `todo`)", cp.stdout)
        self.assertIn("open PR #9", cp.stdout)

    def test_own_todo_stage_with_commits_is_a_crashed_attempt(self):
        self.stage_branch("1")
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 1)
        self.assertIn("drift: this session's stage S1 reads `todo` but already has branch", self.first(cp))

    def test_session_in_its_own_worktree_resumes(self):
        _, path = self.stage_branch("1", worktree=True)
        cp = self.run_pf(cwd=path)
        self.assertEqual(cp.returncode, 0, cp.stdout)
        self.assertIn("resume: S1's branch", cp.stdout)
        self.assertIn("in S1's worktree", cp.stdout)

    def test_session_in_another_stages_worktree_stops(self):
        _, path = self.stage_branch("2", worktree=True)
        cp = self.run_pf(cwd=path)
        self.assertIn("not S1's stage branch", self.first(cp))

    def test_worktree_of_a_done_stage_is_an_orphan(self):
        self.stage_branch("0", worktree=True)
        self.set_prs([self.pr(3, f"{PLAN_BRANCH}-s0", "MERGED")])
        cp = self.run_pf()
        self.assertEqual(cp.returncode, 0, cp.stdout)
        self.assertIn("orphan worktree:", cp.stdout)

    def test_unrelated_worktree_is_ignored(self):
        git(self.clone, "worktree", "add", str(self.root / "elsewhere"), "-b", "feature-x", "main")
        cp = self.run_pf()
        self.assertEqual(self.first(cp), "OK", cp.stdout)

    def test_blocked_section_is_reported(self):
        (self.clone / ".plan" / "BLOCKED.md").write_text(
            "# Blocked\n\n### S2 Writer\n\nWaiting on a key.\n", encoding="utf-8")
        git(self.clone, "add", ".plan")
        git(self.clone, "commit", "-m", "block")
        git(self.clone, "push")
        cp = self.run_pf()
        self.assertIn("block: S2 — a section in .plan/BLOCKED.md", cp.stdout)


class Brief(PreflightCase):
    def stamp(self, value):
        (self.clone / ".plan" / "BRIEF.md").write_text(
            f"Generated from PLAN.md @ {value} — do not edit\n# demo — plan brief\n", encoding="utf-8")
        git(self.clone, "add", ".plan")
        git(self.clone, "commit", "-m", "brief")
        git(self.clone, "push")

    def test_current_brief_passes(self):
        blob = git(self.clone, "hash-object", ".plan/PLAN.md").stdout.strip()[:12]
        self.stamp(blob)
        cp = self.run_pf()
        self.assertEqual(self.first(cp), "OK", cp.stdout)
        self.assertIn("brief current", cp.stdout)

    def test_stale_brief_is_reported(self):
        self.stamp("000000000000")
        cp = self.run_pf()
        self.assertIn("stale brief:", cp.stdout)


class PlanCopy(PreflightCase):
    def test_copy_in_plan_folder_runs_with_its_slice_beside_it(self):
        for name in ("preflight.py", "ledger_slice.py"):
            shutil.copy(SKILL / "scripts" / name, self.clone / ".plan" / name)
        git(self.clone, "add", ".plan")
        git(self.clone, "commit", "-m", "scripts")
        git(self.clone, "push")
        cp = self.run_pf(script=self.clone / ".plan" / "preflight.py")
        self.assertEqual(self.first(cp), "OK", cp.stdout + cp.stderr)

    def test_closeout_runs_it_as_the_final_review_stage(self):
        """`/plan-close` has no stage of its own and passes SF."""
        self.write_plan(S0="done", S1="done", S2="done")
        ledger = self.clone / ".plan" / "LEDGER.md"
        ledger.write_text(ledger.read_text(encoding="utf-8").replace(
            "| SF Plan review | todo |", "| SF Plan review | done |"), encoding="utf-8")
        git(self.clone, "commit", "-am", "all done")
        git(self.clone, "push")
        cp = self.run_pf(stage="SF")
        self.assertEqual(self.first(cp), "OK", cp.stdout + cp.stderr)
        self.set_prs([self.pr(7, f"{PLAN_BRANCH}-s1", "OPEN")])
        cp = self.run_pf(stage="SF")
        self.assertIn("STOP: drift: S1's row reads `done`", self.first(cp))
        text = (SKILL.parents[1] / "commands" / "plan-close.md").read_text(encoding="utf-8")
        self.assertIn("`--stage SF`", text)

    def test_template_step_0_runs_the_script(self):
        text = (TEMPLATES / "PLAN.md").read_text(encoding="utf-8")
        self.assertIn(".plan/preflight.py --slug <slug> --stage <id>", text)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""The final review's findings sort and its one fix round (D-11, D-10).

    python3 -m unittest discover -s skills/staged-rollout/tests -p 'test_fix_round*.py' -v
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import critical_paths as cp  # noqa: E402
import run_review as rr  # noqa: E402

RISK_TEXT = cp.RISK_PATHS.read_text(encoding="utf-8")
GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
TO_END = "# plan\n\nPlan flags: `run: to-end` · `merge: auto`\n"
WATCH = "# plan\n\nPlan flags: `merge: auto`\n"


def frozen() -> dict:
    record = {"commit": "", "default_branch": "", "plugin": cp.parse_risk_paths(RISK_TEXT),
              "plan": [], "owner": []}
    return cp.rebuild(Path("."), record)


def finding(title: str, *, kind="defect", paths=("src/app.py",), introduced="run", extra="") -> str:
    ticks = ", ".join(f"`{p}`" for p in paths)
    return (f"## Finding: {title}\n- Kind: {kind}\n- Paths: {ticks}\n- Introduced: {introduced}\n"
            f"- Where to look: `{paths[0] if paths else '-'}`\n{extra}")


def one(text: str) -> dict:
    return rr.parse_findings(text)[0]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *GIT_ID, *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def run(argv: list[str]) -> tuple[int, dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = rr.main(argv)
    return code, json.loads(out.getvalue())


class Sort(unittest.TestCase):
    run_files = {"src/app.py", "src/util.py"}

    def test_a_clear_defect_in_the_runs_own_file_is_fixable(self):
        self.assertEqual(rr.sort_finding(one(finding("off by one")), self.run_files, frozen()),
                         ("fixable", ""))

    def test_a_pre_existing_issue_is_raise_only(self):
        kind, why = rr.sort_finding(one(finding("old bug", introduced="before")), self.run_files, frozen())
        self.assertEqual((kind, why), ("raise", "it predates the plan"))

    def test_design_taste_and_defaults_are_raise_only(self):
        for k, why in (("design", "design or taste"), ("taste", "design or taste"),
                       ("default", "it changes a default")):
            self.assertEqual(rr.sort_finding(one(finding("x", kind=k)), self.run_files, frozen()),
                             ("raise", why))

    def test_a_file_outside_the_run_and_a_critical_area_are_raise_only(self):
        kind, why = rr.sort_finding(one(finding("x", paths=("lib/other.py",))), self.run_files, frozen())
        self.assertEqual(kind, "raise")
        self.assertIn("outside the run's own files", why)
        kind, why = rr.sort_finding(one(finding("x", paths=(".claude/settings.json",))),
                                    self.run_files | {".claude/settings.json"}, frozen())
        self.assertEqual(kind, "raise")
        self.assertIn("critical area", why)

    def test_an_incomplete_finding_and_a_second_review_finding_are_raise_only(self):
        self.assertEqual(rr.sort_finding(one("## Finding: vague\n- Kind: defect\n"), self.run_files, None)[0],
                         "raise")
        kind, why = rr.sort_finding(one(finding("late", extra="- Round: second\n")), self.run_files, None)
        self.assertEqual((kind, why), ("raise", "found by the second review, which only raises"))


class ReworkLimit(unittest.TestCase):
    def findings(self, n: int) -> list[dict]:
        return rr.parse_findings("\n".join(finding(f"bug {i}") for i in range(n)))

    def test_at_the_limit_every_fix_goes_to_the_round(self):
        plan = rr.plan_fix_round(self.findings(rr.REWORK_LIMIT), {"src/app.py"}, frozen(), True)
        self.assertEqual(plan["verdict"], "fix")
        self.assertEqual(len(plan["fix"]), rr.REWORK_LIMIT)
        self.assertEqual(plan["raise"], [])

    def test_above_the_limit_no_fix_is_made_and_needs_rework_is_raised(self):
        plan = rr.plan_fix_round(self.findings(rr.REWORK_LIMIT + 1), {"src/app.py"}, frozen(), True)
        self.assertEqual(plan["verdict"], "rework")
        self.assertEqual(plan["fix"], [])
        self.assertEqual(len(plan["raise"]), rr.REWORK_LIMIT + 1)
        self.assertTrue(all(why == rr.NEEDS_REWORK for _, why in plan["raise"]))
        self.assertTrue(plan["line"].startswith(rr.NEEDS_REWORK))

    def test_the_limit_is_d10s_value(self):
        self.assertEqual(rr.REWORK_LIMIT, 5)

    def test_raise_only_findings_do_not_count_against_the_limit(self):
        text = "\n".join([finding(f"bug {i}") for i in range(rr.REWORK_LIMIT)]
                         + [finding(f"old {i}", introduced="before") for i in range(3)])
        plan = rr.plan_fix_round(rr.parse_findings(text), {"src/app.py"}, frozen(), True)
        self.assertEqual((plan["verdict"], len(plan["fix"]), len(plan["raise"])), ("fix", rr.REWORK_LIMIT, 3))


class WithoutTheFlag(unittest.TestCase):
    def test_a_plan_without_run_to_end_keeps_todays_refusal(self):
        plan = rr.plan_fix_round(rr.parse_findings(finding("bug")), {"src/app.py"}, frozen(), False)
        self.assertEqual((plan["verdict"], plan["fix"]), ("refused", []))
        self.assertIn("`Fix:` stage with a person present", plan["line"])


class FixDiff(unittest.TestCase):
    def test_a_fix_touching_a_frozen_path_is_refused(self):
        reasons = rr.check_fix_diff([".claude/settings.json"], {".claude/settings.json"}, frozen())
        self.assertEqual(len(reasons), 1)
        self.assertIn("frozen critical path", reasons[0])

    def test_a_fix_outside_the_run_voids_the_round(self):
        reasons = rr.check_fix_diff(["src/app.py", "lib/other.py"], {"src/app.py"}, frozen())
        self.assertEqual(reasons, ["a fix touches `lib/other.py`, outside the run's own files"])
        self.assertEqual(rr.check_fix_diff(["src/app.py"], {"src/app.py"}, frozen()), [])


class SecondReview(unittest.TestCase):
    def test_only_the_findings_file_may_change(self):
        self.assertEqual(rr.second_review_edits([".plan/findings.md"]), [])
        self.assertEqual(rr.second_review_edits([".plan/findings.md", "src/app.py"]), ["src/app.py"])


class Commands(unittest.TestCase):
    """The three subcommands against a real repository: `main` holds the
    starting code; the run's branch changed `src/app.py`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-q", "-b", "main")
        for rel in ("src/app.py", "lib/other.py", ".claude/settings.json"):
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_text("start\n", encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "start")
        git(self.repo, "checkout", "-q", "-b", "plan-x")
        (self.repo / ".plan").mkdir()
        (self.repo / ".plan" / "PLAN.md").write_text(TO_END, encoding="utf-8")
        (self.repo / "src" / "app.py").write_text("the run's change\n", encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "the run")
        self.anchor = self.repo.parent / f"{self.repo.name}-critical.json"
        cp.save_anchor(self.anchor, {"commit": "", "default_branch": "main", "plan": [], "owner": [],
                                     "plugin": cp.parse_risk_paths(RISK_TEXT)})
        self.common = ["--plan-dir", str(self.repo / ".plan"), "--repo", str(self.repo),
                       "--base", "main", "--critical", str(self.anchor)]

    def tearDown(self):
        self.anchor.unlink(missing_ok=True)
        self.tmp.cleanup()

    def commit(self, rel: str, text: str) -> None:
        (self.repo / rel).write_text(text, encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", f"edit {rel}")

    def write_findings(self, text: str) -> None:
        (self.repo / ".plan" / "findings.md").write_text(text, encoding="utf-8")

    def test_fix_round_at_and_above_the_limit(self):
        self.write_findings("\n".join(finding(f"bug {i}") for i in range(rr.REWORK_LIMIT)))
        code, out = run(["fix-round", *self.common])
        self.assertEqual((code, out["verdict"], len(out["fix"])), (0, "fix", rr.REWORK_LIMIT))
        self.write_findings("\n".join(finding(f"bug {i}") for i in range(rr.REWORK_LIMIT + 1)))
        code, out = run(["fix-round", *self.common])
        self.assertEqual((code, out["verdict"], out["fix"]), (3, "rework", []))

    def test_fix_round_puts_a_pre_existing_issue_under_raise(self):
        self.write_findings(finding("bug") + "\n" + finding("old", paths=("lib/other.py",), introduced="before"))
        code, out = run(["fix-round", *self.common])
        self.assertEqual((code, out["fix"]), (0, ["bug"]))
        self.assertEqual(out["raise"], [{"title": "old", "why": "it predates the plan"}])

    def test_fix_round_without_the_flag_is_refused(self):
        (self.repo / ".plan" / "PLAN.md").write_text(WATCH, encoding="utf-8")
        self.write_findings(finding("bug"))
        code, out = run(["fix-round", *self.common])
        self.assertEqual((code, out["verdict"]), (3, "refused"))

    def test_fix_check_refuses_a_frozen_path_and_a_file_outside_the_run(self):
        since = git(self.repo, "rev-parse", "HEAD")
        self.commit("src/app.py", "fixed\n")
        code, out = run(["fix-check", *self.common, "--since", since])
        self.assertEqual((code, out["void"]), (0, False))
        self.commit(".claude/settings.json", "fixed\n")
        code, out = run(["fix-check", *self.common, "--since", since])
        self.assertEqual(code, 3)
        self.assertTrue(any("frozen critical path" in r for r in out["reasons"]))
        git(self.repo, "reset", "-q", "--hard", since)
        self.commit("lib/other.py", "fixed\n")
        code, out = run(["fix-check", *self.common, "--since", since])
        self.assertEqual(code, 3)
        self.assertEqual(out["reasons"], ["a fix touches `lib/other.py`, outside the run's own files"])

    def test_the_second_review_never_edits(self):
        since = git(self.repo, "rev-parse", "HEAD")
        self.write_findings(finding("late", extra="- Round: second\n"))
        args = ["second-review", "--plan-dir", str(self.repo / ".plan"), "--repo", str(self.repo),
                "--since", since]
        self.assertEqual(run(args)[0], 0)
        (self.repo / "src" / "app.py").write_text("edited by the reviewer\n", encoding="utf-8")
        code, out = run(args)
        self.assertEqual((code, out["edits"]), (3, ["src/app.py"]))
        git(self.repo, "checkout", "-q", "--", "src/app.py")
        self.commit("lib/other.py", "committed by the reviewer\n")
        code, out = run(args)
        self.assertEqual((code, out["edits"]), (3, ["lib/other.py"]))


class Section(unittest.TestCase):
    def test_the_review_lists_fixed_then_raised(self):
        text = (finding("off by one", extra="- Outcome: fixed `abc1234`\n") + "\n"
                + finding("old bug", introduced="before", extra="- Outcome: raised: it predates the plan\n"))
        f = rr.facts(slug="x", run="running", updated="now", stages=[], ledger={}, final={}, records=[],
                     parked=[], queue=[], refused=[], resume="r", findings=text)
        body = rr.render(f).split("## Review findings", 1)[1]
        self.assertLess(body.index("### Fixed"), body.index("off by one"))
        self.assertLess(body.index("off by one"), body.index("### Raised"))
        self.assertIn("- **old bug** — raised: it predates the plan", body)
        self.assertIn("  - Where to look: `src/app.py`", body)

    def test_no_findings_file_says_so(self):
        f = rr.facts(slug="x", run="running", updated="now", stages=[], ledger={}, final={}, records=[],
                     parked=[], queue=[], refused=[], resume="r")
        self.assertIn("None yet: the final review has not recorded findings.", rr.render(f))


if __name__ == "__main__":
    unittest.main()

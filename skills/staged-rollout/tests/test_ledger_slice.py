"""Tests for scripts/ledger_slice.py — the part of the ledger a stage reads."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_spec = importlib.util.spec_from_file_location("ledger_slice", SCRIPTS / "ledger_slice.py")
ls = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ls)

PLAN = """\
# Plan

## Stage index & dependencies

| Stage | File | Depends | mode | gate |
|---|---|---|---|---|
| S0 Keystone | stages/S0.md | — | solo | auto |
| S1 Parser | stages/S1.md | S0 | solo | auto |
| S2 Writer | stages/S2.md | S0 | solo | auto |
| S3 Joiner | stages/S3.md | S1, S2 | solo | auto |
| S4 Unrelated | stages/S4.md | S0 | solo | auto |
| SF Review | stages/SF.md | S3, S4 | solo | auto |

## Frozen decisions

D-1 keep it small.
"""

LEDGER = """\
# Sample — build ledger

Keep table rows to one line.

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Keystone | done | yes | 2026-09-01 | keystone built |
| S1 Parser | {s1} | yes | 2026-09-02 | parser |
| S2 Writer | done | yes | 2026-09-03 | writer |
| S3 Joiner | {s3} | — | — | — |
| S4 Unrelated | todo | — | — | — |
| SF Review | todo | — | — | — |

## Notes

One block per stage.

### S0 Keystone

S0 evidence: 14 tests pass.

#### Starting state

`lint` already fails on main.

#### As built

S0 detail only S0 needs.

### S1 Parser

S1 evidence: parser runbook text.

### S2 Writer

S2 evidence: writer.
Added by S1 (2026-09-02): follow-up from the parser.

### S3 Joiner

S3 own notes.

<!-- Guidance: write evidence, not adjectives.
Second guidance line. -->

### S4 Unrelated

S4 SECRET-UNRELATED detail.
Added by S2 (2026-09-03): split out of S2.

### SF Review

SF notes.

## Open questions

Q-1 who owns the webhook?
"""

BLOCKED = """\
# Blocked

### S2 Writer

Waiting on the review of the writer PR.
Branch: plan-x-s2
PR: https://example.invalid/pr/2

### S4 Unrelated

Waiting on S4's credentials.
"""


class SliceCase(unittest.TestCase):
    def make(self, *, s1="done", s3="doing", blocked: str | None = None) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name) / ".plan"
        d.mkdir()
        (d / "PLAN.md").write_text(PLAN, encoding="utf-8")
        (d / "LEDGER.md").write_text(LEDGER.format(s1=s1, s3=s3), encoding="utf-8")
        if blocked is not None:
            (d / "BLOCKED.md").write_text(blocked, encoding="utf-8")
        return d

    def slice(self, d: Path, stage: str) -> str:
        return ls.build(d, stage)

    def head(self, out: str) -> str:
        """The block section: everything before the status table."""
        return out.split("=== Status", 1)[0]


class NoDependencies(SliceCase):
    def test_keystone_has_own_block_and_nothing_else(self):
        out = self.slice(self.make(), "S0")
        self.assertIn("BLOCKED: no", out)
        self.assertIn("depends on no stage", out)
        self.assertIn("S0 evidence", out)
        self.assertIn("#### As built", out)
        for other in ("S1 evidence", "S2 evidence", "S3 own notes", "SECRET-UNRELATED"):
            self.assertNotIn(other, out)
        # Starting state is already in S0's own block; not printed twice.
        self.assertEqual(out.count("#### Starting state"), 1)


class SeveralDependencies(SliceCase):
    def test_own_and_each_dependency_block(self):
        out = self.slice(self.make(), "S3")
        for kept in ("S3 own notes", "S1 evidence", "S2 evidence"):
            self.assertIn(kept, out)
        self.assertNotIn("SECRET-UNRELATED", out)
        self.assertNotIn("S0 evidence", out)  # S0 is not a direct dependency
        self.assertLess(out.index("S3 own notes"), out.index("S1 evidence"))

    def test_whole_status_table_is_kept(self):
        out = self.slice(self.make(), "S3")
        for row in ("| S0 Keystone |", "| S4 Unrelated |", "| SF Review |"):
            self.assertIn(row, out)

    def test_plan_wide_parts_are_kept(self):
        out = self.slice(self.make(), "S3")
        self.assertIn("Keep table rows to one line.", out)  # preamble
        self.assertIn("One block per stage.", out)  # Notes intro
        self.assertIn("Second guidance line. -->", out)  # HTML guidance
        self.assertIn("Q-1 who owns the webhook?", out)  # other ## section
        self.assertIn("`lint` already fails on main.", out)  # S0 starting state
        self.assertNotIn("S0 detail only S0 needs", out)
        self.assertIn("S4: Added by S2 (2026-09-03): split out of S2.", out)
        self.assertIn("Left out: the notes blocks of S0, S4, SF.", out)

    def test_guidance_comment_is_not_glued_to_a_stage_block(self):
        out = self.slice(self.make(), "S3")
        s3 = out.split("=== Notes: S3", 1)[1].split("=== Notes: S1", 1)[0]
        self.assertNotIn("Guidance", s3)


class BlockedRowOnStage(SliceCase):
    def test_blocked_row_printed_first_with_runbook(self):
        out = self.slice(self.make(s3="blocked"), "S3")
        self.assertTrue(out.splitlines()[3].startswith("=== BLOCKED: yes"))
        head = self.head(out)
        self.assertIn("!!! BLOCKED: S3 (this stage) — its ledger row reads `blocked`.", head)
        self.assertIn("S3 own notes.", head)


class BlockedSectionWhileDoing(SliceCase):
    def test_blocked_md_section_on_stage_with_row_doing(self):
        blocked = "### S3 Joiner\n\nWaiting on CI for the joiner.\nBranch: plan-x-s3\n"
        out = self.slice(self.make(s3="doing", blocked=blocked), "S3")
        head = self.head(out)
        self.assertIn("BLOCKED: yes", head)
        self.assertIn("!!! BLOCKED: S3 (this stage) — a section in", head)
        self.assertIn("its ledger row reads `doing`", head)
        self.assertIn("Waiting on CI for the joiner.\nBranch: plan-x-s3", head)


class BlockOnDependency(SliceCase):
    def test_blocked_row_on_dependency(self):
        out = self.slice(self.make(s1="blocked"), "S3")
        head = self.head(out)
        self.assertIn("!!! BLOCKED: S1 (a stage S3 depends on)", head)
        self.assertIn("S1 evidence: parser runbook text.", head)

    def test_blocked_md_section_on_dependency(self):
        out = self.slice(self.make(blocked=BLOCKED), "S3")
        head = self.head(out)
        self.assertIn("!!! BLOCKED: S2 (a stage S3 depends on) — a section in", head)
        self.assertIn("PR: https://example.invalid/pr/2", head)
        # Another stage's section is not a block on S3, but stays listed.
        self.assertNotIn("S4's credentials", head)
        self.assertIn("Waiting on S4's credentials.", out)

    def test_block_on_unrelated_stage_is_not_reported_as_ours(self):
        out = self.slice(self.make(blocked="### S4 Unrelated\n\nWaiting.\n"), "S1")
        self.assertIn("BLOCKED: no", out)


class NoBlockedFile(SliceCase):
    def test_missing_blocked_md(self):
        d = self.make()
        self.assertFalse((d / "BLOCKED.md").exists())
        out = self.slice(d, "S3")
        self.assertIn("BLOCKED: no", out)


class FinalReview(SliceCase):
    def test_sf_gets_whole_ledger_after_blocks(self):
        out = self.slice(self.make(blocked=BLOCKED), "SF")
        self.assertIn("SECRET-UNRELATED", out)
        self.assertIn("S0 detail only S0 needs", out)
        self.assertLess(out.index("BLOCKED: yes"), out.index("# Sample — build ledger"))


class Cli(SliceCase):
    def test_stage_id_forms(self):
        for raw, want in (("3", "S3"), ("s3", "S3"), ("S12b", "S12b"), ("sf", "SF")):
            self.assertEqual(ls.norm_stage(raw), want)

    def test_unknown_stage_exits_2(self):
        d = self.make()
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = ls.main(["--plan-dir", str(d), "--stage", "S9"])
        self.assertEqual(code, 2)
        self.assertIn("not in PLAN.md's stage index", err.getvalue())

    def test_missing_plan_exits_2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = ls.main(["--plan-dir", "/no/such/plan", "--stage", "S1"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()

"""Tests for scripts/parked.py — where a stage's parked-work entry lands."""

from __future__ import annotations

import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "parked.py"
TEMPLATE = (ROOT / "references" / "templates" / "PARKED.md").read_text(encoding="utf-8")
_spec = importlib.util.spec_from_file_location("parked", SCRIPT)
parked = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(parked)


def entry(title, stage="S2"):
    return (
        f"### {title}\n"
        f"- **From:** {stage} · 2026-12-14\n"
        f"- **What:** retry the upload\n"
        f"  when the network drops.\n"
        f"- **Why parked:** out of scope\n"
    )


PROPOSED_SET = """\
### P1 — Retry uploads
- **Kind:** issue
- **Absorbs:** Retry uploads
- **Shared cause:** no retry policy
- **Links:** none
- **Body:** add one.

### Not proposed
- Old thing — already done

### For the closeout Lessons
- nothing this time
"""


def split(text):
    """(entries section, proposed section) of a PARKED.md, by its real headings."""
    head, proposed = text.split("\n## Proposed issue set\n")
    return head.split("\n## Entries\n")[1], proposed


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.plan = self.tmp / ".plan"
        self.plan.mkdir()
        self.file = self.plan / "PARKED.md"
        self.file.write_bytes(TEMPLATE.encode("utf-8"))

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = parked.main([*args, "--plan-dir", str(self.plan)])
        return code, out.getvalue(), err.getvalue()

    def append(self, text):
        src = self.tmp / "entry.md"
        src.write_bytes(text.encode("utf-8"))
        return self.run_cli("append", "--file", str(src))

    def read(self):
        return self.file.read_bytes().decode("utf-8")

    def assert_refused(self, text, needle):
        before = self.file.read_bytes()
        code, _, err = self.append(text)
        self.assertEqual(code, 2, err)
        self.assertIn(needle, err)
        self.assertEqual(self.file.read_bytes(), before)


class Append(Base):
    def test_entry_lands_in_entries_not_under_the_proposed_set(self):
        code, out, err = self.append(entry("Retry uploads"))
        self.assertEqual(code, 0, err)
        entries, proposed = split(self.read())
        self.assertIn(entry("Retry uploads"), entries)
        self.assertNotIn("Retry uploads", proposed)
        self.assertIn("appended 1", out)

    def test_nothing_else_in_the_file_changes(self):
        self.append(entry("Retry uploads"))
        self.assertEqual(self.read().replace(entry("Retry uploads") + "\n", ""), TEMPLATE)

    def test_later_entries_follow_earlier_ones_one_blank_line_apart(self):
        self.append(entry("First"))
        self.append(entry("Second", "S3"))
        entries, _ = split(self.read())
        self.assertIn(entry("First") + "\n" + entry("Second", "S3"), entries)
        self.assertNotIn("\n\n\n", self.read())

    def test_a_written_proposed_set_is_left_alone(self):
        self.file.write_text(TEMPLATE + "\n" + PROPOSED_SET, encoding="utf-8")
        self.append(entry("Late one"))
        entries, proposed = split(self.read())
        self.assertIn("### Late one", entries)
        self.assertTrue(proposed.endswith(PROPOSED_SET))

    def test_one_file_may_hold_several_entries(self):
        code, out, err = self.append(entry("First") + "\n" + entry("Second"))
        self.assertEqual(code, 0, err)
        entries, _ = split(self.read())
        self.assertIn(entry("First") + "\n" + entry("Second"), entries)
        self.assertIn("appended 2", out)

    def test_a_field_may_start_on_the_next_indented_line(self):
        text = entry("Wrapped").replace("**What:** retry the upload\n  when", "**What:**\n  retry when")
        code, _, err = self.append(text)
        self.assertEqual(code, 0, err)

    def test_an_inline_comment_marker_in_an_entry_hides_no_heading(self):
        self.append(entry("Marker").replace("out of scope", "the `<!--` marker is out of scope"))
        code, _, err = self.append(entry("After the marker"))
        self.assertEqual(code, 0, err)
        entries, _ = split(self.read())
        self.assertIn("### After the marker", entries)

    def test_a_heading_inside_a_code_fence_ends_no_section(self):
        fenced = entry("Fenced") + "  like so:\n```\n## Proposed issue set\n```\n"
        self.assertEqual(self.append(fenced)[0], 0)
        self.assertEqual(self.append(entry("Next"))[0], 0)
        text = self.read()
        self.assertLess(text.index("### Fenced"), text.index("### Next"))
        self.assertLess(text.index("### Next"), text.rindex("\n## Proposed issue set\n"))

    def test_crlf_line_endings_are_kept(self):
        self.file.write_bytes(TEMPLATE.replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(self.append(entry("Windows"))[0], 0)
        data = self.file.read_bytes()
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertIn(b"### Windows\r\n", data)

    def test_a_byte_order_mark_on_the_entry_file_is_ignored(self):
        code, _, err = self.append("﻿" + entry("Marked"))
        self.assertEqual(code, 0, err)


class Refusals(Base):
    def test_each_required_line_must_be_present(self):
        for field in ("From", "What", "Why parked"):
            with self.subTest(field=field):
                text = "".join(
                    ln for ln in entry("Partial").splitlines(True) if not ln.startswith(f"- **{field}:**")
                )
                self.assert_refused(text, f"**{field}:**")

    def test_a_required_line_with_no_text_is_refused(self):
        self.assert_refused(entry("Empty").replace("out of scope", ""), "empty")

    def test_one_bad_entry_stops_the_whole_file(self):
        self.assert_refused(entry("Good") + "\n### Bad\n- **From:** S2\n", "Bad")

    def test_a_file_with_no_entry_heading_is_refused(self):
        self.assert_refused("- **From:** S2\n", "### <title>")
        self.assert_refused("\n", "### <title>")

    def test_a_section_heading_inside_an_entry_is_refused(self):
        self.assert_refused(entry("Sectioned") + "\n## Notes\n", "## Notes")

    def test_an_unclosed_comment_or_fence_is_refused(self):
        self.assert_refused(entry("Open") + "<!-- todo\n", "never closed")
        self.assert_refused(entry("Open") + "```\ncode\n", "never closed")

    def test_a_title_already_listed_is_refused(self):
        self.append(entry("Once"))
        self.assert_refused(entry("Once", "S3"), "already")
        self.assert_refused(entry("Twice") + "\n" + entry("Twice"), "already")

    def test_the_commented_example_is_not_an_existing_entry(self):
        title = "<title: the work, in plain words>"
        self.assertIn(f"### {title}", TEMPLATE)
        self.assert_refused(entry(title), "real title")

    def test_a_plan_without_parked_md_is_refused(self):
        self.file.unlink()
        code, _, err = self.append(entry("Lost"))
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)
        self.assertFalse(self.file.exists())

    def test_a_parked_md_without_entries_heading_is_refused(self):
        self.file.write_text("# Parked work\n", encoding="utf-8")
        self.assert_refused(entry("Nowhere"), "## Entries")

    def test_a_missing_entry_file_is_refused(self):
        code, _, err = self.run_cli("append", "--file", str(self.tmp / "absent.md"))
        self.assertEqual(code, 2)
        self.assertIn("absent.md", err)


class Misplaced(Base):
    def misplace(self, *blocks, after=""):
        """A PARKED.md with entries added by hand at the end of the file."""
        self.file.write_text(TEMPLATE + after + "".join("\n" + b for b in blocks), encoding="utf-8")

    def test_check_names_an_entry_under_the_proposed_set(self):
        self.misplace(entry("Astray"), entry("P99 latency"))
        code, out, _ = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("Astray", out)
        self.assertIn("P99 latency", out)

    def test_an_analysis_of_its_own_is_clean(self):
        self.misplace(PROPOSED_SET)
        self.assertEqual(self.run_cli("check")[0], 0)
        before = self.file.read_bytes()
        code, out, _ = self.run_cli("repair")
        self.assertEqual(code, 0)
        self.assertIn("nothing to move", out)
        self.assertEqual(self.file.read_bytes(), before)

    def test_repair_moves_entries_back_word_for_word(self):
        self.append(entry("Kept"))
        self.file.write_text(
            self.read() + "\n" + PROPOSED_SET + "\n" + entry("Astray") + "\n" + entry("Also astray"),
            encoding="utf-8",
        )
        code, out, err = self.run_cli("repair")
        self.assertEqual(code, 0, err)
        self.assertIn("moved 2", out)
        entries, proposed = split(self.read())
        self.assertIn(entry("Kept") + "\n" + entry("Astray") + "\n" + entry("Also astray"), entries)
        self.assertTrue(proposed.endswith(PROPOSED_SET), proposed)
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_repair_moves_an_incomplete_entry_too(self):
        self.misplace("### Half\n- **Why parked:** a wait\n")
        self.assertEqual(self.run_cli("repair")[0], 0)
        self.assertIn("### Half", split(self.read())[0])


class CopiedIntoAPlan(Base):
    def test_the_copy_in_the_plan_folder_runs_alone_and_reads_stdin(self):
        shutil.copy(SCRIPT, self.plan / "parked.py")
        proc = subprocess.run(
            [sys.executable, "-I", ".plan/parked.py", "append", "--file", "-"],
            input=entry("From stdin — café").encode("utf-8"),
            cwd=self.tmp,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("### From stdin — café", split(self.read())[0])


if __name__ == "__main__":
    unittest.main()

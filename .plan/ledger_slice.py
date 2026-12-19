#!/usr/bin/env python3
"""Print the part of a plan's ledger one stage session needs.

A stage session used to read `.plan/LEDGER.md` whole, though it needs only
its own entry, the entries of the stages it `depends` on, and anything
plan-wide. On a real plan most of the file is other stages' notes blocks.
This prints, in order:

  1. Every block on the stage or a stage it depends on, found in either
     place a block is recorded: a ledger row set to `blocked` (its runbook is
     that stage's notes block), or a `### S<N>` section in `.plan/BLOCKED.md`
     (written while the row still reads `todo` or `doing`). Each is printed
     verbatim, first, under a heading that cannot be missed.
  2. The whole `## Status` table, verbatim: preflight reconciles every row
     against branch and PR state, and a row is one line.
  3. This stage's notes block, then each dependency's, verbatim.
  4. Everything plan-wide, verbatim: the text before the first `##`
     heading, any `##` section other than Status and Notes, the Notes
     section's own text and HTML comments, any `###` notes block that is not
     a stage's, S0's `#### Starting state` (every stage compares its failing
     checks against it), every `Added by` line (the scope referee reads them
     all), and every other stage's `.plan/BLOCKED.md` section (preflight
     lists them all).

What is left out is only other stages' notes blocks; the last line names
them. The final review stage (`SF`) reads the whole ledger on its first
pass, so for `SF` the blocks come first and then the ledger whole.

Nothing here writes. Ledger writes are unchanged and go to
`.plan/LEDGER.md` itself; the line numbers printed beside the stage's row
and notes heading are there to edit it without reading it whole.

This file is also copied into each plan as `.plan/ledger_slice.py`, so a
cloud session with no plugin can run it. Standard library only.

Invoke as `python3 <path>/ledger_slice.py --stage S3 [--plan-dir .plan]`.

Exit codes: 0 printed; 2 usage/IO failure, or a stage the plan does not have.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

STAGE_RE = re.compile(r"^(S\d+[a-z]?|SF)\b")
DEP_RE = re.compile(r"S\d+[a-z]?|SF")
NO_VALUE = {"", "—", "-", "–"}
STARTING_STATE = "#### Starting state"


class SliceError(Exception):
    pass


def norm_stage(raw: str) -> str:
    s = raw.strip()
    if s.lower() in {"f", "sf"}:
        return "SF"
    if re.fullmatch(r"\d+[a-z]?", s):
        return "S" + s
    if re.fullmatch(r"[Ss]\d+[a-z]?", s):
        return "S" + s[1:]
    raise SliceError(f"stage {raw!r} is not a stage id such as S3, 3, S12b or SF")


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_depends(plan_text: str) -> dict[str, list[str]]:
    """Each stage's `depends` from PLAN.md's `## Stage index` table."""
    lines = plan_text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("## Stage index")), None)
    if start is None:
        raise SliceError("PLAN.md has no '## Stage index' section")
    header, deps = None, {}
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            if deps:
                break
            continue
        cells = split_row(line)
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if set(cells[0]) <= set("-: "):
            continue
        m = STAGE_RE.match(cells[0])
        if not m:
            continue
        cell = dict(zip(header, cells)).get("depends", "")
        deps[m.group(1)] = [] if cell in NO_VALUE else DEP_RE.findall(cell)
    if header is None or "depends" not in header:
        raise SliceError("the stage index has no `Depends` column")
    if not deps:
        raise SliceError("the stage index has no rows")
    return deps


class Ledger:
    """LEDGER.md split into the parts the slice is built from. Every part
    keeps its lines verbatim, with 1-based line numbers."""

    def __init__(self, text: str):
        self.lines = text.splitlines()
        self.preamble: list[int] = []          # before the first `## `
        self.status: list[int] = []            # the `## Status` section
        self.rows: dict[str, int] = {}         # stage id -> line index
        self.notes_own: list[int] = []         # Notes text outside any block
        self.blocks: dict[str, list[int]] = {}  # stage id -> its notes block
        self.other: list[list[int]] = []       # non-stage `###` blocks, other `##` sections
        self._parse()

    def _parse(self) -> None:
        section, target = None, self.preamble
        in_comment = False
        for i, line in enumerate(self.lines):
            if not in_comment and line.startswith("## "):
                section = line[3:].strip()
                if section == "Status":
                    target = self.status
                elif section == "Notes":
                    target = self.notes_own
                else:
                    target = []
                    self.other.append(target)
                target.append(i)
                continue
            if section == "Notes" and not in_comment and line.startswith("### "):
                m = STAGE_RE.match(line[4:].strip())
                if m:
                    target = self.blocks.setdefault(m.group(1), [])
                else:
                    target = []
                    self.other.append(target)
                target.append(i)
                continue
            # An HTML comment in Notes is writing guidance for every stage,
            # wherever it sits; keep it with the Notes section's own text.
            if section == "Notes" and (in_comment or line.lstrip().startswith("<!--")):
                self.notes_own.append(i)
                # Open until a line carries `-->`; a one-line comment closes itself.
                in_comment = "-->" not in line
                continue
            target.append(i)
            if section == "Status" and line.startswith("|"):
                m = STAGE_RE.match(split_row(line)[0])
                if m:
                    self.rows[m.group(1)] = i

    def status_of(self, sid: str) -> str | None:
        i = self.rows.get(sid)
        if i is None:
            return None
        cells = split_row(self.lines[i])
        return cells[1].strip("`* ").lower() if len(cells) > 1 else None

    def text(self, idx: list[int]) -> str:
        return "\n".join(self.lines[i] for i in idx).strip("\n")

    def starting_state(self) -> list[int]:
        block = self.blocks.get("S0", [])
        out, on = [], False
        for i in block:
            line = self.lines[i]
            if line.startswith("#### "):
                on = line.strip() == STARTING_STATE
            if on:
                out.append(i)
        return out


def parse_blocked(text: str) -> dict[str, str]:
    """`### S<N>` sections of BLOCKED.md, each verbatim."""
    sections: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if line.startswith("### "):
            m = STAGE_RE.match(line[4:].strip())
            current = sections.setdefault(m.group(1), []) if m else None
            if current is not None:
                current.append(line)
            continue
        if line.startswith(("## ", "# ")):
            current = None
            continue
        if current is not None:
            current.append(line)
    return {k: "\n".join(v).strip("\n") for k, v in sections.items()}


def build(plan_dir: Path, raw_stage: str) -> str:
    stage = norm_stage(raw_stage)
    try:
        plan_text = (plan_dir / "PLAN.md").read_text(encoding="utf-8")
        ledger_text = (plan_dir / "LEDGER.md").read_text(encoding="utf-8")
    except OSError as exc:
        raise SliceError(f"cannot read the plan: {exc}") from exc
    blocked_path = plan_dir / "BLOCKED.md"
    blocked_name = blocked_path.as_posix()
    try:
        blocked = parse_blocked(blocked_path.read_text(encoding="utf-8")) if blocked_path.exists() else {}
    except OSError as exc:
        raise SliceError(f"cannot read {blocked_name}: {exc}") from exc

    deps_of = parse_depends(plan_text)
    if stage not in deps_of:
        raise SliceError(f"{stage} is not in PLAN.md's stage index ({', '.join(deps_of)})")
    deps = list(dict.fromkeys(deps_of[stage]))
    led = Ledger(ledger_text)
    led_name = (plan_dir / "LEDGER.md").as_posix()

    out: list[str] = []
    out.append(f"LEDGER SLICE for {stage} — from {led_name} and {blocked_name}.")
    out.append(
        f"Read this in place of {led_name}. Writes still go to {led_name} itself."
    )
    out.append("")

    # 1. Blocks, first and unmistakable.
    found = []
    for sid in [stage] + deps:
        role = "this stage" if sid == stage else f"a stage {stage} depends on"
        row_status = led.status_of(sid)
        if row_status == "blocked":
            runbook = led.text(led.blocks.get(sid, [])) or "(no notes block for this stage in the ledger)"
            found.append(
                f"!!! BLOCKED: {sid} ({role}) — its ledger row reads `blocked`.\n"
                f"Row: {led.lines[led.rows[sid]]}\n"
                f"Runbook (its notes block, verbatim):\n{runbook}"
            )
        if sid in blocked:
            found.append(
                f"!!! BLOCKED: {sid} ({role}) — a section in {blocked_name}; "
                f"its ledger row reads `{row_status or 'no row'}`.\n"
                f"Section (verbatim):\n{blocked[sid]}"
            )
    if found:
        out.append(f"=== BLOCKED: yes — {len(found)} block(s) on {stage} or a stage it depends on ===")
        for item in found:
            out.append("")
            out.append(item)
    else:
        scope = f"{stage} or the stages it depends on ({', '.join(deps)})" if deps else f"{stage} (it depends on no stage)"
        out.append(f"=== BLOCKED: no — no block on {scope} ===")
    out.append("")

    if stage == "SF":
        out.append("=== The whole ledger (the final review stage reads all of it) ===")
        out.append(ledger_text.strip("\n"))
        others = {k: v for k, v in blocked.items() if k != stage and k not in deps}
        if others:
            out.append("")
            out.append(f"=== Other stages' sections in {blocked_name} ===")
            out.extend(f"\n{v}" for v in others.values())
        return "\n".join(out) + "\n"

    # 2. The status table.
    out.append(f"=== Status (every stage; {stage}'s row is {led_name} line "
               f"{led.rows[stage] + 1 if stage in led.rows else '— none'}) ===")
    out.append(led.text(led.status[1:]) if led.status else "(the ledger has no ## Status section)")
    out.append("")

    # 3. This stage's notes block, then each dependency's.
    for sid in [stage] + deps:
        idx = led.blocks.get(sid)
        role = "this stage" if sid == stage else "dependency"
        if idx:
            out.append(f"=== Notes: {sid} ({role}; {led_name} line {idx[0] + 1}) ===")
            out.append(led.text(idx))
        else:
            out.append(f"=== Notes: {sid} ({role}) — no notes block in the ledger ===")
        out.append("")

    # 4. Plan-wide.
    wide: list[str] = []
    if led.preamble and led.text(led.preamble):
        wide.append(led.text(led.preamble))
    if led.notes_own:
        wide.append(led.text(led.notes_own))
    for part in led.other:
        if led.text(part):
            wide.append(led.text(part))
    if "S0" != stage and "S0" not in deps:
        ss = led.starting_state()
        if ss:
            wide.append("From S0's notes block:\n" + led.text(ss))
    shown = {stage, *deps}
    added = [
        f"{sid}: {led.lines[i].strip()}"
        for sid, idx in led.blocks.items() if sid not in shown
        for i in idx if led.lines[i].lstrip().startswith("Added by")
    ]
    if added:
        wide.append("`Added by` lines in other stages' notes blocks:\n" + "\n".join(added))
    others = {k: v for k, v in blocked.items() if k not in shown}
    if others:
        wide.append(f"Other stages' sections in {blocked_name}:\n\n" + "\n\n".join(others.values()))
    out.append("=== Plan-wide (verbatim) ===")
    out.append("\n\n".join(wide) if wide else "(nothing plan-wide)")
    out.append("")

    left = [sid for sid in led.blocks if sid not in shown]
    out.append(
        "Left out: the notes blocks of " + ", ".join(left) + "." if left
        else "Left out: nothing — every notes block is shown above."
    )
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the ledger slice one stage session reads.")
    parser.add_argument("--stage", required=True, help="stage id: S3, 3, S12b or SF")
    parser.add_argument("--plan-dir", default=".plan", help="the plan folder (default .plan)")
    args = parser.parse_args(argv)
    try:
        text = build(Path(args.plan_dir), args.stage)
    except SliceError as exc:
        print(f"ledger_slice: {exc}", file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Put parked-work entries in the right section of a plan's `PARKED.md`.

`PARKED.md` holds the stages' entries under `## Entries`, followed by
`## Proposed issue set`, the last section, which the final review (SF)
rewrites from scratch. An entry added by hand at the end of the file lands in
that last section, where the rewrite loses it or it reads as a proposed issue.

  parked.py append --file <entry.md> [--plan-dir .plan]
      Add the file's `### <title>` blocks at the end of `## Entries`
      (`--file -` reads stdin). Each block needs `- **From:**`, `- **What:**`
      and `- **Why parked:**` with text, and a title not already listed. When
      any block is refused, nothing is written.
  parked.py check [--plan-dir .plan]
      Name every entry sitting under `## Proposed issue set`.
  parked.py repair [--plan-dir .plan]
      Move those entries back to the end of `## Entries`, word for word.

A heading inside an HTML comment or a code fence is text, not a heading.

This file is also copied into each plan as `.plan/parked.py`, so a cloud
session with no plugin can run it. Standard library only.

Exit codes: 0 done; 1 `check` found misplaced entries; 2 usage/IO failure, or
a refused entry.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ENTRIES = "## Entries"
PROPOSED = "## Proposed issue set"
REQUIRED = ("From", "What", "Why parked")
# SF's block per proposed issue (`parked-analysis.md`) and its closing subsections.
PROPOSED_RE = re.compile(r"^### (P\d+)\s*[\u2014\u2013:-]+\s*(\S.*)$")
PROPOSED_FIELDS = ("Kind", "Repository", "Absorbs", "Shared cause", "Links", "Body", "Plan outcome")
CLOSING = ("Not proposed", "For the closeout Lessons")


class ParkedError(Exception):
    pass


def scan(lines: list[str]) -> tuple[list[bool], bool]:
    """Which lines are live Markdown, and whether a comment or fence is left
    open. A comment or fence counts only when it starts at the margin, so a
    marker quoted inside an entry's text hides nothing."""
    live, closer = [], ""
    for line in lines:
        if closer:
            live.append(False)
            if (closer == "-->" and closer in line) or line.startswith(closer):
                closer = ""
        elif line.startswith("<!--"):
            live.append(False)
            closer = "" if "-->" in line else "-->"
        elif line.startswith(("```", "~~~")):
            live.append(False)
            closer = line[:3]
        else:
            live.append(True)
    return live, bool(closer)


def section(lines: list[str], heading: str) -> tuple[int, int] | None:
    """(heading line, end) of a `##` section."""
    live, _ = scan(lines)
    for start, line in enumerate(lines):
        if live[start] and line.rstrip() == heading:
            for end in range(start + 1, len(lines)):
                if live[end] and re.match(r"##?\s", lines[end]):
                    return start, end
            return start, len(lines)
    return None


def blocks(lines: list[str], lo: int, hi: int) -> list[tuple[int, int]]:
    """(start, end) of each `###` block in lines[lo:hi]."""
    live, _ = scan(lines)
    starts = [i for i in range(lo, hi) if live[i] and lines[i].startswith("### ")]
    return list(zip(starts, starts[1:] + [hi]))


def trimmed(block: list[str]) -> list[str]:
    end = len(block)
    while end and not block[end - 1].strip():
        end -= 1
    return block[:end]


def title_of(block: list[str]) -> str:
    return block[0][4:].strip()


def has_field(block: list[str], field: str) -> int | None:
    for i, line in enumerate(block):
        if line.startswith(f"- **{field}:**"):
            return i
    return None


def validate(block: list[str]) -> None:
    title = title_of(block)
    if not title or title.startswith("<"):
        raise ParkedError(f"the entry heading needs a real title, got {block[0]!r}")
    for field in REQUIRED:
        i = has_field(block, field)
        if i is None:
            raise ParkedError(f"entry {title!r} has no `- **{field}:**` line")
        inline = block[i].split(":**", 1)[1].strip()
        below = block[i + 1] if i + 1 < len(block) else ""
        if not inline and not (below.startswith((" ", "\t")) and below.strip()):
            raise ParkedError(f"entry {title!r}: `- **{field}:**` is empty")


def parse_entries(text: str) -> list[list[str]]:
    lines = text.splitlines()
    live, unclosed = scan(lines)
    if unclosed:
        raise ParkedError("the entry file opens a comment or code fence that is never closed")
    for i, line in enumerate(lines):
        if live[i] and re.match(r"##?\s", line):
            raise ParkedError(f"an entry cannot hold a section heading: {line!r}")
    found = blocks(lines, 0, len(lines))
    head = lines[: found[0][0]] if found else lines
    if not found or any(line.strip() for line in head):
        raise ParkedError("the entry file must be one or more blocks, each starting `### <title>`")
    entries = [trimmed(lines[s:e]) for s, e in found]
    for block in entries:
        validate(block)
    return entries


def load(plan_dir: Path) -> tuple[Path, list[str], str]:
    path = plan_dir / "PARKED.md"
    if not path.is_file():
        raise ParkedError(
            f"{path} does not exist (a plan scaffolded before PARKED.md keeps parked work in its ledger notes)"
        )
    text = path.read_bytes().decode("utf-8")
    return path, text.splitlines(), "\r\n" if "\r\n" in text else "\n"


def save(path: Path, lines: list[str], newline: str) -> None:
    path.write_bytes((newline.join(lines) + newline).encode("utf-8"))


def entries_section(lines: list[str]) -> tuple[int, int]:
    span = section(lines, ENTRIES)
    if span is None:
        raise ParkedError(f"PARKED.md has no `{ENTRIES}` heading")
    return span


def add_to_entries(lines: list[str], entries: list[list[str]]) -> list[str]:
    _, end = entries_section(lines)
    head = trimmed(lines[:end])
    for block in entries:
        head += ["", *block]
    return head + ([""] + lines[end:] if end < len(lines) else [])


def misplaced(lines: list[str]) -> list[tuple[int, int]]:
    """Entries under the proposed set. SF's own blocks carry neither line."""
    span = section(lines, PROPOSED)
    if span is None:
        return []
    return [
        (s, e)
        for s, e in blocks(lines, span[0] + 1, span[1])
        if any(has_field(lines[s:e], field) is not None for field in ("From", "Why parked"))
    ]


def went_to(block: list[str]) -> str:
    """What an entry's `Went to:` line says, '' while it is not filled."""
    i = has_field(block, "Went to")
    value = block[i].split(":**", 1)[1].strip() if i is not None else ""
    return "" if value.startswith("<") else value


def fields_of(block: list[str], names: tuple[str, ...]) -> dict[str, str]:
    """A block's `- **<name>:**` fields, each with the lines under it."""
    found: dict[str, list[str]] = {}
    name = ""
    for line in block[1:]:
        m = re.match(r"- \*\*([^*]+):\*\*\s*(.*)$", line)
        if m and m.group(1) in names:
            name = m.group(1)
            if name in found:
                raise ParkedError(f"{title_of(block)!r} has two `{name}:` lines")
            found[name] = [m.group(2)]
        elif name:
            found[name].append(line)
    out = {}
    for name, (first, *rest) in found.items():
        margin = min((len(x) - len(x.lstrip()) for x in rest if x.strip()), default=0)
        out[name] = "\n".join([first, *(x[margin:].rstrip() for x in rest)]).strip()
    return out


def proposed_issues(lines: list[str]) -> list[dict]:
    """SF's proposed issue set: one dict per `### P<n>` block, in the order
    written, with `id`, `title`, `kind`, `repository` ('' = the plan's own),
    `parent` and `relates` (other ids, or existing issue references), `body`
    (as it is filed) and `absorbs` (the entry titles it covers). Raises
    ParkedError on a block that cannot be read whole: filing part of a set
    would be a silent loss."""
    span = section(lines, PROPOSED)
    if span is None:
        return []
    start, end = entries_section(lines)
    # Longest first, so a title inside a longer one is not found there too.
    titles = sorted((title_of(lines[s:e]) for s, e in blocks(lines, start + 1, end)), key=len, reverse=True)
    out = []
    for s, e in blocks(lines, span[0] + 1, span[1]):
        block = trimmed(lines[s:e])
        if title_of(block) in CLOSING:
            continue
        m = PROPOSED_RE.match(block[0])
        if not m:
            raise ParkedError(f"{block[0]!r} is not a proposed issue (`### P<n> \u2014 <title>`)")
        got = fields_of(block, PROPOSED_FIELDS)
        if not got.get("Body"):
            raise ParkedError(f"{m.group(1)} has no `- **Body:**` text")
        if any(m.group(1) == other["id"] for other in out):
            raise ParkedError(f"{m.group(1)} appears twice")
        text, absorbs = got.get("Absorbs", ""), []
        for title in titles:
            if title in text:
                absorbs.append(title)
                text = text.replace(title, "\0")
        links = got.get("Links", "")
        parent = re.search(r"sub-issue of (P\d+)", links)
        body = got["Body"]
        if got.get("Plan outcome"):
            body += f"\n\n**Plan outcome:** {got['Plan outcome']}"
        repository = got.get("Repository", "").strip("` ")
        out.append({"id": m.group(1), "title": m.group(2).strip(), "kind": got.get("Kind", "issue"),
                    "repository": "" if repository.startswith("<") else repository,
                    "parent": parent.group(1) if parent else "",
                    "relates": re.findall(r"relates to `?(P\d+|(?:[\w.-]+/[\w.-]+)?#\d+|https://\S+/issues/\d+)", links),
                    "body": body, "absorbs": absorbs})
    ids = {p["id"] for p in out}
    for p in out:
        for other in [p["parent"], *p["relates"]]:
            if re.fullmatch(r"P\d+", other) and (other not in ids or other == p["id"]):
                raise ParkedError(f"{p['id']} links to {other}, which is not another proposed issue")
    return out


def unfiled(lines: list[str], issues: list[dict]) -> list[dict]:
    """The proposed issues with something left to file: one whose every
    absorbed entry says where it `Went to:` was dealt with already."""
    start, end = entries_section(lines)
    gone = {title_of(lines[s:e]) for s, e in blocks(lines, start + 1, end) if went_to(lines[s:e])}
    return [p for p in issues if not p["absorbs"] or not gone.issuperset(p["absorbs"])]


def fill_went_to(lines: list[str], where: dict[str, list[str]]) -> list[str]:
    """The file with each named entry's `Went to:` line filled with its links.
    A line that already says something else keeps it."""
    out = list(lines)
    start, end = entries_section(lines)
    for s, e in reversed(blocks(lines, start + 1, end)):
        block = trimmed(out[s:e])
        links = where.get(title_of(block))
        old = went_to(block)
        if not links or (old and not all(x in links for x in old.split(", "))):
            continue
        line = f"- **Went to:** {', '.join(links)}"
        i = has_field(block, "Went to")
        block = [*block, line] if i is None else [*block[:i], line, *block[i + 1:]]
        out[s:e] = [*block, *lines[s + len(trimmed(lines[s:e])):e]]
    return out


def cmd_append(plan_dir: Path, file: str) -> int:
    if file == "-":
        raw = sys.stdin.buffer.read()
    else:
        raw = Path(file).read_bytes()
    entries = parse_entries(raw.decode("utf-8-sig"))
    path, lines, newline = load(plan_dir)
    start, end = entries_section(lines)
    taken = {title_of(lines[s:e]) for s, e in blocks(lines, start + 1, end)}
    for block in entries:
        title = title_of(block)
        if title in taken:
            raise ParkedError(
                f"an entry titled {title!r} is already there. If it is yours, it is recorded; "
                "if it is another stage's, pick a new title and add a `- **Duplicates:**` line"
            )
        taken.add(title)
    save(path, add_to_entries(lines, entries), newline)
    print(f"appended {len(entries)} to {path} under {ENTRIES}")
    return 0


def cmd_check(plan_dir: Path) -> int:
    _, lines, _ = load(plan_dir)
    found = misplaced(lines)
    for s, e in found:
        print(f"under {PROPOSED}: {title_of(lines[s:e])}")
    return 1 if found else 0


def cmd_repair(plan_dir: Path) -> int:
    path, lines, newline = load(plan_dir)
    found = misplaced(lines)
    if not found:
        print("nothing to move")
        return 0
    moved = [trimmed(lines[s:e]) for s, e in found]
    drop = {i for s, e in found for i in range(s, e)}
    kept = trimmed([line for i, line in enumerate(lines) if i not in drop])
    save(path, add_to_entries(kept, moved), newline)
    print(f"moved {len(moved)} from {PROPOSED} to {ENTRIES}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Put parked-work entries in the right section of PARKED.md.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("append", "check", "repair"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--plan-dir", default=".plan", type=Path, help="the plan folder (default .plan)")
        if name == "append":
            cmd.add_argument("--file", required=True, help="the entry file, or - for stdin")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        if args.cmd == "append":
            return cmd_append(args.plan_dir, args.file)
        return cmd_check(args.plan_dir) if args.cmd == "check" else cmd_repair(args.plan_dir)
    except (ParkedError, OSError, UnicodeDecodeError) as exc:
        print(f"parked.py: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

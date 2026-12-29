#!/usr/bin/env python3
"""The run review of a `run: to-end` plan and its one final ask (D-7, D-5).

The local driver regenerates `.plan/RUN-REVIEW.md` after every unit: it
builds the facts (`facts()`), renders them (`render()`), writes the file
atomically in its state folder (`write_atomic()`, temp file + rename, so a
process killed mid-write leaves the previous complete file), scans it for
token formats (D-16) and, when clean, commits it onto the plan branch and
pushes (`publish()`). The commit is made with git plumbing against
`origin/<plan branch>` and a private index, so the clone's working tree,
index and checked-out branch are never touched; a rejected push is retried
on the new tip. A stage session's preflight fast-forwards the clone over it
like any sibling's commit.

The file opens with `RUN: running` or `RUN: stopped:<reason>` and an
`UPDATED <time>` line, so a phone reader can tell a live run from a dead
one, then one `##` section per entry of `ORDER`, in D-7's order: blockers,
what was built, what was not verified, defaults taken, side-by-side
decisions, queued posts, review findings. Each section is its own function,
registered under its key with `@section`; a key with no function is left
out. The findings section registers its own function without editing
these.

Decision cards (D-8, D-9). A stage that takes a default, or builds two
variants, records it in `.plan/defaults/S<N>.md`, written once and never
appended to: one `## Default: <what>` or `## Side by side: <what>` heading per
decision, each with the one-line `- Field: value` entries of `FIELDS`. A card
with a field missing, or one that records a default on a frozen decision, a
risk path or a shared contract (`Touches:` other than `none`), is rejected:
the review shows it as a rejected card, never as a decision. Side-by-sides
are capped per run (`build_both_cap()`).

The final ask (`final_asks()`): a complete run, once closeout has run with
the plan's declared defaults, asks exactly one `Merge?` per repository --
the `## Repositories` rows in order, home last -- with the two answers
`merge and post as listed` and `don't merge`, each ask carrying the full
text of every queued post for that repository. A stopped run asks nothing:
the review shows its blockers and the resume command instead. The `asks`
subcommand adds the agent instructions each final PR changes
(`instruction_files()`, #544): the driver checks each stage's diff, which
misses a commit made straight on the plan branch, closeout's own changes and
an edit to the file a symlink leads to. `asks` runs after closeout, so one
comparison covers every route.

The queue executor (`post_queue()`, subcommand `post`) runs the driver's
queue file only for the repositories whose merge the person said yes to,
after that yes. It replays each item's adapter arguments without the run
marker, with the files the item carried written back to a scratch folder,
and records every item it posted in `posted.jsonl` beside the queue, so a
second run never posts one twice. Without `--confirm` it prints what it
would post and posts nothing. Under the run marker `post --confirm` is
refused: a session of an unattended run, closeout included, has no merge yes
to pass on.

One item, `create-issues`, holds the plan's proposed issue set (#469): the
driver queues it before closeout, for the plan's own repository only. The
ask shows each issue's title and body as they will be filed. The executor
(`file_issues()`) files them after the same yes, parents first, links them
(to one filed later, once both exist), records each
in `posted.jsonl` as it lands, and fills the `Went to:` line of every entry
it absorbs in the driver's copy of `PARKED.md`, beside the queue.

Subcommands:

  asks  --state-dir D --plan .plan/PLAN.md [--repo R]
                                      the final ask as JSON; R is the plan's own
                                      repository (default: the current folder)
  post  --state-dir D --plan .plan/PLAN.md --yes <repo> [--yes <repo>] [--confirm]
  cap   --plan-dir .plan [--mine K]   may one more side-by-side be built? exit 3: no
  check --plan-dir .plan              the card rule on the defaults files and
                                      the review; exit 1 lists each miss
  fix-round --plan-dir .plan [--base B] [--critical F]
                                      sort `.plan/findings.md` and plan the one
                                      fix round; exit 3: no fix may be made
  fix-check --plan-dir .plan --since C [--base B] [--critical F]
                                      the fix round's diff since C; exit 3: void
  second-review --plan-dir .plan --since C
                                      exit 3: the second review changed a file

Review findings and the one fix round (D-11), under `run: to-end` only. The
final review writes `.plan/findings.md`: one `## Finding: <title>` per
finding with `- Kind:` (`defect`, `design`, `taste`, `default`), `- Paths:`
(backticked), `- Introduced:` (`run` or `before`), `- Where to look:` and,
for one the second review found, `- Round: second`. `sort_finding()` puts a
clear defect inside the run's own files under fixable and everything else
under raise-only; `plan_fix_round()` sends the fixable ones to one round by a
Sonnet subagent, or none when they number more than `REWORK_LIMIT` ("needs
rework"); `check_fix_diff()` voids the round when its diff leaves the run's
files or touches the frozen list; `second_review_edits()` refuses a second
review that changed anything but the findings file. After the round each
finding gets an `- Outcome:` line, `fixed <commit>` or `raised: <why>`, and
the `findings` section renders them. A plan without `run: to-end` gets
today's refusal: the final review fixes nothing unattended.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import critical_paths as cp
import multi_repo as mr
import parked as pk

REVIEW_NAME = "RUN-REVIEW.md"
POSTED_FILE = "posted.jsonl"
PARKED_FILE = "PARKED.md"  # in the state folder: the driver's copy, whose `Went to:` lines are filled
CREATE_ISSUES = "create-issues"
HOME = "home"
ANSWERS = ("merge and post as listed", "don't merge")
ASK_HEADER = "Merge?"
COMMIT_MESSAGE = "chore(plan): regenerate the run review"
# The build-both cap (D-10): max(CAP_FLOOR, CAP_PERCENT % of the run's units).
CAP_FLOOR = 2
CAP_PERCENT = 15
DEFAULTS_DIR = "defaults"
FIELDS = {
    "default": ("Taken", "Alternatives", "Touches", "Where to look"),
    "side": ("A", "B", "Touches", "Where to look A", "Where to look B", "A changes", "B changes",
             "Recommendation", "How to answer", "After the pick"),
}
CARD_HEADING = {"default": "Default", "side": "Side by side"}
# A question of one of these kinds is never defaulted (D-9): it stays a block.
HARD_STOPS = ("frozen-decision", "risk-path", "shared-contract")
REJECTED = "Rejected card"
# What to do before resuming a stage whose session ended with nothing written on
# its behalf, or short of `done`: such a stage left no runbook that says it.
BEFORE_RESUMING = {
    "stage-dead": "find out why its session ended (the last lines of its log) and put that right.",
    "stage-stopped": "if its pull request into the plan branch is open, its checks pass and only the merge is "
                     "missing, merge it; otherwise put right what stopped the stage (the last lines of its log).",
}
BEFORE_LINE = "Before you resume"
PUSH_TRIES = 3
# Review findings and the one fix round (D-11). The rework limit is D-10's.
PLAN_DIR = ".plan"
FINDINGS_NAME = "findings.md"
REWORK_LIMIT = 5
FINDING_FIELDS = ("Kind", "Paths", "Introduced", "Where to look")
RAISE_KINDS = {"design": "design or taste", "taste": "design or taste", "default": "it changes a default",
               "critical": "critical area"}
NEEDS_REWORK = "needs rework"
CRITICAL_VAR = "PSR_CRITICAL_FILE"  # the driver's frozen-list anchor, set in a run session

# D-7's order. A key with no registered function is left out of the file.
ORDER = ("blockers", "built", "not_verified", "defaults", "side_by_side", "queued_posts", "findings")
TITLES = {
    "blockers": "Blockers",
    "built": "What was built",
    "not_verified": "What was not verified",
    "defaults": "Defaults taken",
    "side_by_side": "Side-by-side decisions",
    "queued_posts": "Queued posts",
    "findings": "Review findings",
}
SECTIONS: dict = {}

ADAPTER = Path(__file__).resolve().parents[3] / "tickets" / "scripts" / "github_adapter.py"
RUN_MARKER_VARS = ("PSR_RUN_MARKER", "PSR_QUEUE_SPOOL")


def section(key: str):
    """Register a section's function: facts -> its body (markdown lines)."""
    if key not in ORDER:
        raise ValueError(f"{key!r} is not a run-review section; ORDER lists them")

    def put(fn):
        SECTIONS[key] = fn
        return fn
    return put


# --- the facts ---------------------------------------------------------------

def facts(*, slug: str, run: str, updated: str, stages: list[dict], ledger: dict, final: dict,
          records: list[dict], parked: list[dict], queue: list[dict], refused: list[dict],
          resume: str, defaults: dict | None = None, findings: str | None = None) -> dict:
    """Everything the sections read, in one dict. `run` is `running` or
    `stopped:<reason>`; `stages` the index rows; `ledger` id -> row (status,
    verified, result); `final` the driver's final state; `records` the
    stage records this run; `queue` the queue file's items; `defaults`
    id -> the text of that stage's defaults file; `findings` the text of
    `.plan/findings.md`, the final review's findings."""
    return {"slug": slug, "run": run, "updated": updated, "stages": stages, "ledger": ledger,
            "final": final, "records": records, "parked": parked, "queue": queue,
            "refused": refused, "resume": resume, "defaults": defaults or {},
            "findings": findings or ""}


def name_of(f: dict, sid: str) -> str:
    """A stage named in words first, its code after it."""
    for s in f["stages"]:
        if s["id"] == sid:
            words = s["name"][len(sid):].strip(" —-") or sid
            return f"{words} ({sid})"
    return sid


def last_record(f: dict, sid: str) -> dict:
    out = {}
    for r in f["records"]:
        if r.get("id") == sid:
            out = r
    return out


def log_place(record: dict) -> str:
    """Where a stage's session log is, for a reader of a file that lands in a
    pull request: the path inside the clone's git folder (the driver's
    `state_dir()`), never the machine's own path. '' when no log is there."""
    log = record.get("log")
    if not log or not Path(log).is_file():
        return ""
    return (f"the session's log, `{'/'.join(Path(log).parts[-3:])}` in the clone's git folder on the machine that "
            "ran the plan (`git rev-parse --git-common-dir` prints that folder); resuming the stage overwrites it")


# --- decision cards --------------------------------------------------------------

def may_default(touches: str) -> bool:
    """A default may be taken only on a question that touches none of the hard
    stops. Anything but `none` -- unknown words included -- is a hard stop."""
    return touches.strip().strip("`").lower() == "none"


def build_both_cap(units: int) -> int:
    """How many side-by-sides a run of `units` stages may hold."""
    return max(CAP_FLOOR, units * CAP_PERCENT // 100)


def may_build_both(built: int, units: int) -> bool:
    """Whether one more side-by-side fits beside the `built` ones."""
    return built < build_both_cap(units)


def parse_cards(text: str) -> list[dict]:
    """The cards of one defaults file, each with `kind`, `title`, `fields`
    and `errors` (why it is rejected; empty when it stands)."""
    cards: list[dict] = []
    card = None
    for line in text.splitlines():
        head = re.match(r"##\s+(Default|Side by side):\s*(.*)$", line)
        if head:
            kind = "default" if head.group(1) == "Default" else "side"
            card = {"kind": kind, "title": head.group(2).strip(), "fields": {}, "errors": []}
            cards.append(card)
        elif line.startswith("## "):
            card = {"kind": "default", "title": line[3:].strip(), "fields": {},
                    "errors": ["its heading is neither `## Default:` nor `## Side by side:`"]}
            cards.append(card)
        elif card is not None:
            field = re.match(r"-\s+([^:]+):\s*(.*)$", line)
            if field and field.group(2).strip():
                card["fields"][field.group(1).strip()] = field.group(2).strip()
    for c in cards:
        if c["errors"]:
            continue
        missing = [name for name in FIELDS[c["kind"]] if name not in c["fields"]]
        if missing:
            c["errors"].append("it lacks " + ", ".join(f"`{m}:`" for m in missing))
        touches = c["fields"].get("Touches")
        if touches is not None and not may_default(touches):
            c["errors"].append(f"it touches `{touches}`, and a question on a frozen decision, a risk "
                               "path or a shared contract is never defaulted: check the work before merging")
    if not cards:
        cards.append({"kind": "default", "title": "(no card)", "fields": {},
                      "errors": ["the file holds no `## Default:` or `## Side by side:` heading"]})
    return cards


def stage_cards(f: dict) -> list[tuple[str, dict]]:
    """Every card of the run, in the stage index's order."""
    return [(s["id"], card) for s in f["stages"] if s["id"] in f["defaults"]
            for card in parse_cards(f["defaults"][s["id"]])]


def rejected(f: dict, sid: str, card: dict) -> list[str]:
    return [f"- **{REJECTED}: {card['title']}** — from {name_of(f, sid)}: {'; '.join(card['errors'])}.",
            f"  - Where to look: `.plan/{DEFAULTS_DIR}/{sid}.md`"]


def card_errors(review: str) -> list[str]:
    """The card rule over a rendered review: every blocker and default has a
    where-to-look line, a dead or stopped stage also what to do before
    resuming, every side-by-side the whole card. One line per miss."""
    needs = {
        TITLES["blockers"]: ("Where to look",),
        TITLES["defaults"]: ("Where to look",),
        TITLES["side_by_side"]: ("Where to look for A", "Where to look for B", "What A changes",
                                 "What B changes", "Recommendation", "How to answer"),
    }
    items: list[tuple[str, list[str]]] = []
    section_name, open_item = "", False
    for line in review.splitlines():
        if line.startswith("## "):
            section_name, open_item = line[3:].strip(), False
        elif section_name in needs and line.startswith("- **"):
            items.append((section_name, [line]))
            open_item = True
        elif open_item:
            items[-1][1].append(line)
    errors = []
    for where, lines in items:
        label = f"{where}: {lines[0][2:]}"
        if lines[0].startswith(f"- **{REJECTED}"):
            errors.append(label)
            continue
        need_here = needs[where]
        if where == TITLES["blockers"] and re.search(rf"\*\* — ({'|'.join(BEFORE_RESUMING)}):", lines[0]):
            need_here = (*need_here, BEFORE_LINE)
        for need in need_here:
            if not any(re.match(rf"\s+- {need}\b[^:]*:\s*\S", x) for x in lines[1:]):
                errors.append(f"{label} -- no `{need}` line")
        if where == TITLES["side_by_side"] and not re.search(
                r"I built .+ and .+\. You need to decide which to keep\.", lines[0]):
            errors.append(f"{label} -- not the card sentence")
    return errors


# --- review findings and the one fix round (D-11) ----------------------------------

def parse_findings(text: str) -> list[dict]:
    """The findings of `.plan/findings.md`: one `## Finding: <title>` heading
    each, with the one-line `- Field: value` entries of `FINDING_FIELDS` and,
    once the round has run, an `Outcome:` line. Each finding gets `title`,
    `fields`, `paths` (the backticked paths of `Paths:`) and `errors`."""
    out: list[dict] = []
    item = None
    for line in text.splitlines():
        head = re.match(r"##\s+Finding:\s*(.*)$", line)
        if head:
            item = {"title": head.group(1).strip(), "fields": {}, "errors": []}
            out.append(item)
        elif line.startswith("## "):
            item = None
        elif item is not None:
            field = re.match(r"-\s+([^:]+):\s*(.*)$", line)
            if field and field.group(2).strip():
                item["fields"][field.group(1).strip()] = field.group(2).strip()
    for f in out:
        missing = [name for name in FINDING_FIELDS if name not in f["fields"]]
        if missing:
            f["errors"].append("it lacks " + ", ".join(f"`{m}:`" for m in missing))
        f["paths"] = re.findall(r"`([^`\n]+)`", f["fields"].get("Paths", ""))
    return out


def _word(f: dict, name: str) -> str:
    return f["fields"].get(name, "").strip().strip("`").lower()


def sort_finding(finding: dict, run_files: set[str], frozen: dict | None) -> tuple[str, str]:
    """D-11's sort: (`fixable`, "") for a clear defect inside the run's own
    files, else (`raise`, why). Raise-only: an incomplete finding, anything
    the second review found, anything predating the plan, design or taste, a
    changed default, a critical area, or a file the run did not change."""
    if finding["errors"]:
        return "raise", "; ".join(finding["errors"])
    if _word(finding, "Round") == "second":
        return "raise", "found by the second review, which only raises"
    introduced, kind = _word(finding, "Introduced"), _word(finding, "Kind")
    if introduced != "run":
        return "raise", ("it predates the plan" if introduced == "before"
                         else f"`Introduced: {introduced}` is not `run`, so it is not known to be the run's own")
    if kind != "defect":
        return "raise", RAISE_KINDS.get(kind, f"`Kind: {kind}` is not a clear defect")
    if not finding["paths"]:
        return "raise", "it names no file"
    for path in finding["paths"]:
        entry = cp.match(path, frozen) if frozen else None
        if entry:
            return "raise", f"critical area: {cp.why(path, entry)}"
    outside = [p for p in finding["paths"] if p not in run_files]
    if outside:
        return "raise", "outside the run's own files: " + ", ".join(f"`{p}`" for p in outside)
    return "fixable", ""


def plan_fix_round(findings: list[dict], run_files: set[str], frozen: dict | None,
                   to_end: bool) -> dict:
    """What the one fix round may do. `verdict`: `fix` (the `fix` titles go to
    the Sonnet subagent), `none` (nothing fixable), `rework` (more fixable
    findings than `REWORK_LIMIT`: no fixes, every one raised under a "needs
    rework" line) or `refused` (no `run: to-end`: today's rule, the final
    review fixes nothing unattended). `raise` holds (title, why) pairs."""
    if not to_end:
        return {"verdict": "refused", "fix": [], "raise": [],
                "line": "no fix round: the plan does not run to the end, so the final review adds a "
                        "fix only as a `Fix:` stage with a person present (unattended, it stops and asks)"}
    fix, raised = [], []
    for f in findings:
        kind, why = sort_finding(f, run_files, frozen)
        (fix.append(f["title"]) if kind == "fixable" else raised.append((f["title"], why)))
    if len(fix) > REWORK_LIMIT:
        line = (f"{NEEDS_REWORK}: {len(fix)} fixable findings, over the rework limit of {REWORK_LIMIT}; "
                "no fix was made")
        return {"verdict": "rework", "fix": [],
                "raise": [(t, NEEDS_REWORK) for t in fix] + raised, "line": line}
    verdict = "fix" if fix else "none"
    return {"verdict": verdict, "fix": fix, "raise": raised,
            "line": f"{len(fix)} fix(es) for the Sonnet subagent, {len(raised)} raised"
                    f" (rework limit {REWORK_LIMIT})"}


def check_fix_diff(changed: list[str], run_files: set[str], frozen: dict | None) -> list[str]:
    """The fix round's own diff, checked after it: any path outside the run's
    files or on the frozen list voids the whole round (one reason each)."""
    reasons = []
    for path in changed:
        entry = cp.match(path, frozen) if frozen else None
        if entry:
            reasons.append(f"a fix touches a frozen critical path: {cp.why(path, entry)}")
        elif path not in run_files:
            reasons.append(f"a fix touches `{path}`, outside the run's own files")
    return reasons


def second_review_edits(changed: list[str]) -> list[str]:
    """What the second review changed besides the findings file: it only
    raises, so anything here is refused."""
    return [p for p in changed if p != f"{PLAN_DIR}/{FINDINGS_NAME}"]


def changed_since(repo: Path, base: str, head: str = "HEAD") -> list[str]:
    """Every path `head` changed since its merge base with `base`, plus what is
    uncommitted in the working tree (staged, unstaged or untracked)."""
    paths = [p for _, p in cp.diff_paths(repo, base, head)]
    r = _git(repo, "status", "--porcelain", "-z", "--untracked-files=all")
    tokens = [t for t in r.stdout.split("\0") if t]
    for t in tokens:
        if len(t) > 3 and t[2] == " ":
            paths.append(t[3:])
    return sorted(set(paths))


def frozen_list(repo: Path, plan_text: str, critical: Path | None) -> dict:
    """The run's frozen critical list: rebuilt from the driver's anchor (the
    file `PSR_CRITICAL_FILE` names in a run session) when there is one, else
    anchored now from the plugin's, the plan's and the owner's sources."""
    path = critical or (Path(os.environ[CRITICAL_VAR]) if os.environ.get(CRITICAL_VAR) else None)
    record = cp.load_anchor(path) if path else None
    return cp.rebuild(repo, record or cp.anchor(repo, plan_text, dict(os.environ)))


# --- the sections --------------------------------------------------------------

@section("blockers")
def blockers(f: dict) -> list[str]:
    final = f["final"]
    if not final.get("blocked"):
        return ["None."]
    lines = []
    parked = {p["id"]: p for p in f["parked"]}
    for b in final["blocked"]:
        sid = b["id"]
        unit = parked.get(sid, {})
        record = last_record(f, sid)
        where = unit.get("pr") or unit.get("where") or record.get("pr") or ""
        look = where or f"`.plan/LEDGER.md` › notes of {sid}, and `.plan/BLOCKED.md` › {sid} if present"
        before = BEFORE_RESUMING.get(b["outcome"])
        log = log_place(record) if before else ""
        if log and not where and b["outcome"] == "stage-dead":  # it wrote no notes and no block
            look = log
        elif log:
            look += f"; {log}"
        lines.append(f"- **{name_of(f, sid)}** — {b['outcome']}: {b['message']}")
        lines.append(f"  - Where to look: {look}")
        if before:
            lines.append(f"  - {BEFORE_LINE}: {before}")
    waiting = [e for e in final.get("not_run", []) if e.get("waits_on")]
    if waiting:
        lines.append("")
        lines.append("Not started because they wait on a blocker: "
                     + ", ".join(f"{name_of(f, e['id'])} (waits on {', '.join(e['waits_on'])})"
                                 for e in waiting) + ".")
    lines.append("")
    lines.append(f"To carry on once each blocker is cleared: {f['resume']}. To close only what is done, "
                 "run `/plan-staged-rollout:plan-close` (a partial close).")
    return lines


@section("built")
def built(f: dict) -> list[str]:
    done = f["final"].get("done", [])
    if not done:
        return ["Nothing yet."]
    lines = []
    for sid in done:
        row = f["ledger"].get(sid, {})
        rec = last_record(f, sid)
        bits = [row.get("result") or row.get("status", "")]
        if rec.get("pr"):
            bits.append(f"PR {rec['pr']}")
        if rec.get("diff_check"):
            bits.append(rec["diff_check"])
        lines.append(f"- **{name_of(f, sid)}** — " + " · ".join(b for b in bits if b))
    return lines


@section("not_verified")
def not_verified(f: dict) -> list[str]:
    lines = []
    for sid in f["final"].get("done", []):
        row = f["ledger"].get(sid, {})
        if row.get("status") == "done" and row.get("verified", "").lower() not in ("yes", "y"):
            lines.append(f"- **{name_of(f, sid)}** — the ledger records it verified "
                         f"`{row.get('verified') or 'no'}`. Where to look: `.plan/LEDGER.md` › notes of {sid}.")
        elif row.get("status") == "skipped":
            lines.append(f"- **{name_of(f, sid)}** — skipped: {row.get('result') or 'no reason given'}.")
    for e in f["final"].get("not_run", []):
        why = f"waits on {', '.join(e['waits_on'])}" if e.get("waits_on") else e.get("status", "todo")
        if e.get("gate"):
            why += f"; gate {e['gate']}, which a driver never starts"
        lines.append(f"- **{name_of(f, e['id'])}** — not run ({why}).")
    return lines or ["Every finished stage records its checks as verified."]


@section("defaults")
def defaults_taken(f: dict) -> list[str]:
    lines = []
    for sid, card in stage_cards(f):
        if card["kind"] != "default":
            continue
        if card["errors"]:
            lines += rejected(f, sid, card)
            continue
        v = card["fields"]
        lines += [f"- **{card['title']}** — {name_of(f, sid)} took: {v['Taken']}",
                  f"  - Alternatives: {v['Alternatives']}",
                  f"  - Where to look: {v['Where to look']}"]
    return lines or ["None."]


@section("side_by_side")
def side_by_side(f: dict) -> list[str]:
    lines, built_so_far, units = [], 0, len(f["stages"])
    for sid, card in stage_cards(f):
        if card["kind"] != "side":
            continue
        if card["errors"]:
            lines += rejected(f, sid, card)
            continue
        v = card["fields"]
        over = "" if may_build_both(built_so_far, units) else (
            f" (Over the build-both cap of {build_both_cap(units)} for a run of {units} stages.)")
        built_so_far += 1
        lines += [(f"- **{card['title']}** — I built {v['A']} and {v['B']}. You need to decide which "
                   f"to keep.{over}"),
                  f"  - Where to look for A ({v['A']}): {v['Where to look A']}",
                  f"  - Where to look for B ({v['B']}): {v['Where to look B']}",
                  f"  - What A changes: {v['A changes']}",
                  f"  - What B changes: {v['B changes']}",
                  f"  - Recommendation: {v['Recommendation']}",
                  f"  - How to answer: {v['How to answer']}",
                  f"  - After the pick: {v['After the pick']}",
                  f"  - Recorded by: {name_of(f, sid)}"]
    return lines or ["None."]


@section("queued_posts")
def queued_posts(f: dict) -> list[str]:
    lines = []
    for i, item in enumerate(f["queue"], 1):
        lines.append(f"{i}. `{item.get('op')}` on {item.get('target')} (from {item.get('unit')}):")
        lines.append("")
        lines.extend("   > " + t if t else "   >" for t in (item.get("text") or "(no text)").splitlines())
        lines.append("")
    if f["refused"]:
        lines.append("Refused and never queued: " + "; ".join(f"{r['unit']}: {r['why']}" for r in f["refused"]) + ".")
    if not lines:
        return ["None: nothing is waiting to be posted."]
    lines.append("Nothing above is posted until you answer `merge and post as listed`.")
    return lines


@section("findings")
def findings(f: dict) -> list[str]:
    """The final review's findings after the one fix round (D-11): fixed, then
    raised. A finding's `Outcome:` line says which; one without it is raised."""
    items = parse_findings(f.get("findings") or "")
    if not items:
        return ["None yet: the final review has not recorded findings."]
    fixed, raised = [], []
    for it in items:
        outcome = it["fields"].get("Outcome", "")
        look = it["fields"].get("Where to look") or "`.plan/findings.md`"
        if outcome.lower().startswith("fixed"):
            fixed += [f"- **{it['title']}** — {outcome}", f"  - Where to look: {look}"]
        else:
            why = outcome.split(":", 1)[1].strip() if outcome.lower().startswith("raised:") else (
                "; ".join(it["errors"]) or "no fix round outcome recorded")
            raised += [f"- **{it['title']}** — raised: {why}", f"  - Where to look: {look}"]
    return (["### Fixed", "", *(fixed or ["None."]), "", "### Raised", "", *(raised or ["None."])])


def render(f: dict) -> str:
    """The whole review, header first, then each registered section in ORDER."""
    out = [f"# Run review — plan-{f['slug']}", "", f"RUN: {f['run']}", f"UPDATED {f['updated']}", ""]
    for key in ORDER:
        fn = SECTIONS.get(key)
        if fn is None:
            continue
        out.append(f"## {TITLES[key]}")
        out.append("")
        out.extend(fn(f))
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


# --- writing and publishing ------------------------------------------------------

def write_atomic(path: Path, text: str) -> None:
    """Write `text` to `path` through a temp file in the same folder and a
    rename: a reader, or a process killed mid-write, sees the old file or
    the new one, never half of either."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _git(repo: Path, *args: str, env: dict | None = None, stdin: str | None = None,
         timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=False, input=stdin, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=timeout)


def publish(repo: Path, branch: str, text: str, path: str = f".plan/{REVIEW_NAME}",
            message: str = COMMIT_MESSAGE) -> str:
    """Commit `text` at `path` onto `origin/<branch>` and push it, without
    touching the clone's working tree, index or branches. Returns
    `pushed <sha>`, `unchanged`, or why it was not pushed."""
    for _ in range(PUSH_TRIES):
        if _git(repo, "fetch", "--quiet", "origin", branch).returncode != 0:
            return "not pushed: the fetch of the plan branch failed"
        base = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}^{{commit}}").stdout.strip()
        if not base:
            return "not pushed: the plan branch has no remote copy"
        blob = _git(repo, "hash-object", "-w", "--stdin", stdin=text).stdout.strip()
        old = _git(repo, "rev-parse", "--verify", "--quiet", f"{base}:{path}").stdout.strip()
        if blob and blob == old:
            return "unchanged"
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index")}
            steps = [("read-tree", base), ("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")]
            for step in steps:
                if _git(repo, *step, env=env).returncode != 0:
                    return f"not pushed: git {step[0]} failed"
            tree = _git(repo, "write-tree", env=env).stdout.strip()
        r = _git(repo, "commit-tree", tree, "-p", base, "-m", message)
        sha = r.stdout.strip()
        if r.returncode != 0 or not sha:
            return f"not pushed: git commit-tree failed: {r.stderr.strip()[:200]}"
        r = _git(repo, "push", "--quiet", "origin", f"{sha}:refs/heads/{branch}")
        if r.returncode == 0:
            _git(repo, "update-ref", f"refs/remotes/origin/{branch}", sha, base)
            return f"pushed {sha[:12]}"
        # Rejected: a stage's own push won the race. Fetch and build on the new tip.
    return f"not pushed: the push was rejected {PUSH_TRIES} times"


# --- the queue and the final ask ---------------------------------------------------

def load_jsonl(path: Path) -> list[dict]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    out = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            out.append(item)
    return out


def item_key(item: dict) -> str:
    return json.dumps([item.get("unit"), item.get("target"), item.get("op"), item.get("queued")])


def posted_keys(posted: list[dict]) -> set[str]:
    """The queue items posted whole. A record of one filed issue is part of
    its `create-issues` item, which is finished when every issue is filed."""
    return {item_key(p) for p in posted if "issue" not in p}


def filed_issues(posted: list[dict]) -> dict[tuple[str, str], dict]:
    """Every issue filed from a proposed set, by repository and title. Keyed
    by title, not by item, so a set queued again files nothing twice."""
    return {(p["target"], p["title"]): p for p in posted if "issue" in p}


def left_to_file(item: dict, filed: dict) -> list[dict]:
    return [i for i in item.get("issues") or [] if (item["target"], i["title"]) not in filed]


def issues_text(issues: list[dict]) -> str:
    """The proposed issues as they will be filed, for the final ask: built
    from the same data the executor files, so the two cannot differ."""
    out = []
    for i in issues:
        links = [f"sub-issue of {i['parent']}"] if i["parent"] else []
        links += [f"relates to {r}" for r in i["relates"]]
        out.append("\n".join([f"New issue {i['id']}: {i['title']}", "", i["body"], "",
                              f"Links: {', '.join(links) or 'none'}",
                              f"Covers the parked work: {'; '.join(i['absorbs']) or 'none named'}"]))
    return "\n\n---\n\n".join(out)


def repositories(plan_text: str) -> list[dict]:
    """The repositories a final ask covers: `## Repositories` rows in order,
    home last, each with its final-merge method and `owner/name` when known."""
    flags = re.search(r"`final-merge:\s*([a-z-]+)`", plan_text)
    rows = []
    for row in mr.parse_repos(plan_text):
        slug = mr.repo_slug(row["url"])
        rows.append({"repo": row["name"], "final_merge": row["final_merge"],
                     "owner_name": f"{slug[1]}/{slug[2]}" if slug else None})
    rows.append({"repo": HOME, "final_merge": flags.group(1) if flags else "unchecked", "owner_name": None})
    return rows


def repo_of(item: dict, repos: list[dict]) -> str:
    """The repository a queued item posts to: the row whose `owner/name` its
    target names, else home."""
    target = str(item.get("target") or "").lower().split("#")[0]
    for r in repos:
        if r["owner_name"] and r["owner_name"] == target:
            return r["repo"]
    return HOME


def final_asks(final: dict, plan_text: str, queue: list[dict], posted: list[dict] = ()) -> list[dict]:
    """A complete run: one `Merge?` per repository, each with the full text
    of its queued posts. A stopped run (anything blocked or not run): none."""
    if final.get("blocked") or final.get("not_run"):
        return []
    repos = repositories(plan_text)
    done, filed = posted_keys(posted), filed_issues(posted)
    asks = []
    for r in repos:
        posts = [{"op": i.get("op"), "target": i.get("target"), "unit": i.get("unit"), "text": text}
                 for i in queue if repo_of(i, repos) == r["repo"] and item_key(i) not in done
                 and (text := post_text(i, filed)) is not None]
        asks.append({"repo": r["repo"], "header": ASK_HEADER, "answers": list(ANSWERS),
                     "final_merge": r["final_merge"], "posts": posts})
    return asks


def instruction_files(home: Path, state_dir: Path, plan_text: str, branch: str, name: str) -> dict:
    """What one repository's final PR (`branch` into the default branch, both
    fetched first) does to its agent instructions, as two fields of its ask:
    `instruction_files`, the list of `cp.instruction_changes()`, judged against
    the list frozen at the run's start; and `instruction_files_error`, empty,
    or why there is no list (which is then None, never an empty one)."""
    import plan_run_local as prl  # it imports this module, so only here

    try:
        if not branch:
            raise cp.CriticalError("the status file names no plan branch")
        if name == HOME:
            repo, anchor = home, state_dir / prl.CRITICAL_FILE
            if _git(repo, "rev-parse", "--git-dir").returncode != 0:
                raise cp.CriticalError(f"{repo} is not a git repository: run this in the plan's clone, "
                                       "or name it with --repo")
        else:
            row = next(r for r in mr.parse_repos(plan_text) if r["name"] == name)
            repo, anchor = mr.check_clone(home, row), prl.sibling_anchor(state_dir, name)
        record = cp.load_anchor(anchor)
        if record is None:
            raise cp.CriticalError(f"the list frozen at the run's start could not be read ({anchor.name})")
        default = cp.default_ref(repo).removeprefix("origin/")
        if not default:
            raise cp.CriticalError("no default branch was found (`git remote set-head origin --auto` sets one)")
        r = _git(repo, "fetch", "--quiet", "origin",
                 *(f"+refs/heads/{b}:refs/remotes/origin/{b}" for b in (default, branch)),
                 env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if r.returncode != 0:
            raise cp.CriticalError(f"fetching {default} and {branch} failed: {r.stderr.strip()[:200]}")
        changed = cp.instruction_changes(repo, f"refs/remotes/origin/{default}", f"refs/remotes/origin/{branch}",
                                         cp.rebuild(repo, record))
    except (cp.CriticalError, mr.StageStop, mr.PlanFormatError, OSError, subprocess.SubprocessError) as e:
        return {"instruction_files": None, "instruction_files_error": str(e) or type(e).__name__}
    return {"instruction_files": changed, "instruction_files_error": ""}


def post_text(item: dict, filed: dict) -> str | None:
    """What an item will post, in full; None when nothing of it is left."""
    if item.get("op") != CREATE_ISSUES:
        return item.get("text", "")
    left = left_to_file(item, filed)
    return issues_text(left) if left else None


def replay_argv(item: dict, folder: Path) -> list[str]:
    """The item's adapter arguments, each file it carried written back into
    `folder` and its flag pointed there."""
    argv = list(item.get("argv") or [])
    for name, content in (item.get("files") or {}).items():
        flag = "--" + name.replace("_", "-")
        path = folder / f"{name}.txt"
        path.write_text(content, encoding="utf-8")
        for i, a in enumerate(argv):
            if a == flag and i + 1 < len(argv):
                argv[i + 1] = str(path)
            elif a.startswith(flag + "="):
                argv[i] = f"{flag}={path}"
    return argv


def creates_guarded() -> bool:
    """The person's own `guard_tracker_creates`: issues are filed only by the
    create-issue skill, so this executor files none."""
    if str(ADAPTER.parent) not in sys.path:
        sys.path.insert(0, str(ADAPTER.parent))
    import write_guard

    return write_guard.guard_enabled(Path.cwd())


def file_issues(item: dict, state_dir: Path, run, adapter: Path, env: dict) -> list[dict]:
    """File a `create-issues` item, parents before their children. An issue
    already filed, or whose exact title is already in the repository, is never
    filed again. Each one is recorded as it lands, so a run cut short carries
    on from there. A link to an issue filed later is made once both exist.
    One result per issue."""
    target, posted_path = item["target"], state_dir / POSTED_FILE
    filed = filed_issues(load_jsonl(posted_path))
    results = []

    def said(issue: dict, status: str, **extra) -> None:
        results.append({"target": target, "repo": HOME, "issue": issue["id"], "title": issue["title"],
                        "status": status, **extra})

    def call(*args: str) -> tuple[int, dict, str]:
        r = run([sys.executable, str(adapter), *args], check=False, capture_output=True, text=True,
                encoding="utf-8", errors="replace", env=env)
        try:
            data = json.loads(r.stdout or "{}")
        except ValueError:
            data = {}
        why = data.get("message") if isinstance(data, dict) else ""
        return r.returncode, data if isinstance(data, dict) else {}, \
            (why or (r.stderr or "") + (r.stdout or "")).strip()[:300]

    if creates_guarded():
        for issue in left_to_file(item, filed):
            said(issue, "failed", why="`guard_tracker_creates` is on: file it with the create-issue skill")
        return results
    ids = {i["id"]: i for i in item["issues"]}
    known = lambda ref: filed.get((target, ids[ref]["title"])) if ref in ids else {"url": ref}
    waiting = list(item["issues"])
    fresh: set[str] = set()  # filed by this run
    linked: set[frozenset] = set()  # the pairs it related
    with tempfile.TemporaryDirectory() as tmp:
        while waiting:
            issue = next((i for i in waiting if not i["parent"] or known(i["parent"])), None)
            if issue is None:
                for i in waiting:
                    said(i, "failed", why=f"its parent {i['parent']} was not filed")
                break
            waiting.remove(issue)
            if (target, issue["title"]) in filed:
                said(issue, "already filed", url=filed[target, issue["title"]]["url"])
                continue
            code, data, why = call("duplicates", "--repo", target, "--title", issue["title"])
            if code:
                said(issue, "failed", why=f"could not check whether it exists already: {why}")
                continue
            there = next((h for h in data.get("hits") or [] if h.get("exact")), None)
            payload = {"tracker": "github", "repo": target,
                       "issue": {"title": issue["title"], "body": issue["body"], "labels": []},
                       "links": [{"kind": "relates", "target": to["url"]} for r in issue["relates"] if (to := known(r))],
                       "parent": known(issue["parent"])["number"] if issue["parent"] else None}
            path = Path(tmp) / f"{issue['id']}.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            if there:
                number, url, notes = there["number"], there["url"], ["an issue of this title was already there"]
            else:
                code, data, why = call("create", "--payload", str(path), "--confirm")
                number, url = data.get("key"), data.get("url")
                if not number or not url:
                    said(issue, "failed", why=why)
                    continue
                notes = [why] if code else []  # it exists, though its read-back differs
            record = {k: item.get(k) for k in ("unit", "target", "op", "queued")}
            record.update({"issue": issue["id"], "title": issue["title"], "number": number, "url": url})
            with posted_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=True) + "\n")
            filed[target, issue["title"]] = record
            if not there and (payload["links"] or payload["parent"]):
                code, _, why = call("link", "--payload", str(path), "--number", str(number), "--confirm")
                notes += [f"its links were not all made: {why}"] if code else []
            if not there:
                fresh.add(issue["id"])
                linked |= {frozenset((issue["id"], r)) for r in issue["relates"] if known(r)}
            said(issue, "already filed" if there else "filed", url=url, **({"note": "; ".join(notes)} if notes else {}))
        said_of = {r["issue"]: r for r in results}
        for issue in item["issues"]:  # the links to an issue that was filed after the one naming it
            for ref in issue["relates"]:
                pair, this = frozenset((issue["id"], ref)), filed.get((target, issue["title"]))
                if ref not in ids or not this or pair in linked or not fresh & pair:
                    continue
                linked.add(pair)
                why = "it was not filed"
                if to := known(ref):
                    path = Path(tmp) / f"{issue['id']}-{ref}.json"
                    late = {"tracker": "github", "repo": target, "issue": {"title": issue["title"]}, "parent": None,
                            "links": [{"kind": "relates", "target": to["url"]}]}
                    path.write_text(json.dumps(late), encoding="utf-8")
                    code, _, why = call("link", "--payload", str(path), "--number", str(this["number"]), "--confirm")
                    if not code:
                        continue
                result = said_of[issue["id"]]
                result["note"] = "; ".join(filter(None, [result.get("note"), f"not linked to {ref}: {why}"]))
    return results


def record_went_to(state_dir: Path, item: dict) -> None:
    """Fill `Went to:` in the driver's copy of `PARKED.md` from every issue
    filed so far."""
    path = state_dir / PARKED_FILE
    if not path.is_file():
        return
    filed = filed_issues(load_jsonl(state_dir / POSTED_FILE))
    where: dict[str, list[str]] = {}
    for issue in item["issues"]:
        record = filed.get((item["target"], issue["title"]))
        for title in issue["absorbs"] if record else []:
            where.setdefault(title, []).append(record["url"])
    write_atomic(path, "\n".join(pk.fill_went_to(path.read_text(encoding="utf-8").splitlines(), where)) + "\n")


def post_queue(state_dir: Path, plan_text: str, yes: list[str], confirm: bool,
               run=subprocess.run, adapter: Path = ADAPTER) -> list[dict]:
    """The queue executor: after the merge yes, post every queued item of a
    repository named in `yes`, once. Nothing for any other repository, and
    nothing at all without a yes. Returns one result per item considered."""
    queue = load_jsonl(state_dir / "queue.jsonl")
    posted_path = state_dir / POSTED_FILE
    done, filed = posted_keys(load_jsonl(posted_path)), filed_issues(load_jsonl(posted_path))
    repos = repositories(plan_text)
    env = {k: v for k, v in os.environ.items() if k not in RUN_MARKER_VARS}
    results = []
    for item in queue:
        repo = repo_of(item, repos)
        key, text = item_key(item), post_text(item, filed)
        if key in done or text is None:
            results.append({"target": item.get("target"), "repo": repo, "status": "already posted"})
            continue
        if repo not in yes:
            results.append({"target": item.get("target"), "repo": repo, "status": "held: no merge yes"})
            continue
        if not confirm:
            results.append({"target": item.get("target"), "repo": repo, "status": "would post",
                            "op": item.get("op"), "text": text})
            continue
        if item.get("op") == CREATE_ISSUES:
            results += file_issues(item, state_dir, run, adapter, env)
            record_went_to(state_dir, item)
            filed = filed_issues(load_jsonl(posted_path))
            continue
        with tempfile.TemporaryDirectory() as tmp:
            argv = replay_argv(item, Path(tmp))
            r = run([sys.executable, str(adapter), *argv], check=False, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", env=env)
        if r.returncode == 0:
            with posted_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({**item, "files": {}}, ensure_ascii=True) + "\n")
            done.add(key)
            results.append({"target": item.get("target"), "repo": repo, "status": "posted"})
        else:
            results.append({"target": item.get("target"), "repo": repo, "status": "failed",
                            "why": ((r.stderr or "") + (r.stdout or "")).strip()[:300]})
    return results


# --- the card checks a session runs ------------------------------------------------

def read_defaults(plan_dir: Path) -> dict[str, str]:
    folder = plan_dir / DEFAULTS_DIR
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.md"))}


def cap_check(plan_dir: Path, mine: int = 0) -> tuple[bool, str]:
    """Whether one more side-by-side may be built: the ones already recorded
    in the defaults files, plus `mine` chosen but not yet written."""
    import plan_run_local as prl  # it imports this module, so only here

    units = len(prl.parse_index((plan_dir / "PLAN.md").read_text(encoding="utf-8")))
    built = mine + sum(1 for text in read_defaults(plan_dir).values()
                       for c in parse_cards(text) if c["kind"] == "side" and not c["errors"])
    ok = may_build_both(built, units)
    return ok, (f"{'allowed' if ok else 'blocked'}: {built} side-by-side(s) so far, the cap is "
                f"{build_both_cap(units)} for a run of {units} stages")


def check_plan(plan_dir: Path) -> list[str]:
    """The card rule on the sources (defaults files) and on the review."""
    errors = [f"{DEFAULTS_DIR}/{sid}.md: {c['title']}: {why}"
              for sid, text in read_defaults(plan_dir).items()
              for c in parse_cards(text) for why in c["errors"]]
    review = plan_dir / REVIEW_NAME
    if review.is_file():
        errors += [f"{REVIEW_NAME}: {e}" for e in card_errors(review.read_text(encoding="utf-8"))]
    return errors


def fix_command(args: argparse.Namespace) -> int:
    """`fix-round`, `fix-check` and `second-review`: JSON out, exit 0 to go on,
    3 when no fix may stand (or the second review edited), 2 on a read error."""
    import plan_run_local as prl  # it imports this module, so only here

    repo = args.repo.resolve()
    if args.cmd == "second-review":
        edits = second_review_edits(changed_since(repo, args.since))
        print(json.dumps({"edits": edits, "line": "the second review edited nothing" if not edits else
                          "refused: the second review only raises, and it changed " + ", ".join(edits)},
                         indent=2, ensure_ascii=False))
        return 3 if edits else 0
    plan_text = (args.plan_dir / "PLAN.md").read_text(encoding="utf-8")
    base = args.base or cp.default_ref(repo)
    if not base:
        raise cp.CriticalError("no --base given and no default branch found")
    frozen = frozen_list(repo, plan_text, args.critical)
    run_files = {p for _, p in cp.diff_paths(repo, base, args.since if args.cmd == "fix-check" else "HEAD")}
    if args.cmd == "fix-check":
        reasons = check_fix_diff(changed_since(repo, args.since), run_files, frozen)
        line = (f"{NEEDS_REWORK}: the fix round is void, revert it; " + "; ".join(reasons)) if reasons \
            else "the fixes stay inside the run's own files and off the frozen list"
        print(json.dumps({"void": bool(reasons), "reasons": reasons, "line": line}, indent=2, ensure_ascii=False))
        return 3 if reasons else 0
    path = args.plan_dir / FINDINGS_NAME
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    plan = plan_fix_round(parse_findings(text), run_files, frozen, prl.run_to_end(plan_text))
    plan["raise"] = [{"title": t, "why": w} for t, w in plan["raise"]]
    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return 0 if plan["verdict"] in ("fix", "none") else 3


# --- the command line -----------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("asks", help="the final ask as JSON: one Merge? per repository, or none")
    a.add_argument("--state-dir", required=True, type=Path)
    a.add_argument("--plan", required=True, type=Path)
    a.add_argument("--repo", type=Path, default=Path("."), help="the plan's own repository")
    q = sub.add_parser("post", help="post the queue for the repositories whose merge was said yes to")
    q.add_argument("--state-dir", required=True, type=Path)
    q.add_argument("--plan", required=True, type=Path)
    q.add_argument("--yes", action="append", default=[], metavar="REPO",
                   help=f"a repository whose merge the person said yes to (`{HOME}` for this one)")
    q.add_argument("--confirm", action="store_true", help="post; without it, print what would be posted")
    c = sub.add_parser("cap", help="may one more side-by-side be built? exit 3: no")
    c.add_argument("--plan-dir", required=True, type=Path)
    c.add_argument("--mine", type=int, default=0, help="side-by-sides chosen but not yet written")
    k = sub.add_parser("check", help="the card rule on the defaults files and the review")
    k.add_argument("--plan-dir", required=True, type=Path)
    for name, help_text in (("fix-round", "sort the findings and plan the one fix round; exit 3: no fixes"),
                            ("fix-check", "check the fix round's own diff; exit 3: the round is void"),
                            ("second-review", "check the second review edited nothing; exit 3: it did")):
        x = sub.add_parser(name, help=help_text)
        x.add_argument("--plan-dir", required=True, type=Path)
        x.add_argument("--repo", type=Path, default=Path("."))
        x.add_argument("--base", help="the run's base: the default branch (fix-round, fix-check)")
        x.add_argument("--critical", type=Path, help=f"the frozen-list anchor; default ${CRITICAL_VAR}")
        if name != "fix-round":
            x.add_argument("--since", required=True, help="the commit before the fixes / the second review")
    args = p.parse_args(argv)
    if args.cmd in ("fix-round", "fix-check", "second-review"):
        try:
            return fix_command(args)
        except (OSError, cp.CriticalError) as e:
            print(f"run-review: {args.cmd}: {e}", file=sys.stderr)
            return 2
    if args.cmd in ("cap", "check"):
        try:
            if args.cmd == "cap":
                ok, line = cap_check(args.plan_dir, args.mine)
                print(line)
                return 0 if ok else 3
            errors = check_plan(args.plan_dir)
        except OSError as e:
            print(f"run-review: cannot read {args.plan_dir}: {e}", file=sys.stderr)
            return 2
        print("\n".join(errors) if errors else "cards: every one passes")
        return 1 if errors else 0
    try:
        plan_text = args.plan.read_text(encoding="utf-8")
    except OSError as e:
        print(f"run-review: cannot read {args.plan}: {e}", file=sys.stderr)
        return 2
    if args.cmd == "asks":
        status = json.loads((args.state_dir / "status.json").read_text(encoding="utf-8"))
        final = status.get("final")
        if not final:
            print("run-review: the status file holds no final state: the run is not over, "
                  "or the plan does not run to the end", file=sys.stderr)
            return 2
        asks = final_asks(final, plan_text, load_jsonl(args.state_dir / "queue.jsonl"),
                          load_jsonl(args.state_dir / POSTED_FILE))
        top = _git(args.repo, "rev-parse", "--show-toplevel").stdout.strip()
        for ask in asks:
            ask.update(instruction_files(Path(top or args.repo).resolve(), args.state_dir, plan_text,
                                         status.get("plan_branch") or "", ask["repo"]))
        print(json.dumps({"asks": asks}, indent=2, ensure_ascii=False))
        return 0
    if not args.yes:
        print("run-review: no --yes: nothing is posted before a merge yes", file=sys.stderr)
        return 2
    if args.confirm and os.environ.get(RUN_MARKER_VARS[0], "").strip():
        print("run-review: this is a session of an unattended run, which has no merge yes to pass on: "
              "nothing is posted", file=sys.stderr)
        return 2
    results = post_queue(args.state_dir, plan_text, args.yes, args.confirm)
    print(json.dumps({"results": results}, indent=2, ensure_ascii=False))
    return 1 if any(r["status"] == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())

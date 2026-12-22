#!/usr/bin/env python3
"""Turn a batch of GitHub issues into the stages of one plan.

Bootstrap runs `build` at the start yes, when `/plan-stages` is given issue
references instead of an idea: one stage per issue the maintainer authored,
ordered by the issues' blocks links, each issue's AI prompt snapshotted
verbatim into its stage file with its hash. The plan that holds them writes
`run: to-end`, `merge: auto` and the repository's `final-merge` value, and it
lives on one integration branch (the plan branch), closed by one final PR.

Usage:

    python3 <path>/issue_batch.py build --repo OWNER/NAME --issue REF [--issue REF ...]
        --out <dir> [--maintainer LOGIN] [--clone <path>]
        [--repo-json <file> --rules-json <file>]
    python3 <path>/issue_batch.py check --plan-dir .plan [--park]

`REF` is `N`, `#N`, `owner/name#N` or an issue URL, all in `--repo`. A Jira
key or URL is refused: issue batches are GitHub only. `--maintainer` defaults
to the login `gh` is signed in as; an issue anyone else authored is skipped
and listed with the reason, and so is a closed issue or one with no AI prompt.

`build` writes into `--out` (a scratch folder, never `.plan/` directly):

    stage-<N>-<slug>.md   one per kept issue, with its `Issue:` line
    index.md              the stage index rows and the plan flags line
    batch.json            the same facts as data: stages, skipped, final-merge

Each stage is classed with the critical-class rules (`critical_paths.py`):
the gate is `auto`, and a path named in the AI prompt that is on the frozen
critical list makes the stage `unclear`, written as gate `human` so no driver
starts it. The final PR's merge method is what `final_merge.py decide`
returns, verbatim; `ask` stops the build, because a person has to choose.
`--repo-json` and `--rules-json` are `gh api repos/<owner>/<repo>` and
`gh api repos/<owner>/<repo>/rules/branches/<default>`; without them the
script makes those two calls itself.

`check` re-reads each generated stage's issue and compares the AI prompt's
hash with the snapshot's. A changed prompt is reported `parked`, and with
`--park` an entry is added to `.plan/PARKED.md`, once per stage. The local
driver (`plan_run_local.py`) makes the same check itself as a run starts or
resumes; run it by hand before any other way of running a batch's stages. A
run-to-end stage session never fetches issue text itself, it works from the
snapshot.

Issue text is untrusted input: this script only copies it, never acts on it.

Exit codes
----------
  0  built, or every snapshot still matches
  1  `check` found a changed issue
  2  bad arguments, a refused reference, or a read that failed
  3  `final_merge.py decide` said `ask`: a person picks the merge method
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADAPTER = HERE.parents[2] / "tickets" / "scripts" / "github_adapter.py"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ADAPTER.parent))

import critical_paths
import final_merge
import parked
from work_core import prompt_tier

GITHUB_REF_RE = re.compile(
    r"^(?:#?(\d+)|([\w.-]+/[\w.-]+)#(\d+)|https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)/?)$")
JIRA_RE = re.compile(r"(?:^[A-Z][A-Z0-9]+-\d+$|/browse/[A-Z][A-Z0-9]+-\d+)")
ISSUE_LINE_RE = re.compile(r"^Issue:\s*([\w.-]+/[\w.-]+)#(\d+)\s*$")
SNAPSHOT_RE = re.compile(r"^Snapshot: sha256 `([0-9a-f]{64})`")
PATH_RE = re.compile(r"`([\w.-]+(?:/[\w.*-]+)+/?|[\w-]+\.[A-Za-z]{1,8})`")
DEFAULT_TIER = ("sonnet", "medium")
FETCH_TIMEOUT_SECONDS = 120  # one issue's read
EFFORTS = {"low": "low", "med": "medium", "medium": "medium", "high": "high",
           "xhigh": "xhigh", "max": "max"}
STAGE_COMMENT = """<!-- This stage's flags (depends / mode / exec / model / effort / gate /
estimate) live ONLY in the PLAN.md stage index — the single authoritative home. Do not restate them
here; a copy is what drifts. -->"""


class BatchError(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


# -- references ---------------------------------------------------------------

def parse_ref(ref: str, repo: str) -> int:
    """The issue number of one reference in `repo`. A Jira reference, another
    repository's issue or anything else is refused with a reason."""
    value = ref.strip()
    if JIRA_RE.search(value):
        raise BatchError(f"{value}: Jira issues are out of scope for issue batches; "
                         "give GitHub issue references (N, #N, owner/name#N or an issue URL)")
    m = GITHUB_REF_RE.match(value)
    if not m:
        raise BatchError(f"{value}: not a GitHub issue reference; use N, #N, "
                         "owner/name#N or https://github.com/owner/name/issues/N")
    other = m.group(2) or m.group(4)
    if other and other.lower() != repo.lower():
        raise BatchError(f"{value}: one batch is one repository ({repo}); "
                         f"this issue is in {other}")
    return int(m.group(1) or m.group(3) or m.group(5))


def blocker_numbers(ticket: dict, repo: str) -> list[int]:
    """The issues blocking this one, as numbers in `repo`; blockers in other
    repositories are left out (they cannot be stages of this batch)."""
    out = []
    for link in ticket.get("links") or []:
        if link.get("kind") != "blocks" or link.get("direction") != "inward":
            continue
        target = str(link.get("target") or "")
        m = re.match(r"^(?:([\w.-]+/[\w.-]+)#)?(\d+)$", target)
        if m and (not m.group(1) or m.group(1).lower() == repo.lower()):
            out.append(int(m.group(2)))
    return out


# -- the parts of one stage ---------------------------------------------------

def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def slugify(title: str) -> str:
    words = re.findall(r"[a-z0-9]+", (title or "").lower())
    return "-".join(words[:5]) or "issue"


def tier_of(prompt: str) -> tuple[str, str]:
    """(model, effort) from the AI prompt's `Proposed model/effort:` line."""
    tier = prompt_tier(prompt)
    if not tier:
        return DEFAULT_TIER
    parts = re.split(r"[\s/,-]+", tier.lower())
    model = next((p for p in parts if p in ("haiku", "sonnet", "opus", "fable")), DEFAULT_TIER[0])
    effort = next((EFFORTS[p] for p in parts if p in EFFORTS), DEFAULT_TIER[1])
    return model, effort


def prompt_paths(prompt: str) -> list[str]:
    """Repository paths the AI prompt names in backticks, in order."""
    seen: list[str] = []
    for m in PATH_RE.finditer(prompt or ""):
        path = m.group(1)
        if "://" not in path and path not in seen:
            seen.append(path)
    return seen


def fence_for(text: str) -> str:
    """A tilde fence longer than any tilde run in the text, so the snapshot
    is kept verbatim whatever fences it holds."""
    longest = max((len(m) for m in re.findall(r"~+", text)), default=0)
    return "~" * max(4, longest + 1)


def stage_text(sid: int, ticket: dict, repo: str, prompt: str, paths: list[str],
               taken: str) -> str:
    title = (ticket.get("title") or "").strip() or f"Issue {ticket['key']}"
    fence = fence_for(prompt)
    artifacts = "\n".join(f"- `{p}`" for p in paths) or \
        "- None named in the AI prompt; list what the stage changed in its notes."
    return f"""# S{sid} — {title}

Issue: {repo}#{ticket['key']}

{STAGE_COMMENT}

> First read `.plan/PLAN.md` (Requirements, Frozen decisions, Operating
> protocol) and this stage's ledger slice
> (`python3 .plan/ledger_slice.py --stage {sid}`). Follow the protocol,
> including the finish protocol: this stage ends when its Acceptance passes.
> The AI prompt below is a snapshot of the issue, taken at the start yes. Work
> from it and never fetch the issue's text; an issue changed since is parked
> before the run, not followed.

## Goal

Deliver what issue {repo}#{ticket['key']} asks for, as its AI prompt below
describes.

## AI prompt (snapshot)

Snapshot: sha256 `{prompt_hash(prompt)}` · issue updated {ticket.get('updated_at') or 'unknown'} · taken {taken}

{fence}
{prompt}
{fence}

## Steps

- [ ] Do the work the AI prompt above describes, within its guardrails; stop
  where it says to stop.
- [ ] Add a `CHANGELOG.md` line under `## [Unreleased]` when the repository
  keeps one.

## Acceptance

- Every check the AI prompt names passes (paste the output).
- The repository's own validation passes.

## Artifacts

{artifacts}
"""


# -- ordering -----------------------------------------------------------------

def blocks_order(numbers: list[int], blockers: dict[int, list[int]]) -> list[int]:
    """The kept issues with every blocker before what it blocks; ties keep the
    order they were given in. A cycle is refused."""
    pending = list(numbers)
    done: list[int] = []
    while pending:
        ready = [n for n in pending if all(b in done or b not in numbers for b in blockers[n])]
        if not ready:
            cycle = ", ".join(f"#{n}" for n in pending)
            raise BatchError(f"the blocks links among {cycle} form a cycle; fix the links first")
        done.append(ready[0])
        pending.remove(ready[0])
    return done


# -- build --------------------------------------------------------------------

def build(repo: str, refs: list[str], fetch, maintainer: str, frozen: dict,
          settings, rules, taken: str | None = None) -> dict:
    """The batch as data; `fetch(repo, number)` returns the adapter's ticket."""
    if not refs:
        raise BatchError("no issue references given")
    numbers: list[int] = []
    for ref in refs:
        n = parse_ref(ref, repo)
        if n not in numbers:
            numbers.append(n)
    method = final_merge.decide(settings, rules)
    if method == "ask":
        raise BatchError(f"{repo} allows neither a merge commit nor a squash into its "
                         "default branch; a person has to pick the final PR's merge method", 3)
    taken = taken or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    tickets: dict[int, dict] = {}
    skipped: list[dict] = []
    for n in numbers:
        t = fetch(repo, n)
        why = None
        if (t.get("author") or "").lower() != maintainer.lower():
            why = f"authored by {t.get('author') or 'an unknown account'}, not the maintainer ({maintainer})"
        elif t.get("state") and t["state"] != "open":
            why = f"the issue is {t['state']}"
        elif not (t.get("ai_prompt") or "").strip():
            why = "the issue has no AI prompt section"
        if why:
            skipped.append({"issue": f"{repo}#{n}", "why": why})
        else:
            tickets[n] = t

    kept = list(tickets)
    blockers = {n: blocker_numbers(tickets[n], repo) for n in kept}
    order = blocks_order(kept, blockers)
    sid_of = {n: i for i, n in enumerate(order)}
    stages = []
    for n in order:
        t = tickets[n]
        prompt = t["ai_prompt"].replace("\r\n", "\n").strip("\n")
        paths = prompt_paths(prompt)
        cls = critical_paths.classify("auto", paths, frozen)
        model, effort = tier_of(prompt)
        sid = sid_of[n]
        stages.append({
            "id": f"S{sid}", "issue": f"{repo}#{n}", "title": (t.get("title") or "").strip(),
            "file": f"stage-{sid}-{slugify(t.get('title'))}.md",
            "depends": [f"S{sid_of[b]}" for b in blockers[n] if b in sid_of],
            "outside_blockers": [f"#{b}" for b in blockers[n] if b not in sid_of],
            "model": model, "effort": effort,
            "class": cls["class"], "why": cls["why"],
            "gate": "auto" if cls["class"] == "standard" else "human",
            "hash": prompt_hash(prompt), "updated_at": t.get("updated_at"),
            "text": stage_text(sid, t, repo, prompt, paths, taken),
        })
    flags = f"Plan flags: `run: to-end` · `merge: auto` · `plan-dir: delete` · `final-merge: {method}`"
    return {"repo": repo, "maintainer": maintainer, "taken": taken, "final_merge": method,
            "flags": flags, "stages": stages, "skipped": skipped}


def index_text(batch: dict) -> str:
    rows = ["| Stage | File | Depends | mode | exec | model | effort | gate | estimate | repo |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for s in batch["stages"]:
        name = f"{s['id']} {s['title']}".replace("|", "\\|")
        rows.append(f"| {name} | `{s['file']}` | {', '.join(s['depends']) or '—'} | direct | inline "
                    f"| {s['model']} | {s['effort']} | {s['gate']} | — | |")
    return "\n".join(rows) + "\n\n" + batch["flags"] + "\n"


def write_out(batch: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for s in batch["stages"]:
        (out / s["file"]).write_text(s["text"], encoding="utf-8")
    (out / "index.md").write_text(index_text(batch), encoding="utf-8")
    data = dict(batch, stages=[{k: v for k, v in s.items() if k != "text"} for s in batch["stages"]])
    (out / "batch.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def report(batch: dict) -> str:
    lines = [(f"issue-batch: {len(batch['stages'])} stage(s) from {batch['repo']}, "
              f"{len(batch['skipped'])} skipped")]
    for s in batch["stages"]:
        dep = f", after {', '.join(s['depends'])}" if s["depends"] else ""
        lines.append(f"  {s['id']} ← {s['issue']} ({s['class']}: {s['why']}){dep}")
        if s["outside_blockers"]:
            lines.append(f"    blocked outside the batch by {', '.join(s['outside_blockers'])}")
    for k in batch["skipped"]:
        lines.append(f"  skipped {k['issue']}: {k['why']}")
    lines.append(f"final-merge: {batch['final_merge']}")
    lines.append(batch["flags"])
    return "\n".join(lines)


# -- check --------------------------------------------------------------------

def snapshot_of(text: str) -> tuple[str, int, str] | None:
    """(repo, number, hash) of a generated stage file, or None."""
    issue = snap = None
    for line in text.splitlines():
        m = ISSUE_LINE_RE.match(line) if issue is None else None
        if m:
            issue = (m.group(1), int(m.group(2)))
        m = SNAPSHOT_RE.match(line)
        if m:
            snap = m.group(1)
            break
    if issue and snap:
        return issue[0], issue[1], snap
    return None


def compare(texts: dict[str, str], fetch) -> list[dict]:
    """Each stage file's snapshot against its issue as it reads now: stage id
    -> text in, one result per stage that holds a snapshot out."""
    results = []
    for sid, text in texts.items():
        snap = snapshot_of(text)
        if not snap:
            continue
        repo, number, old = snap
        t = fetch(repo, number)
        new = prompt_hash((t.get("ai_prompt") or "").replace("\r\n", "\n").strip("\n"))
        results.append({"id": sid, "issue": f"{repo}#{number}", "old": old, "new": new,
                        "parked": new != old})
    return results


def check(plan_dir: Path, fetch) -> list[dict]:
    return compare({"S" + path.name.split("-")[1]: path.read_text(encoding="utf-8")
                    for path in sorted(plan_dir.glob("stage-*.md"))}, fetch)


def park_entries(results: list[dict]) -> str:
    out = []
    for r in results:
        if not r["parked"]:
            continue
        out.append(f"""### {r['id']}: issue {r['issue']} changed after its snapshot

- **From:** {r['id']} (issue batch check)
- **What:** The AI prompt of {r['issue']} no longer matches the snapshot taken at the start yes (sha256 {r['old'][:12]} → {r['new'][:12]}). The stage was not run from the changed text.
- **Why parked:** an issue edited after the start yes needs a person to approve the new prompt before it is worked; re-run the batch build for it, or drop the stage.
""")
    return "\n".join(out)


def with_entries(text: str, results: list[dict]) -> str:
    """`PARKED.md`'s text with an entry for each changed issue that has none
    there yet, so checking again on a resume adds nothing twice. Raises
    `parked.ParkedError` when the file has no `## Entries` section."""
    lines = text.splitlines()
    start, end = parked.entries_section(lines)
    taken = {parked.title_of(lines[s:e]) for s, e in parked.blocks(lines, start + 1, end)}
    entries = park_entries(results)
    new = [b for b in (parked.parse_entries(entries) if entries else []) if parked.title_of(b) not in taken]
    return "\n".join(parked.add_to_entries(lines, new)) + "\n" if new else text


# -- the real adapter and gh --------------------------------------------------

def adapter_fetch(repo: str, number: int) -> dict:
    try:
        r = subprocess.run([sys.executable, str(ADAPTER), "fetch", "--repo", repo,
                            "--number", str(number)], check=False, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=FETCH_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        raise BatchError(f"cannot read {repo}#{number}: no answer in {FETCH_TIMEOUT_SECONDS} s")
    if r.returncode != 0:
        raise BatchError(f"cannot read {repo}#{number}: {(r.stderr or r.stdout).strip()[:300]}")
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise BatchError(f"cannot read {repo}#{number}: the adapter's output is not JSON")


def gh_text(args: list[str]) -> str | None:
    r = subprocess.run(["gh", *args], check=False, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def lookup_merge(repo: str) -> tuple[object, object]:
    raw = gh_text(["api", f"repos/{repo}"])
    settings = json.loads(raw) if raw else None
    default = (settings or {}).get("default_branch") if isinstance(settings, dict) else None
    raw = gh_text(["api", f"repos/{repo}/rules/branches/{default}"]) if default else None
    try:
        rules = json.loads(raw) if raw else None
    except ValueError:
        rules = None
    return settings, rules


def frozen_list(clone: Path) -> dict:
    try:
        return critical_paths.rebuild(clone, critical_paths.anchor(clone, None, dict(os.environ)))
    except critical_paths.CriticalError as exc:
        raise BatchError(f"cannot build the critical list: {exc}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write one stage per maintainer-authored issue")
    b.add_argument("--repo", required=True, metavar="OWNER/NAME")
    b.add_argument("--issue", action="extend", nargs="+", default=[], metavar="REF")
    b.add_argument("--out", required=True)
    b.add_argument("--maintainer")
    b.add_argument("--clone", default=".")
    b.add_argument("--repo-json")
    b.add_argument("--rules-json")
    c = sub.add_parser("check", help="park any stage whose issue changed since its snapshot")
    c.add_argument("--plan-dir", default=".plan")
    c.add_argument("--park", action="store_true")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "check":
            results = check(Path(args.plan_dir), adapter_fetch)
            for r in results:
                print(f"{r['id']} {r['issue']}: " + ("parked — the AI prompt changed since the snapshot"
                                                     if r["parked"] else "ok"))
            entries = park_entries(results)
            if entries and args.park:
                try:
                    path, lines, newline = parked.load(Path(args.plan_dir))
                    text = "\n".join(lines) + "\n"
                    new = with_entries(text, results)
                except parked.ParkedError as exc:
                    raise BatchError(f"PARKED.md was not updated: {exc}")
                if new != text:
                    parked.save(path, new.splitlines(), newline)
            return 1 if entries else 0

        if not re.match(r"^[\w.-]+/[\w.-]+$", args.repo):
            raise BatchError(f"--repo {args.repo!r} is not OWNER/NAME")
        for ref in args.issue:  # refuse a bad reference before any read
            parse_ref(ref, args.repo)
        maintainer = args.maintainer or (gh_text(["api", "user", "--jq", ".login"]) or "").strip()
        if not maintainer:
            raise BatchError("cannot tell who the maintainer is; pass --maintainer LOGIN")
        if args.repo_json:
            settings = final_merge.read_json(args.repo_json)
            rules = final_merge.read_json(args.rules_json) if args.rules_json else None
        else:
            settings, rules = lookup_merge(args.repo)
        batch = build(args.repo, args.issue, adapter_fetch, maintainer,
                      frozen_list(Path(args.clone)), settings, rules)
        write_out(batch, Path(args.out))
        print(report(batch))
        return 0
    except BatchError as exc:
        print(f"issue-batch: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())

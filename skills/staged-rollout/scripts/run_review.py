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
the review shows its blockers and the resume command instead.

The queue executor (`post_queue()`, subcommand `post`) runs the driver's
queue file only for the repositories whose merge the person said yes to,
after that yes. It replays each item's adapter arguments without the run
marker, with the files the item carried written back to a scratch folder,
and records every item it posted in `posted.jsonl` beside the queue, so a
second run never posts one twice. Without `--confirm` it prints what it
would post and posts nothing.

Subcommands:

  asks  --state-dir D --plan .plan/PLAN.md   the final ask as JSON
  post  --state-dir D --plan .plan/PLAN.md --yes <repo> [--yes <repo>] [--confirm]
  cap   --plan-dir .plan [--mine K]   may one more side-by-side be built? exit 3: no
  check --plan-dir .plan              the card rule on the defaults files and
                                      the review; exit 1 lists each miss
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

import multi_repo as mr

REVIEW_NAME = "RUN-REVIEW.md"
POSTED_FILE = "posted.jsonl"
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
PUSH_TRIES = 3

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
          resume: str, defaults: dict | None = None) -> dict:
    """Everything the sections read, in one dict. `run` is `running` or
    `stopped:<reason>`; `stages` the index rows; `ledger` id -> row (status,
    verified, result); `final` the driver's final state; `records` the
    stage records this run; `queue` the queue file's items; `defaults`
    id -> the text of that stage's defaults file."""
    return {"slug": slug, "run": run, "updated": updated, "stages": stages, "ledger": ledger,
            "final": final, "records": records, "parked": parked, "queue": queue,
            "refused": refused, "resume": resume, "defaults": defaults or {}}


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
    where-to-look line, every side-by-side the whole card. One line per miss."""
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
        for need in needs[where]:
            if not any(re.match(rf"\s+- {need}\b[^:]*:\s*\S", x) for x in lines[1:]):
                errors.append(f"{label} -- no `{need}` line")
        if where == TITLES["side_by_side"] and not re.search(
                r"I built .+ and .+\. You need to decide which to keep\.", lines[0]):
            errors.append(f"{label} -- not the card sentence")
    return errors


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
        where = parked.get(sid, {}).get("pr") or last_record(f, sid).get("pr") or ""
        look = where or f"`.plan/LEDGER.md` › notes of {sid}, and `.plan/BLOCKED.md` › {sid} if present"
        lines.append(f"- **{name_of(f, sid)}** — {b['outcome']}: {b['message']}")
        lines.append(f"  - Where to look: {look}")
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
        lines += [f"- **{card['title']}** — I built {v['A']} and {v['B']}. You need to decide which "
                  f"to keep.{over}",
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


def publish(repo: Path, branch: str, text: str, path: str = f".plan/{REVIEW_NAME}") -> str:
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
        r = _git(repo, "commit-tree", tree, "-p", base, "-m", COMMIT_MESSAGE)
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
    done = {item_key(p) for p in posted}
    asks = []
    for r in repos:
        posts = [{"op": i.get("op"), "target": i.get("target"), "unit": i.get("unit"), "text": i.get("text", "")}
                 for i in queue if repo_of(i, repos) == r["repo"] and item_key(i) not in done]
        asks.append({"repo": r["repo"], "header": ASK_HEADER, "answers": list(ANSWERS),
                     "final_merge": r["final_merge"], "posts": posts})
    return asks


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


def post_queue(state_dir: Path, plan_text: str, yes: list[str], confirm: bool,
               run=subprocess.run, adapter: Path = ADAPTER) -> list[dict]:
    """The queue executor: after the merge yes, post every queued item of a
    repository named in `yes`, once. Nothing for any other repository, and
    nothing at all without a yes. Returns one result per item considered."""
    queue = load_jsonl(state_dir / "queue.jsonl")
    posted_path = state_dir / POSTED_FILE
    done = {item_key(p) for p in load_jsonl(posted_path)}
    repos = repositories(plan_text)
    env = {k: v for k, v in os.environ.items() if k not in RUN_MARKER_VARS}
    results = []
    for item in queue:
        repo = repo_of(item, repos)
        key = item_key(item)
        if key in done:
            results.append({"target": item.get("target"), "repo": repo, "status": "already posted"})
            continue
        if repo not in yes:
            results.append({"target": item.get("target"), "repo": repo, "status": "held: no merge yes"})
            continue
        if not confirm:
            results.append({"target": item.get("target"), "repo": repo, "status": "would post",
                            "op": item.get("op"), "text": item.get("text", "")})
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


# --- the command line -----------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("asks", help="the final ask as JSON: one Merge? per repository, or none")
    a.add_argument("--state-dir", required=True, type=Path)
    a.add_argument("--plan", required=True, type=Path)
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
    args = p.parse_args(argv)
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
        print(json.dumps({"asks": asks}, indent=2, ensure_ascii=False))
        return 0
    if not args.yes:
        print("run-review: no --yes: nothing is posted before a merge yes", file=sys.stderr)
        return 2
    results = post_queue(args.state_dir, plan_text, args.yes, args.confirm)
    print(json.dumps({"results": results}, indent=2, ensure_ascii=False))
    return 1 if any(r["status"] == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())

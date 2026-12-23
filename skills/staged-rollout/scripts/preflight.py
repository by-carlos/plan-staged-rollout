#!/usr/bin/env python3
"""Run a stage session's preflight (PLAN.md protocol step 0) in one call.

A stage session used to run each preflight check as its own tool call: about
eight turns, each re-reading the whole session, before any stage work. This
runs them all and prints one verdict for the model to act on:

  OK                 every check passed; nothing to report.
  REPORT: <n> ...    nothing stops the stage, but each listed line is for the
                     preflight report, and some name an action the model
                     takes (record a self-healed `done`, enter a worktree,
                     regenerate the brief).
  STOP: <reason>     a hard gate failed or the ledger has drifted from git
                     and PR state. The lines under it say what was found and
                     what would fix it. The model reports it and stops.

On OK and REPORT the ledger slice (`ledger_slice.py`) follows, printed after
the sync so it shows the plan branch as it now stands. On STOP nothing
follows the report.

The checks, in the protocol's order:

  0.0  `.plan/PLAN.md` is tracked by git; the plan branch has an upstream.
  0.1  `git fetch origin`.
  0.2  Fast-forward the local plan branch to `origin/plan-<slug>` (in the
       worktree that has it checked out, or by a fetch refspec when none
       has), then check it is not ahead of origin.
  0.3  A clean working tree here and in the main clone.
  0.4  The two-tree rule: the clone is on `plan-<slug>`; a session in a
       worktree is in this stage's own worktree.
  0.5  Reconcile the plan branch's ledger rows against `gh pr list`,
       `git for-each-ref --no-merged plan-<slug>` and
       `git worktree list --porcelain`, classifying each mismatch as the
       protocol does; list every block (a `blocked` row or a
       `.plan/BLOCKED.md` section).
  0.6  The brief's line-1 stamp against `PLAN.md`'s blob hash.

What each class means, and what the model does about it, stays in PLAN.md.
This script only writes what the protocol's own commands write: the fetch
and the fast-forward. It never pushes, stashes, resets, deletes a branch or
removes a worktree, and it does not record a self-healed `done`: that edit
is the model's.

A stage whose stage-index `repo` cell names another repository is not
reconciled here; the report names it, for `multi_repo.py pr-state`.

This file is also copied into each plan as `.plan/preflight.py`, beside
`.plan/ledger_slice.py`, which it imports. Standard library only, plus the
`git` and `gh` command-line tools.

Invoke from the session's starting tree (the clone, or a resumed stage's
worktree) as
`python3 <path>/preflight.py --slug <slug> --stage S3 [--plan-dir .plan]`.

Exit codes: 0 OK or REPORT; 1 STOP; 2 usage error (a stage the plan does
not have, a plan folder that cannot be read).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# No `__pycache__/` beside the copy in `.plan/`: it would be an untracked
# file that fails the clean-tree check this script runs.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_slice  # noqa: E402  (the copy beside this file)

TIMEOUT = 180
STAMP_RE = re.compile(r"Generated from PLAN\.md @ ([0-9a-f]+)")
LIST_CAP = 20


class Stop(Exception):
    """A hard gate failed: the first line is the reason, the rest detail."""

    def __init__(self, reason: str, *lines: str):
        super().__init__(reason)
        self.reason = reason
        self.lines = list(lines)


class UsageError(Exception):
    pass


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    argv = cmd
    if cmd[0] == "gh" and os.environ.get("PSR_GH"):  # a `run: to-end` session asks the driver (gh_proxy.py)
        argv = [sys.executable, os.environ["PSR_GH"], *cmd[1:]]
    try:
        return subprocess.run(
            argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=TIMEOUT,
        )
    except FileNotFoundError:
        return subprocess.CompletedProcess(cmd, 127, "", f"{cmd[0]}: command not found")
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", f"timed out after {TIMEOUT}s")


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return run(["git", *args], cwd=cwd)


def err(cp: subprocess.CompletedProcess) -> str:
    text = (cp.stderr or cp.stdout or "").strip()
    return text.splitlines()[-1] if text else f"exit {cp.returncode}"


def capped(lines: list[str]) -> list[str]:
    if len(lines) <= LIST_CAP:
        return lines
    return lines[:LIST_CAP] + [f"... and {len(lines) - LIST_CAP} more"]


# ---------------------------------------------------------------- plan text

def stage_columns(plan_text: str) -> dict[str, dict[str, str]]:
    """Stage id -> its stage-index row, keyed by lower-cased header."""
    lines = plan_text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("## Stage index")), None)
    if start is None:
        raise UsageError("PLAN.md has no '## Stage index' section")
    header, rows = None, {}
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = ledger_slice.split_row(line)
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if set(cells[0]) <= set("-: "):
            continue
        m = ledger_slice.STAGE_RE.match(cells[0])
        if m:
            rows[m.group(1)] = dict(zip(header, cells))
    if not rows:
        raise UsageError("the stage index has no rows")
    return rows


def other_repo(row: dict[str, str]) -> str:
    value = row.get("repo", "").strip("` ")
    return "" if value in ledger_slice.NO_VALUE else value


# -------------------------------------------------------------- git & gh state

@dataclass
class Worktree:
    path: Path
    branch: str | None  # short name; None when detached
    prunable: bool = False


def worktrees(cwd: Path) -> list[Worktree]:
    cp = git("worktree", "list", "--porcelain", cwd=cwd)
    if cp.returncode != 0:
        raise Stop("cannot list worktrees", f"git worktree list: {err(cp)}")
    out: list[Worktree] = []
    for block in cp.stdout.strip().split("\n\n"):
        path, branch, prunable = None, None, False
        for line in block.splitlines():
            if line.startswith("worktree "):
                path = Path(line[len("worktree "):])
            elif line.startswith("branch refs/heads/"):
                branch = line[len("branch refs/heads/"):]
            elif line.startswith("prunable"):
                prunable = True
        if path is not None:
            out.append(Worktree(path, branch, prunable))
    return out


def stage_of(branch: str, slug: str) -> str | None:
    """`plan-<slug>-s3` / `-s3-redo-2` -> `S3`; `-sf` -> `SF`; else None."""
    m = re.fullmatch(rf"plan-{re.escape(slug)}-s(\d+[a-z]?|f)(?:-redo-\d+)?", branch)
    if not m:
        return None
    return "SF" if m.group(1) == "f" else "S" + m.group(1)


@dataclass
class StageState:
    branches: list[str] = field(default_factory=list)   # unmerged stage branches
    trees: list[Worktree] = field(default_factory=list)
    prs: list[dict] = field(default_factory=list)       # PRs into plan-<slug>

    def merged(self) -> list[dict]:
        return [p for p in self.prs if p.get("state") == "MERGED"]

    def open(self) -> list[dict]:
        return [p for p in self.prs if p.get("state") == "OPEN"]


def pr_ref(pr: dict) -> str:
    return f"#{pr.get('number')}"


def gh_prs(args: list[str], cwd: Path) -> list[dict]:
    cp = run(["gh", "pr", "list", *args, "--json",
              "number,state,headRefName,baseRefName,url", "--limit", "1000"], cwd=cwd)
    if cp.returncode != 0:
        raise Stop(
            "cannot read pull request state, so the ledger cannot be reconciled",
            f"gh pr list {' '.join(args)}: {err(cp)}",
            "fix: make `gh` available and signed in for this repository, then run preflight again",
        )
    try:
        return json.loads(cp.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise Stop("cannot read pull request state", f"gh pr list returned no JSON: {exc}")


# ------------------------------------------------------------------- checks

class Preflight:
    def __init__(self, cwd: Path, plan_dir: Path, slug: str, stage: str):
        self.cwd = cwd
        self.plan_dir = plan_dir
        self.slug = slug
        self.branch = f"plan-{slug}"
        self.stage = stage
        self.report: list[str] = []
        self.drift: list[str] = []
        self.checked: list[str] = []

    # 0.0 -----------------------------------------------------------------
    def check_git(self) -> None:
        cp = git("rev-parse", "--show-toplevel", cwd=self.cwd)
        if cp.returncode != 0:
            raise Stop("this directory is not inside a git repository",
                       f"git rev-parse: {err(cp)}")
        self.top = Path(cp.stdout.strip())
        try:
            self.rel = self.plan_dir.resolve().relative_to(self.top.resolve()).as_posix()
        except ValueError:
            raise Stop(f"the plan folder {self.plan_dir} is outside this repository ({self.top})")
        plan_md = f"{self.rel}/PLAN.md"
        cp = git("ls-files", "--error-unmatch", plan_md, cwd=self.top)
        if cp.returncode != 0:
            rule = git("check-ignore", "-v", plan_md, cwd=self.top).stdout.strip()
            raise Stop(
                f"{plan_md} is not tracked by git, so no stage can open a PR",
                f"ignore rule: {rule}" if rule else "no ignore rule names it: it was never committed",
                f"fix: remove the ignore rule and commit {self.rel}/ on {self.branch}, then run preflight again",
            )
        cp = git("rev-parse", "--abbrev-ref", f"{self.branch}@{{upstream}}", cwd=self.top)
        if cp.returncode != 0:
            raise Stop(
                f"{self.branch} has no upstream, so the fetch and fast-forward would do nothing",
                f"git rev-parse {self.branch}@{{upstream}}: {err(cp)}",
                f"fix: `git push -u origin {self.branch}` (a feature branch, no approval needed), then run preflight again",
            )
        self.checked.append("plan tracked, upstream set")

    # 0.1 -----------------------------------------------------------------
    def fetch(self) -> None:
        cp = git("fetch", "origin", cwd=self.top)
        if cp.returncode != 0:
            raise Stop("`git fetch origin` failed, so git state cannot be verified",
                       f"git fetch: {err(cp)}")
        self.checked.append("fetched")

    # 0.2 -----------------------------------------------------------------
    def sync(self) -> None:
        self.trees = worktrees(self.top)
        holder = next((w for w in self.trees if w.branch == self.branch), None)
        if holder is not None:
            cp = git("merge", "--ff-only", f"origin/{self.branch}", cwd=holder.path)
            how = "plan branch fast-forwarded"
        else:
            cp = git("fetch", "origin", f"{self.branch}:{self.branch}", cwd=self.top)
            how = "plan branch fast-forwarded by fetch"
        if cp.returncode != 0:
            raise Stop(
                f"{self.branch} will not fast-forward to origin/{self.branch}: it has diverged, "
                "or local changes are in the way",
                f"git: {err(cp)}",
                "fix: settle the divergence by hand; preflight never resets or force-pushes",
            )
        cp = git("rev-list", "--count", f"origin/{self.branch}..{self.branch}", cwd=self.top)
        if cp.returncode != 0:
            raise Stop(f"cannot compare {self.branch} with origin", f"git rev-list: {err(cp)}")
        ahead = int(cp.stdout.strip() or 0)
        if ahead:
            raise Stop(
                f"{self.branch} has {ahead} unpushed commit(s) that origin/{self.branch} lacks",
                f"see them: git log origin/{self.branch}..{self.branch}",
                "fix: push the plan branch, or discard the commits — the user's call; "
                "they would flow into every stage worktree and the squash merge",
            )
        self.checked.append(how)

    # 0.3 -----------------------------------------------------------------
    def clean(self) -> None:
        self.clone = self.trees[0].path if self.trees else self.top
        here = self.top.resolve()
        for label, path in (("this tree", self.top), ("the main clone", self.clone)):
            if label == "the main clone" and Path(path).resolve() == here:
                continue
            cp = git("status", "--porcelain", cwd=path)
            if cp.returncode != 0:
                raise Stop(f"cannot read the status of {label} ({path})", f"git status: {err(cp)}")
            dirty = [l for l in cp.stdout.splitlines() if l.strip()]
            if dirty:
                raise Stop(
                    f"{label} ({path}) has uncommitted changes",
                    *capped(dirty),
                    "fix: commit or remove them yourself; preflight never stashes",
                )
        self.checked.append("trees clean")

    # 0.4 -----------------------------------------------------------------
    def position(self, own_repo: str) -> None:
        git_dir = git("rev-parse", "--absolute-git-dir", cwd=self.top).stdout.strip()
        common = git("rev-parse", "--git-common-dir", cwd=self.top).stdout.strip()
        common_abs = (self.top / common).resolve() if common else None
        self.in_worktree = bool(git_dir and common_abs and Path(git_dir).resolve() != common_abs)
        clone_tree = self.trees[0] if self.trees else None
        clone_head = clone_tree.branch if clone_tree else None
        if clone_head != self.branch:
            sid = stage_of(clone_head or "", self.slug)
            if clone_head is None:
                what = "a detached HEAD"
            elif sid:
                what = f"{sid}'s stage branch {clone_head}"
            else:
                what = f"branch {clone_head}"
            raise Stop(
                f"the main clone ({self.clone}) is on {what}, not {self.branch} (the two-tree rule)",
                f"fix: check {self.branch} back out in the clone and give each stage its own worktree; "
                "never run a stage in the clone",
            )
        self.own_tree = None
        if self.in_worktree:
            here = next((w for w in self.trees if w.path.resolve() == self.top.resolve()), None)
            head = here.branch if here else None
            if own_repo:
                raise Stop(
                    f"{self.stage} lives in repository {own_repo}: its session stays in the home clone",
                    f"this session is in the worktree {self.top}",
                    f"fix: start the session in the home clone ({self.clone})",
                )
            if head is None or stage_of(head, self.slug) != self.stage:
                raise Stop(
                    f"this session is in the worktree {self.top} on "
                    f"{'a detached HEAD' if head is None else head}, not {self.stage}'s stage branch",
                    f"fix: start a fresh stage in the clone ({self.clone}); a resumed stage in its own worktree",
                )
            self.own_tree = here
            self.checked.append(f"in {self.stage}'s worktree")
        else:
            self.checked.append("in the clone")

    # 0.5 -----------------------------------------------------------------
    def reconcile(self, index: dict[str, dict[str, str]], led: ledger_slice.Ledger,
                  blocked: dict[str, str]) -> None:
        slug = self.slug
        states: dict[str, StageState] = {}

        def st(sid: str) -> StageState:
            return states.setdefault(sid, StageState())

        cp = git("for-each-ref", f"--no-merged={self.branch}", "--format=%(refname)",
                 "refs/heads", "refs/remotes/origin", cwd=self.top)
        if cp.returncode != 0:
            raise Stop("cannot list unmerged branches", f"git for-each-ref: {err(cp)}")
        for ref in cp.stdout.split():
            name = ref.removeprefix("refs/heads/").removeprefix("refs/remotes/origin/")
            sid = stage_of(name, slug)
            if sid and name not in st(sid).branches:
                st(sid).branches.append(name)
        for w in self.trees:
            sid = stage_of(w.branch or "", slug)
            if sid:
                st(sid).trees.append(w)

        for pr in gh_prs(["--base", self.branch, "--state", "all"], self.top):
            sid = stage_of(pr.get("headRefName", ""), slug)
            if sid:
                st(sid).prs.append(pr)
        for pr in gh_prs(["--state", "open"], self.top):
            sid = stage_of(pr.get("headRefName", ""), slug)
            if sid and pr.get("baseRefName") != self.branch:
                self.drift.append(
                    f"drift: {sid}'s open PR {pr_ref(pr)} ({pr.get('headRefName')}) is based on "
                    f"{pr.get('baseRefName')}, not {self.branch}"
                )

        elsewhere = []
        for sid in index:
            if other_repo(index[sid]):
                elsewhere.append(f"{sid} ({other_repo(index[sid])})")
                continue
            self._classify(sid, led.status_of(sid), states.get(sid, StageState()))
        for sid in states:
            if sid not in index:
                s = states[sid]
                where = ", ".join(s.branches + [str(w.path) for w in s.trees])
                self.report.append(f"not in the stage index: {sid} has {where}")
        if elsewhere:
            self.report.append(
                "other repository: " + ", ".join(elsewhere) + " — reconcile each with "
                f"`multi_repo.py pr-state --home . --slug {slug} --stage <id>` "
                "(PLAN.md, A stage in another repository)"
            )

        for sid in index:
            role = " (this stage)" if sid == self.stage else ""
            if led.status_of(sid) == "blocked":
                self.report.append(f"block: {sid}{role} — its ledger row reads `blocked`; the runbook is in the slice")
            if sid in blocked:
                self.report.append(
                    f"block: {sid}{role} — a section in {self.rel}/BLOCKED.md "
                    f"(its row reads `{led.status_of(sid) or 'no row'}`)"
                )
        if not self.drift:
            self.checked.append("ledger reconciled")

    def _classify(self, sid: str, row: str | None, s: StageState) -> None:
        own = sid == self.stage
        merged, open_ = s.merged(), s.open()
        live_branches = s.branches if not merged else []
        trees = ", ".join(str(w.path) for w in s.trees)

        if row == "doing" and merged:
            line = (f"self-healing: {sid}'s row reads `doing` and its PR {pr_ref(merged[0])} is merged — "
                    f"record it `done` on {self.branch} (finish step 5's bookkeeping)")
            if own:
                line += "; this is the stage this session was launched to run: it is finished, skip to finish step 6"
            self.report.append(line)
            if s.trees:
                self.report.append(f"orphan worktree: {trees} ({sid}'s PR is merged) — offer removal, never unasked")
            return
        if row == "done":
            if open_:
                self.drift.append(f"drift: {sid}'s row reads `done` but its PR {pr_ref(open_[0])} is open")
            elif s.prs and not merged:
                self.drift.append(f"drift: {sid}'s row reads `done` but none of its PRs "
                                  f"({', '.join(pr_ref(p) for p in s.prs)}) is merged")
        stale = [w for w in s.trees if w.prunable or row in ("done", "skipped") or merged]
        for w in stale:
            self.report.append(f"orphan worktree: {w.path} ({sid}"
                               f"{' — prunable' if w.prunable else ', merged or finished'}) — "
                               "offer removal, never unasked")
        if row in ("done", "skipped") or (row == "blocked" and not own):
            return  # a blocked stage is listed as a block, not as a sibling
        live_trees = [w for w in s.trees if w not in stale]

        if own:
            if row == "todo" or row is None:
                if self.own_tree is not None:
                    if live_branches:
                        self.report.append(
                            f"resume: {sid}'s branch {live_branches[0]} already has commits and this session "
                            "is in its worktree — pick up from the stage file's unticked steps"
                        )
                    return
                if live_branches or live_trees:
                    found = ", ".join([f"branch {b} with commits" for b in live_branches]
                                      + [f"worktree {w.path}" for w in live_trees])
                    self.drift.append(
                        f"drift: this session's stage {sid} reads `todo` but already has {found} — "
                        "a crashed earlier attempt: resume it (from its worktree) or discard it, don't run over it"
                    )
                return
            if row == "doing" and self.own_tree is None:
                if live_trees:
                    self.report.append(f"resume: enter {sid}'s worktree {live_trees[0].path} "
                                       "(step 0.4); never check its branch out in the clone")
                elif live_branches:
                    self.report.append(f"resume: {sid}'s branch {live_branches[0]} has no worktree — "
                                       "make one from that branch (step 4), never check it out in the clone")
            return

        if live_branches or live_trees:
            parts = [f"branch {b}" for b in live_branches] + [f"worktree {w.path}" for w in live_trees]
            pr = f"open PR {pr_ref(open_[0])}" if open_ else "no open PR"
            self.report.append(f"live sibling: {sid} (row `{row or 'no row'}`) — {', '.join(parts)}; {pr}")

    # 0.6 -----------------------------------------------------------------
    def brief(self) -> None:
        cp = git("show", f"{self.branch}:{self.rel}/BRIEF.md", cwd=self.top)
        if cp.returncode != 0:
            self.checked.append("no brief")
            return
        first = cp.stdout.splitlines()[0] if cp.stdout else ""
        m = STAMP_RE.search(first)
        blob = git("rev-parse", f"{self.branch}:{self.rel}/PLAN.md", cwd=self.top).stdout.strip()[:12]
        if m and blob and m.group(1)[:12] == blob:
            self.checked.append("brief current")
            return
        stamp = m.group(1) if m else "no stamp on line 1"
        self.report.append(
            f"stale brief: {self.rel}/BRIEF.md stamp {stamp}, PLAN.md is {blob or 'unreadable'} — "
            f"regenerate it (step 0.6) and commit it on {self.branch} before anything reads it"
        )

    # ---------------------------------------------------------------------
    def run(self) -> tuple[str, list[str]]:
        self.check_git()
        try:
            plan_text = git("show", f"{self.branch}:{self.rel}/PLAN.md", cwd=self.top).stdout
            index = stage_columns(plan_text or (self.plan_dir / "PLAN.md").read_text(encoding="utf-8"))
        except OSError as exc:
            raise UsageError(f"cannot read the plan: {exc}")
        if self.stage not in index:
            raise UsageError(f"{self.stage} is not in PLAN.md's stage index ({', '.join(index)})")
        self.fetch()
        self.sync()
        self.clean()
        self.position(other_repo(index[self.stage]))
        # Re-read after the sync: the plan branch as it now stands.
        plan_text = git("show", f"{self.branch}:{self.rel}/PLAN.md", cwd=self.top).stdout
        index = stage_columns(plan_text)
        led_cp = git("show", f"{self.branch}:{self.rel}/LEDGER.md", cwd=self.top)
        if led_cp.returncode != 0:
            raise Stop(f"{self.branch} has no {self.rel}/LEDGER.md", f"git show: {err(led_cp)}")
        led = ledger_slice.Ledger(led_cp.stdout)
        bl = git("show", f"{self.branch}:{self.rel}/BLOCKED.md", cwd=self.top)
        blocked = ledger_slice.parse_blocked(bl.stdout) if bl.returncode == 0 else {}
        self.reconcile(index, led, blocked)
        self.brief()
        if self.drift:
            raise Stop(self.drift[0], *self.drift[1:], *self.report)
        if self.report:
            return f"REPORT: {len(self.report)} item(s) for the preflight report, then continue", self.report
        return "OK", []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a stage session's preflight and print one verdict.")
    parser.add_argument("--slug", required=True, help="the plan's slug: the plan branch is plan-<slug>")
    parser.add_argument("--stage", required=True, help="this session's stage: S3, 3, S12b or SF")
    parser.add_argument("--plan-dir", default=".plan", help="the plan folder (default .plan)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        stage = ledger_slice.norm_stage(args.stage)
    except ledger_slice.SliceError as exc:
        print(f"preflight: {exc}", file=sys.stderr)
        return 2
    pf = Preflight(Path.cwd(), Path(args.plan_dir), args.slug, stage)
    try:
        verdict, lines = pf.run()
    except UsageError as exc:
        print(f"preflight: {exc}", file=sys.stderr)
        return 2
    except Stop as stop:
        print(f"STOP: {stop.reason}")
        for line in stop.lines:
            print(f"  - {line}")
        if pf.checked:
            print("Passed before the stop: " + ", ".join(pf.checked))
        return 1
    print(verdict)
    for line in lines:
        print(f"  - {line}")
    print(f"Checked: {', '.join(pf.checked)}")
    print()
    try:
        sys.stdout.write(ledger_slice.build(Path(args.plan_dir), stage))
    except ledger_slice.SliceError as exc:
        print(f"(no ledger slice: {exc} — read the status table, the depends stages' notes blocks "
              f"and {args.plan_dir}/BLOCKED.md from the files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

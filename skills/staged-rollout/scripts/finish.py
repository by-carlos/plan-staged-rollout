#!/usr/bin/env python3
"""Run a stage's finish bookkeeping (PLAN.md protocol step 7) in two calls.

A stage session used to run the finish protocol's bookkeeping one tool call at
a time, around the merge question: about ten turns, each re-reading the whole
session. This runs it as two subcommands, one on each side of that question,
and each prints one verdict in the preflight script's format:

  OK                 every step ran; nothing to report.
  REPORT: <n> ...    the steps ran, but each listed line is for the finish
                     report, and some name an action the session takes
                     (re-sync with a sibling, open the PR another way).
  STOP: <reason>     a step failed or a gate held. The lines under it say what
                     was found and what would fix it; `Done before the stop`
                     says what had already been written.

pre-merge (from the stage's worktree, after the Acceptance evidence is pasted
into the stage's notes block, and any frozen-decision amendment is made):

  1. With `--verified yes`, a stop when the stage's notes block holds no
     evidence, meaning no text beyond the script's own bookkeeping, headings,
     parked work and the `Added by` line: nothing is written, committed,
     pushed or opened. Then `git fetch origin`.
  2. The `Actuals:` line (`effortlog.py usage`) into the stage's notes block,
     replacing this session's earlier line on a re-run; `Actuals waived:
     <reason>` when usage cannot be measured.
  3. The `Artifacts check:` line (`artifacts_check.py`), replacing an earlier one.
  4. The stage's row: date, verified mark and the one-line result the session
     passes in. The status reads `doing` (a `todo` row is moved to it), never
     `done`.
  5. Commit `.plan/` on the stage branch, push it.
  6. The PR into `plan-<slug>`: the adapter's dry run, then `pr-create`. An
     open PR for the stage branch is reused, never duplicated.
  7. The sibling re-sync check: a `re-sync` line when `origin/plan-<slug>` has
     moved past this branch.

after-merge (from the clone or the stage worktree, once the stage PR merged):

  1. Fast-forward the clone's `plan-<slug>` (fetch, `merge --ff-only`).
  2. The stage's row on the plan branch must read `doing`: the squash merge
     carried the pre-merge row there. `todo` means the PR has not merged.
  3. `estimates.py check`: on failure, stop and do not record `done`.
  4. Parked work: the entries file the session wrote goes in with `parked.py
     append`. Lines under the notes block's `#### Parked` heading and no
     file is a stop.
  5. Flip the row to `done`, commit, push; a push rejected because a sibling
     won the race is replayed with `git pull --rebase` and pushed again, up to twice.
  6. Teardown lines: each stage worktree, and whether it looks safe to remove.
     Removing it stays with the session.

Stays with the session: running and pasting the Acceptance evidence, the
row's one-line result, frozen-decision amendments, the merge question itself
(and the merge under `merge: auto`), resolving a re-sync or replay conflict,
the teardown, and the end announcement.

The script writes the ledger and `PARKED.md`, commits them, pushes only the
stage branch (pre-merge) and the plan branch (after-merge), never with
`--force`, and opens the stage PR through the plugin's GitHub adapter. It
never merges, rebases a stage branch, resets, stashes, or removes a worktree.

A stage whose stage-index `repo` cell names another repository is refused:
it finishes as PLAN.md's *A stage in another repository* says.

This file is also copied into each plan as `.plan/finish.py`, beside the
`preflight.py`, `ledger_slice.py` and `parked.py` it uses. `effortlog.py`,
`artifacts_check.py`, `estimates.py` and the GitHub adapter are the plugin's:
they are found under `--plugin-root`, then `CLAUDE_PLUGIN_ROOT`, then the
plugin this file sits in. A step whose script is not found is reported, and
the rest still run. Standard library only, plus `git` and `gh`.

Invoke as
`python3 <path>/finish.py pre-merge --slug <slug> --stage S3 --verified yes
--result "<one line>" --title "<PR title>" --body-file <file> [--plan-dir .plan]
[--plugin-root <plugin>] [--repo owner/name] [--dry-run-pr]` and
`python3 <path>/finish.py after-merge --slug <slug> --stage S3
[--parked-file <file>] [--plan-dir .plan] [--plugin-root <plugin>]`.

Exit codes: 0 OK or REPORT; 1 STOP; 2 usage error (a stage the plan does not
have, a plan folder that cannot be read, a bad argument).
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# No `__pycache__/` beside the copy in `.plan/`: it would be an untracked
# file inside the plan folder this script commits.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_slice  # noqa: E402  (the copies beside this file)
import preflight  # noqa: E402
from preflight import Stop, UsageError, err, git, run  # noqa: E402

HERE = Path(__file__).resolve().parent
ACTUALS_RE = re.compile(r"^\s*Actuals:\s*(\S+)\s*→")
WAIVER_RE = re.compile(r"^\s*Actuals waived:\s*\S")
ARTIFACTS_RE = re.compile(r"^\s*Artifacts check:")
ADDED_RE = re.compile(r"^\s*Added by ")
PARKED_HEADING = "#### Parked"
REPO_RE = re.compile(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$")
PUSH_TRIES = 3


# ------------------------------------------------------------------ helpers

def plugin_root(arg: str | None) -> Path | None:
    """The plugin's root: --plugin-root, CLAUDE_PLUGIN_ROOT, then the plugin
    this file sits in (`<root>/skills/staged-rollout/scripts/finish.py`)."""
    for cand in (arg, os.environ.get("CLAUDE_PLUGIN_ROOT"), HERE.parents[2] if len(HERE.parents) > 2 else None):
        if cand and (Path(cand) / "skills" / "staged-rollout" / "scripts" / "effortlog.py").is_file():
            return Path(cand)
    return None


def py(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return run([sys.executable, str(script), *args], cwd=cwd)


def today() -> str:
    return datetime.date.today().isoformat()


def short(sha: str) -> str:
    return sha[:7]


class LedgerFile:
    """LEDGER.md as lines, with the edits the finish makes: a stage's row
    cells, and a line put into (or replaced in) its notes block."""

    def __init__(self, path: Path, sid: str):
        self.path = path
        self.sid = sid
        try:
            self.text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise UsageError(f"cannot read {path}: {exc}")
        self.lines = self.text.splitlines()
        led = ledger_slice.Ledger(self.text)
        if sid not in led.rows:
            raise Stop(f"{path} has no row for {sid} in its ## Status table",
                       "fix: add the stage's row (PLAN.md's stage index lists it), then run this again")
        if sid not in led.blocks:
            raise Stop(f"{path} has no `### {sid}` notes block",
                       "fix: add the block under ## Notes, paste the Acceptance evidence into it, then run this again")
        self.row = led.rows[sid]
        header = next((i for i in led.status if self.lines[i].startswith("|")), None)
        self.cols = {c.lower(): n for n, c in enumerate(ledger_slice.split_row(self.lines[header]))}
        for need in ("status", "verified", "date", "result"):
            if need not in self.cols:
                raise Stop(f"the ## Status table in {path} has no `{need}` column")
        self.block = led.blocks[sid]

    def cell(self, name: str) -> str:
        cells = ledger_slice.split_row(self.lines[self.row])
        n = self.cols[name]
        return cells[n] if n < len(cells) else ""

    def status(self) -> str:
        return self.cell("status").strip("`* ").lower()

    def set_cells(self, **values: str) -> None:
        cells = ledger_slice.split_row(self.lines[self.row])
        while len(cells) < len(self.cols):
            cells.append("—")
        for name, value in values.items():
            cells[self.cols[name]] = value
        self.lines[self.row] = "| " + " | ".join(cells) + " |"

    def block_lines(self) -> list[int]:
        """The notes block's line indexes, re-derived after edits."""
        led = ledger_slice.Ledger("\n".join(self.lines))
        return led.blocks[self.sid]

    def put(self, line: str, replaces: re.Pattern | None = None, same=None) -> str:
        """Replace the block's first line `replaces` matches (and, when `same`
        is given, for which `same(match)` holds), else add `line` at the end
        of the block's own text, above a `#### Parked` heading. Returns
        `replaced` or `added`."""
        idx = self.block_lines()
        if replaces is not None:
            for i in idx[1:]:
                m = replaces.search(self.lines[i])
                if m and (same is None or same(m)):
                    self.lines[i] = line
                    return "replaced"
        body = idx[1:]
        for i in body:
            if self.lines[i].strip() == "_(empty)_":
                self.lines[i] = line
                return "added"
        stop = next((i for i in body if self.lines[i].strip() == PARKED_HEADING), None)
        span = [i for i in body if stop is None or i < stop]
        last = next((i for i in reversed(span) if self.lines[i].strip()), idx[0])
        # Bookkeeping lines sit together; anything else gets a blank line first.
        ours = any(r.search(self.lines[last]) for r in (ACTUALS_RE, WAIVER_RE, ARTIFACTS_RE))
        self.lines[last + 1:last + 1] = [line] if ours else ["", line]
        return "added"

    def parked_lines(self) -> list[str]:
        idx = self.block_lines()
        out, on = [], False
        for i in idx[1:]:
            text = self.lines[i]
            if text.startswith("#### "):
                on = text.strip() == PARKED_HEADING
                continue
            if on and text.strip() and text.strip() != "_(empty)_":
                out.append(text.strip())
        return out

    def has_actuals(self) -> bool:
        return any(ACTUALS_RE.search(self.lines[i]) or WAIVER_RE.search(self.lines[i])
                   for i in self.block_lines()[1:])

    def has_evidence(self) -> bool:
        """Whether the notes block holds any text beyond the finish's own
        bookkeeping: blank lines, `_(empty)_`, the `Actuals:`, waiver,
        `Artifacts check:` and `Added by` lines, `####` headings and parked
        work do not count."""
        parked = False
        for i in self.block_lines()[1:]:
            text = self.lines[i]
            if text.startswith("#### "):
                parked = text.strip() == PARKED_HEADING
                continue
            if parked or text.strip() in ("", "_(empty)_"):
                continue
            if not any(r.search(text) for r in (ACTUALS_RE, WAIVER_RE, ARTIFACTS_RE, ADDED_RE)):
                return True
        return False

    def save(self) -> None:
        end = "\n" if self.text.endswith("\n") or not self.text else ""
        self.path.write_text("\n".join(self.lines) + end, encoding="utf-8")


# -------------------------------------------------------------------- finish

class Finish:
    def __init__(self, args: argparse.Namespace, stage: str):
        self.args = args
        self.stage = stage
        self.slug = args.slug
        self.branch = f"plan-{args.slug}"
        self.root = plugin_root(args.plugin_root)
        self.report: list[str] = []
        self.done: list[str] = []
        self.pr_url: str | None = None
        self.teardown: list[str] = []

    def tool(self, *parts: str) -> Path | None:
        if self.root is None:
            return None
        path = self.root.joinpath(*parts)
        return path if path.is_file() else None

    # shared ------------------------------------------------------------
    def locate(self) -> None:
        cp = git("rev-parse", "--show-toplevel")
        if cp.returncode != 0:
            raise Stop("this directory is not inside a git repository", f"git rev-parse: {err(cp)}")
        self.top = Path(cp.stdout.strip())
        plan_dir = Path(self.args.plan_dir)
        try:
            self.rel = plan_dir.resolve().relative_to(self.top.resolve()).as_posix()
        except ValueError:
            raise Stop(f"the plan folder {plan_dir} is outside this repository ({self.top})")
        self.trees = preflight.worktrees(self.top)
        try:
            plan_text = (self.top / self.rel / "PLAN.md").read_text(encoding="utf-8")
        except OSError as exc:
            raise UsageError(f"cannot read the plan: {exc}")
        self.index = preflight.stage_columns(plan_text)
        if self.stage not in self.index:
            raise UsageError(f"{self.stage} is not in PLAN.md's stage index ({', '.join(self.index)})")
        repo = preflight.other_repo(self.index[self.stage])
        if repo:
            raise Stop(
                f"{self.stage} lives in repository {repo}: its finish runs in two clones",
                "fix: finish by hand: read .plan/protocol-by-hand.md (a plan without it has the steps in "
                "PLAN.md step 7), with the changes PLAN.md's *A stage in another repository* names "
                "(multi_repo.py record-pr)",
            )

    def fetch(self, cwd: Path) -> None:
        cp = git("fetch", "origin", cwd=cwd)
        if cp.returncode != 0:
            raise Stop("`git fetch origin` failed", f"git fetch: {err(cp)}")

    def commit(self, cwd: Path, paths: list[str], message: str) -> str | None:
        cp = git("add", "-A", "--", *paths, cwd=cwd)
        if cp.returncode != 0:
            raise Stop("cannot stage the ledger edits", f"git add: {err(cp)}")
        if git("diff", "--cached", "--quiet", cwd=cwd).returncode == 0:
            return None
        cp = git("commit", "-m", message, cwd=cwd)
        if cp.returncode != 0:
            raise Stop("the commit failed; the edits are in the working tree, staged",
                       f"git commit: {err(cp)}",
                       "fix: settle what git names (an identity, a hook), commit, then run this again")
        sha = git("rev-parse", "HEAD", cwd=cwd).stdout.strip()
        self.done.append(f"committed {short(sha)}")
        return sha

    def repo_slug(self) -> str | None:
        if self.args.__dict__.get("repo"):
            return self.args.repo
        url = git("remote", "get-url", "origin", cwd=self.top).stdout.strip()
        m = REPO_RE.search(url)
        return m.group(1) if m else None

    # pre-merge ---------------------------------------------------------
    def pre_merge(self) -> None:
        a = self.args
        if a.verified not in ("yes", "no"):
            raise UsageError("--verified takes yes or no")
        result = a.result.strip()
        if not result or "\n" in result or "|" in result:
            raise UsageError("--result is the row's one-line result: not empty, one line, no `|`")
        self.locate()
        head = git("rev-parse", "--abbrev-ref", "HEAD", cwd=self.top).stdout.strip()
        if preflight.stage_of(head, self.slug) != self.stage:
            raise Stop(
                f"this tree ({self.top}) is on {head or 'a detached HEAD'}, not {self.stage}'s stage branch",
                f"fix: run pre-merge from {self.stage}'s own worktree (plan-{self.slug}-s<N>)",
            )
        self.stage_branch = head
        dirty = [l for l in git("status", "--porcelain", cwd=self.top).stdout.splitlines()
                 if l.strip() and not l[3:].strip('"').startswith(self.rel + "/")]
        if dirty:
            raise Stop(
                "the stage worktree has uncommitted changes outside the plan folder",
                *preflight.capped(dirty),
                "fix: commit the stage's own work as its own logical unit first; "
                "this commit carries only the finish bookkeeping",
            )
        plan = self.top / self.rel
        ledger = LedgerFile(plan / "LEDGER.md", self.stage)
        status = ledger.status()
        if status in ("done", "skipped"):
            raise Stop(f"{self.stage}'s row on this branch reads `{status}`",
                       "fix: `done` is recorded after the merge, from the plan branch (after-merge); "
                       "a redo runs on its own -redo-<K> branch")
        if a.verified == "yes" and not ledger.has_evidence():
            raise Stop(f"{self.stage}'s notes block holds no Acceptance evidence",
                       f"fix: paste the Acceptance output into its `### {self.stage}` notes block, "
                       "then run pre-merge again")
        self.fetch(self.top)

        self.actuals(ledger)
        self.artifacts(ledger, plan)
        cells = {"verified": a.verified, "date": today(), "result": result}
        if status == "todo" or not status:
            cells["status"] = "doing"
        ledger.set_cells(**cells)
        ledger.save()
        self.done.append(f"{self.stage} row: {a.verified}, {today()}, status `{ledger.status()}`")

        self.commit(self.top, [self.rel], f"chore(plan): record {self.stage} finish evidence")
        cp = git("push", "-u", "origin", self.stage_branch, cwd=self.top)
        if cp.returncode != 0:
            raise Stop(f"the push of {self.stage_branch} failed", f"git push: {err(cp)}",
                       "fix: settle what git names; never force-push a stage branch. Then run pre-merge again")
        self.done.append(f"pushed {self.stage_branch}")
        self.open_pr()
        self.resync()

    def actuals(self, ledger: LedgerFile) -> None:
        tool = self.tool("skills", "staged-rollout", "scripts", "effortlog.py")
        reason = None
        if tool is None:
            reason = "effortlog.py is not on this machine (no plugin in this session)"
        else:
            cp = py(tool, "usage")
            try:
                usage = json.loads(cp.stdout) if cp.returncode == 0 else None
            except json.JSONDecodeError:
                usage = None
            if usage and usage.get("line"):
                line = usage["line"]
                start = ACTUALS_RE.search(line).group(1)
                how = ledger.put(line, ACTUALS_RE, lambda m: m.group(1) == start)
                self.done.append(f"Actuals line {how}")
                return
            reason = f"effortlog.py usage could not measure this session ({err(cp)})"
        line = f"Actuals waived: {reason}"
        how = ledger.put(line, WAIVER_RE, lambda m: m.string.strip() == line)
        self.report.append(f"actuals waived: {reason} — the line `Actuals waived: …` was {how}; "
                           "replace it with an `Actuals:` line if usage can be measured another way")

    def artifacts(self, ledger: LedgerFile, plan: Path) -> None:
        tool = self.tool("skills", "staged-rollout", "scripts", "artifacts_check.py")
        stage_file = self.index[self.stage].get("file", "").strip("` ")
        if tool is None:
            self.report.append("artifacts check not run: artifacts_check.py is not on this machine "
                               "(no plugin in this session); no line was written")
            return
        if not stage_file or not (plan / stage_file).is_file():
            self.report.append(f"artifacts check not run: the stage file `{stage_file or '—'}` "
                               f"is not in {self.rel}/; no line was written")
            return
        cp = py(tool, "--stage-file", f"{self.rel}/{stage_file}", "--base", f"origin/{self.branch}",
                cwd=self.top)
        line = cp.stdout.strip().splitlines()[-1] if cp.returncode == 0 and cp.stdout.strip() else ""
        if not ARTIFACTS_RE.search(line):
            self.report.append(f"artifacts check not run: artifacts_check.py failed ({err(cp)}); no line was written")
            return
        how = ledger.put(line, ARTIFACTS_RE)
        self.done.append(f"{line.strip()} ({how})")

    def open_pr(self) -> None:
        a = self.args
        try:
            Path(a.body_file).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise Stop(f"the PR body file {a.body_file} cannot be read as UTF-8 ({exc})",
                       "the branch is pushed; fix the file and run pre-merge again")
        if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
            self.report.append(
                f"PR not opened: a cloud session has no `gh` — open it into {self.branch} with the GitHub "
                f"MCP server (RUNNER.md §8), head {self.stage_branch}, title and body as given")
            return
        adapter = self.tool("tickets", "scripts", "github_adapter.py")
        if adapter is None:
            self.report.append(
                f"PR not opened: the GitHub adapter is not on this machine — open it into {self.branch} "
                f"from {self.stage_branch} as PLAN.md finish step 4 says")
            return
        repo = self.repo_slug()
        if repo is None and not a.dry_run_pr:
            raise Stop("cannot tell the GitHub repository from origin's URL",
                       "the branch is pushed; fix: run pre-merge again with --repo <owner/name>")
        if not a.dry_run_pr:
            cp = run(["gh", "pr", "list", "--repo", repo, "--head", self.stage_branch, "--base",
                      self.branch, "--state", "open", "--json", "number,url"], cwd=self.top)
            if cp.returncode == 0:
                try:
                    found = json.loads(cp.stdout or "[]")
                except json.JSONDecodeError:
                    found = []
                if found:
                    self.pr_url = found[0].get("url")
                    self.done.append(f"PR #{found[0].get('number')} already open, reused")
                    return
        base = ["pr-create", "--repo", repo or "<owner/name>", "--base", self.branch,
                "--head", self.stage_branch, "--title", a.title, "--body-file", a.body_file]
        cp = py(adapter, *base, cwd=self.top)
        if cp.returncode != 0:
            raise Stop("the PR dry run failed; nothing was posted", f"github_adapter.py: {err(cp)}",
                       "the branch is pushed; fix what it names and run pre-merge again")
        if a.dry_run_pr:
            self.report.append("PR not opened: --dry-run-pr; the adapter's dry run passed and posted nothing")
            return
        cp = py(adapter, *base, "--confirm", cwd=self.top)
        try:
            out = json.loads(cp.stdout or "{}")
        except json.JSONDecodeError:
            out = {}
        if cp.returncode == 3:
            raise Stop("opening the PR was denied", f"github_adapter.py: {err(cp)}",
                       "the branch is pushed; nothing else is retried")
        if cp.returncode != 0 or not out.get("url"):
            raise Stop("opening the PR failed, and its outcome is unknown", f"github_adapter.py: {err(cp)}",
                       f"fix: run `gh pr list --repo {repo} --head {self.stage_branch} --state open` "
                       "before opening it again")
        self.pr_url = out["url"]
        if out.get("status") == "VERIFIED":
            self.done.append(f"PR #{out.get('number')} opened (VERIFIED)")
        else:
            self.report.append(f"PR #{out.get('number')} opened, but {out.get('message') or 'its read-back differs'}")

    def resync(self) -> None:
        self.fetch(self.top)
        target = f"origin/{self.branch}"
        if git("merge-base", "--is-ancestor", target, "HEAD", cwd=self.top).returncode == 0:
            self.done.append(f"{target} has not moved past this branch")
            return
        behind = git("rev-list", "--count", f"HEAD..{target}", cwd=self.top).stdout.strip() or "?"
        self.report.append(
            f"re-sync: {target} has {behind} commit(s) this branch lacks — a sibling merged. "
            f"Merge it in (`git merge {target}`), resolve any conflict, re-run the Acceptance checks and "
            "replace the evidence, then run pre-merge again; offer the merge only after that")

    # after-merge -------------------------------------------------------
    def after_merge(self) -> None:
        self.locate()
        holder = next((w for w in self.trees if w.branch == self.branch), None)
        if holder is None:
            raise Stop(f"no tree has {self.branch} checked out, so there is no clone to record `done` in",
                       f"fix: check {self.branch} out in the clone, then run after-merge again")
        clone = holder.path
        dirty = [l for l in git("status", "--porcelain", cwd=clone).stdout.splitlines() if l.strip()]
        if dirty:
            raise Stop(
                f"the clone ({clone}) has uncommitted changes",
                *preflight.capped(dirty),
                "fix: if they are not this session's, a sibling may be mid-edit here — wait and retry; "
                "never commit on top of them",
            )
        self.fetch(clone)
        cp = git("merge", "--ff-only", f"origin/{self.branch}", cwd=clone)
        if cp.returncode != 0:
            raise Stop(f"{self.branch} will not fast-forward to origin/{self.branch}", f"git: {err(cp)}",
                       "fix: settle the divergence by hand; this script never resets or force-pushes")
        ahead = git("rev-list", "--count", f"origin/{self.branch}..{self.branch}", cwd=clone).stdout.strip()
        if ahead not in ("", "0"):
            raise Stop(f"{self.branch} has {ahead} unpushed commit(s) that origin/{self.branch} lacks",
                       f"see them: git log origin/{self.branch}..{self.branch}",
                       "fix: push them or discard them — the user's call")
        self.done.append("clone fast-forwarded")
        plan = clone / self.rel
        ledger = LedgerFile(plan / "LEDGER.md", self.stage)
        status = ledger.status()
        if status == "done":
            self.done.append(f"{self.stage} already reads `done` on {self.branch}; nothing written")
            self.teardown_lines(clone)
            return
        if status != "doing":
            raise Stop(
                f"{self.stage}'s row on {self.branch} reads `{status or 'nothing'}`, not `doing`",
                "the squash merge carries pre-merge's `doing` row to the plan branch, so a `todo` row means "
                "the stage PR has not merged (or its finish evidence never landed)",
                "fix: leave the row as it is and end; the next preflight records `done` once the PR merges",
            )
        self.check_estimates(plan, ledger)
        paths = [f"{self.rel}/LEDGER.md"]
        self.parked(plan, ledger, paths)
        cells = {"status": "done"}
        if ledger.cell("date") in ledger_slice.NO_VALUE:
            cells["date"] = today()
        ledger.set_cells(**cells)
        ledger.save()
        self.done.append(f"{self.stage} row flipped to `done`")
        self.commit(clone, paths, f"chore(plan): record {self.stage} done")
        self.push_plan(clone)
        self.teardown_lines(clone)

    def check_estimates(self, plan: Path, ledger: LedgerFile) -> None:
        tool = self.tool("skills", "staged-rollout", "scripts", "estimates.py")
        if tool is not None:
            cp = py(tool, "check", "--plan-dir", str(plan), "--stage", self.stage)
            ok, why = cp.returncode == 0, err(cp)
            passed = "estimates check passed"
        else:
            ok, why = ledger.has_actuals(), "no `Actuals:` or `Actuals waived:` line in its notes block"
            passed = "Actuals line found (estimates.py is not on this machine; checked here)"
        if not ok:
            raise Stop(
                f"the estimates check failed, so {self.stage} is not recorded `done`",
                f"estimates.py check: {why}",
                "fix: add the `Actuals:` line (effortlog.py usage) when this session worked the stage, else "
                "`Actuals waived: <reason>`; commit it on the plan branch, then run after-merge again",
            )
        self.done.append(passed)

    def parked(self, plan: Path, ledger: LedgerFile, paths: list[str]) -> None:
        listed = ledger.parked_lines()
        given = self.args.parked_file
        if self.stage == "SF":
            if given:
                self.report.append("parked file ignored: SF writes its entries on its own branch, before its analysis")
            return
        if not (plan / "PARKED.md").is_file():
            if listed or given:
                self.report.append(f"no {self.rel}/PARKED.md (a plan scaffolded before it): the parked list "
                                   "stays in the notes block; nothing was appended")
            return
        if listed and not given:
            raise Stop(
                f"{self.stage}'s notes block lists {len(listed)} parked line(s), but no --parked-file was given",
                *preflight.capped(listed),
                "fix: write one self-contained entry per line, in the shape PARKED.md's comment gives, to a "
                "file outside the repository; run after-merge again with --parked-file <that file>",
            )
        if not given:
            return
        tool = HERE / "parked.py"
        if not tool.is_file():
            raise Stop("parked.py is not beside this script, so the entries cannot be appended",
                       f"fix: run the plugin's copy: parked.py append --plan-dir {self.rel} --file {given}")
        cp = py(tool, "append", "--plan-dir", str(plan), "--file", given)
        if cp.returncode != 0:
            raise Stop("parked.py refused the entries; nothing was written and the row still reads `doing`",
                       f"parked.py: {err(cp)}",
                       "fix: correct the entries file, then run after-merge again")
        paths.append(f"{self.rel}/PARKED.md")
        self.done.append(cp.stdout.strip() or "parked entries appended")

    def push_plan(self, clone: Path) -> None:
        for attempt in range(PUSH_TRIES):
            cp = git("push", "origin", self.branch, cwd=clone)
            if cp.returncode == 0:
                self.done.append(f"pushed {self.branch}" + (f" after {attempt} replay(s)" if attempt else ""))
                return
            text = (cp.stderr or "") + (cp.stdout or "")
            if not re.search(r"non-fast-forward|fetch first|rejected", text):
                raise Stop(f"the push of {self.branch} failed; the `done` commit is local", f"git push: {err(cp)}",
                           "fix: settle what git names, then push; never force-push the plan branch")
            rb = git("pull", "--rebase", "origin", self.branch, cwd=clone)
            if rb.returncode != 0:
                conflicted = git("diff", "--name-only", "--diff-filter=U", cwd=clone).stdout.split()
                raise Stop(
                    "a sibling pushed first, and replaying the `done` commit on top conflicts",
                    f"conflicted: {', '.join(conflicted) or err(rb)}",
                    "fix: both sides are wanted — keep both rows, both PARKED.md entries — then "
                    f"`git rebase --continue` and `git push origin {self.branch}`; never force-push",
                )
        raise Stop(f"the push of {self.branch} was rejected {PUSH_TRIES} times in a row",
                   "fix: push again by hand; the `done` commit is local")

    def teardown_lines(self, clone: Path) -> None:
        stash = git("stash", "list", cwd=clone).stdout
        for w in self.trees:
            if w.path.resolve() == clone.resolve() or preflight.stage_of(w.branch or "", self.slug) != self.stage:
                continue
            dirty = [l for l in git("status", "--porcelain", cwd=w.path).stdout.splitlines() if l.strip()]
            up = git("rev-parse", "--abbrev-ref", f"{w.branch}@{{upstream}}", cwd=clone)
            ahead = (git("rev-list", "--count", f"{w.branch}@{{upstream}}..{w.branch}", cwd=clone).stdout.strip()
                     if up.returncode == 0 else "")
            stashed = re.search(rf"(?:WIP )?[Oo]n {re.escape(w.branch)}:", stash) is not None
            why = []
            if dirty:
                why.append(f"{len(dirty)} uncommitted file(s)")
            if ahead not in ("", "0"):
                why.append(f"{ahead} unpushed commit(s)")
            if stashed:
                why.append("a stash made on its branch")
            if why:
                self.teardown.append(f"leave {w.path} ({w.branch}): {', '.join(why)} — report its path and contents")
            else:
                note = "" if up.returncode == 0 else " (its upstream is gone: check nothing is unpushed first)"
                self.teardown.append(
                    f"remove from the clone{note}: `git worktree remove {w.path}`, then `git branch -D {w.branch}`")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a stage's finish bookkeeping in two calls.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("pre-merge", "after-merge"):
        p = sub.add_parser(name)
        p.add_argument("--slug", required=True, help="the plan's slug: the plan branch is plan-<slug>")
        p.add_argument("--stage", required=True, help="this session's stage: S3, 3, S12b or SF")
        p.add_argument("--plan-dir", default=".plan", help="the plan folder (default .plan)")
        p.add_argument("--plugin-root", help="the plugin's root, for effortlog.py, artifacts_check.py, "
                                             "estimates.py and the GitHub adapter")
        if name == "pre-merge":
            p.add_argument("--verified", required=True, help="the row's verified mark: yes or no")
            p.add_argument("--result", required=True, help="the row's one-line result")
            p.add_argument("--title", required=True, help="the stage PR's title")
            p.add_argument("--body-file", required=True, help="the stage PR's body, a UTF-8 file")
            p.add_argument("--repo", help="owner/name, when origin's URL does not say it")
            p.add_argument("--dry-run-pr", action="store_true",
                           help="run the adapter's dry run only; open no PR")
        else:
            p.add_argument("--parked-file", help="the stage's parked-work entries, a file outside the repository")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        stage = ledger_slice.norm_stage(args.stage)
    except ledger_slice.SliceError as exc:
        print(f"finish: {exc}", file=sys.stderr)
        return 2
    fin = Finish(args, stage)
    try:
        fin.pre_merge() if args.cmd == "pre-merge" else fin.after_merge()
    except UsageError as exc:
        print(f"finish: {exc}", file=sys.stderr)
        return 2
    except Stop as stop:
        print(f"STOP: {stop.reason}")
        for line in stop.lines:
            print(f"  - {line}")
        print("Done before the stop: " + (", ".join(fin.done) if fin.done else "nothing"))
        if fin.pr_url:
            print(f"PR: {fin.pr_url}")
        return 1
    if fin.report:
        print(f"REPORT: {len(fin.report)} item(s) for the finish report, then continue")
        for line in fin.report:
            print(f"  - {line}")
    else:
        print("OK")
    print("Done: " + (", ".join(fin.done) if fin.done else "nothing"))
    if fin.pr_url:
        print(f"PR: {fin.pr_url}")
    for line in fin.teardown:
        print(f"Teardown: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

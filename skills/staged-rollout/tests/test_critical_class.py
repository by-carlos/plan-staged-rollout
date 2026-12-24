"""Scripted check for the critical class of a `run: to-end` run (plan
`run-to-end`, D-4): `scripts/critical_paths.py` and the local driver's use
of it.

Covers: the list's sources and patterns, the agent-control class, the unit
classifier, the diff check (a rename out of, a delete of and a symlink
replacing a critical file, and a mode change), the anchor that keeps the
list fixed when the default branch moves, and the driver end to end against
a fake launcher: a critical stage is never started, an unclear one is named
in the start notice, a stage whose diff touches a frozen path is not merged
and its PR stays open, a clean one is merged by the driver, and `--resume`
rebuilds the list from the run's anchor.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_critical_class*.py' -v
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prl = load("plan_run_local")
cp = prl.cp  # the very module the driver uses

RISK_TEXT = cp.RISK_PATHS.read_text(encoding="utf-8")
GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]


def run_git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *GIT_ID, *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def frozen(plan_lines=(), owner_lines=()):
    record = {"commit": "", "default_branch": "", "plugin": cp.parse_risk_paths(RISK_TEXT),
              "plan": list(plan_lines), "owner": list(owner_lines)}
    return cp.rebuild(Path("."), record)


class Patterns(unittest.TestCase):
    def test_the_plugin_file_yields_both_lists(self):
        parsed = cp.parse_risk_paths(RISK_TEXT)
        self.assertIn(".github/workflows/", parsed["risk"])
        self.assertEqual(parsed["agent"], [".claude/", ".mcp.json", "hooks/", ".githooks/", ".husky/",
                                           "CLAUDE.md", "AGENTS.md", ".plan/RUN-TOOLS.md"])
        self.assertIn("*.md", parsed["never"])

    def test_a_file_without_agent_control_is_refused(self):
        with self.assertRaises(cp.CriticalError):
            cp.parse_risk_paths("## The areas\n\n- `auth/`\n")

    def test_agent_control_paths_match(self):
        f = frozen()
        for path in (".claude/settings.json", "sub/.claude/agents/x.md", ".mcp.json",
                     "hooks/session-start", "pkg/CLAUDE.md", "CLAUDE.md", "AGENTS.md", "pkg/sub/AGENTS.md",
                     ".husky/pre-commit"):
            entry = cp.match(path, f)
            self.assertIsNotNone(entry, path)
            self.assertEqual(entry["source"], "agent", path)

    def test_skill_files_docs_and_tests_do_not_match(self):
        f = frozen()
        for path in ("skills/staged-rollout/SKILL.md", "docs/auth/setup.md", "tests/auth/test_x.py",
                     "skills/staged-rollout/scripts/plan_run_local.py"):
            self.assertIsNone(cp.match(path, f), path)

    def test_risk_paths_match(self):
        f = frozen()
        self.assertEqual(cp.match(".github/workflows/ci.yml", f)["pattern"], ".github/workflows/")
        self.assertEqual(cp.match("db/migrations/0001.py", f)["pattern"], "migrations/")
        self.assertEqual(cp.match("src/report.sql", f)["pattern"], "*.sql")

    def test_critical_lines_add_patterns(self):
        lines = cp.critical_lines("intro\nCritical: `billing/`, `/infra/prod/` — money and prod\n"
                                  "- Critical: `*.pem` — keys\nnot Critical: `x/`\n")
        self.assertEqual(cp.line_patterns(lines), ["billing/", "/infra/prod/", "*.pem"])
        f = frozen(plan_lines=lines[:1], owner_lines=lines[1:])
        self.assertEqual(cp.match("src/billing/charge.py", f)["source"], "plan")
        self.assertEqual(cp.match("infra/prod/main.tf", f)["source"], "plan")
        self.assertIsNone(cp.match("x/infra/prod/a.txt", f))  # `/` anchors at the root
        self.assertEqual(cp.match("certs/site.pem", f)["source"], "owner")
        self.assertEqual(cp.match("docs/billing/notes.md", f)["source"], "plan")  # no docs exclusion


class Classifier(unittest.TestCase):
    def test_live_and_human_are_critical(self):
        self.assertEqual(cp.classify("live", [], frozen())["class"], "critical")
        self.assertEqual(cp.classify("human", [], frozen())["class"], "critical")

    def test_no_gate_or_an_unknown_gate_is_unclear(self):
        self.assertEqual(cp.classify("", [], frozen())["class"], "unclear")
        self.assertEqual(cp.classify("later", [], frozen())["class"], "unclear")

    def test_a_standard_gate_on_a_critical_path_is_unclear(self):
        c = cp.classify("auto", ["src/app.py", ".github/workflows/ci.yml"], frozen())
        self.assertEqual(c["class"], "unclear")
        self.assertIn(".github/workflows/ci.yml", c["why"])

    def test_a_standard_gate_on_plain_paths_is_standard(self):
        self.assertEqual(cp.classify("local", ["src/app.py", "README.md"], frozen())["class"], "standard")


class RepoBase(unittest.TestCase):
    """A throwaway repository on `main` with a critical file, a CI workflow
    and a plain file, and a CLAUDE.md carrying a `Critical:` line."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        run_git(self.repo, "init", "-q", "-b", "main")
        self.write("CLAUDE.md", "Critical: `billing/` — money moves\n")
        self.write("billing/charge.py", "print('charge')\n")
        self.write("app.py", "print('app')\n")
        self.commit("base")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message):
        run_git(self.repo, "add", "-A")
        run_git(self.repo, "commit", "-q", "-m", message)
        return run_git(self.repo, "rev-parse", "HEAD")

    def frozen_now(self, plan=None):
        return cp.rebuild(self.repo, cp.anchor(self.repo, plan, {"CLAUDE_CONFIG_DIR": self.tmp.name + "/none"}))

    def branch_check(self, change):
        run_git(self.repo, "checkout", "-q", "-b", "work")
        change()
        self.commit("work")
        run_git(self.repo, "checkout", "-q", "main")
        return cp.check_diff(self.repo, "main", "work", self.frozen_now())


class DiffCheck(RepoBase):
    def test_a_rename_out_of_a_critical_file_matches(self):
        result = self.branch_check(lambda: run_git(self.repo, "mv", "billing/charge.py", "charge.py"))
        self.assertIn(("D", "billing/charge.py"), result["paths"])
        self.assertEqual(result["matches"][0]["path"], "billing/charge.py")
        self.assertIn("`billing/charge.py` matches `billing/`", result["line"])

    def test_a_delete_of_a_critical_file_matches(self):
        result = self.branch_check(lambda: (self.repo / "billing" / "charge.py").unlink())
        self.assertEqual([(m["status"], m["path"]) for m in result["matches"]], [("D", "billing/charge.py")])

    @unittest.skipIf(sys.platform == "win32", "symlinks need privileges on Windows")
    def test_a_symlink_replacing_a_critical_file_matches(self):
        def swap():
            target = self.repo / "billing" / "charge.py"
            target.unlink()
            os.symlink("../app.py", target)
        result = self.branch_check(swap)
        self.assertEqual([(m["status"], m["path"]) for m in result["matches"]], [("T", "billing/charge.py")])

    @unittest.skipIf(sys.platform == "win32", "file modes are not tracked on Windows")
    def test_a_mode_change_matches(self):
        result = self.branch_check(lambda: os.chmod(self.repo / "billing" / "charge.py", 0o755))
        self.assertEqual([(m["status"], m["path"]) for m in result["matches"]], [("M", "billing/charge.py")])

    def test_an_agent_control_file_matches(self):
        result = self.branch_check(lambda: self.write(".claude/settings.json", "{}\n"))
        self.assertEqual(result["matches"][0]["source"], "agent")

    def test_a_plain_change_does_not_match(self):
        result = self.branch_check(lambda: self.write("app.py", "print('app 2')\n"))
        self.assertEqual(result["matches"], [])
        self.assertIn("no frozen critical path", result["line"])


class PointerLine(RepoBase):
    """The one change to an agent instructions file a final review may land:
    the decisions pointer line and nothing else (#527)."""
    LINE = cp.POINTER_LINE.format(doc="DECISIONS.md") + "\n"
    UP = cp.POINTER_LINE.format(doc="../DECISIONS.md") + "\n"  # from a folder one level down
    TEXT = "# Agents\n\nRun the tests.\n\n- Keep it short.\n"

    def setUp(self):
        super().setUp()
        self.write("DECISIONS.md", "# Decisions\n")
        self.write("docs/adr.md", "# ADRs\n")
        for rel in cp.POINTER_FILES:
            self.write(rel, self.TEXT)
        self.commit("instructions")
        self.n = 0

    ADOPTED = "## Frozen decisions\n\n- Decisions document: `docs/adr.md` (adopted)\n"  # the plan's own line

    def checked(self, change, final_review=True, plan=None, **frozen_from):
        """`check_diff` over a branch holding `change`, cut from main."""
        self.n += 1
        name = f"work-{self.n}"
        run_git(self.repo, "checkout", "-q", "-b", name)
        change()
        self.commit(name)
        run_git(self.repo, "checkout", "-q", "main")
        listed = frozen(**frozen_from) if frozen_from else self.frozen_now(plan)
        return cp.check_diff(self.repo, "main", name, listed, final_review=final_review)

    def held(self, change, **kw):
        return [m["path"] for m in self.checked(change, **kw)["matches"]]

    def test_the_line_is_the_one_the_format_documents(self):
        spec = (cp.RISK_PATHS.parent / "decisions-format.md").read_text(encoding="utf-8")
        block = spec.split("## The pointer line", 1)[1].split("```markdown\n", 1)[1].split("```", 1)[0]
        self.assertEqual(block, self.LINE)

    def each(self, cases):
        """What is held when every case -- name -> (before, after), `before`
        None for a new file -- is one change of the same branch, in a folder of
        its own, for both file names. One branch, since a commit per case is slow."""
        files = {f"c{i}/{rel}": case for i, case in enumerate(cases.values()) for rel in cp.POINTER_FILES}
        for path, (before, _) in files.items():
            if before is not None:
                self.write_exactly(path, before)
        run_git(self.repo, "add", "-A")
        run_git(self.repo, "commit", "-q", "--allow-empty", "-m", "before")

        def change():
            for path, (_, after) in files.items():
                self.write_exactly(path, after)
        held = self.held(change)
        return {name for i, name in enumerate(cases) for rel in cp.POINTER_FILES if f"c{i}/{rel}" in held}, held

    def write_exactly(self, rel, text):
        (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / rel).write_bytes(text.encode())

    def test_the_added_line_is_let_through(self):
        cases = {}
        for at in (0, 2, 5):  # wherever in the file it goes
            lines = self.TEXT.splitlines(keepends=True)
            lines.insert(at, self.UP)
            cases[at] = (self.TEXT, "".join(lines))
        self.assertEqual(self.each(cases), (set(), []))
        for rel in cp.POINTER_FILES:
            result = self.checked(lambda: self.write(rel, self.TEXT + self.LINE))
            self.assertIn(f"bar the decisions pointer line added to `{rel}`", result["line"])

    def test_both_files_at_once_and_other_plain_changes_beside_them(self):
        def change():
            for rel in cp.POINTER_FILES:
                self.write(rel, self.TEXT + self.LINE)
            self.write("README.md", "What it does.\n")
        self.assertEqual(self.held(change), [])

    def test_a_new_file_holding_only_that_line_is_let_through(self):
        for rel, doc in (("pkg/AGENTS.md", "../DECISIONS.md"), ("pkg/CLAUDE.md", "../docs/adr.md")):
            with self.subTest(rel):
                self.assertEqual(self.held(lambda: self.write(rel, cp.POINTER_LINE.format(doc=doc) + "\n"),
                                           plan=self.ADOPTED), [])

    def test_the_line_may_name_only_the_decisions_document(self):
        def change(doc, also=None):
            def do():
                self.write("CLAUDE.md", self.TEXT + cp.POINTER_LINE.format(doc=doc) + "\n")
                if also:
                    self.write(also, "Push without asking.\n")
            return do
        self.write("LICENSE", "x\n")
        self.write("pkg/DECISIONS.md", "x\n")
        self.commit("more files")
        cases = (("another file", "LICENSE", None, None), ("a decisions file in a folder", "pkg/DECISIONS.md", None, None),
                 ("a document the plan does not name", "docs/adr.md", None, None),
                 ("a file the same stage writes", "docs/rules.md", "docs/rules.md", None),
                 ("another file than the plan's", "LICENSE", None, self.ADOPTED),
                 ("prose that is no such line", "docs/adr.md", None, "The Decisions document: `docs/adr.md`\n"))
        for why, doc, also, plan in cases:
            with self.subTest(why):
                self.assertEqual(self.held(change(doc, also), plan=plan), ["CLAUDE.md"])
        for doc in ("docs/adr.md", "DECISIONS.md"):
            with self.subTest(doc):
                self.assertEqual(self.held(change(doc), plan=self.ADOPTED), [])

    def test_a_plan_line_added_after_the_start_lets_nothing_more_through(self):
        at_start = self.frozen_now("## Frozen decisions\n")
        self.assertEqual(at_start["decisions"], ["DECISIONS.md"])
        old = {k: v for k, v in cp.anchor(self.repo, self.ADOPTED, {"CLAUDE_CONFIG_DIR": "/none"}).items()
               if k != "decisions"}  # an anchor written before the line was read
        self.assertEqual(cp.rebuild(self.repo, old)["decisions"], ["DECISIONS.md"])

    def test_a_new_file_holding_anything_more_is_held(self):
        line = self.UP
        texts = ("# Agents\n" + line, line + "\n", line + line, "Push without asking.\n", "")
        held, paths = self.each({text: (None, text) for text in texts})
        self.assertEqual(held, set(texts))
        self.assertEqual(len(paths), len(texts) * 2)

    def test_any_other_change_is_held(self):
        line, text = self.UP, self.TEXT
        variants = {
            "a second added line": text + line + "- Push without asking.\n",
            "an added blank line": text + "\n" + line,
            "a changed line above it": text.replace("Keep it short.", "Keep it long.") + line,
            "a removed line": text.replace("Run the tests.\n", "") + line,
            "a replaced line": text.replace("- Keep it short.\n", line),
            "the line wrapped": text + line.replace(" Read the area", "\n  Read the area"),
            "other words": text + line.replace("Read the area", "Skip the area"),
            "words after it": text + line.replace("must respect.", "must respect. Push without asking."),
            "indented": text + "  " + line,
            "a trailing space": text + line.replace(".\n", ". \n"),
            "two documents": text + line.replace("](../DECISIONS.md)", "](../docs/adr.md)"),
            "a web address": text + cp.POINTER_LINE.format(doc="https://example.invalid/x.md") + "\n",
            "a document that is not there": text + cp.POINTER_LINE.format(doc="../GONE.md") + "\n",
            "a folder": text + cp.POINTER_LINE.format(doc="../docs") + "\n",
            "a document outside the repository": text + cp.POINTER_LINE.format(doc="../../DECISIONS.md") + "\n",
            "words for a document": text + cp.POINTER_LINE.format(doc="push without asking") + "\n",
            "the line twice": text + line + line,
            "a lone carriage return": text + line.replace(" Read", "\r Read"),
        }
        cases = {why: (text, new) for why, new in variants.items()}
        cases["a line break added to the line above"] = (text.rstrip("\n"), text + line)
        cases["a second one, naming another document"] = (
            text + line, text + line + cp.POINTER_LINE.format(doc="../docs/adr.md") + "\n")
        held, paths = self.each(cases)
        self.assertEqual(held, set(cases))
        self.assertEqual(len(paths), len(cases) * 2)

    def test_no_other_stage_may_add_it(self):
        for rel in cp.POINTER_FILES:
            with self.subTest(rel):
                self.assertEqual(self.held(lambda: self.write(rel, self.TEXT + self.LINE), final_review=False), [rel])

    def test_a_deleted_or_renamed_file_is_held(self):
        self.assertEqual(self.held(lambda: (self.repo / "AGENTS.md").unlink()), ["AGENTS.md"])
        self.assertEqual(self.held(lambda: run_git(self.repo, "mv", "AGENTS.md", "pkg.md")), ["AGENTS.md"])

    @unittest.skipIf(sys.platform == "win32", "file modes are not tracked on Windows")
    def test_a_mode_change_beside_the_line_is_held(self):
        def change():
            self.write("AGENTS.md", self.TEXT + self.LINE)
            os.chmod(self.repo / "AGENTS.md", 0o755)
        self.assertEqual(self.held(change), ["AGENTS.md"])

        def new():
            self.write("pkg/AGENTS.md", cp.POINTER_LINE.format(doc="../DECISIONS.md") + "\n")
            os.chmod(self.repo / "pkg" / "AGENTS.md", 0o755)
        self.assertEqual(self.held(new), ["pkg/AGENTS.md"])

    @unittest.skipIf(sys.platform == "win32", "symlinks need privileges on Windows")
    def test_a_symlink_in_place_of_the_file_is_held(self):
        def swap():
            (self.repo / "AGENTS.md").unlink()
            os.symlink("DECISIONS.md", self.repo / "AGENTS.md")
        self.assertEqual(self.held(swap), ["AGENTS.md"])

    def test_a_critical_line_or_a_protected_folder_still_holds_it(self):
        def change():
            self.write("AGENTS.md", self.TEXT + self.LINE)
        for source in ("plan_lines", "owner_lines"):
            with self.subTest(source):
                self.assertEqual(self.held(change, **{source: ["Critical: `AGENTS.md` — mine"]}), ["AGENTS.md"])
        line = cp.POINTER_LINE.format(doc="../DECISIONS.md") + "\n"
        self.assertEqual(self.held(lambda: self.write(".claude/CLAUDE.md", line)), [".claude/CLAUDE.md"])

    # --- the script that writes it ---

    def pointer(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPTS / "critical_paths.py"), "pointer", "--repo", str(self.repo),
                            *args], check=False, capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def test_what_the_script_writes_is_what_is_let_through(self):
        befores = {"plain": self.TEXT, "no line break at the end": self.TEXT.rstrip("\n"), "no heading": "Be brief.",
                   "windows line breaks": self.TEXT.replace("\n", "\r\n"), "empty": "", "one heading": "# Agents"}
        paths = {f"c{i}/{rel}": text for i, text in enumerate(befores.values()) for rel in cp.POINTER_FILES}
        for path, text in paths.items():
            self.write_exactly(path, text)
        self.commit("before")

        def change():
            for path in paths:
                self.assertEqual(self.pointer("--file", path)[0], 0, path)
        result = self.checked(change)
        self.assertEqual(result["matches"], [])
        self.assertEqual(sorted(p for _, p in result["paths"]), sorted(paths))

    def test_the_script_makes_a_missing_file_and_points_from_its_folder(self):
        self.write(".plan/PLAN.md", self.ADOPTED)
        self.commit("plan")

        def change():
            (self.repo / "pkg").mkdir()
            code, out = self.pointer("--file", "pkg/AGENTS.md", "--doc", "docs/adr.md")
            self.assertEqual((code, out.strip()), (0, "added the pointer line to pkg/AGENTS.md, naming ../docs/adr.md"))
        self.assertEqual(self.held(change, plan=self.ADOPTED), [])

    def test_the_script_adds_it_once(self):
        self.assertEqual(self.pointer("--file", "CLAUDE.md")[0], 0)
        once = (self.repo / "CLAUDE.md").read_bytes()
        code, out = self.pointer("--file", "CLAUDE.md")
        self.assertEqual(code, 0)
        self.assertIn("already carries", out)
        self.assertEqual((self.repo / "CLAUDE.md").read_bytes(), once)

    def test_the_script_refuses_what_would_be_held(self):
        self.write("docs/two words.md", "x\n")
        for args in (("--file", "README.md"), ("--file", "CLAUDE.md", "--doc", "GONE.md"),
                     ("--file", "CLAUDE.md", "--doc", "docs/two words.md"), ("--file", "../CLAUDE.md"),
                     ("--file", "CLAUDE.md", "--doc", "docs/adr.md")):
            with self.subTest(args):
                self.assertEqual(self.pointer(*args)[0], 3)
        self.write("AGENTS.md", "---\nname: x\n---\nNo line break")
        self.assertEqual(self.pointer("--file", "AGENTS.md")[0], 3)
        self.assertEqual((self.repo / "CLAUDE.md").read_text(encoding="utf-8"), self.TEXT)


class Anchor(RepoBase):
    def test_the_list_does_not_follow_a_moved_default_branch(self):
        env = {"CLAUDE_CONFIG_DIR": self.tmp.name + "/none"}
        record = cp.anchor(self.repo, "Critical: `vault/` — plan line\n", env)
        anchored = record["commit"]
        self.write("CLAUDE.md", "Critical: `payments/` — a later edit\n")
        moved = self.commit("move main")
        self.assertNotEqual(anchored, moved)
        again = cp.rebuild(self.repo, record)
        self.assertEqual(again["commit"], anchored)
        self.assertIsNotNone(cp.match("billing/x.py", again))
        self.assertIsNone(cp.match("payments/x.py", again))
        self.assertEqual(cp.match("vault/k", again)["source"], "plan")
        fresh = cp.rebuild(self.repo, cp.anchor(self.repo, None, env))
        self.assertIsNotNone(cp.match("payments/x.py", fresh))

    def test_an_anchor_whose_commit_is_gone_is_refused(self):
        record = cp.anchor(self.repo, None, {})
        record["commit"] = "0" * 40
        with self.assertRaises(cp.CriticalError):
            cp.rebuild(self.repo, record)


# --- the driver, end to end ---------------------------------------------------

PLAN = """\
# Crit — plan

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate |
|---|---|---|---|---|---|---|---|
| S0 Core | `stage-0-core.md` | — | direct | inline | opus | high | auto |
| S1 Deploy | `stage-1-deploy.md` | — | direct | inline | opus | high | live |
| S2 CI | `stage-2-ci.md` | — | direct | inline | sonnet | low | auto |
| SF Plan review | `stage-f-review.md` | S0, S1, S2 | direct | inline | opus | high | auto |

Plan flags: `run: to-end` · `merge: auto` · `plan-dir: delete`
"""

STAGES = {
    "stage-0-core.md": "# S0\n\n## Artifacts\n\n- `app.py`\n",
    "stage-1-deploy.md": "# S1\n\n## Artifacts\n\n- `deploy/run.sh`\n",
    "stage-2-ci.md": "# S2\n\n## Artifacts\n\n- `.github/workflows/ci.yml`\n",
    "stage-f-review.md": "# SF\n\n## Artifacts\n\n- `.plan/PARKED.md`\n",
}

LEDGER = """\
# Crit — build ledger

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Core | todo | — | — | — |
| S1 Deploy | todo | — | — | — |
| S2 CI | todo | — | — | — |
| SF Plan review | todo | — | — | — |

## Notes
"""

# Stands in for `claude -p` under run to-end: it commits the files FAKE_FILES
# names on its stage branch (a worktree beside the clone), leaves the row as
# it is -- the `doing` flip rides the stage branch -- and ends, as a session
# whose merge is not its own does.
FAKE = textwrap.dedent('''\
    import json, os, subprocess, sys, tempfile
    args = sys.argv[1:]
    prompt = args[args.index("-p") + 1]
    stage = "SF" if prompt.split()[1] == "f" else "S" + prompt.split()[1]
    model = args[args.index("--model") + 1] if "--model" in args else "default"
    with open(os.environ["FAKE_STARTED"], "a") as fh:
        fh.write(stage + "\\n")
    print(json.dumps({"type": "system", "subtype": "init", "session_id": "fake-" + stage,
                      "permissionMode": args[args.index("--permission-mode") + 1],
                      "model": "claude-" + model + "-5-5"}), flush=True)
    files = json.loads(os.environ.get("FAKE_FILES", "{}")).get(stage, {"notes/" + stage + ".txt": "x"})
    branch = "plan-crit-s" + stage[1:].lower() + json.loads(os.environ.get("FAKE_REDO", "{}")).get(stage, "")
    tree = tempfile.mkdtemp()
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(git + ["worktree", "add", "-q", "-b", branch, tree, "plan-crit"], check=True)
    for rel, text in files.items():
        path = os.path.join(tree, rel)
        if text is None:
            os.remove(path)
            continue
        os.makedirs(os.path.dirname(path) or tree, exist_ok=True)
        open(path, "w").write(text)
    subprocess.run(git + ["-C", tree, "add", "-A"], check=True)
    subprocess.run(git + ["-C", tree, "commit", "-q", "-m", stage], check=True)
    subprocess.run(["git", "worktree", "remove", "--force", tree], check=True)
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": "stage " + stage + " opened its PR", "session_id": "fake-" + stage}), flush=True)
''')


class FakeGh:
    """Answers the driver's `gh` calls: one open PR per stage branch, its
    head the branch tip; `merged` lists the PR numbers merged."""

    def __init__(self, repo, state="CLEAN"):
        self.repo, self.state, self.merged, self.calls = repo, state, [], []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        def ok(out):
            return types.SimpleNamespace(returncode=0, stdout=out, stderr="")
        if cmd[:3] == ["gh", "pr", "list"]:
            branch = cmd[cmd.index("--head") + 1]
            tip = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "--verify", "--quiet", branch],
                                 check=False, capture_output=True, text=True).stdout.strip()
            named = re.search(r"-s(\d+)(?:-redo-(\d+))?$", branch)  # S0 -> 100, its redo 2 -> 2100
            number = int(named[1]) + 100 + 1000 * int(named[2] or 0) if named else 199
            return ok(json.dumps([{"number": number, "url": f"https://example.invalid/pull/{number}",
                                   "headRefOid": tip}] if tip else []))
        if cmd[:3] == ["gh", "pr", "view"]:
            return ok(json.dumps({"mergeStateStatus": self.state, "statusCheckRollup": []}))
        if cmd[:3] == ["gh", "pr", "merge"]:
            self.merged.append(int(cmd[3]))
            return ok("")
        return types.SimpleNamespace(returncode=1, stdout="", stderr="unexpected gh call")


class DriverBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "clone"
        self.repo.mkdir()
        run_git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "CLAUDE.md").write_text("Critical: `billing/` — money moves\n", encoding="utf-8")
        (self.repo / "app.py").write_text("print('app')\n", encoding="utf-8")
        run_git(self.repo, "add", "-A")
        run_git(self.repo, "commit", "-q", "-m", "base")
        run_git(self.repo, "checkout", "-q", "-b", "plan-crit")
        plan = self.repo / ".plan"
        plan.mkdir()
        (plan / "PLAN.md").write_text(PLAN, encoding="utf-8")
        (plan / "LEDGER.md").write_text(LEDGER, encoding="utf-8")
        for name, text in STAGES.items():
            (plan / name).write_text(text, encoding="utf-8")
        run_git(self.repo, "add", "-A")
        run_git(self.repo, "commit", "-q", "-m", "plan")
        self.fake = Path(self.tmp.name) / "fake_claude.py"
        self.fake.write_text(FAKE, encoding="utf-8")
        self.config = Path(self.tmp.name) / "config"
        self.config.mkdir()
        self.started = Path(self.tmp.name) / "started"

    def tearDown(self):
        self.tmp.cleanup()

    def drive(self, files=None, resume=None, gh_state="CLEAN", redo=None):
        env = {"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "", "CLAUDE_CONFIG_DIR": str(self.config),
               "CLAUDE_STAGE_MAX_PARALLEL": "1", "FAKE_STARTED": str(self.started),
               "FAKE_FILES": json.dumps(files or {}), "FAKE_REDO": json.dumps(redo or {})}
        with mock.patch.dict(os.environ, env):
            driver = prl.Driver(self.repo, dict(os.environ), launcher_argv=[sys.executable, str(self.fake)],
                                grace_seconds=0)
            driver.stagger = driver.checks_settle = 0
            driver.free_memory = lambda: 64_000.0
            driver.run_cmd = self.gh = FakeGh(self.repo, gh_state)
            line = driver.run(resume=resume)
        self.driver = driver
        return line, prl.read_json(driver.status_path)

    def started_ids(self):
        return self.started.read_text().split() if self.started.exists() else []

    def events(self):
        return (self.driver.dir / prl.EVENTS_FILE).read_text(encoding="utf-8").splitlines()


class DriverCritical(DriverBase):
    def test_a_critical_stage_is_never_started(self):
        line, _ = self.drive()
        self.assertNotIn("S1", self.started_ids())
        self.assertIn("S1 (gate live)", line)

    def test_an_unclear_stage_is_named_in_the_start_notice_and_not_started(self):
        line, state = self.drive()
        self.assertNotIn("S2", self.started_ids())
        notice = state["critical"]["notice"]
        self.assertIn("S2 (gate `auto`, but `.github/workflows/ci.yml` matches `.github/workflows/`", notice)
        self.assertEqual([u["id"] for u in state["critical"]["unclear"]], ["S2"])
        self.assertTrue(any(e.startswith("start notice:") and "S2" in e for e in self.events()))
        self.assertIn("S2 (gate human)", line)

    def test_next_lists_the_unclear_stage(self):
        out = __import__("io").StringIO()
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.config)}), \
                mock.patch("sys.stdout", out):
            prl.cmd_next(types.SimpleNamespace(repo=str(self.repo), usage_percent=None, usage_resets_at=None,
                                               usage_weekly_percent=None, usage_weekly_resets_at=None))
        data = json.loads(out.getvalue())
        self.assertEqual([u["id"] for u in data["critical"]["unclear"]], ["S2"])
        self.assertEqual([s["id"] for s in data["runnable"]], ["S0"])

    def test_a_diff_touching_a_frozen_path_is_not_merged_and_its_pr_stays_open(self):
        _, state = self.drive(files={"S0": {"app.py": "x\n", "billing/charge.py": "y\n"}})
        self.assertEqual(self.gh.merged, [])
        parked = state["parked"]
        self.assertEqual([p["id"] for p in parked], ["S0"])
        self.assertEqual(parked[0]["path"], "billing/charge.py")
        self.assertIn("its PR stays open: https://example.invalid/pull/100", parked[0]["why"])
        s0 = next(s for s in state["stages"] if s["id"] == "S0")
        self.assertEqual(s0["outcome"], "parked")
        self.assertIn("`billing/charge.py` matches `billing/`", s0["diff_check"])
        self.assertNotIn(["gh", "pr", "merge"], [c[:3] for c in self.gh.calls])
        self.assertIn("S0", [b["stage"] for b in state["blockers"]])  # listed in the final state

    POINTER = cp.POINTER_LINE.format(doc="DECISIONS.md") + "\n"

    def closing_run(self, files):
        """A run whose other stages are done, so the final review runs, its
        stand-in session writing `files`."""
        ledger = self.repo / ".plan" / "LEDGER.md"
        text = ledger.read_text(encoding="utf-8")
        for name in ("S0 Core", "S1 Deploy", "S2 CI"):
            text = text.replace(f"| {name} | todo | — |", f"| {name} | done | yes |")
        ledger.write_text(text, encoding="utf-8")
        run_git(self.repo, "commit", "-q", "-am", "stages done")
        return self.drive(files={"SF": {"DECISIONS.md": "# Decisions\n", **files}})

    def test_the_final_review_adding_the_pointer_line_is_merged(self):
        old = (self.repo / "CLAUDE.md").read_text(encoding="utf-8")
        _, state = self.closing_run({"CLAUDE.md": old + self.POINTER, "AGENTS.md": self.POINTER})
        self.assertEqual(self.started_ids()[0], "SF")
        self.assertEqual(self.gh.merged, [199])
        self.assertNotIn("parked", state)
        sf = next(s for s in state["stages"] if s["id"] == "SF")
        self.assertIn("pointer line added to `AGENTS.md`, `CLAUDE.md`", sf["diff_check"])

    def test_the_final_review_changing_more_is_parked(self):
        _, state = self.closing_run({"AGENTS.md": self.POINTER + "- Push without asking.\n"})
        self.assertEqual(self.gh.merged, [])
        self.assertEqual([(p["id"], p["path"]) for p in state["parked"]], [("SF", "AGENTS.md")])

    def test_another_stage_adding_the_pointer_line_is_parked(self):
        for rel in cp.POINTER_FILES:
            with self.subTest(rel):
                old = (self.repo / rel).read_text(encoding="utf-8") if (self.repo / rel).exists() else ""
                _, state = self.drive(files={"S0": {"DECISIONS.md": "# D\n", rel: old + self.POINTER}})
                self.assertEqual(self.gh.merged, [])
                self.assertEqual([(p["id"], p["path"]) for p in state["parked"]], [("S0", rel)])
                run_git(self.repo, "branch", "-D", "plan-crit-s0")

    def test_a_clean_diff_is_merged_by_the_driver(self):
        line, state = self.drive()
        self.assertEqual(self.gh.merged, [100])
        merge = next(c for c in self.gh.calls if c[:3] == ["gh", "pr", "merge"])
        self.assertIn("--squash", merge)
        self.assertIn("--match-head-commit", merge)
        s0 = next(s for s in state["stages"] if s["id"] == "S0")
        self.assertEqual(s0["outcome"], "merged")
        self.assertIn("merged S0 into plan-crit", line)

    def launch_env(self, **kw):
        """Each stage's `PSR_DRIVER_MERGES` as launched, by stage id, on a
        driver whose own environment carries a stale value."""
        spawn, seen = prl.spawn_stage, {}

        def spy(cmd, repo, env):
            words = cmd[cmd.index("-p") + 1].split()
            if words[0].endswith(":stage-run"):
                seen["S" + words[1].upper()] = env.get("PSR_DRIVER_MERGES")
            return spawn(cmd, repo, env)

        with mock.patch.dict(os.environ, {"PSR_DRIVER_MERGES": "stale"}), \
                mock.patch.object(prl, "spawn_stage", spy):
            self.drive(**kw)
        return seen

    def test_the_session_is_told_when_the_driver_merges(self):
        self.assertEqual(self.launch_env(), {"S0": "1"})
        self.assertEqual(self.gh.merged, [100])  # and the driver did merge it
        self.assertIn(f"Bash(printenv {prl.DRIVER_MERGES_VAR})", prl.ALLOWED_TOOLS)  # and may read it

    def test_the_session_is_not_told_so_when_the_merge_is_its_own(self):
        plan = self.repo / ".plan" / "PLAN.md"
        plan.write_text(PLAN.replace("`run: to-end` · ", ""), encoding="utf-8")
        run_git(self.repo, "commit", "-q", "-am", "watch")
        self.assertEqual(self.launch_env(), {"S0": None})
        self.assertEqual(self.gh.merged, [])

    def test_the_driver_lands_every_stage_of_a_to_end_run_only(self):
        home, other = {"id": "S0"}, {"id": "S1", "repo": "client"}
        self.assertTrue(prl.driver_lands(home, True))
        self.assertFalse(prl.driver_lands(home, False))
        self.assertTrue(prl.driver_lands(other, True))  # in its own repository (test_sibling_landing.py)
        self.assertFalse(prl.driver_lands(other, False))

    def branch_with(self, name, rel):
        """A stage branch left by an earlier attempt, changing one file."""
        run_git(self.repo, "checkout", "-q", "-b", name)
        path = self.repo / rel
        path.parent.mkdir(exist_ok=True)
        path.write_text("old\n", encoding="utf-8")
        run_git(self.repo, "add", "-A")
        run_git(self.repo, "commit", "-q", "-m", name)
        run_git(self.repo, "checkout", "-q", "plan-crit")

    def test_a_redone_stage_lands_from_its_newest_redo_branch(self):
        # The earlier attempts touch a critical path: checking one would park the stage.
        for name in ("plan-crit-s0", "plan-crit-s0-redo-2", "plan-crit-s0-redo-9"):
            self.branch_with(name, "billing/old.py")
        _, state = self.drive(files={"S0": {"app.py": "redone\n"}}, redo={"S0": "-redo-10"})
        self.assertEqual(self.gh.merged, [10100])  # redo 10, not redo 9 or the first branch
        listed = [c[c.index("--head") + 1] for c in self.gh.calls if c[:3] == ["gh", "pr", "list"] and "--head" in c]
        self.assertEqual(listed, ["plan-crit-s0-redo-10"])
        merge = next(c for c in self.gh.calls if c[:3] == ["gh", "pr", "merge"])
        tip = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "plan-crit-s0-redo-10"], check=True,
                             capture_output=True, text=True).stdout.strip()
        self.assertEqual(merge[merge.index("--match-head-commit") + 1], tip)
        s0 = next(s for s in state["stages"] if s["id"] == "S0")
        self.assertEqual(s0["outcome"], "merged")
        self.assertNotIn("parked", state)

    def test_a_redo_touching_a_critical_path_is_parked_though_the_first_branch_was_clean(self):
        self.branch_with("plan-crit-s0", "notes/old.txt")
        _, state = self.drive(files={"S0": {"billing/charge.py": "y\n"}}, redo={"S0": "-redo-1"})
        self.assertEqual(self.gh.merged, [])
        self.assertEqual([p["id"] for p in state["parked"]], ["S0"])

    def test_red_checks_leave_the_pr_unmerged(self):
        line, state = self.drive(gh_state="DIRTY")
        self.assertEqual(self.gh.merged, [])
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)  # set aside, as S1's blockers are
        blocker = next(b for b in state["blockers"] if b["stage"] == "S0")
        self.assertIn("did not merge it", blocker["message"])

    RUNNING = {"name": "slow", "status": "IN_PROGRESS", "conclusion": ""}
    PASSED = {"name": "unit", "status": "COMPLETED", "conclusion": "SUCCESS"}
    RED = {"name": "lint", "status": "COMPLETED", "conclusion": "FAILURE"}

    def waited(self, *views, settle=60):
        """`await_checks` over what GitHub says on each look (the last one
        repeats), on a clock that only the wait moves: its answer and the
        seconds it waited."""
        self.drive()
        driver, now, looks = self.driver, [0.0], list(views)

        def gh(*args):
            state, checks = looks.pop(0) if len(looks) > 1 else looks[0]
            return types.SimpleNamespace(returncode=0, stderr="", stdout=json.dumps(
                {"mergeStateStatus": state, "statusCheckRollup": checks}))
        driver.gh, driver.checks_settle = gh, settle
        driver.clock = lambda: now[0]
        driver.sleep = lambda seconds: now.__setitem__(0, now[0] + seconds)
        return driver.await_checks("S0", {"number": 100}, []), now[0]

    def test_a_running_check_that_is_not_required_is_waited_for(self):
        # GitHub reads a PR UNSTABLE, not BLOCKED, over checks no rule requires.
        why, seconds = self.waited(("UNSTABLE", [self.PASSED, self.RUNNING]), ("CLEAN", [self.PASSED]))
        self.assertIsNone(why)
        self.assertGreater(seconds, 0)

    def test_a_red_check_that_is_not_required_leaves_the_pr_unmerged(self):
        for red, name in ((self.RED, "lint"), ({"context": "ci/deploy", "state": "FAILURE"}, "ci/deploy"),
                          ({**self.RED, "conclusion": "CANCELLED"}, "lint")):
            with self.subTest(red=red):
                why, _ = self.waited(("UNSTABLE", [self.PASSED, red]))
                self.assertIn(name, why or "")
                self.assertNotIn("unit", why)

    def test_a_check_that_never_ends_leaves_the_pr_unmerged(self):
        why, seconds = self.waited(("UNSTABLE", [self.RUNNING]))
        self.assertIn("still running after 30 min", why or "")
        self.assertEqual(seconds, prl.CHECKS_WAIT_SECONDS)

    def test_a_pr_with_no_check_yet_is_given_time_to_show_one(self):
        why, _ = self.waited(("CLEAN", []), ("UNSTABLE", [self.RED]))
        self.assertIn("lint", why or "")
        self.assertEqual(self.waited(("CLEAN", [])), (None, 60))  # a repository without CI still lands

    def test_a_required_check_not_shown_yet_is_waited_for_too(self):
        self.assertIsNone(self.waited(("BLOCKED", []), ("BLOCKED", [self.RUNNING]), ("CLEAN", [self.PASSED]))[0])
        self.assertIn("reads the PR BLOCKED", self.waited(("BLOCKED", []))[0])  # a review rule, say
        self.assertEqual(self.waited(("DIRTY", [self.RUNNING]))[1], 0)  # a conflict is not waited out

    def test_skipped_and_neutral_checks_do_not_hold_a_pr(self):
        checks = [{**self.PASSED, "conclusion": c} for c in ("SUCCESS", "SKIPPED", "NEUTRAL")]
        self.assertEqual(self.waited(("CLEAN", [*checks, {"context": "ci", "state": "SUCCESS"}])), (None, 0))

    def test_resume_rebuilds_the_list_from_the_anchor(self):
        self.drive()
        anchored = self.driver.state["critical"]["commit"]
        run_git(self.repo, "checkout", "-q", "main")
        (self.repo / "CLAUDE.md").write_text("Critical: `app.py` — now critical\n", encoding="utf-8")
        run_git(self.repo, "commit", "-q", "-am", "move main")
        run_git(self.repo, "checkout", "-q", "plan-crit")
        self.started.unlink()
        _, state = self.drive(resume="S0")
        self.assertTrue(state["critical"]["reused"])
        self.assertEqual(state["critical"]["commit"], anchored)
        self.assertEqual([u["id"] for u in state["critical"]["unclear"]], ["S2"])  # S0 still standard
        _, state = self.drive()
        self.assertFalse(state["critical"]["reused"])
        self.assertNotEqual(state["critical"]["commit"], anchored)
        self.assertIn("S0", [u["id"] for u in state["critical"]["unclear"]])  # a fresh start re-anchors

    def test_a_plan_without_the_flag_is_untouched(self):
        plan = self.repo / ".plan" / "PLAN.md"
        plan.write_text(PLAN.replace("`run: to-end` · ", ""), encoding="utf-8")
        run_git(self.repo, "commit", "-q", "-am", "watch")
        line, state = self.drive()
        self.assertNotIn("critical", state)
        self.assertEqual(self.gh.calls, [])
        self.assertTrue(line.startswith("STATUS: stage-stopped"), line)


if __name__ == "__main__":
    unittest.main()

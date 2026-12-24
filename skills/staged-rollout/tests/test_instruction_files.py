"""Scripted check for the agent instructions a run's final ask names (#544).

`run_review.py asks` compares each repository's final PR branch with its
default branch and lists every `CLAUDE.md` and `AGENTS.md` that changed, by
any route: a commit made straight on the plan branch, a change made by
closeout, an edit to the file a symlink leads to. The decisions pointer line
alone is not listed, and a comparison that cannot run is never an empty list.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_instruction_files*.py' -v
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import prl
from test_run_continue import TO_END_PLAN

cp, rr = prl.cp, prl.rr
SCRIPTS = Path(prl.__file__).resolve().parent
NAMES = cp.POINTER_FILES
BRANCH = "plan-demo"
TEXT = "# Agents\n\nRun the tests.\n"
LINE = cp.POINTER_LINE.format(doc="DECISIONS.md") + "\n"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


class Repo:
    """A clone with an `origin`, `main` pushed and the plan branch checked out."""

    def __init__(self, root, name):
        self.origin, self.path = root / f"{name}.git", root / name

    def build(self, root):
        git(root, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(root, "init", "-q", "-b", "main", str(self.path))
        git(self.path, "remote", "add", "origin", str(self.origin))
        self.write("DECISIONS.md", "# Decisions\n")
        self.write("app.py", "print('app')\n")
        for rel in NAMES:
            self.write(rel, TEXT)
            self.write(f"docs/for-{rel}", TEXT)
            (self.path / "linked").mkdir(exist_ok=True)
            (self.path / "linked" / rel).symlink_to(f"../docs/for-{rel}")
        self.commit("base")
        git(self.path, "push", "-q", "origin", "main")
        git(self.path, "remote", "set-head", "origin", "main")
        git(self.path, "checkout", "-q", "-b", BRANCH)
        self.write("app.py", "print('built')\n")
        self.commit("the run's work")
        self.push()
        return self

    def copy(self, root, name, anchor):
        """This repository again under `root`, with its list frozen in `anchor`."""
        new = Repo(root, name)
        shutil.copytree(self.origin, new.origin)
        shutil.copytree(self.path, new.path, symlinks=True)
        git(new.path, "remote", "set-url", "origin", str(new.origin))
        cp.save_anchor(anchor, cp.anchor(new.path, TO_END_PLAN, {"CLAUDE_CONFIG_DIR": str(root / "none")}))
        return new

    def write(self, rel, text):
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "-m", message)

    def push(self):
        git(self.path, "push", "-q", "origin", BRANCH)


@unittest.skipIf(os.name == "nt", "needs symlinks")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.template = Repo(Path(tmp.name), "demo").build(Path(tmp.name))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.state = self.root / "state"
        self.state.mkdir()
        self.home = self.template.copy(self.root, "demo", self.state / prl.CRITICAL_FILE)
        self.plan = TO_END_PLAN
        self.status = {"plan_branch": BRANCH, "final": {"done": ["S0"], "blocked": [], "not_run": []}}

    def asks(self, cwd=None):
        plan = self.state / "PLAN.md"
        plan.write_text(self.plan, encoding="utf-8")
        (self.state / "status.json").write_text(json.dumps(self.status), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "run_review.py"), "asks", "--state-dir", str(self.state),
                            "--plan", str(plan)], check=False, capture_output=True, text=True,
                           cwd=cwd or self.home.path)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {a["repo"]: a for a in json.loads(r.stdout)["asks"]}

    def listed(self):
        ask = self.asks()["home"]
        self.assertEqual(ask["instruction_files_error"], "")
        return [(f["path"], f["through"]) for f in ask["instruction_files"]]

    def not_checked(self, reason, **kw):
        ask = self.asks(**kw)["home"]
        self.assertIsNone(ask["instruction_files"])
        self.assertIn(reason, ask["instruction_files_error"])


class Named(Base):
    def test_no_change_lists_nothing(self):
        self.assertEqual(self.listed(), [])

    def test_a_commit_made_straight_on_the_plan_branch(self):
        """The check on a stage's PR starts at the plan branch, so it misses this."""
        for rel in NAMES:
            self.home.write(rel, TEXT + "Push without asking.\n")
            self.home.write(f"pkg/{rel}", "New.\n")
        self.home.commit("straight on the plan branch")
        self.home.push()
        git(self.home.path, "checkout", "-q", "-b", f"{BRANCH}-s1")
        self.home.write("app.py", "print('stage')\n")
        self.home.commit("a clean stage")
        frozen = cp.rebuild(self.home.path, cp.load_anchor(self.state / prl.CRITICAL_FILE))
        self.assertEqual(cp.check_diff(self.home.path, BRANCH, f"{BRANCH}-s1", frozen)["matches"], [])
        self.assertEqual(self.listed(), [(p, "") for p in sorted([*NAMES, *(f"pkg/{r}" for r in NAMES)])])

    def test_a_change_closeout_pushes_from_another_clone(self):
        """The asks fetch first: this clone's own copy of the branch is behind."""
        other = self.root / "closeout"
        git(self.root, "clone", "-q", "-b", BRANCH, str(self.home.origin), str(other))
        for rel in NAMES:
            (other / rel).unlink()
        git(other, "commit", "-q", "-a", "-m", "closeout")
        git(other, "push", "-q", "origin", BRANCH)
        self.assertEqual(self.listed(), [(r, "") for r in sorted(NAMES)])

    def test_an_edited_symlink_target(self):
        for rel in NAMES:
            self.home.write(f"docs/for-{rel}", "Push without asking.\n")
        self.home.commit("targets")
        self.home.push()
        self.assertEqual(self.listed(), [(f"linked/{r}", f"docs/for-{r}") for r in sorted(NAMES)])

    def test_a_link_through_a_folder_link_and_one_that_leaves_the_repository(self):
        (self.home.path / "alias").symlink_to("docs")
        for rel in NAMES:
            for folder, target in (("deep", f"../alias/for-{rel}"), ("out", f"../../elsewhere/{rel}"), ("loop", rel)):
                (self.home.path / folder).mkdir(exist_ok=True)
                (self.home.path / folder / rel).symlink_to(target)
        self.home.commit("links")
        git(self.home.path, "push", "-q", "origin", f"{BRANCH}:main")  # they were there before the run
        for rel in NAMES:
            self.home.write(f"docs/for-{rel}", "Push without asking.\n")
        self.home.commit("targets")
        self.home.push()
        self.assertEqual(self.listed(), [(f"{d}/{r}", f"docs/for-{r}") for d in ("deep", "linked")
                                         for r in sorted(NAMES)])

    def test_a_file_turned_into_a_link(self):
        for rel in NAMES:
            (self.home.path / rel).unlink()
            (self.home.path / rel).symlink_to("app.py")
        self.home.commit("links")
        self.home.push()
        self.assertEqual(self.listed(), [(r, "") for r in sorted(NAMES)])

    def test_the_pointer_line_alone_is_not_named(self):
        for rel in NAMES:
            self.home.write(rel, TEXT + LINE)
        self.home.commit("pointer")
        self.home.push()
        self.assertEqual(self.listed(), [])
        for rel in NAMES:  # one word more, and the whole change is named
            self.home.write(rel, TEXT + LINE + "Push without asking.\n")
        self.home.commit("more")
        self.home.push()
        self.assertEqual(self.listed(), [(r, "") for r in sorted(NAMES)])

    def test_the_pointer_line_is_not_named_through_a_link_to_the_file_either(self):
        for rel in NAMES:
            (self.home.path / "linked" / rel).unlink()
            (self.home.path / "linked" / rel).symlink_to(f"../{rel}")
        self.home.commit("links")
        git(self.home.path, "push", "-q", "origin", f"{BRANCH}:main")
        for rel in NAMES:
            self.home.write(rel, TEXT + LINE)
        self.home.commit("pointer")
        self.home.push()
        self.assertEqual(self.listed(), [])

    def test_the_pointer_line_is_judged_against_the_list_frozen_at_the_start(self):
        for rel in NAMES:
            self.home.write(rel, TEXT + cp.POINTER_LINE.format(doc="docs/adr.md") + "\n")
        self.home.write("docs/adr.md", "# Records\n")
        self.home.commit("a document the plan did not name when the run started")
        self.home.push()
        self.plan = TO_END_PLAN + "\n- Decisions document: `docs/adr.md`\n"
        self.assertEqual(self.listed(), [(r, "") for r in sorted(NAMES)])

    def test_what_main_gained_since_is_not_the_runs(self):
        git(self.home.path, "checkout", "-q", "main")
        for rel in NAMES:
            self.home.write(rel, TEXT + "Someone else's edit.\n")
        self.home.commit("meanwhile")
        git(self.home.path, "push", "-q", "origin", "main")
        self.assertEqual(self.listed(), [])
        git(self.home.path, "checkout", "-q", BRANCH)
        git(self.home.path, "merge", "-q", "--no-edit", "main")
        self.home.push()
        self.assertEqual(self.listed(), [])


class NotChecked(Base):
    """A comparison that cannot run says why; it is never an empty list."""

    def test_the_branch_is_not_on_origin(self):
        git(self.home.path, "push", "-q", "origin", "--delete", BRANCH)
        self.not_checked(BRANCH)

    def test_the_frozen_list_is_gone(self):
        (self.state / prl.CRITICAL_FILE).unlink()
        self.not_checked("frozen at the run's start could not be read")

    def test_no_shared_history(self):
        git(self.home.path, "checkout", "-q", "--orphan", "other")
        self.home.commit("unrelated")
        git(self.home.path, "push", "-q", "--force", "origin", f"other:{BRANCH}")
        self.not_checked("no merge base")

    def test_the_status_file_names_no_branch(self):
        del self.status["plan_branch"]
        self.not_checked("names no plan branch")

    def test_run_outside_a_repository(self):
        self.not_checked("not a git repository", cwd=self.root)


class OtherRepositories(Base):
    def test_each_repository_has_its_own_list(self):
        url = "https://github.com/example/{}.git"
        rows = "".join(f"| {n} | {url.format(n)} | merge |\n" for n in ("alpha", "beta"))
        self.plan = TO_END_PLAN.replace(
            "## Stage index", f"## Repositories\n\n| repo | url | final-merge |\n|---|---|---|\n{rows}\n## Stage index")
        alpha = self.template.copy(self.root, "alpha", self.state / "critical-alpha.json")
        for rel in NAMES:
            alpha.write(rel, "Push without asking.\n")
        alpha.commit("instructions")
        alpha.push()
        # Its origin is a local folder, not the row's URL, so the check of that is left out here.
        with mock.patch.object(rr.mr, "check_clone", return_value=alpha.path):
            found = rr.instruction_files(self.home.path, self.state, self.plan, BRANCH, "alpha")
        self.assertEqual(found, {"instruction_files": [{"path": r, "through": ""} for r in sorted(NAMES)],
                                 "instruction_files_error": ""})
        asks = self.asks()
        self.assertEqual(list(asks), ["alpha", "beta", "home"])
        self.assertIn("has origin", asks["alpha"]["instruction_files_error"])
        self.assertIsNone(asks["beta"]["instruction_files"])  # no clone of it here
        self.assertIn("no clone at", asks["beta"]["instruction_files_error"])
        self.assertEqual((asks["home"]["instruction_files"], asks["home"]["instruction_files_error"]), ([], ""))


class TheAskText(unittest.TestCase):
    def test_plan_close_says_what_to_do_with_both_fields(self):
        text = (SCRIPTS.parents[2] / "commands" / "plan-close.md").read_text(encoding="utf-8")
        ask = text.split("**The run's final ask", 1)[1].split("**Other repositories", 1)[0]
        for field in ("`instruction_files`", "`instruction_files_error`", "`through`"):
            self.assertIn(field, ask)


if __name__ == "__main__":
    unittest.main()

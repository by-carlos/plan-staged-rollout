"""The multi-repository plan format (issue #382): the `## Repositories`
table, the trailing `repo` stage-index column, the shared validator in
`scripts/multi_repo.py`, and the positional readers' tolerance of a
10-column index.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
SCRIPTS = SKILL / "scripts"
EXAMPLE = ROOT / "examples" / "multi-repo" / ".plan"
VALIDATOR = ROOT / "scripts" / "validate_plugin.py"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mr = load("multi_repo")
rn = load("renumber_stages")
prl = load("plan_run_local")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_session_start_plan_branch import git, run_hook

REPOS = """## Repositories

| repo | url | final-merge |
|---|---|---|
| {name} | {url} | squash |
"""

INDEX = """## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate | estimate | repo |
|---|---|---|---|---|---|---|---|---|---|
| S0 Client type | `stage-0-client-type.md` | — | direct | inline | sonnet | medium | auto | 0.5–1h | {repo} |
| S1 Hub sender | `stage-1-hub-sender.md` | S0 | direct | inline | opus | high | auto | 1–2h | |
| SF Plan review | `stage-f-review.md` | S1 | direct | inline | sonnet | medium | auto | 0.5–1h | |

Plan flags: `merge: manual`
"""


def plan(name="client", url="https://git.example.invalid/acme/client.git", repo="client"):
    return "# Plan\n\n" + REPOS.format(name=name, url=url) + "\n" + INDEX.format(repo=repo)


class ReposTable(unittest.TestCase):
    def test_example_plan_is_accepted(self):
        text = (EXAMPLE / "PLAN.md").read_text(encoding="utf-8")
        self.assertEqual(mr.validate_plan(text), [])
        self.assertEqual([r["name"] for r in mr.parse_repos(text)], ["notify-client"])
        self.assertEqual(mr.stage_repos(text)["S0"], "notify-client")
        self.assertEqual(mr.stage_repos(text)["S1"], "")

    def test_validator_cli_accepts_the_repo(self):
        out = subprocess.run([sys.executable, str(VALIDATOR)], check=False, cwd=ROOT,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_absent_table_is_single_repository(self):
        text = (ROOT / "examples" / "uptime-page" / ".plan" / "PLAN.md").read_text(encoding="utf-8")
        self.assertEqual(mr.parse_repos(text), [])
        self.assertEqual(mr.validate_plan(text), [])
        self.assertTrue(all(v == "" for v in mr.stage_repos(text).values()))

    def test_repo_naming_no_row_is_rejected(self):
        problems = mr.validate_plan(plan(repo="other"))
        self.assertEqual(len(problems), 1)
        self.assertIn("names no row", problems[0])

    def test_unsafe_names_are_rejected(self):
        for name in ["..", "../x", "a/b", "..\\x", "C:\\x", "C:x", "-x", ".hidden",
                     "a..b", "", "a b"]:
            with self.subTest(name=name):
                with self.assertRaises(mr.PlanFormatError):
                    mr.check_name(name)
                if name and "|" not in name:
                    self.assertTrue(mr.validate_plan(plan(name=name, repo="")))

    def test_safe_names_are_accepted(self):
        for name in ["client", "notify-client", "repo_2", "a.b", "X1"]:
            with self.subTest(name=name):
                mr.check_name(name)

    def test_url_with_userinfo_is_rejected(self):
        for url in ["https://user:tok@git.example.invalid/a/b.git",
                    "https://tok@git.example.invalid/a/b.git",
                    "git@git.example.invalid:a/b.git"]:
            with self.subTest(url=url):
                problems = mr.validate_plan(plan(url=url))
                self.assertTrue(problems)
                self.assertIn("userinfo", problems[0])

    def test_repo_column_must_be_last(self):
        text = plan().replace("| estimate | repo |", "| repo | estimate |")
        self.assertIn("must be the last column", " ".join(mr.validate_plan(text)))

    def test_duplicate_row_and_bad_final_merge(self):
        dup = plan().replace("| squash |\n", "| squash |\n| client | https://x.invalid/c.git | merge |\n")
        self.assertIn("twice", mr.validate_plan(dup)[0])
        bad = plan().replace("| squash |", "| rebase |")
        self.assertIn("final-merge", mr.validate_plan(bad)[0])


class SiblingPath(unittest.TestCase):
    def test_child_of_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            self.assertEqual(mr.sibling_path(home, "client"), (Path(tmp) / "client").resolve())
            with self.assertRaises(mr.PlanFormatError):
                mr.sibling_path(home, "..")
            self.assertEqual(mr.validate_plan(plan(), home=home), [])


class BootstrapUserinfo(unittest.TestCase):
    """Bootstrap strips userinfo from a URL it reads from `origin`."""

    def test_strip(self):
        cases = {
            "https://user:tok@git.example.invalid/a/b.git": "https://git.example.invalid/a/b.git",
            "https://tok@git.example.invalid:8443/a/b.git": "https://git.example.invalid:8443/a/b.git",
            "ssh://git@git.example.invalid/a/b.git": "ssh://git.example.invalid/a/b.git",
            "git@git.example.invalid:a/b.git": "git.example.invalid:a/b.git",
            "https://git.example.invalid/a/b.git": "https://git.example.invalid/a/b.git",
        }
        for raw, want in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(mr.strip_userinfo(raw), want)
                self.assertFalse(mr.has_userinfo(mr.strip_userinfo(raw)))

    def test_cli(self):
        out = subprocess.run([sys.executable, str(SCRIPTS / "multi_repo.py"), "strip-userinfo",
                              "https://user:tok@git.example.invalid/a/b.git"],
                             capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "https://git.example.invalid/a/b.git")


class TenColumnIndexReaders(unittest.TestCase):
    """The positional readers tolerate the trailing `repo` column."""

    def test_renumber_parse_index(self):
        stages = rn.parse_index(plan())
        self.assertEqual([s.id for s in stages], ["S0", "S1", "SF"])
        self.assertEqual(stages[1].depends, ["S0"])

    def test_plan_run_local_parse_index(self):
        stages = prl.parse_index(plan())
        self.assertEqual([s["id"] for s in stages], ["S0", "S1", "SF"])
        self.assertEqual(stages[1]["model"], "opus")
        self.assertEqual(stages[1]["effort"], "high")
        self.assertEqual(stages[1]["gate"], "auto")
        self.assertEqual(stages[1]["depends"], ["S0"])

    def test_session_start_hook(self):
        if shutil.which("git") is None:
            self.skipTest("git is not available")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            shutil.copytree(EXAMPLE, repo / ".plan")
            git(repo, "init", "-q", "-b", "main")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "plan")
            context = run_hook(repo)
        self.assertIn("S0", context)
        self.assertIn("Payload type in the client", context)
        self.assertIn("sonnet", context)


if __name__ == "__main__":
    unittest.main()

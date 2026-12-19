"""Scripted check for `scripts/issue_batch.py`.

The GitHub adapter is stubbed: `fetch` returns tickets shaped like
`github_adapter.py fetch` output. Covers: three issues become three stages in
blocks order; an issue another account authored is skipped; an issue whose
AI prompt changed after its snapshot is parked; the stage files' `Issue:`
lines give closeout's `Closes` rule three `Closes owner/repo#N` lines; a
`squash-rule` repository gets squash; a Jira reference is refused. The
fixtures use generic values only.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_issue_batch*.py' -v
"""

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ib = load("issue_batch")
prl = load("plan_run_local")

REPO = "example-org/example-repo"
ME = "maintainer"
FROZEN = {"commit": "", "default_branch": "main", "never": [],
          "entries": [{"pattern": ".github/workflows/**", "source": "risk"}]}
SETTINGS = {"allow_merge_commit": True, "allow_squash_merge": True, "allow_rebase_merge": False}
SQUASH_RULE = [{"type": "pull_request", "parameters": {"allowed_merge_methods": ["squash"]}}]


def ticket(number, title, prompt, author=ME, blocked_by=(), state="open"):
    return {"tracker": "github", "key": str(number), "title": title, "author": author,
            "state": state, "ai_prompt": prompt, "updated_at": "2026-12-01T00:00:00Z",
            "links": [{"kind": "blocks", "direction": "inward", "target": str(b)}
                      for b in blocked_by]}


def stub(tickets):
    by_number = {int(t["key"]): t for t in tickets}

    def fetch(repo, number):
        assert repo == REPO
        return by_number[number]
    return fetch


THREE = [
    # Given in the order 30, 10, 20; 30 waits on 20, which waits on 10.
    ticket(30, "Add the report page", "Proposed model/effort: opus-high\n\nBuild `app/report.py`.",
           blocked_by=[20]),
    ticket(10, "Add the data model", "Create `app/model.py` with the fields.\n\n~~~\ncode\n~~~"),
    ticket(20, "Add the loader", "Load rows into the model in `app/loader.py`.", blocked_by=[10]),
]


def build(tickets, refs, rules=SQUASH_RULE):
    return ib.build(REPO, refs, stub(tickets), ME, FROZEN, SETTINGS, rules,
                    taken="2026-12-20T00:00:00Z")


class ThreeIssuesInBlocksOrder(unittest.TestCase):
    def setUp(self):
        self.batch = build(THREE, ["#30", "10", f"https://github.com/{REPO}/issues/20"])

    def test_three_issues_become_three_stages_in_blocks_order(self):
        self.assertEqual([s["issue"] for s in self.batch["stages"]],
                         [f"{REPO}#10", f"{REPO}#20", f"{REPO}#30"])
        self.assertEqual([s["id"] for s in self.batch["stages"]], ["S0", "S1", "S2"])
        self.assertEqual([s["depends"] for s in self.batch["stages"]], [[], ["S0"], ["S1"]])

    def test_the_prompt_is_snapshotted_verbatim_with_its_hash(self):
        s0 = self.batch["stages"][0]
        prompt = THREE[1]["ai_prompt"]
        self.assertIn(prompt, s0["text"])
        self.assertIn(f"Snapshot: sha256 `{ib.prompt_hash(prompt)}`", s0["text"])
        self.assertIn("~~~~\n" + prompt + "\n~~~~", s0["text"])
        self.assertIn("never fetch the issue's text", s0["text"])

    def test_each_stage_is_classed_and_takes_the_prompts_tier(self):
        s2 = self.batch["stages"][2]
        self.assertEqual((s2["model"], s2["effort"]), ("opus", "high"))
        self.assertEqual(self.batch["stages"][0]["model"], "sonnet")
        self.assertTrue(all(s["class"] == "standard" and s["gate"] == "auto"
                            for s in self.batch["stages"]))

    def test_a_prompt_naming_a_critical_path_is_gated_for_a_person(self):
        risky = ticket(40, "Change CI", "Edit `.github/workflows/ci.yml`.")
        s = build([risky], ["40"])["stages"][0]
        self.assertEqual((s["class"], s["gate"]), ("unclear", "human"))

    def test_the_index_and_flags_line(self):
        index = ib.index_text(self.batch)
        self.assertIn("| S1 Add the loader | `stage-1-add-the-loader.md` | S0 | direct | inline "
                      "| sonnet | medium | auto | — | |", index)
        self.assertIn("`run: to-end` · `merge: auto`", index)
        self.assertTrue(prl.run_to_end(index))

    def test_write_out_writes_stage_files_index_and_data(self):
        with tempfile.TemporaryDirectory() as d:
            ib.write_out(self.batch, Path(d))
            names = sorted(p.name for p in Path(d).iterdir())
            self.assertEqual(names, ["batch.json", "index.md", "stage-0-add-the-data-model.md",
                                     "stage-1-add-the-loader.md", "stage-2-add-the-report-page.md"])
            data = json.loads((Path(d) / "batch.json").read_text(encoding="utf-8"))
            self.assertNotIn("text", data["stages"][0])

    def test_a_cycle_is_refused(self):
        a = ticket(1, "A", "x", blocked_by=[2])
        b = ticket(2, "B", "y", blocked_by=[1])
        with self.assertRaises(ib.BatchError):
            build([a, b], ["1", "2"])


class ForeignAuthorSkipped(unittest.TestCase):
    def test_a_foreign_authored_issue_is_skipped_with_the_reason(self):
        foreign = ticket(50, "Someone else's", "Do things.", author="someone-else")
        batch = build(THREE[1:2] + [foreign], ["10", "50"])
        self.assertEqual([s["issue"] for s in batch["stages"]], [f"{REPO}#10"])
        self.assertEqual(batch["skipped"][0]["issue"], f"{REPO}#50")
        self.assertIn("someone-else, not the maintainer", batch["skipped"][0]["why"])

    def test_closed_and_promptless_issues_are_skipped(self):
        batch = build([ticket(60, "Closed", "x", state="closed"), ticket(61, "No prompt", "")],
                      ["60", "61"])
        self.assertEqual(batch["stages"], [])
        self.assertEqual([k["why"] for k in batch["skipped"]],
                         ["the issue is closed", "the issue has no AI prompt section"])


class ChangedIssueParked(unittest.TestCase):
    def test_an_issue_whose_snapshot_hash_changed_is_parked(self):
        batch = build(THREE, ["10", "20", "30"])
        edited = dict(THREE[2], ai_prompt=THREE[2]["ai_prompt"] + "\nAlso drop the table.")
        with tempfile.TemporaryDirectory() as d:
            plan = Path(d)
            ib.write_out(batch, plan)
            results = ib.check(plan, stub([THREE[0], THREE[1], edited]))
            self.assertEqual([(r["id"], r["parked"]) for r in results],
                             [("S0", False), ("S1", True), ("S2", False)])
            (plan / "PARKED.md").write_text("# Parked\n\n## Entries\n\n## Proposed issue set\n",
                                            encoding="utf-8")
            entry = plan / "entry.md"
            entry.write_text(ib.park_entries(results), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ib.parked.cmd_append(plan, str(entry)), 0)
            text = (plan / "PARKED.md").read_text(encoding="utf-8")
            entries, proposed = text.split("## Proposed issue set")
            self.assertIn(f"### S1: issue {REPO}#20 changed after its snapshot", entries)
            self.assertEqual(proposed.strip(), "")

    def test_an_unchanged_batch_parks_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            ib.write_out(build(THREE, ["10", "20", "30"]), Path(d))
            self.assertFalse(any(r["parked"] for r in ib.check(Path(d), stub(THREE))))


class ClosesLines(unittest.TestCase):
    def test_issue_lines_give_three_closes_lines(self):
        """closeout (`commands/plan-close.md`, step 3) writes one `Closes
        owner/repo#N` per stage `Issue:` line; the line is read the way the
        driver reads it (`plan_run_local.stage_issue_target`)."""
        with tempfile.TemporaryDirectory() as d:
            ib.write_out(build(THREE, ["10", "20", "30"]), Path(d))
            refs = [prl.stage_issue_target(p.read_text(encoding="utf-8"), REPO)
                    for p in sorted(Path(d).glob("stage-*.md"))]
        closes = [f"Closes {repo}#{n}" for repo, n in refs]
        self.assertEqual(closes, [f"Closes {REPO}#10", f"Closes {REPO}#20", f"Closes {REPO}#30"])


class FinalMerge(unittest.TestCase):
    def test_a_squash_rule_repository_gets_squash(self):
        batch = build(THREE, ["10"], rules=SQUASH_RULE)
        self.assertEqual(batch["final_merge"], "squash-rule")
        self.assertIn("`final-merge: squash-rule`", batch["flags"])
        self.assertIn("squash merge, by the branch rule", ib.final_merge.LINES[batch["final_merge"]])

    def test_the_method_is_decides_word_verbatim(self):
        self.assertEqual(build(THREE, ["10"], rules=[])["final_merge"], "merge")
        self.assertEqual(build(THREE, ["10"], rules=None)["final_merge"], "unchecked")

    def test_ask_stops_the_build(self):
        rebase_only = [{"type": "pull_request", "parameters": {"allowed_merge_methods": ["rebase"]}}]
        with self.assertRaises(ib.BatchError) as cm:
            build(THREE, ["10"], rules=rebase_only)
        self.assertEqual(cm.exception.code, 3)


class References(unittest.TestCase):
    def run_main(self, argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = ib.main(argv)
        return code, err.getvalue()

    def test_a_jira_reference_is_refused_with_a_clear_message(self):
        for ref in ("PROJ-12", "https://example.atlassian.net/browse/PROJ-12"):
            code, err = self.run_main(["build", "--repo", REPO, "--issue", ref, "--out", "unused"])
            self.assertEqual(code, 2)
            self.assertIn("Jira issues are out of scope for issue batches", err)

    def test_another_repository_is_refused(self):
        with self.assertRaises(ib.BatchError):
            ib.parse_ref("other-org/other#3", REPO)

    def test_accepted_forms(self):
        for ref in ("7", "#7", f"{REPO}#7", f"https://github.com/{REPO}/issues/7"):
            self.assertEqual(ib.parse_ref(ref, REPO), 7)


if __name__ == "__main__":
    unittest.main()

"""Scripted check for filing a run's proposed issues after the merge yes (#469).

The local driver turns `PARKED.md`'s proposed issue set into one
`create-issues` queue item before closeout, for the plan's own repository
only. The final ask shows each issue in full; `run_review.py post` files them
after the yes, once each, and fills the entries' `Went to:` lines. The ticket
adapter is faked: nothing here reaches GitHub.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_create_issues*.py' -v
"""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import LoopBase, prl
from test_run_continue import BLOCK_S0, FIXTURE_LEDGER, TO_END_PLAN

rr, pk = prl.rr, prl.pk
HOME = "example/home"


def entry(title):
    return (f"### {title}\n- **From:** S2 · 2026-12-20\n- **What:** Do it.\n"
            "- **Why parked:** out of scope\n")


PARKED = f"""# Parked work — demo

## Entries

{entry("Retry the upload")}
{entry("Retry the upload on Windows")}
{entry("Rename the flag")}
## Proposed issue set

### P1 — Make uploads reliable
- **Kind:** parent
- **Absorbs:** Retry the upload
- **Shared cause:** no retry anywhere
- **Links:** relates to #12
- **Body:** Uploads fail on a bad network.

  - Retry three times.
  - Keep the last error.

### P2 — Retry on Windows too
- **Kind:** issue
- **Absorbs:** Retry the upload on Windows
- **Shared cause:** no retry anywhere
- **Links:** sub-issue of P1
- **Body:** The Windows client has its own upload path.

### Not proposed
- Rename the flag — already done

### For the closeout Lessons
- nothing this time
"""


class FakeAdapter:
    """Answers `duplicates`, `create` and `link` as `github_adapter.py` does."""

    def __init__(self, fail=(), there=()):
        self.fail, self.there, self.created, self.links, self.marked = set(fail), dict(there), [], [], False

    def __call__(self, cmd, **kw):
        self.marked |= "PSR_RUN_MARKER" in kw["env"]
        op, args = cmd[2], cmd[3:]

        def answer(data, code=0):
            return subprocess.CompletedProcess(cmd, code, json.dumps(data), "")
        if op == "duplicates":
            title = args[args.index("--title") + 1]
            hits = [{"number": 5, "url": self.there[title], "exact": True}] if title in self.there else []
            return answer({"hits": hits})
        payload = json.loads(Path(args[args.index("--payload") + 1]).read_text(encoding="utf-8"))
        assert payload["tracker"] == "github" and "issue" in payload, payload  # `load_payload` refuses it
        if op == "link":
            self.links.append((int(args[args.index("--number") + 1]), payload["parent"], payload["links"]))
            return answer({"status": "VERIFIED"})
        assert op == "create" and "--confirm" in args, cmd
        if payload["issue"]["title"] in self.fail:
            return answer({"message": "Creating the issue failed"}, 2)
        self.created.append((payload["repo"], payload["issue"]["title"], payload["issue"]["body"]))
        number = 100 + len(self.created)
        return answer({"status": "VERIFIED", "key": number, "url": f"https://github.com/{HOME}/issues/{number}"})


class ProposedSet(unittest.TestCase):
    def read(self, text=PARKED):
        return pk.proposed_issues(text.splitlines())

    def test_the_set_is_read_whole(self):
        p1, p2 = self.read()
        self.assertEqual((p1["id"], p1["title"], p1["relates"]), ("P1", "Make uploads reliable", ["#12"]))
        self.assertEqual(p1["body"], "Uploads fail on a bad network.\n\n- Retry three times.\n- Keep the last error.")
        self.assertEqual((p2["parent"], p2["repository"]), ("P1", ""))

    def test_a_title_inside_a_longer_one_is_not_taken_for_it(self):
        self.assertEqual([p["absorbs"] for p in self.read()],
                         [["Retry the upload"], ["Retry the upload on Windows"]])

    def test_a_block_that_cannot_be_read_refuses_the_whole_set(self):
        for bad in (PARKED.replace("- **Body:** The Windows client has its own upload path.", ""),
                    PARKED.replace("### P2 — ", "### "), PARKED.replace("sub-issue of P1", "sub-issue of P9")):
            with self.assertRaises(pk.ParkedError):
                self.read(bad)

    def test_an_entry_already_dealt_with_is_not_proposed_again(self):
        lines = pk.fill_went_to(PARKED.splitlines(), {"Retry the upload": ["https://x.invalid/1"]})
        self.assertEqual([p["id"] for p in pk.unfiled(lines, pk.proposed_issues(lines))], ["P2"])


class QueueEntry(unittest.TestCase):
    ISSUES = pk.proposed_issues(PARKED.splitlines())

    def test_another_repository_is_refused(self):
        for repo in ("example/other", ""):
            got, why = prl.queue_entry({"op": rr.CREATE_ISSUES, "repo": repo, "issues": self.ISSUES}, "closeout",
                                       {("example/other", 3)}, HOME)
            self.assertIsNone(got)
            self.assertIn("the plan's own repository only", why)

    def test_a_session_cannot_queue_new_issues_itself(self):
        got, _ = prl.queue_entry({"op": rr.CREATE_ISSUES, "repo": HOME, "issues": self.ISSUES}, "S2", set())
        self.assertIsNone(got)

    def test_a_body_with_a_token_is_never_queued(self):
        issues = [{**self.ISSUES[0], "body": "use ghp_" + "a" * 36}]
        got, why = prl.queue_entry({"op": rr.CREATE_ISSUES, "repo": HOME, "issues": issues}, "closeout", set(), HOME)
        self.assertIsNone(got)
        self.assertIn("GitHub token", why)


class Executor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        (self.state / rr.PARKED_FILE).write_text(PARKED, encoding="utf-8")
        item, _ = prl.queue_entry({"op": rr.CREATE_ISSUES, "repo": HOME, "issues": QueueEntry.ISSUES},
                                  "closeout", set(), HOME)
        prl.append_queue(self.state / prl.QUEUE_FILE, [item])
        patch = mock.patch.object(rr, "creates_guarded", lambda: False)  # not this machine's own settings
        patch.start()
        self.addCleanup(patch.stop)

    def post(self, adapter, yes=("home",), confirm=True):
        with mock.patch.dict("os.environ", {"PSR_RUN_MARKER": "S2"}):
            return rr.post_queue(self.state, TO_END_PLAN, list(yes), confirm, run=adapter)

    def asks(self):
        return rr.final_asks({}, TO_END_PLAN, rr.load_jsonl(self.state / prl.QUEUE_FILE),
                             rr.load_jsonl(self.state / rr.POSTED_FILE))[-1]["posts"]

    def went_to(self):
        lines = (self.state / rr.PARKED_FILE).read_text(encoding="utf-8").splitlines()
        s, e = pk.entries_section(lines)
        return {pk.title_of(lines[a:b]): pk.went_to(lines[a:b]) for a, b in pk.blocks(lines, s + 1, e)}

    def test_the_final_ask_shows_every_title_and_body_in_full(self):
        post, = self.asks()
        self.assertEqual((post["op"], post["target"]), (rr.CREATE_ISSUES, HOME))
        for issue in QueueEntry.ISSUES:
            self.assertIn(issue["title"], post["text"])
            self.assertIn(issue["body"], post["text"])
        self.assertIn("Links: sub-issue of P1", post["text"])

    def test_nothing_is_filed_before_the_merge_yes(self):
        adapter = FakeAdapter()
        self.assertEqual([r["status"] for r in self.post(adapter, yes=())], ["held: no merge yes"])
        self.assertEqual([r["status"] for r in self.post(adapter, yes=("alpha",))], ["held: no merge yes"])
        shown, = self.post(adapter, confirm=False)
        self.assertEqual(shown["status"], "would post")
        self.assertIn("Uploads fail on a bad network.", shown["text"])
        self.assertEqual((adapter.created, (self.state / rr.POSTED_FILE).exists()), ([], False))

    def test_the_yes_files_each_one_links_it_and_records_where_the_work_went(self):
        adapter = FakeAdapter()
        self.assertEqual([r["status"] for r in self.post(adapter)], ["filed", "filed"])
        self.assertEqual(adapter.created, [(HOME, i["title"], i["body"]) for i in QueueEntry.ISSUES])
        self.assertEqual(adapter.links, [(101, None, [{"kind": "relates", "target": "#12"}]), (102, 101, [])])
        self.assertFalse(adapter.marked, "the executor must post without the run marker")
        self.assertEqual(self.went_to(), {"Retry the upload": f"https://github.com/{HOME}/issues/101",
                                          "Retry the upload on Windows": f"https://github.com/{HOME}/issues/102",
                                          "Rename the flag": ""})

    def test_a_second_run_files_nothing_twice(self):
        self.post(FakeAdapter())
        again = FakeAdapter()
        self.assertEqual([r["status"] for r in self.post(again)], ["already posted"])
        self.assertEqual((again.created, self.asks()), ([], []))

    def test_a_run_cut_short_carries_on_with_the_rest(self):
        first = self.post(FakeAdapter(fail=["Retry on Windows too"]))
        self.assertEqual([r["status"] for r in first], ["filed", "failed"])
        self.assertNotIn("Make uploads reliable", self.asks()[0]["text"])  # only what is left is asked again
        second = FakeAdapter()
        self.assertEqual([r["status"] for r in self.post(second)], ["already filed", "filed"])
        self.assertEqual([title for _, title, _ in second.created], ["Retry on Windows too"])

    def test_a_child_waits_for_its_parent(self):
        adapter = FakeAdapter(fail=["Make uploads reliable"])
        results = self.post(adapter)
        self.assertEqual([r["status"] for r in results], ["failed", "failed"])
        self.assertIn("its parent P1 was not filed", results[1]["why"])
        self.assertEqual(adapter.created, [])

    def test_an_issue_already_there_is_used_and_not_filed_again(self):
        there = f"https://github.com/{HOME}/issues/5"  # left by a create whose answer never came back
        adapter = FakeAdapter(there={"Make uploads reliable": there})
        self.assertEqual([r["status"] for r in self.post(adapter)], ["already filed", "filed"])
        self.assertEqual([title for _, title, _ in adapter.created], ["Retry on Windows too"])
        self.assertEqual(self.went_to()["Retry the upload"], there)

    def requeue(self, text):
        """The queue again, holding another proposed set."""
        issues = pk.proposed_issues(text.splitlines())
        item, _ = prl.queue_entry({"op": rr.CREATE_ISSUES, "repo": HOME, "issues": issues}, "closeout", set(), HOME)
        (self.state / prl.QUEUE_FILE).unlink()
        prl.append_queue(self.state / prl.QUEUE_FILE, [item])

    LATER = PARKED.replace("relates to #12", "relates to #12, relates to P2").replace("sub-issue of P1", "none")

    def test_a_link_to_an_issue_filed_later_is_made_once_both_exist(self):
        self.requeue(self.LATER)
        adapter = FakeAdapter()
        self.assertEqual([r["status"] for r in self.post(adapter)], ["filed", "filed"])
        self.assertEqual(adapter.links, [
            (101, None, [{"kind": "relates", "target": "#12"}]),
            (101, None, [{"kind": "relates", "target": f"https://github.com/{HOME}/issues/102"}])])

    def test_two_issues_that_name_each_other_are_linked_once(self):
        self.requeue(self.LATER.replace("- **Links:** none", "- **Links:** relates to P1"))
        adapter = FakeAdapter()
        self.post(adapter)
        self.assertEqual([number for number, _, _ in adapter.links], [101, 102])  # #12, then P1; P2 not again

    def test_a_link_whose_other_end_failed_is_said_and_made_by_the_next_run(self):
        self.requeue(self.LATER)
        first = self.post(FakeAdapter(fail=["Retry on Windows too"]))
        self.assertEqual([r["status"] for r in first], ["filed", "failed"])
        self.assertIn("not linked to P2", first[0]["note"])
        second = FakeAdapter()
        self.post(second)
        self.assertEqual([(n, [x["target"] for x in links]) for n, _, links in second.links],
                         [(101, [f"https://github.com/{HOME}/issues/101"])])  # the fake numbers from 101 again

    def test_an_unattended_session_cannot_post_whatever_it_passes(self):
        plan = self.state / "PLAN.md"
        plan.write_text(TO_END_PLAN, encoding="utf-8")
        argv = ["post", "--state-dir", str(self.state), "--plan", str(plan), "--yes", "home"]
        for marker, confirm, reached in (("closeout", ["--confirm"], False), ("closeout", [], True),
                                         ("", ["--confirm"], True)):
            with self.subTest(marker=marker, confirm=confirm), \
                    mock.patch.dict("os.environ", {"PSR_RUN_MARKER": marker}), \
                    mock.patch.object(rr, "post_queue", return_value=[]) as posted, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                code = rr.main(argv + confirm)
                self.assertEqual((posted.called, code), (reached, 0 if reached else 2))
                self.assertEqual("unattended" in err.getvalue(), not reached)

    def test_the_persons_own_guard_is_kept(self):
        adapter = FakeAdapter()
        with mock.patch.object(rr, "creates_guarded", lambda: True):
            results = self.post(adapter)
        self.assertEqual(({r["status"] for r in results}, adapter.created), ({"failed"}, []))
        self.assertIn("guard_tracker_creates", results[0]["why"])


class DriverQueues(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(prl.Driver, "home_name", lambda self: HOME)
        patch.start()
        self.addCleanup(patch.stop)

    def run_with(self, parked, **kw):
        (self.repo / ".plan" / "PARKED.md").write_text(parked, encoding="utf-8")
        line, state = self.drive(**kw)
        queue = rr.load_jsonl(self.driver.dir / prl.QUEUE_FILE)
        return line, state, [i for i in queue if i["op"] == rr.CREATE_ISSUES]

    def test_a_complete_run_queues_the_set_before_closeout(self):
        line, state, queued = self.run_with(PARKED)
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertEqual([(i["target"], len(i["issues"])) for i in queued], [(HOME, 2)])
        self.assertIn("Uploads fail on a bad network.", state["final"]["asks"][0]["posts"][0]["text"])
        self.assertIn("Uploads fail on a bad network.", (self.driver.dir / rr.REVIEW_NAME).read_text("utf-8"))
        self.assertEqual((self.driver.dir / rr.PARKED_FILE).read_text("utf-8"), PARKED)

    def test_settling_again_replaces_the_item(self):
        self.run_with(PARKED)
        _, _, queued = self.run_with(PARKED.replace("Retry three times", "Retry twice"))
        self.assertEqual(len(queued), 1)
        self.assertIn("Retry twice", queued[0]["text"])

    def test_a_stopped_run_queues_none(self):
        line, _, queued = self.run_with(PARKED, env=BLOCK_S0)
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        self.assertEqual(queued, [])

    def test_an_issue_for_another_repository_stays_for_a_person(self):
        text = PARKED.replace("- **Kind:** parent\n", "- **Kind:** parent\n- **Repository:** example/other\n")
        _, state, queued = self.run_with(text)
        self.assertEqual([(i["id"], i["parent"]) for i in queued[0]["issues"]], [("P2", "")])
        self.assertIn("P1 (Make uploads reliable) is for example/other", state["queue_refused"][0]["why"])

    def test_a_set_that_cannot_be_read_is_said_and_not_queued(self):
        _, state, queued = self.run_with(PARKED.replace("### P2 — ", "### "))
        self.assertEqual(queued, [])
        self.assertIn("could not be read", state["queue_refused"][0]["why"])


if __name__ == "__main__":
    unittest.main()

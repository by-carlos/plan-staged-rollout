"""Scripted check for the run review and the one final ask (D-7, D-5).

Under `run: to-end` the local driver regenerates `.plan/RUN-REVIEW.md` after
every unit, atomically, with the blockers first; a complete run asks one
`Merge?` per repository and a stopped run asks nothing; the queue survives
closeout and is posted only after the merge yes. Driver runs use the fake
launcher of `test_plan_run_local.py` over `fixtures/run-to-end-blocked-plan/`.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_run_review*.py' -v
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import LoopBase, prl
from test_run_continue import BLOCK_S0, FIXTURE_LEDGER, TO_END_PLAN

rr = prl.rr
SCRIPTS = Path(prl.__file__).resolve().parent
REPOS = textwrap.dedent("""\
    ## Repositories

    | repo | url | final-merge |
    |---|---|---|
    | alpha | https://github.com/example/alpha.git | squash-rule |
    | beta | https://github.com/example/beta.git | merge |

    """)
MULTI_PLAN = TO_END_PLAN.replace("## Stage index", REPOS + "## Stage index")


def item(target, text="Stage finished: see the PR.", unit="S2", queued="2026-12-20T10:00:00Z"):
    return {"unit": unit, "target": target, "op": "comment", "text": text, "moment": "on_pr",
            "argv": ["comment", "--repo", target.split("#")[0], "--number", target.split("#")[1],
                     "--body-file", "/gone/body.md", "--confirm"],
            "files": {"body_file": text}, "queued": queued}


class Render(unittest.TestCase):
    def facts(self, **over):
        stages = prl.parse_index(TO_END_PLAN)
        ledger = prl.parse_ledger(FIXTURE_LEDGER.replace("| S2 Independent | todo | — |",
                                                         "| S2 Independent | done | no |"))
        blockers = [{"status": "stage-blocked", "message": "S0 is blocked: no key", "stage": "S0"}]
        final = prl.final_state(stages, ledger, {}, blockers)
        base = {"slug": "demo", "run": "running", "updated": "2026-12-20T10:00:00Z", "stages": stages,
                "ledger": ledger, "final": final, "records": [], "parked": [],
                "queue": [item("example/home#4")], "refused": [], "resume": prl.RESUME_RUN}
        base.update(over)
        return rr.facts(**base)

    def test_header_and_d7_order(self):
        text = rr.render(self.facts())
        lines = text.splitlines()
        self.assertEqual(lines[2], "RUN: running")
        self.assertTrue(lines[3].startswith("UPDATED 2026-12-20"))
        heads = [line[3:] for line in lines if line.startswith("## ")]
        want = [rr.TITLES[k] for k in rr.ORDER if k in rr.SECTIONS]
        self.assertEqual(heads, want)
        self.assertEqual(heads[0], "Blockers")

    def test_blockers_first_with_where_to_look_and_resume(self):
        text = rr.render(self.facts())
        block = text.split("## Blockers", 1)[1].split("\n## ", 1)[0]
        self.assertIn("**Blocker (S0)** — stage-blocked: S0 is blocked: no key", block)
        self.assertIn("Where to look:", block)
        self.assertIn("/plan-run-local", block)
        self.assertIn("Dependent (S1) (waits on S0)", block)

    def stopped_card(self, outcome, **record):
        """The blocker card of S0, stopped with `outcome`, and the review it is in."""
        facts = self.facts(records=[{"id": "S0", **record}])
        facts["final"]["blocked"] = [{"id": "S0", "outcome": outcome, "message": "S0 ended"}]
        text = rr.render(facts)
        return text.split("## Blockers", 1)[1].split("\n## ", 1)[0], text

    def test_a_pull_request_is_named_beside_the_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "plan-run-local" / "demo" / "S0.jsonl"
            log.parent.mkdir(parents=True)
            log.write_text("{}\n", encoding="utf-8")
            card, text = self.stopped_card("stage-stopped", log=str(log), pr="https://github.com/o/r/pull/7")
            self.assertIn("Where to look: https://github.com/o/r/pull/7; the session's log, "
                          "`plan-run-local/demo/S0.jsonl`", card)
            self.assertNotIn(tmp, text)

    def test_a_log_that_is_gone_is_not_named(self):
        for outcome in rr.BEFORE_RESUMING:
            card, text = self.stopped_card(outcome, log="/gone/plan-run-local/demo/S0.jsonl")
            self.assertNotIn("the session's log", card)
            self.assertIn("Where to look: `.plan/LEDGER.md`", card)
            self.assertIn(rr.BEFORE_LINE, card)
            self.assertEqual(rr.card_errors(text), [])

    def test_the_other_blockers_keep_their_card(self):
        for outcome in ("stage-blocked", "parked", "in-flight", "stage-location"):
            card, text = self.stopped_card(outcome, log=__file__)
            self.assertNotIn("the session's log", card)
            self.assertNotIn(rr.BEFORE_LINE, card)
            self.assertEqual(rr.card_errors(text), [])

    def test_the_card_rule_wants_what_to_do_before_resuming(self):
        _card, text = self.stopped_card("stage-dead")
        without = "\n".join(x for x in text.splitlines() if rr.BEFORE_LINE not in x)
        self.assertEqual(len(rr.card_errors(without)), 1)
        self.assertIn("no `Before you resume` line", rr.card_errors(without)[0])

    def test_not_verified_and_queued_full_text(self):
        text = rr.render(self.facts())
        self.assertIn("**Independent (S2)** — the ledger records it verified `no`", text)
        self.assertIn("   > Stage finished: see the PR.", text)
        self.assertIn("merge and post as listed", text)

    def test_a_later_section_registers_without_editing_others(self):
        saved = dict(rr.SECTIONS)
        try:
            rr.section("findings")(lambda f: ["- one raised"])
            heads = [h for h in rr.render(self.facts()).splitlines() if h.startswith("## ")]
            self.assertEqual(heads[-1], "## Review findings")
            with self.assertRaises(ValueError):
                rr.section("not-a-section")
        finally:
            rr.SECTIONS.clear()
            rr.SECTIONS.update(saved)


KILLER = textwrap.dedent("""\
    import os, sys
    sys.path.insert(0, sys.argv[1])
    import run_review as rr
    from pathlib import Path
    os.fsync = lambda fd: os._exit(9)   # die after writing, before the rename
    rr.write_atomic(Path(sys.argv[2]), "NEW " * 200000)
""")


class AtomicWrite(unittest.TestCase):
    def test_a_process_killed_mid_write_leaves_the_previous_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "RUN-REVIEW.md"
            rr.write_atomic(path, "OLD complete\n")
            script = Path(tmp) / "killer.py"
            script.write_text(KILLER, encoding="utf-8")
            r = subprocess.run([sys.executable, str(script), str(SCRIPTS), str(path)], check=False,
                               capture_output=True)
            self.assertEqual(r.returncode, 9, r.stderr)
            self.assertEqual(path.read_text(encoding="utf-8"), "OLD complete\n")
            rr.write_atomic(path, "NEW complete\n")
            self.assertEqual(path.read_text(encoding="utf-8"), "NEW complete\n")


class Publish(unittest.TestCase):
    """The review lands on the remote plan branch; the clone is never touched."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.origin, self.repo = root / "origin.git", root / "clone"
        self.run_git(root, "init", "-q", "--bare", str(self.origin))
        self.repo.mkdir()
        self.run_git(self.repo, "init", "-q", "-b", "plan-demo")
        (self.repo / ".plan").mkdir()
        (self.repo / ".plan" / "PLAN.md").write_text("plan\n", encoding="utf-8")
        self.run_git(self.repo, "add", ".")
        self.run_git(self.repo, "commit", "-q", "-m", "plan")
        self.run_git(self.repo, "remote", "add", "origin", str(self.origin))
        self.run_git(self.repo, "push", "-q", "-u", "origin", "plan-demo")
        self.env = mock.patch.dict(os.environ, {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                                                "GIT_COMMITTER_NAME": "t",
                                                "GIT_COMMITTER_EMAIL": "t@example.invalid"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def run_git(self, where, *args):
        return subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               *args], check=True, capture_output=True, text=True).stdout.strip()

    def test_commit_and_push_without_touching_the_clone(self):
        head = self.run_git(self.repo, "rev-parse", "HEAD")
        result = rr.publish(self.repo, "plan-demo", "RUN: running\n")
        self.assertTrue(result.startswith("pushed "), result)
        shown = self.run_git(self.origin, "show", "plan-demo:.plan/RUN-REVIEW.md")
        self.assertEqual(shown, "RUN: running")
        self.assertEqual(self.run_git(self.repo, "rev-parse", "HEAD"), head)
        self.assertEqual(self.run_git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(rr.publish(self.repo, "plan-demo", "RUN: running\n"), "unchanged")

    def test_a_sibling_push_in_between_is_built_on(self):
        other = Path(self.tmp.name) / "other"
        self.run_git(Path(self.tmp.name), "clone", "-q", "-b", "plan-demo", str(self.origin), str(other))
        (other / ".plan" / "LEDGER.md").write_text("ledger\n", encoding="utf-8")
        self.run_git(other, "add", ".")
        self.run_git(other, "commit", "-q", "-m", "done row")
        self.run_git(other, "push", "-q", "origin", "plan-demo")
        self.assertTrue(rr.publish(self.repo, "plan-demo", "RUN: stopped:plan-complete\n").startswith("pushed"))
        files = self.run_git(self.origin, "ls-tree", "-r", "--name-only", "plan-demo").split()
        self.assertIn(".plan/LEDGER.md", files)
        self.assertIn(".plan/RUN-REVIEW.md", files)


class DriverReview(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def review(self):
        return (prl.state_dir(self.repo, "plan-demo") / rr.REVIEW_NAME).read_text(encoding="utf-8")

    def test_regenerated_after_every_unit(self):
        with mock.patch.object(rr, "write_atomic", wraps=rr.write_atomic) as wrote:
            line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        runs = [c.args[1].splitlines()[2] for c in wrote.call_args_list if c.args[0].name == rr.REVIEW_NAME]
        self.assertEqual(len(state["stages"]), 5)
        self.assertEqual(runs, ["RUN: running"] * 5 + ["RUN: stopped:plan-complete"])
        self.assertIn("not pushed: the plan branch has no remote copy", state["review"]["published"])

    def test_blockers_come_first_and_a_stopped_run_offers_no_merge(self):
        line, state = self.drive(BLOCK_S0)
        self.assertTrue(line.startswith("STATUS: run-blocked"), line)
        self.assertEqual(state["final"]["asks"], [])
        self.assertNotIn("Merge?", line)
        text = self.review()
        self.assertIn("RUN: stopped:run-blocked", text)
        first = next(h for h in text.splitlines() if h.startswith("## "))
        self.assertEqual(first, "## Blockers")
        self.assertIn("Blocker (S0)", text.split("## What was built")[0])
        self.assertIn("/plan-run-local", text)

    def test_a_dead_or_stopped_stage_names_a_log_that_exists_and_what_to_do(self):
        long = "I could not finish because " + "the checks failed " * 60
        for mode, outcome in (("crash", "stage-dead"), ("stop", "stage-stopped")):
            with self.subTest(outcome):
                _line, state = self.drive({"FAKE_MODE": mode, "FAKE_STAGE": "S0", "FAKE_RESULT": long})
                self.assertEqual(state["final"]["blocked"][0]["outcome"], outcome)
                text = self.review()
                card = text.split("## Blockers", 1)[1].split("\n## ", 1)[0]
                inside = card.split("the session's log, `", 1)[1].split("`", 1)[0]
                self.assertEqual(inside, "plan-run-local/demo/S0.jsonl")
                self.assertTrue((self.repo / ".git" / inside).is_file())
                self.assertNotIn(str(self.repo), text)  # the review lands in a pull request
                self.assertEqual(".plan/BLOCKED.md" in card, outcome == "stage-stopped")
                self.assertIn(f"  - Before you resume: {rr.BEFORE_RESUMING[outcome]}", card)
                self.assertRegex(card, r"(the|checks|failed) … \[shortened\]\"")
                self.assertEqual(rr.card_errors(text), [])
                subprocess.run(["git", "-C", str(self.repo), "checkout", "-q", "--", ".plan"], check=True)

    def test_a_watch_plan_writes_no_review(self):
        (self.repo / ".plan" / "PLAN.md").write_text(TO_END_PLAN.replace("`run: to-end` · ", ""), encoding="utf-8")
        _line, state = self.drive()
        self.assertNotIn("review", state)
        self.assertFalse((prl.state_dir(self.repo, "plan-demo") / rr.REVIEW_NAME).exists())


class CloseoutRunsByItself(LoopBase):
    plan = TO_END_PLAN
    ledger = FIXTURE_LEDGER

    def test_closeout_runs_once_after_the_final_review(self):
        order = []
        real_write = rr.write_atomic

        def wrote(path, text):
            if path.name == rr.REVIEW_NAME:
                order.append(text.splitlines()[2])
            real_write(path, text)

        with mock.patch.object(rr, "write_atomic", side_effect=wrote), \
                mock.patch.object(prl, "spawn_stage", wraps=prl.spawn_stage) as spawned:
            line, state = self.drive()
        prompts = [c.args[0][c.args[0].index("-p") + 1] for c in spawned.call_args_list]
        self.assertEqual(prompts.count(prl.CLOSE_PROMPT), 1)
        self.assertEqual(prompts[-1], prl.CLOSE_PROMPT)
        cmd = spawned.call_args_list[-1].args[0]
        self.assertIn("--allowedTools", cmd)
        self.assertEqual(cmd[cmd.index("--model") + 1], prl.closeout_stage()["model"])
        self.assertEqual(spawned.call_args_list[-1].args[2]["PSR_RUN_MARKER"], "closeout")
        for call in spawned.call_args_list:  # neither a stage nor closeout gets the GitHub login (#467)
            self.assertEqual(call.args[2]["GH_TOKEN"], prl.gh_proxy.DUMMY_LOGIN)
            self.assertIn("PSR_GH_BOX", call.args[2])
        self.assertEqual(order[-1], "RUN: stopped:plan-complete")
        self.assertEqual(order.count("RUN: stopped:plan-complete"), 1)
        self.assertEqual(state["closeout"]["exit_code"], 0)
        self.assertTrue((prl.state_dir(self.repo, "plan-demo") / "PLAN.md").is_file())
        self.assertIn("closeout ran", line)

    def test_a_stopped_run_starts_no_closeout(self):
        with mock.patch.object(prl, "spawn_stage", wraps=prl.spawn_stage) as spawned:
            _line, state = self.drive(BLOCK_S0)
        prompts = [c.args[0][c.args[0].index("-p") + 1] for c in spawned.call_args_list]
        self.assertNotIn(prl.CLOSE_PROMPT, prompts)
        self.assertNotIn("closeout", state)

    def test_the_hint_comes_from_plan_close(self):
        self.assertEqual((prl.closeout_stage()["model"], prl.closeout_stage()["effort"]), ("sonnet", "medium"))


class OneAskPerRepository(LoopBase):
    """A complete all-`auto` run over a plan with two other repositories."""
    plan = MULTI_PLAN
    ledger = FIXTURE_LEDGER

    def test_exactly_one_merge_ask_per_repository(self):
        with mock.patch.object(prl, "check_repos", return_value=[]):
            line, state = self.drive()
        self.assertEqual(line.count("STATUS:"), 1)
        self.assertEqual(state["line"], line)
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertIn("closeout ran with the plan's declared defaults", line)
        self.assertIn("one Merge? per repository (alpha, beta, home)", line)
        asks = state["final"]["asks"]
        self.assertEqual([a["repo"] for a in asks], ["alpha", "beta", "home"])
        self.assertTrue(all(a["header"] == "Merge?" for a in asks))
        self.assertTrue(all(a["answers"] == ["merge and post as listed", "don't merge"] for a in asks))
        self.assertEqual([a["final_merge"] for a in asks], ["squash-rule", "merge", "unchecked"])

    def test_queued_posts_go_with_their_repository_in_full(self):
        final = {"done": ["S0"], "blocked": [], "not_run": []}
        queue = [item("example/alpha#3", "Alpha text\nline two"), item("example/home#9", "Home text")]
        asks = rr.final_asks(final, MULTI_PLAN, queue)
        self.assertEqual(len(asks), 3)
        by = {a["repo"]: a["posts"] for a in asks}
        self.assertEqual([p["text"] for p in by["alpha"]], ["Alpha text\nline two"])
        self.assertEqual(by["beta"], [])
        self.assertEqual([p["text"] for p in by["home"]], ["Home text"])


class QueueExecutor(unittest.TestCase):
    """The queue lives in the driver's state folder, outside `.plan/`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.plan_dir, self.state = root / ".plan", root / ".git" / "plan-run-local" / "demo"
        self.plan_dir.mkdir()
        self.state.mkdir(parents=True)
        (self.plan_dir / "PLAN.md").write_text(MULTI_PLAN, encoding="utf-8")
        self.plan_text = MULTI_PLAN
        prl.append_queue(self.state / prl.QUEUE_FILE, [item("example/home#9", "Home text"),
                                                       item("example/alpha#3", "Alpha text")])
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def fake_run(self, argv, **kw):
        body = argv[argv.index("--body-file") + 1]
        self.calls.append((argv, Path(body).read_text(encoding="utf-8"), "PSR_RUN_MARKER" in kw["env"]))
        return subprocess.CompletedProcess(argv, 0, "ok", "")

    def test_queue_survives_closeout_and_posts_only_after_the_yes(self):
        shutil.rmtree(self.plan_dir)  # closeout deletes `.plan/`; the queue is elsewhere
        self.assertEqual(len(rr.load_jsonl(self.state / prl.QUEUE_FILE)), 2)
        with mock.patch.dict(os.environ, {"PSR_RUN_MARKER": "S2"}):
            held = rr.post_queue(self.state, self.plan_text, [], True, run=self.fake_run)
            self.assertEqual({r["status"] for r in held}, {"held: no merge yes"})
            dry = rr.post_queue(self.state, self.plan_text, ["home"], False, run=self.fake_run)
            self.assertEqual(self.calls, [])
            self.assertEqual([r["status"] for r in dry], ["would post", "held: no merge yes"])
            posted = rr.post_queue(self.state, self.plan_text, ["home"], True, run=self.fake_run)
        self.assertEqual([r["status"] for r in posted], ["posted", "held: no merge yes"])
        self.assertEqual(len(self.calls), 1)
        _argv, body, marked = self.calls[0]
        self.assertEqual(body, "Home text")
        self.assertFalse(marked, "the executor must post without the run marker")
        again = rr.post_queue(self.state, self.plan_text, ["home", "alpha"], True, run=self.fake_run)
        self.assertEqual([r["status"] for r in again], ["already posted", "posted"])
        self.assertEqual(len(self.calls), 2)

    def test_the_command_refuses_to_post_without_a_yes(self):
        plan = Path(self.tmp.name) / "PLAN.md"
        plan.write_text(self.plan_text, encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "run_review.py"), "post", "--state-dir",
                            str(self.state), "--plan", str(plan), "--confirm"], check=False,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("nothing is posted before a merge yes", r.stderr)

    def test_asks_command_reads_the_final_state(self):
        plan = Path(self.tmp.name) / "PLAN.md"
        plan.write_text(self.plan_text, encoding="utf-8")
        (self.state / "status.json").write_text(json.dumps(
            {"final": {"done": ["S0"], "blocked": [], "not_run": []}}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "run_review.py"), "asks", "--state-dir",
                            str(self.state), "--plan", str(plan)], check=False,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        asks = json.loads(r.stdout)["asks"]
        self.assertEqual([a["repo"] for a in asks], ["alpha", "beta", "home"])
        self.assertEqual(asks[2]["posts"][0]["text"], "Home text")


if __name__ == "__main__":
    unittest.main()

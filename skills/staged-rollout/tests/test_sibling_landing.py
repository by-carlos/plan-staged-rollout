"""Scripted check for landing a stage of another repository (#466, D-4).

Under `run: to-end` the local driver checks and merges the stage PRs of every
repository in the plan's `## Repositories`, each against its own frozen
critical list. Runs the driver end to end on the two-repository example plan:
S0 lives in `notify-client`, S1 and SF at home. `gh` is faked, and nothing is
merged for real.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -p 'test_sibling_landing*.py' -v
"""

import contextlib
import io
import json
import os
import re
import sys
import textwrap
import types
import unittest
from pathlib import Path
from unittest import mock

from test_plan_run_local import GIT_ENV, HUB, MULTI_FAKE, MultiRepoBase, prl, run_git

SLUG = "example.invalid/acme/notify-client"
PR = f"https://{SLUG}/pull/100"
BRANCH = f"plan-{HUB}-s0"

# S0's session: commits FAKE_FILES in its worktree, pushes its branch, records
# its PR (FAKE_PR) at home as `multi_repo.py record-pr` would, and leaves the
# merge to the driver. Every other stage is the shared fake's.
PUSH = 'subprocess.run(["git", "push", "-q", "origin", "HEAD"], check=True)'
# As a real session does when the driver published its review in between.
REPLAYED_PUSH = ('while subprocess.run(["git", "push", "-q", "origin", "HEAD"]).returncode: '
                 'subprocess.run(["git", "fetch", "-q", "origin"], check=True); '
                 'subprocess.run(["git", "rebase", "-q", "origin/plan-notify-hub"], check=True)')
assert MULTI_FAKE.count(PUSH) == 1
PR_FAKE = textwrap.dedent('''\
    import json, os, subprocess, sys
    args = sys.argv[1:]
    if args[args.index("-p") + 1].split()[1] == "0":
        with open(os.path.join(os.environ["FAKE_ARGV"], "S0.merges"), "w") as fh:
            fh.write(os.environ.get("PSR_DRIVER_MERGES", ""))
        def git(where, *a):
            subprocess.run(["git", "-C", where, *a], check=True, capture_output=True)
        tree = [args[i + 1] for i, a in enumerate(args) if a == "--add-dir"][-1]
        for name, text in json.loads(os.environ["FAKE_FILES"]).items():
            path = os.path.join(tree, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        git(tree, "add", "-A")
        git(tree, "commit", "-q", "-m", "S0 work")
        git(tree, "push", "-q", "origin", "HEAD")
        if os.environ.get("FAKE_PR"):
            path = os.path.join(".plan", "LEDGER.md")
            with open(path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            at = next(i for i, line in enumerate(lines) if line.startswith("| S0 | notify-client |"))
            lines[at] = "| S0 | notify-client | plan-notify-hub-s0 | " + os.environ["FAKE_PR"] + " |"
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\\n".join(lines) + "\\n")
            git(".", "commit", "-q", "-am", "S0 PR")
            git(".", "push", "-q", "origin", "HEAD")
        mode = args[args.index("--permission-mode") + 1]
        print(json.dumps({"type": "system", "subtype": "init", "session_id": "fake-S0",
                          "permissionMode": mode, "model": "claude-sonnet-5-5"}), flush=True)
        print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                          "result": "PR open", "session_id": "fake-S0"}), flush=True)
        raise SystemExit
    # A real session's preflight fast-forwards the clone first: the driver has published by now.
    subprocess.run(["git", "merge", "-q", "--ff-only", "origin/plan-notify-hub"], check=True)
''') + MULTI_FAKE.replace(PUSH, REPLAYED_PUSH)


class SiblingGh:
    """The client repository's `gh`: one open PR from S0's branch, its head
    the pushed tip. A call without `--repo` for that repository finds nothing."""

    def __init__(self, bare):
        self.bare, self.merges = bare, []

    def __call__(self, cmd, **kw):
        def answer(out, code=0):
            return types.SimpleNamespace(returncode=code, stdout=json.dumps(out), stderr="")
        what = cmd[1:3]
        if what == ["pr", "view"] and cmd[3].startswith("https://"):  # the state in a halt's text
            return answer({"state": "OPEN", "baseRefName": f"plan-{HUB}", "headRefName": BRANCH})
        if "--repo" not in cmd or cmd[cmd.index("--repo") + 1] != SLUG:
            return answer([], 0 if what == ["pr", "list"] else 1)
        if what == ["pr", "list"]:
            if cmd[cmd.index("--head") + 1] != BRANCH or cmd[cmd.index("--base") + 1] != f"plan-{HUB}":
                return answer([])
            tip = run_git(self.bare, "rev-parse", f"refs/heads/{BRANCH}")
            return answer([{"number": 100, "url": PR, "headRefOid": tip}])
        if what == ["pr", "view"]:
            return answer({"mergeStateStatus": "CLEAN", "statusCheckRollup": []})
        if what == ["pr", "merge"]:
            self.merges.append(cmd)
            return answer("")
        return answer("", 1)


class SiblingLanding(MultiRepoBase):
    """The home repository calls `src/` critical and the client `schema/`, so
    each result shows whose list was read."""

    def setUp(self):
        super().setUp()
        self.add_main(self.home, "src/")
        self.add_main(self.client, "schema/")
        text = (self.home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
        self.assertIn("`merge: manual`", text)
        self.set_plan(text.replace("`merge: manual`", "`run: to-end` · `merge: auto`"))
        self.fake.write_text(PR_FAKE, encoding="utf-8")
        real = prl.mr.repo_slug  # the plan's client URL is a local path here
        patch = mock.patch.object(prl.mr, "repo_slug",
                                  lambda url: tuple(SLUG.split("/")) if url == self.client_url else real(url))
        patch.start()
        self.addCleanup(patch.stop)

    def add_main(self, clone, critical):
        """Give a clone's origin a `main` whose CLAUDE.md names a critical path."""
        seed = self.top / f"seed-{clone.name}"
        run_git(clone, "worktree", "add", "-q", "--detach", str(seed))
        run_git(seed, "checkout", "-q", "--orphan", "seed")
        run_git(seed, "rm", "-rqf", ".")
        (seed / "CLAUDE.md").write_text(f"Critical: `{critical}` — read by others\n", encoding="utf-8")
        run_git(seed, "add", "CLAUDE.md")
        run_git(seed, "commit", "-q", "-m", "main")
        run_git(seed, "push", "-q", "origin", "HEAD:refs/heads/main")
        run_git(clone, "worktree", "remove", "--force", str(seed))
        run_git(clone, "branch", "-q", "-D", "seed")
        run_git(clone, "fetch", "-q", "origin")
        run_git(clone, "remote", "set-head", "origin", "main")

    def land(self, files, pr=PR, resume=None):
        config = self.top / "config"
        config.mkdir(exist_ok=True)
        env = {"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "", "CLAUDE_CONFIG_DIR": str(config),
               "CLAUDE_STAGE_MAX_PARALLEL": "8", "FAKE_ARGV": str(self.argv_dir),
               "FAKE_FILES": json.dumps(files), "FAKE_PR": pr,
               "FAKE_MODES": json.dumps({"SF": "silent"}), **GIT_ENV}  # SF ends the run before closeout
        with mock.patch.dict(os.environ, env):
            driver = prl.Driver(self.home, dict(os.environ),
                                launcher_argv=[sys.executable, str(self.fake)], grace_seconds=0)
            driver.stagger = driver.checks_settle = 0
            driver.free_memory = lambda: 64_000.0
            driver.run_cmd = self.gh = SiblingGh(self.client_url)
            driver.run(resume=resume)
        return prl.read_json(driver.status_path)

    def outcomes(self, state):
        return {s["id"]: s["outcome"] for s in state["stages"]}

    def blocker(self, state):
        found = [b for b in state["blockers"] if b["stage"] == "S0"]
        self.assertEqual(len(found), 1, state["blockers"])
        return found[0]

    def test_a_clean_sibling_stage_lands_in_its_own_repository(self):
        # `src/` is on the home repository's list only, so it does not hold a client stage.
        state = self.land({"src/payload.py": "SHAPE = {}\n"})
        self.assertEqual(self.outcomes(state)["S0"], "merged")
        tip = run_git(self.client_url, "rev-parse", f"refs/heads/{BRANCH}")
        self.assertEqual(self.gh.merges, [["gh", "pr", "merge", "100", "--repo", SLUG, "--squash",
                                           "--match-head-commit", tip]])
        self.assertIn(f"S0 merged by the driver into plan-{HUB} in notify-client: {PR}", self.events())
        self.assertEqual((self.argv_dir / "S0.merges").read_text(), "1")  # the session left the merge to it
        self.assertEqual(self.outcomes(state)["S1"], "done")  # what waits on it starts

    def test_a_sibling_stage_touching_its_own_critical_path_is_parked(self):
        state = self.land({"schema/payload.json": "{}\n"})
        self.assertEqual(self.outcomes(state), {"S0": "parked"})  # S1 waits on it
        self.assertEqual(self.gh.merges, [])
        parked = state["parked"][0]
        self.assertEqual((parked["id"], parked["path"], parked["pr"]), ("S0", "schema/payload.json", PR))
        self.assertIn("`schema/payload.json` matches `schema/`", self.blocker(state)["message"])

    def test_the_start_notice_names_each_repositorys_anchor(self):
        state = self.land({"src/payload.py": "x\n"})
        for clone in (self.home, self.client):
            self.assertIn(run_git(clone, "rev-parse", "origin/main")[:12], state["critical"]["notice"])

    def test_a_resume_keeps_the_anchor_of_the_runs_start(self):
        self.assertEqual(self.outcomes(self.land({"schema/payload.json": "{}\n"})), {"S0": "parked"})
        kept = prl.sibling_anchor(prl.state_dir(self.home, f"plan-{HUB}"), "notify-client")
        before = kept.read_text(encoding="utf-8")
        self.add_main_edit("nothing/")  # the client's list no longer names `schema/`
        state = self.land({"schema/other.json": "{}\n"}, resume="S0")
        self.assertEqual(kept.read_text(encoding="utf-8"), before)
        self.assertEqual((self.outcomes(state), self.gh.merges), ({"S0": "parked"}, []))

    def add_main_edit(self, pattern):
        tree = self.top / "edit"
        run_git(self.client, "worktree", "add", "-q", "--detach", str(tree), "origin/main")
        (tree / "CLAUDE.md").write_text(f"Critical: `{pattern}`\n", encoding="utf-8")
        run_git(tree, "commit", "-q", "-am", "edit")
        run_git(tree, "push", "-q", "origin", "HEAD:refs/heads/main")

    def test_an_artifact_on_the_siblings_list_is_unclear(self):
        stage = self.home / ".plan" / "stage-0-payload-type.md"
        text, n = re.subn(r"(?m)^## Artifacts$", "## Artifacts\n\n- `schema/payload.json` — the shape",
                          stage.read_text(encoding="utf-8"))
        self.assertEqual(n, 1)
        stage.write_text(text, encoding="utf-8")
        run_git(self.home, "commit", "-q", "-am", "artifact")
        run_git(self.home, "push", "-q", "origin", f"plan-{HUB}")
        state = self.land({})
        self.assertEqual([u["id"] for u in state["critical"]["unclear"]], ["S0"])
        self.assertEqual(state["stages"], [])

    # --- what cannot be read is a blocker, never landed ---

    def test_without_a_default_branch_the_stage_is_a_blocker_and_not_started(self):
        run_git(self.client, "remote", "set-head", "origin", "--delete")
        run_git(self.client, "config", "remote.origin.followRemoteHEAD", "never")  # newer git sets it on fetch
        run_git(self.client, "branch", "-m", "work")  # and no local main or master to fall back to
        state = self.land({"src/payload.py": "x\n"})
        blocker = self.blocker(state)
        self.assertEqual(blocker["status"], "critical-unread")
        self.assertIn("the critical list of notify-client could not be read", blocker["message"])
        self.assertIn("S0 (the critical list of notify-client could not be read", state["critical"]["notice"])
        self.assertEqual((state["stages"], self.gh.merges), ([], []))  # S1 waits on S0

    def test_next_leaves_a_stage_without_a_list_for_a_person(self):
        self.client.rename(self.top / "elsewhere")  # a run stops on this before any stage (`repo-check`)
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.top / "config")}), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            prl.main(["next", "--repo", str(self.home)])
        data = json.loads(out.getvalue())
        self.assertEqual(data["runnable"], [])
        self.assertIn("no clone at", data["gated"][0]["unclear"])

    def test_a_pr_the_ledger_does_not_name_is_not_merged(self):
        for pr, why in (("", "the ledger records no PR for it in notify-client"),
                        (PR.replace("100", "7"), "but the ledger records")):
            with self.subTest(pr=pr):
                state = self.land({"src/payload.py": f"{pr}\n"}, pr=pr, resume="S0")
                self.assertEqual(self.gh.merges, [])
                self.assertEqual(self.outcomes(state), {"S0": "stage-stopped"})
                self.assertIn(why, self.blocker(state)["message"])

    def test_an_anchor_lost_mid_run_lands_nothing(self):
        real = prl.Driver.landing

        def lose(driver, sid, record):
            at = real(driver, sid, record)
            Path(at["anchor"]).unlink()
            return at
        with mock.patch.object(prl.Driver, "landing", lose):
            state = self.land({"src/payload.py": "x\n"})
        self.assertEqual(self.gh.merges, [])
        self.assertIn("the diff check could not run", self.blocker(state)["message"])


if __name__ == "__main__":
    unittest.main()

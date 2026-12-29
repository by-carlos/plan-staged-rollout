"""Scripted check for `scripts/plan_run_local.py`, the local stage driver.

Covers the readings the driver acts on -- the stage index, the ledger and
BLOCKED.md -- runnable-stage selection by gate and dependencies, the model
and effort flags, the settings, the opening-line check, the outcome of a
finished stage, and the driver loop end to end against a fake launcher in a
throwaway git clone, for each exit status a person acts on.

Run from the repo root:
    python -m unittest discover -s skills/staged-rollout/tests -v
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prl = load("plan_run_local")

PLAN = """\
# Demo — plan

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate |
|---|---|---|---|---|---|---|---|
| S0 Core | `stage-0-core.md` | — | direct | inline | opus | high | auto |
| S1 CLI | `stage-1-cli.md` | S0 | direct | inline | sonnet | med | local |
| S2 Page | `stage-2-page.md` | S0 | direct | inline | sonnet | low | human |
| SF Plan review | `stage-f-review.md` | S1, S2 | direct | inline | opus | high | auto |

Plan flags: `merge: auto` · `plan-dir: delete`
"""

LEDGER = """\
# Demo — build ledger

## Status

| Stage | Status | Verified | Date | Result |
|---|---|---|---|---|
| S0 Core | {S0} | — | — | — |
| S1 CLI | {S1} | — | — | — |
| S2 Page | {S2} | — | — | — |
| SF Plan review | {SF} | — | — | — |

## Notes
"""


def ledger(**rows):
    statuses = {"S0": "todo", "S1": "todo", "S2": "todo", "SF": "todo", **rows}
    return prl.parse_ledger(LEDGER.format(**statuses))


# Four stages that can run side by side once S0 is done, one that waits on
# S1, and two `live` stages that are runnable together but never fired.
WIDE_IDS = ("S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "SF")
WIDE_PLAN = """\
# Wide — plan

## Stage index & dependencies

| Stage | File | Depends | mode | exec | model | effort | gate |
|---|---|---|---|---|---|---|---|
| S0 Core | `stage-0-core.md` | — | direct | inline | opus | high | auto |
| S1 Alpha | `stage-1-alpha.md` | S0 | direct | inline | sonnet | low | auto |
| S2 Beta | `stage-2-beta.md` | S0 | direct | inline | sonnet | low | auto |
| S3 Gamma | `stage-3-gamma.md` | S0 | direct | inline | sonnet | low | local |
| S4 Delta | `stage-4-delta.md` | S0 | direct | inline | sonnet | low | auto |
| S5 After alpha | `stage-5-after.md` | S1 | direct | inline | sonnet | low | auto |
| S6 Cutover | `stage-6-cutover.md` | S0 | direct | inline | opus | high | live |
| S7 Switch | `stage-7-switch.md` | S0 | direct | inline | opus | high | live |
| SF Plan review | `stage-f-review.md` | S1, S2, S3, S4, S5, S6, S7 | direct | inline | opus | high | auto |

Plan flags: `merge: auto` · `plan-dir: delete`
"""


def wide_ledger(**rows):
    statuses = {sid: "todo" for sid in WIDE_IDS}
    statuses.update({"S0": "done", **rows})
    lines = "\n".join(f"| {sid} Stage | {statuses[sid]} | — | — | — |" for sid in WIDE_IDS)
    return ("# Wide — build ledger\n\n## Status\n\n| Stage | Status | Verified | Date | Result |\n"
            f"|---|---|---|---|---|\n{lines}\n\n## Notes\n")


class Readings(unittest.TestCase):
    def test_index_reads_model_effort_gate_and_depends(self):
        stages = prl.parse_index(PLAN)
        self.assertEqual([s["id"] for s in stages], ["S0", "S1", "S2", "SF"])
        self.assertEqual(stages[1], {"id": "S1", "name": "S1 CLI", "depends": ["S0"],
                                     "model": "sonnet", "effort": "med", "gate": "local"})
        self.assertEqual(stages[3]["depends"], ["S1", "S2"])

    def test_absent_gate_column_reads_as_auto(self):
        text = PLAN.replace(" gate |", "").replace("|---|---|---|---|---|---|---|---|",
                                                   "|---|---|---|---|---|---|---|")
        text = "\n".join(l.rsplit(" |", 2)[0] + " |" if l.startswith("| S") else l
                         for l in text.splitlines())
        self.assertEqual({s["gate"] for s in prl.parse_index(text)}, {"auto"})

    def test_index_without_section_is_refused(self):
        with self.assertRaises(prl.PlanError):
            prl.parse_index("# nothing here\n")

    def test_ledger_and_blocked(self):
        rows = ledger(S0="done", S1="`doing`")
        self.assertEqual(rows["S0"]["status"], "done")
        self.assertEqual(rows["S1"]["status"], "doing")
        blocked = prl.parse_blocked("# Blocked\n\n### S1 CLI\n\nNeeds the API key rotated.\n\n### S2\n")
        self.assertEqual(blocked, {"S1": "Needs the API key rotated.", "S2": ""})

    def test_stage_arg(self):
        self.assertEqual([prl.stage_arg(s) for s in ("S0", "S12", "S3a", "SF")],
                         ["0", "12", "3a", "f"])


class Selection(unittest.TestCase):
    def setUp(self):
        self.stages = prl.parse_index(PLAN)

    def test_first_stage_has_no_dependencies(self):
        pick = prl.select(self.stages, ledger())
        self.assertEqual(pick["stage"]["id"], "S0")
        self.assertFalse(pick["complete"])

    def test_local_gate_is_fired_human_is_gated(self):
        pick = prl.select(self.stages, ledger(S0="done"))
        self.assertEqual(pick["stage"]["id"], "S1")
        self.assertEqual(pick["gated"], [{"id": "S2", "gate": "human", "known": True}])

    def test_unknown_gate_is_gated_and_flagged(self):
        stages = prl.parse_index(PLAN.replace("| low | human |", "| low | nightly |"))
        pick = prl.select(stages, ledger(S0="done", S1="done"))
        self.assertIsNone(pick["stage"])
        self.assertEqual(pick["gated"], [{"id": "S2", "gate": "nightly", "known": False}])

    def test_unsettled_dependency_is_not_runnable(self):
        pick = prl.select(self.stages, ledger(S0="done", S1="blocked", S2="skipped"))
        self.assertIsNone(pick["stage"])
        self.assertEqual(pick["waiting"], [{"id": "S1", "status": "blocked"}])

    def test_skipped_counts_as_settled(self):
        pick = prl.select(self.stages, ledger(S0="done", S1="done", S2="skipped"))
        self.assertEqual(pick["stage"]["id"], "SF")

    def test_complete(self):
        pick = prl.select(self.stages, ledger(S0="done", S1="done", S2="skipped", SF="done"))
        self.assertTrue(pick["complete"])
        self.assertIsNone(pick["stage"])

    def test_blocked_section_holds_a_todo_row(self):
        pick = prl.select(self.stages, ledger(), {"S0": "Waiting on the vendor."})
        self.assertIsNone(pick["stage"])
        self.assertEqual(pick["waiting"], [{"id": "S0", "status": "blocked"}])

    def test_blocked_section_on_a_done_row_is_ignored(self):
        pick = prl.select(self.stages, ledger(S0="done"), {"S0": ""})
        self.assertEqual(pick["stage"]["id"], "S1")

    def test_missing_ledger_row_reads_as_todo(self):
        self.assertEqual(prl.select(self.stages, {})["stage"]["id"], "S0")


class ParallelSelection(unittest.TestCase):
    def setUp(self):
        self.stages = {s["id"]: s for s in prl.parse_index(WIDE_PLAN)}
        self.index = list(self.stages.values())

    def pick(self, **rows):
        return prl.select(self.index, prl.parse_ledger(wide_ledger(**rows)))

    def test_the_whole_runnable_set_in_index_order(self):
        pick = self.pick()
        self.assertEqual([s["id"] for s in pick["runnable"]], ["S1", "S2", "S3", "S4"])
        self.assertEqual(pick["stage"]["id"], "S1")
        self.assertEqual([g["id"] for g in pick["gated"]], ["S6", "S7"])

    def test_a_stage_joins_the_set_when_its_dependency_is_done(self):
        self.assertNotIn("S5", [s["id"] for s in self.pick()["runnable"]])
        self.assertEqual([s["id"] for s in self.pick(S1="done")["runnable"]], ["S2", "S3", "S4", "S5"])

    def test_nothing_runnable_leaves_an_empty_set(self):
        pick = self.pick(S0="doing")
        self.assertEqual((pick["runnable"], pick["stage"]), ([], None))

    def test_next_to_start_skips_running_stages_and_their_dependents(self):
        s = self.stages
        self.assertEqual(prl.next_to_start([s["S1"], s["S5"], s["S2"]], [s["S1"]])["id"], "S2")
        self.assertIsNone(prl.next_to_start([s["S5"]], [s["S1"]]))
        self.assertEqual(prl.next_to_start([s["S5"]], [s["S2"]])["id"], "S5")

    def test_never_two_live_stages_at_once(self):
        s = self.stages
        self.assertIsNone(prl.next_to_start([s["S7"]], [s["S6"]]))
        self.assertEqual(prl.next_to_start([s["S7"], s["S2"]], [s["S6"]])["id"], "S2")
        self.assertEqual(prl.next_to_start([s["S7"]], [s["S2"]])["id"], "S7")


class Flags(unittest.TestCase):
    def test_effort_mapping(self):
        self.assertEqual(prl.effort_flag("med"), "medium")
        self.assertEqual(prl.effort_flag("high"), "high")
        self.assertEqual(prl.effort_flag(""), "")
        with self.assertRaises(prl.PlanError):
            prl.effort_flag("extreme")

    def test_settings_defaults(self):
        with mock.patch.object(prl.os, "cpu_count", lambda: 4):
            conf = prl.settings({})
        self.assertEqual(conf, {"launcher": "claude", "mode": "auto", "idle_seconds": 900.0,
                                "max_wait_seconds": 21600.0, "budget": "", "scrub": False,
                                "max_parallel": 2, "max_parallel_from": "half of 4 cores"})
        self.assertEqual(prl.settings({"CLAUDE_STAGE_MAX_WAIT_HOURS": "0"})["max_wait_seconds"], 0)
        self.assertTrue(prl.settings({"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"})["scrub"])
        self.assertFalse(prl.settings({"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "0"})["scrub"])

    def test_settings_refuse_bypass_and_bad_numbers(self):
        for env in ({"CLAUDE_STAGE_PERMISSION_MODE": "bypassPermissions"},
                    {"CLAUDE_STAGE_PERMISSION_MODE": "plan"},
                    {"CLAUDE_STAGE_IDLE_MINUTES": "0"},
                    {"CLAUDE_STAGE_MAX_WAIT_HOURS": "-1"},
                    {"CLAUDE_STAGE_MAX_BUDGET_USD": "lots"}):
            with self.assertRaises(prl.PlanError, msg=env):
                prl.settings(env)

    def test_stage_command(self):
        stage = prl.parse_index(PLAN)[1]
        conf = prl.settings({"CLAUDE_STAGE_MAX_BUDGET_USD": "5"})
        cmd = prl.stage_command(["claude"], stage, conf)
        self.assertEqual(cmd, [
            "claude", "-p", "/plan-staged-rollout:stage-run 1 --unattended --runner local",
            "--model", "sonnet", "--effort", "medium",
            "--output-format", "stream-json", "--verbose",
            "--permission-prompts", "none", "--permission-mode", "auto",
            "--max-budget-usd", "5"])

    def test_stage_command_names_the_session(self):
        conf = {**prl.settings({}), "slug": "demo"}
        stage = {"id": "S3", "name": "`Wire` it", "model": "", "effort": "", "gate": "auto"}
        cmd = prl.stage_command(["claude"], stage, conf)
        self.assertEqual(cmd[cmd.index("-n") + 1], "demo S3: Wire it")
        cmd = prl.stage_command(["claude"], {**stage, "id": "closeout", "name": "closeout"}, conf)
        self.assertEqual(cmd[cmd.index("-n") + 1], "demo: closing")

    def test_stage_without_model_or_effort_omits_the_flags(self):
        stage = {"id": "SF", "model": "", "effort": "", "gate": "auto"}
        cmd = prl.stage_command(["claude"], stage, prl.settings({}))
        self.assertNotIn("--model", cmd)
        self.assertNotIn("--effort", cmd)
        self.assertIn("/plan-staged-rollout:stage-run f --unattended --runner local", cmd)

    def test_version(self):
        self.assertEqual(prl.parse_version("2.1.268 (Claude Code)"), (2, 1, 268))
        self.assertIsNone(prl.parse_version("unknown"))


class InitCheck(unittest.TestCase):
    stage = {"id": "S1", "model": "sonnet", "effort": "med", "gate": "auto"}

    def test_match(self):
        init = {"permissionMode": "auto", "model": "claude-sonnet-5-5", "effort": "medium"}
        self.assertEqual(prl.check_init(init, self.stage, prl.settings({})), [])

    def test_auto_mode_disabled_falls_back_to_manual(self):
        init = {"permissionMode": "default", "model": "claude-sonnet-5-5", "effort": "medium"}
        problems = prl.check_init(init, self.stage, prl.settings({}))
        self.assertEqual(len(problems), 1)
        self.assertIn("auto mode is unavailable", problems[0])

    def test_manual_opt_in_accepts_default(self):
        init = {"permissionMode": "default", "model": "claude-sonnet-5-5"}
        conf = prl.settings({"CLAUDE_STAGE_PERMISSION_MODE": "manual"})
        self.assertEqual(prl.check_init(init, self.stage, conf), [])

    def test_model_and_effort_mismatch(self):
        init = {"permissionMode": "auto", "model": "claude-haiku-5-5", "effort": "low"}
        problems = prl.check_init(init, self.stage, prl.settings({}))
        self.assertEqual(len(problems), 2)

    def test_unreported_effort_is_not_a_mismatch(self):
        init = {"permissionMode": "auto", "model": "claude-sonnet-5-5"}
        self.assertEqual(prl.check_init(init, self.stage, prl.settings({})), [])


class Outcome(unittest.TestCase):
    def test_matrix(self):
        cases = [
            (("todo", "done", False, False), "done"),
            (("todo", "skipped", False, False), "done"),
            (("todo", "blocked", False, False), "stage-blocked"),
            (("todo", "doing", True, False), "stage-blocked"),
            (("todo", "doing", False, False), "stage-stopped"),
            (("todo", "todo", False, False), "stage-dead"),
            (("todo", "doing", False, True), "stage-dead"),
            (("doing", "doing", False, False), "stage-dead"),
            (("doing", "done", False, False), "done"),
            (("todo", "todo", False, False, True), "stage-stopped"),
            (("todo", "todo", False, True, True), "stage-dead"),
            # ended on the usage limit: whatever the row, unless it finished or blocked
            (("todo", "todo", False, False, False, True), "stage-limited"),
            (("todo", "doing", False, False, True, True), "stage-limited"),
            (("todo", "todo", False, True, False, True), "stage-limited"),
            (("todo", "done", False, False, False, True), "done"),
            (("todo", "doing", True, False, False, True), "stage-blocked"),
            # ended with a background command running: whatever the row, unless one of the above
            (("todo", "todo", False, False, False, False, True), "stage-background"),
            (("todo", "todo", False, False, True, False, True), "stage-background"),
            (("todo", "doing", False, False, False, False, True), "stage-background"),
            (("todo", "todo", False, True, False, False, True), "stage-background"),
            (("todo", "done", False, False, False, False, True), "done"),
            (("todo", "blocked", False, False, False, False, True), "stage-blocked"),
            (("todo", "todo", False, False, False, True, True), "stage-limited"),
        ]
        for args, want in cases:
            self.assertEqual(prl.outcome(*args), want, args)


def bash_call(call, command, **extra):
    return {"type": "assistant", "parent_tool_use_id": extra.pop("parent", None), "message": {"content": [
        {"type": "tool_use", "id": call, "name": "Bash", "input": {"command": command, **extra}}]}}


def task(subtype, call, **extra):
    return {"type": "system", "subtype": subtype, "task_id": "b-" + call, "tool_use_id": call, **extra}


RESULT = {"type": "result", "subtype": "success", "stop_reason": "end_turn", "result": "I'll wait"}


class Background(unittest.TestCase):
    """The events are shaped like those in real stage logs (CLI 2.1.337 to 2.1.353)."""

    def left(self, *events):
        seen = prl.BackgroundCommands()
        for event in events:
            seen.read(event)
        return seen.left

    def test_a_command_still_running_at_the_last_result_is_left(self):
        started = [bash_call("t1", "pytest -q", run_in_background=True), task("task_started", "t1")]
        self.assertEqual(self.left(*started, RESULT), ["pytest -q"])
        # stopped by the CLI as it exits: the session still never saw the outcome
        self.assertEqual(self.left(*started, RESULT, task("task_notification", "t1", status="stopped")),
                         ["pytest -q"])

    def test_a_command_that_reported_before_the_result_is_not(self):
        for status in ("completed", "failed", "stopped"):
            self.assertEqual(self.left(bash_call("t1", "pytest -q", run_in_background=True), task("task_started", "t1"),
                                       task("task_notification", "t1", status=status), RESULT), [], status)

    def test_a_later_turn_clears_what_an_earlier_one_left(self):
        woken = [bash_call("t1", "gh pr checks 7 --watch", run_in_background=True), task("task_started", "t1"), RESULT,
                 task("task_notification", "t1", status="completed"),
                 {"type": "assistant", "message": {"content": [{"type": "text", "text": "green"}]}}]
        self.assertEqual(self.left(*woken), [])
        self.assertEqual(self.left(*woken, RESULT), [])

    def test_a_foreground_command_moved_to_the_background_counts(self):
        moved = [bash_call("t1", "make test"), task("task_started", "t1", is_backgrounded=False),
                 {"type": "system", "subtype": "task_updated", "task_id": "b-t1", "patch": {"is_backgrounded": True}}]
        self.assertEqual(self.left(*moved, RESULT), ["make test"])
        self.assertEqual(self.left(bash_call("t1", "make test"), task("task_started", "t1"), RESULT), [])

    def test_a_refused_call_and_a_subagents_call_do_not_count(self):
        refused = {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "denied"}]}}
        self.assertEqual(self.left(bash_call("t1", "sleep 900", run_in_background=True), refused, RESULT), [])
        self.assertEqual(self.left(bash_call("t1", "pytest", run_in_background=True, parent="a1"), RESULT), [])

    def test_the_command_is_named_on_one_short_line(self):
        text = prl.pending_text(["cd x &&\n  pytest -q", "y" * 500])
        self.assertTrue(text.startswith("`cd x && pytest -q`, `yyy"), text)
        self.assertLess(len(text), 250)


# The line a real `claude -p` (2.1.302) printed while the weekly limit was at 91%.
PROBE = {"type": "rate_limit_event", "rate_limit_info": {
    "status": "allowed_warning", "resetsAt": 1795518000, "rateLimitType": "seven_day", "utilization": 0.91,
    "overageStatus": "rejected", "isUsingOverage": False, "surpassedThreshold": 0.75,
    "unifiedWindows": {"five_hour": {"utilization": 0.64, "resetsAt": 1795449600},
                       "seven_day": {"utilization": 0.91, "resetsAt": 1795518000}}},
    "session_id": "a7ee2f2b"}
# The limit message an SDK session (2.1.302) wrote to its transcript.
HIT = {"type": "assistant", "error": "rate_limit", "isApiErrorMessage": True, "apiErrorStatus": 429,
       "apiError": "usage_limit_reached",
       "apiErrorParams": {"rate_limit_info": {"status": "rejected", "resetsAt": 1794228600,
                                              "rateLimitType": "five_hour", "isUsingOverage": False}},
       "message": {"content": [{"type": "text", "text": "You've hit your session limit · resets 1:50am"}]}}


class UsageReadings(unittest.TestCase):
    def test_both_windows_from_a_real_line(self):
        self.assertEqual(prl.windows_in(PROBE), {"five_hour": {"percent": 64.0, "resets_at": 1795449600.0},
                                                 "weekly": {"percent": 91.0, "resets_at": 1795518000.0}})

    def test_a_window_at_the_top_level(self):
        event = {"type": "rate_limit_event", "rate_limit_info": {
            "status": "allowed", "rateLimitType": "five_hour", "utilization": 0.2, "resetsAt": 100}}
        self.assertEqual(prl.windows_in(event), {"five_hour": {"percent": 20.0, "resets_at": 100.0}})
        weekly = {"type": "rate_limit_event", "rate_limit_info": {
            "status": "allowed", "rateLimitType": "seven_day", "utilization": 0.2, "resetsAt": 100}}
        self.assertEqual(prl.windows_in(weekly), {"weekly": {"percent": 20.0, "resets_at": 100.0}})

    def test_no_window(self):
        for event in ({"type": "result"}, {"type": "rate_limit_event"}, "text"):
            self.assertEqual(prl.windows_in(event), {}, event)

    def test_both_windows_are_read_and_a_bad_one_is_ignored(self):
        event = {"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": {
            "five_hour": {"utilization": "x"}, "seven_day": {"utilization": 0.41, "resetsAt": 500}}}}
        self.assertEqual(prl.windows_in(event), {"weekly": {"percent": 41.0, "resets_at": 500.0}})

    def test_limit_hit_signs(self):
        rejected = {"type": "rate_limit_event", "rate_limit_info": {
            "status": "rejected", "resetsAt": 500, "rateLimitType": "five_hour", "isUsingOverage": False}}
        self.assertEqual(prl.limit_hit(rejected), {"resets_at": 500.0, "type": "five_hour"})
        self.assertEqual(prl.limit_hit(HIT), {"resets_at": 1794228600.0, "type": "five_hour"})
        bare = {"type": "assistant", "error": "rate_limit", "message": {"content": []}}
        self.assertEqual(prl.limit_hit(bare), {"resets_at": None, "type": None})

    def test_not_a_limit_hit(self):
        overage = {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "isUsingOverage": True}}
        for event in (PROBE, overage, {"type": "assistant", "message": {}},
                      {"type": "assistant", "error": "overloaded"}):
            self.assertIsNone(prl.limit_hit(event), event)

    def test_transcript_limit(self):
        with tempfile.TemporaryDirectory() as config:
            folder = Path(config) / "projects" / "C--repo"
            folder.mkdir(parents=True)
            (folder / "abc-123.jsonl").write_text(
                json.dumps({"type": "user"}) + "\n" + json.dumps(HIT) + "\n", encoding="utf-8")
            env = {"CLAUDE_CONFIG_DIR": config}
            self.assertEqual(prl.transcript_limit("abc-123", env)["resets_at"], 1794228600.0)
            self.assertIsNone(prl.transcript_limit("other", env))
            self.assertIsNone(prl.transcript_limit("../x", env))
            self.assertIsNone(prl.transcript_limit(None, env))

    def test_transcript_limit_skips_hits_from_before_a_continued_sessions_start(self):
        def hit(stamp, reset):
            return json.dumps({"type": "assistant", "error": "rate_limit", "timestamp": stamp,
                               "apiErrorParams": {"rate_limit_info": {"resetsAt": reset}}}) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            kept = Path(tmp) / "projects" / "p" / "abc.jsonl"
            kept.parent.mkdir(parents=True)
            env, start = {"CLAUDE_CONFIG_DIR": tmp}, 1_800_000_000.0  # 2027-01-15T08:00:00Z
            kept.write_text(hit("2027-01-15T03:00:00.000Z", 1), encoding="utf-8")
            self.assertEqual(prl.transcript_limit("abc", env)["resets_at"], 1.0)
            self.assertIsNone(prl.transcript_limit("abc", env, since=start))
            with kept.open("a", encoding="utf-8") as fh:
                fh.write(hit("2027-01-15T09:00:00.000Z", 2))
            self.assertEqual(prl.transcript_limit("abc", env, since=start)["resets_at"], 2.0)


class UsageGate(unittest.TestCase):
    def test_jump(self):
        a = {"percent": 40.0, "resets_at": 1000.0}
        self.assertEqual(prl.stage_jump(a, {"percent": 52.5, "resets_at": 1000.0}), 12.5)
        # the desktop app's reset carries milliseconds
        self.assertEqual(prl.stage_jump({"percent": 40.0, "resets_at": 1000.885},
                                        {"percent": 41.0, "resets_at": 1000.0}), 1.0)

    def test_jump_across_a_reset_is_discarded(self):
        a = {"percent": 80.0, "resets_at": 1000.0}
        self.assertIsNone(prl.stage_jump(a, {"percent": 5.0, "resets_at": 19000.0}))
        self.assertIsNone(prl.stage_jump(a, {"percent": 85.0, "resets_at": 19000.0}))
        self.assertIsNone(prl.stage_jump(None, a))
        self.assertIsNone(prl.stage_jump({"percent": 0.0, "resets_at": None}, a))
        self.assertIsNone(prl.stage_jump(a, {"percent": 70.0, "resets_at": 1000.0}))

    # Three overlapping stages, from a real run: D starts at 0%, E at 3, F at 6,
    # F ends at 43, D at 47, E at 60. Each reading arrives with the stages in
    # flight just before the start or end it marks.
    OVERLAP = [(0.0, [], "+D"), (3.0, ["D"], "+E"), (6.0, ["D", "E"], "+F"),
               (43.0, ["D", "E", "F"], "-F"), (47.0, ["D", "E"], "-D"), (60.0, ["E"], "-E")]

    def replay(self, steps, reset=1000.0):
        shares, before = {}, None
        for percent, in_flight, _ in steps:
            after = {"percent": percent, "resets_at": reset}
            prl.share_out(shares, in_flight, "five_hour", before, after)
            before = after
        return {sid: totals["five_hour"] for sid, totals in shares.items()}

    def test_stages_side_by_side_split_each_change(self):
        totals = self.replay(self.OVERLAP)
        self.assertAlmostEqual(sum(totals.values()), 60.0)
        at = {mark: percent for percent, _, mark in self.OVERLAP}
        old = {sid: prl.stage_jump({"percent": at["+" + sid], "resets_at": 1000.0},
                                   {"percent": at["-" + sid], "resets_at": 1000.0}) for sid in "DEF"}
        self.assertEqual(old, {"D": 47.0, "E": 57.0, "F": 37.0})  # what the whole-window change charged
        for sid in "DEF":
            self.assertLess(totals[sid], old[sid], sid)
        self.assertAlmostEqual(totals["D"], 3 + 1.5 + 37 / 3 + 2)
        self.assertAlmostEqual(totals["E"], 1.5 + 37 / 3 + 2 + 13)
        self.assertAlmostEqual(totals["F"], 37 / 3)

    def test_a_stage_alone_keeps_its_full_jump(self):
        totals = self.replay([(20.0, [], "+D"), (25.0, ["D"], ""), (32.5, ["D"], "-D")])
        self.assertEqual(totals, {"D": 12.5})

    def test_a_change_across_a_reset_is_not_shared(self):
        shares = {}
        prl.share_out(shares, ["D", "E"], "five_hour", {"percent": 80.0, "resets_at": 1000.0},
                      {"percent": 5.0, "resets_at": 19000.0})
        prl.share_out(shares, ["D"], "five_hour", None, {"percent": 5.0, "resets_at": 19000.0})
        self.assertEqual(shares, {})
        prl.share_out(shares, ["D", "E"], "five_hour", {"percent": 5.0, "resets_at": 19000.0},
                      {"percent": 9.0, "resets_at": 19000.0})
        self.assertEqual(shares, {"D": {"five_hour": 2.0}, "E": {"five_hour": 2.0}})

    def test_seed_reading(self):
        self.assertIsNone(prl.seed_reading(None, None))
        seeded = prl.seed_reading(62, "2026-11-23T16:00:00.885Z")
        self.assertEqual(seeded["percent"], 62.0)
        self.assertAlmostEqual(seeded["resets_at"], 1795449600.885, places=3)
        self.assertEqual(prl.seed_reading(5, "1795449600")["resets_at"], 1795449600.0)
        for args in ((62, None), (None, "1"), (101, "1"), (5, "tomorrow")):
            with self.assertRaises(prl.PlanError, msg=args):
                prl.seed_reading(*args)
        weekly = ("--usage-weekly-percent", "--usage-weekly-resets-at")
        with self.assertRaises(prl.PlanError) as caught:
            prl.seed_reading(93, None, weekly)
        self.assertIn("--usage-weekly-percent and --usage-weekly-resets-at", str(caught.exception))

    def test_load_names_branch_and_root_rule_when_plan_is_nested(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            nested = repo / "docs" / ".plan"
            nested.mkdir(parents=True)
            (nested / "PLAN.md").write_text("# Plan\n", encoding="utf-8")
            with self.assertRaises(prl.PlanError) as caught:
                prl.PlanSource(repo, "plan-demo").load()
        message = str(caught.exception)
        self.assertIn("plan-demo", message)
        self.assertIn("repo root", message)
        self.assertIn("not supported", message)

    def test_gate_line(self):
        readings = {"five_hour": {"percent": 62.0, "resets_at": 1795449600.0},
                    "weekly": {"percent": 40.0, "resets_at": 1795518000.0}}
        line = prl.gate_line("S1", readings, {"five_hour": None, "weekly": 2.0}, [])
        self.assertIn("62% of the 5-hour limit used, resets 2026-11-23 16:00 UTC", line)
        self.assertIn("40% of the weekly limit used", line)
        self.assertTrue(line.endswith("S1 starts"))
        held = prl.gate_line("S1", readings, {"five_hour": 40.0, "weekly": 2.0}, ["five_hour"])
        self.assertTrue(held.endswith("S1 waits for the reset (5-hour)"), held)
        self.assertIn("no 5-hour reading yet", prl.gate_line("S0", {}, {}, []))


class RampUp(unittest.TestCase):
    def test_the_starting_count(self):
        self.assertEqual(prl.START_AT_ONCE, 2)

    def test_ramp_line(self):
        readings = {"five_hour": {"percent": 50.0, "resets_at": 1_800_003_600.0}}
        line = prl.ramp_line("S3", readings, {"five_hour": [10.0, 10.0, 10.0]}, ["S1", "S2"], True)
        self.assertIn("2 in flight (S1, S2)", line)
        self.assertIn("5-hour 50 + 10 + 10 + 10 = 80% against 90%", line)
        self.assertTrue(line.endswith("S3 starts beside them"))
        line = prl.ramp_line("S3", {}, {}, ["S1", "S2"], False)
        self.assertIn("no stage measured yet, so at most 2 at once", line)
        self.assertTrue(line.endswith("S3 waits for a stage to end"))


class RoomCheck(unittest.TestCase):
    need = prl.STAGE_SESSION_MB * prl.MEMORY_MARGIN

    def test_the_first_stage_is_never_held(self):
        self.assertTrue(prl.room_allows(0.0, 0, 1))
        self.assertTrue(prl.room_allows(None, 0, 1))

    def test_hold_arithmetic(self):
        self.assertTrue(prl.room_allows(self.need, 1, 4))         # exactly enough
        self.assertFalse(prl.room_allows(self.need - 1, 1, 4))
        self.assertTrue(prl.room_allows(self.need * 10, 3, 4))

    def test_the_cap(self):
        self.assertFalse(prl.room_allows(1e9, 4, 4))
        self.assertFalse(prl.room_allows(1e9, 1, 1))
        self.assertTrue(prl.room_allows(1e9, 3, 4))

    def test_unreadable_memory_leaves_the_cap_alone(self):
        self.assertTrue(prl.room_allows(None, 1, 2))
        self.assertFalse(prl.room_allows(None, 2, 2))

    def test_default_cap_is_half_the_cores(self):
        self.assertEqual([prl.default_parallel(n) for n in (None, 1, 2, 3, 4, 16)], [1, 1, 1, 1, 2, 8])

    def test_room_line(self):
        line = prl.room_line("S3", 5000.0, ["S1", "S2"], 4, "half of 8 cores", True)
        self.assertIn("2 in flight (S1, S2); at most 4 at once (half of 8 cores); 5,000 MB free against", line)
        self.assertTrue(line.endswith("S3 starts beside them"))
        line = prl.room_line("S3", None, ["S1", "S2"], 2, "CLAUDE_STAGE_MAX_PARALLEL", False)
        self.assertIn("free memory could not be read, so the cap alone decides", line)
        self.assertIn("S3 is held for resources (the cap is reached)", line)
        self.assertIn("never held", prl.room_line("S1", 10.0, [], 1, "x", True))

    def test_meminfo(self):
        text = "MemTotal:       16303428 kB\nMemFree:         1042384 kB\nMemAvailable:    8388608 kB\n"
        self.assertEqual(prl.parse_meminfo(text), 8192.0)
        self.assertIsNone(prl.parse_meminfo("MemTotal: 1 kB\nMemFree: 1 kB\n"))

    def test_vm_stat(self):
        text = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
                "Pages free:                               32768.\n"
                "Pages active:                            500000.\n"
                "Pages inactive:                           16384.\n"
                "Pages speculative:                        16384.\n")
        self.assertEqual(prl.parse_vm_stat(text), 1024.0)
        self.assertIsNone(prl.parse_vm_stat("no statistics"))

    def test_an_unreadable_platform_reads_none(self):
        with mock.patch.object(prl.sys, "platform", "sunos5"):
            self.assertIsNone(prl.free_memory_mb())
        with mock.patch.object(prl.sys, "platform", "linux"), \
                mock.patch.object(prl.Path, "read_text", side_effect=OSError("no /proc")):
            self.assertIsNone(prl.free_memory_mb())

    def test_this_machine_reads_a_number_or_none(self):
        free = prl.free_memory_mb()
        self.assertTrue(free is None or free > 0, free)

    def test_the_setting(self):
        self.assertEqual(prl.settings({"CLAUDE_STAGE_MAX_PARALLEL": "3"})["max_parallel"], 3)
        with mock.patch.object(prl.os, "cpu_count", lambda: 6):
            conf = prl.settings({})
        self.assertEqual((conf["max_parallel"], conf["max_parallel_from"]), (3, "half of 6 cores"))
        for bad in ("0", "-2", "x", "2.5", "²"):
            with self.assertRaises(prl.PlanError, msg=bad):
                prl.settings({"CLAUDE_STAGE_MAX_PARALLEL": bad})


class FakeClock:
    """The driver's clock and sleep: sleeping moves time on at once."""

    def __init__(self, start=1_800_000_000.0):
        self.now, self.slept = start, []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


FAKE = textwrap.dedent('''\
    """Stands in for `claude -p`: acts on .plan/ as FAKE_MODE says."""
    import json, os, re, sys, time
    os.chdir(os.environ.get("FAKE_CLONE", "."))  # `done` is written in the clone, wherever a session starts
    args = sys.argv[1:]
    prompt = args[args.index("-p") + 1]
    stage = "SF" if prompt.split()[1] == "f" else "S" + prompt.split()[1]
    model = args[args.index("--model") + 1] if "--model" in args else "claude-default"
    modes = json.loads(os.environ.get("FAKE_MODES", "{}"))  # per stage, for stages side by side
    mode = modes.get(stage, os.environ.get("FAKE_MODE", "done"))
    target = stage in modes or stage == os.environ.get("FAKE_STAGE", stage)
    trace = os.environ.get("FAKE_TRACE")
    if trace:  # one file per session: when it started and ended, for overlap checks
        trace = trace + "-" + stage + "-" + str(os.getpid())
        open(trace, "w").write("start " + repr(time.time()) + "\\n")
    reported = "default" if mode == "no-auto" else args[args.index("--permission-mode") + 1]
    print(json.dumps({"type": "system", "subtype": "init", "session_id": "fake-" + stage,
                      "permissionMode": reported, "model": "claude-" + model + "-5-5"}), flush=True)
    if mode == "idle":
        time.sleep(60)
    reset = os.environ.get("FAKE_RESET")
    weekly = json.loads(os.environ.get("FAKE_WEEKLY", "{}")).get(stage, [0.5, 0.5])
    weekly_reset = int(os.environ.get("FAKE_WEEKLY_RESET") or int(reset or 0) + 86400)
    def window(util, nth):  # a rate_limit_event line as Claude Code 2.1.302 prints it
        print(json.dumps({"type": "rate_limit_event", "session_id": "fake-" + stage, "rate_limit_info": {
            "status": "allowed_warning", "rateLimitType": "seven_day", "utilization": weekly[nth],
            "unifiedWindows": {"five_hour": {"utilization": util, "resetsAt": int(reset)},
                               "seven_day": {"utilization": weekly[nth], "resetsAt": weekly_reset}}}}), flush=True)
    windows = json.loads(os.environ.get("FAKE_WINDOWS", "{}"))
    if stage in windows:
        window(windows[stage][0], 0)
    sibling = json.loads(os.environ.get("FAKE_AWAIT", "{}")).get(stage)
    if sibling and trace:  # stay in flight until that stage has started too (30 s at most)
        import glob
        until = time.time() + 30
        while time.time() < until and not glob.glob(os.environ["FAKE_TRACE"] + "-" + sibling + "-*"):
            time.sleep(0.05)
    time.sleep(json.loads(os.environ.get("FAKE_SLEEP", "{}")).get(stage, 0))
    if mode.startswith("limit"):
        counter = os.environ["FAKE_COUNTER"]
        hits = int(open(counter).read()) if os.path.exists(counter) else 0
        if target and hits < int(os.environ.get("FAKE_LIMIT_TIMES", "1")):
            open(counter, "w").write(str(hits + 1))
            info = {"status": "rejected", "rateLimitType": "five_hour", "isUsingOverage": False}
            if reset and mode == "limit":
                info["resetsAt"] = int(reset)
                print(json.dumps({"type": "rate_limit_event", "rate_limit_info": info}), flush=True)
            print(json.dumps({"type": "assistant", "error": "rate_limit", "session_id": "fake-" + stage,
                              "message": {"content": [{"type": "text", "text": "You've hit your session limit"}]}}),
                  flush=True)
            if mode == "limit-transcript":  # the reset only in the session's own transcript
                folder = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects", "demo")
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "fake-" + stage + ".jsonl"), "w") as fh:
                    fh.write(json.dumps({"type": "assistant", "error": "rate_limit", "apiError": "usage_limit_reached",
                                         "apiErrorParams": {"rate_limit_info": {**info, "resetsAt": int(reset)}}}) + "\\n")
            print(json.dumps({"type": "result", "subtype": "success", "is_error": True,
                              "result": "You've hit your session limit", "session_id": "fake-" + stage}), flush=True)
            if trace:
                open(trace, "a").write("end " + repr(time.time()) + "\\n")
            sys.exit(1)
        mode = "done"
    if mode == "wrap":  # the in-stage check said wrap up: marker, push, row left `doing`
        counter = os.environ["FAKE_COUNTER"]
        hits = int(open(counter).read()) if os.path.exists(counter) else 0
        if target and hits < int(os.environ.get("FAKE_LIMIT_TIMES", "1")):
            open(counter, "w").write(str(hits + 1))
            with open(os.environ["PSR_WRAP_FILE"], "w", encoding="utf-8") as fh:
                json.dump({"windows": ["five_hour"], "resets_at": int(reset) if reset else None,
                           "line": "x"}, fh)
            import subprocess
            subprocess.run(["git", "branch", "-f", "plan-demo-s" + stage[1:].lower()], check=True)
            mode = "stop"
        else:
            mode = "done"
    lock = os.path.join(os.path.dirname(trace), "ledger.lock") if trace else None
    while lock:  # sessions side by side take turns at the ledger file
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            time.sleep(0.05)
    def put(path, text):  # whole or not at all: the driver may read the file meanwhile
        tmp = path + "." + stage + ".tmp"
        open(tmp, "w", encoding="utf-8").write(text)
        for _ in range(200):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: the driver has it open for a moment
                time.sleep(0.02)
        os.replace(tmp, path)
    ledger = os.path.join(".plan", "LEDGER.md")
    text = open(ledger, encoding="utf-8").read()
    row = "done" if mode == "done" or not target else "doing"
    if mode in ("done", "block", "stop"):
        text = re.sub(r"^(\\| " + stage + r" [^|]*\\| )\\w+", r"\\g<1>" + row, text, flags=re.M)
        put(ledger, text)
        if mode == "block" and row == "doing":
            blocked = os.path.join(".plan", "BLOCKED.md")
            old = open(blocked, encoding="utf-8").read() if os.path.exists(blocked) else ""
            put(blocked, old + "\\n### " + stage + "\\n\\nThe staging host is unreachable.\\n")
    if lock:
        os.remove(lock)
    if mode.startswith("background"):  # ends its turn with a command running, pushed or not
        import subprocess
        if mode == "background-pushed":
            subprocess.run(["git", "branch", "plan-demo-s" + stage[1:].lower()], check=True)
        print(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash",
                          "input": {"command": "pytest -q tests", "run_in_background": True}}]}}), flush=True)
        print(json.dumps({"type": "system", "subtype": "task_started", "task_id": "b1", "tool_use_id": "t1"}),
              flush=True)
    if mode == "pr":  # pushes its stage branch, then its merge is refused: the row never moves
        import subprocess
        subprocess.run(["git", "branch", "plan-demo-s" + stage[1:].lower()], check=True)
    if stage in windows:
        window(windows[stage][1], 1)
    if trace:
        open(trace, "a").write("end " + repr(time.time()) + "\\n")
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": os.environ.get("FAKE_RESULT") or "stage " + stage + " " + mode, "session_id": "fake-" + stage}), flush=True)
''')


class LastWordsTest(unittest.TestCase):
    """A stopped or dead stage's final message rides its halt text, on one line."""

    def test_flattened_to_one_line(self):
        self.assertEqual(prl.last_words("PR 451 opened.\n\nMerge  is yours."),
                         '; its session\'s last words: "PR 451 opened. Merge is yours."')

    def test_none_left(self):
        for empty in (None, "", "  \n"):
            self.assertEqual(prl.last_words(empty), "; its session left no final message")

    def test_a_long_message_is_cut_after_a_whole_word_and_says_so(self):
        for text in ("word " * 200, "The merge\nwas  refused because of " + "checks, " * 100,
                     "a" * (prl.FINAL_MESSAGE_CAP - len(prl.SHORTENED)) + " bb " + "c" * 40, "a" * 480 + " bbbbb " + "c" * 40):
            cut = prl.shortened(text)
            self.assertLessEqual(len(cut), prl.FINAL_MESSAGE_CAP)
            self.assertTrue(cut.endswith(prl.SHORTENED), cut[-40:])
            kept = cut[:-len(prl.SHORTENED)]
            self.assertTrue(text.startswith(kept))
            self.assertTrue(text[len(kept)].isspace(), f"cut inside a word: {cut[-40:]!r}")

    def test_a_message_that_fits_is_left_alone(self):
        for text in ("", "Merge is yours.", "x" * prl.FINAL_MESSAGE_CAP):
            self.assertEqual(prl.shortened(text), text)

    def test_one_word_longer_than_the_cap_is_cut_and_marked(self):
        cut = prl.shortened("x" * 2000)
        self.assertEqual(len(cut), prl.FINAL_MESSAGE_CAP)
        self.assertTrue(cut.startswith("xxx") and cut.endswith(prl.SHORTENED))


class LoopBase(unittest.TestCase):
    """A throwaway clone on `plan-demo` holding `plan` and `ledger`, and a
    fake launcher; `drive` runs the driver against them."""
    plan = PLAN
    ledger = LEDGER.format(S0="todo", S1="todo", S2="todo", SF="todo")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        (self.repo / ".plan").mkdir()
        (self.repo / ".plan" / "PLAN.md").write_text(self.plan, encoding="utf-8")
        (self.repo / ".plan" / "LEDGER.md").write_text(self.ledger, encoding="utf-8")
        self.fake = self.repo.parent / f"fake_claude_{os.getpid()}_{id(self)}.py"
        self.fake.write_text(FAKE, encoding="utf-8")
        self.git("init", "-q", "-b", "plan-demo")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid",
                 "commit", "-q", "-m", "plan")

    def tearDown(self):
        self.fake.unlink(missing_ok=True)
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def drive(self, env=None, resume=None, usage=None, clock=None, stagger=0, free=64_000.0,
              ignore_gate=False):
        """`free` is the free memory the driver reads, in MB (None: unreadable);
        the cap defaults high so the machine running the tests decides nothing."""
        config = Path(self.tmp.name).parent / f"fake_config_{os.getpid()}_{id(self)}"
        self.addCleanup(lambda: __import__("shutil").rmtree(config, ignore_errors=True))
        env = {"FAKE_MODE": "done", "FAKE_CLONE": str(self.repo), "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "",
               "CLAUDE_CONFIG_DIR": str(config), "FAKE_COUNTER": str(config / "hits"),
               "FAKE_TRACE": str(config / "trace"), "CLAUDE_STAGE_MAX_PARALLEL": "8", **(env or {})}
        config.mkdir(exist_ok=True)
        with mock.patch.dict(os.environ, env):
            driver = prl.Driver(self.repo, dict(os.environ), usage=usage,
                                launcher_argv=[sys.executable, str(self.fake)], grace_seconds=0,
                                ignore_gate=ignore_gate)
            driver.stagger = stagger
            driver.free_memory = lambda: free
            if clock:
                driver.clock, driver.sleep = clock.time, clock.sleep
            line = driver.run(resume=resume)
        self.trace_file = config / "trace"
        self.driver = driver
        return line, prl.read_json(driver.status_path)

    def ledger_now(self):
        return prl.parse_ledger((self.repo / ".plan" / "LEDGER.md").read_text(encoding="utf-8"))

    def outcomes(self, state):
        return [(s["id"], s["outcome"]) for s in state["stages"]]

    def events(self):
        path = prl.state_dir(self.repo, "plan-demo") / prl.EVENTS_FILE
        return path.read_text(encoding="utf-8").splitlines()


class DriverLoop(LoopBase):
    def test_runs_until_a_gated_stage(self):
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertIn("S2 (gate human)", line)
        self.assertEqual([(s["id"], s["outcome"]) for s in state["stages"]],
                         [("S0", "done"), ("S1", "done")])
        self.assertEqual(state["stages"][1]["effort"], "medium")
        self.assertEqual(state["state"], "exited")
        self.assertEqual(state["line"], line)
        self.assertTrue(Path(state["stages"][0]["log"]).is_file())

    def test_plan_complete(self):
        ledger = self.repo / ".plan" / "LEDGER.md"
        ledger.write_text(LEDGER.format(S0="done", S1="done", S2="skipped", SF="todo"), encoding="utf-8")
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        self.assertIn("plan-close", line)

    def test_blocked_stage_stops_the_run(self):
        line, state = self.drive({"FAKE_MODE": "block", "FAKE_STAGE": "S1"})
        self.assertTrue(line.startswith("STATUS: stage-blocked"), line)
        self.assertIn("staging host is unreachable", line)
        self.assertEqual(state["stage"], "S1")

    def test_stopped_stage(self):
        line, _ = self.drive({"FAKE_MODE": "stop", "FAKE_STAGE": "S0"})
        self.assertTrue(line.startswith("STATUS: stage-stopped"), line)

    def test_a_recorded_block_skips_the_grace_wait(self):
        with mock.patch.object(prl.time, "sleep") as slept, \
                mock.patch.dict(os.environ, {"FAKE_MODE": "block", "FAKE_STAGE": "S0",
                                             "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": ""}):
            driver = prl.Driver(self.repo, dict(os.environ),
                                launcher_argv=[sys.executable, str(self.fake)], grace_seconds=5)
            line = driver.run()
        self.assertTrue(line.startswith("STATUS: stage-blocked"), line)
        self.assertNotIn(mock.call(5), slept.call_args_list)

    def test_unmerged_stage_branch_is_a_stop_not_a_dead_run(self):
        line, state = self.drive({"FAKE_MODE": "pr"})
        self.assertTrue(line.startswith("STATUS: stage-stopped"), line)
        self.assertIn("after pushing its stage branch", line)
        self.assertIn('its session\'s last words: "stage S0 pr"', line)
        self.assertTrue(state["stages"][0]["pushed"])
        self.assertEqual(self.ledger_now()["S0"]["status"], "todo")

    def test_a_session_that_leaves_a_background_command_running(self):
        for mode, tail in (("background", "nothing was pushed"), ("background-pushed", "its stage branch is pushed")):
            with self.subTest(mode):
                line, state = self.drive({"FAKE_MODE": mode})
                self.assertTrue(line.startswith("STATUS: stage-background"), line)
                self.assertIn("still running: `pytest -q tests`; its row is `todo`", line)
                self.assertIn(tail, line)
                self.assertIn(f'its session\'s last words: "stage S0 {mode}"', line)
                self.assertEqual(state["stages"][0]["pending"], ["pytest -q tests"])
                self.assertEqual([s["id"] for s in state["stages"]], ["S0"])  # nothing runs after it

    def test_an_old_stage_branch_does_not_count_as_a_push(self):
        self.git("branch", "plan-demo-s0")
        line, state = self.drive({"FAKE_MODE": "silent"})
        self.assertTrue(line.startswith("STATUS: stage-dead"), line)
        self.assertFalse(state["stages"][0]["pushed"])

    def test_env_scrub_is_named_in_the_mismatch(self):
        line, _ = self.drive({"FAKE_MODE": "no-auto", "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"})
        self.assertIn("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB is set", line)

    def test_auto_mode_unavailable_stops_before_work(self):
        line, state = self.drive({"FAKE_MODE": "no-auto"})
        self.assertTrue(line.startswith("STATUS: launch-mismatch"), line)
        self.assertIn("auto mode is unavailable", line)
        self.assertEqual(self.ledger_now()["S0"]["status"], "todo")
        self.assertEqual(state["stages"][0]["outcome"], "launch-mismatch")

    def test_idle_session_is_stopped_and_reported_dead(self):
        line, state = self.drive({"FAKE_MODE": "idle", "CLAUDE_STAGE_IDLE_MINUTES": "0.03"})
        self.assertTrue(line.startswith("STATUS: stage-dead"), line)
        self.assertIn("idle threshold", line)
        self.assertEqual(state["stages"][0]["killed"], "idle")

    def test_driver_never_writes_the_ledger_on_a_dead_run(self):
        before = (self.repo / ".plan" / "LEDGER.md").read_bytes()
        self.drive({"FAKE_MODE": "idle", "CLAUDE_STAGE_IDLE_MINUTES": "0.03"})
        self.assertEqual((self.repo / ".plan" / "LEDGER.md").read_bytes(), before)
        self.assertFalse((self.repo / ".plan" / "BLOCKED.md").exists())

    def test_resume_runs_the_named_stage_first(self):
        ledger = self.repo / ".plan" / "LEDGER.md"
        ledger.write_text(LEDGER.format(S0="doing", S1="todo", S2="todo", SF="todo"), encoding="utf-8")
        line, state = self.drive(resume="S0")
        self.assertEqual(state["stages"][0]["id"], "S0")
        self.assertEqual(state["stages"][0]["outcome"], "done")

    def test_protected_branch_is_refused(self):
        self.git("branch", "-m", "main")
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: protected-branch"), line)

    def test_bad_setting(self):
        line, _ = self.drive({"CLAUDE_STAGE_PERMISSION_MODE": "bypassPermissions"})
        self.assertTrue(line.startswith("STATUS: bad-setting"), line)

    def test_state_lives_in_the_git_dir(self):
        _, state = self.drive()
        path = Path(state["status_file"]).resolve()
        self.assertIn((self.repo / ".git").resolve(), path.parents)

    def test_a_live_driver_is_not_doubled(self):
        _, state = self.drive()
        path = Path(state["status_file"])
        state["state"] = "running"
        path.write_text(json.dumps({**state, "updated": prl.now()}), encoding="utf-8")
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: already-running"), line)

    # --- the events file ---

    def test_each_stage_writes_a_started_and_a_finished_line(self):
        self.drive()
        self.assertEqual(self.events(), [
            "S0 started (opus, high)", "S0 finished: done",
            "S1 started (sonnet, medium)", "S1 finished: done"])

    def test_a_later_run_appends_to_the_events_file(self):
        self.drive({"FAKE_MODE": "no-auto"})
        first = self.events()
        self.assertEqual(first[-1], "S0 finished: launch-mismatch")
        self.drive({"FAKE_MODE": "no-auto"})
        self.assertEqual(self.events()[:len(first)], first)
        self.assertGreater(len(self.events()), len(first))

    def test_a_stage_stopped_at_launch_still_writes_its_finished_line(self):
        self.drive({"FAKE_MODE": "no-auto"})
        self.assertEqual(self.events()[-1], "S0 finished: launch-mismatch")

    def test_a_usage_wait_writes_the_reset_time(self):
        clock = FakeClock()
        reset = clock.now + 3600
        self.drive({"FAKE_MODE": "limit", "FAKE_STAGE": "S0", "FAKE_RESET": str(int(reset))}, clock=clock)
        self.assertEqual(self.events()[1:3], [
            "S0 finished: stage-limited",
            f"S0 waiting for the usage reset at {prl.clock_text(reset)}"])

    def test_a_gate_hold_writes_a_waiting_line_before_the_stage_starts(self):
        clock = FakeClock()
        reset = clock.now + 1800
        self.drive(usage={"five_hour": {"percent": 92.0, "resets_at": reset}}, clock=clock)
        self.assertEqual(self.events()[:2], [
            f"S0 waiting for the usage reset at {prl.clock_text(reset)}", "S0 started (opus, high)"])

    def test_an_unwritable_events_file_does_not_stop_the_run(self):
        (prl.state_dir(self.repo, "plan-demo") / prl.EVENTS_FILE).mkdir(parents=True)
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)

    # --- the history file ---

    def history(self):
        path = prl.state_dir(self.repo, "plan-demo") / prl.HISTORY_FILE
        return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]

    def test_history_survives_a_second_run(self):
        line, state = self.drive({"FAKE_MODE": "stop", "FAKE_STAGE": "S0"})
        self.assertTrue(line.startswith("STATUS: stage-stopped"), line)
        line, state = self.drive(resume="S0")
        # The status file starts over; the history keeps the first run's session.
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])
        rows = self.history()
        self.assertEqual([(r["id"], r["outcome"]) for r in rows],
                         [("S0", "stage-stopped"), ("S0", "done"), ("S1", "done")])
        self.assertEqual(rows[0]["session_id"], "fake-S0")
        for key in ("started", "finished", "usage", "model", "effort"):
            self.assertIn(key, rows[0])
        self.assertTrue(rows[0]["started"] and rows[0]["finished"])

    def test_an_unwritable_history_file_does_not_stop_the_run(self):
        (prl.state_dir(self.repo, "plan-demo") / prl.HISTORY_FILE).mkdir(parents=True)
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])

    # --- the usage limit ---

    def test_a_limit_hit_waits_for_the_reset_and_resumes_the_stage(self):
        clock = FakeClock()
        reset = clock.now + 3600
        line, state = self.drive({"FAKE_MODE": "limit", "FAKE_STAGE": "S0", "FAKE_RESET": str(int(reset))},
                                 clock=clock)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(self.outcomes(state), [("S0", "stage-limited"), ("S0", "done"), ("S1", "done")])
        self.assertEqual(state["stages"][0]["limit"], {"resets_at": reset, "type": "five_hour"})
        self.assertEqual([w["why"] for w in state["waits"]], ["limit"])
        self.assertGreaterEqual(clock.now, reset + prl.RESET_MARGIN_SECONDS)
        self.assertTrue(all(s <= prl.HEARTBEAT_SECONDS for s in clock.slept))
        self.assertEqual(self.ledger_now()["S0"]["status"], "done")

    # --- wrapping up near the limit ---

    def wrap_file(self, sid):
        return prl.state_dir(self.repo, "plan-demo") / f"{sid}.wrap.json"

    def test_a_wrapped_stage_waits_and_reruns(self):
        clock = FakeClock()
        reset = clock.now + 1800
        line, state = self.drive({"FAKE_MODE": "wrap", "FAKE_STAGE": "S0", "FAKE_RESET": str(int(reset))},
                                 clock=clock)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(self.outcomes(state), [("S0", "stage-limited"), ("S0", "done"), ("S1", "done")])
        self.assertEqual([w["why"] for w in state["waits"]], ["limit"])
        self.assertEqual(state["stages"][0]["wrapped"]["windows"], ["five_hour"])
        self.assertEqual(state["stages"][0]["limit"], {"resets_at": int(reset), "type": "five_hour"})
        self.assertIsNone(state["stages"][1]["wrapped"])

    def test_a_second_wrap_stops_for_a_person(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_MODE": "wrap", "FAKE_STAGE": "S0", "FAKE_LIMIT_TIMES": "2",
                                  "FAKE_RESET": str(int(clock.now + 60))}, clock=clock)
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("wrapped up near", line)

    def test_a_wrap_with_a_far_reset_stops(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_MODE": "wrap", "FAKE_STAGE": "S0",
                                  "FAKE_RESET": str(int(clock.now + 10 * 3600))}, clock=clock)
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("CLAUDE_STAGE_MAX_WAIT_HOURS", line)
        self.assertEqual(clock.slept, [])

    def test_a_wrap_with_no_reset_stops(self):
        line, state = self.drive({"FAKE_MODE": "wrap", "FAKE_STAGE": "S0"}, clock=FakeClock())
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("no reset time could be read", line)
        self.assertNotIn("waits", state)

    def test_a_stale_marker_is_deleted_before_the_start(self):
        stale = json.dumps({"windows": ["five_hour"], "resets_at": None, "line": "old"})
        self.wrap_file("S0").parent.mkdir(parents=True, exist_ok=True)
        self.wrap_file("S0").write_text(stale, encoding="utf-8")
        line, state = self.drive()
        self.assertEqual(state["stages"][0]["id"], "S0")
        self.assertEqual(state["stages"][0]["outcome"], "done")
        self.assertIsNone(state["stages"][0]["wrapped"])

    def test_a_stale_marker_does_not_turn_a_dead_stage_into_a_limited_one(self):
        self.wrap_file("S0").parent.mkdir(parents=True, exist_ok=True)
        self.wrap_file("S0").write_text(json.dumps({"windows": ["five_hour"], "resets_at": None,
                                                    "line": "old"}), encoding="utf-8")
        line, state = self.drive({"FAKE_MODE": "silent", "FAKE_STAGE": "S0"})
        self.assertEqual(self.outcomes(state), [("S0", "stage-dead")])

    def test_usage_json_holds_stream_readings_only(self):
        clock = FakeClock()
        reset = int(clock.now + 3600)
        self.drive({"FAKE_WINDOWS": json.dumps({"S0": [0.10, 0.15]}), "FAKE_RESET": str(reset)},
                   usage={"five_hour": {"percent": 33.0, "resets_at": reset},
                          "weekly": {"percent": 44.0, "resets_at": reset + 86400}}, clock=clock)
        written = json.loads((prl.state_dir(self.repo, "plan-demo") / "usage.json").read_text(encoding="utf-8"))
        self.assertEqual(written["five_hour"]["percent"], 15.0)
        self.assertEqual(written["weekly"]["percent"], 50.0)
        self.assertNotIn(33.0, [r["percent"] for r in written.values()])

    def test_a_reset_read_from_the_transcript(self):
        clock = FakeClock()
        reset = clock.now + 600
        line, state = self.drive({"FAKE_MODE": "limit-transcript", "FAKE_STAGE": "S0",
                                  "FAKE_RESET": str(int(reset))}, clock=clock)
        self.assertEqual(self.outcomes(state)[:2], [("S0", "stage-limited"), ("S0", "done")])
        self.assertEqual(state["stages"][0]["limit"]["resets_at"], reset)

    def test_a_limit_hit_with_no_reset_stops_for_a_person(self):
        line, state = self.drive({"FAKE_MODE": "limit-noreset", "FAKE_STAGE": "S0"}, clock=FakeClock())
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("no reset time could be read", line)
        self.assertIn("--resume S0", line)
        self.assertNotIn("waits", state)

    def test_a_reset_past_the_longest_wait_stops(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_MODE": "limit", "FAKE_STAGE": "S0",
                                  "FAKE_RESET": str(int(clock.now + 3 * 86400))}, clock=clock)
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("CLAUDE_STAGE_MAX_WAIT_HOURS", line)
        self.assertEqual(clock.slept, [])

    def test_a_second_hit_straight_after_the_reset_stops(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_MODE": "limit", "FAKE_STAGE": "S0", "FAKE_LIMIT_TIMES": "2",
                                  "FAKE_RESET": str(int(clock.now + 60))}, clock=clock)
        self.assertTrue(line.startswith("STATUS: stage-limited"), line)
        self.assertIn("again straight after", line)
        self.assertEqual(self.outcomes(state), [("S0", "stage-limited"), ("S0", "stage-limited")])

    def test_the_gate_holds_the_first_stage_on_the_seeded_share(self):
        clock = FakeClock()
        reset = clock.now + 1800
        line, state = self.drive(usage={"five_hour": {"percent": 92.0, "resets_at": reset}}, clock=clock)
        self.assertEqual(state["waits"][0]["why"], "gate")
        self.assertEqual(state["waits"][0]["id"], "S0")
        self.assertGreaterEqual(clock.now, reset + prl.RESET_MARGIN_SECONDS)
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])

    def test_a_low_seeded_share_holds_nothing(self):
        clock = FakeClock()
        line, state = self.drive(usage={"five_hour": {"percent": 50.0, "resets_at": clock.now + 1800}}, clock=clock)
        self.assertNotIn("waits", state)
        self.assertEqual(clock.slept, [])

    def test_the_gate_holds_on_the_measured_average(self):
        clock = FakeClock()
        reset = clock.now + 7200
        line, state = self.drive({"FAKE_WINDOWS": json.dumps({"S0": [0.40, 0.70]}),
                                  "FAKE_RESET": str(int(reset))}, clock=clock)
        self.assertEqual(state["stages"][0]["usage_window"]["five_hour"]["jump"], 30.0)
        # S1's model is not measured yet: 70% + the all-models average of 30 passes 95%
        self.assertEqual([(w["id"], w["why"]) for w in state["waits"]], [("S1", "gate")])
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])
        self.assertNotIn("usage gate skipped", line)

    def test_sixty_percent_or_less_always_starts(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_WINDOWS": json.dumps({"S0": [0.01, 0.59]}),
                                  "FAKE_RESET": str(int(clock.now + 7200))}, clock=clock)
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])
        self.assertNotIn("waits", state)

    def test_a_weekly_hold_past_the_longest_wait_stops(self):
        clock = FakeClock()
        usage = {"five_hour": {"percent": 95.0, "resets_at": clock.now + 3600},
                 "weekly": {"percent": 93.0, "resets_at": clock.now + 10 * 3600}}
        line, state = self.drive(usage=usage, clock=clock)
        self.assertTrue(line.startswith("STATUS: usage-held"), line)
        self.assertIn("(5-hour, weekly)", line)
        self.assertEqual(clock.slept, [])

    def test_a_wait_keeps_the_window_that_did_not_reset(self):
        clock = FakeClock()
        usage = {"five_hour": {"percent": 95.0, "resets_at": clock.now + 3600},
                 "weekly": {"percent": 50.0, "resets_at": clock.now + 10 * 3600}}
        line, state = self.drive(usage=usage, clock=clock)
        self.assertEqual([(w["id"], w["why"]) for w in state["waits"]], [("S0", "gate")])
        self.assertNotIn("five_hour", state["usage"]["readings"])
        self.assertEqual(state["usage"]["readings"]["weekly"]["percent"], 50.0)

    def test_the_weekly_warning_is_written_once(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_WINDOWS": json.dumps({"S0": [0.10, 0.20], "S1": [0.20, 0.30]}),
                                  "FAKE_WEEKLY": json.dumps({"S0": [0.86, 0.86], "S1": [0.86, 0.86]}),
                                  "FAKE_RESET": str(int(clock.now + 7200))}, clock=clock)
        self.assertEqual(len([e for e in self.events() if "weekly limit" in e]), 1, self.events())
        self.assertIn("weekly limit at 86%", line)
        self.assertIn("weekly limit at 86%", state["usage"]["warning"])
        self.assertIn("weekly limit at 86%", self.status_text())

    def test_a_seed_from_another_login_is_replaced_and_named(self):
        clock = FakeClock()
        reset = clock.now + 7200
        usage = {"weekly": {"percent": 40.0, "resets_at": reset + 3 * 86400}}
        line, state = self.drive({"FAKE_WINDOWS": json.dumps({"S0": [0.10, 0.20]}),
                                  "FAKE_RESET": str(int(reset))}, usage=usage, clock=clock)
        self.assertEqual(state["usage"]["readings"]["weekly"]["resets_at"], int(reset) + 86400)
        self.assertIn("another login", state["usage"]["seed_note"])
        self.assertIn("another login", line)

    def test_a_limited_stage_is_not_averaged(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_MODE": "limit", "FAKE_STAGE": "S0",
                                  "FAKE_WINDOWS": json.dumps({"S0": [0.10, 0.20]}),
                                  "FAKE_RESET": str(int(clock.now + 3600))}, clock=clock)
        self.assertEqual(self.outcomes(state)[:2], [("S0", "stage-limited"), ("S0", "done")])
        self.assertEqual(self.driver.samples["five_hour"], [("opus", 10.0)])

    def test_the_driver_charges_each_stage_its_share(self):
        driver = prl.Driver(self.repo, {})
        for percent, in_flight, mark in UsageGate.OVERLAP:
            driver.metering = list(in_flight)
            driver.saw_window({"five_hour": {"percent": percent, "resets_at": 1000.0}})
        jumps = {}
        for sid in "DEF":
            record = {"id": sid}
            driver.measure(record, None, {})
            jumps[sid] = record["usage_window"]["five_hour"]["jump"]
        self.assertEqual(jumps, {"D": 18.8, "E": 28.8, "F": 12.3})
        self.assertEqual(driver.shares, {})

    def test_ignore_usage_gate_starts_a_held_stage(self):
        clock = FakeClock()
        usage = {"five_hour": {"percent": 92.0, "resets_at": clock.now + 10 * 3600}}
        line, state = self.drive(usage=usage, clock=clock, ignore_gate=True)
        self.assertTrue(line.startswith("STATUS: gated"), line)  # not usage-held
        self.assertNotIn("waits", state)
        self.assertEqual(clock.slept, [])
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])
        self.assertEqual(line.count("--ignore-usage-gate"), 1)
        self.assertIn("--ignore-usage-gate: started S0, S1 past the usage gate's hold", line)
        self.assertIn("--ignore-usage-gate starts it anyway", state["usage"]["gate"])

    def test_only_a_stage_under_the_override_is_told_to_ignore_usage(self):
        spawn, seen = prl.spawn_stage, []

        def spy(cmd, repo, env):
            seen.append(env.get("PSR_IGNORE_USAGE"))
            return spawn(cmd, repo, env)

        for ignore, inherited, expected in ((True, "", "1"), (False, "1", None)):
            seen.clear()
            self.tearDown()
            self.setUp()
            with mock.patch.object(prl, "spawn_stage", spy):
                self.drive({"PSR_IGNORE_USAGE": inherited}, ignore_gate=ignore)
            self.assertTrue(seen)
            self.assertEqual(set(seen), {expected})

    def test_ignore_usage_gate_with_nothing_held_says_so(self):
        line, state = self.drive(ignore_gate=True)
        self.assertIn("--ignore-usage-gate: the usage gate held nothing", line)

    def test_the_run_flag(self):
        args = prl.build_parser().parse_args(["run", "--ignore-usage-gate"])
        self.assertTrue(args.ignore_usage_gate)
        self.assertFalse(prl.build_parser().parse_args(["run"]).ignore_usage_gate)

    def test_a_hold_with_no_reset_time_does_not_wait(self):
        clock = FakeClock()
        line, state = self.drive(usage={"five_hour": {"percent": 85.0, "resets_at": None}}, clock=clock)
        self.assertNotIn("waits", state)
        self.assertEqual(clock.slept, [])
        self.assertIn("no later reset to wait for", state["usage"]["gate"])

    def test_a_hold_past_the_longest_wait_stops_before_the_stage(self):
        clock = FakeClock()
        line, state = self.drive(usage={"five_hour": {"percent": 92.0, "resets_at": clock.now + 10 * 3600}},
                                 clock=clock)
        self.assertTrue(line.startswith("STATUS: usage-held"), line)
        self.assertIn("S0 waits for the reset", line)
        self.assertEqual(state["stages"], [])
        self.assertEqual(clock.slept, [])

    def test_a_window_that_just_reset_is_not_held(self):
        clock = FakeClock()
        # S0 moves the share by 97 points in a window that has already reset by S1
        line, state = self.drive({"FAKE_WINDOWS": json.dumps({"S0": [0.0, 0.97]}),
                                  "FAKE_RESET": str(int(clock.now - 10))}, clock=clock)
        self.assertEqual(self.outcomes(state), [("S0", "done"), ("S1", "done")])
        self.assertNotIn("waits", state)

    def test_no_reading_says_once_the_gate_was_skipped(self):
        line, state = self.drive()
        self.assertEqual(line.count("usage gate skipped"), 1)
        self.assertIn("no 5-hour reading yet", state["usage"]["gate"])

    def test_next_reports_the_gate(self):
        out = Path(self.tmp.name).parent / f"next_{os.getpid()}_{id(self)}.json"
        self.addCleanup(lambda: out.unlink(missing_ok=True))
        with open(out, "w", encoding="utf-8") as fh, mock.patch.object(sys, "stdout", fh):
            prl.main(["next", "--repo", str(self.repo), "--usage-percent", "91",
                      "--usage-resets-at", str(int(prl.time.time()) + 3600)])
        gate = json.loads(out.read_text(encoding="utf-8"))["usage_gate"]
        self.assertTrue(gate["hold"])
        self.assertIn("S0 waits for the reset", gate["line"])

    def next_json(self, *args):
        with contextlib.redirect_stdout(out := io.StringIO()):
            prl.main(["next", "--repo", str(self.repo), *args])
        return json.loads(out.getvalue())

    def test_next_holds_on_the_weekly_seed(self):
        data = self.next_json("--usage-weekly-percent", "93",
                              "--usage-weekly-resets-at", str(int(prl.time.time()) + 3600))
        self.assertTrue(data["usage_gate"]["hold"])
        self.assertEqual(data["start_together"], [])
        self.assertIn("weekly limit at 93%", data["usage_warning"])

    def test_next_refuses_half_a_weekly_seed(self):
        with self.assertRaises(prl.PlanError) as caught:
            prl.cmd_next(prl.build_parser().parse_args(
                ["next", "--repo", str(self.repo), "--usage-weekly-percent", "93"]))
        self.assertIn("--usage-weekly-percent and --usage-weekly-resets-at", str(caught.exception))

    # --- a dead or hung driver, and orphaned stage sessions ---

    def status_path(self):
        return prl.state_dir(self.repo, "plan-demo") / "status.json"

    def status_text(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            prl.main(["status", "--repo", str(self.repo)])
        return out.getvalue()

    def sleeper(self):
        """A live process standing in for a stage session an earlier driver left."""
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        return proc

    def dead_pid(self):
        proc = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait()
        return proc.pid

    def recorded(self, pid, state="running", minutes_ago=10):
        stamp = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
        log = str(self.status_path().parent / "S0.jsonl")
        data = {"state": state, "plan_branch": "plan-demo", "started": "2026-11-25T08:00:00Z",
                "updated": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "stages": [],
                "current": {"id": "S0", "model": "opus", "effort": "high", "gate": "auto",
                            "started": "2026-11-25T08:01:00Z", "log": log, "pid": pid}}
        prl.write_json(self.status_path(), data)
        return data

    def test_each_stage_session_records_its_process_id(self):
        _, state = self.drive()
        self.assertTrue(all(isinstance(s.get("pid"), int) for s in state["stages"]), state["stages"])

    def test_status_reports_a_stale_heartbeat_as_gone(self):
        data = self.recorded(self.dead_pid())
        text = self.status_text()
        self.assertTrue(text.startswith("Driver gone"), text)
        self.assertIn(data["updated"], text)
        self.assertIn("S0: was running", text)
        self.assertIn("no longer running", text)

    def test_status_reads_a_fresh_heartbeat_as_running(self):
        self.recorded(self.sleeper().pid, minutes_ago=0)
        text = self.status_text()
        self.assertTrue(text.startswith("Driver running"), text)
        self.assertIn("still running", text)

    def test_a_live_recorded_session_refuses_a_second_start(self):
        proc = self.sleeper()
        self.recorded(proc.pid)
        before = self.status_path().read_bytes()
        for resume in (None, "S0"):
            line, _ = self.drive(resume=resume)
            self.assertTrue(line.startswith("STATUS: stage-session-alive"), line)
            self.assertIn(f"S0's session from an earlier driver (process {proc.pid})", line)
            self.assertIn("S0.jsonl", line)
        self.assertEqual(self.status_path().read_bytes(), before)
        self.assertFalse((self.status_path().parent / "S0.jsonl").exists())
        self.assertEqual(self.ledger_now()["S0"]["status"], "todo")
        proc.kill()
        proc.wait()
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)

    def recorded_side_by_side(self, pids, minutes_ago=10):
        stamp = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
        records = [{"id": sid, "model": "sonnet", "effort": "low", "gate": "auto",
                    "started": "2026-11-25T08:01:00Z", "pid": pid,
                    "log": str(self.status_path().parent / f"{sid}.jsonl")}
                   for sid, pid in zip(("S1", "S2"), pids)]
        prl.write_json(self.status_path(), {
            "state": "running", "plan_branch": "plan-demo", "started": "2026-11-25T08:00:00Z",
            "updated": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "stages": [], "in_flight": records})

    def test_status_lists_every_stage_in_flight(self):
        self.recorded_side_by_side([self.sleeper().pid, self.dead_pid()], minutes_ago=0)
        text = self.status_text()
        self.assertTrue(text.startswith("Driver running"), text)
        self.assertIn("S1: running since", text)
        self.assertIn("S2: running since", text)
        self.assertIn("S1's session, process", text)
        self.assertIn("still running", text)
        self.assertIn("no longer running", text)

    def test_every_live_recorded_session_is_named(self):
        first, second = self.sleeper(), self.sleeper()
        self.recorded_side_by_side([first.pid, second.pid])
        line, _ = self.drive()
        self.assertTrue(line.startswith("STATUS: stage-session-alive"), line)
        self.assertIn(f"S1's session from an earlier driver (process {first.pid})", line)
        self.assertIn(f"S2's session from an earlier driver (process {second.pid})", line)
        self.assertIn("are still running", line)

    def test_git_timeout_is_a_named_status(self):
        real = subprocess.run

        def run(cmd, *args, **kwargs):
            if "fetch" in cmd:
                raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))
            return real(cmd, *args, **kwargs)

        with mock.patch.object(prl.subprocess, "run", side_effect=run):
            line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: git-timeout"), line)
        self.assertIn("`git fetch --quiet origin plan-demo` gave no answer", line)
        self.assertIn("while fetching origin/plan-demo", line)
        self.assertEqual((state["state"], state["status"]), ("exited", "git-timeout"))

    def watched(self, env=None, block_fetch=False):
        """Run a driver with a short stale limit in a thread; return what the
        watchdog emitted and whether it asked the process to exit."""
        release = threading.Event()
        self.addCleanup(release.set)
        emitted, exited = [], threading.Event()
        env = {"FAKE_MODE": "done", "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "", **(env or {})}
        refresh = prl.PlanSource.refresh
        patches = [mock.patch.dict(os.environ, env)]
        if block_fetch:  # a fetch from a remote that never answers
            patches.append(mock.patch.object(prl.PlanSource, "refresh",
                                             lambda source: release.wait(30) or refresh(source)))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        driver = prl.Driver(self.repo, dict(os.environ),
                            launcher_argv=[sys.executable, str(self.fake)], grace_seconds=0)
        driver.stale, driver.watch_every = 1.0, 0.05
        driver.emit = emitted.append
        driver.exit = lambda code: exited.set()
        result = []
        runner = threading.Thread(target=lambda: result.append(driver.run()), daemon=True)
        runner.start()
        self.assertTrue(exited.wait(20), "the watchdog never fired")
        release.set()
        runner.join(30)
        return emitted, prl.read_json(driver.status_path), result

    def test_watchdog_reports_a_stalled_main_loop(self):
        emitted, state, result = self.watched(block_fetch=True)
        self.assertEqual(len(emitted), 1, emitted)
        self.assertTrue(emitted[0].startswith("STATUS: driver-hung"), emitted[0])
        self.assertIn("while fetching origin/plan-demo", emitted[0])
        self.assertEqual((state["state"], state["status"], state["line"]),
                         ("exited", "driver-hung", emitted[0]))
        self.assertEqual(result, emitted)  # the main loop stops at its next step, writing nothing
        self.assertEqual(self.ledger_now()["S0"]["status"], "todo")

    def test_watchdog_stops_the_stage_session_in_flight(self):
        # The fake goes quiet for 60 s and the loop beats once a minute: past a 1 s limit.
        emitted, state, _ = self.watched({"FAKE_MODE": "idle"})
        self.assertIn("while running S0's session", emitted[0])
        self.assertIn("stopped S0's session (process", emitted[0])
        self.assertFalse(prl.pid_alive(state["in_flight"][0]["pid"]))


class ParallelLoop(LoopBase):
    """The driver keeping several stage sessions in flight, on WIDE_PLAN."""
    plan = WIDE_PLAN
    ledger = wide_ledger()

    def spans(self):
        """Each fake session's (stage, start, end), in start order."""
        out = []
        for path in self.trace_file.parent.glob("trace-*"):
            marks = dict(line.split() for line in path.read_text().splitlines())
            out.append((path.name.split("-")[1], float(marks["start"]), float(marks.get("end", "inf"))))
        return sorted(out, key=lambda s: s[1])

    def most_at_once(self):
        events = sorted([(s, 1) for _, s, _ in self.spans()] + [(e, -1) for _, _, e in self.spans()],
                        key=lambda x: (x[0], x[1]))
        most = now = 0
        for _, d in events:
            now += d
            most = max(most, now)
        return most

    def span(self, sid, nth=0):
        return [s for s in self.spans() if s[0] == sid][nth]

    def test_two_start_together_and_a_third_only_after_one_ends(self):
        line, state = self.drive({"FAKE_AWAIT": json.dumps({"S1": "S2"}), "FAKE_SLEEP": json.dumps({"S2": 3})})
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertIn("S6 (gate live), S7 (gate live)", line)
        self.assertEqual(sorted(sid for sid, out in self.outcomes(state)),
                         ["S1", "S2", "S3", "S4", "S5"])
        self.assertTrue(all(out == "done" for _, out in self.outcomes(state)))
        s1, s2, s3 = self.span("S1"), self.span("S2"), self.span("S3")
        self.assertLess(s2[1], s1[2], "S1 and S2 did not run side by side")
        self.assertGreaterEqual(s3[1], s1[2], "S3 started before a stage ended, with nothing measured")
        self.assertEqual(self.most_at_once(), prl.START_AT_ONCE)
        self.assertFalse({"S6", "S7"} & {s[0] for s in self.spans()}, "a live stage was started")

    def test_a_stage_never_starts_beside_the_one_it_depends_on(self):
        line, state = self.drive({"FAKE_SLEEP": json.dumps({"S1": 2, "S2": 2})})
        self.assertTrue(line.startswith("STATUS: gated"), (line, self.outcomes(state)))
        self.assertGreaterEqual(self.span("S5")[1], self.span("S1")[2])

    def test_a_measured_jump_lets_more_than_the_starting_count_run(self):
        reset = int(prl.time.time()) + 3600
        windows = {sid: [0.10, 0.15] for sid in ("S1", "S2", "S3", "S4", "S5")}
        line, state = self.drive({"FAKE_WINDOWS": json.dumps(windows), "FAKE_RESET": str(reset),
                                  "FAKE_AWAIT": json.dumps({"S1": "S2", "S2": "S4", "S3": "S4"})})
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertGreaterEqual(self.span("S3")[1], self.span("S1")[2])
        self.assertGreater(self.most_at_once(), prl.START_AT_ONCE)
        # Every stage is measured; the fake reports 10% then 15% for each, and each
        # rise is split between the stages streaming when it arrives.
        samples = self.driver.samples["five_hour"]
        self.assertEqual(len(samples), 5)
        self.assertTrue(all(model == "sonnet" and jump >= 0 for model, jump in samples), samples)
        self.assertNotIn("waits", state)

    def test_short_usage_starts_nothing_new_until_the_reset(self):
        clock = FakeClock()
        reset = clock.now + 3600
        windows = {"S1": [0.50, 0.85], "S2": [0.50, 0.85]}
        line, state = self.drive({"FAKE_WINDOWS": json.dumps(windows), "FAKE_RESET": str(int(reset)),
                                  "FAKE_SLEEP": json.dumps({"S1": 1, "S2": 4})}, clock=clock)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        # The 35-point rise is split between S1 and S2: 85% + 17.5 for S2 in flight and 17.5 for S3
        # passes the 90% side-by-side line, so S3 waits for S2; alone, 85 + 17.5 passes 95: the reset
        self.assertEqual([(w["id"], w["why"]) for w in state["waits"]], [("S3", "gate")])
        self.assertGreaterEqual(self.span("S3")[1], self.span("S2")[2])
        self.assertGreaterEqual(clock.now, reset + prl.RESET_MARGIN_SECONDS)
        self.assertEqual(len(state["stages"]), 5)

    def test_ignore_usage_gate_starts_beside_stages_in_flight(self):
        clock = FakeClock()
        reset = clock.now + 3600
        windows = {"S1": [0.50, 0.85], "S2": [0.50, 0.85]}
        line, state = self.drive({"FAKE_WINDOWS": json.dumps(windows), "FAKE_RESET": str(int(reset)),
                                  "FAKE_SLEEP": json.dumps({"S1": 1, "S2": 4})}, clock=clock, ignore_gate=True)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertNotIn("waits", state)
        self.assertLess(clock.now, reset)
        self.assertIn("S3", self.driver.past_gate)
        self.assertEqual(line.count("--ignore-usage-gate"), 1)

    def test_a_stop_lets_the_stages_in_flight_finish_and_starts_nothing(self):
        line, state = self.drive({"FAKE_MODES": json.dumps({"S1": "block"}), "FAKE_AWAIT": json.dumps({"S1": "S2"}),
                                  "FAKE_SLEEP": json.dumps({"S2": 3})})
        self.assertTrue(line.startswith("STATUS: stage-blocked · S1 is blocked"), line)
        self.assertEqual(sorted(self.outcomes(state)), [("S1", "stage-blocked"), ("S2", "done")])
        self.assertEqual({s[0] for s in self.spans()}, {"S1", "S2"})
        self.assertEqual(state["stage"], "S1")
        self.assertEqual(state["in_flight"], [])

    def test_every_stop_is_named_on_the_one_line(self):
        line, state = self.drive({"FAKE_MODES": json.dumps({"S1": "block", "S2": "stop"}),
                                  "FAKE_AWAIT": json.dumps({"S1": "S2"}), "FAKE_SLEEP": json.dumps({"S2": 2})})
        self.assertTrue(line.startswith("STATUS: stage-blocked · S1 is blocked"), line)
        self.assertIn(" · also stage-stopped: S2 stopped short of `done`", line)
        self.assertEqual([s["status"] for s in state["stops"]], ["stage-blocked", "stage-stopped"])

    def test_a_limit_hit_beside_a_running_stage_waits_for_it_then_the_reset(self):
        clock = FakeClock()
        reset = clock.now + 3600
        line, state = self.drive({"FAKE_MODES": json.dumps({"S1": "limit"}), "FAKE_RESET": str(int(reset)),
                                  "FAKE_AWAIT": json.dumps({"S1": "S2"}), "FAKE_SLEEP": json.dumps({"S2": 3})}, clock=clock)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual([(w["id"], w["why"]) for w in state["waits"]], [("S1", "limit")])
        self.assertEqual(self.outcomes(state)[:2], [("S1", "stage-limited"), ("S2", "done")])
        self.assertIn(("S1", "done"), self.outcomes(state))
        self.assertGreaterEqual(self.span("S3")[1], self.span("S2")[2], "S3 started while the limit was out")
        self.assertGreaterEqual(clock.now, reset + prl.RESET_MARGIN_SECONDS)

    def test_a_git_timeout_lets_the_stages_in_flight_end_unread(self):
        calls, real = [], prl.PlanSource.refresh

        def refresh(source):
            # Fetches: before S1, before S2, before S3 (held: two in flight), then
            # the one reading S1's result while S2 still runs, which never answers.
            calls.append(1)
            if len(calls) == 4:
                raise prl.GitTimeout("`git fetch --quiet origin plan-demo` gave no answer in 120 s")
            return real(source)

        with mock.patch.object(prl.PlanSource, "refresh", refresh):
            line, state = self.drive({"FAKE_AWAIT": json.dumps({"S1": "S2"}),
                                      "FAKE_SLEEP": json.dumps({"S1": 3, "S2": 8})})
        self.assertTrue(line.startswith("STATUS: git-timeout"), line)
        self.assertIn("S2 ran on to its end unread", line)
        self.assertEqual(sorted(self.outcomes(state)), [("S1", "unread"), ("S2", "unread")])
        self.assertEqual(sorted(e for e in self.events() if "finished" in e),
                         ["S1 finished: unread", "S2 finished: unread"])
        self.assertEqual(state["in_flight"], [])
        self.assertEqual({s[0] for s in self.spans()}, {"S1", "S2"})

    def test_resume_takes_several_stages(self):
        (self.repo / ".plan" / "LEDGER.md").write_text(wide_ledger(S1="doing", S2="doing"), encoding="utf-8")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-am", "doing")
        line, state = self.drive(resume="S1,S2", env={"FAKE_AWAIT": json.dumps({"S1": "S2"})})
        self.assertEqual([s[0] for s in self.spans()[:2]], ["S1", "S2"])
        self.assertLess(self.span("S2")[1], self.span("S1")[2])
        self.assertIn(("S1", "done"), self.outcomes(state))
        self.assertIn(("S2", "done"), self.outcomes(state))

    def test_starts_are_staggered(self):
        clock = FakeClock()
        line, state = self.drive({"FAKE_AWAIT": json.dumps({"S1": "S2"})}, clock=clock, stagger=60)
        self.assertIn(60, clock.slept)
        self.assertLess(self.span("S2")[1], self.span("S1")[2])

    def next_out(self, *args, cap="8", free=64_000.0):
        with mock.patch.dict(os.environ, {"CLAUDE_STAGE_MAX_PARALLEL": cap}), \
                mock.patch.object(prl, "free_memory_mb", lambda: free), \
                contextlib.redirect_stdout(out := io.StringIO()):
            prl.main(["next", "--repo", str(self.repo), *args])
        return json.loads(out.getvalue())

    def test_next_names_the_stages_that_start_together(self):
        data = self.next_out()
        self.assertEqual([s["id"] for s in data["runnable"]], ["S1", "S2", "S3", "S4"])
        self.assertEqual((data["runnable"][2]["model"], data["runnable"][2]["gate"]), ("sonnet", "local"))
        self.assertEqual(data["start_together"], ["S1", "S2"])
        self.assertEqual(data["stage"]["id"], "S1")
        self.assertEqual(Path(data["events_file"]).resolve(),
                         (prl.state_dir(self.repo, "plan-demo") / prl.EVENTS_FILE).resolve())
        data = self.next_out("--usage-percent", "92", "--usage-resets-at", str(int(prl.time.time()) + 3600))
        self.assertEqual(data["start_together"], [])

    def test_next_keeps_to_the_cap_and_the_memory(self):
        data = self.next_out(cap="1")
        self.assertEqual(data["start_together"], ["S1"])
        self.assertEqual(data["resources"], {"free_mb": 64000, "max_parallel": 1,
                                             "from": "CLAUDE_STAGE_MAX_PARALLEL"})
        self.assertEqual(self.next_out(free=100.0)["start_together"], ["S1"])
        self.assertEqual(self.next_out(free=None)["start_together"], ["S1", "S2"])

    def test_the_cap_runs_stages_one_at_a_time(self):
        line, state = self.drive({"CLAUDE_STAGE_MAX_PARALLEL": "1", "FAKE_SLEEP": json.dumps({"S1": 1})})
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(self.most_at_once(), 1)
        self.assertEqual(len(state["stages"]), 5)
        self.assertEqual(state["settings"]["max_parallel"], 1)
        self.assertIn("at most 1 at once (CLAUDE_STAGE_MAX_PARALLEL)", state["resources"]["line"])

    def test_short_memory_holds_a_start_until_a_stage_ends(self):
        line, state = self.drive({"FAKE_SLEEP": json.dumps({"S1": 1})}, free=500.0)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(self.most_at_once(), 1)
        self.assertGreaterEqual(self.span("S2")[1], self.span("S1")[2])

    def test_unreadable_memory_leaves_the_cap_to_decide(self):
        line, state = self.drive({"CLAUDE_STAGE_MAX_PARALLEL": "2", "FAKE_AWAIT": json.dumps({"S1": "S2"}),
                                  "FAKE_SLEEP": json.dumps({"S2": 3})}, free=None)
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertLess(self.span("S2")[1], self.span("S1")[2], "S1 and S2 did not run side by side")
        self.assertEqual(self.most_at_once(), 2)
        self.assertIsNone(state["resources"]["free_mb"])

    def test_status_names_a_start_held_for_resources(self):
        self.drive({"CLAUDE_STAGE_MAX_PARALLEL": "1"})
        state = prl.read_json(prl.state_dir(self.repo, "plan-demo") / "status.json")
        state["resources"] = {"line": prl.room_line("S2", 500.0, ["S1"], 2, "half of 4 cores", False)}
        prl.write_json(prl.state_dir(self.repo, "plan-demo") / "status.json", state)
        with contextlib.redirect_stdout(out := io.StringIO()):
            prl.main(["status", "--repo", str(self.repo)])
        self.assertIn("last resources: 1 in flight (S1); at most 2 at once (half of 4 cores); 500 MB free",
                      out.getvalue())
        self.assertIn("S2 is held for resources (memory is short)", out.getvalue())

    def test_a_bad_cap_stops_the_run(self):
        for value in ("0", "two", "-1", "1.5"):
            line, _ = self.drive({"CLAUDE_STAGE_MAX_PARALLEL": value})
            self.assertTrue(line.startswith("STATUS: bad-setting · CLAUDE_STAGE_MAX_PARALLEL"), (value, line))


# --- multi-repository plans (#382) ---------------------------------------------

EXAMPLE = SCRIPTS.parents[2] / "examples" / "multi-repo" / ".plan"
EXAMPLE_URL = "https://git.example.invalid/acme/notify-client.git"
HUB = "notify-hub"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}

# Stands in for `claude -p` on a multi-repository plan: records its argv and
# working folder, then marks its row `done` on the home plan branch and sends
# it to origin (FAKE_MODES {stage: "silent"} does nothing instead).
MULTI_FAKE = textwrap.dedent('''\
    import json, os, re, subprocess, sys
    args = sys.argv[1:]
    prompt = args[args.index("-p") + 1]
    stage = "SF" if prompt.split()[1] == "f" else "S" + prompt.split()[1]
    with open(os.path.join(os.environ["FAKE_ARGV"], stage + ".json"), "w", encoding="utf-8") as fh:
        json.dump({"argv": args, "cwd": os.getcwd()}, fh)
    model = args[args.index("--model") + 1] if "--model" in args else "default"
    print(json.dumps({"type": "system", "subtype": "init", "session_id": "fake-" + stage,
                      "permissionMode": args[args.index("--permission-mode") + 1],
                      "model": "claude-" + model + "-5-5"}), flush=True)
    mode = json.loads(os.environ.get("FAKE_MODES", "{}")).get(stage, "done")
    if mode == "done":
        path = os.path.join(".plan", "LEDGER.md")
        text = open(path, encoding="utf-8").read()
        text = re.sub(r"^(\\| " + stage + r" [^|]+\\| )\\w[\\w-]*", r"\\g<1>done", text, count=1, flags=re.M)
        open(path, "w", encoding="utf-8").write(text)
        subprocess.run(["git", "commit", "-q", "-am", stage + " done"], check=True)
        subprocess.run(["git", "push", "-q", "origin", "HEAD"], check=True)
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": stage + " " + mode, "session_id": "fake-" + stage}), flush=True)
''')


def run_git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, **GIT_ENV})
    if check and r.returncode:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


class MultiRepoBase(unittest.TestCase):
    """The `examples/multi-repo` plan in a home clone `notify-hub` on
    `plan-notify-hub` and a sibling clone `notify-client`, each with a local
    bare remote; the client's origin has `plan-notify-hub`, as bootstrap
    leaves it. S0 lives in `notify-client`; S1 and SF at home."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.top = Path(self.tmp.name).resolve()
        self.work = self.top / "work"
        self.work.mkdir()
        self.client_url = self.bare("notify-client")
        self.client = self.clone(self.client_url, "notify-client")
        self.home = self.work / HUB
        self.home.mkdir()
        run_git(self.home, "init", "-q", "-b", f"plan-{HUB}")
        __import__("shutil").copytree(EXAMPLE, self.home / ".plan")
        plan = (EXAMPLE / "PLAN.md").read_text(encoding="utf-8").replace(EXAMPLE_URL, self.client_url)
        (self.home / ".plan" / "PLAN.md").write_text(plan, encoding="utf-8")
        run_git(self.home, "add", "-A")
        run_git(self.home, "commit", "-q", "-m", "plan")
        run_git(self.home, "remote", "add", "origin", self.bare(HUB))
        run_git(self.home, "push", "-q", "origin", f"plan-{HUB}")
        run_git(self.home, "fetch", "-q", "origin")
        self.fake = self.top / "fake_claude.py"
        self.fake.write_text(MULTI_FAKE, encoding="utf-8")
        self.argv_dir = self.top / "argv"
        self.argv_dir.mkdir()

    def bare(self, name):
        path = self.top / "remotes" / f"{name}.git"
        path.mkdir(parents=True)
        run_git(path, "init", "-q", "--bare")
        return str(path)

    def clone(self, url, name, plan_branch=True):
        """A sibling clone of `url` with one commit; its origin gets
        `plan-notify-hub` unless `plan_branch` is False."""
        path = self.work / name
        run_git(self.top, "clone", "-q", url, str(path))
        (path / "README.md").write_text(f"{name}\n", encoding="utf-8")
        run_git(path, "add", "-A")
        run_git(path, "commit", "-q", "-m", "init")
        run_git(path, "push", "-q", "origin", "HEAD:refs/heads/" + (f"plan-{HUB}" if plan_branch else "main"))
        run_git(path, "fetch", "-q", "origin")
        return path

    def set_plan(self, text):
        (self.home / ".plan" / "PLAN.md").write_text(text, encoding="utf-8")
        run_git(self.home, "commit", "-q", "-am", "plan change")
        run_git(self.home, "push", "-q", "origin", f"plan-{HUB}")

    def drive(self, modes=None):
        config = self.top / "config"
        config.mkdir(exist_ok=True)
        env = {"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "", "CLAUDE_CONFIG_DIR": str(config),
               "CLAUDE_STAGE_MAX_PARALLEL": "8", "FAKE_ARGV": str(self.argv_dir),
               "FAKE_MODES": json.dumps(modes or {}), **GIT_ENV}
        with mock.patch.dict(os.environ, env):
            driver = prl.Driver(self.home, dict(os.environ),
                                launcher_argv=[sys.executable, str(self.fake)], grace_seconds=0)
            driver.stagger = 0
            driver.free_memory = lambda: 64_000.0
            line = driver.run()
        self.driver = driver
        return line, prl.read_json(driver.status_path)

    def launched(self, sid):
        path = self.argv_dir / f"{sid}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def events(self):
        return (prl.state_dir(self.home, f"plan-{HUB}") / prl.EVENTS_FILE).read_text(encoding="utf-8").splitlines()


class MultiRepoLaunch(MultiRepoBase):
    def test_a_stage_in_another_repository_starts_through_multi_repo_start(self):
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: plan-complete"), line)
        branch, worktree = f"plan-{HUB}-s0", self.work / f"notify-client-{HUB}-s0"
        # The worktree comes from the sibling clone, its branch cut from the client's plan branch.
        self.assertEqual(run_git(worktree, "rev-parse", "--abbrev-ref", "HEAD"), branch)
        self.assertEqual(Path(run_git(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir")),
                         self.client / ".git")
        self.assertEqual(run_git(self.client, "rev-parse", f"refs/heads/{branch}"),
                         run_git(self.client, "rev-parse", f"refs/remotes/origin/plan-{HUB}"))
        # Its location row was committed on the home plan branch and sent to origin before S0 ran.
        log = run_git(self.home, "log", "--format=%s", f"origin/plan-{HUB}")
        self.assertIn(f"chore(plan): S0 starts in notify-client on {branch}", log.splitlines())
        subjects = log.splitlines()  # newest first
        self.assertGreater(subjects.index(f"chore(plan): S0 starts in notify-client on {branch}"),
                           subjects.index("S0 done"))
        ledger = run_git(self.home, "show", f"origin/plan-{HUB}:.plan/LEDGER.md")
        self.assertEqual(prl.mr.parse_records(ledger),
                         {"S0": {"repo": "notify-client", "branch": branch, "pr": ""}})
        self.assertEqual([(s["id"], s["outcome"]) for s in state["stages"]],
                         [("S0", "done"), ("S1", "done"), ("SF", "done")])

    def test_the_launched_command_carries_the_sibling_paths(self):
        self.drive()
        s0, s1 = self.launched("S0"), self.launched("S1")
        worktree = self.work / f"notify-client-{HUB}-s0"
        argv = s0["argv"]
        dirs = [argv[i + 1] for i, a in enumerate(argv) if a == "--add-dir"]
        self.assertEqual(dirs, [str(self.client), str(worktree)])
        self.assertEqual(Path(s0["cwd"]).resolve(), self.home)  # the session stays in the home clone
        self.assertNotIn("--add-dir", s1["argv"])  # a home stage is launched as before

    def test_events_and_status_name_the_repository(self):
        _, state = self.drive()
        branch = f"plan-{HUB}-s0"
        events = self.events()
        self.assertIn(f"S0 started (sonnet, medium) in notify-client on {branch}", events)
        self.assertIn(f"S0 finished: done in notify-client on {branch}", events)
        self.assertIn("S1 started (sonnet, medium)", events)
        self.assertIn("S1 finished: done", events)
        s0 = state["stages"][0]
        self.assertEqual((s0["repo"], s0["branch"]), ("notify-client", branch))
        self.assertNotIn("repo", state["stages"][1])
        with contextlib.redirect_stdout(out := io.StringIO()):
            prl.main(["status", "--repo", str(self.home)])
        rows = out.getvalue().splitlines()
        self.assertTrue(any(r.startswith("  S0: done") and r.endswith(f"· in notify-client on {branch}")
                            for r in rows), rows)
        self.assertTrue(any(r.startswith("  S1: done") and "notify-client" not in r for r in rows), rows)

    def test_a_halt_names_the_repository_and_branch(self):
        line, _ = self.drive({"S0": "silent"})
        self.assertTrue(line.startswith("STATUS: stage-dead"), line)
        self.assertIn(f"it lives in notify-client on plan-{HUB}-s0, no PR opened", line)

    def test_a_placement_failure_stops_that_stage(self):
        squatter = self.work / f"notify-client-{HUB}-s0"
        squatter.mkdir()
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: stage-location"), line)
        self.assertIn(str(squatter), line)
        self.assertIsNone(self.launched("S0"))
        self.assertEqual(state["stages"], [])


class MultiRepoStartCheck(MultiRepoBase):
    def test_every_problem_is_reported_at_once_and_nothing_starts(self):
        plan = (self.home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
        other_url = self.bare("elsewhere")
        lib_url = self.bare("notify-lib")
        self.clone(lib_url, "notify-lib", plan_branch=False)
        rows = (f"| notify-client | {other_url} | squash |\n"
                f"| notify-docs | {self.top / 'remotes' / 'notify-docs.git'} | squash |\n"
                f"| notify-lib | {lib_url} | squash |\n")
        plan = plan.replace(f"| notify-client | {self.client_url} | squash |\n", rows)
        self.set_plan(plan)
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: repo-check · 3 problems"), line)
        self.assertIn(f"{self.client} has origin {self.client_url}, but", line)   # origin mismatch
        self.assertIn(f"no clone at {self.work / 'notify-docs'}", line)            # clone missing
        self.assertIn(f"{self.work / 'notify-lib'} has no origin/plan-{HUB}", line)  # plan branch missing
        self.assertEqual(state["stages"], [])
        self.assertEqual(list(self.argv_dir.iterdir()), [])

    def test_a_clone_that_is_not_a_git_repository_is_named(self):
        __import__("shutil").rmtree(self.client / ".git")
        problems = prl.check_repos(self.home, (self.home / ".plan" / "PLAN.md").read_text(encoding="utf-8"), HUB)
        self.assertEqual(problems, [f"repo notify-client: {self.client} is not a git repository"])

    def test_a_sound_plan_has_no_problems(self):
        plan = (self.home / ".plan" / "PLAN.md").read_text(encoding="utf-8")
        self.assertEqual(prl.check_repos(self.home, plan, HUB), [])

    def test_a_plan_without_repositories_makes_no_git_call(self):
        with mock.patch.object(prl, "git") as called:
            self.assertEqual(prl.check_repos(self.home, PLAN, "demo"), [])
        called.assert_not_called()


class MultiRepoPrState(MultiRepoBase):
    """The halt text reads a recorded PR's state through `multi_repo`'s
    `pr_state`, with `gh` stubbed; the row URL must be a hosted one."""
    PR = "https://git.example.invalid/acme/notify-client/pull/7"

    class Source:
        def read(self, name):
            return (EXAMPLE / name).read_text(encoding="utf-8")

    def where(self, returncode=0, stdout="", stderr=""):
        driver = prl.Driver(self.home, {})
        driver.run_cmd = lambda cmd, **kw: __import__("types").SimpleNamespace(
            returncode=returncode, stdout=stdout, stderr=stderr)
        record = {"id": "S0", "repo": "notify-client", "branch": f"plan-{HUB}-s0", "pr": self.PR}
        return driver.where_halt(record, self.Source())

    def test_an_open_pr_is_named_with_its_state(self):
        data = {"state": "OPEN", "baseRefName": f"plan-{HUB}", "headRefName": f"plan-{HUB}-s0",
                "headRepositoryOwner": {"login": "acme"}, "mergedAt": None}
        self.assertEqual(self.where(stdout=json.dumps(data)),
                         f"; it lives in notify-client on plan-{HUB}-s0, PR {self.PR} (open)")

    def test_an_unreadable_state_is_said_not_guessed(self):
        text = self.where(returncode=1, stderr="HTTP 401")
        self.assertIn(f"PR {self.PR} (its state is unknown:", text)
        self.assertIn("HTTP 401", text)


class SeveralPlans(LoopBase):
    def test_several_plan_branches_stop_and_are_named(self):
        self.git("branch", "-m", "main")
        for name in ("plan-alpha", "plan-beta", "plan-alpha-s0", "plan-beta-s2-redo-1"):
            self.git("branch", name)
        line, _ = self.drive()
        self.assertEqual(line, "STATUS: several-plans · main is checked out and this clone has several plan "
                               "branches (plan-alpha, plan-beta); check out the one to run (`git switch "
                               "<branch>`), then run /plan-run-local again")
        with contextlib.redirect_stderr(err := io.StringIO()):
            self.assertEqual(prl.main(["next", "--repo", str(self.repo)]), 2)
        self.assertIn("several plan branches (plan-alpha, plan-beta)", err.getvalue())

    def test_one_plan_branch_is_named_in_the_protected_refusal(self):
        self.git("branch", "-m", "main")
        self.git("branch", "plan-alpha")
        line, _ = self.drive()
        self.assertEqual(line, "STATUS: protected-branch · main is protected; check out plan-alpha")

    def test_the_checked_out_plan_branch_is_the_plan(self):
        self.git("branch", "plan-other")
        line, state = self.drive()
        self.assertTrue(line.startswith("STATUS: gated"), line)
        self.assertEqual(state["plan_branch"], "plan-demo")


if __name__ == "__main__":
    unittest.main()

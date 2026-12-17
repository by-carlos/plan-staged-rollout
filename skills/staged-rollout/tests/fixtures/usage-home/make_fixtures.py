#!/usr/bin/env python3
"""Regenerate the made-up session logs under this folder's `.claude/`.

Every log here is invented: the paths, ids, prompts and code are fixtures for
`test_usage_report.py`, which checks that none of them reach the report. Run
this only to change the fixtures; the tests read the files it writes.

    python3 skills/staged-rollout/tests/fixtures/usage-home/make_fixtures.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLAUDE = HERE / ".claude"
PROJECTS = CLAUDE / "projects"
CACHE = "/home/dev/.claude/plugins/cache/fixture-market/plan-staged-rollout/0.25.3"

ALPHA = "-home-dev-work-alpha"
ALPHA_TREE = "-home-dev-work-alpha--claude-worktrees-brave-otter"
BETA = "-home-dev-work-beta"

PLANNING = "11111111-1111-4111-8111-111111111111"
RUNNER = "22222222-2222-4222-8222-222222222222"
STAGE_A = "33333333-3333-4333-8333-333333333333"
STAGE_B = "44444444-4444-4444-8444-444444444444"
HAND_STAGE = "55555555-5555-4555-8555-555555555555"
BASELINE = "66666666-6666-4666-8666-666666666666"
OLD_FORMAT = "77777777-7777-4777-8777-777777777777"


class Log:
    def __init__(self, sid: str, cwd: str, day: str = "2026-12-01", hour: int = 10,
                 entrypoint: str = "claude-desktop", attribution: bool = True):
        self.sid, self.cwd, self.entry, self.attribution = sid, cwd, entrypoint, attribution
        self.rows: list[dict] = []
        self.minute = 0
        self.day, self.hour = day, hour
        self.n = 0

    def stamp(self, minutes: int = 1) -> str:
        self.minute += minutes
        return f"{self.day}T{self.hour + self.minute // 60:02d}:{self.minute % 60:02d}:00.000Z"

    def base(self, kind: str, minutes: int = 1) -> dict:
        self.n += 1
        return {"type": kind, "uuid": f"{self.sid[:8]}-row-{self.n}", "sessionId": self.sid,
                "timestamp": self.stamp(minutes), "cwd": self.cwd, "entrypoint": self.entry,
                "version": "2.1.300", "isSidechain": False}

    def derived(self, parent: str, via: str = "subprocess") -> None:
        self.rows.append({"type": "derived-from", "v": 1, "sessionId": self.sid,
                          "sessions": [{"id": parent, "type": "claude_code_session", "via": via}]})

    def attach(self, attachment: dict) -> None:
        row = self.base("attachment", 0)
        row["attachment"] = attachment
        self.rows.append(row)

    def first_turn(self, style: str | None = "Fixture") -> None:
        self.attach({"type": "hook_success", "hookName": "SessionStart", "hookEvent": "SessionStart",
                     "toolUseID": "start", "command": f"{CACHE}/hooks/run-hook.cmd session-start",
                     "content": "", "stdout": "", "stderr": "", "exitCode": 0, "durationMs": 5})
        self.attach({"type": "prompt_snapshot", "systemPrompt": ["S" * 4000], "tools": [
            {"name": "Bash", "description": "D" * 2000, "schema": {}}]})
        self.attach({"type": "skill_listing", "content": "K" * 2000, "names": ["a"], "isInitial": True})
        self.attach({"type": "instructions", "files": [
            {"type": "User", "path": "/home/dev/.claude/CLAUDE.md", "content": "U" * 800},
            {"type": "Project", "path": f"{self.cwd}/CLAUDE.md", "content": "P" * 1200},
            {"type": "AutoMem", "path": "/home/dev/.claude/projects/x/memory/MEMORY.md", "content": "M" * 400}]})
        self.attach({"type": "hook_additional_context", "hookName": "SessionStart", "hookEvent": "SessionStart",
                     "toolUseID": "start", "content": ["H" * 400]})
        if style:
            self.attach({"type": "output_style_instructions", "style": {"name": style, "prompt": "O" * 1600}})

    def user(self, text: str, human: bool = True, minutes: int = 1, origin: bool = True) -> None:
        row = self.base("user", minutes)
        row["message"] = {"role": "user", "content": text}
        row["promptId"] = f"p-{self.n}"
        if origin:
            row["origin"] = {"kind": "human" if human else "peer"}
        self.rows.append(row)

    def assistant(self, mid: str, blocks: list[dict], usage: dict | None, skill: str | None = None,
                  minutes: int = 1, repeat: int = 1) -> None:
        for i in range(repeat):  # streaming repeats one message across rows
            row = self.base("assistant", minutes if i == 0 else 0)
            message = {"id": mid, "role": "assistant", "model": "claude-sonnet-5-5", "content": blocks}
            if usage is not None:
                message["usage"] = usage
            row["message"] = message
            row["perTurnEffort"] = "medium"
            if self.attribution:
                row["attributionSkill"] = skill
                row["attributionPlugin"] = skill.split(":")[0] if skill and ":" in skill else None
            self.rows.append(row)

    def result(self, tool_id: str, text: str, decision: dict | None = None, error: bool = False) -> None:
        row = self.base("user", 0)
        row["message"] = {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tool_id, "content": text, "is_error": error}]}
        row["toolUseResult"] = {"stdout": "", "stderr": ""} if not error else text
        row["sourceToolAssistantUUID"] = "x"
        if decision is not None:
            row["permissionDecision"] = decision
        self.rows.append(row)

    def write(self, folder: str) -> Path:
        path = PROJECTS / folder / f"{self.sid}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in self.rows), encoding="utf-8")
        return path


def usage(inp: int, out: int, read: int, write: int) -> dict:
    return {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": read,
            "cache_creation_input_tokens": write}


def tool(tid: str, name: str, **inp) -> dict:
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


ACCEPT = {"decision": "accept", "source": "config", "reasonType": "rule"}
HOOK_REJECT = {"decision": "reject", "source": "hook", "reasonType": "hook", "reasonCode": "hook:PreToolUse"}


def planning() -> None:
    log = Log(PLANNING, "/home/dev/work/alpha")
    log.first_turn()
    log.user("<command-message>plan-staged-rollout:plan-stages</command-message>\n"
             "<command-name>/plan-staged-rollout:plan-stages</command-name>\n"
             "<command-args>SECRET-PROMPT-PLANNING build the widget</command-args>")
    log.assistant("msg_plan_1", [tool("tu_p1", "Write", file_path="/home/dev/work/alpha/.plan/PLAN.md",
                                      content="SECRET-CODE-PLAN")],
                  usage(10, 200, 1000, 5000), skill="plan-staged-rollout:plan-stages", repeat=2)
    log.result("tu_p1", "ok", ACCEPT)
    log.assistant("msg_plan_2", [tool("tu_p2", "Agent", prompt="review the plan")],
                  usage(5, 100, 6000, 500), skill="plan-staged-rollout:plan-stages")
    log.result("tu_p2", "ok", ACCEPT)
    log.assistant("msg_plan_3", [{"type": "text", "text": "SECRET-ANSWER done"}],
                  usage(5, 50, 6500, 100), skill="plan-staged-rollout:plan-stages")
    log.write(ALPHA)
    sub = Log("agent-fixture", "/home/dev/work/alpha")
    sub.assistant("msg_sub_1", [{"type": "text", "text": "SECRET-SUBAGENT"}], usage(1, 10, 100, 1000))
    path = PROJECTS / ALPHA / PLANNING / "subagents" / "agent-fixture.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in sub.rows), encoding="utf-8")


def runner() -> None:
    log = Log(RUNNER, "/home/dev/work/alpha", hour=11)
    log.first_turn()
    log.user("<command-message>plan-staged-rollout:plan-run-local</command-message>\n"
             "<command-name>/plan-staged-rollout:plan-run-local</command-name>")
    log.assistant("msg_run_1", [tool("tu_r1", "Bash", command=f"python3 {CACHE}/skills/staged-rollout/scripts/plan_run_local.py start")],
                  usage(10, 100, 2000, 3000), skill="plan-staged-rollout:plan-run-local")
    log.result("tu_r1", "STATUS running", ACCEPT)
    log.assistant("msg_run_2", [{"type": "text", "text": "watching"}], usage(5, 20, 5000, 100),
                  skill="plan-staged-rollout:plan-run-local", minutes=30)
    log.write(ALPHA)


def launched_stage(sid: str, number: int, hour: int) -> None:
    log = Log(sid, "/home/dev/work/alpha", hour=hour, entrypoint="sdk-cli")
    log.derived(RUNNER)
    log.first_turn()
    log.user(f"/plan-staged-rollout:stage-run {number} --unattended --runner local", human=False)
    log.assistant(f"msg_st{number}_1", [tool(f"tu_s{number}a", "Read", file_path="/home/dev/work/alpha/.plan/LEDGER.md")],
                  usage(10, 100, 3000, 2000), skill="plan-staged-rollout:stage-run", repeat=3)
    log.result(f"tu_s{number}a", "ledger", ACCEPT)
    log.assistant(f"msg_st{number}_2", [tool(f"tu_s{number}b", "Edit", file_path="/home/dev/work/alpha/src/app.py",
                                             old_string="SECRET-CODE-OLD", new_string="SECRET-CODE-NEW")],
                  usage(5, 300, 5000, 400), skill="plan-staged-rollout:stage-run")
    log.result(f"tu_s{number}b", "ok", ACCEPT)
    log.write(ALPHA)


def hand_stage() -> None:
    log = Log(HAND_STAGE, "/home/dev/work/alpha/.claude/worktrees/brave-otter", day="2026-12-02")
    log.first_turn()
    log.user("<command-message>plan-staged-rollout:stage-run</command-message>\n"
             "<command-name>/plan-staged-rollout:stage-run</command-name>\n<command-args>3</command-args>")
    log.assistant("msg_hs_1", [tool("tu_h1", "Bash", command="git push origin main  # SECRET-CODE-PUSH")],
                  usage(10, 100, 3000, 2000), skill="plan-staged-rollout:stage-run")
    log.result("tu_h1", "Error: PreToolUse:Bash hook error: A push to the protected branch needs approval first.",
               HOOK_REJECT, error=True)
    log.assistant("msg_hs_2", [tool("tu_h2", "Bash", command="git push origin feat/x")],
                  usage(5, 50, 5200, 100), skill="plan-staged-rollout:stage-run")
    log.result("tu_h2", "pushed", ACCEPT)
    log.assistant("msg_hs_3", [tool("tu_h3", "AskUserQuestion", questions=[
        {"header": "Merge?", "question": "SECRET-QUESTION merge the stage now?",
         "options": [{"label": "Merge now"}, {"label": "Not yet"}]}])],
                  usage(5, 80, 5400, 100), skill="plan-staged-rollout:stage-run")
    log.result("tu_h3", "Merge now", ACCEPT)
    log.user("go", minutes=3)
    log.assistant("msg_hs_4", [{"type": "text", "text": "merged"}], usage(5, 20, 5600, 50),
                  skill="plan-staged-rollout:stage-run")
    log.write(ALPHA_TREE)


def baseline() -> None:
    log = Log(BASELINE, "/home/dev/work/beta", day="2026-12-03")
    log.first_turn(style="Fixture")
    log.user("SECRET-PROMPT-BASELINE fix the tests please")
    log.assistant("msg_b_1", [tool("tu_b1", "AskUserQuestion", questions=[
        {"header": "Approach", "question": "SECRET-QUESTION-BASELINE which approach?",
         "options": [{"label": "A"}, {"label": "B"}]}])], usage(10, 60, 2000, 1500))
    log.result("tu_b1", "A", ACCEPT)
    log.assistant("msg_b_2", [{"type": "text", "text": "done"}], usage(5, 40, 3500, 50))
    log.write(BETA)


def old_format() -> None:
    """A log from an older Claude Code: no origin, no attribution, no permission
    decision, no usage. Every figure that needs one is unmeasured."""
    log = Log(OLD_FORMAT, "/home/dev/work/beta", day="2026-12-04", attribution=False)
    log.user("<command-message>fixture-tools:helper</command-message>\n"
             "<command-name>/fixture-tools:helper</command-name>", origin=False)
    log.assistant("msg_o_1", [tool("tu_o1", "AskUserQuestion", questions=[
        {"header": "Proceed?", "question": "SECRET-QUESTION-OLD go on?", "options": [{"label": "Yes"}]}])], None)
    log.result("tu_o1", "Yes")
    log.write(BETA)


def config() -> None:
    (CLAUDE / "settings.json").write_text(json.dumps({
        "model": "sonnet", "effortLevel": "medium", "outputStyle": "Fixture", "cleanupPeriodDays": 30,
        "enabledPlugins": {"plan-staged-rollout@fixture-market": True},
        "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "/home/dev/bin/guard"}]}]},
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (CLAUDE / "CLAUDE.md").write_text("# Fixture user instructions\n", encoding="utf-8")
    memory = PROJECTS / ALPHA / "memory"
    memory.mkdir(parents=True, exist_ok=True)
    (memory / "MEMORY.md").write_text("- fixture memory\n", encoding="utf-8")
    plugin = CLAUDE / "plugins" / "cache" / "fixture-market" / "plan-staged-rollout" / "0.25.3"
    (plugin / "hooks").mkdir(parents=True, exist_ok=True)
    (plugin / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {
        "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "guard"}]}],
        "SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "start"}]}],
    }}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (plugin / ".mcp.json").write_text(json.dumps({"mcpServers": {"fixture-docs": {"command": "x"}}}) + "\n",
                                      encoding="utf-8")
    (HERE / ".claude.json").write_text(json.dumps({"mcpServers": {"fixture-search": {"command": "y"}},
                                                    "projects": {"/home/dev/work/alpha": {"mcpServers": {}}}},
                                                   indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # installed_plugins.json needs an absolute installPath, so the tests write
    # it into their temporary copy of this folder.


def main() -> None:
    if CLAUDE.exists():
        shutil.rmtree(CLAUDE)
    PROJECTS.mkdir(parents=True)
    planning()
    runner()
    launched_stage(STAGE_A, 1, 12)
    launched_stage(STAGE_B, 2, 13)
    hand_stage()
    baseline()
    old_format()
    config()


if __name__ == "__main__":
    main()

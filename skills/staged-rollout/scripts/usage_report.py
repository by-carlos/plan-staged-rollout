#!/usr/bin/env python3
"""Build one shareable usage report from local Claude Code session logs.

`/plan-usage-report` runs this script and nothing else touches the logs: the
model reads only the JSON this writes. Doing every count here is what makes two
reports comparable -- from two machines, two users or two plugin versions --
which a prompt that writes throwaway scripts each time cannot promise.

What it reads, read-only, and nothing else:

  * every `<home>/.claude/projects/*/*.jsonl` session transcript (and the same
    under any `<home>/.claude-*` profile), with the subagent transcripts beside
    each one in `<session id>/subagents/`;
  * Claude Code's own configuration, for the environment inventory:
    `<home>/.claude/settings.json`, `<home>/.claude.json`, the installed
    plugins list and each installed plugin's hooks and MCP files, the user
    `CLAUDE.md` and the memory folders (sizes only).

What it writes: `usage-report.md` and `usage-report.json` in `--out-dir`,
nothing else, and one JSON line on stdout naming them with the headline
figures. No network.

Privacy is part of the contract, and checked before anything is written: no
code, no quoted prompt or question, no file path, no session id and no project
name. Projects become P1, P2... (worktrees of one repository count as one
project); sessions become P1-S1, P1-S2... A report that still matches a path
shape or a raw project folder name is refused with exit code 3.

A field a transcript does not carry is reported as unmeasured, never guessed:
each figure that depends on one says over how many sessions it was measured.
Older Claude Code versions write fewer fields, so the "Measured fields" table
says what every figure rests on.

Rules shared with `effortlog.py` (token fields, the active-time gap cap, how an
operator message is recognised, the dialog tool) are imported from it, so the
two never disagree about what a session spent.

Invoke as `python3 <path>/usage_report.py --out-dir <dir> [--since YYYY-MM-DD]
[--home <dir>]`. Exit codes: 0 written, 2 usage/IO failure, 3 privacy guard.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import effortlog as el  # noqa: E402

# Bump when a figure's meaning or the JSON shape changes, so merged reports
# from several machines can tell which rules produced each one.
REPORT_VERSION = "1.0.0"

PLUGIN = "plan-staged-rollout"
KIND_BY_COMMAND = {
    "plan-stages": "planning",
    "stage-run": "stage",
    "plan-run-local": "runner",
    "plan-run-cloud": "runner",
    "plan-close": "close",
}
KINDS = ("planning", "stage", "runner", "close", "other", "baseline")
KIND_LABEL = {
    "planning": "planning", "stage": "stage", "runner": "runner", "close": "close",
    "other": "other plugin use", "baseline": "baseline (no plugin)",
}
COMMAND_RE = re.compile(
    r"(?:<command-(?:name|message)>\s*/?|^\s*/)(?:" + PLUGIN + r":)?"
    r"(stage-run|plan-stages|plan-run-local|plan-run-cloud|plan-close)\b", re.M)
PLUGIN_COMMAND_RE = re.compile(r"<command-(?:name|message)>\s*/?" + PLUGIN + r":")
INVOKED_RE = re.compile(r"<command-(?:message|name)>\s*/?([\w:.-]+)\s*</command-")
# Claude Code's own slash commands: typing one does not make it the source
# of the questions that follow.
BUILTIN_COMMANDS = frozenset((
    "add-dir", "agents", "autocompact", "clear", "compact", "config", "context", "cost", "doctor",
    "effort", "exit", "export", "fast", "help", "hooks", "ide", "init", "login", "logout", "mcp",
    "memory", "model", "permissions", "plugin", "reload-plugins", "resume", "rewind", "status",
    "theme", "usage", "vim"))
SKILL_NAME_RE = re.compile(r"[^\w:.-]")
RUNNER_FLAG_RE = re.compile(r"--runner\s+(local|cloud)\b")
VERSION_RE = re.compile(r"plugins[/\\]+cache[/\\]+[^/\\\"']+[/\\]+" + PLUGIN + r"[/\\]+(\d+\.\d+\.\d+)")
PLUGIN_PATH_RE = re.compile(r"plugins[/\\]+cache[/\\]+[^/\\\"']+[/\\]+([^/\\\"']+)[/\\]")
HOOK_ERROR_RE = re.compile(r"(\w+):([\w*|.-]+) hook error:\s*(.*)", re.S)
WORKTREE_SUFFIX_RE = re.compile(r"--claude-worktrees-.*$")
PATH_SHAPE_RE = re.compile(r"(/home/|/Users/|/root/|[A-Za-z]:\\|~/|\.jsonl\b)")

# The plugin's own bookkeeping: a tool call that touches `.plan/` or runs one
# of these scripts. Its tokens are the requests whose every tool call is one.
BOOKKEEPING_SCRIPTS = ("preflight.py", "finish.py", "effortlog.py", "ledger_slice.py",
                       "estimates.py", "parked.py", "artifacts_check.py", "renumber_stages.py")
PLAN_DIR_RE = re.compile(r"(^|[/\\\"' ])\.plan([/\\\"']|$)")

# Question categories: the first pattern that matches the dialog's headers and
# question text wins. Keyword matching, so approximate by design; the text
# itself never leaves this script.
QUESTION_CATEGORIES = (
    ("merge", re.compile(r"\bmerg|fusion", re.I)),
    ("push or publish", re.compile(r"\bpush|publish|post it|\bpost\b|open (the|a) (pr|pull)|file it|comment", re.I)),
    ("model or effort switch", re.compile(r"\bmodel|effort|switch|tier\b", re.I)),
    ("scope or plan", re.compile(r"split|scope|stage|\bplan\b|resume|how\?", re.I)),
    ("close or clean up", re.compile(r"\bclose|archive|delete|clean", re.I)),
    ("go-ahead or confirm", re.compile(r"proceed|continue|go ahead|confirm|approve|\bok\b|start", re.I)),
)
GO_AHEAD_RE = re.compile(
    r"^(go|\.|ok|okay|yes|y|yep|sure|s[ií]|dale|continue|continua|contin[uú]a|proceed|go ahead|"
    r"do it|adelante|sigue|segu[ií]|merge|merge it|lgtm|approved?|run it|next)[\s.!]*$", re.I)
TAG_RE = re.compile(r"<[^>]+>")

FIRST_TURN_SOURCES = ("system prompt and tools", "skill listing", "deferred tool names",
                      "MCP instructions", "agent listing", "CLAUDE.md", "memory",
                      "hook injections", "output style", "other reminders")
CHARS_PER_TOKEN = 4  # a rough, documented estimate for the first-turn breakdown


def median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values)) if values else None


def total_tokens(tokens: dict) -> int:
    return sum(tokens.values())


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def fingerprint(message: str) -> str:
    """A stable six-character tag for a hook's message, so two denials by the
    same hook group together while the message itself is never written."""
    first = message.strip().splitlines()[0] if message.strip() else ""
    norm = re.sub(r"\S*[/\\]\S*", "<p>", first.lower())
    norm = re.sub(r"\d+", "0", norm)
    norm = re.sub(r"\s+", " ", norm).strip()[:80]
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:6]


def question_category(tool_input: dict) -> str:
    parts = []
    for q in tool_input.get("questions") or []:
        if isinstance(q, dict):
            parts += [str(q.get("header") or ""), str(q.get("question") or "")]
    text = " ".join(parts)
    for name, pattern in QUESTION_CATEGORIES:
        if pattern.search(text):
            return name
    return "other"


def denial_group(decision: dict) -> str:
    source = decision.get("source") or ""
    code = str(decision.get("reasonCode") or "")
    if source == "hook" or code.startswith("hook:"):
        return "hook"
    if source.startswith("user_"):
        return "operator declined"
    if code.startswith("classifier") or decision.get("reasonType") == "classifier":
        return "auto-mode classifier"
    if "rule:" in code or decision.get("reasonType") == "rule":
        return "permission rule"
    return "other"


def is_bookkeeping(blob: str) -> bool:
    return bool(PLAN_DIR_RE.search(blob)) or any(s in blob for s in BOOKKEEPING_SCRIPTS)


def operator_text(row: dict) -> str | None:
    """The text of a user row the operator may have written, else None."""
    if row.get("type") != "user" or row.get("isMeta") or row.get("isCompactSummary") \
            or row.get("toolUseResult") or row.get("isSidechain"):
        return None
    return el.row_text((row.get("message") or {}).get("content"))


# ---------------------------------------------------------------- one session

def parse_session(path: Path) -> dict:
    s = {
        "sid": path.stem, "dir": path.parent.name, "start": None, "finish": None,
        "tokens": {k: 0 for k in el.USAGE_KEYS}, "requests": 0, "first_context": None,
        "peak_context": None, "tool_calls": 0, "plan_calls": 0, "bookkeeping_calls": 0,
        "bookkeeping_tokens": 0, "questions": [], "go_ahead": 0, "denials": Counter(),
        "hook_denials": [], "commands": [], "runner_flag": False, "parents": [],
        "plugin_used": False, "versions": Counter(), "entrypoints": Counter(),
        "output_style": None, "efforts": Counter(), "models": Counter(),
        "first_turn": Counter(), "first_turn_seen": set(), "project_claude_md": None,
        "sidechain_tokens": 0, "cwds": set(), "last_invoked": None, "mcp_servers": set(),
        "seen": {k: False for k in ("usage", "origin", "attribution", "permission",
                                    "derived_from", "prompt_snapshot", "timestamp")},
    }
    seen_ids: set[str] = set()
    msg_tools: dict[str, list[str]] = defaultdict(list)
    msg_total: dict[str, int] = {}
    tool_name: dict[str, str] = {}
    tool_bk: dict[str, bool] = {}
    decisions: dict[str, str] = {}
    hook_keys: dict[str, str] = {}
    sequence: list[tuple] = []
    by_origin = fallback = go_origin = go_fallback = 0
    active = 0.0
    previous = None
    first_turn_open = True
    with path.open(encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            if PLUGIN in line:
                for version in VERSION_RE.findall(line):
                    s["versions"][version] += 1
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            kind = row.get("type")
            stamp = row.get("timestamp")
            if isinstance(stamp, str):
                s["seen"]["timestamp"] = True
                s["start"] = s["start"] or stamp
                s["finish"] = stamp
                parsed = el.parse_stamp(stamp)
                if parsed is not None:
                    if previous is not None:
                        gap = (parsed - previous).total_seconds()
                        active += min(max(gap, 0.0), el.ACTIVE_GAP_CAP_SECONDS)
                    previous = parsed
            if isinstance(row.get("cwd"), str):
                s["cwds"].add(row["cwd"])
            if row.get("entrypoint") and kind in ("user", "assistant"):
                s["entrypoints"][row["entrypoint"]] += 1
            if kind == "derived-from":
                s["seen"]["derived_from"] = True
                for entry in row.get("sessions") or []:
                    if isinstance(entry, dict) and entry.get("via") == "subprocess" and entry.get("id"):
                        s["parents"].append(entry["id"])
                continue
            if kind == "attachment":
                if first_turn_open:
                    first_turn_source(s, row.get("attachment") or {})
                continue
            if kind == "assistant":
                parse_assistant(s, row, seen_ids, msg_tools, msg_total, tool_name, tool_bk, sequence)
                if s["first_context"] is not None:
                    first_turn_open = False
                continue
            if kind != "user":
                continue
            decision = row.get("permissionDecision")
            if isinstance(decision, dict):
                s["seen"]["permission"] = True
                for block in (row.get("message") or {}).get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        tid = block.get("tool_use_id")
                        decisions[tid] = decision.get("decision")
                        if decision.get("decision") == "reject":
                            group = denial_group(decision)
                            s["denials"][group] += 1
                            if group == "hook":
                                hook_keys[tid] = hook_key(text_of(block.get("content")), tool_name.get(tid))
            text = operator_text(row)
            if text is None:
                continue
            for match in COMMAND_RE.finditer(text):
                s["commands"].append(match.group(1))
            invoked = INVOKED_RE.search(text)
            if invoked and invoked.group(1) not in BUILTIN_COMMANDS:
                s["last_invoked"] = invoked.group(1)
            if PLUGIN_COMMAND_RE.search(text):
                s["plugin_used"] = True
            if RUNNER_FLAG_RE.search(text):
                s["runner_flag"] = True
            plain = TAG_RE.sub(" ", text).strip()
            go = bool(GO_AHEAD_RE.match(plain))
            origin = row.get("origin")
            human = False
            if isinstance(origin, dict):
                s["seen"]["origin"] = True
                human = origin.get("kind") == "human"
                by_origin += human
                go_origin += human and go
            typed = el.looks_typed(text)
            fallback += typed
            go_fallback += typed and go
            if human or (not s["seen"]["origin"] and typed):
                sequence.append(("human",))
    s["operator_messages"] = by_origin if s["seen"]["origin"] else fallback
    s["go_ahead"] = go_origin if s["seen"]["origin"] else go_fallback
    s["active_minutes"] = round(active / 60) if previous is not None else None
    start, finish = el.parse_stamp(s["start"]), el.parse_stamp(s["finish"])
    s["wall_minutes"] = round((finish - start).total_seconds() / 60) if start and finish else None
    for mid, ids in msg_tools.items():
        if ids and all(tool_bk.get(i) for i in ids):
            s["bookkeeping_tokens"] += msg_total.get(mid, 0)
    # A question rejected before it was shown never reached the operator.
    s["questions"] = [q for q in s["questions"] if decisions.get(q.pop("id")) != "reject"]
    s["hook_denials"] = hook_retries(sequence, tool_name, decisions, hook_keys)
    return s


def hook_key(message: str, tool: str | None) -> str:
    match = HOOK_ERROR_RE.search(message or "")
    if match:
        return f"{match.group(1)}:{match.group(2)} #{fingerprint(match.group(3))}"
    return f"PreToolUse:{tool or 'unknown'} #unparsed"


def hook_retries(sequence, tool_name, decisions, hook_keys) -> list[dict]:
    """For each hook denial: whether the same tool was called again before the
    operator's next message (`retries`, 0 or 1, so a chain of denials counts
    each retry call once), and whether any of those later calls was allowed
    (`resolved`)."""
    out = []
    for index, event in enumerate(sequence):
        if event[0] != "call" or event[1] not in hook_keys:
            continue
        name = event[2]
        retries, resolved = 0, False
        for later in sequence[index + 1:]:
            if later[0] == "human":
                break
            if later[2] != name:
                continue
            retries = 1
            if decisions.get(later[1]) == "accept":
                resolved = True
                break
        out.append({"hook": hook_keys[event[1]], "retries": retries, "resolved": resolved})
    return out


def parse_assistant(s, row, seen_ids, msg_tools, msg_total, tool_name, tool_bk, sequence):
    message = row.get("message") or {}
    if "attributionSkill" in row or "attributionPlugin" in row:
        s["seen"]["attribution"] = True
    if row.get("attributionPlugin") == PLUGIN:
        s["plugin_used"] = True
    if row.get("attributionMcpServer"):
        s["mcp_servers"].add(str(row["attributionMcpServer"]))
    if row.get("perTurnEffort"):
        s["efforts"][row["perTurnEffort"]] += 1
    mid = message.get("id") or row.get("uuid")
    usage = message.get("usage") or {}
    if usage and mid not in seen_ids:
        seen_ids.add(mid)
        tokens = {name: int(usage.get(field, 0) or 0) for name, field in el.USAGE_KEYS.items()}
        if row.get("isSidechain"):
            s["sidechain_tokens"] += total_tokens(tokens)
        else:
            s["seen"]["usage"] = True
            s["requests"] += 1
            for name, value in tokens.items():
                s["tokens"][name] += value
            context = sum(int(usage.get(k, 0) or 0) for k in el.CONTEXT_KEYS)
            if s["first_context"] is None:
                s["first_context"] = context
            s["peak_context"] = max(s["peak_context"] or 0, context)
            msg_total[mid] = total_tokens(tokens)
            if message.get("model"):
                s["models"][message["model"]] += 1
    if row.get("isSidechain"):
        return
    for block in message.get("content") or []:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        tid = block.get("id")
        if not tid or tid in tool_name:
            continue
        name = block.get("name") or "unknown"
        tool_input = block.get("input") if isinstance(block.get("input"), dict) else {}
        blob = json.dumps(tool_input, ensure_ascii=False)
        tool_name[tid] = name
        s["tool_calls"] += 1
        bk = is_bookkeeping(blob)
        tool_bk[tid] = bk
        s["plan_calls"] += bool(PLAN_DIR_RE.search(blob))
        s["bookkeeping_calls"] += bk
        msg_tools[mid].append(tid)
        sequence.append(("call", tid, name))
        if name == "Skill" and tool_input.get("skill"):
            s["last_invoked"] = SKILL_NAME_RE.sub("", str(tool_input["skill"]))[:80] or None
            if s["last_invoked"] and s["last_invoked"].startswith(PLUGIN + ":"):
                s["plugin_used"] = True
        if name.startswith("mcp__"):
            s["mcp_servers"].add(name.split("__")[1])
        if name == el.DIALOG_TOOL:
            if "attributionSkill" in row or "attributionPlugin" in row:
                method = "attribution field"
                source = row.get("attributionSkill") or (
                    f"plugin {row['attributionPlugin']}" if row.get("attributionPlugin") else None)
            else:
                method = "last skill or command invoked"
                source = s["last_invoked"]
            s["questions"].append({"id": tid, "category": question_category(tool_input),
                                   "source": source, "method": method})


def first_turn_source(s, attachment: dict) -> None:
    """Characters each source adds before the first request, by attachment type."""
    kind = attachment.get("type")
    add = s["first_turn"]
    if kind == "prompt_snapshot":
        s["seen"]["prompt_snapshot"] = True
        size = len(json.dumps(attachment.get("systemPrompt") or "", ensure_ascii=False))
        size += len(json.dumps(attachment.get("tools") or [], ensure_ascii=False))
        add["system prompt and tools"] += size
    elif kind == "skill_listing":
        add["skill listing"] += len(str(attachment.get("content") or ""))
    elif kind == "deferred_tools_delta":
        add["deferred tool names"] += len("\n".join(map(str, attachment.get("addedLines") or [])))
    elif kind == "mcp_instructions_delta":
        add["MCP instructions"] += len("\n".join(map(str, attachment.get("addedBlocks") or [])))
    elif kind == "agent_listing_delta":
        add["agent listing"] += len("\n".join(map(str, attachment.get("addedLines") or [])))
    elif kind == "instructions":
        for item in attachment.get("files") or []:
            if not isinstance(item, dict):
                continue
            size = len(str(item.get("content") or ""))
            if item.get("type") == "AutoMem":
                add["memory"] += size
            else:
                add["CLAUDE.md"] += size
                if item.get("type") == "Project":
                    s["project_claude_md"] = (s["project_claude_md"] or 0) + size
    elif kind == "nested_memory":
        add["memory"] += len(str(attachment.get("content") or ""))
    elif kind == "hook_additional_context":
        add["hook injections"] += len(text_of(attachment.get("content")) or str(attachment.get("content") or ""))
    elif kind == "output_style_instructions":
        style = attachment.get("style") or {}
        if isinstance(style, dict):
            s["output_style"] = style.get("name") or s["output_style"]
            add["output style"] += len(str(style.get("prompt") or ""))
    elif isinstance(attachment.get("text"), str) or isinstance(attachment.get("content"), str):
        add["other reminders"] += len(attachment.get("text") or attachment.get("content") or "")
    else:
        return
    s["first_turn_seen"].add(kind)


def subagent_tokens(path: Path) -> tuple[int, int | None]:
    folder = path.parent / path.stem / "subagents"
    files = sorted(folder.glob("*.jsonl")) if folder.is_dir() else []
    return len(files), sum(total_tokens(el.sum_usage(f)["tokens"]) for f in files)


# ---------------------------------------------------------------- the whole set

def project_key(dirname: str) -> str:
    return WORKTREE_SUFFIX_RE.sub("", dirname)


def profile_roots(home: Path) -> list[Path]:
    roots = []
    for candidate in [home / ".claude"] + sorted(home.glob(".claude-*")):
        if (candidate / "projects").is_dir():
            roots.append(candidate / "projects")
    return roots


def collect(home: Path, since: str | None) -> list[dict]:
    sessions = []
    for root in profile_roots(home):
        for path in sorted(root.glob("*/*.jsonl")):
            s = parse_session(path)
            if since and (s["start"] or "") < since:
                continue
            count, sub = subagent_tokens(path)
            s["subagents"] = count
            s["subagent_tokens"] = sub + s.pop("sidechain_tokens")
            s["profile"] = root.parent.name
            sessions.append(s)
    classify(sessions)
    return sessions


def classify(sessions: list[dict]) -> None:
    by_id = {s["sid"]: s for s in sessions}
    for s in sessions:
        kinds = [KIND_BY_COMMAND[c] for c in s["commands"]]
        if kinds:
            s["kind"] = kinds[0]
            s["plugin_used"] = True
        else:
            s["kind"] = "other" if s["plugin_used"] else "baseline"
        s["version"] = (sorted(s["versions"].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
                        if s["versions"] else "unknown")
    for s in sessions:
        s["runner"] = None
        s["launch"] = None
        if s["kind"] != "stage":
            continue
        parent = next((by_id[p] for p in s["parents"] if p in by_id and by_id[p]["kind"] == "runner"), None)
        if parent is not None:
            s["launch"] = "runner, linked"
            s["runner"] = parent["sid"]
        elif s["runner_flag"] or s["parents"]:
            s["launch"] = "runner, runner not in the logs"
        else:
            s["launch"] = "by hand"
    projects = sorted({project_key(s["dir"]) for s in sessions})
    label = {p: f"P{i + 1}" for i, p in enumerate(projects)}
    counters: Counter = Counter()
    for s in sorted(sessions, key=lambda x: (label[project_key(x["dir"])], x["start"] or "", x["sid"])):
        s["project"] = label[project_key(s["dir"])]
        counters[s["project"]] += 1
        s["label"] = f"{s['project']}-S{counters[s['project']]}"
    runner_labels = {}
    for s in sorted((x for x in sessions if x["kind"] == "runner"), key=lambda x: x["label"]):
        runner_labels[s["sid"]] = s["label"]
    for s in sessions:
        if s["runner"]:
            s["runner"] = runner_labels[s["runner"]]


# ---------------------------------------------------------------- config inventory

def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def hook_entries(hooks) -> list[tuple[str, str]]:
    out = []
    if not isinstance(hooks, dict):
        return out
    for event, groups in hooks.items():
        for group in groups if isinstance(groups, list) else []:
            matcher = group.get("matcher", "") if isinstance(group, dict) else ""
            out.append((event, matcher or "*"))
    return out


def inventory(home: Path) -> dict:
    config = home / ".claude"
    settings = read_json(config / "settings.json") or {}
    installed = (read_json(config / "plugins" / "installed_plugins.json") or {}).get("plugins") or {}
    enabled = settings.get("enabledPlugins") or {}
    plugins, hooks, mcp = [], [], defaultdict(set)
    for key in sorted(installed):
        entries = installed[key] if isinstance(installed[key], list) else [installed[key]]
        name, _, market = key.partition("@")
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            plugins.append({"name": name, "marketplace": market, "version": entry.get("version"),
                            "scope": entry.get("scope"), "enabled": bool(enabled.get(key))})
            root = Path(entry.get("installPath") or "")
            if not entry.get("installPath") or not root.is_dir():
                continue
            defined = (read_json(root / "hooks" / "hooks.json") or {}).get("hooks")
            manifest = read_json(root / ".claude-plugin" / "plugin.json") or {}
            if isinstance(manifest.get("hooks"), dict):
                defined = {**(defined or {}), **manifest["hooks"]}
            for event, matcher in hook_entries(defined):
                hooks.append({"event": event, "matcher": matcher, "defined_by": f"plugin {name}"})
            servers = read_json(root / ".mcp.json") or {}
            servers = servers.get("mcpServers", servers) if isinstance(servers, dict) else {}
            for server in servers if isinstance(servers, dict) else []:
                mcp[server].add(f"plugin {name}")
    for event, matcher in hook_entries(settings.get("hooks")):
        hooks.append({"event": event, "matcher": matcher, "defined_by": "user settings"})
    user_json = read_json(home / ".claude.json") or {}
    for server in user_json.get("mcpServers") or {}:
        mcp[server].add("user config")
    project_servers: Counter = Counter()
    for entry in (user_json.get("projects") or {}).values():
        for server in (entry or {}).get("mcpServers") or {}:
            project_servers[server] += 1
    for server, count in project_servers.items():
        mcp[server].add(f"project config ({count} project{'s' if count != 1 else ''})")
    claude_md = config / "CLAUDE.md"
    memory_files = sorted(config.glob("projects/*/memory/*.md"))
    return {
        "plugins": plugins,
        "hooks": sorted(hooks, key=lambda h: (h["event"], h["matcher"], h["defined_by"])),
        "mcp_servers": [{"name": n, "defined_by": sorted(v)} for n, v in sorted(mcp.items())],
        "user_claude_md_bytes": claude_md.stat().st_size if claude_md.is_file() else None,
        "memory_files": len(memory_files),
        "memory_bytes": sum(p.stat().st_size for p in memory_files),
        "settings": {
            "model": settings.get("model"),
            "effortLevel": settings.get("effortLevel"),
            "outputStyle": settings.get("outputStyle"),
            "cleanupPeriodDays": settings.get("cleanupPeriodDays"),
        },
    }


def definers(key: str, hooks: list[dict]) -> list[str]:
    """Who defines a hook that matches a denial's event and tool."""
    event, _, rest = key.partition(":")
    tool = rest.split(" #", 1)[0]
    out = set()
    for h in hooks:
        if h["event"] != event:
            continue
        matcher = h["matcher"]
        try:
            hit = matcher == "*" or re.fullmatch(matcher, tool) is not None
        except re.error:
            hit = matcher == tool
        if hit:
            out.add(h["defined_by"])
    return sorted(out)


# ---------------------------------------------------------------- aggregation

def session_row(s: dict) -> dict:
    return {
        "label": s["label"], "project": s["project"], "kind": s["kind"], "version": s["version"],
        "launch": s["launch"], "runner": s["runner"], "start_day": (s["start"] or "")[:10] or None,
        "tokens": s["tokens"] if s["seen"]["usage"] else None,
        "total_tokens": total_tokens(s["tokens"]) if s["seen"]["usage"] else None,
        "requests": s["requests"] if s["seen"]["usage"] else None,
        "first_context": s["first_context"], "peak_context": s["peak_context"],
        "tool_calls": s["tool_calls"], "subagents": s["subagents"], "subagent_tokens": s["subagent_tokens"],
        "wall_minutes": s["wall_minutes"], "active_minutes": s["active_minutes"],
        "operator_messages": s["operator_messages"], "go_ahead": s["go_ahead"],
        "questions": len(s["questions"]),
        "denials": dict(sorted(s["denials"].items())) if s["seen"]["permission"] else None,
        "plan_calls": s["plan_calls"], "bookkeeping_calls": s["bookkeeping_calls"],
        "bookkeeping_tokens": s["bookkeeping_tokens"] if s["seen"]["usage"] else None,
        "output_style": s["output_style"],
        "model": s["models"].most_common(1)[0][0] if s["models"] else None,
        "entrypoint": s["entrypoints"].most_common(1)[0][0] if s["entrypoints"] else None,
    }


def group_stats(rows: list[dict]) -> dict:
    measured = [r for r in rows if r["total_tokens"] is not None]
    tokens = sum(r["total_tokens"] for r in measured)
    cache_read = sum(r["tokens"]["cache_read"] for r in measured)
    calls = sum(r["tool_calls"] for r in rows)
    denials = [r for r in rows if r["denials"] is not None]
    return {
        "sessions": len(rows),
        "measured_sessions": len(measured),
        "total_tokens": tokens,
        "median_tokens": median(r["total_tokens"] for r in measured),
        "cache_read_share": round(cache_read / tokens, 3) if tokens else None,
        "median_requests": median(r["requests"] for r in measured),
        "median_first_context": median(r["first_context"] for r in rows),
        "median_peak_context": median(r["peak_context"] for r in rows),
        "median_tool_calls": median(r["tool_calls"] for r in rows),
        "subagent_tokens": sum(r["subagent_tokens"] or 0 for r in rows),
        "median_wall_minutes": median(r["wall_minutes"] for r in rows),
        "median_active_minutes": median(r["active_minutes"] for r in rows),
        "operator_messages": sum(r["operator_messages"] for r in rows),
        "go_ahead": sum(r["go_ahead"] for r in rows),
        "questions": sum(r["questions"] for r in rows),
        "denials": sum(sum(r["denials"].values()) for r in denials) if denials else None,
        "denials_measured_sessions": len(denials),
        "plan_call_share": round(sum(r["plan_calls"] for r in rows) / calls, 3) if calls else None,
        "bookkeeping_call_share": round(sum(r["bookkeeping_calls"] for r in rows) / calls, 3) if calls else None,
        "bookkeeping_token_share": (round(sum(r["bookkeeping_tokens"] for r in measured) / tokens, 3)
                                    if tokens else None),
    }


def build(sessions: list[dict], inv: dict, since: str | None) -> dict:
    rows = [session_row(s) for s in sorted(sessions, key=lambda x: x["label"])]
    by_kind = {k: group_stats([r for r in rows if r["kind"] == k]) for k in KINDS}
    versions = {}
    for k in KINDS:
        for v in sorted({r["version"] for r in rows if r["kind"] == k}):
            versions.setdefault(k, {})[v] = group_stats([r for r in rows if r["kind"] == k and r["version"] == v])
    questions_cat, questions_src, questions_method = Counter(), Counter(), Counter()
    denial_groups = Counter()
    hooks: dict[str, dict] = {}
    first_turn: dict[str, list[int]] = defaultdict(list)
    first_total, remainders = [], []
    snapshot_sessions = 0
    for s in sessions:
        for q in s["questions"]:
            questions_cat[q["category"]] += 1
            questions_method[q["method"]] += 1
            source = q["source"]
            if source is None:
                source = (f"no skill or plugin (output style {s['output_style']} active)"
                          if s["output_style"] else "no skill or plugin")
            questions_src[source] += 1
        denial_groups.update(s["denials"])
        for d in s["hook_denials"]:
            h = hooks.setdefault(d["hook"], {"denials": 0, "retries": 0, "unresolved": 0, "kinds": Counter()})
            h["denials"] += 1
            h["retries"] += d["retries"]
            h["unresolved"] += not d["resolved"]
            h["kinds"][s["kind"]] += 1
        if s["first_context"] is not None and s["kind"] != "baseline":
            first_total.append(s["first_context"])
            snapshot_sessions += s["seen"]["prompt_snapshot"]
            estimated = 0
            for source in FIRST_TURN_SOURCES:
                first_turn[source].append(s["first_turn"].get(source, 0) // CHARS_PER_TOKEN)
                estimated += s["first_turn"].get(source, 0) // CHARS_PER_TOKEN
            remainders.append(s["first_context"] - estimated)
    hook_rows = []
    for key in sorted(hooks):
        h = hooks[key]
        hook_rows.append({"hook": key, "defined_by": definers(key, inv["hooks"]), "denials": h["denials"],
                          "retries": h["retries"], "unresolved": h["unresolved"],
                          "by_kind": dict(sorted(h["kinds"].items()))})
    breakdown = {src: median(vals) for src, vals in first_turn.items()}
    if snapshot_sessions == 0:
        breakdown["system prompt and tools"] = None
    med_first = median(first_total)
    breakdown["remainder (not attributed)"] = median(remainders)
    runners = []
    for r in rows:
        if r["kind"] != "runner":
            continue
        launched = [x for x in rows if x["runner"] == r["label"]]
        runners.append({"runner": r["label"], "version": r["version"], "own_tokens": r["total_tokens"],
                        "stages_launched": len(launched),
                        "stage_tokens": sum(x["total_tokens"] or 0 for x in launched)})
    launch = Counter(r["launch"] for r in rows if r["kind"] == "stage")
    coverage = {field: sum(s["seen"][field] for s in sessions) for field in
                ("usage", "timestamp", "origin", "attribution", "permission", "derived_from", "prompt_snapshot")}
    starts = sorted(s["start"] for s in sessions if s["start"])
    efforts, models, entry, styles = Counter(), Counter(), Counter(), Counter()
    for s in sessions:
        efforts.update(s["efforts"])
        if s["models"]:
            models[s["models"].most_common(1)[0][0]] += 1
        entry.update(s["entrypoints"].keys())
        if s["output_style"]:
            styles[s["output_style"]] += 1
    claude_md = [s["project_claude_md"] for s in sessions if s["project_claude_md"] is not None]
    mcp_seen: Counter = Counter()
    for s in sessions:
        mcp_seen.update(s["mcp_servers"])
    projects = Counter(r["project"] for r in rows)
    plugin_projects = Counter(r["project"] for r in rows if r["kind"] != "baseline")
    return {
        "report_version": REPORT_VERSION,
        "plugin_version": plugin_version(),
        "since": since,
        "span": {"first_day": starts[0][:10] if starts else None, "last_day": starts[-1][:10] if starts else None},
        "sessions": len(rows),
        "plugin_sessions": sum(1 for r in rows if r["kind"] != "baseline"),
        "coverage": coverage,
        "by_kind": by_kind,
        "by_version": versions,
        "stage_launch": dict(sorted(launch.items())),
        "runners": runners,
        "questions_by_category": dict(sorted(questions_cat.items())),
        "questions_by_source": dict(sorted(questions_src.items())),
        "questions_source_method": dict(sorted(questions_method.items())),
        "denials_by_group": dict(sorted(denial_groups.items())),
        "hooks": hook_rows,
        "first_turn_tokens_estimated": breakdown,
        "first_turn_median_measured": med_first,
        "projects": {p: {"sessions": projects[p], "plugin_sessions": plugin_projects[p]}
                     for p in sorted(projects, key=lambda p: int(p[1:]))},
        "environment": {
            **inv,
            "project_claude_md_median_chars": median(claude_md),
            "output_styles_seen": dict(sorted(styles.items())),
            "models_seen": dict(sorted(models.items())),
            "per_turn_effort": dict(sorted(efforts.items())),
            "entrypoints": dict(sorted(entry.items())),
            "mcp_servers_seen": dict(sorted(mcp_seen.items())),
        },
        "session_rows": rows,
    }


def plugin_version() -> str | None:
    manifest = read_json(Path(__file__).resolve().parents[3] / ".claude-plugin" / "plugin.json") or {}
    return manifest.get("version")


# ---------------------------------------------------------------- markdown

def n(value, pct=False) -> str:
    if value is None:
        return "unmeasured"
    if pct:
        return f"{value * 100:.1f}%"
    return f"{value:,}"


def table(headers: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |" for row in rows]
    return out + [""]


def render(r: dict) -> str:
    L = [f"# Plugin usage report", "",
         f"Report version {r['report_version']}, written by `{PLUGIN}` {r['plugin_version'] or 'unknown'}. "
         f"Sessions started {r['span']['first_day'] or '?'} to {r['span']['last_day'] or '?'}"
         + (f", from {r['since']} on" if r["since"] else "") + f": {r['sessions']} sessions, "
         f"{r['plugin_sessions']} of them used the plugin.", "",
         "Read this before sharing it: it holds counts and names only, no code, prompts, paths or project names.", ""]
    L += ["## Sessions by kind", ""]
    rows = []
    for k in KINDS:
        g = r["by_kind"][k]
        if not g["sessions"]:
            continue
        rows.append([KIND_LABEL[k], g["sessions"], n(g["total_tokens"]), n(g["median_tokens"]),
                     n(g["cache_read_share"], True), n(g["median_requests"]), n(g["median_first_context"]),
                     n(g["median_peak_context"]), n(g["median_tool_calls"]), n(g["subagent_tokens"]),
                     n(g["median_wall_minutes"]), n(g["median_active_minutes"])])
    L += table(["kind", "sessions", "tokens", "median tokens", "cache reads", "median requests",
                "median first-turn context", "median peak context", "median tool calls", "subagent tokens",
                "median wall min", "median active min"], rows)
    L += ["Tokens sum input, output, cache reads and cache writes from each request's `usage`, each request "
          "counted once. A request is one model call; context is input plus cache reads plus cache writes.", ""]
    L += ["## Versions, compared within one kind", ""]
    rows = []
    for k in KINDS:
        for v, g in (r["by_version"].get(k) or {}).items():
            rows.append([KIND_LABEL[k], v, g["sessions"], n(g["median_tokens"]), n(g["median_requests"]),
                         n(g["median_first_context"]), n(g["median_peak_context"]),
                         n(g["median_active_minutes"]),
                         f"{g['questions'] / g['sessions']:.1f}" if g["sessions"] else "-",
                         n(g["bookkeeping_token_share"], True)])
    L += table(["kind", "plugin version", "sessions", "median tokens", "median requests",
                "median first-turn context", "median peak context", "median active min",
                "questions per session", "bookkeeping tokens"], rows)
    L += ["The version is the installed plugin version the session's own log names; `unknown` when it names none.", ""]
    L += ["## Stage sessions and runners", ""]
    L += table(["how the stage was started", "sessions"], [[k, v] for k, v in r["stage_launch"].items()] or [["-", 0]])
    if r["runners"]:
        L += table(["runner", "plugin version", "own tokens", "stages launched", "stage tokens"],
                   [[x["runner"], x["version"], n(x["own_tokens"]), x["stages_launched"], n(x["stage_tokens"])]
                    for x in r["runners"]])
    L += ["A stage is linked to its runner when its log says it was started as a subprocess of a runner "
          "session in these logs.", ""]
    L += ["## Friction", ""]
    rows = []
    for k in KINDS:
        g = r["by_kind"][k]
        if not g["sessions"]:
            continue
        rows.append([KIND_LABEL[k], g["operator_messages"], g["go_ahead"], g["questions"],
                     n(g["denials"]) + (f" ({g['denials_measured_sessions']} of {g['sessions']} sessions measured)"
                                         if g["denials"] is not None and g["denials_measured_sessions"] < g["sessions"] else "")])
    L += table(["kind", "operator messages", "go-ahead replies", "questions asked", "permission denials"], rows)
    L += table(["question category", "questions"], [[k, v] for k, v in r["questions_by_category"].items()] or [["-", 0]])
    L += table(["question asked while active", "questions"],
               [[k, v] for k, v in sorted(r["questions_by_source"].items(), key=lambda kv: (-kv[1], kv[0]))] or [["-", 0]])
    L += ["Where a log names the skill or plugin a turn belongs to, that is the source; older logs that do not "
          "give the last skill or command invoked before the question instead ("
          + ", ".join(f"{k}: {v}" for k, v in r["questions_source_method"].items()) + ").", ""]
    L += table(["permission denied by", "denials"], [[k, v] for k, v in r["denials_by_group"].items()] or [["-", 0]])
    L += ["### Hook denials, per hook", ""]
    L += table(["hook (event:tool #message tag)", "defined by", "denials", "retries", "never resolved", "by kind"],
               [[h["hook"], ", ".join(h["defined_by"]) or "not found in the config", h["denials"], h["retries"],
                 h["unresolved"], ", ".join(f"{KIND_LABEL[k]} {v}" for k, v in h["by_kind"].items())]
                for h in r["hooks"]] or [["-", "-", 0, 0, 0, "-"]])
    L += ["The tag stands for the hook's message, which is never written here: two denials with the same tag "
          "came from the same rule. A denial counts one retry when the same tool is called again before the "
          "operator's next message, and is never resolved when none of those calls was allowed.", ""]
    L += ["## Bookkeeping", ""]
    rows = [[KIND_LABEL[k], n(r["by_kind"][k]["plan_call_share"], True), n(r["by_kind"][k]["bookkeeping_call_share"], True),
             n(r["by_kind"][k]["bookkeeping_token_share"], True)] for k in KINDS if r["by_kind"][k]["sessions"]]
    L += table(["kind", "tool calls touching .plan/", "bookkeeping calls", "bookkeeping tokens"], rows)
    L += ["Bookkeeping is a tool call that touches `.plan/` or runs one of the plugin's bookkeeping scripts; its "
          "tokens are those of the requests whose every tool call is bookkeeping.", ""]
    L += ["## First-turn context, by source (plugin sessions, medians)", ""]
    L += table(["source", "estimated tokens"],
               [[k, n(v)] for k, v in r["first_turn_tokens_estimated"].items()]
               + [["measured first-turn context", n(r["first_turn_median_measured"])]])
    L += [f"Each source's size is its characters divided by {CHARS_PER_TOKEN}, an estimate; the measured line is "
          "the first request's own figure.", ""]
    L += ["## Projects", ""]
    L += table(["project", "sessions", "plugin sessions"],
               [[p, v["sessions"], v["plugin_sessions"]] for p, v in r["projects"].items()])
    e = r["environment"]
    L += ["## Environment", ""]
    L += table(["plugin", "marketplace", "version", "scope", "enabled"],
               [[p["name"], p["marketplace"], p["version"], p["scope"], "yes" if p["enabled"] else "no"]
                for p in e["plugins"]] or [["-"] * 5])
    L += table(["hook event", "matcher", "defined by"], [[h["event"], h["matcher"], h["defined_by"]] for h in e["hooks"]]
               or [["-"] * 3])
    L += table(["MCP server", "defined by"], [[m["name"], ", ".join(m["defined_by"])] for m in e["mcp_servers"]]
               or [["none in the config files", "-"]])
    L += table(["MCP server seen in the logs", "sessions"], [[k, v] for k, v in e["mcp_servers_seen"].items()]
               or [["none", 0]])
    st = e["settings"]
    L += table(["setting", "value"], [
        ["model", st["model"] or "not set"], ["effort", st["effortLevel"] or "not set"],
        ["output style", st["outputStyle"] or "not set"],
        ["log retention (cleanupPeriodDays)", st["cleanupPeriodDays"] if st["cleanupPeriodDays"] is not None else "not set (30 days)"],
        ["user CLAUDE.md", f"{e['user_claude_md_bytes']:,} bytes" if e["user_claude_md_bytes"] is not None else "none"],
        ["project CLAUDE.md, median", f"{e['project_claude_md_median_chars']:,} characters"
         if e["project_claude_md_median_chars"] is not None else "unmeasured"],
        ["memory files", f"{e['memory_files']} files, {e['memory_bytes']:,} bytes"],
        ["output styles seen", ", ".join(f"{k} {v}" for k, v in e["output_styles_seen"].items()) or "none"],
        ["models seen (sessions)", ", ".join(f"{k} {v}" for k, v in e["models_seen"].items()) or "none"],
        ["per-turn effort (requests)", ", ".join(f"{k} {v:,}" for k, v in e["per_turn_effort"].items()) or "unmeasured"],
        ["entrypoints (sessions)", ", ".join(f"{k} {v}" for k, v in e["entrypoints"].items()) or "unmeasured"],
    ])
    L += ["## Measured fields", ""]
    L += table(["field", "sessions that carry it"], [[k, f"{v} of {r['sessions']}"] for k, v in r["coverage"].items()])
    L += ["A figure that rests on a field a session lacks is left out for that session, never guessed.", ""]
    L += ["## Known limits", "",
          "- Claude Code keeps logs for 30 days unless `cleanupPeriodDays` says otherwise, so older sessions are gone.",
          "- Question categories and go-ahead replies come from keyword matching: approximate.",
          "- Where a log lacks the `origin` field, operator messages are told apart by the text's shape, which is "
          "unreliable in the VS Code extension and counts a prompt from another session as typed.",
          "- First-turn sources are estimated from characters; the remainder is what no listed source accounts for.",
          ""]
    L += ["<details><summary>Every plugin session</summary>", ""]
    L += table(["session", "kind", "version", "started", "launch", "runner", "tokens", "requests",
                "first-turn context", "peak context", "tool calls", "subagent tokens", "wall min",
                "active min", "questions"],
               [[x["label"], KIND_LABEL[x["kind"]], x["version"], x["start_day"] or "-", x["launch"] or "-",
                 x["runner"] or "-", n(x["total_tokens"]), n(x["requests"]), n(x["first_context"]),
                 n(x["peak_context"]), x["tool_calls"], n(x["subagent_tokens"]), n(x["wall_minutes"]),
                 n(x["active_minutes"]), x["questions"]]
                for x in r["session_rows"] if x["kind"] != "baseline"] or [["-"] * 15])
    L += ["</details>", ""]
    return "\n".join(L)


def privacy_problems(text: str, sessions: list[dict]) -> list[str]:
    problems = []
    if PATH_SHAPE_RE.search(text):
        problems.append("a path shape")
    for s in sessions:
        for raw in {s["dir"], project_key(s["dir"]), s["sid"], *s["cwds"]}:
            if len(raw) >= 8 and raw in text:
                problems.append("a project folder, working directory or session id")
                return problems
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", required=True, help="folder for usage-report.md and usage-report.json")
    parser.add_argument("--since", help="only sessions that started on or after this day (YYYY-MM-DD)")
    parser.add_argument("--home", help="the home folder whose Claude Code logs and config are read (default: yours)")
    args = parser.parse_args(argv)
    if args.since and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        return el.fail("--since takes a day as YYYY-MM-DD")
    home = Path(args.home).expanduser() if args.home else Path.home()
    if not profile_roots(home):
        return el.fail("no Claude Code session logs found")
    sessions = collect(home, args.since)
    report = build(sessions, inventory(home), args.since)
    markdown = render(report)
    body = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    problems = privacy_problems(markdown + body, sessions)
    if problems:
        print(f"usage_report: privacy guard: the report would contain {problems[0]}; nothing written",
              file=sys.stderr)
        return 3
    out = Path(args.out_dir).expanduser()
    try:
        out.mkdir(parents=True, exist_ok=True)
        (out / "usage-report.md").write_text(markdown, encoding="utf-8")
        (out / "usage-report.json").write_text(body, encoding="utf-8")
    except OSError as exc:
        return el.fail(f"cannot write the report: {exc}")
    kinds = report["by_kind"]
    print(json.dumps({
        "markdown": str(out / "usage-report.md"), "json": str(out / "usage-report.json"),
        "report_version": REPORT_VERSION, "sessions": report["sessions"],
        "plugin_sessions": report["plugin_sessions"], "span": report["span"],
        "tokens_by_kind": {k: kinds[k]["total_tokens"] for k in KINDS if kinds[k]["sessions"]},
        "cache_read_share_plugin": group_stats([r for r in report["session_rows"] if r["kind"] != "baseline"])["cache_read_share"],
        "questions": sum(kinds[k]["questions"] for k in KINDS), "hook_denials": sum(h["denials"] for h in report["hooks"]),
        "stage_launch": report["stage_launch"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

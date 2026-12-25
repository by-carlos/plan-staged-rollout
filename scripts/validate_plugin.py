#!/usr/bin/env python3
"""Validate this plugin's manifest and structure: the manifest parses and
carries the required fields, command/skill frontmatter is present, referenced
templates exist, and README and docs/ links resolve. No external services or
dependencies."""

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_FILES = ["PLAN.md", "LEDGER.md", "stage-N.md", "stage-f-review.md", "stage-decision-carry.md", "README.md", "BRIEF.md", "RUNNER.md", "PARKED.md", "parked-analysis.md",
                  "protocol-block.md", "protocol-add-stage.md", "protocol-other-repository.md", "protocol-by-hand.md"]
MANIFEST_FIELDS = ["name", "version", "description"]
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")

errors = []

# The shared multi-repository parser (issue #382): the validator and every
# runtime reader call the same check.
sys.path.insert(0, str(ROOT / "skills" / "staged-rollout" / "scripts"))
import multi_repo  # noqa: E402


def err(msg):
    errors.append(msg)


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        err(f"{path.relative_to(ROOT)}: invalid JSON ({e})")
        return None
    except FileNotFoundError:
        err(f"{path.relative_to(ROOT)}: file not found")
        return None


def parse_frontmatter(path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        err(f"{path.relative_to(ROOT)}: missing frontmatter block")
        return {}
    try:
        end_index = lines[1:].index("---") + 1
    except ValueError:
        err(f"{path.relative_to(ROOT)}: unterminated frontmatter block")
        return {}
    try:
        fields = yaml.safe_load("\n".join(lines[1:end_index]))
    except yaml.YAMLError as exc:
        err(f"{path.relative_to(ROOT)}: invalid YAML frontmatter ({exc})")
        return {}
    if not isinstance(fields, dict):
        err(f"{path.relative_to(ROOT)}: frontmatter must be a YAML mapping")
        return {}
    return fields


def check_required(path, fields, required):
    for key in required:
        if not fields.get(key):
            err(f"{path.relative_to(ROOT)}: missing or empty '{key}' in frontmatter")


def validate_manifest():
    manifest = load_json(ROOT / ".claude-plugin" / "plugin.json")
    if manifest is None:
        return
    for key in MANIFEST_FIELDS:
        if not manifest.get(key):
            err(f"plugin.json: missing or empty '{key}'")
    version = manifest.get("version", "")
    if version and not SEMVER_RE.match(version):
        err(f"plugin.json: version '{version}' is not x.y.z semver")


def validate_commands():
    commands_dir = ROOT / "commands"
    if not commands_dir.is_dir():
        err("commands/: directory not found")
        return
    for path in sorted(commands_dir.glob("*.md")):
        fields = parse_frontmatter(path)
        check_required(path, fields, ["description"])


def validate_skills():
    skills_dir = ROOT / "skills"
    if not skills_dir.is_dir():
        err("skills/: directory not found")
        return
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            err(f"{skill_dir.relative_to(ROOT)}: missing SKILL.md")
            continue
        fields = parse_frontmatter(skill_md)
        check_required(skill_md, fields, ["name", "description"])
        if fields.get("name") and fields["name"] != skill_dir.name:
            err(
                f"{skill_md.relative_to(ROOT)}: name '{fields['name']}' does not "
                f"match directory '{skill_dir.name}'"
            )

        templates_dir = skill_dir / "references" / "templates"
        if templates_dir.is_dir():
            for template in TEMPLATE_FILES:
                if not (templates_dir / template).is_file():
                    err(f"{templates_dir.relative_to(ROOT)}: missing referenced template '{template}'")


def validate_readme_links():
    pages = sorted(ROOT.rglob("README.md")) + sorted((ROOT / "docs").glob("*.md"))
    for readme in pages:
        if any(part in (".git", "_audit") for part in readme.relative_to(ROOT).parts):
            continue
        text = readme.read_text(encoding="utf-8")
        for target in LINK_RE.findall(text):
            target = target.strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = target.split("#", 1)[0]
            if not target_path:
                continue
            resolved = (readme.parent / target_path).resolve()
            if not resolved.exists():
                err(f"{readme.relative_to(ROOT)}: broken link to '{target}'")


TEXT_SUFFIXES = {".md", ".json", ".yml", ".yaml", ".py", ".sh", ".txt", ".toml"}


def validate_utf8():
    # The release scripts read these files as UTF-8; a stray byte (for example a
    # Windows-1252 ellipsis) only surfaces when release-prepare crashes.
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.split(b"\0")
    for name in filter(None, tracked):
        path = ROOT / name.decode("utf-8")
        if path.suffix not in TEXT_SUFFIXES or not path.is_file():
            continue
        try:
            path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as e:
            err(f"{path.relative_to(ROOT)}: not valid UTF-8 (byte {e.start}: {e.reason})")


def validate_hook_modes():
    # hooks.json runs hooks/run-hook.cmd directly, so on Linux and WSL2 it needs
    # the executable bit in git; without it every hook fails "Permission denied".
    # Read the index mode, since a Windows checkout has no exec bit to inspect.
    staged = subprocess.run(
        ["git", "ls-files", "-s", "-z", "hooks"], cwd=ROOT, capture_output=True, check=True
    ).stdout.split(b"\0")
    for entry in filter(None, staged):
        meta, name = entry.decode("utf-8").split("\t", 1)
        # A mod's module and its tests are read by Claude Code, never executed.
        if name == "hooks/hooks.json" or name.endswith((".ts", ".tsx")):
            continue
        if meta.split()[0] != "100755":
            err(f"{name}: mode {meta.split()[0]} in git, expected 100755 (hooks run on Linux and WSL2)")


def validate_example_plans():
    # Every tracked example plan must pass the multi-repository format check:
    # `repos` rows well-formed and every `repo` cell naming a row.
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "examples"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8").split("\0")
    for name in filter(None, tracked):
        if not name.endswith(".plan/PLAN.md"):
            continue
        text = (ROOT / name).read_text(encoding="utf-8")
        for problem in multi_repo.validate_plan(text):
            err(f"{name}: {problem}")


def main():
    validate_hook_modes()
    validate_example_plans()
    validate_utf8()
    validate_manifest()
    validate_commands()
    validate_skills()
    validate_readme_links()

    if errors:
        print(f"validate-plugin: {len(errors)} error(s):\n")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    print("validate-plugin: OK")


if __name__ == "__main__":
    main()

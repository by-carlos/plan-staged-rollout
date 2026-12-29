"""PostToolUse hook: show the person the header `work_core.py start` printed.

Reads the hook input on stdin and prints a `systemMessage` holding the header
block as plain text, so seeing it does not depend on the model posting it.
Prints nothing for any other command, a `--brief` rerun, or output without a
header block. The block is ticket text: it is only ever displayed, with its
control characters removed.
"""

import json
import re
import sys

START = re.compile(r"""work_core\.py["']?\s+start\b""")
# The first block is the script's own: ticket text is printed after it, and the
# random tag keeps a title or summary from closing the block early.
BLOCK = re.compile(r"^<<< header \[([0-9a-f]+)\][^\n]*\n(.*?)\n>>> end header \[\1\]$", re.MULTILINE | re.DOTALL)
TITLE_LINE = re.compile(r"\*\*(?:\[(?P<label>[^\]]+)\]\((?P<url>\S+)\)|(?P<bare>.+?)) · (?P<title>.*)\*\*")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def plain(block: str) -> str:
    """The Markdown header as plain lines: a hook message is not rendered."""
    first, *rest = block.split("\n")
    url = None
    found = TITLE_LINE.fullmatch(first)
    if found:
        title = found["title"].replace("\\[", "[").replace("\\]", "]")
        first, url = f"{found['label'] or found['bare']} · {title}", found["url"]
    lines = [first, *(re.sub(r"^> ?", "", line) for line in rest)]
    return "\n".join(lines + ([url] if url else []))


def message(payload: dict) -> str | None:
    command = str((payload.get("tool_input") or {}).get("command", ""))
    response = payload.get("tool_response")
    if not START.search(command) or "--brief" in command or not isinstance(response, dict):
        return None
    found = BLOCK.search(str(response.get("stdout", "")))
    return CONTROL.sub("", plain(found[2])) if found else None


def main() -> int:
    try:
        text = message(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except (ValueError, AttributeError):
        return 0  # fail open: a missing header must never disturb the run
    if text:
        print(json.dumps({"systemMessage": text}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

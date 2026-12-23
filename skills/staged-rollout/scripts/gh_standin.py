"""The `gh` a `run: to-end` session runs: it asks the local driver, which holds the login.

A run to the end posts nothing by itself, and its sessions carry a dummy
GitHub login (`gh_proxy.py`, D-5). This stand-in writes the `gh` arguments as
one request file in the folder `PSR_GH_BOX` names, waits for the driver's
answer beside it, and prints it with gh's own exit code. The driver decides
what runs: this file holds no rule and no secret.

It is first on the session's PATH as `gh`; the plugin's own scripts call it
through `PSR_GH`, because Python on Windows finds only `gh.exe` by name.
Standard library only.
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path

BOX_VAR = "PSR_GH_BOX"
POLL_SECONDS = 0.05
WAIT_SECONDS = 620  # a little over the driver's own limit on one gh call


def ask(box: Path, argv: list[str], stdin: str | None, wait: float = WAIT_SECONDS) -> dict:
    """Leave one request in `box` and return the driver's answer to it."""
    key = uuid.uuid4().hex
    draft, request, answer = (box / f"{key}{end}" for end in (".tmp", ".req", ".res"))
    draft.write_text(json.dumps({"argv": argv, "stdin": stdin, "cwd": os.getcwd()}), encoding="utf-8")
    os.replace(draft, request)
    until = time.monotonic() + wait
    while time.monotonic() < until:
        if answer.exists():
            out = json.loads(answer.read_text(encoding="utf-8"))
            answer.unlink(missing_ok=True)
            return out
        time.sleep(POLL_SECONDS)
    request.unlink(missing_ok=True)
    return {"code": 1, "stdout": "", "stderr": "gh: the run's driver did not answer; is it still running?\n"}


def main(argv: list[str]) -> int:
    box = os.environ.get(BOX_VAR, "").strip()
    if not box or not Path(box).is_dir():
        sys.stderr.write(f"gh: {BOX_VAR} names no folder, so the run's driver cannot be asked\n")
        return 1
    # `-` is how gh is told to read its input from stdin; nothing else reads it.
    stdin = sys.stdin.buffer.read().decode("utf-8", "replace") if "-" in argv else None
    out = ask(Path(box), argv, stdin)
    for stream, text in ((sys.stdout, out["stdout"]), (sys.stderr, out["stderr"])):
        stream.buffer.write(text.encode("utf-8"))
        stream.flush()
    return int(out["code"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

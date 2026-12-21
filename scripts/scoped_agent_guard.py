#!/usr/bin/env python3
"""Run one member checkout's agent_guard.py only for Bash calls aimed at that checkout.

Claude Code PreToolUse hook at an Orca task-folder root:  scoped_agent_guard.py <member-dir>

The guard requires core.hooksPath=.githooks, which only its own repo sets, so running it for every
checkout in the workspace would block commits in the others. A call is aimed at the member when the
session's cwd is inside it or the command names its folder. The guard then sees the member as its
cwd and project, so it checks that repo's settings. Any error blocks, like the guard itself.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

GUARD_SCRIPT = "scripts/agent_guard.py"
BLOCK = 2   # Claude Code: exit 2 blocks the call and shows stderr to the agent


def names(command, rel):
    """Whether the command names the member folder, bounded by anything that can't be part of a name."""
    return re.search(rf"(?<![A-Za-z0-9._-]){re.escape(rel)}(?![A-Za-z0-9._-])", command) is not None


def main(argv):
    try:
        rel = argv[0]
        member = (Path(os.environ["CLAUDE_PROJECT_DIR"]) / rel).resolve()
        event = json.loads(sys.stdin.read())
        command = (event.get("tool_input") or {}).get("command") or ""
        cwd = Path(event.get("cwd") or os.getcwd()).resolve()
    except Exception as e:   # fail closed, matching agent_guard.py
        print(f"scoped_agent_guard: could not read this tool call ({e}); blocking to be safe.", file=sys.stderr)
        return BLOCK
    if not (cwd.is_relative_to(member) or names(command, rel)):
        return 0
    guard = member / GUARD_SCRIPT
    if not guard.is_file():
        print(f"scoped_agent_guard: {guard} is missing; blocking to be safe.", file=sys.stderr)
        return BLOCK
    scoped = {**event, "cwd": str(member)}
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(member)}
    code = subprocess.run([sys.executable, str(guard)], input=json.dumps(scoped), text=True,
                          env=env).returncode
    return code if code in (0, BLOCK) else BLOCK   # a crashed guard blocks too


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

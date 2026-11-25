#!/usr/bin/env python3
"""Start provider cloud work through supported pickers or explicit CLI routes."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

OFFICIAL = {"claude": "https://claude.ai/code", "codex": "https://chatgpt.com/"}


def choose(prompt):
    try:
        return input(prompt)
    except EOFError:
        return None
    except KeyboardInterrupt:
        print()
        return None


def repository():
    selected = choose(f"Repository folder [{Path.cwd()}] (Enter to use current): ")
    if selected is None:
        print("Cancelled.")
        return None
    path = Path(selected or Path.cwd()).expanduser()
    result = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True)
    if result.returncode:
        print("Choose an existing Git working tree.", file=sys.stderr)
        raise SystemExit(1)
    selected = Path(result.stdout.strip())
    print("Repository:", selected)
    return selected


def browser(provider):
    url = OFFICIAL[provider]
    if provider == "codex":
        print("In ChatGPT choose Work in > Cloud, then the existing environment and repository.")
    else:
        print("In Claude choose the existing cloud environment and repository.")
    print("Confirm the browser uses the intended provider account/workspace.")
    if sys.platform != "darwin":
        print("Open:", url)
        return 0
    return subprocess.run(["/usr/bin/open", url]).returncode


def executable(provider):
    binary = "/opt/homebrew/bin/codex" if provider == "codex" else shutil.which("claude")
    if not binary or not Path(binary).is_file():
        print(f"{provider} CLI is not installed. Use the official picker instead.", file=sys.stderr)
        raise SystemExit(127)
    return binary


def claude_task():
    binary = executable("claude")
    repo = repository()
    if repo is None:
        return 0
    print("Uses the Claude CLI cloud default; choose it first with menu option 3 (/remote-env).")
    print("This is a local Git source, not the Desktop repository catalog.")
    task = choose("Claude cloud task (empty to cancel): ")
    if task is None or not task.strip():
        print("Cancelled.")
        return 0
    return subprocess.run([binary, "--cloud", task], cwd=repo).returncode


def setup_claude():
    binary = executable("claude")
    repo = repository()
    if repo is None:
        return 0
    print("Opening Claude with /remote-env. Select an existing environment, then exit the CLI.")
    print("If login/trust is requested, complete it yourself in this terminal.")
    return subprocess.run([binary, "/remote-env"], cwd=repo).returncode


def cli_codex():
    print("Opening the installed experimental Cloud Tasks client.")
    print("Its catalog may differ from the current Desktop cloud picker. An empty list does not prove no environments exist.")
    print("Use menu option 1 for the official current environment/repository picker.")
    return subprocess.run([executable("codex"), "cloud"]).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=["claude", "codex"])
    parser.add_argument("--mode", choices=["menu", "web", "cli", "setup"], default="menu")
    args = parser.parse_args(argv)
    mode = args.mode
    if mode == "menu":
        print(args.provider + " cloud")
        print("1. Official environment/repository picker (default)")
        print("2. " + ("CLI task from a local Git repo" if args.provider == "claude" else "Installed experimental Cloud Tasks CLI"))
        if args.provider == "claude":
            print("3. Select the Claude CLI cloud environment (/remote-env)")
        selected = choose("Choose [1], 2" + (", 3" if args.provider == "claude" else "") + ", or q to cancel: ")
        if selected is None or selected.lower() == "q":
            print("Cancelled.")
            return 0
        modes = {"": "web", "1": "web", "2": "cli"}
        if args.provider == "claude":
            modes["3"] = "setup"
        if selected not in modes:
            print("Unknown choice; nothing started.", file=sys.stderr)
            return 2
        mode = modes[selected]
    if mode == "web":
        return browser(args.provider)
    if mode == "setup":
        if args.provider != "claude":
            parser.error("setup is only available for Claude; use the official Codex picker")
        return setup_claude()
    if args.provider == "claude":
        return claude_task()
    return cli_codex()


if __name__ == "__main__":
    raise SystemExit(main())

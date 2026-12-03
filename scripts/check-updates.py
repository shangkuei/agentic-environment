#!/usr/bin/env python3
"""Compare the local Mac, repository pins, and upstream stable versions."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
WEEK = 7 * 24 * 60 * 60


def read_json(path):
    return json.loads(path.read_text())


def get_json(url):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "agentic-environment-version-check"})
    with urlopen(request, timeout=12) as response:
        return json.load(response)


def command(*args, timeout=15, environment=os.environ, combine_output=False):
    result = subprocess.run(args, text=True, capture_output=True, timeout=timeout, check=True,
                            env={**environment, "LC_ALL": "C"})
    return result.stdout + result.stderr if combine_output else result.stdout


def version(value):
    match = re.search(r"\b(?:v)?(\d+(?:\.\d+)+)\b", value or "")
    if not match:
        raise ValueError("no stable version in the response")
    return tuple(int(part) for part in re.sub(r"(?:\.0)+$", "", match[1]).split("."))


def release(installed, pinned, upstream):
    available = version(upstream)
    observed = version(installed) if installed else None
    declared = version(pinned) if pinned else None
    statuses = []
    if observed is not None and observed < available:
        statuses.append("update available")
    if declared is not None and declared < available:
        statuses.append("repo pin behind")
    if observed is None:
        statuses.append("installation unobserved")
    if (observed is not None and observed > available) or (declared is not None and declared > available):
        statuses.append("observed version or pin ahead of upstream")
    return {"installed": installed, "repo": pinned, "upstream": upstream, "changes": statuses}


def branch(owner, repository, ref, pinned):
    ref_url = f"https://api.github.com/repos/{owner}/{repository}/git/ref/heads/{quote(ref, safe='')}"
    head = get_json(ref_url)["object"]["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", head):
        raise ValueError("invalid release branch revision")
    return {"repo": pinned, "upstream": head, "branch": ref,
            "changes": ["release branch moved"] if head != pinned else []}


def apple_updates(installed):
    output = command("/usr/sbin/softwareupdate", "--list", timeout=45, combine_output=True)
    labels = re.findall(r"^\s*\*\s*Label:\s*(.+)$", output, re.M)
    if not labels and "No new software available." not in output:
        raise ValueError("could not verify the Software Update result")
    return {"installed": installed, "available": labels, "changes": labels}


def brew_inventory():
    data = json.loads(command("brew", "outdated", "--json=v2", "--greedy-auto-updates",
                              timeout=35, environment={**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1"}))
    return {kind: sorted(data[kind], key=lambda item: item["name"]) for kind in ("formulae", "casks")}


def probe(call):
    try:
        return call()
    except subprocess.TimeoutExpired:
        return {"error": "timed out"}
    except subprocess.CalledProcessError as error:
        return {"error": f"command failed (exit {error.returncode})"}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"error": str(error)}


def scan():
    local = json.loads(command(sys.executable, "-B", str(ROOT / "scripts/check-mac.py"), "--versions-only"))
    pins = read_json(ROOT / "tools/versions.json")
    lock = read_json(ROOT / "flake.lock")["nodes"]
    comparison = local["comparison"]
    tools = local["installedTools"]
    tasks = {}
    releases = {
        "Herdr App": ("herdrApp", "https://releases.herdr.dev/app/latest.json", "version"),
        "Herdr Core": ("herdrCore", "https://releases.herdr.dev/core/latest.json", "version"),
        "Herdr TUI": ("herdrTui", pins["herdr"]["source"], "version"),
        "Nix installer": ("nixInstallerVersion", "https://api.github.com/repos/NixOS/nix-installer/releases/latest", "tag_name"),
        "Codex": ("homebrewCodexObservation", "https://formulae.brew.sh/api/cask/codex.json", "version"),
    }
    for name, (key, url, field) in releases.items():
        item = comparison[key]
        tasks[name] = lambda item=item, url=url, field=field: release(item["observed"], item["expected"], get_json(url)[field])
    for name, key, category, token in (
        ("Ghostty", "ghostty", "cask", "ghostty"),
        ("VS Code", "vscode", "cask", "visual-studio-code"),
        ("Neovim", "neovim", "formula", "neovim"),
        ("just", "just", "formula", "just"),
    ):
        def homebrew(key=key, category=category, token=token):
            latest = get_json(f"https://formulae.brew.sh/api/{category}/{token}.json")
            number = latest["version"] if category == "cask" else latest["versions"]["stable"]
            return release(tools[key], None, number)
        tasks[name] = homebrew

    for name, pin in pins["nix-inputs"].items():
        source = lock[name]["original"]
        tasks[name] = lambda source=source, pin=pin: branch(source["owner"], source["repo"], pin["release"], pin["rev"])
    tasks["macOS Software Update"] = lambda: apple_updates(local["macOS"]["version"])
    tasks["Homebrew inventory (local catalog)"] = brew_inventory
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        results = dict(zip(tasks, pool.map(probe, tasks.values())))
    return {"checks": results, "localVersionDrift": {
        name: item for name, item in comparison.items() if item["status"] != "MATCH"
    }}


def actionable(report):
    return {
        "checks": {name: data for name, data in report["checks"].items()
                   if data.get("error") or data.get("changes")},
        "localVersionDrift": report["localVersionDrift"],
    }


def state_dir():
    configured = os.environ.get("XDG_STATE_HOME")
    return (Path(configured) if configured else Path.home() / ".local/state") / "agentic-environment"


def write_state(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(path)


def weekly(on_shell_open):
    directory = state_dir()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "weekly-updates.json"
    with (directory / "weekly-updates.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if on_shell_open else 0))
        except BlockingIOError:
            return
        try:
            state = read_json(path)
        except (FileNotFoundError, json.JSONDecodeError):
            state = {}
        if on_shell_open and state.pop("notice", None):
            write_state(path, state)
            print("本週版本巡檢有新發現。到 agentic-environment 執行 just check-updates --last 查看結果。")
        if 0 <= time.time() - state.get("checkedAt", 0) < WEEK:
            return
        if on_shell_open:
            subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--weekly"],
                             start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        report = probe(scan)
        if "error" in report:
            report = {"checks": {"本機版本盤點": report}, "localVersionDrift": {}}
        changes = actionable(report)
        previous = state.get("report", {"checks": {}, "localVersionDrift": {}})
        has_findings = bool(changes["checks"] or changes["localVersionDrift"])
        write_state(path, {
            "checkedAt": time.time(),
            "report": report,
            "notice": has_findings and changes != actionable(previous),
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--last", action="store_true", help="show the latest completed weekly report")
    mode.add_argument("--on-shell-open", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument("--weekly", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.on_shell_open or args.weekly:
        weekly(args.on_shell_open)
    elif args.last:
        path = state_dir() / "weekly-updates.json"
        if not path.is_file():
            parser.exit(1, "No weekly report yet. Use just check-updates for an immediate check.\n")
        print(json.dumps(read_json(path), indent=2, ensure_ascii=False))
    else:
        print(json.dumps(scan(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

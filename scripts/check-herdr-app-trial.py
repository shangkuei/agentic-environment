#!/usr/bin/env python3
"""Check one owned Herdr App/hc trial without sending input or changing configuration."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = Path.home() / ".local/bin/herdr-app"
CORE = Path.home() / ".local/bin/hc"


def read_json(path):
    return json.loads(path.read_text())


def query(binary, *args):
    result = subprocess.run([str(binary), *args], capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise RuntimeError(f"{binary.name} metadata query failed (exit {result.returncode})")
    return json.loads(result.stdout)


def check(run):
    trial = read_json(run / "trial.json")
    launch = read_json(run / "app-launch.json")
    fixture = Path(trial["fixture"]).resolve(strict=True)
    terminal = launch["terminal"]
    initial = read_json(run / "core-before-turns.json")
    after_app = read_json(run / "core-after-app-turn.json")
    after_hc = read_json(run / "core-after-hc-turn.json")
    current = query(CORE, "get", terminal, "--json")
    spaces = query(APP, "ls")["spaces"]
    status = query(APP, "status")
    owned = [space for space in spaces if space["id"] == launch["space"]]
    terminals = [item for space in owned for tab in space["tabs"] for item in tab["terminals"]]
    same_tab = [item for space in owned for tab in space["tabs"] if tab["id"] == launch["tab"] for item in tab["terminals"]]
    app = read_json(fixture / "app-control.json")
    hc = read_json(fixture / "hc-control.json")
    phases = [initial, after_app, after_hc, current]
    foreground = [phase["foreground"] for phase in phases]
    paths = [Path(phase["cwd"]).resolve() for phase in foreground]
    checks = {
        "sameCoreTerminal": all(phase["address"] == terminal for phase in phases),
        "sameRootShellPid": len({phase["pid"] for phase in phases}) == 1,
        "sameCodexPid": len({phase["pid"] for phase in foreground}) == 1,
        "foregroundIsCodex": all(phase["name"] == "codex" for phase in foreground),
        "sameFixtureCwd": all(path == fixture for path in paths),
        "oneAppTrialTerminal": len(owned) == 1 and len(terminals) == 1 and terminals[0]["terminal"] == terminal,
        "sameAppTab": len(same_tab) == 1 and same_tab[0]["terminal"] == terminal,
        "appSpaceLabelsMatch": current["labels"].get("herdr.space") == launch["space"] and current["labels"].get("herdr.tab") == launch["tab"],
        "appNonceFileMatches": app.get("appNonce") == trial["appNonce"] and app.get("terminalId") == terminal and Path(app.get("cwd", "/")).resolve() == fixture,
        "hcNonceFileMatches": hc.get("hcNonce") == trial["hcNonce"] and hc.get("terminalId") == terminal and Path(hc.get("cwd", "/")).resolve() == fixture,
        "hcTurnReadAppState": hc.get("appNonceObserved") == trial["appNonce"],
        "protectedTestsUnchanged": hashlib.sha256((fixture / "test_title.py").read_bytes()).hexdigest() == trial["protectedTestSha256"],
        "taskInstructionsUnchanged": (fixture / "TASK.md").read_bytes() == (ROOT / "fixtures/title-normalization/TASK.md").read_bytes(),
        "appSelectsExactTerminal": status.get("agent") == terminal and status.get("space") == launch["space"] and status.get("tab") == launch["tab"],
        "appReportsNoErrors": status.get("errors") == [],
    }
    return {
        "timeUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PROGRAMMATIC_PASS" if all(checks.values()) else "INCOMPLETE",
        "terminal": terminal, "space": launch["space"], "tab": launch["tab"],
        "codexPid": current["foreground"]["pid"], "rootShellPid": current["pid"],
        "fixture": str(fixture), "checks": checks,
        "coreReportedStatus": current.get("status"), "coreTurn": current.get("turn"),
        "versionsAtLaunch": trial["versions"],
        "checkerSha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "Read-only current App/Core identity and positive task-file checks. Does not send input, trust a folder, rerun tests, or establish human visual acceptance or multi-task/Studio reproduction.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Owned run containing trial.json, app-launch.json and before/after process receipts")
    args = parser.parse_args()
    try:
        result = check(args.run.resolve(strict=True))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.TimeoutExpired) as error:
        result = {"status": "INCOMPLETE", "failure": str(error), "scope": "No input or configuration changes performed"}
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "PROGRAMMATIC_PASS" else 3)

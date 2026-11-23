#!/usr/bin/env python3
"""Exercise Core restart/recovery in a unique isolated native Core only.

Never restart/stop the default Core. No coding agent, account prompt or GUI
input is started; the only workload is a uniquely marked disposable shell.
"""
from pathlib import Path
import argparse
import datetime
import json
import os
import re
import subprocess
import tempfile
import time
import uuid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--hc", type=Path, default=Path.home() / ".local/bin/hc")
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
nonce = uuid.uuid4().hex[:10]
work = Path(tempfile.mkdtemp(prefix="hc-bl-", dir="/private/tmp"))
env = dict(os.environ)
for key in ("HC_SOCKET", "HC_TERMINAL_SOCKET", "HC_TERMINAL_ID",
            "HC_SESSION", "HC_PARENT", "HC_TERMINAL_NAME"):
    env.pop(key, None)
env.update(HC_SESSION="bl-" + nonce, HC_SOCKET=str(work / "c.sock"),
           XDG_STATE_HOME=str(work / "state"),
           XDG_CONFIG_HOME=str(work / "config"))
env.pop("ENV", None)
probe_config = work / "config/herdr-core/config.toml"
probe_config.parent.mkdir(parents=True)
probe_config.write_text('notes = false\nshell = ["/bin/sh"]\n')
report = {"timeUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "nonce": nonce, "isolatedSession": env["HC_SESSION"],
          "socket": env["HC_SOCKET"], "probeShell": "/bin/sh", "checks": {}}
probe = None
isolated = None


def call(argv, isolated_call=True, timeout=25):
    result = subprocess.run([str(args.hc), *argv], env=env if isolated_call else None,
                            capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError("Core command failed: " + " ".join(argv[:2]) +
                           ": " + result.stderr.strip())
    return result.stdout


def data(argv, isolated_call=True):
    return json.loads(call([*argv, "--json"], isolated_call))


def terminal_pids(rows):
    if isinstance(rows, dict):
        rows = rows.get("terminals", rows.get("items", []))
    return {x["address"]: (x.get("pid") or data(["get", x["address"]], False)["pid"])
            for x in rows if x.get("state") == "live"}


def await_text(address, expected):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if expected in call(["read", address]):
            return
        time.sleep(0.15)
    raise RuntimeError("Owned shell did not process the expected marker")


def guard():
    current = data(["server", "status"])
    assert isolated and current["core"]["id"] == isolated["core"]["id"]
    assert current["core"]["id"] != default["core"]["id"]
    return current


default = data(["server", "status"], False)
before = terminal_pids(data(["ls"], False))
report["defaultCoreBefore"] = {"id": default["core"]["id"], "pid": default["pid"],
                               "terminals": before}
try:
    isolated = data(["server", "status"])
    guard()
    report["checks"]["distinctCoreIdentity"] = True
    body = ('printf "READY-' + nonce + '\\n"; '
            'while IFS= read -r line; do '
            'case "$line" in "' + nonce + '") printf "ACK-' + nonce + '\\n";; esac; done')
    started = data(["run", "--bg", "--keep", "--name", "baseline-" + nonce,
                    "--", "/bin/sh", "-c", body])
    probe = started.get("address", started.get("terminal"))
    if not isinstance(probe, str):
        raise RuntimeError("Unexpected run response")
    await_text(probe, "READY-" + nonce)
    first = data(["get", probe])
    first_pid = first["pid"]
    report["initialTerminal"] = {"address": probe, "pid": first_pid}
    guard()
    call(["server", "restart"])
    guard()
    after_restart = data(["get", probe])
    assert after_restart["pid"] == first_pid
    call(["send", probe, nonce])
    await_text(probe, "ACK-" + nonce)
    report["checks"]["nativeRestartPreservesProgramPid"] = True
    report["checks"]["programProcessesInputAfterRestart"] = True
    guard()
    call(["server", "stop"])
    call(["server", "start"])
    recovered = guard()
    deadline = time.monotonic() + 12
    while True:
        recovered_terminal = data(["get", probe])
        report["recoveryObservation"] = {key: recovered_terminal.get(key) for key in
                                         ("address", "state", "pid", "argv", "foreground")}
        if recovered_terminal.get("foreground", {}).get("argv") == ["/bin/sh"]:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError("Recovered shell did not become ready")
        time.sleep(0.15)
    assert recovered_terminal["pid"] != first_pid
    assert recovered_terminal["foreground"]["argv"] == ["/bin/sh"]
    assert recovered_terminal["foreground"]["pid"] == recovered_terminal["pid"]
    assert nonce not in " ".join(recovered_terminal["argv"])
    report["recoveredTerminal"] = {"address": probe, "pid": recovered_terminal["pid"],
                                   "foreground": recovered_terminal["foreground"]["name"]}
    report["checks"]["explicitStopStartRecoversShellNotOriginalCommand"] = True
except Exception as error:
    report["failure"] = str(error)
    raise
finally:
    if isolated:
        try:
            guard()
            if probe:
                call(["kill", probe])
            call(["server", "stop"])
            report["isolatedCleanup"] = "owned terminal killed; isolated Core stopped"
        except Exception as error:
            report["isolatedCleanup"] = str(error)
    current = data(["server", "status"], False)
    after = terminal_pids(data(["ls"], False))
    report["defaultCoreAfter"] = {"id": current["core"]["id"], "pid": current["pid"],
                                  "terminals": after}
    report["checks"]["defaultCoreIdentityAndPidPreserved"] = (
        current["core"]["id"] == default["core"]["id"] and current["pid"] == default["pid"])
    report["checks"]["preexistingLiveTerminalPidsPreserved"] = all(
        after.get(address) == pid for address, pid in before.items())
    report["status"] = "PASS" if (len(report["checks"]) == 6 and all(report["checks"].values()) and not report.get("failure") and report.get("isolatedCleanup") == "owned terminal killed; isolated Core stopped") else "FAIL"
    report["scope"] = ("Actual isolated native restart and explicit stop/start; "
                       "not a physical reboot/logout test or GUI-close test")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
if report["status"] != "PASS":
    raise SystemExit(1)

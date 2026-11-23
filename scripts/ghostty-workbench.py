#!/usr/bin/env python3
"""Launch a foreground Ghostty workbench and prove ordinary Herdr-pane readiness."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve()


def write_json(path, value):
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    os.replace(temporary, path)


def record_entry(run, pid):
    write_json(run / "entry.json", {
        "pid": pid, "session": os.environ.get("AGENTIC_ENVIRONMENT_SESSION"),
        "run": os.environ.get("AGENTIC_ENVIRONMENT_RUN_DIR"),
        "herdrConfig": os.environ.get("HERDR_CONFIG_PATH"),
        "stdinTty": os.isatty(0), "tmuxPresent": bool(os.environ.get("TMUX")),
    })


def record_pane(run):
    herdr = shutil.which("herdr")
    context = {key: os.environ.get(key) for key in (
        "HERDR_ENV", "AGENTIC_ENVIRONMENT_SESSION", "HERDR_WORKSPACE_ID", "HERDR_PANE_ID")}
    value = {
        "timeUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "herdrContext": context, "tmuxPresent": bool(os.environ.get("TMUX")),
        "stdinTty": os.isatty(0), "stdoutTty": os.isatty(1),
        "tty": os.ttyname(0) if os.isatty(0) else None,
        "parentPid": os.getppid(), "herdrExecutable": herdr,
        "herdrResolved": str(Path(herdr).resolve()) if herdr else None,
    }
    value["status"] = "PASS" if (
        context["HERDR_ENV"] == "1" and not value["tmuxPresent"]
        and value["stdinTty"] and value["stdoutTty"]
    ) else "FAIL"
    write_json(run / "pane-ready.json", value)


def wait_until(probe, seconds):
    deadline = time.monotonic() + seconds
    while True:
        value = probe()
        if value:
            return value
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.15)


def launch(mode):
    if os.environ.get("AGENTIC_ENVIRONMENT_BACKGROUND") == "1":
        raise SystemExit("Background GUI startup is not verified. Unset AGENTIC_ENVIRONMENT_BACKGROUND and launch in foreground.")
    app = Path("/Applications/Ghostty.app")
    if not app.is_dir():
        raise SystemExit("Ghostty.app is required.")
    herdr = shutil.which("herdr") or str(ROOT / ".bootstrap/herdr/0.9.5/bin/herdr")
    if not os.access(herdr, os.X_OK):
        raise SystemExit("Herdr is required; run python3 scripts/bootstrap-user.py herdr first.")
    now = datetime.datetime.now(datetime.timezone.utc)
    tag = now.strftime("%H%M%S") + "-" + uuid.uuid4().hex[:4]
    run = ROOT / ".runs" / (now.strftime("%Y%m%dT%H%M%SZ") + "-" + tag[-4:])
    run.mkdir(parents=True)
    session = "agentic-mac-" + tag
    title = "Agentic Environment Validation [" + tag + "]"
    env = dict(os.environ, HERDR_CONFIG_PATH=str(run / "herdr.toml"),
               AGENTIC_ENVIRONMENT_RUN_DIR=str(run), AGENTIC_ENVIRONMENT_SESSION=session)
    configs = {}
    for source, filename, old, new in (
        ("config/ghostty/validation.conf", "ghostty.conf", "title = Agentic Environment Validation", "title = " + title),
        ("config/herdr/validation.toml", "herdr.toml", 'window_title = "Agentic Environment Validation: {workspace}"', 'window_title = "' + title + ': {workspace}"'),
    ):
        baseline = (ROOT / source).read_text()
        if baseline.count(old) != 1:
            raise SystemExit("Validation config title anchor changed; review the launcher before use.")
        runtime = baseline.replace(old, new)
        (run / filename).write_text(runtime)
        configs[filename] = {
            "source": source, "sourceSha256": hashlib.sha256(baseline.encode()).hexdigest(),
            "runtimeSha256": hashlib.sha256(runtime.encode()).hexdigest(), "onlyTitleChanged": True,
        }
    entry = run / "entry.sh"
    entry.write_text("#!/bin/sh\nset -eu\n" + shlex.join([
        sys.executable, str(SELF), "--record-entry", str(run)]) + ' "$$"\nexec '
        + shlex.quote(str(ROOT / "scripts/start-herdr-session.sh")) + "\n")
    entry.chmod(0o700)
    command = ["/usr/bin/open", "-n", "-a", str(app),
               "--stdout", str(run / "app.stdout"), "--stderr", str(run / "app.stderr")]
    for key in ("HERDR_CONFIG_PATH", "AGENTIC_ENVIRONMENT_RUN_DIR", "AGENTIC_ENVIRONMENT_SESSION"):
        command += ["--env", key + "=" + env[key]]
    command += ["--args", "--config-default-files=false", "--config-file=" + str(run / "ghostty.conf"),
                "--working-directory=" + str(ROOT), "-e", "/bin/sh", str(entry)]
    receipt = {
        "timeUtc": now.isoformat(), "session": session, "title": title, "mode": mode,
        "run": str(run), "command": command, "configs": configs,
        "defaultConfigFiles": False, "foregroundLaunch": True,
        "expectedHerdrImage": str(Path(herdr).resolve()),
        "scope": "Owned runtime and ordinary-pane proof; visual acceptance and task completion are separate.",
    }
    (ROOT / ".runs/latest").write_text(str(run) + "\n")

    def rpc(*args):
        result = subprocess.run([herdr, "--session", session, *args], env=env,
                                capture_output=True, text=True, timeout=5)
        if result.returncode:
            return None
        return json.loads(result.stdout)

    try:
        opened = subprocess.run(command, capture_output=True, text=True, timeout=15)
        receipt["openExitCode"] = opened.returncode
        if opened.returncode:
            raise RuntimeError("Ghostty launch command failed.")
        if not wait_until(lambda: (run / "entry.json").exists(), 12):
            raise RuntimeError("No owned entry observed. The foreground window may need operator activation; open exit 0 is not readiness.")
        observed = json.loads((run / "entry.json").read_text())
        receipt["entry"] = observed
        if observed["session"] != session or observed["herdrConfig"] != env["HERDR_CONFIG_PATH"] or not observed["stdinTty"]:
            raise RuntimeError("Owned entry context did not match the requested TTY/session/config.")
        if not wait_until(lambda: rpc("workspace", "list"), 12):
            raise RuntimeError("Owned Herdr server did not become ready.")
        images = subprocess.run(["/usr/sbin/lsof", "-a", "-p", str(observed["pid"]), "-d", "txt", "-Fn"],
                                capture_output=True, text=True, timeout=5).stdout.splitlines()
        receipt["managedImageMatches"] = "n" + receipt["expectedHerdrImage"] in images
        if not receipt["managedImageMatches"]:
            raise RuntimeError("Entry process image does not match the selected Herdr binary.")
        created = rpc("workspace", "create", "--cwd", str(ROOT), "--label", "Laptop Validation " + tag, "--focus")
        if not created:
            raise RuntimeError("Owned validation workspace could not be created.")
        pane = created["result"]["root_pane"]["pane_id"]
        receipt["paneId"] = pane

        def ordinary_shell():
            value = rpc("pane", "process-info", "--pane", pane)
            if not value:
                return None
            info = value["result"]["process_info"]
            processes = info.get("foreground_processes", [])
            if processes and info["shell_pid"] == info["foreground_process_group_id"] and all(p["name"] == "zsh" for p in processes):
                return {"shellPid": info["shell_pid"], "foregroundNames": [p["name"] for p in processes]}
            return None

        shell = wait_until(ordinary_shell, 15)
        if not shell:
            raise RuntimeError("Ordinary foreground zsh was not observed; no probe/task was typed.")
        receipt["ordinaryShell"] = shell
        probe = shlex.join([sys.executable, str(SELF), "--record-pane", str(run)])
        submitted = subprocess.run([herdr, "--session", session, "pane", "run", pane, probe],
                                   env=env, capture_output=True, timeout=5)
        if submitted.returncode or not wait_until(lambda: (run / "pane-ready.json").exists(), 8):
            raise RuntimeError("Ordinary-pane readiness probe did not complete; no task was submitted.")
        ready = json.loads((run / "pane-ready.json").read_text())
        receipt["readinessReceipt"] = "pane-ready.json"
        if (ready["status"] != "PASS" or ready["parentPid"] != shell["shellPid"]
                or ready["herdrContext"]["AGENTIC_ENVIRONMENT_SESSION"] != session
                or ready["herdrContext"]["HERDR_PANE_ID"] != pane
                or ready["herdrResolved"] != receipt["expectedHerdrImage"]):
            raise RuntimeError("Pane readiness/TTY/session proof failed; no task was submitted.")
        receipt["status"] = "WORKBENCH_READY"
        if mode == "--acceptance":
            task = "AGENTIC_ENVIRONMENT_RUN_DIR=" + shlex.quote(str(run)) + " " + shlex.join([
                sys.executable, str(ROOT / "scripts/run-fixture-acceptance.py")])
            task += " > " + shlex.quote(str(run / "fixture-console.log")) + " 2>&1"
            submitted = subprocess.run([herdr, "--session", session, "pane", "run", pane, task],
                                       env=env, capture_output=True, timeout=5)
            if submitted.returncode:
                raise RuntimeError("Workbench ready, but task submission failed.")
            receipt["status"] = "TASK_SUBMITTED"
            receipt["taskResult"] = str(run / "task-result.json")
            receipt["taskStatus"] = "PENDING; read the task receipt after completion"
    except (RuntimeError, subprocess.TimeoutExpired, OSError, KeyError, ValueError) as error:
        receipt["status"] = "NOT_READY"
        receipt["failure"] = str(error)
        write_json(run / "launch.json", receipt)
        print(json.dumps({"status": receipt["status"], "run": str(run), "title": title, "failure": str(error)}, indent=2))
        return 1
    write_json(run / "launch.json", receipt)
    print(json.dumps({key: receipt[key] for key in ("status", "run", "title", "session", "paneId")}, indent=2))
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--record-entry":
        record_entry(Path(sys.argv[2]), int(sys.argv[3]))
    elif len(sys.argv) == 3 and sys.argv[1] == "--record-pane":
        record_pane(Path(sys.argv[2]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("mode", nargs="?", default="workbench", choices=["workbench"])
        parser.add_argument("--acceptance", action="store_true", help="Submit one isolated Codex task after normal-pane readiness")
        options = parser.parse_args()
        raise SystemExit(launch("--acceptance" if options.acceptance else options.mode))

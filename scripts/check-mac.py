#!/usr/bin/env python3
"""Report the initial Mac tool and separate-Ghostty checks without claiming acceptance."""
from pathlib import Path
import argparse, hashlib, json, os, platform, plistlib, shutil, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
GHOSTTY = Path("/Applications/Ghostty.app/Contents/MacOS/ghostty")
CONFIG = ROOT / "config/ghostty/validation.conf"

def run(args):
    completed = subprocess.run(args, text=True, capture_output=True)
    output = (completed.stdout + completed.stderr).strip()
    return {"exitCode": completed.returncode if not output.startswith("error:") else 1, "output": output}

def installed_version(executable, *args):
    if not executable or not Path(executable).is_file():
        return None
    result = subprocess.run([executable, *args], text=True, capture_output=True)
    lines = result.stdout.splitlines()
    return lines[0].strip() if result.returncode == 0 and lines else None


def app_version(name):
    for directory in (Path("/Applications"), Path.home() / "Applications"):
        info = directory / f"{name}.app/Contents/Info.plist"
        if info.is_file():
            return plistlib.loads(info.read_bytes()).get("CFBundleShortVersionString")
    return None


def observe_versions(nix_binary):
    baseline = json.loads((ROOT / "config/herdr/baseline.json").read_text())
    pins = json.loads((ROOT / "tools/versions.json").read_text())
    lock = json.loads((ROOT / "flake.lock").read_text())["nodes"]
    active_path = Path("/run/current-system/darwin-version.json")
    active = json.loads(active_path.read_text()) if active_path.is_file() else {}
    home = Path.home()
    herdr_app = app_version("Herdr")
    herdr_core = installed_version(home / ".local/bin/hc", "--version")
    herdr_tui = installed_version(ROOT / "scripts/herdr.sh", "--version")
    codex = installed_version(baseline["codex"]["command"], "--version")
    nix = installed_version(nix_binary, "--version")
    expected_app = baseline["app"]["version"]
    expected_core = "hc " + baseline["core"]["version"]
    expected_tui = "herdr " + pins["herdr"]["version"]
    expected_codex = "codex-cli " + baseline["codex"]["observedVersion"]
    expected_nix = "nix (Nix) " + pins["nix-installer"]["version"]
    comparisons = {
        "herdrApp": (herdr_app, expected_app),
        "herdrCore": (herdr_core, expected_core),
        "herdrTui": (herdr_tui, expected_tui),
        "homebrewCodexObservation": (codex, expected_codex),
        "nixInstallerVersion": (nix, expected_nix),
        "activeNixpkgs": (active.get("nixpkgsRevision"), lock["nixpkgs"]["locked"]["rev"]),
        "activeNixDarwin": (active.get("darwinRevision"), lock["nix-darwin"]["locked"]["rev"]),
    }
    return {
        "macOS": {"version": installed_version("/usr/bin/sw_vers", "-productVersion"),
                  "build": installed_version("/usr/bin/sw_vers", "-buildVersion")},
        "architecture": platform.machine(),
        "activeNixConfiguration": active.get("configurationRevision"),
        "comparison": {
            name: {"observed": observed, "expected": expected,
                   "status": "UNOBSERVED" if observed is None else "MATCH" if observed == expected else "DRIFT"}
            for name, (observed, expected) in comparisons.items()
        },
        "installedTools": {
            "ghostty": app_version("Ghostty"),
            "vscode": app_version("Visual Studio Code"),
            "neovim": installed_version(shutil.which("nvim"), "--version"),
            "just": installed_version(shutil.which("just"), "--version"),
        },
        "managedHerdrProfiles": {
            name: (home / ".config/agentic-environment" / name).is_file()
            for name in ("herdr-baseline.json", "herdr-programs.json")
        },
    }


parser = argparse.ArgumentParser(description=__doc__)
modes = parser.add_mutually_exclusive_group()
modes.add_argument("--versions-only", action="store_true", help="Read installed versions and compare them with repo pins")
modes.add_argument("--bootstrap-only", action="store_true", help="Check the user-level Herdr/Ghostty slice without requiring Nix")
args = parser.parse_args()
default_nix = Path("/nix/var/nix/profiles/default/bin/nix")
nix_binary = shutil.which("nix") or (str(default_nix) if default_nix.is_file() else None)
if args.versions_only:
    print(json.dumps(observe_versions(nix_binary), indent=2))
    sys.exit(0)

result = {"host": os.environ.get("AGENTIC_ENVIRONMENT_HOST", "laptop-01"), "system": platform.system(), "architecture": platform.machine(), "checks": {}}
checks = result["checks"]
checks["herdr"] = run([str(ROOT / "scripts/herdr.sh"), "--version"])
checks["ghostty"] = run([str(GHOSTTY), "+version"]) if GHOSTTY.exists() else {"exitCode": 127, "output": "Ghostty.app missing"}
if GHOSTTY.exists():
    checks["ghosttyConfigSyntax"] = run([str(GHOSTTY), "+validate-config", f"--config-file={CONFIG}"])
    checks["ghosttyConfigIsolation"] = {"status": "GUI_RUN_REQUIRED", "output": "Explicit-file validation uses only that file; GUI launch isolation is verified separately."}
checks["nix"] = run([nix_binary, "--version"]) if nix_binary else {"exitCode": 127, "output": "Nix absent; multi-user administrator bootstrap pending"}
if nix_binary:
    checks["nix"]["path"] = nix_binary
    checks["nix"]["resolvedPath"] = str(Path(nix_binary).resolve())
    checks["nixDaemon"] = run([nix_binary, "--extra-experimental-features", "nix-command flakes", "store", "info", "--store", "daemon", "--json"])
else:
    checks["nixDaemon"] = {"exitCode": 127, "output": "Nix absent; daemon verification unavailable"}
checks["configurationHash"] = hashlib.sha256(CONFIG.read_bytes()).hexdigest()
result["acceptance"] = {"twoMacReproduction": "UNRUN", "desktopSystemValues": "RUN_CHECK_DESKTOP_FOR_TYPED_VALUES", "ghosttyHerdrCodexTask": "SEPARATE_RUN_REQUIRED"}
supporting_pass = all(isinstance(v, str) or v.get("exitCode", 0) == 0 for k,v in checks.items() if k not in {"nix", "nixDaemon"})
latest = ROOT / ".runs/latest"
if latest.exists():
    receipt = Path(latest.read_text().strip()) / "task-result.json"
    if receipt.exists():
        task = json.loads(receipt.read_text())
        result["acceptance"]["ghosttyHerdrCodexTask"] = {"status": task["status"], "receipt": str(receipt), "scope": task["scope"]}
result["checkScope"] = "BOOTSTRAP_ONLY" if args.bootstrap_only else "MAC_PREFLIGHT"
result["overallStatus"] = "PASS" if supporting_pass and (args.bootstrap_only or all(checks[key]["exitCode"] == 0 for key in ["nix", "nixDaemon"])) else "INCOMPLETE"
print(json.dumps(result, indent=2))
sys.exit(0 if result["overallStatus"] == "PASS" else 3)

#!/usr/bin/env python3
"""Report the Mac tool versions and Nix daemon checks without claiming acceptance."""
from pathlib import Path
import argparse, json, os, platform, plistlib, shutil, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
# Agent CLIs declared as Homebrew casks in modules/darwin.nix; versions are observed, not pinned.
AGENT_CLIS = {"codex": "/opt/homebrew/bin/codex", "claudeCode": "/opt/homebrew/bin/claude", "agy": "/opt/homebrew/bin/agy"}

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
    pins = json.loads((ROOT / "tools/versions.json").read_text())
    lock = json.loads((ROOT / "flake.lock").read_text())["nodes"]
    active_path = Path("/run/current-system/darwin-version.json")
    active = json.loads(active_path.read_text()) if active_path.is_file() else {}
    nix = installed_version(nix_binary, "--version")
    expected_nix = "nix (Nix) " + pins["nix-installer"]["version"]
    comparisons = {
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
            **{name: installed_version(path, "--version") for name, path in AGENT_CLIS.items()},
            "orca": app_version("Orca"),
            "vscode": app_version("Visual Studio Code"),
            "neovim": installed_version(shutil.which("nvim"), "--version"),
            "just": installed_version(shutil.which("just"), "--version"),
        },
    }


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--versions-only", action="store_true", help="Read installed versions and compare them with repo pins")
args = parser.parse_args()
default_nix = Path("/nix/var/nix/profiles/default/bin/nix")
nix_binary = shutil.which("nix") or (str(default_nix) if default_nix.is_file() else None)
if args.versions_only:
    print(json.dumps(observe_versions(nix_binary), indent=2))
    sys.exit(0)

result = {"host": os.environ.get("AGENTIC_ENVIRONMENT_HOST", "laptop-01"), "system": platform.system(), "architecture": platform.machine(), "checks": {}}
checks = result["checks"]
checks["nix"] = run([nix_binary, "--version"]) if nix_binary else {"exitCode": 127, "output": "Nix absent; multi-user administrator bootstrap pending"}
if nix_binary:
    checks["nix"]["path"] = nix_binary
    checks["nix"]["resolvedPath"] = str(Path(nix_binary).resolve())
    checks["nixDaemon"] = run([nix_binary, "--extra-experimental-features", "nix-command flakes", "store", "info", "--store", "daemon", "--json"])
else:
    checks["nixDaemon"] = {"exitCode": 127, "output": "Nix absent; daemon verification unavailable"}
result["acceptance"] = {"twoMacReproduction": "UNRUN", "desktopSystemValues": "RUN_CHECK_DESKTOP_FOR_TYPED_VALUES"}
result["checkScope"] = "MAC_PREFLIGHT"
result["overallStatus"] = "PASS" if all(checks[key]["exitCode"] == 0 for key in ["nix", "nixDaemon"]) else "INCOMPLETE"
print(json.dumps(result, indent=2))
sys.exit(0 if result["overallStatus"] == "PASS" else 3)

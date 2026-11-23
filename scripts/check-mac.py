#!/usr/bin/env python3
"""Report the initial Mac tool and separate-Ghostty checks without claiming acceptance."""
from pathlib import Path
import argparse, hashlib, json, os, platform, shutil, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
GHOSTTY = Path("/Applications/Ghostty.app/Contents/MacOS/ghostty")
CONFIG = ROOT / "config/ghostty/validation.conf"

def run(args):
    completed = subprocess.run(args, text=True, capture_output=True)
    output = (completed.stdout + completed.stderr).strip()
    return {"exitCode": completed.returncode if not output.startswith("error:") else 1, "output": output}

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--bootstrap-only", action="store_true", help="Check the user-level Herdr/Ghostty slice without requiring Nix")
args = parser.parse_args()
result = {"host": os.environ.get("AGENTIC_ENVIRONMENT_HOST", "laptop-01"), "system": platform.system(), "architecture": platform.machine(), "checks": {}}
checks = result["checks"]
checks["herdr"] = run([str(ROOT / "scripts/herdr.sh"), "--version"])
checks["ghostty"] = run([str(GHOSTTY), "+version"]) if GHOSTTY.exists() else {"exitCode": 127, "output": "Ghostty.app missing"}
if GHOSTTY.exists():
    checks["ghosttyConfigSyntax"] = run([str(GHOSTTY), "+validate-config", f"--config-file={CONFIG}"])
    checks["ghosttyConfigIsolation"] = {"status": "GUI_RUN_REQUIRED", "output": "Explicit-file validation uses only that file; GUI launch isolation is verified separately."}
default_nix = Path("/nix/var/nix/profiles/default/bin/nix")
nix_binary = shutil.which("nix") or (str(default_nix) if default_nix.is_file() else None)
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

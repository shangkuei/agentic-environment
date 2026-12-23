#!/usr/bin/env python3
"""Read-only inventory of a built Mac closure and its actual destination metadata.

Does not execute activate, darwin-rebuild check, a dry-run switch, sudo, or a
Home Manager activation. Reports hashes/metadata, not global config contents.
"""
from pathlib import Path
import argparse, datetime, hashlib, json, os, plistlib, re, shlex, shutil, stat, subprocess, sys

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("profile", nargs="?", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"))
parser.add_argument("--verify-receipt", type=Path, help="Refuse source, closure or destination drift from a prior clean receipt")
parser.add_argument("--json", action="store_true", help="print the summary as JSON instead of text")
args = parser.parse_args()
if not args.profile or not (ROOT / "hosts" / f"{args.profile}.nix").is_file():
    parser.error(f"name a profile from hosts/ (got {args.profile!r}; AGENTIC_ENVIRONMENT_PROFILE is set after the first activation)")
STAGES = 6
def step(number, text):
    """Progress goes to stderr so stdout stays the result; under activate.py it is a sub-step."""
    if os.environ.get("AGENTIC_SUBSTEPS"):
        print(f"    \033[36m-> [{number}/{STAGES}]\033[0m {text}", file=sys.stderr, flush=True)
    else:
        print(f"\033[1;36m==> [{number}/{STAGES}] {text}\033[0m", file=sys.stderr, flush=True)
step(1, f"Evaluating the {args.profile} configuration")
closure = (ROOT / f"result-{args.profile}").resolve(strict=True)
if not str(closure).startswith("/nix/store/"):
    raise SystemExit("Expected a built Nix store closure")
nix = shutil.which("nix") or "/nix/var/nix/profiles/default/bin/nix"
prefix = [nix, "--extra-experimental-features", "nix-command flakes"]
attribute = f".#darwinConfigurations.{args.profile}"
def evaluate(suffix, apply=None):
    command = prefix + ["eval", "--json", "--no-write-lock-file", attribute + suffix]
    if apply: command += ["--apply", apply]
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=60)
    if completed.returncode:
        raise SystemExit(completed.stderr.strip())
    return json.loads(completed.stdout)
def metadata(path, hash_contents=True):
    path = Path(path)
    try: info = path.lstat()
    except FileNotFoundError: return {"path": str(path), "exists": False}
    value = {"path": str(path), "exists": True, "mode": oct(stat.S_IMODE(info.st_mode)), "uid": info.st_uid, "gid": info.st_gid,
             "type": "symlink" if path.is_symlink() else "file" if path.is_file() else "directory" if path.is_dir() else "other"}
    if path.is_symlink(): value["target"] = os.readlink(path)
    if path.is_file() and hash_contents:
        try: value["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        except PermissionError:
            value["contentReadable"] = False
            value["size"] = info.st_size
            value["mtimeNs"] = info.st_mtime_ns
    return value
def not_installed(brew, kind, selected, run=subprocess.run):
    """Selected casks or formulas brew does not list as installed. Compares full names, because
    `brew list --versions` with a tap-qualified cask prints nothing even when it is installed."""
    completed = run([str(brew), "list", kind, "--full-name"], env={**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1"},
                    text=True, capture_output=True, timeout=30)
    if completed.returncode:
        raise SystemExit(f"brew list {kind} --full-name failed; cannot tell what is installed: {completed.stderr.strip()}")
    installed = set(completed.stdout.split())
    return [name for name in selected if name not in installed]
def orca_version(directories):
    """The installed Orca version, or None when there is none to read. A damaged or
    half-updated app reads as None, whatever plistlib raises, and must not stop the review."""
    for directory in directories:
        info = directory / "Orca.app/Contents/Info.plist"
        try:
            if info.is_file():
                version = plistlib.loads(info.read_bytes()).get("CFBundleShortVersionString")
                return version if isinstance(version, str) else None
        except Exception:
            return None
    return None
def check_orca_minimum(installed, minimum):
    """Stop when the installed Orca is older than the minimum. An unknown version only prints a
    reminder, because on a new Mac activation is what installs Orca."""
    def parts(version):  # The same ordering as version() in check-updates.py.
        match = re.search(r"\b(?:v)?(\d+(?:\.\d+)+)\b", version or "")
        return tuple(int(part) for part in re.sub(r"(?:\.0)+$", "", match[1]).split(".")) if match else None
    current = parts(installed)
    if current is None:
        print(f"Reminder: the installed Orca version is unknown, so the minimum {minimum} could not be checked.", file=sys.stderr)
    elif current < parts(minimum):
        raise SystemExit(f"Orca {installed} is older than the minimum {minimum}; do not activate. "
                         "Activation does not upgrade Orca: update Orca yourself, then try again.")
def nonempty(value):
    if isinstance(value, dict):
        return {key: current for key, item in value.items() if (current := nonempty(item)) not in [None, {}, []]}
    return value

config = evaluate(".config", 'config: { primaryUser = config.system.primaryUser; configurationRevision = config.system.configurationRevision; nixManaged = config.nix.enable; packages = map (p: { name = p.pname or p.name; version = p.version or null; }) config.home-manager.users.${config.system.primaryUser}.home.packages; homeDirectory = config.users.users.${config.system.primaryUser}.home; }')
evaluated_closure = evaluate(".system.outPath")
if evaluated_closure != str(closure):
    raise SystemExit("Built result differs from evaluated checkout; rebuild before reviewing")
step(2, "Reading current desktop preferences")
completed = subprocess.run([sys.executable, str(ROOT / "scripts/check-desktop.py"), "--profile", args.profile, "--observe"], cwd=ROOT, text=True, capture_output=True, timeout=60)
if completed.returncode:
    try:
        failed = [x["domain"] + ":" + x["key"] for x in json.loads(completed.stdout)["declaredChecks"] if not x["matches"]]
        detail = ", ".join(failed)
    except (ValueError, KeyError):
        detail = completed.stderr.strip()
    raise SystemExit("Desktop preference preflight failed; do not activate: " + detail)
desktop = json.loads(completed.stdout)
config["desktopDefaults"] = desktop["declaredDefaults"]
home = Path(config["homeDirectory"])
# Upgrade ownership must be proven from the currently active closure's generated
# HM wrapper/generation, not from an arbitrary identical file or store symlink.
active_context = {"closure": None, "configurationRevision": None, "homeFiles": None}
active_link = Path("/run/current-system")
if active_link.is_symlink():
    active_closure = active_link.resolve(strict=True)
    active_context["closure"] = str(active_closure)
    active_context["configurationRevision"] = json.loads((active_closure / "darwin-version.json").read_text()).get("configurationRevision")
    wrapper = re.search(r"(/nix/store/[^\s]+-activation-" + re.escape(config["primaryUser"]) + r")", (active_closure / "activate").read_text())
    if wrapper:
        generation = re.search(r"exec (/nix/store/[^\s]+-home-manager-generation)/activate", Path(wrapper.group(1)).read_text())
        if generation:
            active_files = (Path(generation.group(1)) / "home-files").resolve(strict=True)
            if str(active_files).startswith("/nix/store/") and active_files.name.endswith("-home-manager-files"):
                active_context["homeFiles"] = str(active_files)
step(3, "Comparing Home Manager files with the active generation")
files = evaluate(".config.home-manager.users." + config["primaryUser"] + ".home.file", 'files: builtins.attrValues (builtins.mapAttrs (name: value: { inherit (value) target force; source = toString value.source; }) files)')
activate = (closure / "activate").read_text()
# Review Brew effects separately from Home Manager. Activation may install a missing selected
# formula or cask but must not update, upgrade or clean packages. Keep in step with modules/darwin.nix.
SELECTED_TAPS = ["stablyai/orca"]
SELECTED_BREWS = ["code-cli", "openssh"]
SELECTED_CASKS = ["antigravity-cli", "claude", "claude-code@latest", "codex", "rex-app", "stablyai/orca/orca",
                  "hammerspoon", "visual-studio-code", "zed",
                  "bitwarden", "discord", "google-chrome", "notion", "docker-desktop",
                  "font-fira-code-nerd-font", "font-jetbrains-mono-nerd-font", "font-meslo-lg-nerd-font",
                  "vlc", "yubico-authenticator"]
# The oldest Orca this configuration may be activated with.
ORCA_MINIMUM = "1.4.314"
SELECTED_BREWFILE = sorted([f'tap "{name}"' for name in SELECTED_TAPS] +
                           [f'brew "{name}", trusted: true' for name in SELECTED_BREWS] +
                           [f'cask "{name}", trusted: true' for name in SELECTED_CASKS])
installed_orca = orca_version([Path("/Applications"), home / "Applications"])
check_orca_minimum(installed_orca, ORCA_MINIMUM)
step(4, "Checking Homebrew taps, formulas and casks against the allowlist")
homebrew = evaluate(".config.homebrew", 'h: { inherit (h) enable brews casks taps masApps caskArgs onActivation; }')
homebrew_effects = {"configuration": homebrew}
if homebrew["enable"]:
    policy = homebrew["onActivation"]
    selected = homebrew["casks"]
    if (homebrew["masApps"] or
        sorted(entry["brewfileLine"] for entry in homebrew["taps"] + homebrew["brews"] + selected) != SELECTED_BREWFILE or
        any(value is not None for value in homebrew["caskArgs"].values()) or
        policy["autoUpdate"] or policy["upgrade"] or policy["cleanup"] != "none" or
        policy["extraEnv"] or policy["extraFlags"]):
        raise SystemExit("Homebrew effects exceed the selected cask policy")
    brew_text = evaluate(".config.system.activationScripts.homebrew.text")
    if brew_text not in activate:
        raise SystemExit("Built activation differs from evaluated Homebrew commands")
    paths = re.findall(r"--file='(/nix/store/[^']+-Brewfile)'", brew_text)
    if len(paths) != 1:
        raise SystemExit("Expected one immutable generated Brewfile")
    brewfile = Path(paths[0])
    contents = brewfile.read_text()
    entries = [line.strip() for line in contents.splitlines()
               if line.strip() and not line.lstrip().startswith("#")]
    if sorted(entries) != SELECTED_BREWFILE:
        raise SystemExit("Generated Brewfile exceeds the selected cask policy")
    brew = Path("/opt/homebrew/bin/brew")
    # Version record only: brew exits 1 here when any selected cask is missing or comes from a tap.
    installed = subprocess.run([str(brew), "list", "--cask", "--versions", *SELECTED_CASKS],
                               env={**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1"},
                               text=True, capture_output=True, timeout=30)
    homebrew_effects.update({"activationText": brew_text,
                            "activationSha256": hashlib.sha256(brew_text.encode()).hexdigest(),
                            "brewfile": str(brewfile), "brewfileContents": contents,
                            "brewfileSha256": hashlib.sha256(brewfile.read_bytes()).hexdigest(),
                            "installedCasks": installed.stdout.strip(),
                            "casksToInstall": not_installed(brew, "--cask", SELECTED_CASKS),
                            "brewsToInstall": not_installed(brew, "--formula", SELECTED_BREWS),
                            "brewExecutable": metadata(brew),
                            "codexExecutable": metadata("/opt/homebrew/bin/codex")})
# Verify plist payload types and exact keys, not just command text. The generated
# fragment must also be present verbatim in the immutable closure being reviewed.
user_defaults_text = evaluate(".config.system.activationScripts.userDefaults.text")
if user_defaults_text not in activate:
    raise SystemExit("Built activation differs from evaluated user-defaults commands")
tokens = shlex.split(user_defaults_text, comments=True)
desktop_commands = []
for index, token in enumerate(tokens):
    if token != "defaults": continue
    if tokens[index + 1] != "write":
        raise SystemExit("Unexpected defaults action in activation")
    domain, key, payload = tokens[index + 2:index + 5]
    value = plistlib.loads(payload.encode())
    value_type = "boolean" if isinstance(value, bool) else "integer" if isinstance(value, int) else "float" if isinstance(value, float) else "string" if isinstance(value, str) else "unsupported"
    desktop_commands.append({"domain": "NSGlobalDomain" if domain == "-g" else domain, "key": key, "value": value, "type": value_type})
actual_commands = {(x["domain"], x["key"]): (x["value"], x["type"]) for x in desktop_commands}
expected_commands = {(x["domain"], x["key"]): (x["expectedValue"], x["expectedType"]) for x in desktop["declaredChecks"]}
if actual_commands != expected_commands or len(desktop_commands) != len(expected_commands):
    raise SystemExit("Generated defaults commands differ from approved keys/types")
desktop_restarts = [line.strip() for line in user_defaults_text.splitlines() if "killall" in line]
step(5, "Inventorying /etc, SSH host keys and protected paths")
known = {}
block = re.search(r"declare -A etcSha256Hashes=\(\n(.*?)\n\)", activate, re.S)
if block:
    for line in block.group(1).splitlines():
        match = re.match(r"\s*\[([^]]+)\]=(.*)$", line)
        if match: known[match[1]] = re.findall(r"[a-f0-9]{64}", match[2])
etc = []
for item in sorted((closure / "etc").rglob("*")):
    if not item.is_symlink(): continue
    relative = str(item.relative_to(closure / "etc"))
    current = metadata(Path("/etc") / relative)
    target = metadata(item)
    recognized = not current["exists"] or current.get("target") == "/etc/static/" + relative or current.get("sha256") in known.get(relative, [])
    etc.append({"relative": relative, "generated": target, "current": current, "recognizedByGeneratedGuard": recognized})
hm = []
for item in files:
    destination = metadata(home / item["target"])
    owned = bool(active_context["homeFiles"] and destination.get("type") == "symlink" and destination.get("target") == str(Path(active_context["homeFiles"]) / item["target"]))
    hm.append({**item, "destination": destination, "ownedByActiveGeneration": owned})
preserved = [metadata(home / name) for name in [".zprofile", ".zlogin", ".codex/config.toml", ".local/bin/agentic-plan"]]
special = [metadata(name) for name in ["/var/lib/linux-builder", "/Applications/Nix Apps", "/Library/Fonts/Nix Fonts", "/etc/hosts.before-nix-darwin", "/etc/ssh/authorized_keys.d", "/etc/ssh/nix_authorized_keys.d", "/run", "/run/current-system", "/nix/var/nix/profiles/system", str(home / ".local/state/nix/profiles/home-manager"), "/Library/LaunchDaemons/org.nixos.nix-daemon.plist", "/Library/LaunchDaemons/org.nixos.activate-system.plist"]]
special += [metadata(name) for name in ["/etc/static", "/etc/nix/nix.conf", "/etc/synthetic.conf", "/etc/profile", "/etc/pam.d/sudo", "/var/run/current-system", str(home / "Applications"), str(home / "Applications/Nix Apps"), str(home / ".nix-profile"), str(home / ".local/state/nix/profiles"), str(home / ".local/state/home-manager/profiles/home-manager"), str(home / ".local/state/home-manager/gcroots/current-home"), f"/nix/var/nix/profiles/per-user/{config['primaryUser']}/home-manager"]]
special += [metadata("/etc/" + item["relative"] + ".before-nix-darwin") for item in etc]
# Private host-key contents are never read or hashed; presence/size is sufficient.
ssh_keys = []
for kind in ["rsa", "ecdsa", "ed25519"]:
    path = Path("/etc/ssh/ssh_host_" + kind + "_key")
    current = metadata(path, hash_contents=False)
    if current["exists"]: current["size"] = path.stat().st_size
    ssh_keys.append(current)
read_flags = {}
for path, marker in [("/etc/profile", "etc/profile.d/nix-daemon.sh"), ("/etc/pam.d/sudo", "sudo_local"), ("/etc/pam.d/sudo", "security.pam.enableSudoTouchIdAuth")]:
    p = Path(path)
    read_flags[path + ":" + marker] = p.is_file() and marker in p.read_text()
synthetic = Path("/etc/synthetic.conf")
try:
    read_flags["syntheticRunEntryCount"] = sum(bool(re.match(r"^run(?:\s|$)", line)) for line in synthetic.read_text().splitlines()) if synthetic.is_file() else 0
except PermissionError:
    read_flags["syntheticRunEntryCount"] = "unreadable without administrator"
launchd = [str(path.relative_to(closure / "Library/LaunchDaemons")) for path in (closure / "Library/LaunchDaemons").iterdir()] if (closure / "Library/LaunchDaemons").exists() else []
protected_targets = {str(home / item["target"]) for item in files}
protected_clear = not protected_targets.intersection(item["path"] for item in preserved)
now = datetime.datetime.now(datetime.timezone.utc)
run = ROOT / ".runs" / (now.strftime("%Y%m%dT%H%M%SZ") + "-activation-review")

report = {"timeUtc": now.isoformat(), "profile": args.profile, "nixEnvExecutable": str(Path("/nix/var/nix/profiles/default/bin").resolve(strict=True) / "nix-env"), "closure": str(closure), "derivation": evaluate(".system.drvPath"), "lockSha256": hashlib.sha256((ROOT / "flake.lock").read_bytes()).hexdigest(),
          "gitRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "gitDirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()),
          "desktopPreferenceChecks": desktop["declaredChecks"], "desktopPreferenceCommands": desktop_commands, "desktopRestartCommands": desktop_restarts, "unmanagedDesktopObservations": desktop["unmanagedObservations"], "activeSystemContext": active_context, "configuration": {**config, "desktopDefaults": nonempty(config["desktopDefaults"])}, "homeManagerTargets": hm, "etcTargets": etc, "launchDaemons": launchd, "homebrewEffects": homebrew_effects,
          # Kept out of `compared` below: Orca updates itself, so a different version is not drift.
          "orcaVersion": installed_orca,
          "sshHostKeyMetadata": ssh_keys, "preservedPaths": preserved, "protectedPathTakeoverAbsent": protected_clear, "specialDestinations": special, "precheckFlags": read_flags,
          "desktopDefaultsWriteCommands": re.findall(r"^.*\bdefaults (?:write|delete)\b.*$", activate, re.M),
          "activationSha256": hashlib.sha256((closure / "activate").read_bytes()).hexdigest(), "preCheckLinuxBuilderRemoval": "rm -rf /var/lib/linux-builder" in activate.split('if [[ "${checkActivation:-0}"')[0],
          "safeActivationDryRun": False, "safeCheckEvidence": "../agentic-environment-context/.scratch/macos-environment-baseline/evidence/2026-11-19-nix-check-safety.json",
          "scope": "Read-only generated effects/destination inventory; reviewed target activation and full Mac acceptance remain pending"}
step(6, "Verifying against the receipt" if args.verify_receipt else "Writing the review receipt")
if args.verify_receipt:
    expected = json.loads(args.verify_receipt.read_text())
    if expected["gitDirty"] or report["gitDirty"]:
        raise SystemExit("Activation requires the reviewed clean source revision")
    compared = ["profile", "nixEnvExecutable", "closure", "derivation", "lockSha256", "gitRevision", "desktopPreferenceChecks", "desktopPreferenceCommands", "desktopRestartCommands", "activeSystemContext", "configuration", "homeManagerTargets", "etcTargets", "sshHostKeyMetadata", "preservedPaths", "specialDestinations", "precheckFlags", "activationSha256", "launchDaemons", "homebrewEffects"]
    changed = [key for key in compared if report[key] != expected[key]]
    if changed: raise SystemExit("Review drift; do not activate: " + ", ".join(changed))
    if any(not item["recognizedByGeneratedGuard"] for item in etc) or any(item["destination"]["exists"] and not item["ownedByActiveGeneration"] for item in hm) or not protected_clear:
        raise SystemExit("Destination collision; do not activate")
    print(json.dumps({"verifiedReceipt": str(args.verify_receipt), "gitRevision": report["gitRevision"], "closure": str(closure), "destinationDrift": False}))
    raise SystemExit(0)
run.mkdir(parents=True)
(run / "review.json").write_text(json.dumps(report, indent=2) + "\n")
(ROOT / ".runs/nix-activation-review-latest").write_text(str(run / "review.json") + "\n")
summary = {"receipt": str(run / "review.json"), "closure": str(closure), "derivation": report["derivation"], "nixManaged": config["nixManaged"], "desktopDefaults": report["configuration"]["desktopDefaults"], "homebrewPolicy": homebrew_effects, "homeManagerTargets": len(hm), "etcTargets": len(etc), "unrecognizedEtcCollisions": [item["current"]["path"] for item in etc if not item["recognizedByGeneratedGuard"]], "homeManagerExistingTargets": [item["destination"]["path"] for item in hm if item["destination"]["exists"]], "homeManagerUnknownCollisions": [item["destination"]["path"] for item in hm if item["destination"]["exists"] and not item["ownedByActiveGeneration"]], "activeSystemContext": active_context, "launchDaemons": launchd, "protectedPathTakeoverAbsent": protected_clear, "safeActivationDryRun": False}
if args.json:
    print(json.dumps(summary, indent=2))
    raise SystemExit(0)
blockers = summary["unrecognizedEtcCollisions"] + summary["homeManagerUnknownCollisions"]
lines = [
    f"Source        {report['gitRevision'][:12]}{' (dirty)' if report['gitDirty'] else ''}",
    f"Active system {active_context['closure'] or 'none (first activation)'}",
    f"New system    {closure}",
    f"Home Manager  {len(hm)} files, {len(summary['homeManagerExistingTargets'])} already present",
    f"/etc          {len(etc)} files",
    f"Homebrew      install casks: {', '.join(homebrew_effects.get('casksToInstall') or []) or 'none'}; formulas: {', '.join(homebrew_effects.get('brewsToInstall') or []) or 'none'}",
    f"Desktop       {len(desktop_commands)} preference writes",
    f"Receipt       {run / 'review.json'}",
]
print("\n".join(lines))
if blockers or not protected_clear or report["gitDirty"]:
    print("\nBLOCKED: " + "; ".join(filter(None, [
        "collisions: " + ", ".join(blockers) if blockers else "",
        "a protected path would be taken over" if not protected_clear else "",
        "commit the source first" if report["gitDirty"] else ""])))
    raise SystemExit(1)
print("\nReady. Activate with: just activate " + args.profile)

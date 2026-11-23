#!/usr/bin/env python3
"""Inspect, stage and bootstrap the selected signed Herdr baseline.

Existing installations are never replaced or downgraded. The native vendor
updater remains their owner. Core lifecycle tests use a separate script/session.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]


class BaselineError(RuntimeError):
    pass


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_manifest(path):
    data = json.loads(Path(path).read_text())
    if data.get("schemaVersion") != 1 or data.get("system") != "aarch64-darwin":
        raise BaselineError("Unsupported baseline schema/platform")
    for name in ("app", "core"):
        item = data[name]
        if not item["url"].startswith("https://releases.herdr.dev/"):
            raise BaselineError("Expected an official HTTPS release URL")
        if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
            raise BaselineError("Invalid artifact checksum")
        if not re.fullmatch(r"\d+\.\d+\.\d+", item["version"]):
            raise BaselineError("Invalid baseline version")
    return data


def command(argv, timeout=30):
    result = subprocess.run([str(x) for x in argv], capture_output=True,
                            text=True, timeout=timeout)
    if result.returncode:
        raise BaselineError("Command failed: " + str(argv[0]) + ": " +
                            (result.stderr.strip() or str(result.returncode)))
    return result.stdout.strip()


def bundle_version(bundle):
    return plistlib.loads((Path(bundle) / "Contents/Info.plist").read_bytes()).get(
        "CFBundleShortVersionString")


def verify_bundle(bundle, item):
    requirement = ('=identifier "' + item["identifier"] +
                   '" and anchor apple generic and certificate leaf[subject.OU] = "' +
                   item["team"] + '"')
    command(["/usr/bin/codesign", "--verify", "--deep", "--strict", "-R",
             requirement, bundle])
    version = bundle_version(bundle)
    if version != item["version"]:
        raise BaselineError("Bundle version drift: " + str(bundle))
    return {"version": version, "signature": "verified", "bundle": str(bundle)}


def extract_archive(archive, destination, expected_hash):
    archive, destination = Path(archive), Path(destination)
    if digest(archive) != expected_hash:
        raise BaselineError("Artifact checksum mismatch; nothing extracted")
    if destination.exists():
        raise BaselineError("Staging destination already exists")
    with tarfile.open(archive, "r:gz") as stream:
        for item in stream.getmembers():
            parts = PurePosixPath(item.name)
            if parts.is_absolute() or ".." in parts.parts or item.isdev():
                raise BaselineError("Unsafe archive member")
            # The data filter also rejects links outside the destination.
            tarfile.data_filter(item, str(destination))
        destination.mkdir(parents=True)
        stream.extractall(destination, filter="data")


def stage(data, output, overrides=None):
    output = Path(output)
    if output.exists():
        raise BaselineError("Use a new staging directory")
    paths = {**data.get("archives", {}), **(overrides or {})}
    if set(paths) != {"app", "core"}:
        raise BaselineError("Build the Nix archives, or pass both archive paths")
    # Validate both checksums before creating any staging directory.
    for name in ("app", "core"):
        if digest(paths[name]) != data[name]["sha256"]:
            raise BaselineError("Artifact checksum mismatch: " + name)
    output.mkdir(parents=True)
    receipt = {"status": "STAGED", "components": {}}
    for name in ("app", "core"):
        folder = output / name
        extract_archive(paths[name], folder, data[name]["sha256"])
        bundle = folder / data[name]["bundle"]
        receipt["components"][name] = verify_bundle(bundle, data[name])
    (output / "stage.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def ensure_link(link, target, apply=False):
    link, target = Path(link), Path(target)
    if link.is_symlink() or link.exists():
        if link.is_symlink() and link.resolve() == target.resolve():
            return "retained"
        raise BaselineError("Existing command has another owner: " + str(link))
    if apply:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
    return "created" if apply else "would-create"


def install_programs(source, destination, apply=False):
    source, destination = Path(source), Path(destination)
    raw = source.read_bytes()
    data = json.loads(raw)
    if data.get("programs", {}).get("codex", {}).get("run") != [
            "/opt/homebrew/bin/codex", "--no-daemon"]:
        raise BaselineError("Unexpected selected Codex declaration")
    if destination.is_symlink() or destination.exists():
        if destination.read_bytes() != raw:
            raise BaselineError("Program configuration drift; review before applying")
        return "retained"
    if apply:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as handle:
            handle.write(raw)
    return "created" if apply else "would-create"


def inspect(data, programs, target_home):
    target_home = Path(target_home)
    app_command = target_home / ".local/bin/herdr-app"
    app_candidates = [Path("/Applications/Herdr.app"),
                      target_home / "Applications/Herdr.app"]
    if app_command.is_symlink():
        image = app_command.resolve()
        if image.name == "Herdr" and image.parent.name == "MacOS":
            resolved = image.parent.parent.parent
            if resolved not in app_candidates:
                raise BaselineError("Herdr App command points outside recognized locations")
            app_candidates = [resolved]
    found = [p for p in app_candidates if p.is_dir()]
    if len(found) != 1:
        raise BaselineError("Expected one installed App; bootstrap or reconcile locations")
    app = verify_bundle(found[0], data["app"])
    core_command = target_home / ".local/bin/hc"
    if not core_command.is_file():
        raise BaselineError("Core command is absent")
    core_image = core_command.resolve()
    core_bundle = core_image.parent.parent.parent
    core = verify_bundle(core_bundle, data["core"])
    if command([core_command, "--version"]) != "hc " + data["core"]["version"]:
        raise BaselineError("Installed Core CLI version drift")
    codex = Path(data["codex"]["command"])
    if not codex.is_file():
        raise BaselineError("Selected Homebrew Codex is absent")
    codex_version = command([codex, "--version"])
    selected = install_programs(programs, target_home / ".config/herdr-app/programs.json")
    return {"status": "PASS", "app": app, "core": core,
            "coreCommand": str(core_command), "codex": codex_version,
            "programs": selected, "programsSha256": digest(programs),
            "coreConfigurationExists":
                (target_home / ".config/herdr-core/config.toml").exists(),
            "ownership": data["ownership"],
            "scope": "Installed versions/signatures and selected declaration; no input, restart or configuration write"}


def bootstrap(data, staged, programs, target_home, apply=False):
    target_home, staged = Path(target_home), Path(staged)
    # Preflight every selected live destination before writing anything.
    app_command = target_home / ".local/bin/herdr-app"
    app_candidates = [Path("/Applications/Herdr.app"),
                      target_home / "Applications/Herdr.app"]
    if app_command.is_symlink():
        image = app_command.resolve()
        candidate = image.parent.parent.parent
        if candidate not in app_candidates:
            raise BaselineError("Existing App command has another owner")
        app_candidates = [candidate]
    existing = [p for p in app_candidates if p.exists()]
    if len(existing) > 1:
        raise BaselineError("Ambiguous existing App installations")
    app = existing[0] if existing else target_home / "Applications/Herdr.app"
    core_command = target_home / ".local/bin/herdr-core"
    hc = target_home / ".local/bin/hc"
    if app.exists():
        verify_bundle(app, data["app"])
    else:
        verify_bundle(staged / "app" / data["app"]["bundle"], data["app"])
    if core_command.is_symlink() and not core_command.exists():
        raise BaselineError("Broken Core command link; reconcile its owner before bootstrap")
    if core_command.exists():
        image = core_command.resolve()
        verify_bundle(image.parent.parent.parent, data["core"])
    else:
        if hc.exists() or hc.is_symlink():
            raise BaselineError("hc exists without the expected vendor Core command")
        verify_bundle(staged / "core" / data["core"]["bundle"], data["core"])
    ensure_link(app_command, app / "Contents/MacOS/Herdr")
    ensure_link(hc, core_command)
    install_programs(programs, target_home / ".config/herdr-app/programs.json")
    actions = []
    if not app.exists():
        actions.append("install signed App in user Applications")
        if apply:
            app.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(staged / "app" / data["app"]["bundle"], app)
            verify_bundle(app, data["app"])
    if not core_command.exists():
        actions.append("install signed Core with the vendor bundle installer")
        if apply:
            binary = staged / "core" / data["core"]["bundle"] / "Contents/MacOS/herdr-core"
            core_command.parent.mkdir(parents=True, exist_ok=True)
            command([binary, "--hc-install-bundle", binary, core_command])
    if apply:
        ensure_link(app_command, app / "Contents/MacOS/Herdr", apply=True)
        ensure_link(hc, core_command, apply=True)
        install_programs(programs, target_home / ".config/herdr-app/programs.json", apply=True)
    return {"status": "APPLIED" if apply else "PLAN", "actions": actions,
            "existingInstallationsReplaced": False,
            "scope": "Missing-only signed bootstrap and identical/missing selected configuration"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "stage", "bootstrap"])
    parser.add_argument("--manifest", type=Path,
                        default=Path.home() / ".config/agentic-environment/herdr-baseline.json")
    parser.add_argument("--programs", type=Path,
                        default=Path.home() / ".config/agentic-environment/herdr-programs.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--app-archive", type=Path)
    parser.add_argument("--core-archive", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if platform.system() != "Darwin" or platform.machine() not in ("arm64", "aarch64"):
        raise BaselineError("This selected baseline is for Apple Silicon macOS")
    data = load_manifest(args.manifest)
    if args.action == "stage":
        if not args.output:
            parser.error("stage needs --output")
        overrides = {k: str(v) for k, v in
                     [("app", args.app_archive), ("core", args.core_archive)] if v}
        result = stage(data, args.output, overrides)
    elif args.action == "bootstrap":
        if not args.output:
            parser.error("bootstrap needs --output containing the verified stage")
        result = bootstrap(data, args.output, args.programs, Path.home(), args.apply)
    else:
        result = inspect(data, args.programs, Path.home())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (BaselineError, OSError, ValueError, tarfile.TarError) as error:
        print(json.dumps({"status": "FAIL", "error": str(error)}), file=sys.stderr)
        raise SystemExit(1)

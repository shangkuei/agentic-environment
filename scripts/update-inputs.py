#!/usr/bin/env python3
"""Move each pinned Nix input to the head of its release branch in flake.nix and tools/versions.json."""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FLAKE = ROOT / "flake.nix"
VERSIONS = ROOT / "tools/versions.json"
REV = re.compile(r"[a-f0-9]{40}")


def branch_head(owner, repository, branch):
    output = subprocess.run(["git", "ls-remote", f"https://github.com/{owner}/{repository}", f"refs/heads/{branch}"],
                            text=True, capture_output=True, check=True, timeout=60).stdout.split()
    if not output or not REV.fullmatch(output[0]):
        raise SystemExit(f"No revision for {owner}/{repository} {branch}")
    return output[0]


def bump(flake_text, versions, lock):
    """Return updated flake text and versions, plus a list of (input, old, new) changes."""
    inputs = dict(versions["nix-inputs"])
    changes = []
    for name, pin in versions["nix-inputs"].items():
        source = lock[name]["original"]
        new = branch_head(source["owner"], source["repo"], pin["release"])
        if new == pin["rev"]:
            continue
        if flake_text.count(pin["rev"]) != 1:
            raise SystemExit(f"flake.nix must contain the {name} revision exactly once")
        flake_text = flake_text.replace(pin["rev"], new)
        inputs[name] = {**pin, "rev": new}
        changes.append((name, pin["rev"], new))
    return flake_text, {**versions, "nix-inputs": inputs}, changes


def main():
    lock = json.loads((ROOT / "flake.lock").read_text())["nodes"]
    flake_text, versions, changes = bump(FLAKE.read_text(), json.loads(VERSIONS.read_text()), lock)
    if not changes:
        print("Nix inputs already match their release branch heads.")
        return
    FLAKE.write_text(flake_text)
    VERSIONS.write_text(json.dumps(versions, indent=2) + "\n")
    for name, old, new in changes:
        print(f"{name}: {old[:12]} -> {new[:12]}")


if __name__ == "__main__":
    main()

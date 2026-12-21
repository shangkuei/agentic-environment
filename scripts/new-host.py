#!/usr/bin/env python3
"""Write hosts/<name>.nix for this machine: user, home, system and checkout paths.

The flake picks up every file in hosts/, so the new profile builds as `just build <name>`
(macOS) or `<name>-<arch>` (Linux Home Manager). Git must track the file before Nix sees it.
"""
import argparse
import getpass
import platform
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"^[a-z][a-z0-9-]*$")
ARCHITECTURES = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x86_64"}


def nix_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("${", "\\${") + '"'


def host_file(username, home, system, checkout, skills):
    """Nix text; checkout paths are written only when they differ from the flake's defaults."""
    lines = [f"  username = {nix_string(username)};", f"  homeDirectory = {nix_string(home)};"]
    if system.endswith("-darwin"):
        lines.append(f"  system = {nix_string(system)};")
    if checkout != f"{home}/dev/shangkuei/agentic-environment":
        lines.append(f"  checkout = {nix_string(checkout)};")
    if skills and skills != f"{home}/dev/shangkuei/developer-skills":
        lines.append(f"  skillsCheckout = {nix_string(skills)};")
    return "# Written by scripts/new-host.py; edit freely.\n{\n" + "\n".join(lines) + "\n}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="profile name: lowercase letters, digits and dashes")
    parser.add_argument("--hosts", type=Path, default=ROOT / "hosts")
    parser.add_argument("--checkout", default=str(ROOT))
    parser.add_argument("--skills-checkout", help="engineering-skills checkout, if not ~/dev/shangkuei/developer-skills")
    args = parser.parse_args()
    if not NAME.match(args.name):
        sys.exit(f"Invalid name {args.name!r}: use lowercase letters, digits and dashes.")
    target = args.hosts / f"{args.name}.nix"
    if target.exists():
        sys.exit(f"{target} exists; edit it instead.")
    machine = ARCHITECTURES.get(platform.machine())
    if not machine:
        sys.exit(f"Unsupported architecture {platform.machine()}.")
    system = f"{machine}-{'darwin' if sys.platform == 'darwin' else 'linux'}"
    target.write_text(host_file(getpass.getuser(), str(Path.home()), system, args.checkout, args.skills_checkout))
    print(f"Wrote {target}. Track it before building: git add {target.relative_to(target.parents[1])}")


if __name__ == "__main__":
    main()

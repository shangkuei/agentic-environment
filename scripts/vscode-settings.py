#!/usr/bin/env python3
"""Merge the declared default formatters into VS Code's profile settings at activation.

Only `[language].editor.defaultFormatter` keys (and two known fixups) are touched; every other
setting stays as VS Code or Settings Sync left it. A profile missing on this Mac is skipped.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import tempfile

USER_DIR = Path.home() / "Library/Application Support/Code/User"
RETIRED_FORMATTER = "VisualStudioExptTeam.vscodeintellicode"


def merge(settings, formatters):
    """Return updated settings; the input is not modified."""
    result = copy.deepcopy(settings)
    for language, formatter in formatters.items():
        key = f"[{language}]"
        result[key] = {**result.get(key, {}), "editor.defaultFormatter": formatter}
    if result.get("editor.defaultFormatter") == RETIRED_FORMATTER:
        del result["editor.defaultFormatter"]
    if result.get("ansible.ansible.path") == "":
        result["ansible.ansible.path"] = "ansible"
    return result


def profile_paths(user_dir):
    """Profile name -> settings.json, from VS Code's own profile list."""
    paths = {"Default": user_dir / "settings.json"}
    try:
        storage = json.loads((user_dir / "globalStorage/storage.json").read_text())
    except FileNotFoundError:
        return paths
    for profile in storage.get("userDataProfiles", []):
        paths[profile["name"]] = user_dir / "profiles" / profile["location"] / "settings.json"
    return paths


def write_json(path, data):
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w") as stream:
        stream.write(json.dumps(data, indent=4) + "\n")
    os.chmod(temporary, path.stat().st_mode & 0o777)
    os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--user-dir", type=Path, default=USER_DIR)
    args = parser.parse_args()
    declared = json.loads(args.config.read_text())["profiles"]
    paths = profile_paths(args.user_dir)
    for name, formatters in declared.items():
        path = paths.get(name)
        if not path or not path.is_file():
            print(f"VS Code: profile {name!r} not on this Mac; skipped.")
            continue
        try:
            current = json.loads(path.read_text())
        except json.JSONDecodeError as error:
            # Comments or trailing commas: leave the file alone rather than drop them.
            print(f"VS Code: warning: {path} is not plain JSON ({error}); skipped.")
            continue
        updated = merge(current, formatters)
        if updated != current:
            write_json(path, updated)
            print(f"VS Code: updated formatters in profile {name!r}.")


if __name__ == "__main__":
    main()

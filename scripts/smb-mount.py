#!/usr/bin/env python3
"""Mount the SMB shares listed in config/local.env (SMB_MOUNTS) with the Vaultwarden login `smb`.

SMB_MOUNTS holds `//host/share=~/dir` entries separated by spaces. Already mounted directories
are skipped. macOS only; activation never runs this, so an offline NAS cannot block a switch.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("local_settings", ROOT / "scripts/local-settings.py")
local_settings = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(local_settings)


def parse_mounts(text, home):
    """[(share, directory)] from `//host/share=~/dir` entries."""
    mounts = []
    for entry in text.split():
        share, separator, directory = entry.partition("=")
        if not (separator and share.startswith("//") and "/" in share[2:] and directory):
            raise ValueError(f"expected //host/share=~/dir, got {entry!r}")
        if "@" in share:
            raise ValueError(f"{share}: leave the user out; it comes from the Vaultwarden item smb")
        mounts.append((share, home / directory[2:] if directory.startswith("~/") else Path(directory)))
    return mounts


def url(share, username, password):
    """The mount_smbfs URL, with credentials percent-encoded so `@`, `:` and `/` survive."""
    return f"//{quote(username, safe='')}:{quote(password, safe='')}@{share[2:]}"


def credentials(rbw):
    result = subprocess.run([rbw, "get", "--raw", "smb"], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit("No Vaultwarden login `smb`, or rbw is locked. Run: rbw unlock")
    data = json.loads(result.stdout).get("data") or {}
    if not (data.get("username") and data.get("password")):
        sys.exit("The Vaultwarden item `smb` needs a username and a password.")
    return data["username"], data["password"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env", type=Path, default=ROOT / "config/local.env")
    parser.add_argument("--rbw", default=shutil.which("rbw") or "rbw")
    args = parser.parse_args()
    values = local_settings.parse_env(args.env.read_text()) if args.env.is_file() else {}
    try:
        mounts = parse_mounts(values.get("SMB_MOUNTS", ""), Path.home())
    except ValueError as error:
        sys.exit(f"{args.env}: SMB_MOUNTS: {error}")
    if not mounts:
        sys.exit(f"No SMB_MOUNTS in {args.env}.")
    mounted = subprocess.run(["/sbin/mount"], capture_output=True, text=True, check=True).stdout
    pending = [(share, directory) for share, directory in mounts if f" on {directory} (" not in mounted]
    for share, directory in mounts:
        if (share, directory) not in pending:
            print(f"Already mounted: {directory}")
    if not pending:
        return
    username, password = credentials(args.rbw)
    failed = False
    for share, directory in pending:
        directory.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(["/sbin/mount_smbfs", url(share, username, password), str(directory)],
                                capture_output=True, text=True)
        if result.returncode == 0:
            print(f"Mounted {share} at {directory}")
        else:
            failed = True
            # mount_smbfs errors do not repeat the URL, so the password is not printed.
            print(f"Failed {share}: {result.stderr.strip()}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

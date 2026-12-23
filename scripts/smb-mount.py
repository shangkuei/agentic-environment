#!/usr/bin/env python3
"""Mount the SMB shares listed in config/local.env (SMB_MOUNTS) with the Vaultwarden login `smb/<profile>`.

SMB_MOUNTS holds `//host/share=~/dir` entries separated by spaces. SMB_LOGINS optionally names
another Vaultwarden login for a host, as `host=item name` entries separated by `;`. Already mounted directories
and unreachable servers are skipped. macOS only. Activation runs it with --activation, where
every problem is a warning, so a locked vault or an offline NAS never stops a switch.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
# Ignored files live in the host's main checkout, also when this runs from a worktree.
CHECKOUT = Path(os.environ.get("AGENTIC_ENVIRONMENT_CHECKOUT") or ROOT)
_spec = importlib.util.spec_from_file_location("local_settings", Path(__file__).with_name("local-settings.py"))
local_settings = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(local_settings)


MOUNT = "/sbin/mount"  # macOS; lists what is mounted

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


def server(share):
    return share[2:].split("/", 1)[0].lower()


def parse_logins(text, mounts):
    """{host: Vaultwarden item name} from `host=item name; ...`; every host must have a share."""
    logins = {}
    for entry in filter(None, (part.strip() for part in text.split(";"))):
        host, separator, item = (part.strip() for part in entry.partition("="))
        if not (separator and host and item):
            raise ValueError(f"SMB_LOGINS: expected host=item name, got {entry!r}")
        host = host.lower()
        if host not in {server(share) for share, _ in mounts}:
            raise ValueError(f"SMB_LOGINS: no share in SMB_MOUNTS is on {host}")
        if host in logins:
            raise ValueError(f"SMB_LOGINS: {host} is listed twice")
        logins[host] = item
    return logins


def url(share, username, password):
    """The mount_smbfs URL, with credentials percent-encoded so `@`, `:` and `/` survive."""
    return f"//{quote(username, safe='')}:{quote(password, safe='')}@{share[2:]}"


def redact(text, password):
    """mount_smbfs repeats the whole URL, password included, in some errors ("File exists")."""
    for secret in {quote(password, safe=""), password}:
        text = text.replace(secret, "***")
    return text


def reachable(share, timeout=3):
    """Whether the SMB port answers, so an offline NAS costs seconds, not mount_smbfs's long timeout."""
    try:
        socket.create_connection((server(share), 445), timeout=timeout).close()
        return True
    except OSError:
        return False


def credentials(rbw, profile, item=None):
    """(username, password) from the login `item`, by default `smb/<profile>`."""
    vault = local_settings.vault_items
    fields = vault.read_named(rbw, item) if item else vault.read(rbw, "smb", profile)
    name = item or f"smb/{profile}"
    if fields is None:
        raise LookupError(f"no single Vaultwarden login is named `{name}`")
    if not (fields.get("username") and fields.get("password")):
        raise LookupError(f"the Vaultwarden login `{name}` needs a username and a password")
    return fields["username"], fields["password"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env", type=Path, default=CHECKOUT / "config/local.env")
    parser.add_argument("--rbw", default=shutil.which("rbw") or "rbw")
    parser.add_argument("--profile", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"))
    parser.add_argument("--activation", action="store_true", help="warn instead of failing; stay quiet without SMB_MOUNTS")
    args = parser.parse_args()
    try:
        mount_all(args)
    except SystemExit as error:
        if not args.activation or error.code in (None, 0):
            raise
        if isinstance(error.code, str):
            print(f"SMB: warning: {error.code}")


def mount_all(args):
    try:
        values = local_settings.parse_env(args.env.read_text()) if args.env.is_file() else {}
        mounts = parse_mounts(values.get("SMB_MOUNTS", ""), Path.home())
        logins = parse_logins(values.get("SMB_LOGINS", ""), mounts)
    except ValueError as error:
        sys.exit(f"{args.env}: {error}")
    if not mounts:
        if args.activation:
            return
        sys.exit(f"No SMB_MOUNTS in {args.env}.")
    try:
        mounted = subprocess.run([MOUNT], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"cannot list mounts with {MOUNT}: {error}")
    pending = []
    for share, directory in mounts:
        if f" on {directory} (" in mounted:
            print(f"SMB: already mounted: {directory}")
        elif not reachable(share):
            print(f"SMB: skipped {share}: server unreachable")
        else:
            pending.append((share, directory))
    if not pending:
        return
    if not local_settings.vault_items.unlocked(args.rbw):
        sys.exit("rbw is locked or missing. Run: rbw unlock")
    failed = False
    for share, directory in pending:
        try:
            username, password = credentials(args.rbw, args.profile, logins.get(server(share)))
        except LookupError as error:
            # Shares on other servers may use another login, so keep going.
            failed = True
            print(f"SMB: failed {share}: {error}", file=sys.stderr)
            continue
        directory.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(["/sbin/mount_smbfs", url(share, username, password), str(directory)],
                                capture_output=True, text=True)
        if result.returncode == 0:
            print(f"SMB: mounted {share} at {directory}")
        else:
            failed = True
            print(f"SMB: failed {share}: {redact(result.stderr.strip(), password)}", file=sys.stderr)
    if failed:
        sys.exit("some shares did not mount")


if __name__ == "__main__":
    main()

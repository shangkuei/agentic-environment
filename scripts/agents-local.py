#!/usr/bin/env python3
"""Back up or restore config/agents/local/ for one host as Vaultwarden attachments.

Each host has its own secure note, `agentic-environment/agents-local/<host>`, with one attachment
per file, because these files hold per-machine hooks and can exceed a note's size limit. Uses the
Bitwarden CLI (`bw`), which must be unlocked (`export BW_SESSION="$(bw unlock --raw)"`).

restore never replaces a differing local file unless --force, which keeps it as <file>.before-restore.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Ignored files live in the host's main checkout, also when this runs from a worktree.
CHECKOUT = Path(os.environ.get("AGENTIC_ENVIRONMENT_CHECKOUT") or ROOT)
PREFIX = "agentic-environment/agents-local/"


class Vault:
    def __init__(self, bw):
        self.bw = bw

    def run(self, *args):
        result = subprocess.run([self.bw, *args], capture_output=True, text=True)
        if result.returncode != 0:
            # bw errors name the item or command, never a secret value.
            sys.exit(f"bw {args[0]} failed: {result.stderr.strip() or result.stdout.strip()}")
        return result.stdout

    def ready(self):
        status = json.loads(self.run("status")).get("status")
        if status != "unlocked":
            sys.exit(f'Vaultwarden is {status}. Run: export BW_SESSION="$(bw unlock --raw)"')
        self.run("sync")

    def item(self, name):
        matches = [item for item in json.loads(self.run("list", "items", "--search", name)) if item["name"] == name]
        if len(matches) > 1:
            sys.exit(f"{len(matches)} items are named {name}; keep one.")
        return matches[0] if matches else None

    def attachment_ids(self, item_id, file_name=None):
        """IDs of the item's attachments on the server, optionally only those named file_name."""
        item = json.loads(self.run("get", "item", item_id))
        return {a["id"] for a in item.get("attachments") or [] if file_name in (None, a["fileName"])}

    def create(self, name):
        note = {"type": 2, "name": name, "notes": "Written by agentic-environment scripts/agents-local.py.",
                "secureNote": {"type": 0}, "fields": []}
        encoded = subprocess.run([self.bw, "encode"], input=json.dumps(note), capture_output=True, text=True, check=True)
        return json.loads(self.run("create", "item", encoded.stdout.strip()))


def backup(vault, host, local):
    files = sorted(path for path in local.iterdir() if path.is_file() and not path.name.startswith("."))
    if not files:
        sys.exit(f"Nothing to back up in {local}.")
    name = PREFIX + host
    item = vault.item(name) or vault.create(name)
    old = {attachment["fileName"]: attachment["id"] for attachment in item.get("attachments") or []}
    for path in files:
        # Upload first, then drop the old copy, so a failure never leaves the file missing.
        before = vault.attachment_ids(item["id"])
        vault.run("create", "attachment", "--file", str(path), "--itemid", item["id"])
        # bw can exit 0 without storing anything, so confirm the server now has a new copy.
        if not vault.attachment_ids(item["id"], path.name) - before:
            sys.exit(f"Vaultwarden did not store {path.name}; nothing was replaced. "
                     "Check that attachments are enabled on the server and try again.")
        if path.name in old:
            vault.run("delete", "attachment", old.pop(path.name), "--itemid", item["id"])
        print(f"Backed up {path.name}")
    for stale in sorted(old):
        print(f"Kept {stale} in the vault; it is no longer in {local}.")


def restore(vault, host, local, force):
    item = vault.item(PREFIX + host)
    if not item or not item.get("attachments"):
        sys.exit(f"No backup for host {host} ({PREFIX + host}).")
    local.mkdir(parents=True, exist_ok=True)
    blocked = []
    with tempfile.TemporaryDirectory() as folder:
        for attachment in item["attachments"]:
            file_name = Path(attachment["fileName"]).name  # never write outside local/
            downloaded = Path(folder) / file_name
            vault.run("get", "attachment", attachment["id"], "--itemid", item["id"], "--output", str(downloaded))
            target = local / file_name
            if target.exists() and target.read_bytes() == downloaded.read_bytes():
                print(f"Unchanged {file_name}")
                continue
            if target.exists() and not force:
                blocked.append(file_name)
                continue
            if target.exists():
                shutil.copy2(target, target.with_name(file_name + ".before-restore"))
            shutil.copyfile(downloaded, target)
            target.chmod(0o600)
            print(f"Restored {file_name}")
    if blocked:
        sys.exit(f"Differs locally, not replaced: {', '.join(blocked)}. Rerun with --force to replace them "
                 "(the local copies are kept as *.before-restore).")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("backup", "restore"))
    parser.add_argument("host", choices=sorted(path.stem for path in (ROOT / "hosts").glob("*.nix")))
    parser.add_argument("--local", type=Path, default=CHECKOUT / "config/agents/local")
    parser.add_argument("--bw", default=shutil.which("bw") or "bw")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    vault = Vault(args.bw)
    vault.ready()
    if args.command == "backup":
        backup(vault, args.host, args.local)
    else:
        restore(vault, args.host, args.local, args.force)


if __name__ == "__main__":
    main()

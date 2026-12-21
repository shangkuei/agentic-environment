#!/usr/bin/env python3
"""Render ~/.config/git/identity at activation from Vaultwarden, or from config/git/local.env.

The identity holds personal data (name, email, signing key path), so it never enters this public
repository or the Nix store. Git's shared config includes the rendered file. When rbw is unlocked,
the vault item wins and refreshes local.env, which then serves as the copy used while it is locked.
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

KEYS = {"GIT_USER_NAME", "GIT_USER_EMAIL", "GIT_SIGNING_KEY", "GIT_ALLOWED_SIGNERS"}
REQUIRED = ("GIT_USER_NAME", "GIT_USER_EMAIL")
DEFAULT_ALLOWED_SIGNERS = "~/.ssh/allowed_signers"
# Vault item fields: the login username is the email; custom fields hold the rest.
VAULT_FIELDS = {"name": "GIT_USER_NAME", "signing_key": "GIT_SIGNING_KEY", "allowed_signers": "GIT_ALLOWED_SIGNERS"}


def parse_env(text):
    """Read KEY=value lines (shell quoting allowed); reject unknown keys so typos are not ignored."""
    values = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, raw = line.partition("=")
        key = key.removeprefix("export ").strip()
        if not separator or key not in KEYS:
            raise ValueError(f"line {number}: expected one of {', '.join(sorted(KEYS))}")
        words = shlex.split(raw, comments=True)
        if len(words) > 1:
            raise ValueError(f"line {number}: quote values that contain spaces")
        values[key] = words[0] if words else ""
    missing = [key for key in REQUIRED if not values.get(key)]
    if missing:
        raise ValueError(f"missing {', '.join(missing)}")
    return values


def from_vault(entry):
    """Map an `rbw get --raw` entry to local.env keys."""
    values = {"GIT_USER_EMAIL": (entry.get("data") or {}).get("username") or ""}
    for field in entry.get("fields") or []:
        key = VAULT_FIELDS.get(field.get("name"))
        if key and field.get("value"):
            values[key] = field["value"]
    missing = [key for key in REQUIRED if not values.get(key)]
    if missing:
        raise ValueError(f"vault item lacks {', '.join(missing)}")
    return values


def to_env(values):
    """Serialize values in the quoting the bootstrap wizard writes."""
    quote = lambda value: "'" + value.replace("'", "'\\''") + "'"
    lines = ["# Written from Vaultwarden at activation; edits are replaced while the vault is unlocked."]
    return "\n".join(lines + [f"{key}={quote(values[key])}" for key in sorted(values)]) + "\n"


def read_vault(rbw, item):
    """The vault values, or None with a reason when rbw is locked or the item is unusable."""
    if subprocess.run([rbw, "unlocked"], capture_output=True).returncode != 0:
        return None, "rbw is locked"
    result = subprocess.run([rbw, "get", "--raw", item], text=True, capture_output=True)
    if result.returncode != 0:
        return None, f"no vault item {item!r}"
    try:
        return from_vault(json.loads(result.stdout)), None
    except (ValueError, AttributeError) as error:
        return None, f"vault item {item!r}: {error}"


def write_private(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def settings(values):
    """Git settings, in write order, for the parsed values."""
    entries = [("user.name", values["GIT_USER_NAME"]), ("user.email", values["GIT_USER_EMAIL"])]
    if values.get("GIT_SIGNING_KEY"):
        entries += [
            ("user.signingKey", os.path.expanduser(values["GIT_SIGNING_KEY"])),
            ("gpg.format", "ssh"),
            ("gpg.ssh.allowedSignersFile",
             os.path.expanduser(values.get("GIT_ALLOWED_SIGNERS") or DEFAULT_ALLOWED_SIGNERS)),
            ("commit.gpgSign", "true"),
        ]
    return entries


def render(entries, target, git):
    """Write the file with git's own quoting, then replace the target atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".identity.")
    os.close(fd)
    try:
        for key, value in entries:
            subprocess.run([git, "config", "--file", temporary, key, value], check=True)
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", type=Path, required=True)
    parser.add_argument("--target", type=Path, default=Path.home() / ".config/git/identity")
    parser.add_argument("--git", default="git")
    parser.add_argument("--rbw", help="rbw executable; omit to use local.env only")
    parser.add_argument("--vault-item", default="git-identity")
    args = parser.parse_args()
    if args.rbw:
        values, reason = read_vault(args.rbw, args.vault_item)
        if values:
            write_private(args.env, to_env(values))
            render(settings(values), args.target, args.git)
            print(f"Git identity: wrote {args.target} from Vaultwarden item {args.vault_item!r}.")
            return
        print(f"Git identity: {reason}; using {args.env}.")
    if not args.env.is_file():
        print(f"Git identity: {args.env} not found; copy local.env.example there. Keeping the current identity.")
        return
    try:
        values = parse_env(args.env.read_text())
    except ValueError as error:
        # A typo here must not stop the rest of activation; keep the identity already written.
        print(f"Git identity: warning: {args.env}: {error}. Keeping the current identity.")
        return
    render(settings(values), args.target, args.git)
    print(f"Git identity: wrote {args.target} from {args.env}.")


if __name__ == "__main__":
    main()

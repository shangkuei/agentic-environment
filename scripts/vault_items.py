"""Vaultwarden items through rbw, one per hosts/<profile>.nix: `<item>/<profile>`.

Profiles never share these items: `git-identity/shangkuei-air` and `git-identity/shangkuei-studio`
are separate, even when their values are the same. The exception is an existing login that
SMB_LOGINS names, read by its exact name with `read_named`. Fields are the login username and
password plus custom fields, by name.
"""
import json
import subprocess


def unlocked(rbw):
    return bool(rbw) and subprocess.run([rbw, "unlocked"], capture_output=True).returncode == 0


def fields(entry):
    """Login username/password and custom fields of an `rbw get --raw` entry, without empty values."""
    data = entry.get("data") or {}
    values = {name: data.get(name) for name in ("username", "password")}
    values.update({field.get("name"): field.get("value") for field in entry.get("fields") or []})
    return {name: value for name, value in values.items() if name and value}


def _get(rbw, name):
    result = subprocess.run([rbw, "get", "--raw", name], capture_output=True, text=True)
    return fields(json.loads(result.stdout)) if result.returncode == 0 else None


def read_named(rbw, name):
    """Fields of the item called exactly `name`; None when it is missing or ambiguous.

    rbw also accepts a partial name, which could hand one server's password to another."""
    result = subprocess.run([rbw, "get", "--raw", name], capture_output=True, text=True)
    if result.returncode != 0:
        return None
    entry = json.loads(result.stdout)
    return fields(entry) if entry.get("name") == name else None


def read(rbw, item, profile):
    """Fields of `item/<profile>`; None when locked, without a profile, or when the item is missing."""
    if not profile or not unlocked(rbw):
        return None
    return _get(rbw, f"{item}/{profile}")

"""Vaultwarden items through rbw: a shared item plus an optional per-profile override.

`<item>` holds values every profile uses; `<item>/<profile>` (for example `ssh/shangkuei-air`)
overrides them field by field for one hosts/<profile>.nix. Fields are the login username and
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


def read(rbw, item, profile=None):
    """Merged fields of `item` and `item/<profile>`; None when locked or neither exists."""
    if not unlocked(rbw):
        return None
    shared = _get(rbw, item)
    override = _get(rbw, f"{item}/{profile}") if profile else None
    if shared is None and override is None:
        return None
    return {**(shared or {}), **(override or {})}

#!/usr/bin/env python3
"""Review and apply the machine-wide agent files listed in config/agents/targets.json.

Each target's source is its parts joined in order. Targets are copied, not linked, because
Orca, Zed and the agents themselves rewrite them. A `{{vault:item/field}}` placeholder is filled
from Vaultwarden through rbw; while rbw is locked such a target counts as missing its source and
is left alone. Diffs and imports turn the secret values back into placeholders.

  review  Show each difference. For a target changed since the last write, ask to write the
          source, skip, or import the live file into the source. Saves the decision.
  apply   Non-interactive, for Home Manager activation. Writes a target that is missing or
          unchanged since the last write, or that has a saved decision whose hashes still match.
          Anything else is left alone and reported as pending.
  check   Report each target's state and the hook commands by installer. Exit 1 unless all
          targets match their sources.
"""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config" / "agents"
LOCAL_PREFIX = "local/"  # parts kept out of Git; activation reads them from the checkout
NEW_FILE_MODE = 0o600

IN_SYNC = "in sync"
NO_SOURCE = "source missing"
WILL_WRITE = "will write"
DECIDED_WRITE = "decided: write"
DECIDED_SKIP = "decided: skip"
PENDING = "pending review"
PLACEHOLDER = re.compile(rb"\{\{vault:([A-Za-z0-9_-]+)/([A-Za-z0-9_-]+)\}\}")


class Vault:
    """Read item fields through rbw, once per item; None when locked, missing or unknown."""

    def __init__(self, rbw):
        self.rbw, self.items = rbw, {}

    def field(self, item, name):
        if item not in self.items:
            self.items[item] = self._load(item)
        entry = self.items[item]
        if entry is None:
            return None
        if name in ("username", "password"):
            return (entry.get("data") or {}).get(name)
        return next((f.get("value") for f in entry.get("fields") or [] if f.get("name") == name), None)

    def _load(self, item):
        if not self.rbw or subprocess.run([self.rbw, "unlocked"], capture_output=True).returncode:
            return None
        result = subprocess.run([self.rbw, "get", "--raw", item], capture_output=True, text=True)
        return json.loads(result.stdout) if result.returncode == 0 else None

HOOK_INSTALLERS = (("orca", "Orca"),)


class Target:
    def __init__(self, name, path, parts, vault=None):
        self.name, self.path, self.parts, self.vault = name, path, parts, vault
        self.secrets = {}  # placeholder -> JSON-escaped value, filled by source()

    def template(self):
        chunks = [read(part) for part in self.parts]
        return None if None in chunks else b"".join(chunks)

    def source(self):
        """The joined parts with placeholders filled, or None when a part or secret is missing."""
        template = self.template()
        if template is None:
            return None
        for match in PLACEHOLDER.finditer(template):
            value = self.vault.field(match[1].decode(), match[2].decode()) if self.vault else None
            if not value:
                return None
            self.secrets[match[0]] = json.dumps(value)[1:-1].encode()
        for placeholder, value in self.secrets.items():
            template = template.replace(placeholder, value)
        return template

    def mask(self, data):
        """Put placeholders back where the secret values appear."""
        for placeholder, value in self.secrets.items():
            data = data.replace(value, placeholder)
        return data


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def home():
    return Path(os.environ["HOME"])


def state_path():
    base = os.environ.get("XDG_STATE_HOME") or str(home() / ".local" / "state")
    return Path(base) / "agentic-environment" / "agents.json"


def load_targets(config, local, vault=None):
    """Read targets.json; parts under local/ come from the local folder, the rest from config."""
    def part_path(part):
        return local / part[len(LOCAL_PREFIX):] if part.startswith(LOCAL_PREFIX) else config / part

    targets = []
    for entry in json.loads((config / "targets.json").read_text()):
        name = entry["target"]
        if not name.startswith("~/"):
            raise SystemExit(f"targets.json: target must start with ~/: {name}")
        targets.append(Target(name, home() / name[2:], [part_path(part) for part in entry["parts"]], vault))
    return targets


def load_state():
    data = read(state_path())
    return json.loads(data) if data else {}


def save_state(state):
    write_atomic(state_path(), (json.dumps(state, indent=2, sort_keys=True) + "\n").encode())


def write_atomic(path, data):
    """Replace path with data, keeping an existing file's mode."""
    mode = path.stat().st_mode & 0o777 if path.exists() else NEW_FILE_MODE
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def status(target, record):
    source, live = target.source(), read(target.path)
    if source is None:
        return NO_SOURCE
    if live == source:
        return IN_SYNC
    if live is None or digest(live) == record.get("written"):
        return WILL_WRITE
    decision = record.get("decision")
    if decision and decision["source"] == digest(source) and decision["live"] == digest(live):
        return DECIDED_WRITE if decision["action"] == "write" else DECIDED_SKIP
    return PENDING


def write_source(target, state):
    source = target.source()
    write_atomic(target.path, source)
    state[target.name] = {"written": digest(source)}


def apply(targets, state):
    """Carry out reviewed decisions; never overwrite an unreviewed change."""
    pending = []
    for target in targets:
        current = status(target, state.get(target.name, {}))
        if current == IN_SYNC:
            state[target.name] = {"written": digest(target.source())}
        elif current in (WILL_WRITE, DECIDED_WRITE):
            write_source(target, state)
            print(f"wrote {target.name}")
        elif current == DECIDED_SKIP:
            print(f"skipped {target.name}")
        else:
            pending.append(target.name)
            print(f"{current}: {target.name}")
    save_state(state)
    if pending:
        print("Left unchanged. Run `just agents-review`, then switch again.")
    return 0


def show_diff(target):
    """Show what a write would change: - lines leave the live file, + lines come from the source."""
    live = target.mask(read(target.path) or b"").decode(errors="replace").splitlines(keepends=True)
    source = target.mask(target.source()).decode(errors="replace").splitlines(keepends=True)
    text = "".join(difflib.unified_diff(
        live, source, f"{target.name} (now on this Mac)", f"{target.name} (repo version)"))
    if sys.stdout.isatty() and shutil.which("delta"):
        sys.stdout.flush()
        subprocess.run(["delta"], input=text.encode(), check=False)  # the owner's git diff viewer
    else:
        print(text)


def ask(target):
    choices = "[w]rite source, [s]kip, [l]eave pending"
    if len(target.parts) == 1 and target.path.exists():
        choices += ", [i]mport live file into source"
    try:
        return input(f"{target.name}: {choices}? ").strip().lower()[:1]
    except EOFError:
        return "l"


def review(targets, state):
    for target in targets:
        record = state.get(target.name, {})
        current = status(target, record)
        if current in (IN_SYNC, NO_SOURCE):
            print(f"{current}: {target.name}")
            continue
        show_diff(target)
        if current == WILL_WRITE:
            print(f"{target.name}: unchanged since the last write; switch will write the source.")
            continue
        answer = ask(target)
        live = read(target.path)
        if answer in ("w", "s"):
            action = "write" if answer == "w" else "skip"
            record["decision"] = {"action": action, "source": digest(target.source()), "live": digest(live)}
            state[target.name] = record
        elif answer == "i" and len(target.parts) == 1 and live is not None:
            masked = target.mask(live)
            if any(placeholder not in masked for placeholder in target.secrets):
                # A secret changed in the app; importing would copy the new value into the repo.
                print(f"{target.name}: a secret differs from Vaultwarden; update the vault, not the repo.")
                continue
            write_atomic(target.parts[0], masked)
            state[target.name] = {"written": digest(live)}
            print(f"imported {target.name} into {target.parts[0]}")
    save_state(state)
    return 0


def hook_commands(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "command" and isinstance(item, str):
                yield item
            else:
                yield from hook_commands(item)
    elif isinstance(value, list):
        for item in value:
            yield from hook_commands(item)


def installer(command):
    lowered = command.lower()
    return next((label for needle, label in HOOK_INSTALLERS if needle in lowered), "other")


def check(targets, state):
    clean = True
    for target in targets:
        current = status(target, state.get(target.name, {}))
        clean = clean and current == IN_SYNC
        print(f"{current}: {target.name}")
        live = read(target.path)
        if target.name.endswith(".json") and live:
            try:
                data = json.loads(live)
            except json.JSONDecodeError:
                continue  # JSONC with comments (Zed); it has no hooks to count
            counts = {}
            for command in hook_commands(data):
                counts[installer(command)] = counts.get(installer(command), 0) + 1
            if counts:
                print("  commands: " + ", ".join(f"{label} {n}" for label, n in sorted(counts.items())))
    return 0 if clean else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("review", "apply", "check"))
    parser.add_argument("--config", type=Path, default=CONFIG_DIR, help="agents config folder")
    parser.add_argument("--local", type=Path, help="folder for local/ parts (default: <config>/local)")
    parser.add_argument("--rbw", default=shutil.which("rbw"), help="rbw executable for {{vault:...}} parts")
    args = parser.parse_args(argv)
    vault = Vault(args.rbw)
    targets, state = load_targets(args.config, args.local or args.config / "local", vault), load_state()
    return {"review": review, "apply": apply, "check": check}[args.command](targets, state)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Review and apply the machine-wide agent files listed in config/agents/targets.json.

Each target's source is its parts joined in order. Targets are copied, not linked, because
Orca, rex, Zed and the agents themselves rewrite them. A `{{vault:item/field}}` placeholder is filled
from Vaultwarden through rbw; while rbw is locked such a target counts as missing its source and
is left alone. Diffs and imports turn the secret values back into placeholders.

  review  Show each difference, and for JSON the hook events that differ by installer. For a
          target changed since the last write, ask to write the source, skip, or import the live
          file into the source. Saves the decision.
  apply   Non-interactive, for Home Manager activation. Writes a target that is missing or
          unchanged since the last write, or that has a saved decision whose hashes still match.
          Anything else is left alone and reported as pending.
  check   Report each target's state and the hook commands by installer. Exit 1 unless all
          targets match their sources.
"""
import argparse
from collections import Counter
import difflib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vault_items  # noqa: E402  (one <item>/<profile> per profile)

# local-settings.py owns config/local.env parsing; its name has a hyphen, so load it by path.
_spec = importlib.util.spec_from_file_location("local_settings", Path(__file__).with_name("local-settings.py"))
local_settings = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(local_settings)

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config" / "agents"
LOCAL_PREFIX = "local/"  # parts kept out of Git; activation reads them from the checkout
# Expands to preferences/<name>.md for each name in AGENT_PREFERENCES of config/local.env.
SELECTED_PART = "preferences/selected"
NEW_FILE_MODE = 0o600

IN_SYNC = "in sync"
NO_SOURCE = "source missing"
WILL_WRITE = "will write"
DECIDED_WRITE = "decided: write"
DECIDED_SKIP = "decided: skip"
PENDING = "pending review"
PLACEHOLDER = re.compile(rb"\{\{vault:([A-Za-z0-9_-]+)/([A-Za-z0-9_-]+)\}\}")


class Vault:
    """Fields of <item>/<profile> through rbw, once per item; None when locked or missing."""

    def __init__(self, rbw, profile=None):
        self.rbw, self.profile, self.items = rbw, profile, {}

    def field(self, item, name):
        if item not in self.items:
            self.items[item] = vault_items.read(self.rbw, item, self.profile)
        return (self.items[item] or {}).get(name)


HOOK_INSTALLERS = (("orca", "Orca"), ("rex ", "rex"))
# Claude Code reads ~/.claude/skills; Codex and agy read ~/.agents/skills (see modules/agents.nix).
SKILL_DIRS = ("~/.claude/skills", "~/.agents/skills")
# Skills Home Manager links from the list in modules/agents.nix point into its generated files.
MANAGED_SKILLS = "agentic-environment"
MANAGED_SKILL_LINK = "-home-manager-files/"
MANAGED_SKILLS_NOTE = "linked from modules/agents.nix"
# Claude's app syncs its own skills into this folder.
SYNCED_SKILLS = ("synced", "Claude app")
# Matched in order against the start of an app-installed SKILL.md; anything else is "other".
SKILL_INSTALLERS = (("rex skill setup", "rex"), ("orca", "Orca"))
SKILL_HEAD_BYTES = 2048
WRAP_WIDTH = 100  # columns for the selected-items overview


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
    if path is None:  # a part that can't be resolved now
        return None
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def home():
    return Path(os.environ["HOME"])


def state_path():
    base = os.environ.get("XDG_STATE_HOME") or str(home() / ".local" / "state")
    return Path(base) / "agentic-environment" / "agents.json"


def load_targets(config, local, vault=None, selected=()):
    """Read targets.json; parts under local/ come from the local folder, the rest from config,
    and the selected-preferences part becomes one file per selected preference. With selected
    None (local.env unreadable), targets using that part have no source and are left alone."""
    def part_paths(part):
        if part == SELECTED_PART:
            if selected is None:
                return [None]
            return [config / "preferences" / f"{name}.md" for name in selected]
        return [local / part[len(LOCAL_PREFIX):] if part.startswith(LOCAL_PREFIX) else config / part]

    targets = []
    for entry in json.loads((config / "targets.json").read_text()):
        name = entry["target"]
        if not name.startswith("~/"):
            raise SystemExit(f"targets.json: target must start with ~/: {name}")
        parts = [path for part in entry["parts"] for path in part_paths(part)]
        targets.append(Target(name, home() / name[2:], parts, vault))
    return targets


def selected_preferences(env, config):
    """Names in AGENT_PREFERENCES that have a preferences/<name>.md, in order and once each.
    None when local.env can't be parsed, so the files built from it keep their current content."""
    if env is None or not env.is_file():
        return []
    try:
        names = list(dict.fromkeys(local_settings.parse_env(env.read_text()).get("AGENT_PREFERENCES", "").split()))
    except ValueError as error:
        print(f"warning: {env}: {error}; files with optional preferences are left as they are.")
        return None
    available = sorted(path.stem for path in (config / "preferences").glob("*.md"))
    unknown = [name for name in names if name not in available]
    if unknown:
        print(f"warning: unknown AGENT_PREFERENCES {', '.join(unknown)}; choose from {', '.join(available)}.")
    return [name for name in names if name in available]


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


def unordered_hooks(value, in_hooks=False):
    """A copy of a JSON value with every list under a "hooks" key sorted. Agents run an event's
    hooks together, and installers such as Orca re-append theirs, so the order is not a change."""
    in_hooks = in_hooks or (isinstance(value, dict) and "hooks" in value)
    if isinstance(value, dict):
        return {key: unordered_hooks(item, in_hooks) for key, item in value.items()}
    if isinstance(value, list):
        items = [unordered_hooks(item, in_hooks) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True)) if in_hooks else items
    return value


def same_json(live, source):
    """True when both are JSON documents that differ only in hook order."""
    live, source = parse_json(live), parse_json(source)
    return live is not None and source is not None and unordered_hooks(live) == unordered_hooks(source)


def status(target, record):
    source, live = target.source(), read(target.path)
    if source is None:
        return NO_SOURCE
    if live == source or same_json(live, source):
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
        for line in hook_summary(read(target.path), target.source()):
            print(f"  {line}")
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


def hook_entries(value, event=None, top=None):
    """(event, command) for each command in a JSON document. The event is the nearest key above
    the command that holds a list, other than "hooks": Claude and Codex nest events under "hooks",
    agy under a hook set's name. A command with no such key (agy's "title") is named by its
    top-level key."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "command" and isinstance(item, str):
                yield event or top, item
            else:
                inner = key if isinstance(item, list) and key != "hooks" else event
                yield from hook_entries(item, inner, top or key)
    elif isinstance(value, list):
        for item in value:
            yield from hook_entries(item, event, top)


def installer(command):
    lowered = command.lower()
    return next((label for needle, label in HOOK_INSTALLERS if needle in lowered), "other")


def parse_json(data):
    try:
        return json.loads(data) if data else None
    except json.JSONDecodeError:
        return None  # JSONC with comments (Zed); it has no hooks


def hook_summary(live, source):
    """Per installer, the events whose hooks are only on this Mac or only in the repo.

    A write drops the first and adds the second; an import does the reverse."""
    live, source = parse_json(live), parse_json(source)
    if live is None or source is None:
        return []
    on_mac = Counter((installer(c), e, c) for e, c in hook_entries(live))
    in_repo = Counter((installer(c), e, c) for e, c in hook_entries(source))
    if on_mac == in_repo:
        return ["hooks: the same on both sides"] if on_mac else []
    lines = []
    for label in sorted({label for label, _, _ in on_mac + in_repo}):
        sides = [(f"only {where}", sorted({e for l, e, _ in extra if l == label}))
                 for where, extra in (("on this Mac", on_mac - in_repo), ("in the repo", in_repo - on_mac))]
        described = [f"{side}: {', '.join(events)}" for side, events in sides if events]
        if described:
            lines.append(f"{label}: " + "; ".join(described))
    return lines


def skill_installer(path):
    if path.is_symlink() and MANAGED_SKILL_LINK in os.readlink(path):
        return MANAGED_SKILLS
    if path.name == SYNCED_SKILLS[0]:
        return SYNCED_SKILLS[1]
    try:
        head = (read(path / "SKILL.md") or b"")[:SKILL_HEAD_BYTES].decode(errors="replace").lower()
    except (NotADirectoryError, PermissionError):
        head = ""
    return next((label for needle, label in SKILL_INSTALLERS if needle in head), "other")


def skill_names(entry):
    """The Claude app keeps account skills one level down: synced/<account>/<skill>."""
    if entry.name != SYNCED_SKILLS[0] or not entry.is_dir():
        return [entry.name]
    return sorted({skill.name for account in entry.iterdir() if account.is_dir()
                   for skill in account.iterdir() if skill.is_dir() and not skill.name.startswith(".")})


def selected_skills():
    """(folder, [(installer, names)]) per skills folder; the repo's own skills come first."""
    folders = []
    for name in SKILL_DIRS:
        folder = home() / name[2:]
        if not folder.is_dir():
            continue
        groups = {}
        for entry in sorted(folder.iterdir()):
            if not entry.name.startswith("."):
                groups.setdefault(skill_installer(entry), []).extend(skill_names(entry))
        folders.append((name, sorted(groups.items(), key=lambda g: (g[0] != MANAGED_SKILLS, g[0].lower()))))
    return folders


def selected_hooks(targets):
    """(file, [(installer, events)]) per agent file that has hooks."""
    files = []
    for target in targets:
        data = parse_json(read(target.path)) if target.name.endswith(".json") else None
        groups = {}
        for event, command in hook_entries(data) if data is not None else ():
            groups.setdefault(installer(command), set()).add(event)
        if groups:
            files.append((target.name, [(label, sorted(events))
                                        for label, events in sorted(groups.items(), key=lambda g: g[0].lower())]))
    return files


def bullet(label, items, note=None):
    """One installer's items under its file or folder, wrapped to WRAP_WIDTH."""
    return textwrap.fill(f"{label} ({len(items)}): {note or ', '.join(items)}", WRAP_WIDTH,
                         initial_indent="    - ", subsequent_indent="      ", break_on_hyphens=False)


def show_selected(targets, preferences):
    """What this Mac has chosen, printed before the review so each diff can be read against it."""
    print("Selected on this Mac\n")
    print("Preferences (AGENT_PREFERENCES in config/local.env)")
    if preferences is None:
        print("  unknown: config/local.env can't be read")
    else:
        for name in preferences or ["none"]:
            print(f"  - {name}")
    for heading, places in (("Hooks", selected_hooks(targets)), ("Skills", selected_skills())):
        print(f"\n{heading}" + ("" if places else "\n  none"))
        for place, groups in places:
            print(f"  {place}")
            for label, items in groups:
                print(bullet(label, items, MANAGED_SKILLS_NOTE if label == MANAGED_SKILLS else None))
    print()


def check(targets, state):
    clean = True
    for target in targets:
        current = status(target, state.get(target.name, {}))
        clean = clean and current == IN_SYNC
        print(f"{current}: {target.name}")
        live = read(target.path)
        data = parse_json(live) if target.name.endswith(".json") else None
        if data is not None:
            counts = Counter(installer(command) for _, command in hook_entries(data))
            if counts:
                print("  commands: " + ", ".join(f"{label} {n}" for label, n in sorted(counts.items())))
    return 0 if clean else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("review", "apply", "check"))
    parser.add_argument("--config", type=Path, default=CONFIG_DIR, help="agents config folder")
    parser.add_argument("--local", type=Path, help="folder for local/ parts (default: <config>/local)")
    parser.add_argument("--rbw", default=shutil.which("rbw"), help="rbw executable for {{vault:...}} parts")
    parser.add_argument("--profile", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"),
                        help="hosts/<profile>.nix; vault items are read as <item>/<profile>")
    parser.add_argument("--env", type=Path, help="config/local.env with AGENT_PREFERENCES (default: none selected)")
    args = parser.parse_args(argv)
    vault = Vault(args.rbw, args.profile)
    selected = selected_preferences(args.env, args.config)
    targets = load_targets(args.config, args.local or args.config / "local", vault, selected)
    state = load_state()
    if args.command == "review":
        show_selected(targets, selected)
    return {"review": review, "apply": apply, "check": check}[args.command](targets, state)


if __name__ == "__main__":
    sys.exit(main())

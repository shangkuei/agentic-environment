#!/usr/bin/env python3
"""Write this user's personal settings at activation, from Vaultwarden or config/local.env.

The values are personal (name, email, key paths), so they never enter this public repository or
the Nix store. When rbw is unlocked, each Vaultwarden item below wins for its keys and refreshes
local.env, which then serves as the copy used while the vault is locked. Problems are warnings:
the files already written stay as they are, and activation continues.

  Vault item    Fields                                         local.env keys
  git-identity  username (email), name, signing_key,           GIT_USER_EMAIL, GIT_USER_NAME,
                allowed_signers                                GIT_SIGNING_KEY, GIT_ALLOWED_SIGNERS
  ssh           agent_keys, github_identity, hosts             SSH_AGENT_KEYS, SSH_GITHUB_IDENTITY,
                (extra ssh_config Host blocks)                 SSH_HOSTS
  agent-preferences  preferences (space-separated names)       AGENT_PREFERENCES
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vault_items  # noqa: E402  (one <item>/<profile> per profile)

VAULT_ITEMS = {
    "git-identity": {"username": "GIT_USER_EMAIL", "name": "GIT_USER_NAME",
                     "signing_key": "GIT_SIGNING_KEY", "allowed_signers": "GIT_ALLOWED_SIGNERS"},
    "ssh": {"agent_keys": "SSH_AGENT_KEYS", "github_identity": "SSH_GITHUB_IDENTITY", "hosts": "SSH_HOSTS"},
    "agent-preferences": {"preferences": "AGENT_PREFERENCES"},
}
# SMB_MOUNTS, SMB_LOGINS and REMOTE_HOSTS are per machine and not secret, so they live only in
# local.env (see smb-mount.py and remote-hosts.py).
# AGENT_PREFERENCES selects optional agent instructions (see agents-sync.py); it writes nothing here.
# It comes from the vault item agent-preferences/<profile> when one exists.
KEYS = {key for fields in VAULT_ITEMS.values() for key in fields.values()} | {"SMB_MOUNTS", "SMB_LOGINS", "REMOTE_HOSTS", "AGENT_PREFERENCES"}
# Values that may span lines; local.env stores them on one line with newlines written as \n.
MULTILINE_KEYS = {"SSH_HOSTS"}
DEFAULT_ALLOWED_SIGNERS = "~/.ssh/allowed_signers"
# Names offered for AGENT_PREFERENCES; --ask runs from a checkout, where this folder exists.
PREFERENCES = Path(__file__).resolve().parents[1] / "config/agents/preferences"
NO_PREFERENCES = "none"   # the picker's entry for selecting nothing
# Prompts for --ask, in the order a new user fills them in.
QUESTIONS = [
    ("GIT_USER_NAME", "Git name"),
    ("GIT_USER_EMAIL", "Git email"),
    ("GIT_SIGNING_KEY", "SSH public key for repos that opt in to signing (empty: none)"),
    ("SSH_GITHUB_IDENTITY", "SSH private key for github.com (empty: ssh defaults)"),
    ("SSH_AGENT_KEYS", "Keys to add to the ssh-agent, space-separated"),
    ("SMB_MOUNTS", "SMB shares to mount, space-separated //host/share=~/dir (password from Vaultwarden item smb)"),
    ("AGENT_PREFERENCES", "Optional agent preferences, space-separated ({available})"),
]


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
        value = words[0] if words else ""
        values[key] = value.replace("\\n", "\n") if key in MULTILINE_KEYS else value
    return values


def to_env(values):
    """Serialize values in the quoting the bootstrap wizard writes."""
    quote = lambda value: "'" + value.replace("'", "'\\''") + "'"
    one_line = lambda key: values[key].replace("\n", "\\n") if key in MULTILINE_KEYS else values[key]
    header = "# Personal settings; refreshed from Vaultwarden at activation while rbw is unlocked."
    return "\n".join([header] + [f"{key}={quote(one_line(key))}" for key in sorted(values)]) + "\n"


def from_vault(item, fields):
    """Map an item's fields (the login username is one) to local.env keys."""
    return {key: fields[name] for name, key in VAULT_ITEMS[item].items() if fields.get(name)}


def read_vault(rbw, profile=None):
    """Values from this profile's items (<item>/<profile>), or None when rbw is locked or missing."""
    if not vault_items.unlocked(rbw):
        return None
    values = {}
    for item in VAULT_ITEMS:
        fields = vault_items.read(rbw, item, profile)
        if fields:
            values.update(from_vault(item, fields))
    return values


def expand(path):
    return os.path.expanduser(path)


def under(home, path):
    """A `~/` path resolved against `home`, so --home confines every write."""
    return home / path[2:] if path.startswith("~/") else Path(expand(path))


def git_identity(values):
    """Git settings, in write order; empty without a name and email."""
    if not (values.get("GIT_USER_NAME") and values.get("GIT_USER_EMAIL")):
        return []
    entries = [("user.name", values["GIT_USER_NAME"]), ("user.email", values["GIT_USER_EMAIL"])]
    if values.get("GIT_SIGNING_KEY"):
        entries += [
            ("user.signingKey", expand(values["GIT_SIGNING_KEY"])),
            ("gpg.format", "ssh"),
            ("gpg.ssh.allowedSignersFile", expand(values.get("GIT_ALLOWED_SIGNERS") or DEFAULT_ALLOWED_SIGNERS)),
            # Unsigned by default: a hardware key would gate every commit. A repo opts in
            # with `git config commit.gpgsign true`.
            ("commit.gpgSign", "false"),
        ]
    return entries


def allowed_signers(values):
    """`email public-key` for verifying your own signatures, or None without a readable key."""
    key = values.get("GIT_SIGNING_KEY")
    if not (key and values.get("GIT_USER_EMAIL")):
        return None
    try:
        public = Path(expand(key)).read_text().strip()
    except OSError:
        return None
    return f"{values['GIT_USER_EMAIL']} {public}\n"


def ssh_config(values):
    """Personal SSH host settings, included by the shared ~/.ssh/config: the github.com key, then
    this machine's extra Host blocks."""
    identity = values.get("SSH_GITHUB_IDENTITY")
    blocks = [f"Host github.com\n  IdentityFile {expand(identity)}\n"] if identity else []
    hosts = values.get("SSH_HOSTS", "").strip()
    if hosts:
        blocks.append(hosts + "\n")
    return "\n".join(blocks)


def agent_keys(values):
    """One key path per line, for the shell's shared ssh-agent."""
    return "".join(expand(path) + "\n" for path in values.get("SSH_AGENT_KEYS", "").split())


def preference_choices(folder=PREFERENCES):
    """(name, its first rule) for each optional agent preference."""
    rows = []
    for path in sorted(folder.glob("*.md")):
        rule = next((line[2:] for line in path.read_text().splitlines() if line.startswith("- ")), "")
        rows.append((path.stem, rule))
    return rows


def pick_preferences(current, choices, run=subprocess.run):
    """Multi-select in fzf with the current names already ticked.

    Returns the new space-separated value ("" for none), or None to keep the current one."""
    chosen = current.split()
    lines = [f"{NO_PREFERENCES}\tselect nothing"] + [f"{name}\t{rule}" for name, rule in choices]
    # fzf positions count from 1 and the "none" entry is first, so choice i is at i + 2.
    ticks = "+".join(f"pos({index + 2})+select" for index, (name, _) in enumerate(choices) if name in chosen)
    command = ["fzf", "--multi", "--layout=reverse", "--height=~50%", "--delimiter=\t", "--prompt=Agent preferences> ",
               "--header=Tab: tick or untick   Enter: save   Esc: keep the current choice"]
    if ticks:
        command.append(f"--bind=start:{ticks}+first")
    result = run(command, input="\n".join(lines) + "\n", stdout=subprocess.PIPE, text=True)
    if result.returncode != 0:   # Esc, Ctrl-C or no match
        return None
    picked = {line.split("\t", 1)[0] for line in result.stdout.splitlines()}
    if NO_PREFERENCES in picked:
        return ""
    return " ".join(name for name, _ in choices if name in picked)


def ask(values, read=input, pick=None):
    """Prompt for each value, keeping the current one on an empty answer. In a terminal with fzf,
    the agent preferences are ticked in a list instead of typed."""
    if pick is None and sys.stdin.isatty() and shutil.which("fzf"):
        pick = pick_preferences
    answers = dict(values)
    choices = preference_choices()
    available = ", ".join(name for name, _ in choices) or "none found"
    for key, label in QUESTIONS:
        current = values.get(key, "")
        if key == "AGENT_PREFERENCES" and pick and choices:
            picked = pick(current, choices)
            if picked is not None:
                answers[key] = picked
            continue
        label = label.format(available=available)
        answer = read(f"{label}{f' [{current}]' if current else ''}: ").strip()
        if answer:
            answers[key] = answer
    return {key: value for key, value in answers.items() if value}


def write_file(path, text, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    os.chmod(temporary, mode)
    os.replace(temporary, path)


def write_git_identity(entries, path, git):
    """Write with git's own quoting, then replace the target atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    os.close(fd)
    try:
        for key, value in entries:
            subprocess.run([git, "config", "--file", temporary, key, value], check=True)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_all(values, home, git):
    """Write every output its values allow; report each one."""
    entries = git_identity(values)
    if entries:
        write_git_identity(entries, home / ".config/git/identity", git)
        print("Local settings: wrote the Git identity.")
    else:
        print("Local settings: warning: no Git name and email; keeping the current identity.")
    signers = allowed_signers(values)
    if signers:
        write_file(under(home, values.get("GIT_ALLOWED_SIGNERS") or DEFAULT_ALLOWED_SIGNERS), signers, 0o644)
        print("Local settings: wrote allowed_signers.")
    write_file(home / ".ssh/config.local", ssh_config(values), 0o600)
    write_file(home / ".config/agentic-environment/ssh-agent-keys", agent_keys(values), 0o600)
    print(f"Local settings: wrote SSH host settings and {len(values.get('SSH_AGENT_KEYS', '').split())} agent key paths.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--env", type=Path, required=True)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--git", default="git")
    parser.add_argument("--rbw", help="rbw executable; omit to use local.env only")
    parser.add_argument("--profile", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"),
                        help="hosts/<profile>.nix; vault items are read as <item>/<profile>")
    parser.add_argument("--ask", action="store_true", help="prompt for each value and save it to --env first")
    args = parser.parse_args()
    try:
        values = parse_env(args.env.read_text()) if args.env.is_file() else {}
    except ValueError as error:
        # A typo must not stop the rest of activation; keep what was written before.
        print(f"Local settings: warning: {args.env}: {error}. Keeping the current files.")
        return
    if args.ask:
        values = ask(values)
        write_file(args.env, to_env(values), 0o600)
        print(f"Local settings: saved {args.env}.")
    vault = read_vault(args.rbw, args.profile)
    if not args.profile:
        print(f"Local settings: no profile (AGENTIC_ENVIRONMENT_PROFILE); using {args.env} only.")
        vault = None
    elif vault is None:
        print(f"Local settings: rbw is locked or missing; using {args.env}.")
    elif vault:
        values = {**values, **vault}
        write_file(args.env, to_env(values), 0o600)
        print(f"Local settings: read Vaultwarden and refreshed {args.env}.")
    if not values:
        print(f"Local settings: warning: nothing in Vaultwarden or {args.env}; copy local.env.example there.")
        return
    write_all(values, args.home, args.git)


if __name__ == "__main__":
    main()

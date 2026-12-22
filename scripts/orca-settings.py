#!/usr/bin/env python3
"""Review Orca's preferences against config/orca/<profile>.json; never writes to Orca.

Orca keeps settings in its own SQLite database with no CLI to change them, so the repo holds a
snapshot and a difference is settled by hand, like `just agents-review`:
  review    Show the difference as a diff (- now in Orca, + repo version). For each preference,
            import Orca's value into the snapshot, or keep the repo value and get told where to
            set it in Orca's Settings.
  check     Report whether Orca matches the snapshot. Exit 1 when it does not.
  apply     Non-interactive, for Home Manager activation: only reports how many preferences
            differ. Quiet when Orca is not installed.
  snapshot  Replace the snapshot with all of Orca's current preferences.

Accounts, cookies, environment variables, paths of this machine and Orca's own bookkeeping
(migrations, defaults it filled in, dismissed prompts) are left out.
"""
import argparse
import difflib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ORCA = Path.home() / "Library/Application Support/orca"

# Secrets, accounts and per-machine state; never written to the public repository.
EXCLUDED = {
    "opencodeSessionCookie", "opencodeWorkspaceId", "minimaxGroupId", "agentDefaultEnv",
    "nativeChatShellEnvironmentVariables", "httpProxyUrl", "codexManagedAccounts",
    "claudeManagedAccounts", "activeCodexManagedAccountId", "activeCodexManagedAccountIdsByRuntime",
    "activeClaudeManagedAccountId", "providerAccountOrder", "pausedAccounts", "machineName",
    "workspaceDirHistory", "terminalScopeHistoryByWorktree", "floatingTerminalTrustedCwds",
    "devPluginPaths", "pluginConsents", "githubProjects", "defaultRepoSelection",
    "defaultLinearTeamSelection", "activeRuntimeEnvironmentId", "defaultWorktreeHostId",
    "wslDriveLegacyGitRepoIds", "androidSdkPath", "mobileEmulatorDefaultDeviceUdid",
    "mobilePairingCustomAddress", "mobilePairingCustomAddresses", "floatingTerminalCwd",
    "terminalPluginPalettes",  # rebuilt from the installed plugins while Orca runs
    "telemetry",  # usage counters and day stamps that change with every day of use
}
# Orca's bookkeeping, recognised by name.
BOOKKEEPING = re.compile(r"Defaulted|Migrat|Seed$|Prompted$|Shown$|Eligible$|Offer$|Dismissed$|EverEnabled$|UserSet$")
MISSING = object()


def preferences(settings):
    return {key: value for key, value in settings.items() if key not in EXCLUDED and not BOOKKEEPING.search(key)}


def label(key):
    """`terminalFontSize` -> `Terminal font size`, the wording to search for in Orca's Settings."""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key).split()
    return " ".join([words[0].capitalize()] + [w.lower() if not w.isupper() else w for w in words[1:]])


def show(value):
    if value is MISSING:
        return "(not set)"
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 100 else text[:97] + "..."


def dump(data):
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def differences(live, saved):
    """(key, live value, saved value) for every preference that differs, sorted by key; MISSING when absent."""
    return [(key, live.get(key, MISSING), saved.get(key, MISSING))
            for key in sorted(set(live) | set(saved)) if live.get(key, MISSING) != saved.get(key, MISSING)]


def imported(saved, live, keys):
    """A copy of the snapshot with Orca's value for each key (removed where Orca has none)."""
    result = {key: value for key, value in saved.items() if key not in keys}
    result.update({key: live[key] for key in keys if key in live})
    return result


def read_live(orca=ORCA):
    """The settings document of the active Orca profile, read from a copy of its database."""
    index = json.loads((orca / "orca-profile-index.json").read_text())
    database = orca / "profiles" / index["activeProfileId"] / "profile-state.db"
    with tempfile.TemporaryDirectory() as folder:
        # Copy with the WAL so recent changes count, and never lock Orca's own file.
        for suffix in ("", "-wal", "-shm"):
            if Path(f"{database}{suffix}").exists():
                shutil.copy2(f"{database}{suffix}", Path(folder) / f"profile-state.db{suffix}")
        connection = sqlite3.connect(Path(folder) / "profile-state.db")
        try:
            row = connection.execute("select payload from profile_state_documents where domain = 'settings'").fetchone()
        finally:
            connection.close()
    if not row:
        raise SystemExit("Orca's database has no settings document; its format may have changed.")
    return json.loads(row[0])


def show_diff(live, saved, name):
    """- lines are Orca's current values, + lines the repo's, as in `just agents-review`."""
    keys = {key for key, _, _ in differences(live, saved)}
    text = "".join(difflib.unified_diff(
        dump({k: v for k, v in live.items() if k in keys}).splitlines(keepends=True),
        dump({k: v for k, v in saved.items() if k in keys}).splitlines(keepends=True),
        f"{name} (now in Orca)", f"{name} (repo version)"))
    if sys.stdout.isatty() and shutil.which("delta"):
        sys.stdout.flush()
        subprocess.run(["delta"], input=text.encode(), check=False)  # the owner's git diff viewer
    else:
        print(text)


def ask(key, now, want):
    print(f"\n{label(key)} ({key})\n  Orca: {show(now)}\n  repo: {show(want)}")
    try:
        return input("[i]mport Orca's value into the repo, [k]eep the repo value (set it in Orca), [s]kip? ").strip().lower()[:1]
    except EOFError:
        return "s"


def review(live, saved, path):
    rows = differences(live, saved)
    if not rows:
        print(f"in sync: {path.name} ({len(live)} preferences)")
        return 0
    show_diff(live, saved, path.name)
    to_import, to_set = [], []
    for key, now, want in rows:
        answer = ask(key, now, want)
        if answer == "i":
            to_import.append(key)
        elif answer == "k":
            to_set.append((key, want))
    if to_import:
        path.write_text(dump(imported(saved, live, to_import)))
        print(f"\nImported {len(to_import)} of Orca's values into {path}; review and commit it.")
    if to_set:
        print("\nSet these in Orca: open Settings (Cmd+,), search for the name, and choose the value.")
        for key, want in to_set:
            print(f"  - {label(key)}: {show(want)}")
        print("Then run `just orca-review` again to confirm.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("review", "check", "apply", "snapshot"))
    parser.add_argument("--profile", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"))
    parser.add_argument("--saved", type=Path, default=ROOT / "config/orca", help="folder of <profile>.json snapshots")
    parser.add_argument("--orca", type=Path, default=ORCA, help="Orca's application support folder")
    args = parser.parse_args(argv)
    if not args.profile:
        parser.error("name the profile (AGENTIC_ENVIRONMENT_PROFILE is not set)")
    path = args.saved / f"{args.profile}.json"
    if args.command == "apply" and not (args.orca / "orca-profile-index.json").is_file():
        return 0  # Orca is not installed or never started
    live = preferences(read_live(args.orca))
    if args.command == "snapshot":
        path.parent.mkdir(exist_ok=True)
        path.write_text(dump(live))
        print(f"Saved {len(live)} Orca preferences to {path}; review and commit it.")
        return 0
    if not path.is_file():
        print(f"No Orca snapshot {path.name}. Run `just orca-snapshot`.")
        return 0 if args.command == "apply" else 1
    saved = json.loads(path.read_text())
    if args.command == "review":
        return review(live, saved, path)
    count = len(differences(live, saved))
    if args.command == "apply":
        if count:
            print(f"Orca: {count} preferences differ from the repo. Run `just orca-review`.")
        return 0
    print(f"{'in sync' if not count else f'{count} differ'}: {path.name}")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())

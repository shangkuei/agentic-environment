#!/usr/bin/env python3
"""Snapshot Orca's preferences into the repo and guide changes; never writes to Orca.

Orca keeps settings in its own SQLite database with no CLI to change them, so this only reads.
  snapshot  write the live preferences to config/orca/<profile>.json (commit it)
  check     list each preference that differs, with what to search for in Orca's Settings

Accounts, cookies, environment variables, paths of this machine and Orca's own bookkeeping
(migrations, defaults it filled in, dismissed prompts) are left out.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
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
}
# Orca's bookkeeping, recognised by name.
BOOKKEEPING = re.compile(r"Defaulted|Migrat|Seed$|Prompted$|Shown$|Eligible$|Offer$|Dismissed$|EverEnabled$|UserSet$")


def preferences(settings):
    return {key: value for key, value in settings.items() if key not in EXCLUDED and not BOOKKEEPING.search(key)}


def label(key):
    """`terminalFontSize` -> `Terminal font size`, the wording to search for in Orca's Settings."""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key).split()
    return " ".join([words[0].capitalize()] + [w.lower() if not w.isupper() else w for w in words[1:]])


def show(value):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 100 else text[:97] + "..."


def differences(live, saved):
    """(key, live value, saved value) for every preference that differs, sorted by key."""
    missing = object()
    rows = []
    for key in sorted(set(live) | set(saved)):
        now, want = live.get(key, missing), saved.get(key, missing)
        if now != want:
            rows.append((key, None if now is missing else now, None if want is missing else want))
    return rows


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
        sys.exit("Orca's database has no settings document; its format may have changed.")
    return json.loads(row[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("snapshot", "check"))
    parser.add_argument("--profile", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"))
    args = parser.parse_args()
    if not args.profile:
        parser.error("name the profile (AGENTIC_ENVIRONMENT_PROFILE is not set)")
    saved_path = ROOT / "config/orca" / f"{args.profile}.json"
    live = preferences(read_live())
    if args.command == "snapshot":
        saved_path.parent.mkdir(exist_ok=True)
        saved_path.write_text(json.dumps(live, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        print(f"Saved {len(live)} Orca preferences to {saved_path.relative_to(ROOT)}; review and commit it.")
        return
    if not saved_path.is_file():
        sys.exit(f"No {saved_path.relative_to(ROOT)}. Run: just orca-settings snapshot")
    rows = differences(live, json.loads(saved_path.read_text()))
    if not rows:
        print(f"Orca matches {saved_path.relative_to(ROOT)} ({len(live)} preferences).")
        return
    print(f"{len(rows)} Orca preferences differ from {saved_path.relative_to(ROOT)}.")
    print("Open Orca Settings (Cmd+,), search for each name, and set the repo value; or, if Orca's")
    print("value is the one you want, run `just orca-settings snapshot` and commit.\n")
    for key, now, want in rows:
        print(f"- {label(key)}  ({key})")
        print(f"    Orca: {'(not set)' if now is None else show(now)}")
        print(f"    repo: {'(not saved)' if want is None else show(want)}")
    sys.exit(1)


if __name__ == "__main__":
    main()

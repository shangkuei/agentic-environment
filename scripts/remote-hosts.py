#!/usr/bin/env python3
"""Compare Rex's remote hosts and Orca's paired servers with REMOTE_HOSTS in config/local.env.

REMOTE_HOSTS holds `Name=https://<device>.<tailnet>.ts.net` entries separated by `;`: the name used
in both apps and the machine's Rex address. The addresses stay out of this public repository.
  check   Report what is missing or different. Exit 1 when something is. A host that is only
          unreachable (asleep or offline) is reported but does not fail the check.
  add     Add missing Rex hosts, and print the pairing steps for servers missing in Orca.

Neither command changes or removes an existing host. Signing Rex in to Tailscale and pairing Orca
stay with the owner: an Orca access link lets its holder run commands on the machine as you.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# Ignored files live in the host's main checkout, also when this runs from a worktree.
CHECKOUT = Path(os.environ.get("AGENTIC_ENVIRONMENT_CHECKOUT") or ROOT)
_spec = importlib.util.spec_from_file_location("local_settings", Path(__file__).with_name("local-settings.py"))
local_settings = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(local_settings)

SCHEMES = ("https://", "http://", "ssh://")


def parse_hosts(text):
    """{name: Rex address} from `Name=address` entries separated by `;`."""
    hosts = {}
    for entry in filter(None, (part.strip() for part in text.split(";"))):
        name, separator, address = (part.strip() for part in entry.partition("="))
        if not (separator and name and address.startswith(SCHEMES)):
            raise ValueError(f"REMOTE_HOSTS: expected Name=https://host, got {entry!r}")
        if name.casefold() in (known.casefold() for known in hosts):
            raise ValueError(f"REMOTE_HOSTS: {name} is listed twice")
        hosts[name] = address.rstrip("/")
    return hosts


def run(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        sys.exit(f"{command[0]} is not installed or not on PATH.")
    except subprocess.TimeoutExpired:
        sys.exit(f"{command[0]} did not answer within 60 seconds.")


def read_json(*command):
    result = run(*command)
    try:
        if result.returncode == 0:
            return json.loads(result.stdout)
    except ValueError:
        pass
    # stdout is left out: only the app's own error message is worth repeating.
    sys.exit(f"`{' '.join(command)}` failed: {result.stderr.strip() or 'unexpected output'}")


def rex_hosts():
    """{case-folded label: its addresses}; Rex ignores case in labels."""
    rows = [row["host"] for row in read_json("rex", "hosts", "list", "--json")["hosts"]]
    return {row["label"].casefold(): [url.rstrip("/") for url in row["endpoints"]] for row in rows}


def orca_servers():
    """Case-folded names of the Orca servers this machine is paired with."""
    rows = read_json("orca", "environment", "list", "--json")["result"]["environments"]
    return {row["name"].casefold() for row in rows}


def check_rex(hosts, add):
    """Whether Rex has every host at its declared address; `add` fills in the missing ones."""
    saved, matches = rex_hosts(), True
    for name, address in hosts.items():
        if name.casefold() not in saved:
            if not add:
                print(f"Rex: missing {name}. Run `just remote-hosts`.")
                matches = False
                continue
            result = run("rex", "hosts", "add", name, address)
            if result.returncode:
                print(f"Rex: could not add {name}: {result.stderr.strip()}")
                matches = False
                continue
            print(f"Rex: added {name}")
        elif address not in saved[name.casefold()]:
            print(f"Rex: {name} has a different address. Fix REMOTE_HOSTS, or run: "
                  f"rex hosts edit '{name}' --endpoint {address}")
            matches = False
            continue
        reachable = run("rex", "hosts", "check", name).returncode == 0
        print(f"Rex: {name} {'is reachable' if reachable else 'is saved but unreachable (asleep, offline or signed out)'}")
    return matches


def check_orca(hosts, add):
    """Whether Orca is paired with a server of each name; `add` prints how to pair the missing ones."""
    paired, matches = orca_servers(), True
    for name in hosts:
        if name.casefold() in paired:
            print(f"Orca: {name} is paired")
            continue
        matches = False
        print(f"Orca: not paired with {name}." + ("" if add else " Run `just remote-hosts` for the steps."))
        if add:
            print(f"  1. On {name}: Orca Settings > Remote hosts > Share, for other devices, at the Tailscale address.\n"
                  f"  2. Here: Orca Settings > Remote hosts > Add server, paste the access link, name it {name}.\n"
                  "  Treat the link like a password: never put it in this repository, a chat or a ticket.")
    return matches


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "add"))
    parser.add_argument("--env", type=Path, default=CHECKOUT / "config/local.env")
    args = parser.parse_args(argv)
    try:
        values = local_settings.parse_env(args.env.read_text()) if args.env.is_file() else {}
        hosts = parse_hosts(values.get("REMOTE_HOSTS", ""))
    except ValueError as error:
        sys.exit(f"{args.env}: {error}")
    if not hosts:
        sys.exit(f"No REMOTE_HOSTS in {args.env}.")
    add = args.command == "add"
    results = [check_rex(hosts, add), check_orca(hosts, add)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

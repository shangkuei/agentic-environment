#!/usr/bin/env python3
"""Activate the reviewed system: verify the latest receipt, then set and run it with sudo."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LATEST = ROOT / ".runs/nix-activation-review-latest"


# Lines that open an activation phase, from nix-darwin's activate script and Home Manager's
# "Activating <entry>" notes. Matching is by prefix; unknown lines stay under the last phase.
PHASES = [
    ("setting up /etc", "/etc files"),
    ("setting up /Applications/Nix Apps", "Nix apps"),
    ("setting up pam", "sudo (PAM)"),
    ("user defaults", "Desktop preferences"),
    ("restarting Dock", "Restarting the Dock"),
    ("setting up launchd services", "launchd services"),
    ("Homebrew bundle", "Homebrew formulas and casks"),
    ("Activating home-manager configuration", "Home Manager"),
    ("Activating checkLinkTargets", "Home Manager: checking for file collisions"),
    ("Activating linkGeneration", "Home Manager: linking files"),
    ("Activating installPackages", "Home Manager: user packages"),
    ("Activating agentFiles", "Agent instructions, settings and hooks"),
    ("Activating orcaSettings", "Orca preferences"),
    ("Activating localSettings", "Git identity and SSH settings"),
    ("Activating smbMount", "SMB shares"),
    ("Activating vscodeFormatters", "VS Code formatters"),
]


def step(number, text):
    print(f"\n\033[1;36m==> [{number}/3] {text}\033[0m", flush=True)


def format_line(line):
    """A phase line becomes a sub-step; other Home Manager entries are hidden; the rest is indented."""
    label = next((label for prefix, label in PHASES if line.startswith(prefix)), None)
    if label:
        return f"    \033[36m-> {label}\033[0m"
    if not line.strip() or line.startswith("Activating "):
        return None
    return f"       {line}"


def run_activation(closure):
    """Run the activate script, showing its phases as sub-steps and indenting the rest."""
    process = subprocess.Popen(["/usr/bin/sudo", closure + "/activate"], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in process.stdout:
        shown = format_line(line.rstrip("\n"))
        if shown:
            print(shown, flush=True)
    if process.wait() != 0:
        raise SystemExit(f"Activation failed (exit {process.returncode}); see the output above.")


def verify(profile, receipt, run=subprocess.run):
    """Re-check the receipt; any failure stops here with one line, not a traceback.

    The review script prints the reason on stderr before this message: a drift, a blocked review or
    a check that could not run."""
    try:
        run([sys.executable, "-B", str(ROOT / "scripts/review-nix-activation.py"), profile,
             "--verify-receipt", str(receipt)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL,
            env={**os.environ, "AGENTIC_SUBSTEPS": "1"})
    except subprocess.CalledProcessError:
        raise SystemExit(f"The review could not be confirmed; the reason is above. "
                         f"Nothing was activated. Fix any error, then run: just build {profile} && just review {profile} "
                         f"&& just activate {profile}") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", nargs="?", default=os.environ.get("AGENTIC_ENVIRONMENT_PROFILE"))
    args = parser.parse_args()
    if not args.profile or not (ROOT / "hosts" / f"{args.profile}.nix").is_file():
        parser.error(f"name a profile from hosts/ (got {args.profile!r}; AGENTIC_ENVIRONMENT_PROFILE is set after the first activation)")
    if not LATEST.is_file():
        raise SystemExit("No review receipt. Run: just build {0} && just review {0}".format(args.profile))
    receipt = Path(LATEST.read_text().strip()).resolve(strict=True)
    review = json.loads(receipt.read_text())
    if review["profile"] != args.profile:
        raise SystemExit(f"The latest receipt is for {review['profile']}, not {args.profile}")
    print(f"Receipt {receipt}\nSystem  {review['closure']}\nSource  {review['gitRevision'][:12]}")

    step(1, "Verifying the receipt against the current checkout and destinations")
    verify(args.profile, receipt)
    print("No drift since the review.")

    step(2, "Setting the system profile (sudo)")
    result = subprocess.run(["/usr/bin/sudo", review["nixEnvExecutable"], "-p", "/nix/var/nix/profiles/system",
                             "--set", review["closure"]])
    if result.returncode != 0:
        raise SystemExit(f"Setting the system profile failed (exit {result.returncode}); nothing was activated.")

    step(3, "Running activation (sudo)")
    run_activation(review["closure"])
    print(f"\nActivated {review['closure']}. Open a new terminal to pick up shell changes.")


if __name__ == "__main__":
    main()

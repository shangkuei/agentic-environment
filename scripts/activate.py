#!/usr/bin/env python3
"""Activate the reviewed system: verify the latest receipt, then set and run it with sudo."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LATEST = ROOT / ".runs/nix-activation-review-latest"


def step(number, text):
    print(f"\n\033[1;36m==> [{number}/3] {text}\033[0m", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=sorted(path.stem for path in (ROOT / "hosts").glob("*.nix")), nargs="?", default="laptop")
    args = parser.parse_args()
    if not LATEST.is_file():
        raise SystemExit("No review receipt. Run: just build {0} && just review {0}".format(args.profile))
    receipt = Path(LATEST.read_text().strip()).resolve(strict=True)
    review = json.loads(receipt.read_text())
    if review["profile"] != args.profile:
        raise SystemExit(f"The latest receipt is for {review['profile']}, not {args.profile}")
    print(f"Receipt {receipt}\nSystem  {review['closure']}\nSource  {review['gitRevision'][:12]}")

    step(1, "Verifying the receipt against the current checkout and destinations")
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/review-nix-activation.py"), args.profile,
                    "--verify-receipt", str(receipt)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    print("No drift since the review.")

    step(2, "Setting the system profile (sudo)")
    subprocess.run(["/usr/bin/sudo", review["nixEnvExecutable"], "-p", "/nix/var/nix/profiles/system",
                    "--set", review["closure"]], check=True)

    step(3, "Running activation: /etc, launchd, Homebrew, Home Manager, agent files, Git identity")
    subprocess.run(["/usr/bin/sudo", review["closure"] + "/activate"], check=True)
    print(f"\nActivated {review['closure']}. Open a new terminal to pick up shell changes.")


if __name__ == "__main__":
    main()

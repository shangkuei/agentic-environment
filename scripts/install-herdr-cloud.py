#!/usr/bin/env python3
"""Install only a missing/same-target Herdr cloud command link."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--bin-dir", type=Path, default=Path.home() / ".local/bin")
args = parser.parse_args()
target = ROOT / "scripts/herdr-cloud.py"
if not target.is_file():
    raise SystemExit("Cloud launcher source is missing: " + str(target))
link = args.bin_dir / "herdr-cloud"
if link.exists() or link.is_symlink():
    if not link.is_symlink() or link.resolve() != target.resolve():
        raise SystemExit("Existing command has another owner; nothing changed: " + str(link))
    print("Retained", link)
else:
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target)
    print("Installed", link, "->", target)

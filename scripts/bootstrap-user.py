#!/usr/bin/env python3
"""Download a pinned bootstrap installer into this checkout, with checksum verification."""
from pathlib import Path
import argparse, hashlib, json, os, platform, tempfile, urllib.request

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = json.loads((ROOT / "tools/versions.json").read_text())

def install(tool):
    arch = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x86_64"}.get(platform.machine())
    kernel = {"Darwin": "darwin", "Linux": "linux"}.get(platform.system())
    if not arch or not kernel:
        raise SystemExit(f"Unsupported platform: {platform.system()} {platform.machine()}")
    system = f"{arch}-{kernel}"
    release = VERSIONS[tool]
    asset = release["assets"].get(system)
    if not asset:
        raise SystemExit(f"No pinned {tool} asset for {system}")
    target = ROOT / ".bootstrap" / tool / release["version"] / "bin" / asset.get("file", tool)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == asset["sha256"]:
        print(target)
        return target
    request = urllib.request.Request(asset["url"], headers={"User-Agent": "agentic-environment-bootstrap"})
    with urllib.request.urlopen(request, timeout=120) as response:
        contents = response.read()
    if hashlib.sha256(contents).hexdigest() != asset["sha256"]:
        raise SystemExit(f"Refusing {tool}: published checksum mismatch")
    fd, temporary = tempfile.mkstemp(dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(contents)
        os.chmod(temporary, 0o755)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    print(target)
    return target

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["nix-installer", "homebrew"], nargs="?", default="nix-installer")
    install(parser.parse_args().tool)

#!/usr/bin/env python3
"""Exercise one isolated StyLua handoff using the pinned Home Manager file helpers."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REL = ".config/nvim/.stylua.toml"
COMMON = {".cache/.keep", ".local/state/.keep", "Library/Fonts/.home-manager-fonts-version"}


def run(args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def store_source(nix, path, expected):
    path = Path(path)
    if not re.fullmatch(r"/nix/store/[a-z0-9]{32}-[^/]+", str(path)) or not path.is_dir():
        raise ValueError("source must be an existing Nix store directory")
    result = run([nix, "--offline", "path-info", "--json", str(path)], capture_output=True)
    info = json.loads(result.stdout)
    item = info[0] if isinstance(info, list) else info[str(path)]
    if item["narHash"] != expected:
        raise ValueError("cached source does not match flake.lock")
    return str(path)


def worker(args):
    work = Path.cwd().resolve()
    home = Path(os.environ.get("HOME", "")).resolve()
    if work.parent != Path("/private/tmp") or not work.name.startswith("stylua-pilot-") or home != work / "home":
        raise RuntimeError("worker requires its disposable home")
    env = os.environ.copy()
    env["NIX_CONFIG"] = "experimental-features = nix-command flakes\nsubstitute = false"
    env["PILOT_NIXPKGS"] = args.nixpkgs
    env["PILOT_HOME_MANAGER"] = args.home_manager
    evaluations = {}
    for enabled in (True, False):
        expr = f'(import ./fixtures/stylua-pilot/evaluate.nix) {{ enabled = {str(enabled).lower()}; }}'
        result = run([args.nix, "--offline", "--store", "dummy://", "eval", "--read-only", "--impure", "--json", "--expr", expr], env=env, capture_output=True)
        evaluations[enabled] = json.loads(result.stdout)
    on, off = evaluations[True], evaluations[False]
    common = off["files"]
    assert {v["target"] for v in common.values()} == COMMON and len(common) == 3
    assert on["files"] == (common | {REL: {"target": REL, "force": False}}), "pilot must add only the non-forced StyLua target"
    assert on["tools"] == off["tools"]
    env["PATH"] = ":".join(str(Path(p) / "bin") for p in on["tools"]) + ":/usr/bin:/bin"
    for name in ("bash", "find", "readlink", "ln"):
        if not shutil.which(name, path=env["PATH"]):
            raise RuntimeError(f"cached tool unavailable: {name}")
    generated = {}
    for enabled, data in evaluations.items():
        for kind in ("check", "link"):
            text = data[kind]
            for helper in ("check-link-targets.sh",) if kind == "check" else ("link", "cleanup"):
                matches = re.findall(r"/nix/store/[a-z0-9]{32}-" + re.escape(helper) + r"(?=\s|$)", text)
                if len(set(matches)) != 1 or not Path(matches[0]).is_file():
                    raise RuntimeError(f"evaluated {helper} is not cached")
                original = Path(matches[0])
                if helper != "link":
                    contents = original.read_text()
                    old = "readlink -e /nix/store"
                    if contents.count(old) != 1:
                        raise RuntimeError("unexpected Home Manager store guard")
                    replacement = work / f'{"on" if enabled else "off"}-{helper}'
                    replacement.write_text(contents.replace(old, "readlink -e " + str(work / "store")))
                    text = text.replace(str(original), str(replacement))
            script = work / f'{"on" if enabled else "off"}-{kind}.sh'
            script.write_text(data["init"] + "\n" + text)
            generated[enabled, kind] = script
    env["CHEZMOI"] = args.chezmoi
    env["PILOT_WORK"] = str(work)
    run([shutil.which("bash", path=env["PATH"]), str(work / "fixtures/stylua-pilot/rehearse.sh")], env=env)
    print("PASS: bounded file-helper handoff, rerun and rollback; full generation not run")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--nixpkgs", required=True)
    parser.add_argument("--home-manager", required=True)
    parser.add_argument("--negative", action="store_true", help="change force only in the disposable fixture; the check must fail")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--nix", default=shutil.which("nix"))
    parser.add_argument("--chezmoi", default=shutil.which("chezmoi"))
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    if sys.platform != "darwin" or not args.nix or not args.chezmoi or not Path("/usr/bin/sandbox-exec").is_file():
        raise RuntimeError("requires Darwin, nix, chezmoi and sandbox-exec")
    lock = json.loads((ROOT / "flake.lock").read_text())["nodes"]
    args.nixpkgs = store_source(args.nix, args.nixpkgs, lock["nixpkgs"]["locked"]["narHash"])
    args.home_manager = store_source(args.nix, args.home_manager, lock["home-manager"]["locked"]["narHash"])
    with tempfile.TemporaryDirectory(prefix="stylua-pilot-", dir="/private/tmp") as folder:
        work = Path(folder)
        for name in ("config/migration", "fixtures/stylua-pilot", "scripts/stylua-pilot-check.py"):
            source, dest = ROOT / name, work / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, dest) if source.is_dir() else shutil.copy2(source, dest)
        for name in ("home", "tmp", "xdg"):
            (work / name).mkdir()
        if args.negative:
            path = work / "config/migration/stylua-pilot.nix"
            contents = path.read_text()
            if contents.count("force = false;") != 1:
                raise RuntimeError("cannot construct negative fixture")
            path.write_text(contents.replace("force = false;", "force = true;"))
        profile = work / "sandbox.sb"
        profile.write_text('(version 1)\n(allow default)\n(deny network*)\n(deny file-write*)\n'
                           '(allow file-write* (subpath (param "WORK")) (literal "/dev/null"))\n'
                           '(deny file-read* (subpath (param "REALHOME")))\n')
        env = {"HOME": str(work / "home"), "TMPDIR": str(work / "tmp"), "PATH": "/usr/bin:/bin", "LANG": "C"}
        cmd = ["/usr/bin/sandbox-exec", "-f", str(profile), "-D", f"WORK={work}", "-D", f"REALHOME={Path.home()}",
               sys.executable, str(work / "scripts/stylua-pilot-check.py"), "--worker", "--nixpkgs", args.nixpkgs,
               "--home-manager", args.home_manager, "--nix", args.nix, "--chezmoi", args.chezmoi]
        run(cmd, cwd=work, env=env)


if __name__ == "__main__":
    main()

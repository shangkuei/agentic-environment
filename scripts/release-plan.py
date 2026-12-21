#!/usr/bin/env python3
"""Render a release plan or three-way comparison from one explicit JSON document."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

SHA1 = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class ContractError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


def obj(value, fields, label):
    require(isinstance(value, dict) and set(value) == set(fields), "invalid " + label)
    return value


def text(value, label):
    require(isinstance(value, str) and bool(value), "invalid " + label)
    return value


def revision(value, pattern, label):
    require(isinstance(value, str) and pattern.fullmatch(value) is not None, "invalid " + label)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def validate(request, manifest):
    obj(request, ("operation", "target", "environmentRevision", "skill", "overrides", "observed", "upstream"), "request")
    require(request["operation"] in ("plan", "diff"), "invalid operation")
    revision(request["environmentRevision"], SHA1, "environment revision")
    obj(manifest, ("schemaVersion", "repositories", "lock", "skill", "targets", "capabilities", "ownership", "overrideAllowlist", "exceptions", "previousRelease", "desktop"), "manifest")
    require(type(manifest["schemaVersion"]) is int and manifest["schemaVersion"] == 1, "invalid schema version")
    repos = obj(manifest["repositories"], ("context", "skills"), "repositories")
    for name, value in repos.items():
        revision(value, SHA1, name + " revision")
    lock = obj(manifest["lock"], ("name", "sha256"), "lock")
    require(lock["name"] == "flake.lock", "invalid lock name")
    revision(lock["sha256"], SHA256, "lock digest")
    skill = obj(manifest["skill"], ("name", "blob"), "skill")
    require(skill["name"] == "prepare-pr", "invalid skill")
    revision(skill["blob"], SHA1, "skill blob")
    actual = obj(request["skill"], ("revision", "blob"), "skill input")
    require(actual["revision"] == repos["skills"] and actual["blob"] == skill["blob"], "skill mismatch")
    targets = manifest["targets"]
    require(isinstance(targets, dict) and bool(targets), "invalid targets")
    require(isinstance(request["target"], str) and request["target"] in targets, "unknown target")
    for name, target in targets.items():
        text(name, "target name")
        obj(target, ("inventoryId", "system", "role", "status"), "target")
        for value in target.values():
            text(value, "target value")
        require(target["status"] == "candidate", "invalid target status")
    require(isinstance(manifest["ownership"], list), "invalid ownership")
    ownership = {}
    for item in manifest["ownership"]:
        obj(item, ("destination", "owner", "disposition", "systems"), "ownership")
        require(isinstance(item["systems"], list) and bool(item["systems"]) and all(isinstance(v, str) and v for v in item["systems"]), "invalid ownership systems")
        destination = text(item["destination"], "destination")
        require(destination not in ownership, "duplicate ownership")
        text(item["owner"], "owner")
        require(item["disposition"] in ("write", "reserved"), "invalid ownership")
        ownership[destination] = item
    allowlist = manifest["overrideAllowlist"]
    require(isinstance(allowlist, dict), "invalid override allowlist")
    desktop = manifest["desktop"]
    require(isinstance(desktop, dict) and "common" in desktop, "invalid desktop")
    require(set(desktop) <= {"common", *targets}, "invalid desktop layers")
    for values in desktop.values():
        require(isinstance(values, dict), "invalid desktop layer")
        for key, value in values.items():
            text(key, "desktop key")
            require(type(value) in (bool, int, float, str), "invalid desktop value")
            if key in desktop["common"]:
                require(type(value) is type(desktop["common"][key]), "invalid desktop value")
    for key, allowed in allowlist.items():
        require(key.startswith("desktop:") and key[8:] in desktop["common"], "invalid override allowlist")
        original = desktop["common"][key[8:]]
        require(isinstance(allowed, list) and bool(allowed) and all(type(v) is type(original) for v in allowed), "invalid override allowlist")
    overrides = request["overrides"]
    require(isinstance(overrides, dict), "invalid overrides")
    for key, value in overrides.items():
        require(key in allowlist and any(type(value) is type(v) and value == v for v in allowlist[key]), "invalid override")
    capabilities = manifest["capabilities"]
    require(isinstance(capabilities, dict) and bool(capabilities), "invalid capabilities")
    for name, cap in capabilities.items():
        text(name, "capability")
        require(isinstance(cap, dict) and set(cap) in ({"version", "verification", "systems"}, {"version", "verification", "systems", "source", "sha256"}), "invalid capability")
        require(isinstance(cap["systems"], list) and bool(cap["systems"]) and all(isinstance(v, str) and v for v in cap["systems"]), "invalid capability systems")
        if cap["version"] is not None:
            text(cap["version"], "version")
        text(cap["verification"], "verification")
        if "source" in cap:
            text(cap["source"], "source")
            revision(cap["sha256"], SHA256, "artifact digest")
    require(capabilities.get("prepare-pr", {}).get("version") == repos["skills"], "skill mismatch")
    for section in ("observed", "upstream"):
        values = request[section]
        require(isinstance(values, dict) and set(values) == set(capabilities), "invalid " + section)
        require(all(v is None or isinstance(v, str) and v for v in values.values()), "invalid " + section)
    exceptions = manifest["exceptions"]
    require(isinstance(exceptions, list), "invalid exceptions")
    seen = set()
    for exception in exceptions:
        obj(exception, ("capability", "observed", "reason"), "exception")
        name = exception["capability"]
        require(name in capabilities and name not in seen, "invalid exception")
        text(exception["observed"], "exception observation")
        text(exception["reason"], "exception reason")
        seen.add(name)
    previous = manifest["previousRelease"]
    if previous is not None:
        revision(previous, SHA1, "previous release")
    return manifest, ownership


def upstream_status(approved, upstream):
    if approved is None:
        return "approved-unresolved"
    if upstream is None:
        return "unobserved"
    if upstream == approved:
        return "matches"
    version = re.compile(r"[0-9]+(?:\.[0-9]+)+\Z")
    if version.fullmatch(approved) and version.fullmatch(upstream):
        left = [part.lstrip("0") or "0" for part in approved.split(".")]
        right = [part.lstrip("0") or "0" for part in upstream.split(".")]
        size = max(len(left), len(right))
        left += ["0"] * (size - len(left))
        right += ["0"] * (size - len(right))
        for a, b in zip(left, right):
            if (len(a), a) != (len(b), b):
                return "newer" if (len(b), b) > (len(a), a) else "older"
        return "equivalent"
    return "different-unordered"


def render(request, manifest):
    manifest, ownership = validate(request, manifest)
    target = request["target"]
    result = {"schemaVersion": 1, "operation": request["operation"], "target": target,
              "repositories": {"environment": request["environmentRevision"], **manifest["repositories"]},
              "lock": manifest["lock"], "skill": manifest["skill"], "profile": manifest["targets"][target],
              "layers": ["common", "os:" + manifest["targets"][target]["system"],
                         "role:" + manifest["targets"][target]["role"], "host:" + manifest["targets"][target]["inventoryId"], "local-overrides"],
              "capabilities": {name: cap for name, cap in manifest["capabilities"].items()
                               if manifest["targets"][target]["system"] in cap["systems"]}, "overrides": request["overrides"],
              "exceptions": manifest["exceptions"], "previousRelease": manifest["previousRelease"],
              "writes": [ownership[k] for k in sorted(ownership) if ownership[k]["disposition"] == "write"
                         and manifest["targets"][target]["system"] in ownership[k]["systems"]],
              "reserved": [ownership[k] for k in sorted(ownership) if ownership[k]["disposition"] == "reserved"]}
    if target in manifest["desktop"]:
        desktop = {**manifest["desktop"]["common"], **manifest["desktop"][target]}
        for key, value in request["overrides"].items():
            desktop[key[8:]] = value
        result["desktop"] = desktop
    if request["operation"] == "diff":
        exceptions = {entry["capability"]: entry for entry in manifest["exceptions"]}
        diff = {}
        for name, cap in sorted(result["capabilities"].items()):
            installed, approved, upstream = request["observed"][name], cap["version"], request["upstream"][name]
            if installed is None:
                status = "unobserved"
            elif approved is None:
                status = "approved-unresolved"
            elif installed != approved:
                status = "approved-exception" if name in exceptions and exceptions[name]["observed"] == installed else "unexpected-drift"
            elif upstream is None:
                status = "upstream-unobserved"
            elif upstream != approved:
                status = "upstream-different"
            else:
                status = "matches"
            diff[name] = {"observed": installed, "approved": approved, "upstream": upstream, "status": status,
                          "upstreamStatus": upstream_status(approved, upstream)}
        result["diff"] = diff
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="path to this checkout's release manifest")
    args = parser.parse_args()
    try:
        root = Path(__file__).resolve().parent.parent
        expected = root / "config/release/manifest-v1.json"
        supplied = Path(os.path.abspath(args.manifest))
        require(supplied == expected, "invalid manifest path")
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        root_fd = os.open(root, flags)
        try:
            config_fd = os.open("config", flags, dir_fd=root_fd)
            try:
                release_fd = os.open("release", flags, dir_fd=config_fd)
                try:
                    fd = os.open("manifest-v1.json", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=release_fd)
                finally:
                    os.close(release_fd)
            finally:
                os.close(config_fd)
        finally:
            os.close(root_fd)
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            require(stat.S_ISREG(os.fstat(source.fileno()).st_mode), "invalid manifest file")
            raw_manifest = source.read(1024 * 1024 + 1)
        require(len(raw_manifest) <= 1024 * 1024, "manifest too large")
        manifest = json.loads(raw_manifest, object_pairs_hook=unique_pairs)
        raw = sys.stdin.read(1024 * 1024 + 1)
        require(len(raw) <= 1024 * 1024, "input too large")
        request = json.loads(raw, object_pairs_hook=unique_pairs)
        print(json.dumps(render(request, manifest), sort_keys=True, indent=2, ensure_ascii=True))
    except OSError:
        print("release-plan: invalid manifest file", file=sys.stderr)
        return 2
    except (ContractError, json.JSONDecodeError, TypeError) as exc:
        print("release-plan: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

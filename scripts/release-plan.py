#!/usr/bin/env python3
"""Render a release plan or three-way comparison from one explicit JSON document."""
import json
import re
import sys

SHA1 = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
OWNERS = {
    "home:shell": ("chezmoi", "reserved"),
    "home:ghostty-daily": ("chezmoi", "reserved"),
    "home:codex-private": ("local", "reserved"),
    "home:ghostty-validation": ("home-manager", "write"),
    "home:herdr-validation": ("home-manager", "write"),
    "system:desktop": ("nix-darwin", "write"),
    "home:herdr-baseline": ("home-manager", "write"),
    "home:herdr-programs": ("home-manager", "write"),
    "system:zlogin": ("nix-darwin", "write"),
    "system:homebrew-codex": ("nix-darwin", "write"),
    "system:codex-executable": ("homebrew", "reserved"),
    "home:managed-packages": ("home-manager", "write"),
    "system:nix-installer": ("nix-installer", "reserved"),
    "home:skills-daily": ("local", "reserved"),
    "system:herdr-app-core-lifecycle": ("vendor", "reserved"),
    "home:chezmoi-other-files": ("chezmoi", "reserved"),
    "home:vscode-settings-sync": ("existing-owner", "reserved"),
}
TARGETS = {
    "laptop": ("laptop-01", "aarch64-darwin", "reference"),
    "mac-studio": ("mac-studio-01", "aarch64-darwin", "reproduction"),
    "linux": ("unassigned", "x86_64-linux", "interactive"),
    "wsl": ("unassigned", "x86_64-linux", "interactive"),
}
OVERRIDES = {"desktop:dock.show-recents": (False, True)}
COMMON_DESKTOP = {"dock.show-recents": bool, "finder.FXPreferredViewStyle": str, "com.apple.dock:tilesize": float}
TRACKPAD_FIELDS = {"Clicking": int, "Dragging": int, "TrackpadRightClick": bool,
                   "TrackpadThreeFingerDrag": bool, "TrackpadThreeFingerTapGesture": int,
                   "FirstClickThreshold": int, "SecondClickThreshold": int}
LAPTOP_DESKTOP = {
    prefix + ":" + field: kind
    for prefix, fields in (("com.apple.AppleMultitouchTrackpad", TRACKPAD_FIELDS),
                           ("com.apple.driver.AppleBluetoothMultitouch.trackpad", {k: v for k, v in TRACKPAD_FIELDS.items() if k not in ("FirstClickThreshold", "SecondClickThreshold")}))
    for field, kind in fields.items()
}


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


def validate(request):
    obj(request, ("operation", "target", "environmentRevision", "skill", "overrides", "manifest", "observed", "upstream"), "request")
    require(request["operation"] in ("plan", "diff"), "invalid operation")
    revision(request["environmentRevision"], SHA1, "environment revision")
    manifest = obj(request["manifest"], ("schemaVersion", "repositories", "lock", "skill", "targets", "capabilities", "ownership", "overrideAllowlist", "exceptions", "previousRelease", "desktop"), "manifest")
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
    require(isinstance(targets, dict) and set(targets) == set(TARGETS), "invalid targets")
    require(request["target"] in targets, "unknown target")
    for name, target in targets.items():
        obj(target, ("inventoryId", "system", "role", "status"), "target")
        require((target["inventoryId"], target["system"], target["role"]) == TARGETS[name]
                and target["status"] == "candidate", "invalid target profile")
    require(isinstance(manifest["ownership"], list), "invalid ownership")
    ownership = {}
    for item in manifest["ownership"]:
        obj(item, ("destination", "owner", "disposition"), "ownership")
        destination = text(item["destination"], "destination")
        require(destination not in ownership, "duplicate ownership")
        require(destination in OWNERS and (item["owner"], item["disposition"]) == OWNERS[destination], "invalid ownership")
        ownership[destination] = item
    require(set(ownership) == set(OWNERS), "incomplete ownership")
    allowlist = manifest["overrideAllowlist"]
    require(isinstance(allowlist, dict) and set(allowlist) == set(OVERRIDES), "invalid override allowlist")
    for key, allowed in OVERRIDES.items():
        require(isinstance(allowlist[key], list) and allowlist[key] == list(allowed)
                and all(type(v) is bool for v in allowlist[key]), "invalid override allowlist")
    overrides = request["overrides"]
    require(isinstance(overrides, dict), "invalid overrides")
    for key, value in overrides.items():
        require(key in OVERRIDES and type(value) is bool and value in OVERRIDES[key], "invalid override")
    desktop = obj(manifest["desktop"], ("common", "laptop", "mac-studio"), "desktop")
    for layer, fields in (("common", COMMON_DESKTOP), ("laptop", LAPTOP_DESKTOP), ("mac-studio", {})):
        obj(desktop[layer], fields, "desktop " + layer)
        require(all(type(desktop[layer][key]) is kind for key, kind in fields.items()), "invalid desktop value")
    capabilities = manifest["capabilities"]
    require(isinstance(capabilities, dict) and bool(capabilities), "invalid capabilities")
    for name, cap in capabilities.items():
        text(name, "capability")
        require(isinstance(cap, dict) and set(cap) in ({"version", "verification", "systems"}, {"version", "verification", "systems", "source", "sha256"}), "invalid capability")
        require(cap["systems"] == ["aarch64-darwin"], "invalid capability systems")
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


def render(request):
    manifest, ownership = validate(request)
    target = request["target"]
    result = {"schemaVersion": 1, "operation": request["operation"], "target": target,
              "repositories": {"environment": request["environmentRevision"], **manifest["repositories"]},
              "lock": manifest["lock"], "skill": manifest["skill"], "profile": manifest["targets"][target],
              "layers": ["common", "os:" + manifest["targets"][target]["system"],
                         "role:" + manifest["targets"][target]["role"], "host:" + manifest["targets"][target]["inventoryId"], "local-overrides"],
              "capabilities": {name: cap for name, cap in manifest["capabilities"].items()
                               if manifest["targets"][target]["system"] in cap["systems"]}, "overrides": request["overrides"],
              "exceptions": manifest["exceptions"], "previousRelease": manifest["previousRelease"],
              "writes": [ownership[k] for k in sorted(ownership) if ownership[k]["disposition"] == "write"] if target in ("laptop", "mac-studio") else [],
              "reserved": [ownership[k] for k in sorted(ownership) if ownership[k]["disposition"] == "reserved"]}
    if target in ("laptop", "mac-studio"):
        desktop = {**manifest["desktop"]["common"], **manifest["desktop"][target]}
        if "desktop:dock.show-recents" in request["overrides"]:
            desktop["dock.show-recents"] = request["overrides"]["desktop:dock.show-recents"]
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
    try:
        raw = sys.stdin.read(1024 * 1024 + 1)
        require(len(raw) <= 1024 * 1024, "input too large")
        request = json.loads(raw, object_pairs_hook=unique_pairs)
        print(json.dumps(render(request), sort_keys=True, indent=2, ensure_ascii=True))
    except (ContractError, json.JSONDecodeError, TypeError) as exc:
        print("release-plan: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

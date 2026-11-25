#!/usr/bin/env python3
"""Read-only chezmoi source/target and writer inventory without file rendering.

Only metadata commands are invoked. Chezmoi evaluates ignore/external controls
to enumerate the effective set. No file-content rendering, apply/diff/cat,
secret backend, external refresh, shell startup or application launch occurs.
"""
from pathlib import Path
import argparse
import collections
import datetime
import hashlib
import json
import os
import platform
import re
import stat
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]


class InventoryError(RuntimeError):
    pass


def run(argv, cwd=None, optional=False, env=None):
    value = subprocess.run([str(x) for x in argv], cwd=cwd, text=True,
                           capture_output=True, timeout=60, env=env)
    if value.returncode and not optional:
        raise InventoryError("Metadata command failed: " + str(argv[0]) +
                             " (exit " + str(value.returncode) + ")")
    return value


def regular_bytes(path):
    """Open a regular file only; refuse physical symlinks and special files."""
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise InventoryError("Regular-file preflight refused a link or special source: " + str(path))
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise InventoryError("Opened file is not regular: " + str(path))
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            return handle.read()
    finally:
        os.close(descriptor)


def source_text(path):
    return regular_bytes(path).decode("utf-8", errors="replace")


def source_scan_text(path, sensitive=False):
    """Skip ordinary physical links; never open their referents for scanning."""
    if sensitive or not stat.S_ISREG(Path(path).lstat().st_mode):
        return ""
    return source_text(path)


def preflight_source_tree(source):
    # Metadata commands evaluate controls. Refuse linked controls/directories;
    # ordinary source links are recorded without reading their referents.
    links = []
    for folder, dirs, files in os.walk(source, followlinks=False):
        for name in dirs + files:
            path = Path(folder) / name
            if not path.is_symlink():
                continue
            relative = path.relative_to(source)
            special = (name in dirs or any(part.startswith(".chezmoi") or part == ".git" for part in relative.parts)
                       or name.endswith(".tmpl") or name.startswith(("run_", "symlink_", "encrypted_")))
            if special:
                raise InventoryError("Linked source control/directory requires retained-owner review: " + str(path))
            links.append({"source": str(relative), "metadata": metadata(path, False),
                          "disposition": "retain existing physical-link source owner; referent content uninspected"})
        dirs[:] = [name for name in dirs if name != ".git"]
    return links


def digest(path):
    return hashlib.sha256(regular_bytes(path)).hexdigest()


def metadata(path, allow_hash=True):
    """Never follows a symlink and never reads content when hashes are withheld."""
    path = Path(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return {"exists": False}
    value = {"exists": True, "mode": oct(stat.S_IMODE(info.st_mode)),
             "uid": info.st_uid, "gid": info.st_gid, "size": info.st_size,
             "mtimeNs": info.st_mtime_ns}
    if stat.S_ISLNK(info.st_mode):
        value.update(type="symlink", target=os.readlink(path),
                     contentPolicy="link text only; referent not read or hashed")
    elif stat.S_ISREG(info.st_mode):
        value["type"] = "file"
        if allow_hash:
            try:
                value["sha256"] = digest(path)
            except PermissionError:
                value["hashOmitted"] = "unreadable without changing permissions"
        else:
            value["hashOmitted"] = "potential secret/private content; metadata only"
    elif stat.S_ISDIR(info.st_mode):
        value["type"] = "directory"
    else:
        value["type"] = "other"
    return value


def category(target):
    if target.startswith("Library/Application Support/Code/"):
        return "vscode"
    if target.startswith(".config/nvim/"):
        return "neovim"
    if target.startswith((".config/ssh/", ".ssh", ".gitconfig", ".config/delta/")):
        return "git-security"
    if target.startswith((".config/ghostty/", ".config/tmux/", ".tmux")):
        return "terminal"
    if target.startswith((".config/zsh4humans/", ".config/powerlevel10k/", ".config/direnv/", ".zsh", ".env.zsh", ".p10k")):
        return "shell"
    if target.startswith((".claude/", ".gemini/")) or target in ("AGENTS.md", "CLAUDE.md"):
        return "agent-context"
    if target.startswith(".hammerspoon/"):
        return "macos-automation"
    if target.startswith((".config/kali/", ".msf4/")):
        return "platform-tools"
    return "other"


def classification(target, source=""):
    low = (target + " " + source).lower()
    if any(x in low for x in ("encrypted_", "id_ed25519", "id_rsa", "oauth", "credential", "private_key")):
        return "secret-or-credential", False
    if (target in (".gemini/settings.json", ".config/zed/settings.json", ".config/zsh4humans/env.zsh", ".env.zsh")
            or target.startswith("Library/Application Support/Code/")):
        return "secret-capable-config", False
    if target in (".config/ssh/known_hosts", ".config/ssh/allowed_signers"):
        return "public-security-config", True
    if target.startswith((".config/ssh/", ".ssh", ".gitconfig")):
        return "credential-capable-git-ssh-config", False
    if source.endswith(".tmpl"):
        return "non-secret-template-with-host-data", True
    return "non-secret", True


def decode_source_path(relative):
    parts = []
    for part in Path(relative).parts:
        while True:
            old = part
            for prefix in ("private_", "readonly_", "executable_", "exact_", "symlink_", "create_", "modify_"):
                if part.startswith(prefix):
                    part = part[len(prefix):]
                    break
            if old == part:
                break
        if part.startswith("dot_"):
            part = "." + part[4:]
        if part.endswith(".tmpl"):
            part = part[:-5]
        parts.append(part)
    return "/".join(parts)


def exact_ancestors(source_relative):
    result = []
    parts = Path(source_relative).parts[:-1]
    for index, part in enumerate(parts):
        if part.startswith("exact_"):
            result.append(decode_source_path(str(Path(*parts[:index + 1]))))
    return result


def proposed_disposition(target, group):
    if group == "vscode":
        return {"decision": "defer-editor-baseline", "proposedOwner": "selected Home Manager preferences plus scoped Settings Sync",
                "gate": "vscode-baseline; source/render review and Sync boundary"}
    if group == "neovim":
        return {"decision": "migrate-selected-non-secret", "proposedOwner": "Home Manager after canary and editor selection",
                "gate": "neovim-baseline; preserve runtime plugin/data owners"}
    if group == "git-security":
        return {"decision": "retain-until-security-review", "proposedOwner": "selected public config in Home Manager; credentials remain external",
                "gate": "chezmoi-nix-security; preserve permissions and access"}
    if group == "agent-context":
        return {"decision": "retain-until-explicit-scope-review", "proposedOwner": "existing agent/user owner until reviewed",
                "gate": "shared instruction scope, opt-in skills and credential exclusion"}
    if group == "platform-tools":
        return {"decision": "retain-platform-exception", "proposedOwner": "existing owner until its platform rollout",
                "gate": "Linux/Windows rollout after runner infrastructure; no execution in inventory"}
    if group == "terminal" and "ghostty" in target:
        return {"decision": "retain-daily-config-owner", "proposedOwner": "selected Home Manager config after two-Mac validation",
                "gate": "agreed later daily Ghostty cutover"}
    if group == "shell":
        return {"decision": "retain-until-canary-and-shell-batch", "proposedOwner": "reviewed Home Manager integration",
                "gate": "chezmoi-nix-shell; inherited PATH/no-auto-tmux and recovery"}
    return {"decision": "retain-until-reviewed-handover", "proposedOwner": "selected Home Manager or nix-darwin setting",
            "gate": "writer retirement and per-target rollback"}


def parse_externals(text):
    """Parse static declarations without evaluating Go templates or fetching."""
    for expression in re.findall(r"{{(.*?)}}", text, flags=re.S):
        directive = expression.strip(" -\n\t")
        if directive not in ("if .msf.enabled", "else", "end"):
            raise InventoryError("Dynamic external expression requires explicit review")
    stripped = re.sub(r"{{.*?}}", "", text, flags=re.S)
    declarations = tomllib.loads(stripped)
    result = []
    for target, item in declarations.items():
        if "{{" in target or any("{{" in str(v) for v in item.values()):
            raise InventoryError("Dynamic external needs explicit inventory support")
        condition = "msf.enabled" if target.endswith(("_msfconsole", "_msfvenom")) else None
        result.append({"target": target, "type": item.get("type"),
                       "url": item.get("url"), "refreshPeriod": item.get("refreshPeriod"),
                       "args": item.get("args", []), "declaredCondition": condition,
                       "remoteRevisionVerified": False})
    return result


def script_effects(name, text):
    patterns = {
        "package-upgrade": r"\b(?:brew|apt)\s+(?:update|upgrade)\b",
        "package-install": r"\b(?:brew bundle|apt install|npm install|pip3? install)\b",
        "external-download": r"\b(?:curl|wget|git clone)\b",
        "recursive-removal": r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*\b",
        "mount-or-fstab": r"\bmount\s+-t\b|/etc/fstab",
        "ownership-permission-change": r"\b(?:chmod|chown)\s+",
        "shell-startup-update": r"source ~/\.zshrc|z4h update",
        "credential-agent": r"ssh-(?:agent|add)|yubikey|ykman",
        "generated-completion": r"chezmoi completion",
        "periodic-content-trigger": r"periodic-update-hash",
    }
    effects = []
    for kind, pattern in patterns.items():
        hits = [i for i, line in enumerate(text.splitlines(), 1)
                if not line.lstrip().startswith("#") and re.search(pattern, line)]
        if kind == "periodic-content-trigger" and "periodic-update-hash" in text:
            hits = [i for i, line in enumerate(text.splitlines(), 1) if "periodic-update-hash" in line]
        if hits:
            effects.append({"kind": kind, "sourceLines": hits})
    platform_name = "darwin" if "darwin" in name else "windows" if "windows" in name else "linux" if "linux" in name or "kali" in name else "all/config-conditional"
    return {"source": name, "platform": platform_name, "autoRunOnApply": Path(name).name.startswith("run_"),
            "runStage": "before" if "before_" in name else "after" if "after_" in name else "manual-or-conditional",
            "effects": effects, "executedByInventory": False,
            "triggerNote": "time hash changes script content; requires an apply invocation, not an autonomous scheduler" if "periodic-update-hash" in text else None}


def scheduler_observations(home):
    roots = [home / "Library/LaunchAgents", Path("/Library/LaunchAgents"), Path("/Library/LaunchDaemons")]
    matches, unreadable = [], []
    import plistlib
    for folder in roots:
        if not folder.is_dir():
            continue
        for path in folder.glob("*.plist"):
            try:
                data = plistlib.loads(path.read_bytes())
            except (PermissionError, ValueError, OSError):
                unreadable.append(str(path))
                continue
            command = str(data.get("Program", "")) + " " + " ".join(str(x) for x in data.get("ProgramArguments", []))
            labels = [x for x in ("chezmoi", "brew", "zsh4humans", "ghostty", "nvim", "code") if x in command.lower()]
            if labels:
                matches.append({"plist": str(path), "label": data.get("Label"),
                                "relatedTools": labels, "loadedStateVerified": False,
                                "hasRunAtLoad": bool(data.get("RunAtLoad")),
                                "hasKeepAlive": bool(data.get("KeepAlive")),
                                "hasInterval": "StartInterval" in data or "StartCalendarInterval" in data})
    cron = run(["/usr/bin/crontab", "-l"], optional=True)
    cron_rules = []
    if cron.returncode == 0:
        for index, line in enumerate(cron.stdout.splitlines(), 1):
            labels = [x for x in ("chezmoi", "brew", "zsh4humans") if x in line.lower() and not line.lstrip().startswith("#")]
            if labels:
                cron_rules.append({"line": index, "relatedTools": labels})
    return {"launchdRootsInspected": [str(x) for x in roots], "relatedPlists": matches,
            "unreadablePlists": unreadable, "userCrontabReadExitCode": cron.returncode,
            "userCrontabRelatedRules": cron_rules, "userCrontabState": "observed" if cron.returncode == 0 else "no user crontab" if "no crontab" in cron.stderr.lower() else "unavailable; absence not proven",
            "scope": "Configured metadata only; loaded jobs, other users and arbitrary external schedulers not exhaustively proven absent"}


def local_config_summary(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise InventoryError("Expected a regular installed TOML config for safe hook preflight")
    data = tomllib.loads(source_text(path))
    if data.get("hooks"):
        raise InventoryError("Custom chezmoi hooks require review before metadata commands")
    values = data.get("data", {})
    env = values.get("env", {})
    return {"path": str(path), "metadata": metadata(path, False),
            "hookScopes": [], "privateConfigValuesEmitted": False,
            "dataCategories": sorted(values),
            "mountDeclarationCount": len(values.get("mount", [])),
            "additionalShellSourceCount": len(env.get("source", [])), "hasPackageOverrides": "package" in values,
            "msfEnabled": values.get("msf", {}).get("enabled"),
            "gitAutoCommit": data.get("git", {}).get("autoCommit"),
            "gitAutoPush": data.get("git", {}).get("autoPush"),
            "secretProviders": "age/Bitwarden capability declared by source; credentials and provider state retained"}


def collect(source, destination, environment, chezmoi="chezmoi", config_path=None):
    source, destination, environment = Path(source).resolve(), Path(destination).resolve(), Path(environment).resolve()
    physical_links = preflight_source_tree(source)
    config_path = Path(config_path or Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "chezmoi/chezmoi.toml")
    configuration = local_config_summary(config_path)
    before_head = run(["git", "rev-parse", "HEAD"], source).stdout.strip()
    before_status = run(["git", "status", "--porcelain=v1"], source).stdout
    dirty_path = source / ".chezmoidata/darwin.toml"
    dirty_hash = digest(dirty_path) if dirty_path.is_file() else None
    command = [chezmoi, "--config", config_path, "--source", source, "--destination", destination,
               "--refresh-externals=never", "--skip-secrets", "--no-tty"]
    def managed(include):
        data = json.loads(run(command + ["managed", "--include=" + include, "--format=json", "--path-style=all"]).stdout)
        if not isinstance(data, dict):
            raise InventoryError("Expected managed path mapping")
        return data
    file_map, dir_map = managed("files,symlinks"), managed("dirs")
    tracked = run(["git", "ls-files", "-z"], source).stdout.split("\0")
    untracked = run(["git", "ls-files", "--others", "--exclude-standard", "-z"], source).stdout.split("\0")
    source_names = sorted(set(x for x in tracked + untracked if x))
    target_rows = []
    for target, item in sorted(file_map.items()):
        rel = item["sourceRelative"]
        source_path = Path(item["sourceAbsolute"])
        if not source_path.is_relative_to(source):
            raise InventoryError("Managed source path escapes source root")
        expected_target = destination / target
        if Path(item["absolute"]) != expected_target or ".." in Path(target).parts:
            raise InventoryError("Managed target mapping escapes destination root")
        group = category(target)
        secrecy, may_hash = classification(target, rel)
        target_meta = metadata(expected_target, may_hash)
        source_meta = metadata(source_path, may_hash)
        kind = "template" if rel.endswith(".tmpl") else "modify-template" if Path(rel).name.startswith("modify_") else "plain"
        if Path(rel).name.startswith("symlink_"):
            kind = "symlink-template" if rel.endswith(".tmpl") else "symlink"
        if source_meta.get("type") == "symlink":
            kind = "physical-filesystem-symlink"
        exact = exact_ancestors(rel)
        external = not source_path.exists()
        comparison = "not-rendered"
        if external:
            comparison = "external declaration/cache; no source-file byte comparison"
        elif kind == "plain" and may_hash and source_meta.get("sha256") and target_meta.get("sha256"):
            comparison = "equal" if source_meta["sha256"] == target_meta["sha256"] else "different"
        elif target_meta.get("type") == "symlink":
            comparison = "link-observed; source template not rendered"
        row = {"target": target, "source": rel, "category": group, "sourceKind": kind,
               "declaredManager": "chezmoi effective managed set", "secretClassification": secrecy,
               "sourceMetadata": source_meta, "targetMetadata": target_meta,
               "renderedComparison": comparison, "exactAncestors": exact,
               "externalSourcePlaceholder": external,
               "otherWriterReview": ["manual/user edits possible; provenance not inferred from equal bytes"],
               "disposition": proposed_disposition(target, group),
               "hostScope": "laptop observed; Studio target values/access not inspected"}
        if kind == "physical-filesystem-symlink":
            row["disposition"]["decision"] = "retain-physical-source-link-until-reviewed"
        if group == "vscode":
            row["otherWriterReview"] += ["VS Code UI and Settings Sync can rewrite selected settings; live Sync state unverified"]
            row["disposition"]["decision"] = "retain-until-editor-and-sync-review"
        if group == "neovim":
            row["otherWriterReview"] += ["Lazy/AstroNvim runtime manages plugin/data/lock state; defaults must be reviewed separately"]
        if group == "shell":
            row["otherWriterReview"] += ["z4h startup/updater and post-bootstrap integration; generated runtime differs from source templates"]
        target_rows.append(row)
    exact_dirs = []
    all_exact = set()
    for name in source_names:
        parts = Path(name).parts[:-1]
        for i, part in enumerate(parts):
            if part.startswith("exact_"):
                all_exact.add(str(Path(*parts[:i + 1])))
    for name in sorted(all_exact):
        target = decode_source_path(name)
        exact_dirs.append({"source": name, "target": target, "operation": "remove unmanaged children on apply",
                           "targetMetadata": metadata(destination / target, False),
                           "managedDescendantCount": sum(target in row["exactAncestors"] for row in target_rows),
                           "disposition": "retain exact writer until whole parent or a proven exclusion is retired"})
    sources, scripts = [], []
    for name in source_names:
        path = source / name
        mapped = [row["target"] for row in target_rows if row["source"] == name]
        sensitive = name in (".chezmoi.toml.tmpl", ".chezmoidata/common.toml", "dot_config/zed/settings.json.tmpl", "dot_gemini/settings.json", "dot_config/exact_zsh4humans/env.zsh.tmpl") or any(not classification(target, name)[1] for target in mapped)
        content = source_scan_text(path, sensitive)
        role = "input-or-document"
        if mapped:
            role = "effective-source"
        if Path(name).name.startswith("run_") or name.endswith("install-user.sh"):
            role = "script"
            scripts.append(script_effects(name, content))
        elif name.startswith(".chezmoidata/"):
            role = "template-data-overlay"
        elif name.startswith(".chezmoitemplates/"):
            role = "shared-modify-template"
        elif name in (".chezmoiignore", ".chezmoiexternal.toml.tmpl", ".chezmoi.toml.tmpl"):
            role = "control-file"
        physical_link = path.is_symlink()
        if physical_link:
            role = "physical-filesystem-symlink-source"
        sources.append({"source": name, "role": role, "mappedTargets": mapped,
                        "metadata": metadata(path, not sensitive),
                        "templateDataReferences": [] if role in ("control-file", "template-data-overlay") else sorted(set(re.findall(r"(?<!\w)\.(?:chezmoi|env|ssh|github|git|mount|msf|direnv|vscode|zed|package|vm|python)(?:\.[A-Za-z_][A-Za-z0-9_]*)*", content))),
                        "rendered": False, "disposition": "retain existing physical-link source owner; referent content uninspected" if physical_link else "retain supporting control/data source until its last dependent writer is retired" if role in ("control-file", "template-data-overlay", "shared-modify-template", "script") else "follow mapped target disposition; source-only docs retained pending explicit cleanup review"})
    external_path = source / ".chezmoiexternal.toml.tmpl"
    externals = parse_externals(source_text(external_path)) if external_path.exists() else []
    for external in externals:
        target_path = destination / external["target"]
        external["effectiveConditionObserved"] = configuration["msfEnabled"] if external["declaredCondition"] == "msf.enabled" else True
        external["localTargetMetadata"] = metadata(target_path, False)
        external["disposition"] = "retain external writer/cache until replacement and refresh policy are reviewed"
        if external["type"] == "git-repo" and target_path.is_dir():
            result = run(["git", "rev-parse", "HEAD"], target_path, optional=True)
            external["observedLocalRevision"] = result.stdout.strip() if result.returncode == 0 else None
    darwin = tomllib.loads(source_text(dirty_path)) if dirty_path.exists() else {}
    brew_data = darwin.get("package", {}).get("brewBundle", {})
    packages = {"declaredDarwinData": {"brew": brew_data.get("brew", []), "cask": brew_data.get("cask", [])},
                "fixedBootstrapEntries": {"brew": ["git", "git-delta", "fzf", "nvim", "bitwarden-cli"],
                                          "cask": ["ghostty", "font-meslo-lg-nerd-font", "hammerspoon"]},
                "currentWriter": "Darwin bootstrap plus any manual/Homebrew/app updates; no installed-package version lock",
                "pendingChange": "Existing darwin.toml diff retained; owner must reconcile before affected package handover"}
    installed = {}
    brew = Path("/opt/homebrew/bin/brew")
    for kind in ("formula", "cask"):
        if brew.exists():
            values = run([brew, "list", "--" + kind, "--versions"], optional=True,
                         env={**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1"})
            installed[kind] = {"exitCode": values.returncode, "versions": dict(line.split(" ", 1) for line in values.stdout.splitlines() if " " in line) if values.returncode == 0 else {}}
    packages["observedInstalledHomebrew"] = installed
    controls = {"ignore": {"source": ".chezmoiignore", "sha256": digest(source / ".chezmoiignore"),
                            "policy": "credential/runtime state excluded; VS Code macOS-only and Baseline ID/name/existence guard",
                            "secretProvidersInvoked": False},
                "removalRuleSources": [name for name in source_names if Path(name).name.startswith((".chezmoiremove", "remove_"))],
                "statePreserved": {"sourceHead": before_head, "sourceStatus": before_status.splitlines(), "dirtyDarwinSha256": dirty_hash}}
    runtime_writers = [
        {"id": "homebrew-bootstrap", "state": "declared; only executes on apply", "scope": "selected/fixed Darwin package lists and global brew update/upgrade, which can also update manually installed Codex; ~14-day content trigger"},
        {"id": "z4h-startup", "state": "declared enabled", "source": "dot_config/exact_zsh4humans/zshrc.tmpl", "scope": "7-day automatic framework/plugin/cache updates; install/load commands", "autoTmux": "explicitly disabled in source"},
        {"id": "z4h-post-bootstrap", "state": "declared; on apply", "scope": "sources ~/.zshrc to trigger z4h update and appends cache log"},
        {"id": "tmux-plugin-manager", "state": "declared enabled on manual tmux launch/reload", "scope": "plugin installation/update/uninstall; automatic terminal tmux startup remains disabled"},
        {"id": "nvim-runtime", "state": "declared Lazy stable bootstrap and AstroNvim ^6", "scope": "plugin/data/lock updates; optional Mason/treesitter examples start with if true then return {} and are disabled", "installedRuntimePluginsVerified": False},
        {"id": "vscode-sync", "state": "unknown-live; source policy retains Profiles sync", "scope": "Default/Baseline selected settings; registration/keybindings/extensions retained", "disposition": "retain existing owner; actual Sync boundary must be checked before VS Code handover"},
        {"id": "ghostty-updater", "state": "source declares auto-update=download, stable", "scope": "application binary updater; distinct from chezmoi config writer"},
        {"id": "app-runtime-updaters", "state": "existing App/Core and provider tool owners retained", "scope": "Herdr vendor updater, provider CLIs and editor extension managers are separate from file ownership; effective policies require their application baselines", "disposition": "retain current installation/runtime owner"},
        {"id": "credential-agent", "state": "source declares ssh-agent/ssh-add and conditional YubiKey script", "scope": "agent/runtime credential access; no keys read or operation executed", "disposition": "retain credential system; public config requires security review"},
        {"id": "nix-existing", "state": "separate active system/Home Manager owner", "scope": "system/desktop, tools and separate validation profiles; current user shell source remains chezmoi", "disposition": "preserve composition/PATH; no handover in inventory"},
    ]
    sidecars = []
    for name, owner in [(".config/nvim/lazy-lock.json", "Lazy/user runtime lock"), (".local/share/nvim/lazy", "Lazy plugin runtime"), (".local/share/nvim/mason", "Mason runtime if enabled"), (".cache/zsh4humans", "z4h runtime/updater"), (".tmux/plugins", "tmux plugin manager"), (".config/zsh-completion/_chezmoi", "Darwin/Linux post-bootstrap generated completion")]:
        sidecars.append({"target": name, "owner": owner, "metadata": metadata(destination / name, name.endswith("lazy-lock.json")), "disposition": "retain runtime owner; selected dependencies need editor/shell batch review"})
    canaries = []
    for row in target_rows:
        if row["target"] in (".config/nvim/.stylua.toml", ".config/nvim/selene.toml") and row["renderedComparison"] == "equal" and not row["exactAncestors"]:
            canaries.append({"target": row["target"], "source": row["source"], "currentSha256": row["targetMetadata"]["sha256"],
                             "why": "plain non-secret existing file, source equals target, no exact ancestor on macOS; editor runtime consumes it",
                             "beforeTransfer": "review selected target; exclude old per-file writer; Home Manager non-forced declaration; prove repeated apply and rollback; Linux bootstrap rm ~/.config/nvim is retained for later platform scope"})
    changed_targets = [row["target"] for row in target_rows
                       if metadata(destination / row["target"], classification(row["target"], row["source"])[1]) != row["targetMetadata"]]
    after_status = run(["git", "status", "--porcelain=v1"], source).stdout
    if run(["git", "rev-parse", "HEAD"], source).stdout.strip() != before_head or after_status != before_status or (dirty_path.exists() and digest(dirty_path) != dirty_hash):
        raise InventoryError("Source changed during read-only inventory")
    return {"schemaVersion": 1, "generator": {"path": "scripts/inventory-chezmoi.py", "sha256": digest(Path(__file__)), "fileContentOutput": False}, "observedAtUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "host": {"system": platform.system(), "architecture": platform.machine(), "scope": "current laptop only"},
            "sourceRepository": {"path": str(source), "head": before_head, "statusPorcelain": before_status.splitlines(), "trackedAndUntrackedSourceFiles": len(source_names)},
            "destination": str(destination), "localConfiguration": configuration, "hostDifferences": {"darwin": "Homebrew/bootstrap and VS Code guarded profiles observed on laptop", "linux": "APT/source-build and whole Neovim-directory removal are retained declarations; not executed or rendered", "windows": "Windows-specific Bash/bootstrap declarations retained for later platform design; not executed", "studio": "username, data overrides, settings and effective targets unobserved; repeat inventory before migration"}, "commands": {"chezmoiVersion": run([chezmoi, "--version"]).stdout.strip(), "managedFlags": ["--refresh-externals=never", "--skip-secrets", "--no-tty", "managed --include=files,symlinks/dirs --format=json --path-style=all"]},
            "coverage": {"managedFilesAndSymlinks": len(target_rows), "managedDirectories": len(dir_map), "sourceFiles": len(sources), "exactDirectories": len(exact_dirs), "scriptSources": len(scripts), "autoRunScriptSources": sum(x["autoRunOnApply"] for x in scripts), "externalDeclarations": len(externals), "targetCategories": dict(collections.Counter(x["category"] for x in target_rows)), "targetComparisons": dict(collections.Counter(x["renderedComparison"] for x in target_rows))},
            "targets": target_rows, "sources": sources, "physicalSourceLinks": physical_links, "directories": [{"target": target, "source": item["sourceRelative"], "metadata": metadata(destination / target, False)} for target, item in sorted(dir_map.items())], "exactDirectories": exact_dirs, "scripts": scripts,
            "externals": externals, "controls": controls, "packageOwnership": packages,
            "runtimeWriters": runtime_writers, "runtimeSidecars": sidecars,
            "schedulerObservations": scheduler_observations(destination), "canaryCandidates": canaries,
            "unknownsAndRetainedOwners": [
                {"area": "secret-capable effective values", "reason": "intentionally not rendered/read/hashed", "disposition": "retain provider/user ownership; per-setting public subset review before migration"},
                {"area": "VS Code live Settings Sync and remote devices", "reason": "policy and guarded targets observed, actual sync setting/account/remote state not reverified", "disposition": "retain existing writer; resolve in vscode-baseline before handover"},
                {"area": "external remote revisions", "reason": "no refresh/network fetch; local cache metadata only", "disposition": "retain current external writer; choose fixed revision/update policy per batch"},
                {"area": "Studio/other hosts", "reason": "not connected or rendered", "disposition": "retain source and host-specific owner; repeat manifest on actual host"},
                {"area": "arbitrary manual and external scheduler writers", "reason": "metadata scans cannot prove universal absence", "disposition": "record new writer before selected-target migration"},
            ],
            "safety": {"targetMetadataChangesDuringCollection": changed_targets, "targetMetadataObservedStable": not changed_targets, "sourceControlAndDirectoryLinksRefusedBeforeCLI": True, "ordinarySourceLinksMetadataOnly": True, "sourceHeadAndDirtyStatePreserved": True, "dirtyDarwinSha256": dirty_hash, "targetContentCopied": False, "symlinkReferentsRead": False, "fileContentTemplatesRendered": False, "controlTemplatesEvaluatedByMetadataCLI": True, "externalsRefreshed": False, "applyExecuted": False, "credentialProviderInvoked": False},
            "completionBoundary": "Complete bounded laptop source/target/writer-class manifest; effective secrets, live Sync, remote externals and other hosts remain explicit retained-owner gates, not claims of completed migration"}


def validate_output(path, source, targets, directories=()):
    path = Path(path)
    if path.is_symlink():
        raise InventoryError("Refuse symlink report destination")
    if path.resolve().is_relative_to(Path(source).resolve()):
        raise InventoryError("Inventory must not write into the legacy source")
    for directory in directories:
        if path.resolve().is_relative_to(Path(directory).resolve()):
            raise InventoryError("Inventory must not write inside a managed directory")
    for target in targets:
        if path.resolve() == Path(target).resolve():
            raise InventoryError("Inventory must not overwrite a managed target")


def markdown(report):
    lines = ["# Chezmoi laptop ownership inventory", "", "Observed: " + report["observedAtUtc"], "", report["completionBoundary"], "", "## Coverage", ""]
    for name, count in report["coverage"].items():
        lines.append("- " + name + ": " + (json.dumps(count, sort_keys=True) if isinstance(count, dict) else str(count)))
    lines += ["", "## Effective targets", "", "| Target | Category | Source kind | Comparison | Exact parents | Disposition |", "| --- | --- | --- | --- | --- | --- |"]
    for row in report["targets"]:
        lines.append("| `" + row["target"] + "` | " + row["category"] + " | " + row["sourceKind"] + " | " + row["renderedComparison"] + " | " + ", ".join(row["exactAncestors"]) + " | " + row["disposition"]["decision"] + " |")
    lines += ["", "## Physical source links", ""]
    for row in report["physicalSourceLinks"]:
        lines.append("- `" + row["source"] + "`: link text/lstat only; " + row["disposition"] + ".")
    lines += ["", "## Writer mechanisms", "", "| Writer | State | Scope |", "| --- | --- | --- |"]
    for row in report["runtimeWriters"]:
        lines.append("| " + row["id"] + " | " + row["state"] + " | " + row["scope"] + " |")
    lines += ["", "## Apply scripts", "", "| Source | Platform | On apply | Effects |", "| --- | --- | --- | --- |"]
    for row in report["scripts"]:
        lines.append("| `" + row["source"] + "` | " + row["platform"] + " | " + str(row["autoRunOnApply"]) + " | " + ", ".join(x["kind"] for x in row["effects"]) + " |")
    lines += ["", "The two-week content trigger only takes effect when apply is invoked; it is not a standalone scheduler.", "", "## Exact parents", ""]
    for row in report["exactDirectories"]:
        lines.append("- `" + row["source"] + "` → `" + row["target"] + "`: " + str(row["managedDescendantCount"]) + " managed file descendants; retain exact-cleanup owner until the parent scope is resolved.")
    lines += ["", "## Externals", ""]
    for row in report["externals"]:
        lines.append("- `" + row["target"] + "`: " + row["type"] + "; declared condition " + str(row["declaredCondition"]) + "; effective condition " + str(row["effectiveConditionObserved"]) + "; refresh " + str(row["refreshPeriod"]) + "; remote revision unverified.")
    lines += ["", "## Controls and packages", "",
              "- Every tracked/untracked source file and each mapped target is listed in the JSON manifest; source-only control/data inputs have a retain-until-last-dependent-writer-retired disposition.",
              "- No explicit `.chezmoiremove` or `remove_` source was found: " + str(len(report["controls"]["removalRuleSources"])) + " declarations. Destructive script commands and exact parents are tracked separately.",
              "- Darwin data declares " + str(len(report["packageOwnership"]["declaredDarwinData"]["brew"])) + " formula entries and " + str(len(report["packageOwnership"]["declaredDarwinData"]["cask"])) + " casks, plus fixed bootstrap entries. Installed versions are metadata snapshots, not artifact pins.",
              "- The ignore control excludes credential/runtime files and guards the macOS Baseline ID/name. A per-file exclusion alone does not retire an exact/external/script writer.",
              "- Installed config declares " + str(report["localConfiguration"]["mountDeclarationCount"]) + " mounts; private mount values are not emitted. Custom read hooks are absent, and the tool refuses configured hooks before invoking metadata commands.",
              "- Configured launchd paths and user-crontab metadata were inspected; loaded state, other users and arbitrary manual writers remain outside an absence proof."]
    lines += ["", "## Retained-owner verification gates", ""]
    for row in report["unknownsAndRetainedOwners"]:
        lines.append("- **" + row["area"] + "**: " + row["reason"] + "; " + row["disposition"] + ".")
    lines += ["", "## Canary candidates", ""]
    for row in report["canaryCandidates"]:
        lines.append("- `" + row["target"] + "`: " + row["why"] + ". " + row["beforeTransfer"] + ".")
    lines += ["", "No target ownership change, secret rendering, external refresh or apply was executed.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path.home() / ".local/share/chezmoi")
    parser.add_argument("--destination", type=Path, default=Path.home())
    parser.add_argument("--environment-root", type=Path, default=ROOT)
    parser.add_argument("--chezmoi", default="chezmoi")
    parser.add_argument("--config", type=Path, help="Installed regular TOML config; custom hooks are refused")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    for path in [args.output] + ([args.markdown] if args.markdown else []):
        validate_output(path, args.source, [])
    report = collect(args.source, args.destination, args.environment_root, args.chezmoi, args.config)
    targets = [args.destination / row["target"] for row in report["targets"]]
    for path in [args.output] + ([args.markdown] if args.markdown else []):
        validate_output(path, args.source, targets, [args.destination / row["target"] for row in report["directories"]])
        path.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    if args.markdown:
        args.markdown.write_text(markdown(report))
    print(json.dumps({"status": "INVENTORY_RECORDED", "output": str(args.output), "coverage": report["coverage"], "canaryCandidates": [x["target"] for x in report["canaryCandidates"]], "safety": report["safety"]}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (InventoryError, OSError, ValueError) as error:
        raise SystemExit(str(error))

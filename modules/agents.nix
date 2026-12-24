{ config, lib, pkgs, host, ... }:
let
  # Ignored, per-host settings and hook files (see config/agents/README.md), read at activation.
  localDir = "${host.checkout}/config/agents/local";
  # engineering-skills checkout, kept at its original folder name; links point into it so skill
  # edits apply without a switch.
  skillsRoot = host.skillsCheckout;
  # agents-sync.py reads {{vault:...}} placeholders through vault_items.py and AGENT_PREFERENCES
  # from config/local.env through local-settings.py.
  agentsSync = lib.fileset.toSource {
    root = ../scripts;
    fileset = lib.fileset.unions [ ../scripts/agents-sync.py ../scripts/local-settings.py ../scripts/vault_items.py ];
  };
  orcaSettings = lib.fileset.toSource { root = ../scripts; fileset = ../scripts/orca-settings.py; };
  # Orca projects' shared orca.yaml calls `orca-workspace-setup`, so the command name, not a
  # checkout path, is what every machine has to agree on.
  orcaWorkspaceSetup = let
    src = lib.fileset.toSource {
      root = ../scripts;
      fileset = lib.fileset.unions [ ../scripts/orca-workspace-setup.py ../scripts/scoped_agent_guard.py ];
    };
  in pkgs.writeShellScriptBin "orca-workspace-setup" ''
    exec ${pkgs.python3}/bin/python3 -B ${src}/orca-workspace-setup.py "$@"
  '';

  agents = [ "accessibility-auditor" "code-reviewer" "security-auditor" "test-engineer" "web-performance-auditor" ];
  skills = [
    "accessibility-engineering" "api-and-interface-design" "browser-testing-with-devtools" "build"
    "ci-cd-and-automation" "code-review-and-quality" "code-simplification" "constraint-driven-development"
    "constraints" "context-engineering" "debugging-and-error-recovery" "deprecation-and-migration"
    "documentation-and-adrs" "doubt-driven-development" "enforce-rules-with-hooks" "frontend-ui-engineering"
    "git-workflow-and-versioning" "idea-refine" "incremental-implementation" "interview-me" "launch"
    "observability-and-instrumentation" "performance-optimization" "plan" "planning-and-task-breakdown"
    "pr-review-and-merge-policy" "prepare-pr" "review" "security-and-hardening" "setup-auto-merge" "shipping-and-launch"
    "skill-port" "source-driven-development" "spec" "spec-driven-development" "test"
    "test-driven-development" "using-agent-skills"
  ];

  link = path: { source = config.lib.file.mkOutOfStoreSymlink "${skillsRoot}/${path}"; };
  # Individual entries only: Orca and other apps keep adding their own skills beside these.
  # Codex reads ~/.agents/skills; Claude Code reads ~/.claude/skills.
  skillLinks = dir: lib.listToAttrs (map (name: lib.nameValuePair "${dir}/${name}" (link "skills/${name}")) skills);
in {
  home.packages = [ orcaWorkspaceSetup ];

  home.file =
    lib.listToAttrs (map (name: lib.nameValuePair ".claude/agents/${name}.md" (link "agents/${name}.md")) agents)
    // skillLinks ".agents/skills"
    // skillLinks ".claude/skills";

  # Instructions, settings and hooks are guarded copies, not links: apps rewrite them. A changed
  # file is written only after the owner's decision in `just agents-review`.
  # After localSettings, so AGENT_PREFERENCES refreshed from Vaultwarden applies in the same switch.
  home.activation.agentFiles = lib.hm.dag.entryAfter [ "writeBoundary" "localSettings" ] ''
    run ${pkgs.python3}/bin/python3 -B ${agentsSync}/agents-sync.py apply --profile ${lib.escapeShellArg host.name} \
      --config ${../config/agents} --local ${lib.escapeShellArg localDir} --rbw ${pkgs.rbw}/bin/rbw \
      --env ${lib.escapeShellArg "${host.checkout}/config/local.env"}
  '';

  # Orca has no settings CLI, so activation only reports differences; `just orca-review` settles them.
  home.activation.orcaSettings = lib.hm.dag.entryAfter [ "agentFiles" ] ''
    run ${pkgs.python3}/bin/python3 -B ${orcaSettings}/orca-settings.py apply --profile ${lib.escapeShellArg host.name} \
      --saved ${../config/orca} || true
  '';
}

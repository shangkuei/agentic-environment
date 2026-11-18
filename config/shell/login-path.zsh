# Staged migration bridge: preserve the current user's command precedence while
# restoring managed commands after a legacy user rc replaces PATH.
for agentic_path in "$HOME/.nix-profile/bin" "/etc/profiles/per-user/$USER/bin" /run/current-system/sw/bin /nix/var/nix/profiles/default/bin; do
  case ":$PATH:" in
    *":$agentic_path:"*) ;;
    *) if [ -d "$agentic_path" ]; then PATH="$PATH:$agentic_path"; fi ;;
  esac
done
unset agentic_path
export PATH

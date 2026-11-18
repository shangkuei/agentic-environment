#!/usr/bin/env bash
# User bootstrap only. The planning source checkout owns the executable and auth.
set -euo pipefail
usage() { printf 'Usage: %s <planning-source-checkout>\n' "${0##*/}"; }
if (( $# != 1 )); then usage >&2; exit 2; fi
if [[ "$1" == --help ]]; then usage; exit 0; fi
SOURCE_CHECKOUT=$(cd -- "$1" && pwd -P)
CLI_SOURCE="$SOURCE_CHECKOUT/cli/plan.mjs"
[[ -f "$CLI_SOURCE" && -x "$CLI_SOURCE" ]] || { printf 'Expected an executable cli/plan.mjs in %s\n' "$SOURCE_CHECKOUT" >&2; exit 1; }
command -v node >/dev/null 2>&1 || { printf 'Node >=22.16 is required.\n' >&2; exit 1; }
node -e 'const [major,minor]=process.versions.node.split(".").map(Number);if(major<22||(major===22&&minor<16)){process.stderr.write("Node >=22.16 is required.\n");process.exit(1)}'
BIN_DIR=${AGENTIC_PLAN_BIN_DIR:-"$HOME/.local/bin"}
mkdir -p -- "$BIN_DIR"
DESTINATION="$BIN_DIR/agentic-plan"
if [[ -L "$DESTINATION" && "$(readlink "$DESTINATION")" == "$CLI_SOURCE" ]]; then
  printf 'Already installed: %s -> %s\n' "$DESTINATION" "$CLI_SOURCE"
elif [[ -e "$DESTINATION" || -L "$DESTINATION" ]]; then
  printf 'Refusing to replace existing file or unrelated symlink: %s\n' "$DESTINATION" >&2
  exit 1
else
  # No force flag: a concurrently created destination is preserved too.
  ln -s -- "$CLI_SOURCE" "$DESTINATION"
  printf 'Installed: %s -> %s\n' "$DESTINATION" "$CLI_SOURCE"
fi
printf 'Source checkout owns updates; credentials remain in the macOS login Keychain.\n'

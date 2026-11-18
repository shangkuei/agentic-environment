#!/usr/bin/env python3
"""Check the real login-shell command boundary without exposing startup output.

--closure runs the same checks against generated system startup files with a
minimal legacy PATH-reset user rc; it never runs the real user rc or activates.
Without --closure, inspect actual -lc and -lic shells (user rc can have effects).
"""
from pathlib import Path
import argparse, json, os, shlex, subprocess, tempfile
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--closure', type=Path)
args = parser.parse_args()
code = '''printf '\\n__AE_PATH_CHECK__\\n'
check_failed=0
for check_tool in node agentic-plan herdr nix python3 jq rg; do
  check_binary=$(command -v "$check_tool") || { printf '%s=MISSING\\n' "$check_tool"; check_failed=1; continue; }
  printf '%s=%s\\n' "$check_tool" "$check_binary"
  if [ "$check_tool" = agentic-plan ]; then
    "$check_binary" --help >/dev/null 2>&1 || check_failed=1
  else
    "$check_binary" --version 2>/dev/null || check_failed=1
  fi
done
exit "$check_failed"
'''
with tempfile.TemporaryDirectory(prefix='agentic-shell-path-') as directory:
    env = dict(os.environ)
    if args.closure:
        closure = args.closure.resolve(strict=True)
        zdot = Path(directory)
        (zdot/'.zshenv').write_text('unset __ETC_ZSHENV_SOURCED __NIX_DARWIN_SET_ENVIRONMENT_DONE\n. '+shlex.quote(str(closure/'etc/zshenv'))+'\n')
        # Reproduce the existing owner's destructive PATH assignment, without
        # running its unrelated ssh-agent, prompt or personal setup commands.
        (zdot/'.zshrc').write_text('export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"\n')
        if (closure/'etc/zlogin').is_file(): (zdot/'.zlogin').write_text('. '+shlex.quote(str(closure/'etc/zlogin'))+'\n')
        env.update({'ZDOTDIR':directory, 'PATH':'/usr/bin:/bin:/usr/sbin:/sbin'})
        env.pop('__NIX_DARWIN_SET_ENVIRONMENT_DONE', None)
    results = []
    for flags in ['-lc', '-lic']:
        result = subprocess.run(['/bin/zsh', flags, code], env=env, text=True, capture_output=True, timeout=15)
        bounded = result.stdout.split('__AE_PATH_CHECK__', 1)[-1].strip() if '__AE_PATH_CHECK__' in result.stdout else 'CHECK_MARKER_MISSING'
        results.append({'flags':flags, 'exitCode':result.returncode, 'output':bounded, 'startupStderrPresent':bool(result.stderr)})
print(json.dumps({'scope':'generated-startup-with-minimal-user-PATH-reset' if args.closure else 'actual-login-shells', 'closure':str(args.closure.resolve()) if args.closure else None, 'results':results, 'status':'PASS' if all(r['exitCode']==0 for r in results) else 'FAIL'}, indent=2))
raise SystemExit(0 if all(r['exitCode']==0 for r in results) else 1)

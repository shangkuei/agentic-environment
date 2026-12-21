#!/usr/bin/env python3
"""Check the real login-shell command boundary without exposing startup output.

Inspects actual -lc and -lic shells (the user rc runs and can have effects).
"""
import json, subprocess
code = '''printf '\\n__AE_PATH_CHECK__\\n'
check_failed=0
for check_tool in node agentic-plan nix python3 jq rg; do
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
results = []
for flags in ['-lc', '-lic']:
    result = subprocess.run(['/bin/zsh', flags, code], text=True, capture_output=True, timeout=15)
    bounded = result.stdout.split('__AE_PATH_CHECK__', 1)[-1].strip() if '__AE_PATH_CHECK__' in result.stdout else 'CHECK_MARKER_MISSING'
    results.append({'flags':flags, 'exitCode':result.returncode, 'output':bounded, 'startupStderrPresent':bool(result.stderr)})
print(json.dumps({'scope':'actual-login-shells', 'results':results, 'status':'PASS' if all(r['exitCode']==0 for r in results) else 'FAIL'}, indent=2))
raise SystemExit(0 if all(r['exitCode']==0 for r in results) else 1)

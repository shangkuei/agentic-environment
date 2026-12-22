#!/usr/bin/env python3
"""Read only allowlisted desktop keys; compare local stored values and plist types.

Desired values come from the same shared/host composition as nix-darwin.
Unspecified keys stay OS-owned; missing values are never replaced with guesses.
"""
from pathlib import Path
import argparse, json, os, shutil, subprocess
ROOT = Path(__file__).resolve().parents[1]
TRACKPAD = ['Clicking', 'Dragging', 'TrackpadRightClick', 'TrackpadThreeFingerDrag', 'TrackpadThreeFingerTapGesture', 'FirstClickThreshold', 'SecondClickThreshold']
ALLOW = {
    'com.apple.dock': ['autohide', 'tilesize', 'orientation', 'show-recents', 'mru-spaces', 'expose-group-apps'],
    'com.apple.finder': ['AppleShowAllFiles', 'FXPreferredViewStyle', 'ShowPathbar', 'ShowStatusBar', 'FXDefaultSearchScope', 'AppleShowAllExtensions'],
    'NSGlobalDomain': ['AppleShowAllExtensions', 'KeyRepeat', 'InitialKeyRepeat', 'ApplePressAndHoldEnabled', 'AppleKeyboardUIMode', 'com.apple.swipescrolldirection'],
    'com.apple.AppleMultitouchTrackpad': TRACKPAD,
    'com.apple.driver.AppleBluetoothMultitouch.trackpad': TRACKPAD,
}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--profile', default=os.environ.get('AGENTIC_ENVIRONMENT_PROFILE'))
parser.add_argument('--snapshot-only', action='store_true')
parser.add_argument('--observe', action='store_true', help='Report current-to-desired deltas without requiring equality; selected read failures still fail')
parser.add_argument('--compare-snapshot', type=Path, help='Also require every declaration to match a stored value/type in this prior observation')
args = parser.parse_args()
if not args.profile or not (ROOT / "hosts" / f"{args.profile}.nix").is_file():
    parser.error(f"name a profile from hosts/ (got {args.profile!r}; AGENTIC_ENVIRONMENT_PROFILE is set after the first activation)")
def kind(value):
    return 'boolean' if isinstance(value, bool) else 'integer' if isinstance(value, int) else 'float' if isinstance(value, float) else 'string' if isinstance(value, str) else 'unsupported'
# `defaults read` wording for a key that was never stored; it changed across macOS releases.
UNSET_MESSAGES = ('does not exist', 'Could not find key')
def read_state(returncode, stderr):
    return 'STORED' if returncode == 0 else 'UNSET' if any(m in stderr for m in UNSET_MESSAGES) else 'UNAVAILABLE'
def read(domain, key):
    target = '-g' if domain == 'NSGlobalDomain' else domain
    value = subprocess.run(['/usr/bin/defaults', 'read', target, key], capture_output=True, text=True)
    type_result = subprocess.run(['/usr/bin/defaults', 'read-type', target, key], capture_output=True, text=True)
    item = {'domain': domain, 'key': key, 'state': read_state(value.returncode, value.stderr)}
    if value.returncode:
        return item
    raw = value.stdout.strip()
    actual_type = type_result.stdout.strip().removeprefix('Type is ')
    if type_result.returncode or actual_type not in ['boolean', 'integer', 'float', 'string']:
        raise SystemExit('Unsupported observed type: ' + domain + ':' + key)
    parsed = raw == '1' if actual_type == 'boolean' else int(raw) if actual_type == 'integer' else float(raw) if actual_type == 'float' else raw
    return {**item, 'value': parsed, 'type': actual_type}
observed = [read(domain, key) for domain, keys in ALLOW.items() for key in keys]
report = {'profile': args.profile, 'observedHost': os.environ.get('AGENTIC_ENVIRONMENT_HOST'), 'observations': observed,
          'scope': 'Local allowlisted preference values/types only; profile selection is not physical second-host evidence; no writes or restarts'}
if args.snapshot_only:
    print(json.dumps(report, indent=2))
    raise SystemExit(0)
nix = shutil.which('nix') or '/nix/var/nix/profiles/default/bin/nix'
r = subprocess.run([nix, '--extra-experimental-features', 'nix-command flakes', 'eval', '--json', '--no-write-lock-file', '.#desktopDefaults.' + args.profile], cwd=ROOT, capture_output=True, text=True)
if r.returncode: raise SystemExit(r.stderr.strip())
declared = json.loads(r.stdout)
expected = {}
def add(domain, key, value):
    if domain not in ALLOW or key not in ALLOW[domain] or kind(value) == 'unsupported':
        raise SystemExit('Declaration outside reviewed scalar allowlist: ' + domain + ':' + key)
    if (domain, key) in expected: raise SystemExit('Conflicting preference owners: ' + domain + ':' + key)
    expected[(domain, key)] = value
for category, settings in declared.items():
    if category == 'CustomUserPreferences':
        for domain, entries in settings.items():
            for key, value in entries.items(): add(domain, key, value)
    elif category in ['dock', 'finder', 'NSGlobalDomain']:
        domain = {'dock': 'com.apple.dock', 'finder': 'com.apple.finder', 'NSGlobalDomain': 'NSGlobalDomain'}[category]
        for key, value in settings.items(): add(domain, key, value)
    else: raise SystemExit('Desktop declaration needs an explicit check mapping: ' + category)
prior = None
if args.compare_snapshot:
    prior = {(x['domain'], x['key']): x for x in json.loads(args.compare_snapshot.read_text())['observations']}
by_key = {(x['domain'], x['key']): x for x in observed}
checks = []
for pair, value in expected.items():
    actual = by_key[pair]
    check = {'domain': pair[0], 'key': pair[1], 'expectedValue': value, 'expectedType': kind(value), 'actualState': actual['state'], 'actualValue': actual.get('value'), 'actualType': actual.get('type')}
    check['matches'] = actual['state'] == 'STORED' and actual.get('type') == kind(value) and actual.get('value') == value
    if prior is not None:
        previous = prior.get(pair, {})
        previous_type = previous.get('type') or previous.get('readType', '').removeprefix('Type is ')
        check['matchesApprovedSnapshot'] = previous.get('state') == 'STORED' and previous_type == kind(value) and previous.get('value') == value
    checks.append(check)
read_failures = [x['domain'] + ':' + x['key'] for x in checks if x['actualState'] == 'UNAVAILABLE']
report.update({'mode': 'OBSERVE' if args.observe else 'VERIFY', 'selectedReadFailures': read_failures, 'declaredDefaults': declared, 'declaredChecks': checks, 'unmanagedObservations': [x for x in observed if (x['domain'], x['key']) not in expected],
               'status': 'PASS' if all(x['matches'] and x.get('matchesApprovedSnapshot', True) for x in checks) else 'FAIL'})
print(json.dumps(report, indent=2))
raise SystemExit(2 if read_failures else 0 if report['status'] == 'PASS' or (args.observe and not args.compare_snapshot) else 1)

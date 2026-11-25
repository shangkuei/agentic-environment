#!/usr/bin/env python3
"""Verify the render-only, non-root planning service contract."""
from pathlib import Path
import json
import plistlib
import subprocess
import tempfile
import unittest

RENDERER = Path(__file__).with_name('planning-service-render.py')

class RenderContract(unittest.TestCase):
    def test_non_root_templates_and_invalid_username_refusal(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            source = base / 'source'
            (source / 'scripts').mkdir(parents=True)
            (source / 'scripts/serve-self-hosted.mjs').touch()
            node = base / 'node'
            node.touch()
            common = ['python3', str(RENDERER), '--source', str(source), '--state', str(base / 'state'), '--node', str(node)]
            for user in ['root', '0', 'bad user', 'user\nOther=setting']:
                result = subprocess.run(common + ['--user', user, '--output', str(base / 'rejected')], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('non-root portable service username', result.stderr)
                self.assertFalse((base / 'rejected').exists())
            output = base / 'review'
            result = subprocess.run(common + ['--user', 'planner', '--output', str(output)], capture_output=True, text=True, check=True)
            report = json.loads(result.stdout)
            self.assertFalse(report['installsService'])
            self.assertFalse(report['startsService'])
            self.assertFalse(report['createsCredentials'])
            self.assertFalse((base / 'state').exists())
            plist = plistlib.loads((output / 'app.agentic-planner.plist').read_bytes())
            self.assertEqual(plist['UserName'], 'planner')
            self.assertTrue(plist['RunAtLoad'])
            self.assertEqual(plist['KeepAlive'], {'SuccessfulExit': False})
            self.assertIn('User=planner\n', (output / 'agentic-planner.service').read_text())
            self.assertIn('Restart=on-failure', (output / 'agentic-planner.service').read_text())

if __name__ == '__main__':
    unittest.main()

"""Exercise the actual Herdr cloud launcher with a disposable Claude CLI."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ClaudeCloudEntry(unittest.TestCase):
    def invoke(self, text):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            cli = work / "claude"
            cli.write_text('#!/bin/sh\nprintf \'%s\\0\' "$@" > "$HERDR_CLOUD_ARGS"\n')
            cli.chmod(0o755)
            output = work / "args"
            data = json.loads((ROOT / "config/herdr-app/programs.json").read_text())
            entry = data["programs"]["claude-cloud"]["run"]
            result = subprocess.run(entry, input=text, text=True, capture_output=True,
                                    env={**os.environ, "PATH": str(work),
                                         "HERDR_CLOUD_ARGS": str(output)}, timeout=5)
            args = output.read_bytes().split(b"\0")[:-1] if output.exists() else None
            return result, args

    def test_description_reaches_cloud_as_one_literal_argument(self):
        task = 'Fix "login"; $(printf SHOULD_NOT_RUN) \u4efb\u52d9'
        result, args = self.invoke(task + "\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(args, [b"--cloud", task.encode()])

    def test_empty_description_does_not_submit(self):
        result, args = self.invoke("   \n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(args)

    def test_eof_does_not_submit(self):
        result, args = self.invoke("")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(args)


if __name__ == "__main__":
    unittest.main()

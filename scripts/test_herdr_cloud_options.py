"""Exercise the actual Herdr cloud launcher with a disposable Claude CLI."""
import json
import sys
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ClaudeCloudEntry(unittest.TestCase):
    def invoke(self, task, selection="current", eof_at_repo=False, setup=False):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder).resolve()
            current, other = work / "current", work / "other repo"
            for repo in (current, other):
                subprocess.run(["git", "init", "-q", str(repo)], check=True)
            nested = current / "nested"
            nested.mkdir()
            cli = work / "claude"
            cli.write_text('#!/bin/sh\nprintf \'%s\\0\' "$PWD" "$@" > "$HERDR_CLOUD_ARGS"\n')
            cli.chmod(0o755)
            subprocess.run([sys.executable, str(ROOT / "scripts/install-herdr-cloud.py"), "--bin-dir", str(work)], check=True, capture_output=True)
            output = work / "args"
            data = json.loads((ROOT / "config/herdr-app/programs.json").read_text())
            entry = data["programs"]["claude-cloud"]["run"]
            choice = "" if selection == "current" else str(other if selection == "other" else work)
            text = ("3\n" if setup else "2\n") + ("" if eof_at_repo else choice + "\n" + task)
            result = subprocess.run(entry, input=text, text=True, capture_output=True,
                                    cwd=nested,
                                    env={**os.environ, "PATH": str(work) + os.pathsep + os.defpath,
                                         "HERDR_CLOUD_ARGS": str(output)}, timeout=5)
            args = output.read_bytes().split(b"\0")[:-1] if output.exists() else None
            if args:
                self.assertEqual(args[0], str(other if selection == "other" else current).encode())
                args = args[1:]
            return result, args

    def test_description_reaches_cloud_as_one_literal_argument(self):
        task = 'Fix "login"; $(printf SHOULD_NOT_RUN) \u4efb\u52d9'
        result, args = self.invoke(task + "\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(args, [b"--cloud", task.encode()])

    def test_environment_setup_uses_vendor_picker_in_selected_repo(self):
        result, args = self.invoke("", selection="other", setup=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(args, [b"/remote-env"])

    def test_other_repository_with_spaces_is_used(self):
        result, args = self.invoke("Work on the selected repo\n", selection="other")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(args, [b"--cloud", b"Work on the selected repo"])

    def test_non_repository_does_not_submit(self):
        result, args = self.invoke("Do not submit\n", selection="invalid")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Git working tree", result.stderr)
        self.assertIsNone(args)

    def test_empty_description_does_not_submit(self):
        result, args = self.invoke("   \n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(args)

    def test_eof_at_repository_does_not_submit(self):
        result, args = self.invoke("", eof_at_repo=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(args)

    def test_eof_at_task_does_not_submit(self):
        result, args = self.invoke("")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(args)


if __name__ == "__main__":
    unittest.main()

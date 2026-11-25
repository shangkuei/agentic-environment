"""Verify supported provider routing without browser, login or task execution."""
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("herdr_cloud", ROOT / "scripts/herdr-cloud.py")
cloud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)


class Routes(unittest.TestCase):
    def route(self, provider, answers):
        with patch("builtins.input", side_effect=answers), patch.object(cloud.sys, "platform", "darwin"), patch.object(cloud.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cloud.main([provider])
        return code, run

    def test_claude_default_opens_official_catalog_only(self):
        code, run = self.route("claude", [""])
        self.assertEqual(code, 0)
        run.assert_called_once_with(["/usr/bin/open", "https://claude.ai/code"])

    def test_codex_default_uses_current_official_surface(self):
        code, run = self.route("codex", [""])
        self.assertEqual(code, 0)
        run.assert_called_once_with(["/usr/bin/open", "https://chatgpt.com/"])

    def test_codex_cli_requires_explicit_route(self):
        with patch.object(cloud, "executable", return_value="/selected/codex"):
            code, run = self.route("codex", ["2"])
        self.assertEqual(code, 0)
        run.assert_called_once_with(["/selected/codex", "cloud"])

    def test_cancel_does_not_open_or_run_provider(self):
        code, run = self.route("claude", ["q"])
        self.assertEqual(code, 0)
        run.assert_not_called()

    def test_unknown_choice_does_not_open_or_run_provider(self):
        code, run = self.route("codex", ["3"])
        self.assertEqual(code, 2)
        run.assert_not_called()

    def test_installer_is_idempotent_and_preserves_foreign_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            link = root / "herdr-cloud"
            argv = [sys.executable, str(ROOT / "scripts/install-herdr-cloud.py"), "--bin-dir", str(root)]
            subprocess.run(argv, check=True, capture_output=True)
            before = link.lstat()
            subprocess.run(argv, check=True, capture_output=True)
            self.assertEqual((link.lstat().st_ino, link.lstat().st_mtime_ns), (before.st_ino, before.st_mtime_ns))
            link.unlink()
            link.write_text("another owner")
            result = subprocess.run(argv, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(link.read_text(), "another owner")


if __name__ == "__main__":
    unittest.main()

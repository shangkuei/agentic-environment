import contextlib
import importlib.util
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("check-updates.py")
spec = importlib.util.spec_from_file_location("update_checks", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class UpdateCheckTests(unittest.TestCase):
    def test_distinguishes_available_updates_and_repo_drift(self):
        self.assertEqual(checker.release("1.2.0", "1.1", "v1.2")["changes"], ["repo pin behind"])
        self.assertEqual(checker.release("1.3", None, "1.2")["changes"], ["observed version or pin ahead of upstream"])

    def test_notice_points_to_just_update_when_a_nix_input_moved(self):
        report = {"checks": {"nixpkgs": {"changes": ["release branch moved"]}}, "localVersionDrift": {}}
        with TemporaryDirectory() as state, patch.dict(os.environ, {"XDG_STATE_HOME": state}), \
                patch.object(checker, "scan", return_value=report), \
                patch.object(checker.time, "time", return_value=checker.WEEK + 1):
            checker.weekly(on_shell_open=False)
            shown = io.StringIO()
            with contextlib.redirect_stdout(shown):
                checker.weekly(on_shell_open=True)
            self.assertIn("just update", shown.getvalue())

    def test_weekly_gate_and_one_time_notice(self):
        report = {"checks": {"Example": {"changes": ["update available"]}}, "localVersionDrift": {}}
        with TemporaryDirectory() as state, patch.dict(os.environ, {"XDG_STATE_HOME": state}), \
                patch.object(checker, "scan", return_value=report) as scan, \
                patch.object(checker.time, "time", return_value=checker.WEEK + 1) as now, \
                patch.object(checker.subprocess, "Popen") as launch:
            checker.weekly(on_shell_open=True)
            launch.assert_called_once()
            scan.assert_not_called()
            checker.weekly(on_shell_open=False)
            checker.weekly(on_shell_open=False)
            scan.assert_called_once()
            first, second = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(first):
                checker.weekly(on_shell_open=True)
            with contextlib.redirect_stdout(second):
                checker.weekly(on_shell_open=True)
            self.assertIn("check-updates --last", first.getvalue())
            self.assertNotIn("just update", first.getvalue())  # only when a Nix input moved
            self.assertEqual(second.getvalue(), "")
            launch.assert_called_once()
            now.return_value += checker.WEEK
            checker.weekly(on_shell_open=False)
            self.assertEqual(scan.call_count, 2)
            self.assertFalse(checker.read_json(checker.state_dir() / "weekly-updates.json")["notice"])

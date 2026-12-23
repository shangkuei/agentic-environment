import ast
import os
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).with_name("review-nix-activation.py")
# The script runs on import, so load only the pure helper under test.
namespace = {"os": os, "subprocess": subprocess}
helpers = [node for node in ast.parse(SCRIPT.read_text()).body
           if isinstance(node, ast.FunctionDef) and node.name == "not_installed"]
exec(compile(ast.Module(body=helpers, type_ignores=[]), SCRIPT.name, "exec"), namespace)


def not_installed(selected, stdout="", returncode=0, stderr="", kind="--cask"):
    def run(command, **_):
        assert command == ["/brew", "list", kind, "--full-name"], command
        return subprocess.CompletedProcess(command, returncode, stdout, stderr)
    return namespace["not_installed"]("/brew", kind, selected, run=run)


class NotInstalledTests(unittest.TestCase):
    def test_an_installed_tap_cask_is_not_listed(self):
        # `brew list --versions stablyai/orca/orca` prints nothing even when Orca is installed, so
        # the review announced an install that activation would not do.
        self.assertEqual(not_installed(["codex", "stablyai/orca/orca"], "codex\nstablyai/orca/orca\n"), [])

    def test_a_missing_cask_is_listed(self):
        self.assertEqual(not_installed(["codex", "stablyai/orca/orca", "zed"], "codex\n"),
                         ["stablyai/orca/orca", "zed"])

    def test_the_official_cask_of_the_same_name_is_another_product(self):
        self.assertEqual(not_installed(["stablyai/orca/orca"], "orca\n"), ["stablyai/orca/orca"])

    def test_nothing_installed_yet_lists_everything(self):
        # A new Mac: brew succeeds with no output.
        self.assertEqual(not_installed(["code-cli", "openssh"], kind="--formula"), ["code-cli", "openssh"])

    def test_a_failed_brew_call_stops_the_review(self):
        # Even with partial output, a failure must not read as "these are not installed".
        with self.assertRaises(SystemExit) as stop:
            not_installed(["codex", "zed"], "codex\n", returncode=1, stderr="Error: broken tap\n")
        self.assertIn("brew list --cask --full-name", str(stop.exception.code))
        self.assertIn("Error: broken tap", str(stop.exception.code))


if __name__ == "__main__":
    unittest.main()

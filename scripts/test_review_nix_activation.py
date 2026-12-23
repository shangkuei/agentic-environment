import ast
import os
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).with_name("review-nix-activation.py")
# The script runs on import, so load only the pure helper under test.
namespace = {"os": os, "subprocess": subprocess}
tree = ast.parse(SCRIPT.read_text())
helpers = [node for node in tree.body
           if isinstance(node, ast.FunctionDef) and node.name == "not_installed"]
exec(compile(ast.Module(body=helpers, type_ignores=[]), SCRIPT.name, "exec"), namespace)


def not_installed(selected, stdout="", returncode=0, stderr="", kind="--cask"):
    def run(command, **_):
        assert command == ["/brew", "list", kind, "--full-name"], command
        return subprocess.CompletedProcess(command, returncode, stdout, stderr)
    return namespace["not_installed"]("/brew", kind, selected, run=run)


def evaluate(expression, names):
    return eval(compile(ast.Expression(expression), SCRIPT.name, "eval"), dict(names))


def stored(statement, key):
    """The script's own expression for `key` in the dict of the one statement that starts so."""
    [node] = [node for node in ast.walk(tree)
              if isinstance(node, (ast.Assign, ast.Expr)) and ast.unparse(node).startswith(statement)]
    entries = node.value.args[0] if isinstance(node.value, ast.Call) else node.value
    [value] = [value for name, value in zip(entries.keys, entries.values)
               if isinstance(name, ast.Constant) and name.value == key]
    return value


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


class CallSiteTests(unittest.TestCase):
    """Evaluates the script's own expressions, because the whole script needs a built Mac closure."""

    def setUp(self):
        installed = {"--cask": "codex\n", "--formula": "openssh\n"}
        def run(command, **_):
            return subprocess.CompletedProcess(command, 0, installed[command[2]], "")
        names = {"brew": "/brew", "SELECTED_CASKS": ["codex", "zed"], "SELECTED_BREWS": ["code-cli", "openssh"],
                 "not_installed": lambda *args: namespace["not_installed"](*args, run=run)}
        self.effects = {key: evaluate(stored("homebrew_effects.update(", key), names)
                        for key in ["casksToInstall", "brewsToInstall"]}

    def test_missing_casks_and_formulas_are_looked_up(self):
        self.assertEqual(self.effects, {"casksToInstall": ["zed"], "brewsToInstall": ["code-cli"]})

    def test_the_receipt_and_the_json_summary_keep_the_result(self):
        names = {"homebrew_effects": self.effects}
        self.assertEqual(evaluate(stored("report = {", "homebrewEffects"), names), self.effects)
        self.assertEqual(evaluate(stored("summary = {", "homebrewPolicy"), names), self.effects)

    def test_the_text_summary_names_what_activation_will_install(self):
        [lines] = [node.value for node in tree.body
                   if isinstance(node, ast.Assign) and ast.unparse(node).startswith("lines = [")]
        [line] = [item for item in lines.elts if item.values[0].value.startswith("Homebrew ")]
        self.assertRegex(evaluate(line, {"homebrew_effects": self.effects}), r"casks: zed; formulas: code-cli$")


if __name__ == "__main__":
    unittest.main()

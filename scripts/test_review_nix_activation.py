import ast
import contextlib
import io
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

SCRIPT = Path(__file__).with_name("review-nix-activation.py")
# The script runs on import, so load only the helpers under test.
namespace = {"os": os, "plistlib": plistlib, "subprocess": subprocess}
tree = ast.parse(SCRIPT.read_text())
helpers = [node for node in tree.body
           if isinstance(node, ast.FunctionDef) and node.name in ("not_installed", "orca_version")]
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


class OrcaVersionTests(unittest.TestCase):
    """The receipt records the Orca version. Orca updates itself, so a different one is not drift."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def install(self, contents, directory="Applications"):
        info = self.root / directory / "Orca.app/Contents/Info.plist"
        info.parent.mkdir(parents=True)
        info.write_bytes(contents)
        return info

    def recorded(self):
        """The receipt's own expression, with / moved to a temporary directory."""
        names = {"Path": lambda path: self.root / path.lstrip("/"), "home": self.root / "home",
                 "orca_version": namespace.get("orca_version")}
        return evaluate(stored("report = {", "orcaVersion"), names)

    def verify(self, expected, current):
        """Run the script's own receipt check; return its exit code and what it wrote to stderr."""
        [check] = [node for node in tree.body
                   if isinstance(node, ast.If) and ast.unparse(node.test) == "args.verify_receipt"]
        receipt = self.root / "review.json"
        receipt.write_text(json.dumps(expected))
        names = {"args": SimpleNamespace(verify_receipt=receipt), "json": json, "report": current,
                 "etc": [], "hm": [], "protected_clear": True, "closure": "/nix/store/system"}
        stderr = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr), \
                self.assertRaises(SystemExit) as stop:
            exec(compile(ast.Module(body=[check], type_ignores=[]), SCRIPT.name, "exec"), names)
        return stop.exception.code, stderr.getvalue()

    def test_the_receipt_records_the_installed_version(self):
        self.install(plistlib.dumps({"CFBundleShortVersionString": "1.4.319"}))
        self.assertEqual(self.recorded(), "1.4.319")

    def test_the_receipt_records_a_version_installed_for_one_user(self):
        self.install(plistlib.dumps({"CFBundleShortVersionString": "1.4.319"}), "home/Applications")
        self.assertEqual(self.recorded(), "1.4.319")

    def test_a_missing_orca_is_recorded_as_null(self):
        self.assertIsNone(self.recorded())

    def test_an_unreadable_version_is_recorded_as_null(self):
        info = self.install(b"")
        for contents in [b"not a plist", b"<plist><dict>", b"bplist00", plistlib.dumps([]), plistlib.dumps({}),
                         # Not text, and json.dumps would fail on it while writing the receipt.
                         plistlib.dumps({"CFBundleShortVersionString": b"1"})]:
            with self.subTest(contents=contents):
                info.write_bytes(contents)
                self.assertIsNone(self.recorded())
        info.unlink()
        info.symlink_to(info)
        self.assertIsNone(self.recorded())

    def test_activation_accepts_any_or_no_recorded_version(self):
        [report] = [node.value for node in tree.body
                    if isinstance(node, ast.Assign) and ast.unparse(node).startswith("report = {")]
        current = {**{key.value: "same" for key in report.keys}, "gitDirty": False}
        self.assertIn("orcaVersion", current)
        before_this_field = {key: value for key, value in current.items() if key != "orcaVersion"}
        for expected in [{**current, "orcaVersion": "1.4.1"}, {**current, "orcaVersion": None}, before_this_field]:
            with self.subTest(orca=expected.get("orcaVersion", "absent")):
                self.assertEqual(self.verify(expected, current), (0, ""))
        # The same check still refuses a compared value, so acceptance above means something.
        self.assertEqual(self.verify({**current, "homebrewEffects": "other"}, current),
                         ("Review drift; do not activate: homebrewEffects", ""))


if __name__ == "__main__":
    unittest.main()

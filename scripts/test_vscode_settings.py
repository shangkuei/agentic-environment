import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).with_name("vscode-settings.py")
spec = importlib.util.spec_from_file_location("vscode_settings", SCRIPT)
vscode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vscode)


class VSCodeSettingsTests(unittest.TestCase):
    def test_sets_formatters_and_keeps_other_language_settings(self):
        current = {"[json]": {"editor.tabSize": 2}, "editor.fontSize": 13}
        updated = vscode.merge(current, {"json": "vscode.json-language-features"})
        self.assertEqual(updated["[json]"], {"editor.tabSize": 2, "editor.defaultFormatter": "vscode.json-language-features"})
        self.assertEqual(updated["editor.fontSize"], 13)
        self.assertNotIn("editor.defaultFormatter", current["[json]"])  # input untouched

    def test_applies_the_two_fixups(self):
        updated = vscode.merge({"editor.defaultFormatter": vscode.RETIRED_FORMATTER, "ansible.ansible.path": ""}, {})
        self.assertNotIn("editor.defaultFormatter", updated)
        self.assertEqual(updated["ansible.ansible.path"], "ansible")

    def test_profiles_by_name_and_files_with_comments_are_left_alone(self):
        with TemporaryDirectory() as folder:
            user = Path(folder)
            (user / "globalStorage").mkdir()
            (user / "globalStorage/storage.json").write_text(json.dumps({"userDataProfiles": [{"location": "abc", "name": "Baseline"}]}))
            (user / "profiles/abc").mkdir(parents=True)
            (user / "profiles/abc/settings.json").write_text("{}\n")
            (user / "settings.json").write_text('{ // a comment\n}\n')
            config = user / "config.json"
            config.write_text(json.dumps({"profiles": {"Default": {"go": "golang.go"}, "Baseline": {"go": "golang.go"}, "Gone": {}}}))
            out = subprocess.run([sys.executable, "-B", str(SCRIPT), "--config", str(config), "--user-dir", str(user)],
                                 text=True, capture_output=True, check=True).stdout
            self.assertEqual(json.loads((user / "profiles/abc/settings.json").read_text())["[go]"]["editor.defaultFormatter"], "golang.go")
            self.assertEqual((user / "settings.json").read_text(), '{ // a comment\n}\n')
            self.assertIn("not plain JSON", out)
            self.assertIn("'Gone' not on this Mac", out)


if __name__ == "__main__":
    unittest.main()

import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).with_name("orca-settings.py")
spec = importlib.util.spec_from_file_location("orca_settings", SCRIPT)
orca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orca)


def fake_orca(folder, settings):
    """An Orca support folder whose active profile holds `settings`."""
    (folder / "orca-profile-index.json").write_text(json.dumps({"activeProfileId": "p"}))
    (folder / "profiles/p").mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "profiles/p/profile-state.db")
    db.execute("drop table if exists profile_state_documents")
    db.execute("create table profile_state_documents (domain text, payload text)")
    db.execute("insert into profile_state_documents values ('settings', ?)", (json.dumps(settings),))
    db.commit()
    db.close()


class OrcaSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "orca").mkdir()
        (self.tmp / "saved").mkdir()

    def run_script(self, command, live, saved=None, answers=()):
        fake_orca(self.tmp / "orca", live)
        if saved is not None:
            (self.tmp / "saved/air.json").write_text(json.dumps(saved))
        out = io.StringIO()
        with mock.patch("sys.stdout", out), mock.patch("builtins.input", side_effect=list(answers)):
            code = orca.main([command, "--profile", "air", "--saved", str(self.tmp / "saved"),
                              "--orca", str(self.tmp / "orca")])
        return code, out.getvalue()

    def test_secrets_and_bookkeeping_never_reach_the_snapshot(self):
        # The snapshot is committed to a public repository.
        live = {"terminalFontSize": 14, "opencodeSessionCookie": "secret", "agentDefaultEnv": {"TOKEN": "t"},
                "claudeManagedAccounts": [{"email": "a@b"}], "floatingTerminalDefaultedForAllUsers": True,
                "uiLanguagePortugueseMigrationApplied": True, "searchKeybindingSeed": 3}
        self.run_script("snapshot", live)
        self.assertEqual(json.loads((self.tmp / "saved/air.json").read_text()), {"terminalFontSize": 14})

    def test_plugin_palettes_are_derived_not_preferences(self):
        # Orca rebuilds terminalPluginPalettes from the installed plugins as it runs (empty right
        # after a restart), so tracking it makes check-orca flip without any setting changing.
        live = {"terminalFontSize": 14, "terminalPluginPalettes": [{"colors": {"black": "#000"}}]}
        self.run_script("snapshot", live)
        self.assertEqual(json.loads((self.tmp / "saved/air.json").read_text()), {"terminalFontSize": 14})

    def test_telemetry_counters_are_not_preferences(self):
        # Orca updates telemetry's day stamps and counters on every day of use, so tracking it
        # makes check-orca fail daily without any setting changing.
        live = {"terminalFontSize": 14, "telemetry": {"optedIn": True, "chatMessageSentDays": {"desktop": 20809}}}
        self.run_script("snapshot", live)
        self.assertEqual(json.loads((self.tmp / "saved/air.json").read_text()), {"terminalFontSize": 14})

    def test_labels_match_the_words_shown_in_settings(self):
        self.assertEqual(orca.label("terminalFontSize"), "Terminal font size")

    def test_differences_cover_changed_new_and_removed_preferences(self):
        rows = orca.differences({"a": 1, "b": 2, "new": True}, {"a": 1, "b": 3, "gone": "x"})
        self.assertEqual(rows, [("b", 2, 3), ("gone", orca.MISSING, "x"), ("new", True, orca.MISSING)])

    def test_review_imports_chosen_values_and_guides_the_kept_ones(self):
        code, out = self.run_script("review", {"a": 2, "b": 2, "new": True}, {"a": 1, "b": 1, "gone": "x"},
                                    answers=["i", "k", "i", "s"])  # a, b, gone, new
        self.assertEqual(code, 0)
        # Imported a (Orca's value) and gone (absent in Orca, so removed); b kept, new skipped.
        self.assertEqual(json.loads((self.tmp / "saved/air.json").read_text()), {"a": 2, "b": 1})
        self.assertIn("Set these in Orca", out)
        self.assertIn("  - B: 1", out)

    def test_check_fails_and_apply_only_reports_when_orca_differs(self):
        self.assertEqual(self.run_script("check", {"a": 1}, {"a": 2})[0], 1)
        code, out = self.run_script("apply", {"a": 1}, {"a": 2})
        self.assertEqual(code, 0)  # activation must not fail over Orca
        self.assertIn("1 preferences differ", out)
        self.assertEqual(self.run_script("check", {"a": 1}, {"a": 1})[0], 0)

    def test_apply_is_quiet_without_orca(self):
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            code = orca.main(["apply", "--profile", "air", "--orca", str(self.tmp / "none")])
        self.assertEqual((code, out.getvalue()), (0, ""))


if __name__ == "__main__":
    unittest.main()

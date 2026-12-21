import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).with_name("orca-settings.py")
spec = importlib.util.spec_from_file_location("orca_settings", SCRIPT)
orca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orca)


class OrcaSettingsTests(unittest.TestCase):
    def test_secrets_and_bookkeeping_never_reach_the_snapshot(self):
        # The snapshot is committed to a public repository.
        live = {"terminalFontSize": 14, "opencodeSessionCookie": "secret", "agentDefaultEnv": {"TOKEN": "t"},
                "claudeManagedAccounts": [{"email": "a@b"}], "floatingTerminalDefaultedForAllUsers": True,
                "uiLanguagePortugueseMigrationApplied": True, "searchKeybindingSeed": 3}
        self.assertEqual(orca.preferences(live), {"terminalFontSize": 14})

    def test_labels_match_the_words_shown_in_settings(self):
        self.assertEqual(orca.label("terminalFontSize"), "Terminal font size")
        self.assertEqual(orca.label("httpProxyBypassRules"), "Http proxy bypass rules")

    def test_differences_cover_changed_new_and_removed_preferences(self):
        rows = orca.differences({"a": 1, "b": 2, "new": True}, {"a": 1, "b": 3, "gone": "x"})
        self.assertEqual(rows, [("b", 2, 3), ("gone", None, "x"), ("new", True, None)])


if __name__ == "__main__":
    unittest.main()

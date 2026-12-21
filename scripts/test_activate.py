import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).with_name("activate.py")
spec = importlib.util.spec_from_file_location("activate", SCRIPT)
activate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(activate)


class FormatLineTests(unittest.TestCase):
    def test_phases_become_sub_steps(self):
        self.assertIn("-> Homebrew formulas and casks", activate.format_line("Homebrew bundle..."))
        self.assertIn("-> SMB shares", activate.format_line("Activating smbMount"))

    def test_internal_home_manager_entries_are_hidden(self):
        self.assertIsNone(activate.format_line("Activating writeBoundary"))
        self.assertIsNone(activate.format_line(""))

    def test_other_output_stays_visible_under_its_phase(self):
        # Warnings from our own scripts must not be swallowed.
        self.assertEqual(activate.format_line("SMB: warning: rbw is locked"), "       SMB: warning: rbw is locked")


if __name__ == "__main__":
    unittest.main()

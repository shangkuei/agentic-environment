import importlib.util
import subprocess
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



class VerifyTests(unittest.TestCase):
    def test_drift_ends_with_one_line_and_the_next_commands(self):
        # A stale receipt is expected after an activation; it must not look like a crash.
        def drifted(command, **_):
            raise subprocess.CalledProcessError(1, command)
        with self.assertRaises(SystemExit) as stop:
            activate.verify("air", Path("/r/review.json"), run=drifted)
        message = str(stop.exception.code)
        self.assertIn("Nothing was activated", message)
        self.assertIn("just build air && just review air && just activate air", message)
        self.assertIsNone(stop.exception.__cause__)

    def test_the_message_is_true_for_every_failure_of_the_review_script(self):
        # The script exits non-zero for a drift, a blocked review and a check that could not run (such
        # as a failed `brew list`), so the message must not name one cause; stderr above it does.
        def failed(command, **options):
            self.assertIs(options.get("check"), True)  # without it a failed review would activate
            self.assertTrue({"stderr", "capture_output"}.isdisjoint(options))  # the reason must stay visible
            raise subprocess.CalledProcessError(1, command)
        with self.assertRaises(SystemExit) as stop:
            activate.verify("air", Path("/r/review.json"), run=failed)
        message = str(stop.exception.code)
        self.assertNotIn("out of date", message)
        self.assertNotIn("changed since", message)
        self.assertIn("above", message)

    def test_matching_receipt_passes(self):
        activate.verify("air", Path("/r/review.json"), run=lambda command, **_: None)

if __name__ == "__main__":
    unittest.main()

import os
from pathlib import Path
import tempfile
import unittest


class OfflineCISandboxTest(unittest.TestCase):
    def test_effective_sandbox_and_disposable_fixture_space(self):
        """Hosted CI must run the existing fixture suite offline and without privileges."""
        status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines())
        self.assertNotIn(0, os.getresuid())
        for field in ("CapEff", "CapPrm", "CapBnd"):
            with self.subTest(field=field):
                self.assertEqual(int(status[field], 16), 0)
        self.assertEqual(status["NoNewPrivs"].strip(), "1")
        # Linux can create inactive tunnel interfaces even in an isolated namespace.
        interface_up = 0x1  # IFF_UP from Linux's network interface flags.
        active = {
            flags.parent.name
            for flags in Path("/sys/class/net").glob("*/flags")
            if int(flags.read_text(), 16) & interface_up
        }
        self.assertEqual(active, {"lo"})
        self.assertTrue(os.statvfs(Path(__file__).resolve().parent).f_flag & os.ST_RDONLY)
        self.assertTrue(os.statvfs("/").f_flag & os.ST_RDONLY)
        home = Path.home().resolve()
        self.assertTrue(home.is_relative_to("/tmp"))
        with tempfile.TemporaryDirectory(dir=home) as fixture:
            self.assertTrue(Path(fixture).is_dir())
        self.assertFalse(Path(fixture).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)

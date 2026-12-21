import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).with_name("new-host.py")
spec = importlib.util.spec_from_file_location("new_host", SCRIPT)
new_host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_host)


class HostFileTests(unittest.TestCase):
    def test_default_checkouts_are_left_to_the_flake(self):
        # Writing the defaults would pin them per host and hide a later change of layout.
        text = new_host.host_file("ann", "/Users/ann", "aarch64-darwin", "/Users/ann/dev/shangkuei/agentic-environment", None)
        self.assertIn('system = "aarch64-darwin";', text)
        self.assertNotIn("checkout", text)

    def test_linux_hosts_have_no_system(self):
        # The flake treats a host without a darwin system as Linux and builds both architectures.
        text = new_host.host_file("bo", "/home/bo", "x86_64-linux", "/home/bo/src/env", None)
        self.assertNotIn("system", text)
        self.assertIn('checkout = "/home/bo/src/env";', text)

    def test_values_are_escaped_for_nix(self):
        text = new_host.host_file('a"b', "/home/${x}", "x86_64-linux", "/home/${x}/dev/shangkuei/agentic-environment", None)
        self.assertIn('username = "a\\"b";', text)
        self.assertIn('homeDirectory = "/home/\\${x}";', text)


if __name__ == "__main__":
    unittest.main()

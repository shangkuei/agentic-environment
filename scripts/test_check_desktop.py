import ast
from pathlib import Path
import unittest

SOURCE = Path(__file__).with_name("check-desktop.py").read_text()
# The script runs on import, so load only the pure helper under test.
namespace = {}
tree = ast.parse(SOURCE)
helpers = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.Assign))
           and getattr(node, "name", None) in {"read_state"}
           or isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "UNSET_MESSAGES" for t in node.targets)]
exec(compile(ast.Module(body=helpers, type_ignores=[]), "check-desktop.py", "exec"), namespace)
read_state = namespace["read_state"]


class ReadStateTests(unittest.TestCase):
    def test_a_missing_key_is_unset_in_either_defaults_wording(self):
        # An unset key is a normal observation; treating it as a read failure blocks activation
        # on any Mac that never stored the key (the Mac Studio's Dock show-recents).
        older = "The domain/default pair of (com.apple.dock, show-recents) does not exist\n"
        newer = "Error: Could not find key 'show-recents' in domain 'com.apple.dock'.\n"
        self.assertEqual(read_state(1, older), "UNSET")
        self.assertEqual(read_state(1, newer), "UNSET")

    def test_other_errors_stay_unavailable_and_success_is_stored(self):
        self.assertEqual(read_state(1, "Error: permission denied\n"), "UNAVAILABLE")
        self.assertEqual(read_state(0, ""), "STORED")


if __name__ == "__main__":
    unittest.main()

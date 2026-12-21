import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vault_items  # noqa: E402

FAKE_RBW = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, sys
    items = json.load(open(__file__ + ".json"))
    if sys.argv[1] == "unlocked":
        sys.exit(0 if items.pop("_unlocked", True) else 1)
    name = sys.argv[-1]
    if name not in items:
        sys.exit("no such item")
    print(json.dumps(items[name]))
    """)


def entry(username=None, password=None, **fields):
    return {"data": {"username": username, "password": password},
            "fields": [{"name": name, "value": value} for name, value in fields.items()]}


class VaultItemsTests(unittest.TestCase):
    def rbw(self, items):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "rbw"
        path.write_text(FAKE_RBW)
        path.chmod(0o755)
        Path(str(path) + ".json").write_text(json.dumps(items))
        return str(path)

    def test_profile_item_overrides_shared_fields_one_by_one(self):
        # Each Mac has its own key paths but shares the rest of the item.
        rbw = self.rbw({"ssh": entry(agent_keys="~/.ssh/a", github_identity="~/.ssh/gh"),
                        "ssh/air": entry(agent_keys="~/.ssh/air")})
        self.assertEqual(vault_items.read(rbw, "ssh", "air"),
                         {"agent_keys": "~/.ssh/air", "github_identity": "~/.ssh/gh"})

    def test_other_profiles_see_only_the_shared_item(self):
        rbw = self.rbw({"ssh": entry(agent_keys="~/.ssh/a"), "ssh/air": entry(agent_keys="~/.ssh/air")})
        self.assertEqual(vault_items.read(rbw, "ssh", "studio"), {"agent_keys": "~/.ssh/a"})

    def test_a_profile_item_alone_is_enough(self):
        rbw = self.rbw({"smb/air": entry("ann", "secret")})
        self.assertEqual(vault_items.read(rbw, "smb", "air"), {"username": "ann", "password": "secret"})

    def test_empty_override_fields_do_not_blank_shared_values(self):
        rbw = self.rbw({"git-identity": entry("me@example.com", name="Ann"),
                        "git-identity/air": entry(None, name="")})
        self.assertEqual(vault_items.read(rbw, "git-identity", "air"), {"username": "me@example.com", "name": "Ann"})

    def test_missing_items_and_a_locked_vault_read_as_none(self):
        self.assertIsNone(vault_items.read(self.rbw({}), "zed", "air"))
        self.assertIsNone(vault_items.read(self.rbw({"_unlocked": False, "zed": entry(token="t")}), "zed", "air"))


if __name__ == "__main__":
    unittest.main()

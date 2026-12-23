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

    def test_each_profile_reads_only_its_own_item(self):
        # Profiles never share an item, even when the values match.
        rbw = self.rbw({"ssh": entry(agent_keys="~/.ssh/shared"), "ssh/air": entry(agent_keys="~/.ssh/air"),
                        "ssh/studio": entry(agent_keys="~/.ssh/studio")})
        self.assertEqual(vault_items.read(rbw, "ssh", "air"), {"agent_keys": "~/.ssh/air"})
        self.assertEqual(vault_items.read(rbw, "ssh", "studio"), {"agent_keys": "~/.ssh/studio"})

    def test_an_unscoped_item_is_not_a_fallback(self):
        rbw = self.rbw({"zed": entry(github_token="t")})
        self.assertIsNone(vault_items.read(rbw, "zed", "air"))
        self.assertIsNone(vault_items.read(rbw, "zed", None))

    def test_login_and_custom_fields_are_read_by_name(self):
        rbw = self.rbw({"smb/air": entry("ann", "secret", note="")})
        self.assertEqual(vault_items.read(rbw, "smb", "air"), {"username": "ann", "password": "secret"})

    def test_a_named_item_must_match_exactly(self):
        # rbw resolves a partial name to the only entry containing it; that is another login.
        rbw = self.rbw({"My NAS": {"name": "My NAS", **entry("ann", "n")},
                        "NAS": {"name": "My NAS", **entry("ann", "n")}})
        self.assertEqual(vault_items.read_named(rbw, "My NAS"), {"username": "ann", "password": "n"})
        self.assertIsNone(vault_items.read_named(rbw, "NAS"))
        self.assertIsNone(vault_items.read_named(rbw, "gone"))

    def test_a_locked_vault_reads_as_none(self):
        self.assertIsNone(vault_items.read(self.rbw({"_unlocked": False, "zed/air": entry(token="t")}), "zed", "air"))


if __name__ == "__main__":
    unittest.main()

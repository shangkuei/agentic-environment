import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest

SCRIPT = Path(__file__).with_name("agents-local.py")

# A stand-in for the Bitwarden CLI that keeps items and attachment bytes in a JSON file.
FAKE_BW = textwrap.dedent("""\
    #!/usr/bin/env python3
    import base64, json, os, sys, uuid
    state_path = os.environ["FAKE_BW_STATE"]
    state = json.load(open(state_path)) if os.path.exists(state_path) else {"items": []}
    args = sys.argv[1:]
    def save(): json.dump(state, open(state_path, "w"))
    def item(item_id): return next(i for i in state["items"] if i["id"] == item_id)
    if args[0] == "status": print(json.dumps({"status": os.environ.get("FAKE_BW_STATUS", "unlocked")}))
    elif args[0] == "sync": pass
    elif args[0] == "encode": print(base64.b64encode(sys.stdin.read().encode()).decode())
    elif args[:2] == ["list", "items"]: print(json.dumps(state["items"]))
    elif args[:2] == ["create", "item"]:
        new = json.loads(base64.b64decode(args[2])); new.update(id=str(uuid.uuid4()), attachments=[])
        state["items"].append(new); save(); print(json.dumps(new))
    elif args[:2] == ["get", "item"]: print(json.dumps(item(args[2])))
    elif args[:2] == ["create", "attachment"] and os.environ.get("FAKE_BW_DROP"): print("{}")
    elif args[:2] == ["create", "attachment"]:
        path, owner = args[args.index("--file") + 1], item(args[args.index("--itemid") + 1])
        owner["attachments"].append({"id": str(uuid.uuid4()), "fileName": os.path.basename(path),
                                     "data": open(path).read()}); save(); print("{}")
    elif args[:2] == ["delete", "attachment"]:
        owner = item(args[args.index("--itemid") + 1])
        owner["attachments"] = [a for a in owner["attachments"] if a["id"] != args[2]]; save()
    elif args[:2] == ["get", "attachment"]:
        owner = item(args[args.index("--itemid") + 1])
        data = next(a["data"] for a in owner["attachments"] if a["id"] == args[2])
        open(args[args.index("--output") + 1], "w").write(data)
    else: sys.exit("unexpected " + " ".join(args))
    """)


class AgentsLocalTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        root = Path(self.folder.name)
        self.bw = root / "bw"
        self.bw.write_text(FAKE_BW)
        self.bw.chmod(0o755)
        self.state = root / "state.json"
        self.local = root / "local"
        self.local.mkdir()

    def tearDown(self):
        self.folder.cleanup()

    def run_script(self, *args, status="unlocked", drop=False):
        env = {**os.environ, "FAKE_BW_STATE": str(self.state), "FAKE_BW_STATUS": status}
        if drop:
            env["FAKE_BW_DROP"] = "1"
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *args, "--local", str(self.local), "--bw", str(self.bw)],
                              capture_output=True, text=True, env=env)

    def items(self):
        return json.loads(self.state.read_text())["items"]

    def test_each_host_has_its_own_item(self):
        # Two Macs have different hooks; one host's backup must not replace the other's.
        (self.local / "claude-settings.json").write_text("shangkuei-air")
        self.run_script("backup", "shangkuei-air")
        (self.local / "claude-settings.json").write_text("studio")
        self.run_script("backup", "shangkuei-studio")
        names = {item["name"]: item["attachments"][0]["data"] for item in self.items()}
        self.assertEqual(names, {"agentic-environment/agents-local/shangkuei-air": "shangkuei-air",
                                 "agentic-environment/agents-local/shangkuei-studio": "studio"})

    def test_backup_again_replaces_the_attachment(self):
        (self.local / "codex-hooks.json").write_text("v1")
        self.run_script("backup", "shangkuei-air")
        (self.local / "codex-hooks.json").write_text("v2")
        self.run_script("backup", "shangkuei-air")
        attachments = self.items()[0]["attachments"]
        self.assertEqual([a["data"] for a in attachments], ["v2"])

    def test_restore_never_silently_replaces_a_changed_file(self):
        (self.local / "agy-hooks.json").write_text("vault")
        self.run_script("backup", "shangkuei-air")
        (self.local / "agy-hooks.json").write_text("edited here")
        result = self.run_script("restore", "shangkuei-air")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.local / "agy-hooks.json").read_text(), "edited here")
        self.run_script("restore", "shangkuei-air", "--force")
        self.assertEqual((self.local / "agy-hooks.json").read_text(), "vault")
        self.assertEqual((self.local / "agy-hooks.json.before-restore").read_text(), "edited here")

    def test_restore_fills_an_empty_checkout(self):
        (self.local / "claude-settings.json").write_text("{}")
        self.run_script("backup", "shangkuei-air")
        (self.local / "claude-settings.json").unlink()
        self.assertEqual(self.run_script("restore", "shangkuei-air").returncode, 0)
        self.assertEqual((self.local / "claude-settings.json").read_text(), "{}")

    def test_an_upload_the_server_did_not_keep_fails_and_keeps_the_old_copy(self):
        # bw once reported success without storing the file; the old backup must survive that.
        (self.local / "codex-hooks.json").write_text("v1")
        self.run_script("backup", "shangkuei-air")
        (self.local / "codex-hooks.json").write_text("v2")
        result = self.run_script("backup", "shangkuei-air", drop=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not store codex-hooks.json", result.stderr)
        self.assertEqual([a["data"] for a in self.items()[0]["attachments"]], ["v1"])

    def test_locked_vault_stops_before_any_change(self):
        (self.local / "claude-settings.json").write_text("{}")
        result = self.run_script("backup", "shangkuei-air", status="locked")
        self.assertIn("bw unlock", result.stderr)
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()

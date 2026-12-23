import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).with_name("remote-hosts.py")
spec = importlib.util.spec_from_file_location("remote_hosts", SCRIPT)
remote = importlib.util.module_from_spec(spec)
spec.loader.exec_module(remote)

STUDIO = "https://studio-rex.example.ts.net"


class RemoteHostsTests(unittest.TestCase):
    def run_script(self, command, rex=None, orca=(), reachable=True, env=f"REMOTE_HOSTS='Studio={STUDIO}'\n"):
        """Run against fake rex and orca CLIs that answer in the shapes of Rex 1.0.1 and Orca 1.4.314."""
        rex = dict(rex or {})
        self.changes = []

        def fake(argv, **_):
            code, out = 0, ""
            if argv[:3] == ("rex", "hosts", "list"):
                out = json.dumps({"hosts": [{"host": {"label": k, "endpoints": [v]}} for k, v in rex.items()]})
            elif argv[:3] == ("rex", "hosts", "check"):
                code = 0 if reachable else 1
            elif argv[:2] == ("orca", "environment"):
                out = json.dumps({"ok": True, "result": {"environments": [{"name": name} for name in orca]}})
            else:
                self.changes.append(argv)
            return subprocess.CompletedProcess(argv, code, out, "")

        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "local.env"
            path.write_text(env)
            with mock.patch.object(remote.subprocess, "run", fake), mock.patch("sys.stdout", out):
                code = remote.main([command, "--env", str(path)])
        return code, out.getvalue()

    def test_names_may_hold_spaces_and_entries_are_separated_by_semicolons(self):
        self.assertEqual(remote.parse_hosts(f"Ann Studio={STUDIO}/; Lab=ssh://ann@lab"),
                         {"Ann Studio": STUDIO, "Lab": "ssh://ann@lab"})

    def test_rejects_entries_that_cannot_be_a_host(self):
        # An Orca access link is a credential and must never settle in local.env.
        for text in ("Studio", f"={STUDIO}", "Studio=orca://pair?code=x", f"Studio={STUDIO};studio={STUDIO}"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                remote.parse_hosts(text)

    def test_local_env_accepts_and_keeps_remote_hosts(self):
        # Activation rewrites local.env from the vault; dropping the key would lose the hosts.
        settings = remote.local_settings
        values = settings.parse_env(f"REMOTE_HOSTS='Ann Studio={STUDIO}'\n")
        self.assertEqual(settings.parse_env(settings.to_env(values)), values)

    def test_check_passes_when_both_apps_know_the_host_in_any_case(self):
        code, out = self.run_script("check", {"studio": STUDIO + "/"}, ["STUDIO"])
        self.assertEqual((code, self.changes), (0, []), out)

    def test_check_reports_missing_hosts_and_changes_nothing(self):
        code, out = self.run_script("check")
        self.assertEqual((code, self.changes), (1, []))
        self.assertIn("Rex: missing Studio", out)
        self.assertIn("Orca: not paired with Studio", out)

    def test_a_sleeping_host_is_not_a_configuration_error(self):
        code, out = self.run_script("check", {"Studio": STUDIO}, ["Studio"], reachable=False)
        self.assertEqual(code, 0)
        self.assertIn("unreachable", out)

    def test_add_adds_to_rex_but_only_explains_orca_pairing(self):
        code, out = self.run_script("add")
        self.assertEqual(self.changes, [("rex", "hosts", "add", "Studio", STUDIO)])
        self.assertEqual(code, 1)
        self.assertIn("Add server", out)

    def test_add_never_replaces_a_different_address(self):
        code, out = self.run_script("add", {"Studio": "https://other.example.ts.net"}, ["Studio"])
        self.assertEqual((code, self.changes), (1, []))
        self.assertIn("different address", out)

    def test_missing_configuration_or_app_is_named(self):
        with self.assertRaisesRegex(SystemExit, "No REMOTE_HOSTS"):
            self.run_script("check", env="")
        with mock.patch.object(remote.subprocess, "run", side_effect=FileNotFoundError), \
                self.assertRaisesRegex(SystemExit, "rex is not installed"):
            remote.rex_hosts()


if __name__ == "__main__":
    unittest.main()

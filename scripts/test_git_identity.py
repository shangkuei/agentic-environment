import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).with_name("git-identity.py")
spec = importlib.util.spec_from_file_location("git_identity", SCRIPT)
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)


class GitIdentityTests(unittest.TestCase):
    def test_reads_the_quoting_the_bootstrap_wizard_writes(self):
        # write_env stores KEY='value' and escapes single quotes as '\''.
        values = identity.parse_env("GIT_USER_NAME='Kuei, O'\\''Chen'\nexport GIT_USER_EMAIL=me@example.com\n")
        self.assertEqual(values["GIT_USER_NAME"], "Kuei, O'Chen")
        self.assertEqual(values["GIT_USER_EMAIL"], "me@example.com")

    def test_rejects_typos_and_missing_identity(self):
        with self.assertRaises(ValueError):
            identity.parse_env("GIT_USER_NAME=a\nGIT_USER_EMIAL=b\n")
        with self.assertRaises(ValueError):
            identity.parse_env("GIT_USER_NAME=a\n")

    def test_signing_is_enabled_only_with_a_key(self):
        base = {"GIT_USER_NAME": "a", "GIT_USER_EMAIL": "b"}
        self.assertNotIn("commit.gpgSign", dict(identity.settings(base)))
        signed = dict(identity.settings({**base, "GIT_SIGNING_KEY": "~/.ssh/key.pub"}))
        self.assertEqual(signed["commit.gpgSign"], "true")
        self.assertFalse(signed["user.signingKey"].startswith("~"))  # git does not expand it

    def test_vault_item_maps_to_local_env_and_round_trips(self):
        entry = {"data": {"username": "me@example.com"},
                 "fields": [{"name": "name", "value": "Kuei, O'Chen"}, {"name": "signing_key", "value": "~/.ssh/k.pub"},
                            {"name": "unrelated", "value": "ignored"}]}
        values = identity.from_vault(entry)
        self.assertEqual(values, {"GIT_USER_EMAIL": "me@example.com", "GIT_USER_NAME": "Kuei, O'Chen",
                                  "GIT_SIGNING_KEY": "~/.ssh/k.pub"})
        # local.env is the copy used while the vault is locked, so it must parse back unchanged.
        self.assertEqual(identity.parse_env(identity.to_env(values)), values)

    def test_vault_item_without_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            identity.from_vault({"data": {"username": "me@example.com"}, "fields": []})

    def test_invalid_env_warns_and_keeps_the_current_identity(self):
        with TemporaryDirectory() as folder:
            env, target = Path(folder) / "local.env", Path(folder) / "identity"
            env.write_text("GIT_USER_EMIAL=typo\n")
            target.write_text("[user]\n\tname = kept\n")
            result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--env", str(env), "--target", str(target)],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0)  # activation continues
            self.assertIn("warning", result.stdout)
            self.assertEqual(target.read_text(), "[user]\n\tname = kept\n")

    def test_rendered_file_reads_back_through_git(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "git/identity"
            identity.render([("user.name", 'Name "with" quotes'), ("user.email", "b@example.com")], target, "git")
            read = subprocess.run(["git", "config", "--file", str(target), "user.name"],
                                  text=True, capture_output=True, check=True).stdout.strip()
            self.assertEqual(read, 'Name "with" quotes')
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()

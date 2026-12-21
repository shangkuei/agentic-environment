import importlib.util
from pathlib import Path
import io
import subprocess
import sys
from unittest import mock
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).with_name("smb-mount.py")
spec = importlib.util.spec_from_file_location("smb_mount", SCRIPT)
smb_mount = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smb_mount)


class SmbMountTests(unittest.TestCase):
    def test_parses_shares_and_home_relative_directories(self):
        mounts = smb_mount.parse_mounts("//nas/video=~/NAS/Video //nas/tm=/Volumes/TM", Path("/Users/ann"))
        self.assertEqual(mounts, [("//nas/video", Path("/Users/ann/NAS/Video")), ("//nas/tm", Path("/Volumes/TM"))])

    def test_rejects_credentials_in_local_env(self):
        # local.env is a plain file; the user and password belong in Vaultwarden.
        with self.assertRaises(ValueError):
            smb_mount.parse_mounts("//ann:secret@nas/video=~/v", Path("/Users/ann"))

    def test_rejects_entries_without_a_directory(self):
        with self.assertRaises(ValueError):
            smb_mount.parse_mounts("//nas/video", Path("/Users/ann"))

    def test_password_characters_are_encoded(self):
        # An unencoded @ or / in the password would change the host or share mount_smbfs uses.
        self.assertEqual(smb_mount.url("//nas/video", "ann", "p@ss/w:rd"), "//ann:p%40ss%2Fw%3Ard@nas/video")


class ActivationTests(unittest.TestCase):
    def run_script(self, env_text, rbw="/usr/bin/false"):
        with TemporaryDirectory() as folder:
            env = Path(folder) / "local.env"
            env.write_text(env_text)
            return subprocess.run([sys.executable, "-B", str(SCRIPT), "--activation", "--env", str(env), "--rbw", rbw],
                                  capture_output=True, text=True)

    def test_without_shares_activation_stays_quiet(self):
        result = self.run_script("GIT_USER_NAME=Ann\n")
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_problems_only_warn_during_activation(self):
        # A locked vault or a typo must not stop a switch.
        result = self.run_script("SMB_MOUNTS='//nas/video'\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("SMB: warning:", result.stdout)

    def test_unreachable_server_is_skipped_before_asking_the_vault(self):
        with TemporaryDirectory() as folder:
            env = Path(folder) / "local.env"
            env.write_text("SMB_MOUNTS='//unreachable.invalid/video=/tmp/smb-test-never'\n")
            out = io.StringIO()
            argv = ["smb-mount.py", "--activation", "--env", str(env), "--rbw", "/usr/bin/false"]
            # `true` stands in for /sbin/mount: nothing mounted, on any OS.
            with mock.patch.object(smb_mount, "MOUNT", "true"), mock.patch.object(sys, "argv", argv), \
                    mock.patch("sys.stdout", out):
                smb_mount.main()
        self.assertIn("server unreachable", out.getvalue())
        self.assertNotIn("warning", out.getvalue())  # the vault was never asked

    def test_missing_mount_command_only_warns_during_activation(self):
        # Without /sbin/mount (not macOS, or a broken system) a switch must still finish.
        with TemporaryDirectory() as folder:
            env = Path(folder) / "local.env"
            env.write_text("SMB_MOUNTS='//nas/video=~/v'\n")
            out = io.StringIO()
            argv = ["smb-mount.py", "--activation", "--env", str(env)]
            with mock.patch.object(smb_mount, "MOUNT", str(Path(folder) / "no-mount")), \
                    mock.patch.object(sys, "argv", argv), mock.patch("sys.stdout", out):
                smb_mount.main()
        self.assertIn("SMB: warning: cannot list mounts", out.getvalue())


if __name__ == "__main__":
    unittest.main()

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


class LoginTests(unittest.TestCase):
    MOUNTS = [("//tower.example/video", Path("/v")), ("//nas.example/video", Path("/n"))]

    def test_logins_name_an_item_per_host(self):
        logins = smb_mount.parse_logins("Tower.example=my tower; nas.example=My NAS;", self.MOUNTS)
        self.assertEqual(logins, {"tower.example": "my tower", "nas.example": "My NAS"})
        self.assertEqual(smb_mount.parse_logins("", self.MOUNTS), {})

    def test_rejects_typos_in_logins(self):
        for text in ("tower.example", "other.example=x", "nas.example=a;nas.example=b"):
            with self.subTest(text), self.assertRaises(ValueError):
                smb_mount.parse_logins(text, self.MOUNTS)

    def mount(self, logins, items):
        """Run with fake vault items; returns the mount_smbfs URLs and the exit error."""
        vault = smb_mount.local_settings.vault_items
        urls = []

        def run(command, **_):
            if command[0].endswith("mount_smbfs"):
                urls.append(command[1])
            return subprocess.CompletedProcess(command, 0, "", "")

        with TemporaryDirectory() as folder:
            env = Path(folder) / "local.env"
            env.write_text(f"SMB_MOUNTS='//tower.example/video={folder}/a //nas.example/video={folder}/b'\n"
                           f"SMB_LOGINS='{logins}'\n")
            argv = ["smb-mount.py", "--env", str(env), "--rbw", "rbw", "--profile", "ann-mac"]
            with mock.patch.object(sys, "argv", argv), mock.patch.object(smb_mount, "reachable", return_value=True), \
                    mock.patch.object(vault, "unlocked", return_value=True), \
                    mock.patch.object(vault, "read_named", side_effect=lambda _, name: items.get(name)), \
                    mock.patch.object(vault, "read", side_effect=lambda _, item, profile: items.get(f"{item}/{profile}")), \
                    mock.patch.object(smb_mount.subprocess, "run", side_effect=run), \
                    mock.patch("sys.stdout", io.StringIO()), mock.patch("sys.stderr", io.StringIO()):
                try:
                    smb_mount.main()
                    return urls, None
                except SystemExit as error:
                    return urls, error.code

    def test_each_host_uses_its_own_login_and_others_the_profile_login(self):
        items = {"My NAS": {"username": "ann", "password": "n"}, "smb/ann-mac": {"username": "ann", "password": "d"}}
        urls, error = self.mount("nas.example=My NAS", items)
        self.assertEqual(urls, ["//ann:d@tower.example/video", "//ann:n@nas.example/video"])
        self.assertIsNone(error)

    def test_mount_errors_never_show_the_password(self):
        # Seen on macOS: "mount error: //ann:p%40ss@nas/video: File exists".
        for password in ("p@ss/w", "plain"):
            error = f"mount error: {smb_mount.url('//nas/video', 'ann', password)}: File exists ({password})"
            shown = smb_mount.redact(error, password)
            self.assertEqual(shown, "mount error: //ann:***@nas/video: File exists (***)")

    def test_a_missing_login_does_not_stop_the_other_servers(self):
        urls, error = self.mount("tower.example=gone; nas.example=My NAS", {"My NAS": {"username": "ann", "password": "n"}})
        self.assertEqual(urls, ["//ann:n@nas.example/video"])
        self.assertEqual(error, "some shares did not mount")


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

import importlib.util
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()

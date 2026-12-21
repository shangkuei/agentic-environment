import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("update-inputs.py")
spec = importlib.util.spec_from_file_location("update_inputs", SCRIPT)
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)

OLD, NEW, KEEP = "a" * 40, "b" * 40, "c" * 40
LOCK = {"nixpkgs": {"original": {"owner": "NixOS", "repo": "nixpkgs"}},
        "home-manager": {"original": {"owner": "nix-community", "repo": "home-manager"}}}
VERSIONS = {"nix-installer": {}, "nix-inputs": {
    "nixpkgs": {"release": "nixpkgs-26.05-darwin", "rev": OLD},
    "home-manager": {"release": "release-26.05", "rev": KEEP}}}


class UpdateInputsTests(unittest.TestCase):
    def test_moves_only_inputs_whose_branch_advanced(self):
        heads = {"nixpkgs": NEW, "home-manager": KEEP}
        with patch.object(updater, "branch_head", lambda owner, repo, branch: heads[repo]):
            flake, versions, changes = updater.bump(f"nixpkgs/{OLD} home-manager/{KEEP}", VERSIONS, LOCK)
        self.assertEqual(flake, f"nixpkgs/{NEW} home-manager/{KEEP}")
        self.assertEqual(versions["nix-inputs"]["nixpkgs"]["rev"], NEW)
        self.assertEqual(versions["nix-inputs"]["home-manager"]["rev"], KEEP)
        self.assertEqual(changes, [("nixpkgs", OLD, NEW)])
        self.assertEqual(VERSIONS["nix-inputs"]["nixpkgs"]["rev"], OLD)  # input left unchanged

    def test_refuses_ambiguous_flake_revision(self):
        # Replacing a revision that appears twice could move an unrelated pin.
        with patch.object(updater, "branch_head", lambda owner, repo, branch: NEW):
            with self.assertRaises(SystemExit):
                updater.bump(f"{OLD} {OLD} {KEEP}", VERSIONS, LOCK)


if __name__ == "__main__":
    unittest.main()

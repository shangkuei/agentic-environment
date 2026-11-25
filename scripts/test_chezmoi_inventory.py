"""Behavior checks for non-reading boundaries and source/writer mapping."""
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("chezmoi_inventory", Path(__file__).with_name("inventory-chezmoi.py"))
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class InventoryBoundaries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_source_reader_refuses_symlink_before_content_open(self):
        secret = self.root / "private-config"
        secret.write_text("test-only-private-content")
        source = self.root / "control.tmpl"
        source.symlink_to(secret)
        with patch.object(inventory.os, "open", side_effect=AssertionError("must not open")) as opened:
            with self.assertRaises(inventory.InventoryError):
                inventory.source_text(source)
        opened.assert_not_called()

    def test_physical_control_link_is_refused_before_metadata_commands(self):
        source = self.root / "source"
        source.mkdir()
        private = self.root / "private-config"
        private.write_text("test-only-private-content")
        (source / ".chezmoiexternal.toml.tmpl").symlink_to(private)
        with self.assertRaises(inventory.InventoryError):
            inventory.preflight_source_tree(source)

    def test_ordinary_physical_source_link_is_metadata_only(self):
        source = self.root / "source"
        source.mkdir()
        private = self.root / "private-config"
        private.write_text("test-only-private-content")
        link = source / "CLAUDE.md"
        link.symlink_to(private)
        with patch.object(inventory.os, "open", side_effect=AssertionError("must not open")) as opened:
            links = inventory.preflight_source_tree(source)
            self.assertEqual(inventory.source_scan_text(link), "")
        opened.assert_not_called()
        self.assertEqual(links[0]["source"], "CLAUDE.md")
        self.assertEqual(links[0]["metadata"]["target"], str(private))
        self.assertNotIn("sha256", links[0]["metadata"])
        self.assertIn("retain", links[0]["disposition"])

    def test_secret_metadata_never_reads_content(self):
        secret = self.root / "credential"
        secret.write_text("test-only-secret")
        with patch.object(Path, "read_bytes", side_effect=AssertionError("must not read")):
            value = inventory.metadata(secret, False)
        self.assertEqual(value["type"], "file")
        self.assertNotIn("sha256", value)
        self.assertIn("hashOmitted", value)

    def test_private_key_symlink_referent_is_never_read(self):
        secret = self.root / "private-key"
        secret.write_text("test-only-key")
        link = self.root / "managed-link"
        link.symlink_to(secret)
        with patch.object(Path, "read_bytes", side_effect=AssertionError("must not follow")):
            value = inventory.metadata(link, True)
        self.assertEqual(value["target"], str(secret))
        self.assertEqual(value["type"], "symlink")
        self.assertNotIn("sha256", value)

    def test_plain_file_hash_matches_actual_bytes(self):
        path = self.root / "plain"
        path.write_bytes(b"fixture config\n")
        self.assertEqual(inventory.metadata(path)["sha256"], hashlib.sha256(b"fixture config\n").hexdigest())

    def test_exact_nested_parents_do_not_cover_sibling_canary(self):
        self.assertEqual(inventory.exact_ancestors("dot_config/nvim/exact_lua/exact_plugins/tool.lua"),
                         [".config/nvim/lua", ".config/nvim/lua/plugins"])
        self.assertEqual(inventory.exact_ancestors("dot_config/nvim/dot_stylua.toml"), [])

    def test_secret_capable_templates_are_not_hashable(self):
        self.assertFalse(inventory.classification(".config/zed/settings.json", "settings.json.tmpl")[1])
        self.assertFalse(inventory.classification(".gemini/settings.json")[1])
        self.assertFalse(inventory.classification(".ssh/id_ed25519")[1])

    def test_git_headers_and_ssh_proxy_sources_are_credential_capable(self):
        # Both can embed credentials even though their usual purpose is public config.
        for target in (".gitconfig", ".config/ssh/config", ".config/ssh/includes/company.conf", ".ssh/config"):
            secrecy, may_hash = inventory.classification(target)
            self.assertEqual(secrecy, "credential-capable-git-ssh-config")
            self.assertFalse(may_hash)
        for target in (".config/ssh/known_hosts", ".config/ssh/allowed_signers"):
            self.assertTrue(inventory.classification(target)[1])

    def test_external_parser_records_conditional_without_fetching(self):
        text = '[".config/theme"]\ntype="file"\nurl="https://example.test/theme"\nrefreshPeriod="168h"\n{{ if .msf.enabled }}\n[".config/zsh-completion/_msfconsole"]\ntype="file"\nurl="https://example.test/completion"\n{{ end }}\n'
        values = inventory.parse_externals(text)
        self.assertEqual(len(values), 2)
        self.assertEqual(values[1]["declaredCondition"], "msf.enabled")
        self.assertFalse(values[0]["remoteRevisionVerified"])

    def test_dynamic_external_url_is_refused_instead_of_misreported(self):
        text = '[".config/theme"]\ntype="file"\nurl="https://example.test/{{ .token }}"\n'
        with self.assertRaises(inventory.InventoryError):
            inventory.parse_externals(text)

    def test_script_scan_records_destructive_scope_without_execution(self):
        value = inventory.script_effects("run_onchange_before_bootstrap_linux.sh.tmpl",
                                         "# periodic-update-hash: templated\nrm -rf ~/.config/nvim\ncurl https://example.test/install\n")
        self.assertTrue(value["autoRunOnApply"])
        self.assertEqual(value["platform"], "linux")
        self.assertIn("recursive-removal", [x["kind"] for x in value["effects"]])
        self.assertFalse(value["executedByInventory"])

    def test_custom_config_hooks_are_refused_before_metadata_cli(self):
        config = self.root / "chezmoi.toml"
        config.write_text('[hooks.read-source-state.pre]\ncommand="credential-helper"\n')
        with self.assertRaises(inventory.InventoryError):
            inventory.local_config_summary(config)

    def test_report_cannot_overwrite_source_or_managed_directory(self):
        source = self.root / "source"
        source.mkdir()
        managed = self.root / "managed"
        managed.mkdir()
        with self.assertRaises(inventory.InventoryError):
            inventory.validate_output(source / "report.json", source, [])
        with self.assertRaises(inventory.InventoryError):
            inventory.validate_output(managed / "new-report.json", source, [], [managed])
        link = self.root / "report-link"
        link.symlink_to(self.root / "other")
        with self.assertRaises(inventory.InventoryError):
            inventory.validate_output(link, source, [])


if __name__ == "__main__":
    unittest.main()

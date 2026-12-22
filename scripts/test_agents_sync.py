"""The owner's rule: an agent file changed by an app or by hand is never overwritten unreviewed."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("agents_sync", Path(__file__).with_name("agents-sync.py"))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class AgentsSync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.home, self.config = root / "home", root / "config"
        (self.config / "local").mkdir(parents=True)
        (self.config / "targets.json").write_text(json.dumps([
            {"target": "~/.claude/CLAUDE.md", "parts": ["preferences.md", "claude-tail.md"]},
            {"target": "~/.claude/settings.json", "parts": ["local/settings.json"]},
        ]))
        (self.config / "preferences.md").write_text("shared\n")
        (self.config / "claude-tail.md").write_text("claude\n")
        (self.config / "local" / "settings.json").write_text('{"theme": "dark"}\n')
        env = patch.dict(os.environ, {"HOME": str(self.home), "XDG_STATE_HOME": str(root / "state")})
        env.start()
        self.addCleanup(env.stop)
        self.instructions = self.home / ".claude" / "CLAUDE.md"
        self.settings = self.home / ".claude" / "settings.json"

    def run_sync(self, command, answers=""):
        with patch("builtins.input", side_effect=list(answers) or EOFError), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = sync.main([command, "--config", str(self.config)])
        return code, out.getvalue()

    def test_missing_targets_are_written_from_joined_parts(self):
        self.run_sync("apply")
        self.assertEqual(self.instructions.read_text(), "shared\nclaude\n")
        self.assertEqual(self.run_sync("check")[0], 0)

    def test_existing_unmanaged_file_waits_for_review(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"theme": "light"}\n')
        self.run_sync("apply")
        self.assertEqual(self.settings.read_text(), '{"theme": "light"}\n')

    def test_write_decision_is_carried_out_by_apply(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"theme": "light"}\n')
        self.run_sync("review", "w")  # only settings.json asks; CLAUDE.md is missing
        self.assertEqual(self.settings.read_text(), '{"theme": "light"}\n', "review itself must not write")
        self.run_sync("apply")
        self.assertEqual(self.settings.read_text(), '{"theme": "dark"}\n')

    def test_skip_decision_leaves_the_file(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"theme": "light"}\n')
        self.run_sync("review", "s")
        self.run_sync("apply")
        self.assertEqual(self.settings.read_text(), '{"theme": "light"}\n')

    def test_app_edit_after_write_becomes_pending(self):
        self.run_sync("apply")
        self.settings.write_text('{"theme": "dark", "hooks": {}}\n')  # e.g. Orca installs hooks
        (self.config / "local" / "settings.json").write_text('{"theme": "blue"}\n')
        self.run_sync("apply")
        self.assertEqual(self.settings.read_text(), '{"theme": "dark", "hooks": {}}\n')

    def test_source_change_applies_when_target_is_untouched(self):
        self.run_sync("apply")
        (self.config / "preferences.md").write_text("shared v2\n")
        self.run_sync("apply")
        self.assertEqual(self.instructions.read_text(), "shared v2\nclaude\n")

    def test_decision_goes_stale_when_the_file_changes_again(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"theme": "light"}\n')
        self.run_sync("review", "w")
        self.settings.write_text('{"theme": "light", "orca": 2}\n')  # rewritten between review and switch
        self.run_sync("apply")
        self.assertEqual(self.settings.read_text(), '{"theme": "light", "orca": 2}\n')

    def test_decision_goes_stale_when_the_source_changes(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"theme": "light"}\n')
        self.run_sync("review", "w")
        (self.config / "local" / "settings.json").write_text('{"theme": "unreviewed"}\n')
        self.run_sync("apply")
        self.assertEqual(self.settings.read_text(), '{"theme": "light"}\n')

    def test_import_copies_live_file_into_single_part_source(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"theme": "light"}\n')
        self.run_sync("review", "i")
        self.assertEqual((self.config / "local" / "settings.json").read_text(), '{"theme": "light"}\n')
        self.assertEqual(self.run_sync("check")[1].count(sync.IN_SYNC), 1)

    def test_import_is_refused_for_joined_sources(self):
        self.instructions.parent.mkdir(parents=True)
        self.instructions.write_text("edited\n")
        self.run_sync("review", "il")  # CLAUDE.md ignores "i"; settings.json is missing
        self.assertEqual((self.config / "preferences.md").read_text(), "shared\n")

    def test_write_keeps_the_existing_file_mode(self):
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text("{}\n")
        self.settings.chmod(0o640)
        self.run_sync("review", "w")
        self.run_sync("apply")
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o640)

    def test_activation_reads_local_parts_from_the_checkout_folder(self):
        # Activation passes the reviewed store copy as --config; ignored files live in the checkout.
        checkout = self.config.parent / "checkout-local"
        checkout.mkdir()
        (checkout / "settings.json").write_text('{"theme": "checkout"}\n')
        with contextlib.redirect_stdout(io.StringIO()):
            sync.main(["apply", "--config", str(self.config), "--local", str(checkout)])
        self.assertEqual(self.settings.read_text(), '{"theme": "checkout"}\n')

    def selected_sync(self, env_text):
        (self.config / "targets.json").write_text(json.dumps([
            {"target": "~/.claude/CLAUDE.md", "parts": ["preferences.md", sync.SELECTED_PART, "claude-tail.md"]}]))
        (self.config / "preferences").mkdir(exist_ok=True)
        (self.config / "preferences" / "zh.md").write_text("zh\n")
        (self.config / "preferences" / "squash.md").write_text("squash\n")
        env = self.config.parent / "local.env"
        env.write_text(env_text)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            sync.main(["apply", "--config", str(self.config), "--env", str(env)])
        return out.getvalue()

    def test_selected_preferences_join_in_the_chosen_order(self):
        # Optional preferences are chosen per machine in local.env, never in the shared file.
        self.selected_sync("AGENT_PREFERENCES='squash zh'\n")
        self.assertEqual(self.instructions.read_text(), "shared\nsquash\nzh\nclaude\n")

    def test_unselected_preferences_are_left_out(self):
        self.selected_sync("")
        self.assertEqual(self.instructions.read_text(), "shared\nclaude\n")

    def test_unknown_preference_warns_and_the_rest_still_apply(self):
        # A typo must not leave the instructions unwritten.
        out = self.selected_sync("AGENT_PREFERENCES='zh typo'\n")
        self.assertEqual(self.instructions.read_text(), "shared\nzh\nclaude\n")
        self.assertIn("unknown AGENT_PREFERENCES typo", out)

    def test_unreadable_local_env_leaves_the_instructions_as_they_are(self):
        # A typo elsewhere in local.env must not strip the chosen preferences from the live file.
        self.selected_sync("AGENT_PREFERENCES='zh'\n")
        out = self.selected_sync("AGENT_PREFERENCES='zh'\nSMB_MOUNT=typo\n")
        self.assertEqual(self.instructions.read_text(), "shared\nzh\nclaude\n")
        self.assertIn("left as they are", out)

    def test_repeated_preference_is_added_once(self):
        self.selected_sync("AGENT_PREFERENCES='zh zh'\n")
        self.assertEqual(self.instructions.read_text(), "shared\nzh\nclaude\n")

    def test_real_parts_join_with_one_blank_line_between_sections(self):
        # Every part ends with a blank line and starts with its heading, so sections never run together.
        config = Path(__file__).resolve().parent.parent / "config" / "agents"
        names = sorted(path.stem for path in (config / "preferences").glob("*.md"))
        target = next(t for t in sync.load_targets(config, config / "local", selected=names)
                      if t.name == "~/.claude/CLAUDE.md")
        text = target.source().decode()
        self.assertNotIn("\n\n\n", text)
        for heading in ("## Language", "## Asking", "## Pull requests", "## Claude Code specifics"):
            self.assertIn("\n\n" + heading + "\n", text)

    def test_missing_local_folder_skips_only_its_targets(self):
        # A fresh host has no local files yet; the switch must still write the instructions.
        with contextlib.redirect_stdout(io.StringIO()) as out:
            sync.main(["apply", "--config", str(self.config), "--local", str(self.config / "absent")])
        self.assertTrue(self.instructions.exists())
        self.assertFalse(self.settings.exists())
        self.assertIn(sync.NO_SOURCE, out.getvalue())

    def test_check_counts_hook_commands_by_installer(self):
        (self.config / "local" / "settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [
            {"command": "sh ~/.orca/agent-hooks/claude-hook.sh"},
            {"command": "rex __internal session-start"},
            {"command": "my-hook.sh"}]}]}}))
        self.run_sync("apply")
        code, out = self.run_sync("check")
        self.assertEqual(code, 0)
        self.assertIn("Orca 1, other 1, rex 1", out)


if __name__ == "__main__":
    unittest.main()


class VaultPlaceholders(unittest.TestCase):
    """Secrets come from Vaultwarden and must never reach the repository copy."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.home, self.config = root / "home", root / "config"
        self.config.mkdir()
        (self.config / "targets.json").write_text(json.dumps([{"target": "~/zed.json", "parts": ["zed.json"]}]))
        self.part = self.config / "zed.json"
        self.part.write_text('{"token": "{{vault:zed/github_token}}"}\n')
        self.live = self.home / "zed.json"
        env = patch.dict(os.environ, {"HOME": str(self.home), "XDG_STATE_HOME": str(root / "state")})
        env.start()
        self.addCleanup(env.stop)

    def run_sync(self, command, answers="", secret="s3cret"):
        values = {("zed", "github_token"): secret}
        with patch.object(sync.Vault, "field", lambda vault, item, name: values.get((item, name))), \
                patch("builtins.input", side_effect=list(answers) or EOFError), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = sync.main([command, "--config", str(self.config)])
        return code, out.getvalue()

    def test_apply_fills_the_secret(self):
        self.run_sync("apply")
        self.assertEqual(self.live.read_text(), '{"token": "s3cret"}\n')

    def test_locked_vault_leaves_the_live_file_alone(self):
        self.home.mkdir()
        self.live.write_text('{"token": "old"}\n')
        _, out = self.run_sync("apply", secret=None)
        self.assertEqual(self.live.read_text(), '{"token": "old"}\n')
        self.assertIn("source missing", out)

    def test_review_diff_and_import_hide_the_secret(self):
        self.run_sync("apply")
        self.live.write_text('{"token": "s3cret", "theme": "dark"}\n')  # the app added a setting
        _, out = self.run_sync("review", "i")
        self.assertNotIn("s3cret", out)
        self.assertEqual(self.part.read_text(), '{"token": "{{vault:zed/github_token}}", "theme": "dark"}\n')

    def test_import_refuses_a_secret_changed_in_the_app(self):
        self.run_sync("apply")
        self.live.write_text('{"token": "new-token"}\n')
        self.run_sync("review", "i")
        self.assertNotIn("new-token", self.part.read_text())

"""Behavior checks for the Orca task-folder setup script and its scoped guard wrapper."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("orca_workspace_setup", HERE / "orca-workspace-setup.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)
WRAPPER = HERE / "scoped_agent_guard.py"

# Stand-in guard: records what it received and blocks, so a test can tell whether it ran.
FAKE_GUARD = """import json, os, sys
event = json.load(sys.stdin)
print(json.dumps({"cwd": event["cwd"], "project": os.environ["CLAUDE_PROJECT_DIR"]}))
sys.exit(2)
"""


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.member("env", {"AGENTS.md": "env rules"})
        self.member("context", {"AGENTS.md": "ctx", "scripts/check-doc-translations.py": ""})
        self.member("skills", {"AGENTS.md": "x", "CLAUDE.md": "@AGENTS.md", "scripts/agent_guard.py": FAKE_GUARD})
        self.manifest(["env", "context", "skills"])

    def member(self, name, files):
        for rel, text in files.items():
            path = self.root / name / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def manifest(self, rels):
        members = [{"relativePath": rel} for rel in rels]
        (self.root / setup.MANIFEST).write_text(json.dumps({"members": members}))

    def run_setup(self):
        return setup.write_all(self.root, setup.planned_files(self.root))


class SetupScript(Workspace):
    def test_claude_md_imports_each_member_preferring_its_claude_md(self):
        self.run_setup()
        text = (self.root / "CLAUDE.md").read_text()
        self.assertIn("@env/AGENTS.md\n@context/AGENTS.md\n@skills/CLAUDE.md\n", text)

    def test_hooks_follow_the_members_that_define_them(self):
        self.run_setup()
        hooks = json.loads((self.root / ".claude/settings.json").read_text())["hooks"]
        self.assertEqual(['python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/scoped_agent_guard.py" "skills"'],
                         [h["command"] for e in hooks["PreToolUse"] for h in e["hooks"]])
        self.assertEqual(['python3 "$CLAUDE_PROJECT_DIR/context/scripts/check-doc-translations.py" --agent-stop'],
                         [h["command"] for e in hooks["Stop"] for h in e["hooks"]])
        self.assertTrue((self.root / setup.WRAPPER_TARGET).is_file())

    def test_without_hooks_settings_only_share_the_memory_folder(self):
        self.manifest(["env"])
        self.assertEqual({"CLAUDE.md", "AGENTS.md", ".claude/settings.json"}, set(self.run_setup()))
        config = json.loads((self.root / ".claude/settings.json").read_text())
        self.assertEqual({"autoMemoryDirectory": setup.MEMORY_DIRECTORY}, config)

    def test_every_workspace_shares_one_memory_folder(self):
        # Claude keys memory by folder; a fixed folder keeps it across task workspaces.
        self.run_setup()
        config = json.loads((self.root / ".claude/settings.json").read_text())
        self.assertEqual(setup.MEMORY_DIRECTORY, config["autoMemoryDirectory"])

    def test_agents_md_inlines_member_rules_preferring_agents_md(self):
        # Codex and agy don't expand @ imports, and agy never reads CLAUDE.md.
        self.run_setup()
        text = (self.root / "AGENTS.md").read_text()
        self.assertIn("## `env/AGENTS.md`", text)
        self.assertIn("env rules", text)
        self.assertIn("## `skills/AGENTS.md`", text)
        self.assertNotIn("@", text)

    def test_rerun_changes_nothing(self):
        self.run_setup()
        self.assertEqual({"unchanged"}, set(self.run_setup().values()))

    def test_differing_file_blocks_every_write(self):
        (self.root / "CLAUDE.md").write_text("owner notes")
        with self.assertRaisesRegex(setup.SetupError, "CLAUDE.md"):
            self.run_setup()
        self.assertEqual("owner notes", (self.root / "CLAUDE.md").read_text())
        self.assertFalse((self.root / ".claude").exists())

    def test_rerun_refreshes_files_after_a_member_changes(self):
        # The inlined AGENTS.md must follow member edits, or Codex and agy act on stale rules.
        self.run_setup()
        (self.root / "env/AGENTS.md").write_text("new env rules")
        self.assertEqual("refreshed", self.run_setup()["AGENTS.md"])
        self.assertIn("new env rules", (self.root / "AGENTS.md").read_text())

    def test_hand_edited_generated_file_is_kept(self):
        self.run_setup()
        (self.root / "AGENTS.md").write_text("owner notes")
        (self.root / "env/AGENTS.md").write_text("new env rules")
        with self.assertRaisesRegex(setup.SetupError, "AGENTS.md"):
            self.run_setup()
        self.assertEqual("owner notes", (self.root / "AGENTS.md").read_text())

    def test_oversized_agents_md_says_so_at_the_top(self):
        # agy cuts the end silently; the warning must be where the agent reads.
        self.member("env", {"AGENTS.md": "x" * (setup.AGENTS_MD_LIMIT + 1)})
        self.run_setup()
        head = (self.root / "AGENTS.md").read_text()[:600]
        self.assertIn("> Warning: this file is", head)

    def test_rejects_member_paths_that_could_break_hook_commands(self):
        # Paths are pasted into shell hook commands.
        (self.root / 'a"$(x)').mkdir()
        self.manifest(['a"$(x)'])
        with self.assertRaisesRegex(setup.SetupError, "may only use"):
            self.run_setup()

    def test_file_from_before_the_record_blocks(self):
        # Workspaces made by the older script have no record; their files are the owner's to remove.
        (self.root / "AGENTS.md").write_text("older generated rules")
        with self.assertRaisesRegex(setup.SetupError, "AGENTS.md"):
            self.run_setup()

    def test_member_symlink_out_of_the_workspace_is_rejected(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        (self.root / "link").symlink_to(outside.name)
        self.manifest(["link"])
        with self.assertRaisesRegex(setup.SetupError, "outside the workspace"):
            self.run_setup()

    def test_requires_orca_manifest(self):
        (self.root / setup.MANIFEST).unlink()
        with self.assertRaisesRegex(setup.SetupError, "not an Orca task-folder"):
            self.run_setup()

    def test_rejects_member_outside_workspace(self):
        self.manifest(["../elsewhere"])
        with self.assertRaisesRegex(setup.SetupError, "outside the workspace"):
            self.run_setup()


class ScopedGuard(Workspace):
    def guard(self, command, cwd):
        event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        return subprocess.run([sys.executable, str(WRAPPER), "skills"], input=json.dumps(event),
                              capture_output=True, text=True, env=env)

    def test_other_checkouts_skip_the_guard(self):
        # Their repos have no .githooks, so the real guard would block every commit there.
        result = self.guard("git commit -m 'docs: x'", self.root / "env")
        self.assertEqual(0, result.returncode)
        self.assertEqual("", result.stdout)

    def test_member_cwd_runs_the_guard_against_the_member(self):
        result = self.guard("git commit -m x", self.root / "skills" / "scripts")
        self.assertEqual(2, result.returncode)
        self.assertEqual({"cwd": str(self.root / "skills"), "project": str(self.root / "skills")},
                         json.loads(result.stdout))

    def test_command_naming_member_from_root_runs_the_guard(self):
        result = self.guard("cd skills && git commit --no-verify -m x", self.root)
        self.assertEqual(2, result.returncode)
        self.assertEqual(str(self.root / "skills"), json.loads(result.stdout)["cwd"])

    def test_member_named_next_to_shell_punctuation_runs_the_guard(self):
        # A redirect or subshell right after the name must not hide the commit from the guard.
        for command in ("cd skills>/dev/null && git commit --no-verify -m x", "pushd skills>/dev/null; git push",
                        "(cd skills && git commit -m x)"):
            with self.subTest(command=command):
                self.assertEqual(2, self.guard(command, self.root).returncode)

    def test_longer_folder_name_does_not_match_the_member(self):
        # "skills" must not match "skills-context"; that commit belongs to another repo.
        (self.root / "skills-context").mkdir()
        result = self.guard("cd skills-context && git commit -m x", self.root)
        self.assertEqual(0, result.returncode)

    def test_unreadable_event_blocks(self):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        result = subprocess.run([sys.executable, str(WRAPPER), "skills"], input="not json",
                                capture_output=True, text=True, env=env)
        self.assertEqual(2, result.returncode)
        self.assertIn("blocking to be safe", result.stderr)


if __name__ == "__main__":
    unittest.main()

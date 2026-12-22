import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).with_name("local-settings.py")
spec = importlib.util.spec_from_file_location("local_settings", SCRIPT)
local = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)


def run(env_text, home, *extra):
    env = home / "local.env"
    if env_text is not None:
        env.write_text(env_text)
    return subprocess.run([sys.executable, "-B", str(SCRIPT), "--env", str(env), "--home", str(home), *extra],
                          text=True, capture_output=True, check=True).stdout


class LocalSettingsTests(unittest.TestCase):
    def test_reads_the_quoting_the_bootstrap_wizard_writes(self):
        # write_env stores KEY='value' and escapes single quotes as '\''.
        values = local.parse_env("GIT_USER_NAME='Kuei, O'\\''Chen'\nexport GIT_USER_EMAIL=me@example.com\n")
        self.assertEqual(values, {"GIT_USER_NAME": "Kuei, O'Chen", "GIT_USER_EMAIL": "me@example.com"})
        self.assertEqual(local.parse_env(local.to_env(values)), values)

    def test_rejects_typos(self):
        with self.assertRaises(ValueError):
            local.parse_env("GIT_USER_EMIAL=b\n")

    def test_vault_items_map_to_env_keys(self):
        entry = {"data": {"username": "me@example.com"},
                 "fields": [{"name": "name", "value": "Kuei"}, {"name": "unrelated", "value": "x"}]}
        self.assertEqual(local.from_vault("git-identity", local.vault_items.fields(entry)), {"GIT_USER_EMAIL": "me@example.com", "GIT_USER_NAME": "Kuei"})
        ssh = {"data": {}, "fields": [{"name": "agent_keys", "value": "~/.ssh/a ~/.ssh/b"}]}
        self.assertEqual(local.from_vault("ssh", local.vault_items.fields(ssh)), {"SSH_AGENT_KEYS": "~/.ssh/a ~/.ssh/b"})

    def test_agent_preferences_come_from_the_vault(self):
        # A new machine's local.env is built from the vault; without this its agents would
        # silently miss the owner's preferences (language, asking style).
        entry = {"data": {}, "fields": [{"name": "preferences", "value": "traditional-chinese ask-tool"}]}
        self.assertEqual(local.from_vault("agent-preferences", local.vault_items.fields(entry)),
                         {"AGENT_PREFERENCES": "traditional-chinese ask-tool"})

    def test_extra_ssh_hosts_come_from_the_ssh_item_and_survive_local_env(self):
        # Per-machine hosts (lab boxes, CTF ranges) are personal: they live in ssh/<profile>,
        # and local.env must keep the multi-line text so a locked vault does not drop them.
        hosts = "Host rpi4b-*\n  User pi\n  ForwardAgent yes\n"
        ssh = {"data": {}, "fields": [{"name": "hosts", "value": hosts}]}
        self.assertEqual(local.from_vault("ssh", local.vault_items.fields(ssh)), {"SSH_HOSTS": hosts})
        values = {"SSH_HOSTS": hosts, "GIT_USER_NAME": "a"}
        self.assertEqual(local.parse_env(local.to_env(values)), values)
        self.assertEqual(len(local.to_env(values).splitlines()), 3)  # header + one line per key

    def test_extra_ssh_hosts_follow_the_github_block(self):
        text = local.ssh_config({"SSH_GITHUB_IDENTITY": "/k", "SSH_HOSTS": "Host lab\n  User me"})
        self.assertEqual(text, "Host github.com\n  IdentityFile /k\n\nHost lab\n  User me\n")
        self.assertEqual(local.ssh_config({"SSH_HOSTS": "Host lab\n"}), "Host lab\n")

    def test_signing_key_is_configured_but_commits_are_unsigned_by_default(self):
        # A YubiKey-resident key would make every commit need the key; a repo opts in
        # with `git config commit.gpgsign true`, using the key configured here.
        base = {"GIT_USER_NAME": "a", "GIT_USER_EMAIL": "b"}
        self.assertNotIn("user.signingKey", dict(local.git_identity(base)))
        signed = dict(local.git_identity({**base, "GIT_SIGNING_KEY": "~/.ssh/key.pub"}))
        self.assertEqual(signed["gpg.format"], "ssh")
        self.assertEqual(signed["commit.gpgSign"], "false")
        self.assertFalse(signed["user.signingKey"].startswith("~"))  # git does not expand it

    def test_writes_every_output_from_local_env(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            (home / "sign.pub").write_text("ssh-ed25519 AAAA test\n")
            out = run(f"GIT_USER_NAME='Name \"Q\"'\nGIT_USER_EMAIL=me@example.com\nGIT_SIGNING_KEY={home}/sign.pub\n"
                      f"GIT_ALLOWED_SIGNERS={home}/signers\nSSH_AGENT_KEYS='~/.ssh/a ~/.ssh/b'\n"
                      "SSH_GITHUB_IDENTITY=~/.ssh/gh\n", home)
            name = subprocess.run(["git", "config", "--file", str(home / ".config/git/identity"), "user.name"],
                                  text=True, capture_output=True, check=True).stdout.strip()
            self.assertEqual(name, 'Name "Q"')
            self.assertEqual((home / "signers").read_text(), "me@example.com ssh-ed25519 AAAA test\n")
            self.assertIn("Host github.com\n  IdentityFile /", (home / ".ssh/config.local").read_text())
            keys = (home / ".config/agentic-environment/ssh-agent-keys").read_text().splitlines()
            self.assertEqual(len(keys), 2)
            self.assertIn("2 agent key paths", out)

    def test_default_allowed_signers_stays_under_home(self):
        # A dry run with --home must never touch the real ~/.ssh.
        with TemporaryDirectory() as folder:
            home = Path(folder)
            (home / "sign.pub").write_text("ssh-ed25519 AAAA test\n")
            run(f"GIT_USER_NAME=n\nGIT_USER_EMAIL=me@example.com\nGIT_SIGNING_KEY={home}/sign.pub\n", home)
            self.assertTrue((home / ".ssh/allowed_signers").is_file())

    def test_ask_keeps_current_values_on_empty_answers(self):
        # Rerunning the wizard must not wipe what the user typed last time.
        answers = iter(["", "new@example.com"] + [""] * (len(local.QUESTIONS) - 2))
        values = local.ask({"GIT_USER_NAME": "Ann", "GIT_USER_EMAIL": "old@example.com"},
                                    read=lambda _prompt: next(answers))
        self.assertEqual(values, {"GIT_USER_NAME": "Ann", "GIT_USER_EMAIL": "new@example.com"})

    def test_picked_preferences_replace_the_typed_answer(self):
        # With the picker, the last question is a list, not a prompt.
        answers = iter([""] * (len(local.QUESTIONS) - 1))
        values = local.ask({"AGENT_PREFERENCES": "ask-tool"}, read=lambda _prompt: next(answers),
                           pick=lambda current, choices: "squash-merge")
        self.assertEqual(values["AGENT_PREFERENCES"], "squash-merge")

    def test_cancelled_picker_keeps_and_none_clears(self):
        for picked, expected in ((None, "ask-tool"), ("", None)):
            answers = iter([""] * (len(local.QUESTIONS) - 1))
            values = local.ask({"AGENT_PREFERENCES": "ask-tool"}, read=lambda _prompt: next(answers),
                               pick=lambda current, choices: picked)
            self.assertEqual(values.get("AGENT_PREFERENCES"), expected)

    def test_picker_ticks_current_names_and_reads_fzf_output(self):
        choices = [("ask-tool", "Ask"), ("squash-merge", "Squash"), ("traditional-chinese", "Zh")]
        calls = []

        def fake_fzf(command, input, **_):
            calls.append((command, input))
            return subprocess.CompletedProcess(command, 0, stdout="traditional-chinese\tZh\nask-tool\tAsk\n")

        self.assertEqual(local.pick_preferences("squash-merge", choices, run=fake_fzf), "ask-tool traditional-chinese")
        command, items = calls[0]
        self.assertIn("--bind=start:pos(3)+select+first", command)   # squash-merge, after "none"
        self.assertTrue(items.startswith("none\t"))

    def test_picker_none_entry_clears_and_escape_keeps(self):
        choices = [("ask-tool", "Ask")]
        done = lambda out, code=0: (lambda command, input, **_: subprocess.CompletedProcess(command, code, stdout=out))
        self.assertEqual(local.pick_preferences("ask-tool", choices, run=done("none\tselect nothing\n")), "")
        self.assertIsNone(local.pick_preferences("ask-tool", choices, run=done("", 130)))

    def test_asked_values_round_trip_through_local_env(self):
        values = {"GIT_USER_NAME": "Ann O'Neil", "SSH_AGENT_KEYS": "~/.ssh/a ~/.ssh/b"}
        self.assertEqual(local.parse_env(local.to_env(values)), values)

    def test_invalid_env_warns_and_keeps_current_files(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            identity = home / ".config/git/identity"
            identity.parent.mkdir(parents=True)
            identity.write_text("[user]\n\tname = kept\n")
            out = run("GIT_USER_EMIAL=typo\n", home)  # exit 0: activation continues
            self.assertIn("warning", out)
            self.assertEqual(identity.read_text(), "[user]\n\tname = kept\n")

    def test_missing_env_and_vault_writes_nothing(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            out = run(None, home)
            self.assertIn("nothing in Vaultwarden", out)
            self.assertFalse((home / ".ssh").exists())


if __name__ == "__main__":
    unittest.main()

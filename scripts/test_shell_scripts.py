from pathlib import Path
import re
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).parent
# macOS /bin/bash 3.2 runs the bootstrap before Nix provides a newer bash. In a UTF-8 locale it
# reads the bytes of a following non-ASCII character (such as the full-width "）") as part of the
# variable name, so "$PROFILE）" fails with "unbound variable". Braces end the name explicitly.
UNBRACED_BEFORE_NON_ASCII = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*[^\x00-\x7f]")


class ShellScriptTests(unittest.TestCase):
    def test_variables_before_non_ascii_text_are_braced(self):
        for script in sorted(SCRIPTS.glob("*.sh")):
            for number, line in enumerate(script.read_text().splitlines(), 1):
                with self.subTest(script=script.name, line=number):
                    self.assertIsNone(UNBRACED_BEFORE_NON_ASCII.search(line), line)


    def test_chezmoi_env_file_is_read_only_on_linux(self):
        # A zsh4humans ~/.env.zsh left on a Mac ran `eval "$(ssh-agent)"` in every shell: 109 agents
        # piled up and each shell lost the shared agent. Linux chezmoi still needs the file.
        shell_nix = (SCRIPTS.parent / "modules/shell.nix").read_text()
        line = next(l.strip() for l in shell_nix.splitlines() if "source $HOME/.env.zsh" in l)
        with tempfile.TemporaryDirectory() as home:
            Path(home, ".env.zsh").write_text("print LOADED\n")
            def run(ostype):
                return subprocess.run(["zsh", "-fc", f"OSTYPE={ostype}; {line}; true"], env={"HOME": home},
                                      capture_output=True, text=True, check=True).stdout
            self.assertEqual(run("darwin25.0"), "")
            self.assertEqual(run("linux-gnu"), "LOADED\n")


if __name__ == "__main__":
    unittest.main()

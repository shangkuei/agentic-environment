from pathlib import Path
import re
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


if __name__ == "__main__":
    unittest.main()

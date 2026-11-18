import unittest
from title import normalize_title

class NormalizeTitleTests(unittest.TestCase):
    def test_trims_outer_whitespace(self):
        self.assertEqual(normalize_title("  Laptop setup  "), "Laptop setup")
    def test_collapses_runs_of_whitespace(self):
        self.assertEqual(normalize_title("Mac\tsetup\n  checks"), "Mac setup checks")
    def test_preserves_traditional_chinese(self):
        self.assertEqual(normalize_title("  環境  重現  "), "環境 重現")
    def test_rejects_blank_title(self):
        with self.assertRaises(ValueError): normalize_title(" \t\n")
    def test_preserves_punctuation(self):
        self.assertEqual(normalize_title("SQLite + Web: phase 1"), "SQLite + Web: phase 1")

if __name__ == "__main__": unittest.main()

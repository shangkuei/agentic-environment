"""Behavior checks for artifact/configuration bootstrap guards."""
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "herdr_baseline", Path(__file__).with_name("herdr-baseline.py"))
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


class BootstrapGuards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def archive(self, name, target=None):
        p = self.root / "fixture.tar.gz"
        with tarfile.open(p, "w:gz") as stream:
            item = tarfile.TarInfo(name)
            if target:
                item.type = tarfile.SYMTYPE
                item.linkname = target
                stream.addfile(item)
            else:
                item.size = 2
                stream.addfile(item, io.BytesIO(b"ok"))
        return p

    def programs(self):
        p = self.root / "source.json"
        p.write_text('{"programs":{"codex":{"run":["/opt/homebrew/bin/codex","--no-daemon"]}}}')
        return p

    def test_bad_hash_never_extracts(self):
        p = self.archive("bundle/data")
        out = self.root / "output"
        with self.assertRaises(baseline.BaselineError):
            baseline.extract_archive(p, out, "0" * 64)
        self.assertFalse(out.exists())

    def test_parent_path_cannot_escape(self):
        p = self.archive("../outside")
        out = self.root / "output"
        with self.assertRaises(baseline.BaselineError):
            baseline.extract_archive(p, out, baseline.digest(p))
        self.assertFalse(out.exists())
        self.assertFalse((self.root / "outside").exists())

    def test_symlink_cannot_escape(self):
        p = self.archive("bundle/link", "../../outside")
        out = self.root / "output"
        with self.assertRaises(tarfile.FilterError):
            baseline.extract_archive(p, out, baseline.digest(p))
        self.assertFalse(out.exists())

    def test_existing_staging_tree_is_never_merged(self):
        p = self.archive("bundle/data")
        out = self.root / "output"
        out.mkdir()
        marker = out / "existing"
        marker.write_text("preserve")
        with self.assertRaises(baseline.BaselineError):
            baseline.extract_archive(p, out, baseline.digest(p))
        self.assertEqual(marker.read_text(), "preserve")

    def test_identical_config_apply_is_a_noop(self):
        source = self.programs()
        destination = self.root / "programs.json"
        destination.write_bytes(source.read_bytes())
        before = destination.stat()
        self.assertEqual(baseline.install_programs(source, destination, True), "retained")
        after = destination.stat()
        self.assertEqual((before.st_ino, before.st_mtime_ns),
                         (after.st_ino, after.st_mtime_ns))

    def test_conflicting_config_preserves_user_bytes(self):
        source = self.programs()
        destination = self.root / "programs.json"
        destination.write_text('{"programs":{"other":{"run":["personal"]}}}')
        before = destination.read_bytes()
        with self.assertRaises(baseline.BaselineError):
            baseline.install_programs(source, destination, True)
        self.assertEqual(destination.read_bytes(), before)

    def test_foreign_command_link_is_preserved(self):
        foreign = self.root / "foreign"
        foreign.write_text("personal command")
        link = self.root / "hc"
        link.symlink_to(foreign)
        with self.assertRaises(baseline.BaselineError):
            baseline.ensure_link(link, self.root / "selected-core", True)
        self.assertEqual(link.resolve(), foreign.resolve())

    def test_new_config_and_link_are_repeatable(self):
        source = self.programs()
        destination = self.root / "config/programs.json"
        self.assertEqual(baseline.install_programs(source, destination), "would-create")
        self.assertFalse(destination.exists())
        baseline.install_programs(source, destination, True)
        self.assertEqual(destination.read_bytes(), source.read_bytes())
        selected = self.root / "core"
        selected.write_text("fixture")
        link = self.root / "bin/hc"
        baseline.ensure_link(link, selected, True)
        self.assertEqual(baseline.ensure_link(link, selected, True), "retained")


if __name__ == "__main__":
    unittest.main()

"""The release contract is an offline preview, not activation."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/release-contract/request.json"
COMMAND = ROOT / "scripts/release-plan.py"


def run(request):
    request = copy.deepcopy(request)
    manifest = request.pop("manifest")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        (root / "scripts").mkdir()
        (root / "config/release").mkdir(parents=True)
        command = root / "scripts/release-plan.py"
        command.write_bytes(COMMAND.read_bytes())
        path = root / "config/release/manifest-v1.json"
        path.write_text(json.dumps(manifest))
        return subprocess.run([sys.executable, "-I", "-S", "-B", str(command), "--manifest", str(path)],
                              input=json.dumps(request), text=True, capture_output=True, cwd=root)


class ReleasePlan(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(FIXTURE.read_text())
        self.request["manifest"] = json.loads((ROOT / "config/release/manifest-v1.json").read_text())
        self.request["manifest"]["exceptions"] = [{"capability": "herdr-app", "observed": "0.1.21", "reason": "Illustrative fixture exception only."}]

    def test_committed_manifest_preserves_existing_owners(self):
        manifest = json.loads((ROOT / "config/release/manifest-v1.json").read_text())
        self.assertEqual(manifest["exceptions"], [])
        reserved = {entry["destination"]: entry["owner"] for entry in manifest["ownership"] if entry["disposition"] == "reserved"}
        self.assertEqual(reserved, {"home:shell": "chezmoi", "home:ghostty-daily": "chezmoi",
                                    "home:codex-private": "local", "system:nix-installer": "nix-installer",
                                    "home:skills-daily": "local", "system:codex-executable": "homebrew",
                                    "system:herdr-app-core-lifecycle": "vendor", "home:chezmoi-other-files": "chezmoi",
                                    "home:vscode-settings-sync": "existing-owner"})

    def test_committed_manifest_is_read_by_the_command(self):
        request = json.loads(FIXTURE.read_text())
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(COMMAND), "--manifest",
                                 str(ROOT / "config/release/manifest-v1.json")],
                                input=json.dumps(request), text=True, capture_output=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["skill"]["blob"], "d8d89a3f8e1500d231a0d62504ebe79e78838df5")
        request["skill"]["revision"] = "56577eb4b77393d01604dbf6bc5c28f2b4c90382"
        rejected = subprocess.run([sys.executable, "-I", "-S", "-B", str(COMMAND), "--manifest",
                                   str(ROOT / "config/release/manifest-v1.json")],
                                  input=json.dumps(request), text=True, capture_output=True, cwd=ROOT)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("skill mismatch", rejected.stderr)

    def test_arbitrary_manifest_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            outside = Path(folder) / "private.json"
            outside.write_text("fixture private content")
            result = subprocess.run([sys.executable, "-I", "-S", "-B", str(COMMAND), "--manifest", str(outside)],
                                    input="{}", text=True, capture_output=True, cwd=ROOT)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("invalid manifest path", result.stderr)
            self.assertNotIn("fixture private content", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_symlinked_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "scripts").mkdir()
            (root / "config/release").mkdir(parents=True)
            command = root / "scripts/release-plan.py"
            command.write_bytes(COMMAND.read_bytes())
            outside = root / "private.json"
            outside.write_text("fixture private content")
            path = root / "config/release/manifest-v1.json"
            path.symlink_to(outside)
            result = subprocess.run([sys.executable, "-I", "-S", "-B", str(command), "--manifest", str(path)],
                                    input="{}", text=True, capture_output=True, cwd=root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("invalid manifest file", result.stderr)
            self.assertNotIn("fixture private content", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_candidates_do_not_claim_linux_or_wsl_writes(self):
        for target in ("linux", "wsl"):
            request = copy.deepcopy(self.request)
            request["target"] = target
            result = run(request)
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["writes"], [])
            self.assertEqual(plan["capabilities"], {})

    def test_writes_follow_system_even_when_desktop_layers_change(self):
        request = copy.deepcopy(self.request)
        request["manifest"]["desktop"]["linux"] = {}
        request["target"] = "linux"
        result = run(request)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["writes"], [])

        request = copy.deepcopy(self.request)
        del request["manifest"]["desktop"]["mac-studio"]
        request["target"] = "mac-studio"
        result = run(request)
        self.assertEqual(result.returncode, 0, result.stderr)
        writes = {item["destination"] for item in json.loads(result.stdout)["writes"]}
        self.assertIn("home:ghostty-validation", writes)
        self.assertIn("system:desktop", writes)

    def test_known_profiles_produce_deterministic_offline_plans(self):
        for target in ("laptop", "mac-studio"):
            request = copy.deepcopy(self.request)
            request["target"] = target
            result = run(request)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, run(request).stdout)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["target"], target)
            self.assertEqual(len(plan["desktop"]), 15 if target == "laptop" else 3)
            self.assertFalse(plan["desktop"]["dock.show-recents"])
            self.assertEqual(plan["repositories"]["skills"], "f37ae64e887a0ed723ded6f1500cd9a0a4c9d569")
            self.assertEqual(plan["skill"]["blob"], "d8d89a3f8e1500d231a0d62504ebe79e78838df5")
            writes = {item["destination"] for item in plan["writes"]}
            reserved = {item["destination"] for item in self.request["manifest"]["ownership"] if item["disposition"] == "reserved"}
            self.assertTrue(writes.isdisjoint(reserved))

    def test_wrong_skill_revision_and_blob_are_rejected(self):
        for field, value in (("revision", "56577eb4b77393d01604dbf6bc5c28f2b4c90382"),
                             ("blob", "2e3ed0f1aa4d079845258d29803df31705fd057d")):
            request = copy.deepcopy(self.request)
            request["skill"][field] = value
            result = run(request)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("skill mismatch", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_duplicate_owner_unknown_target_and_invalid_override_rejected(self):
        requests = []
        duplicate = copy.deepcopy(self.request)
        duplicate["manifest"]["ownership"].append({"destination": "home:ghostty-validation", "owner": "chezmoi", "disposition": "write", "systems": ["aarch64-darwin"]})
        requests.append((duplicate, "duplicate ownership"))
        unknown = copy.deepcopy(self.request)
        unknown["target"] = "windows-native"
        requests.append((unknown, "unknown target"))
        override = copy.deepcopy(self.request)
        override["overrides"] = {"home:shell": "home-manager"}
        requests.append((override, "invalid override"))
        for request, error in requests:
            result = run(request)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertEqual(result.stdout, "")

    def test_three_way_diff_distinguishes_available_drift_exception_and_unknown(self):
        request = copy.deepcopy(self.request)
        request["operation"] = "diff"
        result = run(request)
        self.assertEqual(result.returncode, 0, result.stderr)
        diff = json.loads(result.stdout)["diff"]
        self.assertEqual(diff["herdr-app"]["status"], "approved-exception")
        self.assertEqual(diff["herdr-core"]["status"], "unexpected-drift")
        self.assertEqual(diff["prepare-pr"]["status"], "upstream-different")
        self.assertEqual(diff["ghostty"]["status"], "unobserved")
        self.assertEqual(diff["herdr-app"]["upstreamStatus"], "newer")
        self.assertEqual(diff["prepare-pr"]["upstreamStatus"], "different-unordered")

    def test_unresolved_approved_version_is_not_reported_as_drift(self):
        request = copy.deepcopy(self.request)
        request["operation"] = "diff"
        request["observed"]["python3"] = "3.13.0"
        request["upstream"]["python3"] = "3.14.0"
        result = run(request)
        self.assertEqual(result.returncode, 0, result.stderr)
        diff = json.loads(result.stdout)["diff"]["python3"]
        self.assertIsNone(diff["approved"])
        self.assertEqual(diff["status"], "approved-unresolved")
        self.assertEqual(diff["upstreamStatus"], "approved-unresolved")

    def test_all_declared_destinations_reject_duplicate_ownership(self):
        for item in self.request["manifest"]["ownership"]:
            request = copy.deepcopy(self.request)
            request["manifest"]["ownership"].append(copy.deepcopy(item))
            result = run(request)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("duplicate ownership", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_host_desktop_values_cannot_change_common_value_type(self):
        request = copy.deepcopy(self.request)
        request["manifest"]["desktop"]["laptop"]["dock.show-recents"] = "true"
        result = run(request)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid desktop value", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_override_allowlist_accepts_only_its_two_values(self):
        for value in (False, True):
            request = copy.deepcopy(self.request)
            request["overrides"] = {"desktop:dock.show-recents": value}
            result = run(request)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIs(json.loads(result.stdout)["desktop"]["dock.show-recents"], value)
        for value in ("true", 1, None):
            request = copy.deepcopy(self.request)
            request["overrides"] = {"desktop:dock.show-recents": value}
            result = run(request)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("invalid override", result.stderr)


if __name__ == "__main__":
    unittest.main()

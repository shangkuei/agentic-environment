#!/usr/bin/env python3
"""Run the real Codex task only inside a Herdr pane and retain bounded evidence."""
from pathlib import Path
import datetime, hashlib, json, os, shutil, subprocess, sys, tempfile
ROOT = Path(__file__).resolve().parents[1]
if os.environ.get("HERDR_ENV") != "1":
    raise SystemExit("Run through launch-ghostty.sh --acceptance; this requires a real Herdr pane.")
RUN = Path(os.environ["AGENTIC_ENVIRONMENT_RUN_DIR"])
RUN.mkdir(parents=True, exist_ok=True)
if (RUN / "task-result.json").exists():
    print("This validation run already has a task result.")
    raise SystemExit(0)
FIXTURE = Path(tempfile.mkdtemp(prefix="agentic-env-title-"))
for source in (ROOT / "fixtures/title-normalization").iterdir():
    if source.is_file(): shutil.copy2(source, FIXTURE / source.name)
subprocess.run(["git", "init", "--quiet", str(FIXTURE)], check=True)
protected = hashlib.sha256((FIXTURE / "test_title.py").read_bytes()).hexdigest()
def run(args, path, timeout=None):
    with path.open("w") as log:
        return subprocess.run(args, cwd=FIXTURE, stdout=log, stderr=subprocess.STDOUT, timeout=timeout).returncode
baseline = run([sys.executable, "-m", "unittest", "-v"], RUN / "baseline-tests.log")
codex = shutil.which("codex") or "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
prompt = (FIXTURE / "TASK.md").read_text() + "\nWork only in this isolated fixture. Do not access other repositories or external services. Do not commit."
try:
    agent = run([codex, "exec", "--sandbox", "workspace-write", "--ephemeral", "--json", "-C", str(FIXTURE), "--output-last-message", str(RUN / "agent-summary.txt"), prompt], RUN / "codex-events.jsonl", timeout=300)
except subprocess.TimeoutExpired:
    agent = 124
final = run([sys.executable, "-m", "unittest", "-v"], RUN / "final-tests.log")
unchanged = hashlib.sha256((FIXTURE / "test_title.py").read_bytes()).hexdigest() == protected
passed = baseline != 0 and agent == 0 and final == 0 and unchanged
result = {"timeUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "fixture": str(FIXTURE), "herdrContext": {key: os.environ.get(key) for key in ["HERDR_ENV", "AGENTIC_ENVIRONMENT_SESSION", "HERDR_WORKSPACE_ID", "HERDR_TAB_ID", "HERDR_PANE_ID"]}, "baselineExitCode": baseline, "agentExitCode": agent, "finalTestsExitCode": final, "testFileUnchanged": unchanged, "status": "PASS" if passed else "FAILED", "scope": "Real agent task in Herdr; Nix activation and second-Mac reproduction remain separate"}
(RUN / "task-result.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
raise SystemExit(0 if passed else 1)

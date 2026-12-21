# Agent instructions, settings and hooks

`targets.json` lists each machine-wide agent file and the parts joined to make it. `preferences.md` is shared by Claude Code, Codex and Gemini/Antigravity; `claude-tail.md` adds the Claude section. It is not named `claude.md` because macOS file names ignore case and Claude Code would load it as `CLAUDE.md`.

`local/` is ignored by Git because this repository is public. It holds this Mac's Claude `settings.json`, Codex `hooks.json` and agy `settings.json` and `hooks.json`, including the Orca and rex hooks. Activation reads it from `~/dev/shangkuei/agentic-environment/config/agents/local`, so copy it there when working from another checkout.

Run `just agents-review` before `sudo darwin-rebuild switch`. A file changed since the last write is shown as a diff; choose write, skip or import. The switch writes unchanged files and carries out decisions whose hashes still match; anything else stays as it is. `just check-agents` reports the state. Specification: [global agent configuration](../../../agentic-environment-context/.scratch/global-agent-config/spec.md).

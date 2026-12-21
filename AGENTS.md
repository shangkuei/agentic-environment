# Agent instructions

## Communication

Write repository documentation in English. Use Traditional Chinese for user-facing summaries and interview questions.

## Commands

Run `just` to list recipes. Prefer `just <recipe>` for routine operations. Follow the documented owner procedures for system bootstrap and activation.

To set up a new profile or machine, guide the owner through [docs/new-profile.md](docs/new-profile.md). It says which steps the agent may run and which only the owner does (`sudo`, unlocking the vault, YubiKey touch, pushing).

Pull requests into `main` are squash-merged; GitHub allows no other merge method.

## Context and ownership

Before environment design or implementation, read the sibling context repository's [README](../agentic-environment-context/README.md), [context](../agentic-environment-context/docs/context.md), and [roadmap](../agentic-environment-context/docs/roadmap.md). Consult its [current state](../agentic-environment-context/docs/current-state.md), [hardware inventory](../agentic-environment-context/docs/hardware.md), and [glossary](../agentic-environment-context/GLOSSARY.md) for relevant facts and terminology.

Keep executable environment configuration, setup and deployment automation, and runnable checks in this repository. Git in the context repository owns approved specifications, decisions, versioned context, verification criteria, and evidence. The planning database is the target authority for dynamic plans, tasks, assignments, dependencies, and progress; use the currently configured tracker until the operational migration is defined. Read the active [shared-planning amendment](../agentic-environment-context/.scratch/shared-planning/spec.md) before work that depends on planning authority or delivery priority.

---
name: rs-technical-design
description: Investigates and writes a scoped technical design for a substantial proposed change. Use when explicitly asked for a technical design or specification, or when a change spans multiple components, public contracts, persistence, migration, security, concurrency, compatibility, or difficult rollback.
---

# Technical Design

Follow the applicable `AGENTS.md` files and `.agents/project.md` when it exists,
then read `.agents/guidelines/documentation.md`.

Do not implement the proposed change unless implementation is also requested.

## Workflow

1. Confirm the scope, acceptance criteria and applicable design threshold in
   `.agents/guidelines/documentation.md`. Inspect the current contracts.
2. Use `docs/templates/tsd.template.md` when appropriate and save the live
   design under `docs/project/designs/<short-name>.md` unless local rules
   differ. Never edit the managed template.
3. Separate verified current state from the proposal and unresolved decisions.
   Check the design against the applicable requirements and report blockers
   before implementation.

---
name: rs-technical-design
description: Investigates and writes a scoped technical design for a substantial proposed change. Use when explicitly asked for a technical design or specification, or when a change spans multiple components, public contracts, persistence, migration, security, concurrency, compatibility, or difficult rollback. To review existing architecture instead, use rs-architecture-review.
---

# Technical Design

Follow the applicable `AGENTS.md` files and `.agents/project.md` when it exists,
then read `.agents/guidelines/documentation.md`.

Do not implement the proposed change unless implementation is also requested.

## Workflow

1. Confirm scope and acceptance criteria; inspect current implementation and
   relevant requirements, tests, configuration and contracts.
2. Separate verified current state, proposed behavior and unresolved facts.
   Create a design only when requested or the documentation guidance's
   technical-design threshold is met.
3. Use `docs/templates/tsd.template.md` when appropriate. Keep the live design
   under `docs/project/designs/<short-name>.md` unless local rules differ.
4. Describe the scoped change, non-goals, affected boundaries and contracts,
   relevant migration, failure, security and concurrency risks, rollout/backout
   and validation. Prefer one recommended design; include alternatives only
   for meaningful tradeoffs.
5. Check that the design is implementable and traceable to evidence or
   explicit requirements. Report unresolved decisions and assumptions rather
   than inventing intent or rationale.

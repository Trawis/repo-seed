# Contributing

**Document role**: Repository-only contributor guidance

**Sync behavior**: Never copied into target repositories

1. Search existing issues and pull requests before starting.
2. Read `AGENTS.md` for repository rules and validation commands.
3. Branch from current `main` using `feature/<issue-number>-<short-kebab-description>`
   for an associated issue (e.g. `feature/227-pr-branch-guidance`), or
   `feature/<short-kebab-description>` without one (e.g. `feature/update-readme`).
   Use the primary issue number for multi-issue work; an issue is not mandatory.
4. Keep changes focused and update tests and documentation when behavior changes.
5. Add every distributed asset under `pack/files/` to `pack/manifest.json`.
6. Open a pull request to `main` describing impact, validation, and limitations.
   Follow the plain imperative title, issue-linking and automation exception
   rules in `AGENTS.md`.

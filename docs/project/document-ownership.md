# Document Ownership

**Document role**: Repo-seed project documentation

**Sync behavior**: Never copied into target repositories

This document defines ownership only. Usage belongs in `README.md`.

## Ownership Classes

| Class | Location | Lifecycle |
|---|---|---|
| Repository-only | Repo-seed root and `docs/project/` | Maintained only for repo-seed |
| Package-only | `pack/README.md`, `pack/LICENSE`, and `pack/github-labels.json` | Included in releases; never synced |
| Managed | Listed path under `pack/files/` | Updated when pack content differs |
| Managed template | `pack/files/docs/templates/` | Updated as a read-only reference when content differs |
| Managed state | `.repo-seed-state.json` in a target | Records pack version, profile, conventions, active managed hashes and unresolved tombstones |
| Project-owned scaffold | Template destination | Created when missing; verified unchanged Markdown scaffolds may be upgraded |
| Unmapped | Target path neither selected/recorded as managed nor an explicit scaffold destination | Outside sync ownership; never touched |

## Managed Target Paths

- `AGENTS.md` and `CLAUDE.md`
- `.agents/guidelines/` and selected `.agents/conventions/`
- `docs/templates/`
- `.agents/skills/` and `.claude/skills/` (the pack ships `.agents/skills/`; sync installs the same files under `.claude/skills/`)
- `scripts/sync-docs.py`
- `.repo-seed-state.json` generated in each synchronized target repository

## Project-Owned Target Paths

- `.agents/project.md`, optional `.agents/custom/` files explicitly referenced
  from project instructions, child `AGENTS.md` files, and any `CLAUDE.md` beside them
- root `README.md`, `CHANGELOG.md`, `.gitignore`, and `.editorconfig`
- `docs/project/`
- scaffolded GitHub issue files, `.github/pull_request_template.md`, and the optional
  `.github/workflows/repo-seed-audit.yml` and `.github/workflows/repo-seed-sync.yml` once created

For an unselected recorded path that is still in the manifest, sync can remove
it if it is an unchanged regular file within the target. For a path no longer
in the manifest, removal additionally requires it to lie under
`.agents/guidelines/`, `.agents/conventions/`, `.agents/skills/`, `.claude/skills/`,
or `docs/templates/` (`RETIRABLE_TREES` in `sync-docs.py`). Modified files,
unsafe paths and historical paths outside those trees are preserved with
unresolved tombstones. A path now designated as a project-owned scaffold is
preserved without a tombstone; absent stale files need no tombstone. Unrecorded
unselected files are not pruned.

`pack/manifest.json` is the sole distributed inventory. Template files remain read-only references; agents update the corresponding project-owned document instead.

## Profiles, Conventions, and Scaffolds

Profiles select project-shape assets, conventions select
`.agents/conventions/*.md` files, and scaffolds are optional project documents
created from a template. Usage and flags are in the
[README](../../README.md#profiles-conventions-and-scaffolds).

## Agent Compatibility Surfaces

`AGENTS.md` is canonical. Keep `CLAUDE.md` as the thin `@AGENTS.md`
compatibility wrapper; never duplicate policy or eagerly import specialized
guidance there. The root wrapper stops Claude Code from loading child
`AGENTS.md` files directly, so each needs a project-owned `CLAUDE.md` beside it.
See [Nested Instructions](../../README.md#nested-instructions).

The pack authors skills once under `.agents/skills/` and sync installs the same
bytes under `.claude/skills/` because supported agents currently use different
native project skill directories. Do not add a second authored skill tree.

Provider discovery behavior can change. Investigate current provider
documentation only when a concrete compatibility question or regression needs
it; file presence alone does not prove model compliance.

## `.agents/project.md` Content

`.agents/project.md` holds only facts specific to the target repository:
purpose, architecture notes, supported runtimes, important paths, build and test
commands, validation expectations, branch or release workflow, documentation
rules, compatibility requirements, and unusual constraints. Do not copy generic
repo-seed instructions into it.

## Canonical Issue and Label Catalog

`.agents/guidelines/issues.md` is the canonical agent guidance for issue
creation, labels and issue structure. The hosted label definitions are in
`pack/github-labels.json`, a package-only archive file that is never synced.
The optional `scripts/repo-seed.py labels` reconciler is repository-side
(see [README](../../README.md#hosted-github-labels)). Repository files cannot prove which labels exist in
GitHub. Label reconciliation is separate from file sync and from `--audit`,
neither of which needs network access.

## Scaffolds and State

The TSD template is reference-only with no scaffold target. Agents copy it to
a project-owned design path only when needed; sync never creates, updates, or
deletes the copy.

`.editorconfig` and non-Markdown GitHub configuration are missing-only
scaffolds. `.gitignore` is fully project-owned and not scaffolded. A Markdown
scaffold is upgraded only when its provenance markers prove it is unchanged.
One with no or mismatched provenance is treated as project-owned and kept.
Sync only considers scaffold creation or refresh when the relevant scaffold
flag is requested; audit can report outdated verified Markdown scaffolds
without upgrading them.

Commit the managed state file. It lets later syncs tell pack-owned files from
project files and retry safe removal of stale managed files.

Untouched scaffolds and placeholder-only documents under `docs/project/` are not
approved requirements.

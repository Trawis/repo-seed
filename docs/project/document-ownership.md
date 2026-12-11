# Document Ownership

**Document role**: Repo-seed project documentation

**Sync behavior**: Never copied into target repositories

This document defines ownership only. Usage belongs in `README.md`.

## Ownership Classes

| Class | Location | Lifecycle |
|---|---|---|
| Repository-only | Repo-seed root and `docs/project/` | Maintained only for repo-seed |
| Package-only | `pack/README.md`, `pack/LICENSE`, `pack/github-labels.json`, and `pack/skill-sources.json` | Included in releases; never synced |
| Managed | Listed path under `pack/files/` | Updated when pack content differs |
| Managed template | `pack/files/docs/templates/` | Updated as a read-only reference when content differs |
| Managed state | `.repo-seed-state.json` in a target | Records active managed hashes and unresolved tombstones; a recorded path is deleted only if unchanged and under a pack-owned tree |
| Project-owned scaffold | Template destination | Created when missing; verified unchanged Markdown scaffolds may be upgraded |
| Unmapped | Any unlisted target path | Never touched |

## Managed Target Paths

- `AGENTS.md` and `CLAUDE.md`
- `.agents/guidelines/` and selected `.agents/conventions/`
- `docs/templates/`
- `.agents/skills/` and `.claude/skills/` (the pack ships `.agents/skills/`; sync installs the same files under `.claude/skills/`)
- `scripts/sync-docs.py`
- `.repo-seed-state.json` generated in each target repository

## Project-Owned Target Paths

- `.agents/project.md`, optional `.agents/custom/` files explicitly referenced
  from project instructions, and child `AGENTS.md` files
- root `README.md`, `CHANGELOG.md`, `.gitignore`, and `.editorconfig`
- `docs/project/`
- scaffolded GitHub issue files, `.github/pull_request_template.md`, and the optional
  `.github/workflows/repo-seed-audit.yml` and `.github/workflows/repo-seed-sync.yml` once created

A managed path that a release removes from the manifest is deleted from a target only
when the file still matches its recorded hash and lies under `.agents/guidelines/`,
`.agents/conventions/`, `.agents/skills/`, `.claude/skills/`, or `docs/templates/`
(`RETIRABLE_TREES` in `sync-docs.py`). Anything else recorded in state is kept and
tombstoned, because state alone does not prove a path is safe to delete.

`pack/manifest.json` is the sole distributed inventory. Template files remain read-only references; agents update the corresponding project-owned document instead.

## Upstream-Derived Skills

`pack/skill-sources.json` and `scripts/repo-seed.py check` are
repo-seed-side tooling and never synced. Derived
skills ship through `pack/manifest.json` like other managed skills, with a `NOTICE.md`. See
[Upstream-derived skills](upstream-skills.md).

## Profiles, Conventions, and Scaffolds

Profiles select project-shape assets, conventions select
`.agents/conventions/*.md` files, and scaffolds are optional project documents
created from a template. Usage and flags are in the
[README](../../README.md#profiles-conventions-and-scaffolds).

## Claude Code Wrapper

`AGENTS.md` is canonical. Keep the `CLAUDE.md` wrapper (`@AGENTS.md`) for
compatibility with older Claude Code versions and sessions that cannot load
`AGENTS.md` directly. Newer versions can load both instruction formats; the
default still prefers `CLAUDE.md` when present. Do not add imports that load
specialized guidance into every session.

Verify root and scoped instruction discovery using the agent's context or memory
inspection and a task in a nested directory. In Claude Code, `/memory` and
`/context all` show loaded files on supported versions; `claude-md-and-agents-md`
is an optional user-level instruction setting. If a scoped file was not loaded,
read it explicitly. Codex loads root-to-directory instructions according to its
configured discovery rules. Do not assume discovery or compliance from file
presence alone.

References: [Claude Code instruction discovery](https://code.claude.com/docs/en/memory#agentsmd),
[Codex AGENTS.md](https://developers.openai.com/codex/guides/agents-md).

## `.agents/project.md` Content

`.agents/project.md` holds only facts specific to the target repository:
purpose, architecture notes, supported runtimes, important paths, build and test
commands, validation expectations, branch or release workflow, documentation
rules, compatibility requirements, and unusual constraints. Do not copy generic
repo-seed instructions into it.

## Canonical Issue and Label Catalog

`.agents/guidelines/issues.md` is the only source for issue creation, labels,
and issue structure, and the only part of this catalog sent to targets.
`pack/github-labels.json` and `scripts/repo-seed.py labels` are
maintainer-side: the label catalog and its optional reconciler (see
[README](../../README.md)). Repository files cannot prove which labels exist in
GitHub. Label reconciliation is separate from file sync and from `--audit`,
neither of which needs network access.

## Scaffolds and State

Some templates, such as the TSD and the session handoff, are reference-only
with no scaffold target. Agents copy them to a project-owned path only when
needed; sync never creates, updates, or deletes the copies.

`.editorconfig` and non-Markdown GitHub configuration are missing-only
scaffolds. `.gitignore` is fully project-owned and not scaffolded. A Markdown
scaffold is upgraded only when its provenance markers prove it is unchanged.
One with no or mismatched provenance is treated as project-owned and kept.

Commit the managed state file. It lets later syncs tell pack-owned files from
project files and retry safe removal of stale managed files.

Untouched scaffolds and placeholder-only documents under `docs/project/` are not
approved requirements.

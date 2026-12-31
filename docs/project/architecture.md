# Repo Seed Architecture and Compatibility

**Document role**: Repo-seed project documentation

**Sync behavior**: Never copied into target repositories

## System overview

Repo Seed is a filesystem-oriented Python CLI and a versioned collection of
agent guidance and document templates. It has no application server, database,
or persistent remote runtime. GitHub hosts release artifacts and optional
automation; local synchronization does not require network access.

```mermaid
flowchart TD
    manifest["Manifest and pack files"] --> build["Validate and build archive"]
    build --> release["Versioned ZIP + SHA-256"]
    release --> resolve["Resolve source, target and selections"]
    target["Existing target and recorded state"] --> resolve
    resolve --> mode{"Requested operation"}
    mode -->|Audit| audit["Compare expected and actual state"]
    mode -->|Sync or preview| plan["Validate paths and plan changes"]
    plan --> preview{"Dry run or diff?"}
    preview -->|Yes| report["Report plan without writes"]
    preview -->|No| prune["Remove eligible stale files"]
    prune --> managed["Stage and replace selected managed files"]
    managed --> scaffold["Create or refresh requested eligible scaffolds"]
    scaffold --> state["Write target state"]
```

| Component | Responsibility |
|---|---|
| `pack/manifest.json` | Sole distributed inventory; profiles, conventions, template destinations and pack version |
| `pack/files/` | Authored managed files, templates and sync CLI; skills authored once and mirrored to both target skill surfaces |
| `pack/files/scripts/sync-docs.py` | Validate pack and target, select assets, plan and apply sync, or report local drift |
| `scripts/repo-seed.py` | Repository-side archive builder, hosted label reconciler and release-note extractor |
| `.github/workflows/` | Repository CI and release publication; reusable optional audit and sync workflows for targets |
| `tests/` | Tooling, packaging, selection, ownership and safety regression tests |

## Synchronization and state

The manifest and target state are distinct contracts: the current manifest
schema is 3, while target `.repo-seed-state.json` uses schema 2. State records
the source pack version, selected profile and conventions, active managed
hashes and unresolved tombstones. It is committed with the target and is not
manually edited. No state is needed to preview a first sync with explicit
profile selection.

Sync resolves the selected assets and explicitly requested scaffold destinations,
validates paths and comparable text, and plans all operations before changing
files. It removes eligible stale recorded content, copies selected managed
assets, creates or refreshes requested scaffolds when safe, then writes state.
Each replacement is staged beside its destination; the sequence is not a
multi-file transaction. Modified stale files remain for review. The sync and
recovery rules are described in [Safety](../../README.md#safety) and the
[ownership contract](document-ownership.md).

Audit compares source and target without writing. Dry run previews the sync
plan; `--diff` also shows managed local changes that would be lost and implies
dry run. Neither action runs the hosted label reconciler. Optional reusable
workflows run in GitHub Actions: audit maintains a drift issue; sync proposes
a managed update in a pull request. Target callers are project-owned and
pinned separately from the pack version they select.

## Boundaries

Repo Seed owns the agent guidance, the documentation templates, the manifest and
ownership state contract, the sync script and the optional reusable workflows. It
is distributed as a versioned pack ZIP with a SHA-256 checksum, and it is not a
runtime dependency of any project.

```mermaid
flowchart LR
    seed["Repo Seed"] -->|Managed guidance| repos["Project repositories"]
    seed -.->|Optional pinned caller| ci["Project CI"]
```

The [ownership contract](document-ownership.md) governs only the managed assets.
Everything else in a target repository, including its code, configuration,
releases and operational validation, belongs to that project.

Project Seeds, which held application starters, is discontinued and archived.
Applications keep owning any starter code they copied from it.

## Versions and compatibility

- The canonical version is `pack/manifest.json`'s `pack_version`.
  Follow the [repository versioning rules](../../AGENTS.md#versioning).
- Manifest/state schemas, managed paths, skill names, selection and CLI
  behavior are public compatibility boundaries.
- A reusable workflow ref and the pack selected by that workflow are separate
  versions; choose and update each deliberately.

Published releases are immutable. Incompatible changes are described in the
changelog and release notes, with the required migration.

## Adoption and update order

Verify the archive's checksum and read the release notes. Run the newer pack's
sync script with a dry run, review the resulting diff, and only then apply it.
A new release does not authorize changes to the projects that use the pack.

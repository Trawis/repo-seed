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

## Ecosystem boundaries

Repo Seed and Project Tools provide independently usable development resources.
Project Plugins is different: it is the shared base that some self-hosted Laravel
apps run on. None of them is a shared runtime service.

| Repository | Owns | Distribution / use |
|---|---|---|
| [Repo Seed](https://github.com/Trawis/repo-seed) | Agent guidance, documentation templates, manifest and ownership state contract, sync and optional reusable workflows | Versioned universal pack ZIP plus SHA-256; sync managed files into repositories |
| [Project Plugins](https://github.com/Trawis/project-plugins) | Shared base for self-hosted Laravel apps: installer, accounts, security headers and other plugins, with their tests | Composer package `trawis/php-base`; each app switches on the plugins it needs and locks a version |
| [Project Tools](https://github.com/Trawis/project-tools) | Standalone development, archive and infrastructure utilities | Use a selected tool according to its own requirements, version and installation instructions |

```mermaid
flowchart LR
    seed["Repo Seed"] -->|Managed guidance| repos["Project repositories"]
    seed -.->|Optional pinned caller| ci["Project CI"]
    plugins["Project Plugins"] -->|Composer package| app["Laravel application"]
    tools["Project Tools"] -->|Optional utilities| tasks["Development, build or host tasks"]
```

Arrows describe optional adoption or distribution. Only Project Plugins becomes a
runtime dependency, and only in the apps that use it. A project can use any
resource without adopting the others. An application's business code, roles,
configuration values, dependency lockfile, releases and operational validation
belong to that application.

Repo Seed's [ownership contract](document-ownership.md) governs only its
managed assets. Repo Seed does not synchronize the code of the other repositories.

Project Seeds, which held application starters, is discontinued and archived.
Applications keep owning any starter code they copied from it.

## Versions and compatibility

- Repo Seed's canonical version is `pack/manifest.json`'s `pack_version`.
  Follow its [repository versioning rules](../../AGENTS.md#versioning).
  Manifest/state schemas, managed paths, skill names, selection and CLI
  behavior are public compatibility boundaries. A reusable workflow ref and
  the pack selected by that workflow are separate versions; choose and update
  each deliberately.
- Project Plugins has one version for the whole package, published as Git tags.
  An application locks a version in `composer.lock` and updates when it is ready.
  Breaking changes get a new major version and an upgrade note.
- Project Tools has no required shared tool runtime or repository-wide version.
  Check the selected tool's own compatibility and security instructions.
- There is no ecosystem-wide release number or lockstep compatibility matrix.
  Check the component contract against the consuming project's runtime and
  constraints; combinations not validated by the relevant project are not
  guaranteed compatible.

Each repository owns the build, validation and release artifacts for its
components. Verify applicable archive checksums and review release notes before
adopting an update. Repo Seed's published releases are immutable; the other
repositories define their own release policies. Communicate incompatible
changes in the owning component's changelog/release notes and document the
required migration before adoption; do not imply that another repository
automatically upgrades or supports that change.

## Adoption and update order

Choose only the resources needed. Review the selected component's docs and
validation requirements, then integrate and test it in the target. For Repo
Seed, use the newer pack's sync script with a dry run and review the resulting
diff. For Project Plugins, read the
upgrade notes and run the application's own installation and upgrade tests. For tools, follow the tool's
documented installation, safety and validation steps. A new component
release does not authorize changes to consumers or their infrastructure.

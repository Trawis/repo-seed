# Ecosystem Architecture and Compatibility

**Document role**: Repo-seed project documentation

**Sync behavior**: Never copied into target repositories

## Boundaries

These repositories provide independently usable development resources.
They do not form a shared application framework or runtime service.

| Repository | Owns | Distribution / use |
|---|---|---|
| [Repo Seed](https://github.com/Trawis/repo-seed) | Agent guidance, documentation templates, manifest and ownership state contract, sync and optional reusable workflows | Versioned universal pack ZIP plus SHA-256; sync managed files into repositories |
| [Project Plugins](https://github.com/Trawis/project-plugins) | Optional application components, module metadata and packaging | Select and copy the needed modules at development/build time; the consuming application installs and locks declared dependencies |
| [Project Tools](https://github.com/Trawis/project-tools) | Standalone development, archive and infrastructure utilities | Use a selected tool according to its own requirements, version and installation instructions |

```text
Repo Seed ─── managed guidance ──────► project repositories
    │                                   (including Plugins, Tools)
    │ optional pinned workflow caller
    └────────────────────────────────► project CI

Project Plugins ─ optional modules ──► consuming application
Project Tools ─ optional utilities ──► development / build / host tasks
```

Arrows describe optional adoption or distribution, not shared runtime
dependencies. A project can use any resource without adopting the others.
An application's routes, authorization, configuration, dependency lockfiles,
deployment and operational validation belong to that application.

Repo Seed's [ownership contract](document-ownership.md) governs only its
managed assets. Module code copied into an application is
maintained by that application; Repo Seed does not synchronize it.

Project Seeds, which held application starters, is discontinued and archived.
Applications keep owning any starter code they copied from it.

## Versions and compatibility

- Repo Seed's canonical version is `pack/manifest.json`'s `pack_version`.
  Follow its [repository versioning rules](../../AGENTS.md#versioning).
  Manifest/state schemas, managed paths, skill names, selection and CLI
  behavior are public compatibility boundaries. A reusable workflow ref and
  the pack selected by that workflow are separate versions; choose and update
  each deliberately.
- Project Plugins versions components independently, not the
  whole repository. Use the component's README, version, changelog, runtime
  requirements and any source-pack metadata to select a compatible version.
  Copied code is not automatically upgraded by publishing a new component.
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
diff. For optional modules, review source changes and the
application's own integration/acceptance tests. For tools, follow the tool's
documented installation, safety and validation steps. A new component
release does not authorize changes to consumers or their infrastructure.

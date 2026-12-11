# Repo Seed

Reusable coding-agent guidance and project-document templates with a small sync tool.

**Document role**: Repository-only overview

**Sync behavior**: Never copied into target repositories

## What It Provides

- portable `AGENTS.md` guidance with a `CLAUDE.md` wrapper;
- portable skills for repository acceptance review, issue authoring and
  implementation, repository audit, bootstrap and upgrade, technical design,
  and documentation bootstrap;
- documentation, Git, CI/CD, and issue guidance, separate from language
  conventions;
- a shared label catalog, with an optional tool to sync hosted GitHub labels;
- read-only templates for four project profiles, plus scaffolds for project
  documents, issue forms, and a pull request template;
- one release archive, and one sync script with a read-only `--audit` report;
- optional workflows for targets: a weekly drift-check issue and a sync pull
  request when a newer pack is released.

## Requirements

- Python 3.14 or newer;
- a writable target repository;
- Windows, Linux, or macOS.

The scripts use only the Python standard library. CI runs Python 3.14 on Linux
and Windows only. Older Python versions are not supported, and macOS is not tested.

## Safety

Selected managed files are repo-seed-owned and are updated to the current pack
content whenever they differ. Do not customize them in target repositories;
local changes are overwritten on the next sync.

Project-owned scaffolds are created only when missing. They are preserved unless
their provenance proves they are unchanged and safe to upgrade.

When a profile or convention change unselects a managed file, or a newer release
drops it from the manifest, repo-seed removes it only if it still matches the
recorded hash. A modified file is kept and tombstoned for review. This includes
retired skills under `.agents/skills/` and `.claude/skills/`. A file the manifest no
longer lists is removed automatically only under the pack-owned trees
`.agents/guidelines/`, `.agents/conventions/`, `.agents/skills/`, `.claude/skills/`,
and `docs/templates/`. Recorded paths anywhere else, symbolic links, directories,
and paths that resolve outside the repository are kept and tombstoned.

Run `--dry-run` first and commit or back up the target. The dry run marks a
managed overwrite that would discard local edits with `and discard local
changes`, and one with no recorded baseline (for example on a first sync over an
existing file) with `no recorded baseline`. Add `--diff` to also print, for each
file with local edits, a diff from the pack's version to the local file: `+`
lines exist only locally and would be lost. `--diff` writes nothing, and a normal
sync still overwrites managed files.

The sync validates the complete plan before writes and stages each replacement
beside its destination, including the ownership state. Writes are not a
multi-file transaction: completed removals and replacements are not rolled
back. For a caught I/O failure or keyboard interrupt, the error lists completed
changes and planned writes not confirmed. Review the target against your
pre-sync commit or backup. Restore affected files and state together if
needed, or review a fresh dry run and audit with the same pack and selections
before rerunning. Do not repair state by hand. Forced process termination,
power loss and concurrent changes are not covered by this recovery report;
a terminated process may leave a temporary `.repo-seed-staging-*` directory. Inspect
it before removing it. Each target keeps `.repo-seed-state.json` as committed
ownership metadata.

See [Document ownership](docs/project/document-ownership.md) for path
ownership.

## Hosted GitHub Labels

`pack/github-labels.json` and `scripts/repo-seed.py labels` are maintainer
tools. They are not synced into targets. The catalog defines the `type:*`
labels described in
[Issue guidance](pack/files/.agents/guidelines/issues.md).

The tool is optional and never runs during `sync-docs.py`. It needs the
[GitHub CLI](https://cli.github.com/) (`gh`), authenticated for the repository:

```bash
python scripts/repo-seed.py labels --check
python scripts/repo-seed.py labels --apply
```

`--check` reports missing or drifted labels and legacy labels (`bug`,
`enhancement`, `feature`, `critical`, `high`, `medium`, `low`, `lowest`,
`type: decision`, `type: idea`), and exits non-zero on drift. `--apply` creates missing labels and updates
descriptions and colors. It never deletes labels.

## Profiles, Conventions, and Scaffolds

Three independent choices:

```text
profile      = project shape (which templates are available)
conventions  = languages and tools used (which are installed)
scaffolds    = optional project documents, created only when needed
```

### Profiles

| Profile | Reference templates available |
|---|---|
| `minimal` | README, changelog, and an on-demand session handoff reference |
| `library` | Minimal plus architecture and an on-demand TSD reference |
| `app` | Library plus FSD and user-guide templates |
| `game` | Library plus a GDD template |

All profiles install six core skills: `rs-code-review`, `rs-issue-authoring`,
`rs-issue-implementation`, `rs-repository-audit`, `rs-repository-bootstrap`,
and `rs-repository-upgrade`. The `library`, `app`, and `game` profiles also
install `rs-technical-design` and `rs-documentation-bootstrap`. A profile
never installs a language convention. Both agent skill surfaces receive the
same files. Since v7.0.0 retained skill names use the `rs-` prefix.

### Upgrading to v8

Version 8 retires six general engineering skills: `rs-bug-fix`, `rs-refactor`,
`rs-code-simplification`, `rs-test-driven-development`,
`rs-dependency-upgrade`, and `rs-architecture-review`. Use the agent's normal
capabilities for those tasks with the applicable project guidance. Remove or
update explicit references to retired names in project-owned instructions.

Use the v8 pack's sync script with `--dry-run` before applying the upgrade.
Unchanged recorded retired files, including notices, are removed from both
skill surfaces. Locally modified files are preserved as tombstones; unrecorded
files are left alone. Review preserved files and resolve them deliberately.
No profile or convention change is required.

The first sync needs `--profile`. Later syncs reuse the recorded profile.

### Conventions

Pick `angular`, `c`, `cpp`, `csharp`, `css`, `dart`, `django`, `fastapi`,
`flutter`, `gdscript`, `go`, `html`, `java`, `javascript`, `kotlin`, `laravel`,
`lua`, `nextjs`, `nodejs`, `php`, `powershell`, `python`, `rails`, `react`,
`ruby`, `rust`, `scripts`, `shell`, `springboot`, `sql`, `swift`, `typescript`,
`unity`, or `vue` with `--conventions`.
The choice is saved in `.repo-seed-state.json`:

```bash
python pack/files/scripts/sync-docs.py --target . --profile app --conventions csharp
python pack/files/scripts/sync-docs.py --target . --conventions csharp,unity
```

A fresh sync with no `--conventions` installs none. Changing the selection
removes unchanged unselected files and keeps modified ones.

Keep project-specific rules in `.agents/project.md` or scoped `AGENTS.md`
files. For larger sets, optionally put convention files under the project-owned
`.agents/custom/` directory and reference them explicitly from those instructions
(for example, "For database work, read `.agents/custom/database.md`"). Load
only relevant files using the existing instruction precedence. Do not edit
managed conventions or pass custom names to `--conventions`; repo-seed does
not create or scan the custom directory.

```text
C# desktop application:     profile app,     conventions csharp
Unity game:                 profile game,    conventions csharp,unity
small Python utility:       profile minimal, conventions python
Laravel web application:    profile app,     conventions php,laravel
Node.js TypeScript service: profile app,     conventions javascript,typescript,nodejs
static website:             profile minimal, conventions html,css
Next.js web application:    profile app,     conventions javascript,typescript,react,nextjs
Spring Boot service:        profile app,     conventions java,springboot
native C++ library:         profile library, conventions cpp
Rust command-line tool:     profile minimal, conventions rust,scripts
PowerShell automation:      profile minimal, conventions scripts,powershell
Android Kotlin app:         profile app,     conventions kotlin
Flutter mobile app:         profile app,     conventions dart,flutter
Angular web application:    profile app,     conventions javascript,typescript,angular
FastAPI service:            profile app,     conventions python,fastapi
Rails web application:      profile app,     conventions ruby,rails
Godot game:                 profile game,    conventions gdscript
```

A pre-5.0 state file is no longer converted. Sync once with the
[5.13.2 pack](https://github.com/Trawis/repo-seed/releases/tag/v5.13.2) and
`--conventions <list>`, then use a current pack.

### Scaffolds

`--scaffold-project-files` creates the baseline `README.md` and `CHANGELOG.md`.
`architecture`, `fsd`, `gdd`, and `user-guide` are created only on request:

```bash
python pack/files/scripts/sync-docs.py --target . --scaffold architecture
python pack/files/scripts/sync-docs.py --target . --scaffold fsd --scaffold user-guide
```

`--scaffold` never overwrites a document. The name must be available for the
profile (`gdd` needs `game`).

Each document has one job:

- FSD or GDD: accepted product or gameplay behavior;
- architecture: the verified current technical system;
- TSD under `docs/project/designs/`: one substantial change;
- session handoff, outside `docs/project/`: temporary, non-authoritative state for
  continuing unfinished work in a new agent session;
- user guide: current user workflows.

Top-level documents become short indexes as detail documents are added.

## Adopting into an Existing Project

A first sync overwrites managed files, including `AGENTS.md` and `CLAUDE.md`,
even when a copy already exists. Before the first real run:

1. Commit or back up the target.
2. Move your own rules from an existing `AGENTS.md` or `CLAUDE.md` into
   `.agents/project.md`, which stays project-owned.
3. Run with `--dry-run --diff` and read what would be lost. A file with no
   recorded baseline is flagged `no recorded baseline`, and the run ends with a
   `NOTE:` line when any managed file would be overwritten that way.

`--target` defaults to the current directory.

| Term | Meaning |
|---|---|
| Managed file | Owned by the pack; overwritten whenever it differs. |
| Template | Read-only reference under `docs/templates/`. |
| Scaffold | A project file created once from a template, then project-owned. |
| Baseline | The hash recorded in `.repo-seed-state.json` when a file was last synced. |
| Tombstone | A record of an unselected file that was kept because it was modified. |
| Drift | A target that differs from what the pack and recorded state expect (`--audit`). |

## Download and First Sync

Download the latest ZIP from
[GitHub Releases](https://github.com/Trawis/repo-seed/releases), extract it, and
preview the sync:

```bash
python pack/files/scripts/sync-docs.py \
  --target /path/to/project \
  --profile app \
  --conventions csharp \
  --scaffold-project-files \
  --scaffold-github-templates \
  --dry-run
```

Review the output, then rerun without `--dry-run`.

Optional scaffolding:

- `--scaffold-project-files`: missing README and CHANGELOG, or verified unchanged Markdown upgrades;
- `--scaffold-github-templates`: missing Issue Forms, chooser config, and `.github/pull_request_template.md`; existing files, including legacy `.md` templates, are kept;
- `--scaffold-sync-workflow`: the optional sync pull-request caller, recommended for automatic updates;
- `--scaffold-audit-workflow`: the optional drift-issue caller for audit-only repositories;
- `--scaffold-workflows`: both callers (existing behavior); all workflow scaffolds create missing files only;
- `--scaffold-editorconfig`: `.editorconfig`, only when missing;
- `--scaffold <name>`: one on-demand document; repeat for more.

Existing project-owned files are kept unless an eligible Markdown scaffold is
verified unchanged and can be upgraded safely. `.gitignore` is entirely
project-owned and never touched. `.editorconfig` is project-owned too, but
may be created once as a missing-only scaffold. The `.github/workflows/` tree is
always project-owned and never managed. The only files the pack can create there
are the optional drift check and sync callers, once each, and only when missing.

## Update an Existing Project

Use the script from the newly extracted pack, so the newest validation runs
first:

```bash
python /path/to/extracted/pack/files/scripts/sync-docs.py \
  --target . \
  --dry-run
```

The copied `scripts/sync-docs.py` cannot cross manifest-schema changes and may
lack newer fixes. Pass `--profile` to change the profile.

## Automatic Drift Check

Optional. A target repository can find out on its own when a newer pack is
released or its managed files drift, instead of waiting for someone to run the
script. Add a workflow that calls the reusable audit workflow in this
repository. Either run `sync-docs.py --scaffold-audit-workflow`, which creates the
file below once, pinned to the pack release that created it, and never changes
an existing file, or write it yourself:

```yaml
name: repo-seed audit
on:
  schedule:
    - cron: "17 6 * * 1"
  workflow_dispatch:
jobs:
  audit:
    permissions:
      contents: read
      issues: write
    uses: Trawis/repo-seed/.github/workflows/audit.yml@vX.Y.Z   # a release tag, such as the one the scaffold uses
```

Pin `@` to a release tag. See [Dependabot for workflow references](#dependabot-for-workflow-references)
for optional version updates. Each run downloads the
latest release, checks its SHA-256, and runs `sync-docs.py --audit` against the
repository. While the audit reports drift, exactly one open issue titled
`repo-seed: managed files are out of date` carries the audit output, and it
closes itself once the audit is clean. The workflow only edits or closes issues
whose body starts with its hidden `<!-- repo-seed-audit -->` marker. An open issue with the same title
but no marker, such as one created by an earlier release or by hand, is left alone, and a new issue is
opened; close the old one manually. The job fails only when the tooling
itself fails, such as a checksum mismatch, not when drift is found. It needs
`issues: write` and network access to GitHub. It changes no file; apply updates
with the steps above.

**What you are trusting.** The pinned tag fixes only the workflow file. The
script it runs is always the latest release of this repository, and the
checksum comes from that same release, so it detects a corrupted download, not
a compromised publisher. The script runs without the job token (checkout does
not persist it, and only the two `gh` steps receive it), so it cannot use it to
write. Pin to a commit or fork the workflow if you need a stricter guarantee. A
repository without `.repo-seed-state.json`, or with issues disabled, is skipped
with a notice instead of failing.

## Automatic Sync Pull Request

Optional. Instead of running the script by hand, a target repository can let a
workflow open the update. `sync-docs.py --scaffold-sync-workflow` creates
`.github/workflows/repo-seed-sync.yml` once, pinned to the pack release that
created it, and never changes an existing file. See [Dependabot for workflow references](#dependabot-for-workflow-references)
for optional version updates. Delete the file to turn the sync off. It calls the reusable sync workflow in this repository:

```yaml
name: repo-seed sync
on:
  schedule:
    - cron: "43 6 * * 1"
  workflow_dispatch:
jobs:
  sync:
    permissions:
      contents: write
      pull-requests: write
    uses: Trawis/repo-seed/.github/workflows/sync.yml@vX.Y.Z   # a release tag
    # with:
    #   pack-version: "X.Y.Z"             # pin the pack instead of using the latest
    # secrets:
    #   token: ${{ secrets.REPO_SEED_TOKEN }}
```

Each run downloads the latest release (or the pinned one), checks its SHA-256,
and runs `sync-docs.py` with the recorded profile and conventions and no
`--scaffold-*` flag, so project-owned files are never touched. When managed
files differ, it opens or updates one pull request on `chore/repo-seed-sync`.
Identical pending updates are left unchanged. The PR records its generated head;
updates require that ownership record and use a force-with-lease. The PR lists
the dry-run output, flags overwrites and includes residual audit findings.
When the default branch already matches, the workflow closes its owned PR and
leaves the branch available for a later update. It skips repositories without
`.repo-seed-state.json` and runs from the default branch only.

Use sync-only for automatic updates, or audit-only for drift issues. Sync reports
remaining manual-review findings in its job summary even when there is no PR.
Enabling both callers intentionally produces both reports. Existing callers are
project-owned; remove the separate audit caller only if you want sync-only.

An existing sync branch without a matching ownership record, including legacy
sync PRs, requires maintainer review. Preserve unrelated work, then resolve or
close the legacy update and remove its branch deliberately before retrying.
If PR creation failed or a run was interrupted before recording its head in
the PR, a retry cannot adopt the unrecorded branch. Review
`chore/repo-seed-sync` and its pull requests. Preserve unrelated work and
confirm that no valid pull request would be lost, then delete the unrecorded
branch and re-run the workflow. Do not bypass the ownership check.

Setup the repository needs:

- Settings, Actions, General, Workflow permissions: allow GitHub Actions to
  create and approve pull requests when using the built-in token. Failed PR
  creation reports the branch and generated commit for the manual recovery
  described above; it does not delete the branch.
- Pull-request workflows triggered by `GITHUB_TOKEN` on opened, synchronize,
  or reopened events require approval. For unattended checks, pass an appropriately
  scoped personal access token or GitHub App token as `secrets.token`. See
  [GitHub token behavior](https://docs.github.com/en/actions/concepts/security/github_token).
- If a sync job fails before its first step, inspect the run annotations and
  Actions settings or runner availability before diagnosing the sync script.
  A missing check or log does not establish a script failure.

The same trust model as the drift check applies: the script that runs comes from
the release, and the checksum detects corruption, not a compromised publisher.
The script runs in steps that do not hold the write token. Pin `pack-version`
to control which release is applied. Review the pull request before merging.

## Dependabot for Workflow References

Dependabot can keep pinned reusable workflow references current. For routine
GitHub Actions version updates, prefer weekly checks on Mondays unless the
project needs a different cadence. In the repository's default branch, create
or update its project-owned `.github/dependabot.yml`:

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
      day: monday
    labels:
      - "type: chore"
```

Ensure the hosted `type: chore` label exists first (see [Hosted GitHub Labels](#hosted-github-labels)).
An explicit `labels` list replaces Dependabot's default labels, such as
`dependencies` and `github_actions`; custom labels that do not exist are ignored.
Keep other ecosystem entries and project-specific settings when editing an
existing configuration. The schedule controls version checks, not security
update timing. Repo Seed does not create or synchronize this file or remove
existing hosted labels. See the [Dependabot options reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference).

## Source Layout

```text
pack/
  manifest.json              # sole distributed-asset inventory
  README.md                  # package-only quick start
  LICENSE                    # package-only license
  github-labels.json         # hosted-label catalog
  skill-sources.json         # provenance of upstream-derived skills
  files/                     # mirrors target repository paths
    AGENTS.md
    CLAUDE.md
    .agents/
      guidelines/
      conventions/
      skills/                # skills; sync also installs them under .claude/skills/
    docs/templates/
    scripts/sync-docs.py
docs/project/                # documentation about repo-seed
scripts/repo-seed.py         # maintainer tooling: build, check, labels, notes
tests/                       # pack and tooling tests
.github/                     # this repository's CI and release, plus the reusable audit and sync workflows
CHANGELOG.md                 # release history; the top entry is the release notes
```

Skills hold repeatable workflows. Policy and language rules stay in
`.agents/guidelines/` and `.agents/conventions/`. Root files describe
`repo-seed` itself and are never sync sources.

## Build and Validate

```bash
python -m unittest discover -s tests
python scripts/repo-seed.py check   # skill provenance and licences
python scripts/repo-seed.py build   # writes dist/
```

`repo-seed.py` also has `labels` and `notes` subcommands (`--help` lists them).
The full validation list is in [`AGENTS.md`](AGENTS.md#repository-validation). CI runs the same commands.

The build writes `dist/repo-seed-pack-<version>.zip` from `pack/manifest.json`.

## Project and Community

- [Document ownership](docs/project/document-ownership.md)
- [Upstream-derived skills](docs/project/upstream-skills.md)
- [Skill audit](docs/project/skill-audit.md)
- [Issue guidance](pack/files/.agents/guidelines/issues.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

Repo Seed is available under the [MIT License](LICENSE).

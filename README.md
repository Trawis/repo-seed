# Repo Seed

**Consistent AI coding-agent guidance across your repositories.**

**Document role**: Repository-only overview

**Sync behavior**: Never copied into target repositories

Repo Seed is a versioned pack of agent instructions, reusable skills, engineering
guidance, and project-document templates, with a small deterministic sync tool.
Adopt it in new or existing repositories, preview changes, audit drift, and
review updates without imposing a technology stack or application framework.

Project-specific requirements, code, and workflows remain yours. Shared managed
files follow the pack; local edits to them are overwritten on sync. Repo Seed
is not an application starter, runtime dependency, or hosted service.

[First sync](#download-and-first-sync) · [Update](#update-an-existing-project) ·
[Profiles and conventions](#profiles-conventions-and-scaffolds) ·
[Safety](#safety) · [Architecture](docs/project/architecture.md) ·
[Releases](https://github.com/Trawis/repo-seed/releases)

## What It Provides

![One source, many repositories: versioned guidance and deterministic sync, with optional GitHub Actions for drift or update pull requests.](.github/assets/overview.svg)

- portable `AGENTS.md` guidance;
- portable skills for code and acceptance review, issue authoring and
  implementation, repository audit, bootstrap and upgrade, technical design,
  and documentation bootstrap;
- documentation, Git, CI/CD, and issue guidance, separate from language
  conventions;
- a shared label catalog included in releases; an optional repository-side
  tool reconciles hosted GitHub labels;
- read-only templates for four project profiles, plus scaffolds for project
  documents, issue forms, and a pull request template;
- one release archive, and one sync script with a read-only `--audit` report;
- optional workflows for targets: a weekly drift-check issue and a sync pull
  request when a newer pack is released.

## Requirements

- Python 3.14 or newer;
- an existing target directory, writable for an actual sync;
- Windows, Linux, or macOS;
- Claude Code 2.1.281 or newer, when a project uses Claude Code.

The scripts use only the Python standard library. CI runs Python 3.14 on Linux
and Windows only. Older Python versions are not supported, and macOS is not tested.

## Safety

![Ownership boundaries: selected managed files are refreshed; project-owned content is preserved subject to unchanged scaffold rules; modified stale files are retained for review.](.github/assets/ownership.svg)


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
existing file) with `no recorded baseline`. A `NOTE:` line near the top appears
when the pack is older than the installed version, which would downgrade the
target. Add `--diff` to also print, for each file with local edits, a diff from
the pack's version to the local file: `+` lines exist only locally and would be
lost. `--diff` writes nothing, and a normal sync still overwrites managed files.

The sync validates the complete plan before writes and stages each replacement
beside its destination, including the ownership state. Writes are not a
multi-file transaction: completed removals and replacements are not rolled
back. For a caught I/O failure or keyboard interrupt, the error lists completed
changes and planned writes not confirmed. Review the target against your
pre-sync commit or backup. Restore affected files and state together if
needed, or review a fresh dry run and audit with the same pack and selections
before rerunning. Do not repair state by hand. Forced process termination,
power loss and concurrent changes are not covered by this recovery report;
a terminated process may leave a temporary `.repo-seed-staging-*` directory.
Inspect it before removing it. Each target keeps `.repo-seed-state.json` as
committed ownership metadata.

See [Document ownership](docs/project/document-ownership.md) for path
ownership.

## Hosted GitHub Labels

`pack/github-labels.json` is included in the release archive, but is not synced
into targets. `scripts/repo-seed.py labels` is a repository-side maintainer
command, not part of the archive. The catalog defines the `type:*`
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
| `minimal` | README and changelog templates |
| `library` | Minimal plus architecture and an on-demand TSD reference |
| `app` | Library plus FSD and user-guide templates |
| `game` | Library plus a GDD template |

All profiles install seven core skills: `rs-code-review`, `rs-issue-authoring`,
`rs-issue-implementation`, `rs-project-review`, `rs-repository-audit`,
`rs-repository-bootstrap`, and `rs-repository-upgrade`. The `library`,
`app`, and `game` profiles also
install `rs-technical-design` and `rs-documentation-bootstrap`. A profile
never installs a language convention. Both agent skill surfaces receive the
same files. Since v7.0.0 retained skill names use the `rs-` prefix.

Use `rs-project-review` for whole-product evaluation, including products
already in use. It coordinates risk-based testing, architecture and
documentation review, and evidence-based assessment without authorizing fixes.

### Upgrading to v9

Version 9 retires the managed root `CLAUDE.md`. Claude Code 2.1.281 and newer
reads `AGENTS.md` directly, but only when no `CLAUDE.md` or `CLAUDE.local.md`
exists at or above the working directory. The wrapper therefore stopped child
`AGENTS.md` files from loading and made Copilot CLI load the root file twice.

Sync keeps your existing root `CLAUDE.md` and reports it for review. Update
Claude Code first: the first session after updating from 2.1.276 or earlier does
not read `AGENTS.md` yet. After the upgrade:

- delete it if it contains nothing except the comment and `@AGENTS.md`;
- otherwise move your own rules to `.agents/project.md`, then delete it;
- delete any `CLAUDE.md` you added beside a child `AGENTS.md` for version 8.

Versions 2.1.277 to 2.1.280 read `AGENTS.md` only in some setups. Keep a root
`CLAUDE.md` containing `@AGENTS.md` if you use an older Claude Code, a personal
`CLAUDE.local.md`, or a `CLAUDE.md` in a folder above the repository. In that
case also keep one beside each child `AGENTS.md`.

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
No profile change is required. Version 8 also retires built-in conventions that
have no observed use in the verified Repo Seed adopter set: `angular`, `c`, `cpp`, `dart`, `django`, `fastapi`, `flutter`, `gdscript`, `go`, `java`, `kotlin`, `lua`, `nextjs`, `nodejs`, `rails`, `react`, `ruby`, `rust`, `springboot`, `swift`, `typescript`, `vue`.
If an existing state records one of these IDs, sync stops before writing and asks
for an explicit current `--conventions` selection. Keep genuinely project-specific
rules in `.agents/project.md`, scoped `AGENTS.md`, or explicitly referenced
`.agents/custom/` files.

Version 8 also removes the unused reference-only session handoff template. If a
project still wants temporary handoff notes, keep them entirely project-owned;
Repo Seed no longer defines their format or location.

The first sync needs `--profile`. Later syncs reuse the recorded profile.

### Conventions

Pick `csharp`, `css`, `html`, `javascript`, `laravel`, `php`,
`powershell`, `python`, `scripts`, `shell`, `sql`, or `unity` with
`--conventions`.
The choice is saved in `.repo-seed-state.json`:

```bash
python pack/files/scripts/sync-docs.py --target . --profile app --conventions csharp
python pack/files/scripts/sync-docs.py --target . --conventions csharp,unity
```

A fresh sync with no `--conventions` installs none; later syncs reuse the
recorded selection. Pass `--conventions ""` to clear it. Changing the selection
removes unchanged unselected files and keeps modified ones.

Keep project-specific rules in `.agents/project.md` or scoped `AGENTS.md`
files. For larger sets, optionally put convention files under the project-owned
`.agents/custom/` directory and reference them explicitly from those instructions
(for example, "For database work, read `.agents/custom/database.md`"). Load
only relevant files using the existing instruction precedence. Do not edit
managed conventions or pass custom names to `--conventions`; repo-seed does
not create or scan the custom directory.

See [Nested Instructions](#nested-instructions) when a child `AGENTS.md` must
load in Claude Code.

```text
C# desktop application:  profile app,     conventions csharp
Unity game:              profile game,    conventions csharp,unity
small Python utility:    profile minimal, conventions python
Laravel web application: profile app,     conventions php,laravel
static website:          profile minimal, conventions html,css
PowerShell automation:   profile minimal, conventions scripts,powershell
```

A pre-5.0 state file is no longer converted. Sync once with the
[5.13.2 pack](https://github.com/Trawis/repo-seed/releases/tag/v5.13.2) and
`--conventions <list>`, then use a current pack.

### Nested Instructions

Claude Code loads a child `AGENTS.md` when it reads a file in that directory,
provided no `CLAUDE.md` or `CLAUDE.local.md` exists at or above the working
directory. If a project needs a root `CLAUDE.md`, add a `CLAUDE.md` containing
`@AGENTS.md` beside each child `AGENTS.md`. Sync never touches these files.

### Scaffolds

`--scaffold-project-files` creates the baseline `README.md` and `CHANGELOG.md`.
`architecture`, `fsd`, `gdd`, and `user-guide` are created only on request:

```bash
python pack/files/scripts/sync-docs.py --target . --scaffold architecture
python pack/files/scripts/sync-docs.py --target . --scaffold fsd --scaffold user-guide
```

`--scaffold` creates a missing document or refreshes an existing Markdown
scaffold only when its source and content hash markers prove it is unchanged.
Customized and unverified documents are preserved. The name must be available
for the profile (`gdd` needs `game`; `fsd` and `user-guide` need `app`;
`architecture` needs `library`, `app`, or `game`).

Each document has one job:

- FSD or GDD: accepted product or gameplay behavior;
- architecture: the verified current technical system;
- TSD under `docs/project/designs/`: one substantial change;
- user guide: current user workflows.

Top-level documents become short indexes as detail documents are added.

## Adopting into an Existing Project

A first sync overwrites managed files, including `AGENTS.md`, even when a copy
already exists. It keeps an existing root `CLAUDE.md`, which stops Claude Code
from reading `AGENTS.md`. Before the first real run:

1. Commit or back up the target.
2. Move your own rules from an existing `AGENTS.md` or `CLAUDE.md` into
   `.agents/project.md`, which stays project-owned, and delete the `CLAUDE.md`.
3. Run with `--dry-run --diff` and read what would be lost. A file with no
   recorded baseline is flagged `no recorded baseline`, and the run ends with a
   `NOTE:` line when any managed file would be overwritten that way. Another
   `NOTE:` line appears while a `CLAUDE.md` that does not import `AGENTS.md`
   remains.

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

![Adoption lifecycle: verify and extract the release, protect the target, preview changes, apply if approved, review and commit with state, then audit periodically.](.github/assets/lifecycle.svg)


Download the ZIP and its matching `.zip.sha256` file from
[GitHub Releases](https://github.com/Trawis/repo-seed/releases). Verify the
archive checksum (for example, `sha256sum -c repo-seed-pack-<version>.zip.sha256`
where `sha256sum` is available), then extract it. From the directory containing
the extracted `pack/` folder, preview the sync:

```bash
python pack/files/scripts/sync-docs.py \
  --target /path/to/project \
  --profile app \
  --conventions csharp \
  --scaffold-project-files \
  --scaffold-github-templates \
  --dry-run --diff
```

Review the output and commit or back up the target before applying. Rerun
without **both** `--dry-run` and `--diff` to perform the sync. Commit the
result, including `.repo-seed-state.json`. Omit either scaffold flag when
its files are not needed.

Optional scaffolding:

- `--scaffold-project-files`: missing README and CHANGELOG, or verified unchanged Markdown upgrades;
- `--scaffold-github-templates`: missing Issue Forms, chooser config, and `.github/pull_request_template.md`; verified unchanged Markdown PR scaffolds may be upgraded; customized files and legacy issue templates are kept;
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

The recorded profile and conventions are reused unless explicitly replaced.
Scaffold flags are not replayed automatically; request them again only when
needed. Review the preview before rerunning without `--dry-run`. The copied
`scripts/sync-docs.py` cannot cross manifest-schema changes and may lack newer
fixes. If the source is not auto-detected, pass `--source /path/to/pack` (the
directory containing `manifest.json` and `files/`).

## Check Drift Locally

```bash
python /path/to/extracted/pack/files/scripts/sync-docs.py --target . --audit
```

Audit is read-only and needs no GitHub access. It compares source and recorded
pack versions, selected managed content, stale paths, and eligible Markdown
scaffolds, and checks local issue templates for legacy labels. Missing optional
project guidance is informational, not drift. A completed audit exits `0` even
when it reports findings; read the report rather than treating a zero exit
code as a clean target. Errors such as invalid state or an unavailable source
are distinct from ordinary drift. Audit is not a code, security, or product
review, and does not check hosted labels.

## Automatic Drift Check

Optional. `--scaffold-audit-workflow` creates a project-owned caller pinned to
the Repo Seed release that created it; existing callers are never overwritten.
The canonical caller is
[`repo-seed-audit.template.yml`](pack/files/docs/templates/.github/repo-seed-audit.template.yml).

The caller grants `contents: read` and `issues: write`. Each run downloads the
latest Repo Seed release, verifies its SHA-256, and audits the target without
changing files. While drift exists it maintains one marker-owned issue and
closes that issue when the audit is clean. Repositories without recorded Repo
Seed state, or with issues unavailable, are skipped rather than modified.

The pinned caller fixes the reusable workflow version, not the pack it audits.
The checksum detects download corruption, not a compromised publisher. Pin or
fork the workflow if your trust model requires stronger control.

## Automatic Sync Pull Request

Optional. `--scaffold-sync-workflow` creates a project-owned caller for the
canonical
[`repo-seed-sync.template.yml`](pack/files/docs/templates/.github/repo-seed-sync.template.yml).
It needs `contents: write` and `pull-requests: write`.

The reusable workflow downloads the latest pack unless `pack-version` is set,
verifies its checksum, and syncs only recorded managed state: no scaffold flags
are used. When changes exist it opens or updates the owned
`chore/repo-seed-sync` pull request. Updates require the workflow's ownership
record and use force-with-lease; unrelated or unverified branches are never
adopted automatically.

When PR creation fails before ownership is recorded, review the pushed branch
and hosted pull requests first. Preserve unrelated work, then delete an
unrecorded sync branch only after confirming that no valid PR would be lost.
Do not bypass the ownership check.

With the built-in `GITHUB_TOKEN`, enable the repository setting that allows
Actions to create pull requests. Pull-request workflows triggered by that token
may still require approval; use an appropriately scoped PAT or GitHub App token
only when the project deliberately needs unattended checks. Review every sync
PR before merging.

Use sync-only for automatic updates, audit-only for drift issues, or both when
both reports are wanted. Delete a project-owned caller to disable that mode.

### Optional runner selection

Both reusable workflows default to `ubuntu-latest`. Existing callers need no
changes. A compatible trusted caller owned by the same user or organization
as the reusable workflow can opt into an authorized self-hosted runner group:

```yaml
with:
  runner-json: '{"group":"your-runner-group"}'
```

GitHub does not grant a cross-owner reusable workflow access to the caller's
self-hosted runners. For example, callers in another organization should keep
the hosted default when referencing `Trawis/repo-seed`. If local execution is
necessary, maintain a reviewed copy of the reusable workflow under the
caller's owner and explicitly grant runner access. See
[runner access rules](https://docs.github.com/actions/sharing-automations/reusing-workflows#access-to-self-hosted-runners).

A self-hosted runner needs Git, Bash, GitHub CLI, jq, ZIP extraction and
checksum tools, and Python 3.14 setup with a writable tool cache. Keep
untrusted refs off persistent runners. Omit the input or pass
`'"ubuntu-latest"'` for hosted execution. GitHub does not automatically
fall back when a self-hosted runner is unavailable: cancel the queued run,
select the hosted runner, and start a new run.

Prefer one weekly maintenance caller when its reporting meets your needs.
Sync reports residual findings in its job summary and PR; audit maintains an
independent persistent issue. Keep both only when both reporting contracts
are needed. A sync run is not equivalent to the audit issue lifecycle; no
existing caller or issue is automatically removed.

## Dependabot for Workflow References

Repo Seed does not manage `.github/dependabot.yml`. If a project wants updates
for pinned reusable-workflow refs, add or preserve a normal `github-actions`
Dependabot entry. Weekly checks are a reasonable default; set
`labels: ["type: chore"]` only after verifying that hosted label exists.
Preserve other ecosystems and project-specific settings.

Dependabot's schedule controls version checks, not vulnerability-remediation
timing. See the
[Dependabot options reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference).

## Source Layout

```text
pack/
  manifest.json              # sole distributed-asset inventory
  README.md                  # package-only quick start
  LICENSE                    # package-only license
  github-labels.json         # hosted-label catalog
  files/                     # mirrors target repository paths
    AGENTS.md
    .agents/
      guidelines/
      conventions/
      skills/                # skills; sync also installs them under .claude/skills/
    docs/templates/
    scripts/sync-docs.py
docs/project/                # documentation about repo-seed
scripts/repo-seed.py         # maintainer tooling: build, labels, notes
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
python scripts/repo-seed.py build   # writes dist/
```

`repo-seed.py` also has `labels` and `notes` subcommands (`--help` lists them).
The full validation list is in [`AGENTS.md`](AGENTS.md#repository-validation). CI runs the same commands.

The build writes `dist/repo-seed-pack-<version>.zip` from `pack/manifest.json`.

## Project and Community

- [Architecture and compatibility](docs/project/architecture.md)
- [Document ownership](docs/project/document-ownership.md)
- [Issue guidance](pack/files/.agents/guidelines/issues.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

Repo Seed is available under the [MIT License](LICENSE).

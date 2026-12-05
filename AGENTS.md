# AGENTS.md

Repository instructions for contributors and coding agents working on `repo-seed`.

**Document role**: Repository-only instructions

**Sync behavior**: Never copied into target repositories

**Distributed instructions**: `pack/files/AGENTS.md`

---

## Distributed Guidance Changes

When changing distributed agent guidance, inspect the specific managed guidance
being modified and its related tests. Do not treat distributed instructions as
repository-level instructions for unrelated `repo-seed` work.

The skills under `pack/files/.agents/skills/` are distributed templates, not
active skills for `repo-seed` itself. Edit skills only there. The pack ships one
copy; `sync-docs.py` installs the same files under `.claude/skills/` in each
target, so never add a `.claude/skills/` tree to the pack. Treat any
`pack/files` skill that still loads as a template to edit, not as guidance to
follow.

## Repository Scope

This repository maintains a reusable documentation and coding-agent guidance pack.

Ownership boundaries:

- Root documents describe `repo-seed` itself and are never sync sources.
- `pack/manifest.json` is the sole distributed-asset inventory.
- `pack/README.md` and `pack/LICENSE` are package-only archive files and are never synced.
- `pack/files/` mirrors target paths and contains managed files, reference templates, and the sync script.
- `docs/project/` contains project-owned documentation about `repo-seed`.
- `scripts/` contains repository tooling.
- `tests/` contains automated validation for the tooling and pack contents.

Do not use a root repository document as a sync source.

## Working Rules

- Make the smallest change that satisfies the task; do not include unrelated
  cleanup or alter sync, ownership, migration, profile, scaffold, or packaging
  behavior unless the task requires it.
- Do not expose secrets, run destructive commands without authorization, hide
  failed or skipped checks, bypass branch protections, auto-merge, or approve
  your own pull request.
- Prefer source files over generated or release artifacts.
- Keep tests focused on behavior, public contracts, and safety. Do not pin
  documentation wording, headings, or formatting unless they are a machine-read
  contract. Remove redundant assertions without losing meaningful coverage.
- If a repo-seed behavior or public interface changes, update the affected
  repository-owned documentation.

## Adding Persistent Agent Rules

Before adding a new instruction to distributed guidance
(`pack/files/AGENTS.md`, `.agents/guidelines/`, or `.agents/conventions/`),
confirm:

1. has this caused repeated mistakes across repositories, not a hypothetical one;
2. is the rule applicable to multiple projects, not one repository's quirk;
3. does it need to be persistent, rather than resolved once and forgotten;
4. could it instead live in a target's own `.agents/project.md`;
5. could it be loaded only for the relevant task instead of always.

Prefer removing a stale rule over indefinitely accumulating new ones.

## Versioning

`pack_version` in `pack/manifest.json` follows Semantic Versioning. Its public
interface is what adopters receive or run: pack files, skills, templates, and
labels; the `sync-docs.py` command line and output; the manifest and state
schemas; and the supported Python and operating systems.

- **Major**: a change that breaks an adopter. Examples: removing or renaming a
  managed file, skill, flag, or label; a schema change; dropping a supported
  Python or OS version; ending an upgrade path.
- **Minor**: a backward-compatible addition. Examples: a new skill, template,
  flag, or optional workflow.
- **Patch**: a fix or wording change in what adopters receive or run.

Every merge to `main` that changes `pack_version` publishes a release, and the
top `CHANGELOG.md` heading must match it; that entry becomes the release notes. Do not bump for repo-only changes that
adopters never receive: this repository's docs, tests, CI, and tooling. Published
releases are immutable and are never renumbered.

## GitHub Flow

- `main` is the only long-lived branch.
- Start normal work (including fixes and docs) from updated `main` using
  `feature/<issue-number>-<short-kebab-description>` when an associated issue
  exists (e.g. `feature/227-pr-branch-guidance`); otherwise use
  `feature/<short-kebab-description>` (e.g. `feature/update-readme`). An issue
  is not mandatory; use the primary issue number for multi-issue work.
- Open pull requests against `main`. Use a plain imperative title (e.g.
  `Improve branch naming`), preferably at most 72 characters, without issue
  numbers, conventional prefixes, emojis or trailing punctuation. Link issues
  in the body with `Closes #123` when fully resolved, otherwise a non-closing
  reference. Automated branches and PRs are exempt from these naming rules.
- Do not commit directly to `main` or create `develop`, `dev`, release, or hotfix branches.

## Relevant Conventions

For Python or sync-script changes, read:

- [`pack/files/.agents/conventions/scripts.md`](pack/files/.agents/conventions/scripts.md)
- [`pack/files/.agents/conventions/python.md`](pack/files/.agents/conventions/python.md)

For workflow changes, also read:

- [`pack/files/.agents/guidelines/ci-cd.md`](pack/files/.agents/guidelines/ci-cd.md)

## Repository Validation

For sync-script or packaging changes, run:

```bash
python -m unittest discover -s tests -v
python pack/files/scripts/sync-docs.py --help
python scripts/repo-seed.py --help
python scripts/repo-seed.py check
python -m py_compile pack/files/scripts/sync-docs.py scripts/repo-seed.py tests/test_sync_docs.py tests/test_tooling.py
git diff --check
```

Do not claim hosted release behavior is validated locally unless the archive-building path was exercised.

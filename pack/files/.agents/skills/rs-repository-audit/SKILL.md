---
name: rs-repository-audit
description: Audits a repository that uses or is expected to use repo-seed for installed-state drift, workflow references, and relevant hosted setup, and reports actionable findings without changing anything. Use when asked to audit, check, validate, compare, or find drift in a repo-seed repository, including stale artifacts and competing agent guidance. To apply updates use rs-repository-upgrade.
---

# Repository Audit

Follow the applicable `AGENTS.md` files and `.agents/project.md` when it exists.
This skill covers repo-seed drift and relevant adoption setup, not general code
review. Use `rs-code-review` for that and do not repeat the coding guidance in
`AGENTS.md` or `.agents/guidelines/`.

The audit is read-only. Do not edit files or run a writing sync unless the user
separately asks for fixes.

## Workflow

1. Establish the evidence. Read `.repo-seed-state.json` for the pack version,
   profile, convention selection, managed files, and tombstones. If it is
   missing, the repository has no recorded repo-seed install; say so and audit
   only what the user asked for against an explicitly requested profile.
2. Locate the pack to compare against: an extracted release archive or a
   repo-seed checkout containing `manifest.json` and `files/`. Use the one the
   user names. Do not download one without permission. Without a source pack,
   deterministic comparison is impossible, so report that and continue with
   the evidence you can inspect.
3. Run the pack's sync script instead of reimplementing its logic. Prefer the
   copy in the source pack; the target's `scripts/sync-docs.py` may itself be
   out of date. Run `python <pack>/files/scripts/sync-docs.py --source <pack> --target <repo> --audit`
   for drift diagnostics, then `--dry-run` with the same arguments to see what
   a sync would change. Both write nothing. Pass `--profile` or `--conventions`
   only to test a selection, and say that you did. Never run without `--audit`
   or `--dry-run`.
4. Classify every reported line and every other observation into the categories
   below. The script's output is the deterministic source for managed files,
   stale paths, and selection; add the checks it cannot make.
5. Look for competing or duplicated agent guidance the script does not judge:
   other agent instruction files that contradict or repeat managed guidance
   (for example a second root instruction file, a `CLAUDE.md` that is no longer
   a thin wrapper, or `.agents/project.md` restating managed rules), skills
   under `.agents/skills/` or `.claude/skills/` whose names or purposes
   overlap a managed skill, and differences between the two skill surfaces.
6. Check actual reusable workflow references and relevant hosted settings as
   described below, unless the user restricts the audit to offline drift.
   Open other project-owned files only when needed to explain a finding.
7. Verify each candidate finding before reporting it. Do not report style-only
   points or speculative cleanup.

## Adoption Setup

Report this separately from managed drift. The offline sync CLI is the
source of truth for managed assets, not hosted settings.

- Read actual caller files under `.github/workflows/` (including customized
  names) that use repo-seed's reusable `sync.yml` or `audit.yml`. Report their
  exact refs and paths, or state that no caller was found. Do not assume the
  managed template is the active caller.
- Report the installed pack from target state, the source pack used for the
  comparison, and each reusable workflow ref. For a sync caller, report its
  explicit `with.pack-version` pin, or latest-release selection when absent.
  If a pin/ref is computed dynamically or a ref is a SHA or branch, report
  the literal value and any unresolved version. Compare known version tags
  with the installed version (equal, older or newer); a mismatch alone is
  informational, not drift. A newer caller need not install the same pack.
- For a GitHub-hosted target, use already authorized read-only hosted tools
  to check the settings below. Resolve the actual remote repository before
  querying; if the host, target or credentials cannot be verified, say so.
  Do not acquire credentials, request wider permissions or change settings.
  For example, with authorized GitHub CLI access use GET requests to the
  following endpoints (replace `OWNER/REPO` with the verified repository):

  | Setting | Evidence |
  | --- | --- |
  | Actions can create PRs (when a sync caller uses the built-in token) | `repos/OWNER/REPO/actions/permissions/workflow`, field `can_approve_pull_request_reviews` |
  | Dependabot alerts | `repos/OWNER/REPO/vulnerability-alerts`, HTTP 204 enabled; 404 disabled only if access is independently established |
  | Dependabot security updates | `repos/OWNER/REPO/automated-security-fixes`, fields `enabled` and `paused` when returned |
  | Automatically delete merged branches | `repos/OWNER/REPO`, field `delete_branch_on_merge` |

  Use a status-bearing GET (e.g. `gh api --include repos/OWNER/REPO/vulnerability-alerts`)
  for the alerts check. Consult the current [GitHub REST documentation](https://docs.github.com/en/rest/repos/repos)
  and [Actions permissions documentation](https://docs.github.com/en/rest/actions/permissions)
  for endpoint access requirements. An unavailable endpoint, permission
  denial, ambiguous 404 or omitted field is **unverifiable**, not disabled.
  Report enabled, disabled, paused (if relevant), not applicable or
  unverifiable, with evidence and the manual Settings location when needed.
  A non-GitHub repository or an absent caller may make a check inapplicable.
  A Dependabot YAML file alone proves neither alerts nor security updates.

For example, installed 7.0.1 and sync ref v7.0.2 with no pack pin means the
caller is newer and selects the latest release; it does not prove a failed
sync. An equal version is not proof of clean managed files. A caller pinned
to pack 7.0.1 can legitimately keep that version. With no caller, report
manual adoption and omit caller-specific settings; with insufficient access,
state exactly which hosted settings remain unverified.

## Categories

- **Managed drift**: managed files that are missing, or whose content differs
  from the pack, including a target pack version behind the source.
- **Stale artifacts**: tombstoned or no-longer-managed paths awaiting review,
  and obsolete known repo-seed files still present.
- **Selection inconsistencies**: a profile or convention selection that is
  unrecorded, unknown, unavailable, or inconsistent with what is installed,
  such as an installed convention that is no longer selected.
- **Competing guidance**: duplicated or conflicting agent instructions.
- **Intentional project-owned differences**: customized scaffolds, README,
  CHANGELOG, `.agents/project.md`, child `AGENTS.md` files, workflows, GitHub
  templates, and `docs/project/`. These are not drift. List them separately and
  do not recommend overwriting them.
- **Adoption setup**: actual workflow/pack version selection and confirmed hosted
  settings findings; report these separately from managed drift.
- **Unverifiable**: anything that needs human judgment or evidence you could
  not obtain, including inaccessible hosted settings.

## Findings

Report concrete findings first, ordered by impact. For each actionable finding
give the affected path or state, the expected repo-seed behavior, the evidence
(the script line or file inspected), and the smallest useful correction, such as
the sync command that would resolve it. A managed file edited locally is
corrected by a sync, which overwrites the edit, so say that before recommending
it. Then list adoption setup results, intentional project-owned differences and
unverifiable items. For a disabled applicable setting, recommend a specific
manual Settings correction. If nothing is wrong, say so.

## Completion

State the source pack and version compared, the exact commands run and whether
each succeeded, the refs and hosted settings inspected, and any category you
could not check. Never claim a comparison
was made when it was not. Do not create branches, commit, push, or change hosted
state.

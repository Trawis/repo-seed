# CI/CD Guidance

**Document role**: Managed coding-agent guidance
**Sync destination**: `.agents/guidelines/ci-cd.md`

Use this guidance for workflows, releases, deployments, or infrastructure automation.

## Boundaries

- Change CI/CD only when the task explicitly requires it.
- Preserve the provider, triggers, permissions, gates, environments, and secret references.
- Make the narrowest relevant workflow or job change.
- Do not add publishing, deployment, infrastructure, or broad write permissions implicitly.
- Never print secrets or guess secret names.
- Do not weaken required checks or approvals.

Start with checkout, dependency restore and the checks relevant to the project.
Build or publish only when needed. Add deployment only when its target, trigger,
credentials, rollback and validation are documented.

## Dependency Automation

When configuring Dependabot, prefer weekly routine version checks unless the
project needs another cadence. Set `labels: ["type: chore"]` for each relevant
update entry after verifying that the hosted label exists; otherwise Dependabot's
default labeling can introduce labels outside the canonical catalog. Preserve
project-owned configuration, other ecosystems and security-update settings.
See [issue guidance](issues.md) for the canonical labels.

When a pinned runtime or platform blocks a framework's next major release,
document that constraint. Prefer a dependency-specific major-version exclusion
for routine version updates rather than ignoring the dependency entirely. For
example, within the applicable Dependabot update entry, if the supported PHP
version prevents a Laravel major upgrade:

```yaml
ignore:
  - dependency-name: laravel/framework
    update-types: ["version-update:semver-major"]
```

Revisit the exclusion when the platform changes. Check the current
[Dependabot options](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)
and do not suppress security remediation. A successful update run with no PRs
does not establish that dependencies are current or secure.

Recommend enabling Dependabot alerts and security updates separately from
scheduled version checks. Review unresolved advisories, including those blocked
by platform constraints. Where the ecosystem supports it, run a visible
dependency security check in CI (e.g. `composer audit` or `npm audit`), using
the appropriate manifest/lockfile and installed dependency scope. Follow the
project's blocking or reporting policy, but do not hide advisory results or
treat successful version automation as a security check. Change project-owned
configuration or hosted settings only with authorization.

## Versioning

For projects with a versioned public interface, default to
[Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html), unless an
established project or ecosystem policy differs. Unversioned projects need
not adopt SemVer. Record the compatibility contract, canonical version source
and release policy in project-owned guidance (e.g. `.agents/project.md`).

For stable versions (`MAJOR.MINOR.PATCH`), choose the increment from the
highest-impact change since the relevant previous release, not issue labels
or commit counts. For example, starting at `2.4.1`:

| Change | Next version |
| --- | --- |
| Incompatible public interface change | `3.0.0` |
| Compatible public functionality or deprecation | `2.5.0` |
| Compatible bug fix only | `2.4.2` |

Substantial internal improvements may justify a minor release; routine
maintenance need not trigger a release. For initial development (`0.y.z`),
the public interface is not yet stable; `1.0.0` establishes it. Optional
pre-release suffixes (e.g. `2.5.0-alpha.1`, `2.5.0-beta.1`, `2.5.0-rc.1`)
rank below the corresponding normal release. Build metadata (e.g.
`2.5.0+build.42`) does not affect precedence. Follow the specification for
identifier syntax and ordering.

- Follow the project's release cadence; do not automatically bump every PR.
  Coordinate version changes with the release being prepared. For projects
  that release on each merge, finalize the version and changelog against the
  current base shortly before merging. If another release-bearing PR merges
  first, update the remaining branch from the current base, recompute the
  appropriate next version from the actual release history, and reconcile
  changelog entries without dropping other changes. Verify release metadata
  again before merge; do not reuse an already published version. For batched
  releases, coordinate the version with the batch instead.
- Record meaningful changes in the changelog and document migration steps
  for breaking changes when applicable. Keep the canonical version, changelog,
  release tag, artifact version and release notes consistent.
- Publish only when authorized by the task or established release workflow.
  See [Git release guidance](git.md#releases) for branch and tag conventions.
  Do not introduce mandatory versioning tools or CI enforcement.

## Builds and Releases

- Build from the reviewed source commit using declared runtime and tool versions,
  dependency lockfiles where supported, and pinned external inputs. Prefer full
  commit SHAs for third-party GitHub Actions when immutability matters.
- Keep release versions, tags and published artifacts immutable. Publish a new
  version for corrections instead of replacing existing release contents.
- Record the source commit, version, build inputs and artifact SHA-256. Verify
  archive contents and checksums before publishing; publish the checksum with
  the artifact. Use signed provenance or attestations when the project requires
  them; a checksum from the same publisher is not independent authentication.
- Prefer publishing the artifact that passed validation rather than rebuilding
  it with different inputs. Application-specific acceptance, installation,
  upgrade and deployment checks remain the consuming project's responsibility.
- Use existing suitable utilities, such as the optional archive verifier in
  [project-tools](https://github.com/Trawis/project-tools), where available.
  Do not introduce a mandatory shared pipeline or runtime dependency.

## Runners and Permissions

- Default to GitHub-hosted runners for GitHub Actions. Use self-hosted runners
  only by explicit project opt-in for trusted workloads; isolate them from
  untrusted pull requests, credentials and production infrastructure. Runner
  labels select eligible runners, not automatic failover.
- Keep validation read-only wherever possible. Grant publishing and deployment
  permissions only to the jobs that need them, on trusted refs and with the
  configured approval gates. Do not execute untrusted PR code with release
  credentials or a privileged `pull_request_target` context.
- Scope secrets to the jobs and environments that require them. Prefer
  short-lived credentials where supported. Never publish secrets in artifacts
  or logs.

## Validation

- Check workflow syntax when possible.
- Run equivalent local commands when practical. Pin formatter versions
  directly or through committed lockfiles, use the project's installed
  formatter binaries or wrapper scripts, and keep local and CI invocation
  consistent (runtime, configuration, working directory, ignore rules and
  file scope). Diagnose differences by running the same command against
  the unchanged base.
- If the base already fails formatting checks, report the existing failures
  separately from newly introduced ones. Check or format only changed
  files when project policy permits; use changed-file checks as a scoped
  supplement rather than a substitute for required CI. Do not silently
  reformat unrelated files or weaken required checks.
- Recheck triggers, paths, permissions, environments, and branch targets.
- State which behavior still needs hosted verification.

Update project documentation when a change affects build commands, releases, deployment, secrets, environments, or approval steps.

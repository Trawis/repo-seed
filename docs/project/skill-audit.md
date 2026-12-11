# Skill Audit

**Document role**: `repo-seed` project documentation

**Sync behavior**: Never copied into target repositories

Record of the keep/adapt decision for each distributed skill, made by reading
the full upstream skills at the pinned revisions below. The license of each
derived skill's upstream is recorded in `pack/skill-sources.json`. Skills
marked "ideas only" restate adopted ideas in repo-seed's
own words and copy no text, so they need no `pack/skill-sources.json` entry
(see [Upstream-derived skills](upstream-skills.md)).

| Upstream | Revision inspected |
|---|---|
| `mattpocock/skills` | `49dd158d1076134a641b33efb035946536778336` |
| `obra/superpowers` | `bb92a77741419a4ab5f06e711a283343f1ada0c3` |
| `github/spec-kit` | `f6e72bc8523de8ec8368129cbdea78d45f27cef8` |
| `addyosmani/agent-skills` | `aeac41d4d005999432bb7312f7ff06383a91d59d` |

Upstream issue trackers were not checked (the GitHub API returned 403), so known
upstream defects were not reviewed.

## Decisions

| Skill | Decision | Adopted | Not adopted |
|---|---|---|---|
| `rs-bug-fix` | Adapt, ideas only | Reliable reproduction, falsifiable hypotheses, one variable at a time, greppable debug markers, real-seam regression test, stop after repeated failures, secret redaction | Shell script template, mandatory phase gates, `superpowers:` namespace, automatic commits and PRs |
| `rs-code-review` | Adapt, ideas only | Merge-base pinning, cited rules, smells as judgement calls, standards findings kept separate; later, acceptance review against the originating spec, omitted and unrequested work, regression-test evidence | Parallel sub-agents, full smell catalog, issue-tracker fetch, severity labels, posting review actions |
| `rs-refactor` | Keep | None | The inspected upstreams do architecture discovery, not behavior-preserving edits |
| `rs-dependency-upgrade` | Keep | None | No upstream equivalent was found in the inspected repositories |
| `rs-technical-design` | Keep | None | Upstreams publish to issue trackers or write plans under their own paths |
| `rs-documentation-bootstrap` | Keep | None | `domain-modeling` is interactive and does not replace evidence-only documentation |
| `rs-issue-authoring` | New, ideas only (`triage`) | Concept-level duplicate search, claim verification, durable acceptance criteria, prior-rejection check | Tracker state machine, role labels, `.out-of-scope/` writes, automatic hosted writes |
| `rs-issue-implementation` | New, ideas only (`implement`, `implement-spec`) | State the ticket first, narrow checks while working, full suite at the end, review the finished work | Integration branches, worktrees, sub-agents, automatic commits, draft PRs, ticket closing |
| `rs-repository-audit` | New, repo-seed specific | None | Not derived from an upstream. It only orchestrates `sync-docs.py --audit` and adds read-only reporting rules |
| `rs-repository-bootstrap` | New, repo-seed specific | None | Not derived from an upstream. It only orchestrates a first `sync-docs.py` run and keeps scaffolds opt-in |
| `rs-repository-upgrade` | New, repo-seed specific | None | Not derived from an upstream. It only orchestrates the newer pack's `sync-docs.py` and owns no migration rules |
| `rs-test-driven-development` | New, derived (`tdd`, with Superpowers' `test-driven-development`) | Named seams, vertical slices, behavior over implementation, mocks only at boundaries, verified red failure, refactor only when green, mutation check | Iron law, rationalization tables, TDD for every change, extra `tests.md` and `mocking.md` |
| `rs-code-simplification` | New, derived (`addyosmani/agent-skills`) | Behavior-preservation test, project conventions, clarity over cleverness, one change at a time, modified tests signal a behavior change | `simplify-ignore` hook, slash commands, plugin manifest, evals, language examples, per-change commits |
| `rs-architecture-review` | New, derived (`improve-codebase-architecture`, with `codebase-design`) | Scoping, reading existing decisions first, friction questions, deletion test, seam discipline, ranking by strength | Generated HTML report, mandatory glossary and ADR files, grilling loop, design-it-twice sub-agents, proposing interfaces |

Derived skills have a `pack/skill-sources.json` entry. `rs-architecture-review`
stays read-only and separate from `rs-technical-design`, and `rs-code-simplification`
stays separate from `rs-refactor` by excluding behavior, compatibility, and
structural change.

No skill was split or retired. Skills are edited under `.agents/skills/`. The pack ships only that
tree, and `sync-docs.py` installs the same files under `.claude/skills/`, so both surfaces stay identical in targets.

## Consolidation review (2026-12-11, #247)

The original upstream adaptation decisions above remain historical evidence.
This review compares the current fourteen skill bodies against distributed
AGENTS.md and task-loaded guidelines. The [Claude Code capability
documentation](https://code.claude.com/docs/en/how-claude-code-works) and
[Codex prompting guide](https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide)
describe native repository inspection, editing and validation; this establishes
capability, not equivalent compliance with these skills.

| Skill | Decision in this revision | Distinct behavior to preserve or compare |
|---|---|---|
| rs-code-review | Reduce | Fixed comparison base, issue acceptance coverage, evidence and validation |
| rs-technical-design | Reduce | Design threshold, live design location, template, no implicit implementation |
| rs-documentation-bootstrap | Keep | Evidence-only documentation and optional project-owned context |
| rs-issue-authoring | Keep | Canonical issue contract, duplicate search, security reporting and hosted authorization |
| rs-issue-implementation | Keep | Live issue and acceptance conditions, scope and hosted authorization |
| rs-repository-audit | Keep | Offline sync audit, ownership and caller-reference reporting |
| rs-repository-bootstrap | Keep | Explicit selection, preview and first-install ownership |
| rs-repository-upgrade | Keep | Newer source script, recorded selection, overwrite preview and verification |
| rs-code-simplification | Keep pending comparison | Exact behavior preservation and test equivalence versus refactoring |
| rs-refactor | Keep pending comparison | Supported behavior, compatibility boundaries and structural cleanup |
| rs-bug-fix | Keep pending comparison | Reproduction loop, root cause, visual verification and stop conditions |
| rs-test-driven-development | Keep pending comparison | Explicit red-green-refactor with meaningful failing test |
| rs-dependency-upgrade | Keep pending comparison | Current migration evidence, lockfile and supported-runtime constraints |
| rs-architecture-review | Keep pending comparison | Read-only evidence-backed architecture friction and design boundary |

Static comparison identifies overlap in the last six skills, but the distinct
safeguards above are not demonstrated to survive retirement. No representative
agent runs with and without those skills were available in this review.
Retain names, manifest entries, licenses, notices and cross-references rather
than manufacturing a major release. Before deciding retirement, compare the
same scoped tasks with and without each candidate in separate sessions: verify
the identified safeguards and project contracts, record actual outcomes, and
only then decide whether a breaking removal is warranted. No new always-loaded
generic rules are needed.

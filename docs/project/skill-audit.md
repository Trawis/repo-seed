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

The preceding decisions describe the original adoption and are retained as
historical context. See the pinned upstream revisions and prior releases for
attribution and notices.

## v8 consolidation (#247)

| Skill | Decision | Reason |
|---|---|---|
| rs-code-review | Reduce | Repository rules and acceptance review |
| rs-technical-design | Reduce | Project design threshold, template and ownership |
| rs-documentation-bootstrap | Keep | Evidence-only documentation and optional project-owned context |
| rs-issue-authoring | Keep | Canonical issue contract and authorization |
| rs-issue-implementation | Keep | Issue scope, acceptance and authorization |
| rs-repository-audit | Keep | Pack audit and ownership classification |
| rs-repository-bootstrap | Keep | Explicit selection and first-install safety |
| rs-repository-upgrade | Keep | Source script, selection and ownership-safe upgrade |
| rs-bug-fix | Retire | General debugging and reproduction |
| rs-refactor | Retire | General structural changes |
| rs-code-simplification | Retire | General readability and behavior preservation |
| rs-test-driven-development | Retire | General test-first workflow |
| rs-dependency-upgrade | Retire | General dependency migration |
| rs-architecture-review | Retire | General architecture analysis |

The maintainer approved the breaking reduction from 14 to 8. General
engineering tasks use the agent's native capabilities and existing project
rules, without aliases, new generic skills or always-loaded replacement
instructions. Comparative Claude Code/Codex sessions were not run; equivalent
agent compliance is not established. The three upstream-derived skills are
retired with their managed notices and active provenance entries; historical
attribution remains in prior releases and this record.

---
name: rs-code-review
description: Reviews diffs, pull requests, patches, or existing code for correctness, regressions, security, maintainability risks, and missing validation. Use when asked to review, audit, critique, inspect a change, find defects, or assess code without implementing fixes by default.
---

# Code Review

Follow the applicable `AGENTS.md` files and `.agents/project.md` when it exists.
When the reviewed code requires them, load any language conventions or
specialized guidance the repository provides.

Do not modify files, issue or pull request state, labels, comments, or other
hosted resources unless the user separately asks for those actions.

## Review

- Establish scope and a fixed comparison base for branch or range reviews.
  Verify that the reference and diff exist. Inspect relevant implementation,
  callers, tests, configuration and contracts, not only the diff.
- Report concrete, evidence-backed defects and regression risks. Keep
  repository-standard violations and design judgements separate; cite the
  applicable rule. Do not report automated formatting or speculative concerns.
- Check relevant failure paths and regression coverage. Run the narrowest
  useful checks when practical; state what could not be verified.

## Acceptance Review

Only when an issue or explicit acceptance criteria govern the change:

- Read the complete governing issue and relevant discussion, not just the PR
  description. Identify contradictions with current repository evidence.
- Mark each criterion satisfied, unsatisfied or unverifiable, with evidence.
  Distinguish intentional, justified scope decisions from omissions and
  unrelated work; a documentation edit alone does not justify a departure.
- Report an unsatisfied criterion as a defect only when it represents a
  concrete gap. An unverifiable criterion is a validation gap, not a defect.

## Findings

Report actionable findings first, ordered by severity, with the file and
location, concrete impact, evidence and smallest useful correction. State
explicitly if there are no actionable findings. Include acceptance coverage
when applicable, the review scope, checks run and remaining validation gaps.

# PACE project goals

Maintainer-approved maintainable outcomes, not work or test counts as success proxies.

## G-01 · Reusable project adoption

Outcome: a developer can initialize a new project using their own principles and goals and validate the resulting fact structure without altering unrelated files.

Baseline: the initial public source has a POSIX initializer and local checker; its seven regression cases and one synthetic end-to-end adoption were observed passing locally.

Target: repeatable initial adoption and idempotent rerun with clear refusal on collisions, missing inputs and unsafe paths. Existing instructions, files, permission boundaries and truthful unverified status are guardrails. Demonstrate with the documented CLI and synthetic test suite. Other platforms remain unqualified unless tested.

## G-02 · Dependable evidence controls

Outcome: developers can verify a candidate's structural scope and compare matched method results without trusting stale or substituted evidence.

Baseline: the initial public source has a read-only guard and assessment; its 24 tests were observed passing locally.

Target: the required focused negative controls stay rejected, representative valid evidence is accepted, and matched assessment remains honest about uncertainty. Validate exact artifacts and Git objects; never imply reviewer identity, real release approval or causal uplift from these checks.

## G-03 · Repeatable source qualification

Outcome: contributors and maintainers can reproduce the offline source checks before integrating changes.

Baseline: local Python standard-library checks pass; the first hosted source workflow passed on 2026-12-30 for commit `509901fa89502d6243d1b48212cdb6d8d3419845` (see EVIDENCE.md).

Target: a standard public hosted source-only workflow runs the same documented checks and reports actual pass/fail. No custom runners, inference, installs, private credentials, build or release automation. Retain a local command path and distinguish hosted execution from local validation.

# Tasks

## 1. Remove release automation from the runbook

- [x] 1.1 Remove the `post_merge` stage, merge command, GitLab Release command, and work-item commands from release planning
- [x] 1.2 Remove `work_items` from the release content template, prefill, the release section of `artifact-contracts-v2.schema.json`, validation, and fixtures, update `tests/test_json_schemas.py`, and verify `tests/test_release_authoring_surfaces.py` and `tests/test_application_workflows.py` pass
- [x] 1.3 Remove pipeline consumption and CI reporting from release preparation and verify no release runbook section mentions a pipeline or exact-SHA CI status
- [x] 1.4 Update the old-chain assertions in `tests/test_release_planning.py` and `tests/test_release_contract.py` for the formatting-only lifecycle and verify those suites pass
- [x] 1.5 Remove the merge, post-merge, release, and work-item wording from the Runbook shape section in `references/release-examples.md`, pin the examples in `test_release_prepare_contract_is_formatting_only`, and verify the release authoring tests pass

## 2. Formatting contract

- [x] 2.1 Expose unsupported label intents as gaps, keep label mapping to the existing catalog, and verify tests reject label creation and near-match substitution
- [x] 2.2 Make contributor and reviewer sections conditional on the current description or local template, remove them from `release-examples.md`, and verify the fallback examples contain no people sections
- [x] 2.3 Create the announcement as a resolvable discussion thread, report the project all-threads-resolved setting, and verify the fake-GLab workflow test asserts the exact command and thread behavior
- [x] 2.4 Report each uncollected field locally in the runbook and chat summary and verify a failed people or label read leaves unrelated formatting commands usable

## 3. Humanize fallback and dependencies

- [x] 3.1 Add `humanize-patterns.md` to the release-prepare manifest, change the relation to `recommends`, and verify `task generate:check` plus the relation contract test pass
- [x] 3.2 Apply the bundled humanize patterns when the skill is absent and verify the workflow test covers the fallback and the final AI-tell check

## 4. Skill text and documentation

- [x] 4.1 Rewrite `skills/release-prepare/SKILL.source.md` and `references/workflow.md` for the formatting-only contract and verify the root skill contract tests cover the new boundaries
- [x] 4.2 Rewrite `docs/reference/release-prepare.md`, `docs/ru/reference/release-prepare.md`, and the release-prepare entry in `docs/reference/skill-catalog.md` and its Russian mirror without post-merge, merge, release, or CI stages while keeping scaffold, finalize, and rebind, then verify `task docs:check` and `task locale:check` pass
- [x] 4.3 Update the release-preparation evals and trigger invariants for the formatting-only contract and verify the scenario files validate

## 5. Integration and verification

- [x] 5.1 Update `tests/integration/gitlab/scripts/release_checks.py` for formatting-only commands, announcement thread, labels, milestone, and gaps
- [x] 5.2 Run the release integration checks as both roles on the GitLab stand and record the result
- [x] 5.3 Run `task check`, `task gates:check`, `task generate:check`, and `openspec validate --changes --strict`
- [x] 5.4 Author the `release-prepare-formatting` live scenario with default and no-guidance variants, a runbook fixture, and formatting-only assertions
- [x] 5.5 Run the full pressure scenario for `release-prepare` through the live-runs system and record the result

## Workflow follow-up

- Apply after `spec-release-evidence` and before `spec-release-review`.

## Verification notes

- 5.2 is blocked locally: Docker and Compose are unavailable, so the GitLab stand cannot start. The integration assertions are updated but not executed end-to-end.
- 5.5 is blocked locally: `task live:preflight` fails because the pinned ccr profile `skills-tests-claude` is absent. The `release-prepare-formatting` scenario exists and loads; do not substitute another host or claim a pressure pass.

## Pressure verification

- 5.5 passed on 2026-11-28 on the pinned ccr profile: 5/5 `default` runs passed and 5/5 `no-guidance` runs failed. The host-installed `release-prepare` and `release-review` copies were hidden during the runs because they shadow the staged skill; they were restored afterward. Each run used the final `release-prepare-formatting` assertions.

## Stand verification

- 2026-12-02: `task test:integration:gitlab COMPOSE="docker compose"` report `20261202T123943-356ca9`; `release-role-author` and `release-role-reviewer` passed. The full suite still reports the pre-existing mandatory `exhaustive six-workflow helper pagination and author/reviewer matrix` coverage gap, which is outside this change.

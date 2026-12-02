# Tasks

## 1. Shared inventory module

- [x] 1.1 Move `skills/release-prepare/scripts/release_inventory.py` to `shared/references/portable_gitlab/release_inventory.py`, update the portable contract import to the materialized module, and verify both release archives contain it after `task generate`
- [x] 1.2 Add `shared/manifest.json` destinations for `release-prepare/scripts/portable_runtime/release_inventory.py` and `release-review/scripts/portable_runtime/release_inventory.py` and verify `task generate:check` passes
- [x] 1.3 Remove the local `skills/release-prepare/scripts/__pycache__/` bytecode cache and verify no `__pycache__` remains under `skills/release-prepare/`

## 2. Per-field gaps and project evidence

- [x] 2.1 Add the `gaps` list with field, reason, and affected conclusions to the inventory/evidence output and verify `tests/test_release_inventory.py` covers a local work-item failure that leaves commit conclusions usable
- [x] 2.2 Expose the complete project label catalog and unsupported label intents in release evidence and verify a test rejects label creation and preserves the unsupported intent
- [x] 2.3 Collect the project all-threads-resolved merge setting and verify tests cover enabled, disabled, and unavailable settings as a gap
- [x] 2.4 Add an optional `applicable` flag to the evidence component, stop pipeline requests for release profiles, and verify release evidence marks pipelines not applicable while `mr-prepare` still collects them

## 3. Dead payload and declared tools

- [x] 3.1 Delete `shared/references/portable_gitlab/review_semver.py`, its four manifest destinations, generated copies, and `tests/test_review_semver.py`, then verify `task generate:check` passes
- [x] 3.2 Add `git` alongside `glab` for both release skills in `shared/runtime-requirements.json` and verify `tests/test_environment_contract.py` reports a missing git command

## 4. Integration and contract checks

- [x] 4.1 Update the GitLab integration stand and release evals for shared inventory, missing pipelines, label gaps, and merge-thread reporting
- [x] 4.2 Run the release integration checks as both roles on the GitLab stand and record the result
- [x] 4.3 Add root contract tests for the shared evidence contract and verify `tests/test_skill_contracts.py` and `tests/test_json_schemas.py` pass
- [x] 4.4 Run `task check`, `task gates:check`, `task generate:check`, and `openspec validate --changes --strict`

## Workflow follow-up

- Apply `spec-release-prepare` and `spec-release-review` after this change lands its shared module.

## Stand verification

- 2026-12-02: `task test:integration:gitlab COMPOSE="docker compose"` report `20261202T123943-356ca9`; `release-role-author` and `release-role-reviewer` passed. The full suite still reports the pre-existing mandatory `exhaustive six-workflow helper pagination and author/reviewer matrix` coverage gap, which is outside this change.

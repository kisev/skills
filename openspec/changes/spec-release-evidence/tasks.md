# Tasks

## 1. Shared inventory module

- [ ] 1.1 Move `skills/release-prepare/scripts/release_inventory.py` to `shared/references/portable_gitlab/release_inventory.py`, update the portable contract import to the materialized module, and verify both release archives contain it after `task generate`
- [ ] 1.2 Add `shared/manifest.json` destinations for `release-prepare/scripts/portable_runtime/release_inventory.py` and `release-review/scripts/portable_runtime/release_inventory.py` and verify `task generate:check` passes
- [ ] 1.3 Remove the local `skills/release-prepare/scripts/__pycache__/` bytecode cache and verify no `__pycache__` remains under `skills/release-prepare/`

## 2. Per-field gaps and project evidence

- [ ] 2.1 Add the `gaps` list with field, reason, and affected conclusions to the inventory/evidence output and verify `tests/test_release_inventory.py` covers a local work-item failure that leaves commit conclusions usable
- [ ] 2.2 Expose the complete project label catalog and unsupported label intents in release evidence and verify a test rejects label creation and preserves the unsupported intent
- [ ] 2.3 Collect the project all-threads-resolved merge setting and verify tests cover enabled, disabled, and unavailable settings as a gap
- [ ] 2.4 Add an optional `applicable` flag to the evidence component, stop pipeline requests for release profiles, and verify release evidence marks pipelines not applicable while `mr-prepare` still collects them

## 3. Dead payload and declared tools

- [ ] 3.1 Delete `shared/references/portable_gitlab/review_semver.py`, its four manifest destinations, generated copies, and `tests/test_review_semver.py`, then verify `task generate:check` passes
- [ ] 3.2 Add `git` alongside `glab` for both release skills in `shared/runtime-requirements.json` and verify `tests/test_environment_contract.py` reports a missing git command

## 4. Integration and contract checks

- [ ] 4.1 Update the GitLab integration stand and release evals for shared inventory, missing pipelines, label gaps, and merge-thread reporting, then verify the release integration checks pass
- [ ] 4.2 Add root contract tests for the shared evidence contract and verify `tests/test_skill_contracts.py` and `tests/test_json_schemas.py` pass
- [ ] 4.3 Run `task check`, `task gates:check`, `task generate:check`, and `openspec validate --changes --strict`

## Workflow follow-up

- Apply `spec-release-prepare` and `spec-release-review` after this change lands its shared module.

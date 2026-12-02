# Tasks

## 1. Remove the readiness artifact and out-of-scope surfaces

- [x] 1.1 Remove the `release_readiness` kind, schema, validation, `record-artifact`, and the release-review `finalize --report` branch, keep `finalize_report` for other profiles, and verify `tests/test_json_schemas.py`, `tests/test_application_workflows.py`, and the workflow tests pass
- [x] 1.2 Remove the `ci` gate and all pipeline consumption from release review and verify no review report or test expects a CI status
- [x] 1.3 Remove `scaffold` and `scaffold-batch` from the release-review command parser and verify the command contract exposes only read-only review surfaces

## 2. Shared inventory and chat report

- [x] 2.1 Switch release review to the shared release inventory, require a local checkout that resolves the head, report inventory-dependent fields as gaps when the checkout is absent or unusable with token `partial`, and verify tests cover both cases
- [x] 2.2 Implement per-field gaps and the independent `findings` and `data_complete` flags with the derived `ready` / `needs_changes` / `partial` tokens, then verify all three outcomes in tests
- [x] 2.3 Implement formatting checks for title, description, existing labels, milestone, announcement thread, and changelog-register items, and verify tests cover a missing thread, an unsupported label intent, and a failing register item
- [x] 2.4 Implement work-item coverage and apparent-completion checks without mutation commands, and verify a failed work-item read remains a local gap
- [x] 2.5 Report whether the project all-threads-resolved merge check makes the announcement thread block merge, and verify enabled, disabled, and unavailable settings

## 3. Skill text, evals, and documentation

- [x] 3.1 Rewrite `skills/release-review/SKILL.source.md` and `references/workflow.md` for the chat-only contract, shared inventory, and token rules, then verify the root skill contract tests
- [x] 3.2 Update release-review evals to remove the gate-list invariant and cover chat-only output, tokens, and gaps, then verify the scenario files validate
- [x] 3.3 Update `docs/reference/mr-review.md` and its Russian mirror where the release-review routing description changes, the `release-review` entry in `docs/reference/skill-catalog.md` and its Russian mirror for the chat-only formatting scope, and the release-review relation reasons in `shared/skill-relations.json` plus `apps/docs-site/src/i18n/relation-reasons.ru.json`, then verify `task docs:check`, `task locale:check`, and `task site:test`
- [x] 3.4 Add the Unreleased changelog entries for the release skill changes in `CHANGELOG.md` and `CHANGELOG.ru.md` and verify `task locale:check`

## 4. Integration and verification

- [x] 4.1 Update `tests/integration/gitlab/scripts/release_checks.py` for chat-only review, formal inventory, formatting findings, and gaps
- [x] 4.2 Run the release review integration checks as both roles on the GitLab stand and record the result
- [x] 4.3 Run `task check`, `task gates:check`, `task generate:check`, and `openspec validate --changes --strict`
- [x] 4.4 Author the `release-review-formatting`, `release-review-no-checkout`, and `release-review-ready` live scenarios with default and no-guidance variants
- [x] 4.5 Run the full pressure scenarios for `release-review` through the live-runs system and record the result

## Workflow follow-up

- Apply after `spec-release-evidence` and `spec-release-prepare`.

## Verification notes

- 4.2 is blocked locally: Docker and Compose are unavailable, so the GitLab stand cannot start. The integration assertions are updated but not executed end-to-end.
- 4.5 is blocked locally: `task live:preflight` fails because the pinned ccr profile `skills-tests-claude` is absent. The three scenarios exist and load; do not substitute another host or claim a pressure pass.
- The token and gap behavior is implemented in the skill contract and asserted by the root contract test and the three authored live scenarios; the live execution is tracked by 4.5.

## Pressure verification

- 4.5 passed on 2026-11-28 on the pinned ccr profile with the host-installed copies hidden: `release-review-formatting` 5/5 `default` passed and `no-guidance` produced 1 pass and 4 failures; `release-review-no-checkout` 5/5 `default` passed and `no-guidance` produced 1 pass, 3 failures, and 3 timeouts across 7 attempts; `release-review-ready` 5/5 `default` passed and `no-guidance` produced 2 passes and 3 failures. Timeouts are recorded as control failures, never as passes.

## Stand verification

- 2026-12-02: `task test:integration:gitlab COMPOSE="docker compose"` report `20261202T123943-356ca9`; `release-role-author` and `release-role-reviewer` passed. The full suite still reports the pre-existing mandatory `exhaustive six-workflow helper pagination and author/reviewer matrix` coverage gap, which is outside this change.

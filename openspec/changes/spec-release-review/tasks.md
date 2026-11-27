# Tasks

## 1. Remove the readiness artifact and out-of-scope surfaces

- [ ] 1.1 Remove the `release_readiness` kind, schema, validation, `record-artifact`, and the release-review `finalize --report` branch, keep `finalize_report` for other profiles, and verify `tests/test_json_schemas.py`, `tests/test_application_workflows.py`, and the workflow tests pass
- [ ] 1.2 Remove the `ci` gate and all pipeline consumption from release review and verify no review report or test expects a CI status
- [ ] 1.3 Remove `scaffold` and `scaffold-batch` from the release-review command parser and verify the command contract exposes only read-only review surfaces

## 2. Shared inventory and chat report

- [ ] 2.1 Switch release review to the shared release inventory, require a local checkout that resolves the head, report inventory-dependent fields as gaps when the checkout is absent or unusable with token `partial`, and verify tests cover both cases
- [ ] 2.2 Implement per-field gaps and the independent `findings` and `data_complete` flags with the derived `ready` / `needs_changes` / `partial` tokens, then verify all three outcomes in tests
- [ ] 2.3 Implement formatting checks for title, description, existing labels, milestone, announcement thread, and changelog-register items, and verify tests cover a missing thread, an unsupported label intent, and a failing register item
- [ ] 2.4 Implement work-item coverage and apparent-completion checks without mutation commands, and verify a failed work-item read remains a local gap
- [ ] 2.5 Report whether the project all-threads-resolved merge check makes the announcement thread block merge, and verify enabled, disabled, and unavailable settings

## 3. Skill text, evals, and documentation

- [ ] 3.1 Rewrite `skills/release-review/SKILL.source.md` and `references/workflow.md` for the chat-only contract, shared inventory, and token rules, then verify the root skill contract tests
- [ ] 3.2 Update release-review evals to remove the gate-list invariant and cover chat-only output, tokens, and gaps, then verify the scenario files validate
- [ ] 3.3 Update `docs/reference/mr-review.md` and its Russian mirror where the release-review routing description changes, the `release-review` entry in `docs/reference/skill-catalog.md` and its Russian mirror for the chat-only formatting scope, and the release-review relation reasons in `shared/skill-relations.json` plus `apps/docs-site/src/i18n/relation-reasons.ru.json`, then verify `task docs:check`, `task locale:check`, and `task site:test`
- [ ] 3.4 Add the Unreleased changelog entries for the release skill changes in `CHANGELOG.md` and `CHANGELOG.ru.md` and verify `task locale:check`

## 4. Integration and verification

- [ ] 4.1 Update `tests/integration/gitlab/scripts/release_checks.py` for chat-only review, formal inventory, formatting findings, and gaps, then verify the review integration checks pass as both roles
- [ ] 4.2 Run `task check`, `task gates:check`, `task generate:check`, and `openspec validate --changes --strict`
- [ ] 4.3 Run the full pressure scenario for `release-review` through the live-runs system and record the result

## Workflow follow-up

- Apply after `spec-release-evidence` and `spec-release-prepare`.

# Proposal

## Why

`release-review` was introduced as the independent, read-only readiness check for a release MR. Its current implementation no longer supports that job: it has no tag-to-head inventory, does not collect linked work items, writes a private readiness artifact that the skill text never mentions, and still validates a CI gate that is outside the formatting scope. The result is a second look with less evidence than the preparation it is supposed to check.

## What Changes

- **BREAKING**: make `release-review` chat-only. Remove the `release_readiness` artifact, `record-artifact`, the release-review `finalize --report` path, and its schema.
- Use the shared release evidence engine to build a formal tag-to-head inventory, component MR evidence, discussions, work items, project labels, and merge-thread policy.
- Require a local checkout that resolves the release head exactly; report gaps for fields that cannot be collected.
- Remove the CI gate and all pipeline review. Keep the review focused on release MR formatting: title, description, labels, milestone, announcement thread, SemVer/type/release consistency, and content coverage.
- Report per-field gaps and derive one stable token: `partial` when required data is missing, otherwise `needs_changes` when findings exist, otherwise `ready`.
- Check whether the announcement thread exists and whether the project merge check makes it block merge.
- Remove unused `scaffold` and `scaffold-batch` surfaces from the release-review command contract.
- Update the workflow, entrypoint text, evals, integration stand, and root contract tests.

## Capabilities

### New Capabilities

- `release-review`: the independent chat-only review contract for one release MR, its shared evidence, formatting checks, per-field gaps, and stable outcome tokens.

### Modified Capabilities

None.

## Impact

`skills/release-review/`, `shared/references/portable_gitlab/artifact-contracts-v2.schema.json`, the shared portable contract, `shared/skill-relations.json`, `apps/docs-site/src/i18n/relation-reasons.ru.json`, release evals, root contract tests, and the GitLab integration stand.

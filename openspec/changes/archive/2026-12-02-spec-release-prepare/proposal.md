# Proposal

## Why

`release-prepare` currently prepares a full release chain: pre-merge formatting, merge, post-merge GitLab Release, work-item closures, and pipeline reporting. The skill's job is narrower: prepare the release MR formatting so a human can review and merge it. The wider chain hides that boundary, adds CI and publishing concerns the skill does not own, and couples the runbook to commands the owner does not want.

## What Changes

- **BREAKING**: narrow the runbook to formatting-only commands: update the release MR title, description, labels, milestone, and create the announcement discussion thread. Remove merge, GitLab Release, post-merge refresh, and work-item close/comment commands.
- Keep the content-addressed stable runbook lifecycle (`scaffold`, `finalize`, one-step `rebind`); only the post-merge, merge, release, work-item, and CI phases are removed.
- Treat work items as evidence for completeness and changelog items, not as actions; remove work-item decision rows and their machine prefill.
- Map semantic label intent to the project's existing label catalog; report unsupported intents as gaps and never propose a new label.
- Keep contributors and reviewers only when the current MR description or local template already contains those sections; remove them from the built-in fallback structure.
- Create the announcement as an unresolved discussion thread and report whether the project's all-threads-resolved merge check is enabled.
- Replace the hard `humanize` dependency with the bundled `humanize-patterns.md` fallback and change the relation to `recommends`.
- Report each uncollected field as a local gap instead of blocking the whole runbook.
- Remove pipeline collection and CI reporting from release preparation.
- Update the workflow, entrypoint text, built-in examples, and the release-preparation docs page and its Russian mirror.

## Capabilities

### New Capabilities

- `release-prepare`: the formatting-only release MR runbook contract, its inputs, label and milestone mapping, announcement thread, per-field gaps, and manual publication boundary.

### Modified Capabilities

None.

## Impact

`skills/release-prepare/`, `shared/references/portable_gitlab/contract.py` release-planning branches, `shared/references/portable_gitlab/artifact-contracts-v2.schema.json`, `shared/manifest.json`, `shared/skill-relations.json`, `docs/reference/release-prepare.md` and its Russian mirror, release evals, root contract tests, `tests/test_json_schemas.py`, and the GitLab integration stand.

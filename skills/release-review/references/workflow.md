# Release MR review

Read `references/interaction-contract.md`, `references/gitlab-workflow.md`, `references/manual-publication.md`, and `references/portable-gitlab-contracts-v2.md`. This skill is chat-only and independent: it reports in the response, writes no user-facing artifact, performs no GitLab mutation, and never calls `release-prepare` or reuses its runbook. Review formatting only.

## Exact input and shared inventory

Accept exactly one release MR URL and one local checkout that resolves the exact base, start, and head SHA. Without a URL, ask for the link; never infer it from a branch or review a batch. Run `scripts/review_release.py prepare --url <url>` for the read-only MR snapshot, then `scripts/review_release.py inventory --evidence <evidence-path> --repo-root <checkout>` for the same tag-to-head inventory that `release-prepare` uses. Add `--previous-ref <stable-tag-or-full-sha>` only for an explicitly confirmed boundary.

Treat `diff_refs.head_sha` as the release head and verify that the checkout resolves it exactly. When the checkout is absent, unusable, or does not resolve the exact base, start, and head, report every inventory-dependent field as a gap, set the outcome token to `partial`, and never claim a reviewed range or inferred component coverage. Resolve every release commit and associated component MR with complete pagination; treat an unresolved range, association error, truncation, or incomplete MR, discussion, approval, note, or work-item read as a local gap for that field. Do not suppress conclusions from fields that were collected completely.

Use only GET-only GitLab reads and local Git reads. Do not create a worktree, clone, branch, or modify the checkout, MR, issue, release, pipeline, or any other external system. No pipeline endpoint is requested and no CI status is assessed.

## Formatting checks

Verify the release MR title, description, existing labels, milestone, and announcement discussion thread:

- Title identifies the release and the exact version, without placeholders or an unrelated scope.
- Description keeps the release structure, states the included changes, compatibility and migration, and required actions, and contains no work-item close or comment instruction.
- Labels use exact names from the complete project catalog for the release marker and the confirmed compatibility impact. When the catalog has no label for the release intent, report the unsupported release intent as a finding that needs a human decision; never propose creating a label or substituting a near match. When the catalog has the label but the MR does not use it, report the missing exact label.
- Milestone is present and agrees with the declared version.
- An announcement discussion thread exists. When it is missing, report a finding with the minimum fix. When it exists, report whether it is unresolved and resolvable.

Check that the declared version, change type, release marker, compatibility statement, and migration statement agree with the exact inventory. Report a version that does not match the selected compatibility impact, a missing release marker, or a compatibility or migration statement that the inventory contradicts as a finding.

Apply `references/changelog-register.md` to every description item: verify user-visible behavior, a 2-6 word heading, per-artifact reachability, no contrast framing, and no separate item for a follow-up commit that belongs to its component MR. A failing item is a finding with the minimum fix.

## Work items and merge policy

Judge whether each included work item is covered by the release content and appears complete. Work items are evidence only: never propose a close, comment, or other work-item mutation, and require a human decision when delivery is uncertain. A failed work-item read is a local gap and does not block conclusions from fields that were collected.

Report the project's all-threads-resolved merge setting: when it is enabled, the unresolved announcement thread blocks merge until a human resolves it; when it is disabled, the thread stays visible without a hard block; when the setting is unavailable, report it as a gap and do not assume blocking.

## Report

Report in chat in this order with these stable fields:

1. Identity and range: the exact MR URL, project, IID, and base, start, and head SHA.
2. Inventory coverage: the release boundary, commits, component MRs, and directly associated work items, including any component the inventory could not resolve.
3. Formatting: title, description, labels, milestone, and announcement thread.
4. SemVer, type, and release: the declared version, change type, release marker, compatibility, and migration result against the inventory.
5. Content quality: the changelog-register result for each item.
6. Work items: coverage and apparent completion, with uncertainty left to a human.
7. Gaps: every uncollected required field, its reason, and the conclusions it affects, before the token.
8. Outcome token.

Keep `findings` and `data_complete` independent. Set `data_complete` only when every required field was collected; set `findings` from the confirmed findings. Derive exactly one token: `partial` when data is incomplete, otherwise `needs_changes` when at least one finding exists, otherwise `ready`. Findings never hide gaps and gaps never hide findings.

Report only confirmed findings, each with evidence, consequence, and the minimum fix. Do not publish comments, approval, labels, or status, and do not create a readiness or finalize artifact.

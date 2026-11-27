# Design

## Context

See `proposal.md` for motivation. The current `release-prepare` implementation still carries the original full-chain design: it prepares pre-merge commands, a merge command, a post-merge refresh, a GitLab Release command, and work-item close/comment commands. Its release content template also machine-prefills work-item decision rows, and the built-in fallback examples impose contributor and reviewer sections.

The runtime lives in the shared portable contract, which also serves `mr-prepare`. Removing release-only phases must not change MR preparation, task preparation, or reviewmatic behavior.

## Goals / Non-Goals

**Goals:**

- A formatting-only runbook with exact binding and manual commands.
- Label intent mapped to the existing project catalog, with unsupported intents as gaps.
- Conditional contributor and reviewer sections.
- A resolvable announcement discussion thread and a report of the project merge check.
- A bundled humanize fallback and per-field gap reporting.

**Non-Goals:**

- Merge, GitLab Release, post-merge refresh, work-item actions, or CI/pipeline reporting.
- Updating repository `CHANGELOG.md` from the skill.
- Splitting the shared portable contract.
- Changing `release-review` behavior in this change.

## Decisions

### Keep the scaffold / finalize / rebind lifecycle

Keep the content-addressed stable runbook, `finalize`, and the one-step `rebind`. The formatting runbook still binds to exact base, start, head, milestone, labels, and content, so those bindings can go stale while the MR moves. `rebind` remains the single recovery path.

Alternative: remove the lifecycle and treat the runbook as a one-shot document. Rejected because stale formatting commands are as dangerous as stale publication commands, and manual re-walking of prepare, inventory, content, and scaffold would reintroduce the drift the lifecycle prevents.

### Remove only the later phases

Keep the content-addressed stable runbook, but remove the `post_merge` stage, the merge command, the release command, and the work-item commands. The runbook ends after the announcement thread command.

Alternative: keep a second post-merge runbook. Rejected because the skill no longer owns merge or release, so a post-merge phase has no preparation target.

### Work items become evidence only

Remove `work_items` from the release content template and validation. Keep work-item candidates in the inventory for completeness and changelog evidence. Do not replace the decision rows with a different action field.

Alternative: keep decision rows but omit commands. Rejected because it preserves a misleading action contract and still asks the user to decide closures the skill no longer executes.

### Reuse the existing label policy

Keep the current label review and semantic intent mapping, but make the report surface an explicit `unsupported_intents` gap list. Never create labels and never substitute a near-match.

Alternative: propose the closest catalog label. Rejected because the shared label semantics forbid ambiguous or invented mappings.

### Conditional people sections

Detect contributor and reviewer sections in the current release description and in the applicable local template. Only then collect, prefill, and approve those lists. Remove them from the built-in fallback examples so the last-resort structure does not impose a convention.

Alternative: always include people sections. Rejected because the skill should preserve the project's structure rather than define one.

### Resolvable announcement thread

Change the announcement command to create a resolvable discussion thread and leave it unresolved. Report the project's all-threads-resolved merge setting so the user knows whether the thread hard-blocks merge.

Alternative: keep a non-resolvable note. Rejected because the owner uses the thread as an open review anchor and relies on the merge check to prevent forgetting it.

### Humanize fallback

Materialize `humanize-patterns.md` into the release-prepare archive, change the relation from `uses` to `recommends`, and apply the bundled patterns when the skill is absent.

Alternative: keep the hard dependency. Rejected because portable archives must remain self-contained and `mr-review` already uses the fallback pattern.

### Gaps do not suppress the runbook

Derive the report and runbook from per-field gaps. A missing people list or label catalog entry does not remove unrelated formatting commands.

Alternative: refuse the runbook when any field is missing. Rejected because the owner wants local failure reporting, not a global block.

## Risks / Trade-offs

- [Shared contract changes could affect `mr-prepare`] → keep release-only branches isolated and run MR preparation tests with the release tests.
- [Removing work-item fields breaks existing release content shapes] → update the content schema, template, validation, fixtures, and docs together; no compatibility mode is needed for private in-progress plans.
- [The announcement command may create a note instead of a resolvable thread] → assert the exact command and the `--resolvable=true` flag in the fake-GLab workflow test.
- [Project merge-check setting may be unavailable] → report it as a gap rather than assuming a hard block.
- [Label mapping can be ambiguous] → report unsupported intents and let the human choose; never guess.

## Migration Plan

1. Land `spec-release-evidence` first; it provides the shared inventory, gaps, label catalog, and merge setting.
2. Remove release-only post-merge, merge, release, work-item, and pipeline branches while keeping generic MR preparation behavior.
3. Update the content template, validation, workflow, entrypoint, examples, evals, docs, and tests together.
4. Regenerate the skill archives and verify the release integration checks.

## Open Questions

None. The exact `glab` thread syntax is verified during implementation and covered by the fake-GLab test.

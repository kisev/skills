# Design

## Context

See `proposal.md` for motivation. The current `release-review` command shares the portable evidence collector but uses it only for the release MR snapshot. It has no tag-to-head inventory and no linked work-item evidence, so it cannot independently confirm the release range or content coverage. The runtime also writes `release_readiness` and `finalize_report` artifacts, and validates a `ci` gate that is outside the formatting scope. The skill text never names the helper chain that creates those artifacts.

The review command parser also exposes `scaffold` and `scaffold-batch` even though the skill is read-only.

## Goals / Non-Goals

**Goals:**

- A chat-only review with exact identity and a formal inventory.
- Formatting, SemVer/type/release, content, work-item, and announcement-thread checks.
- Per-field gaps and stable `ready` / `needs_changes` / `partial` tokens.
- No CI, pipeline, or readiness artifact.

**Non-Goals:**

- Preparing the runbook or commands; that is `release-prepare`.
- Changing the generic `finalize_report` used by other profiles.
- Code review, diff review, or pipeline review.
- Legacy spec migration.

## Decisions

### Shared inventory and local checkout

Use the shared release evidence engine to build the same tag-to-head inventory as `release-prepare`. Require a local checkout that resolves the head exactly. When no usable checkout is provided, report inventory-dependent coverage as gaps and keep MR-local formatting checks; the gap model already expresses that degraded state, so no separate degraded mode is introduced.

Alternative: infer included changes from the MR description only. Rejected because the review cannot then verify that every included component was considered. Alternative: a separate API-only mode. Rejected because per-field gaps already model missing inventory without a second behavior branch.

### Remove the readiness artifact and finalize path

Delete the `release_readiness` kind, schema, validation, and `record-artifact` command. Remove the release-review `finalize --report` branch. Keep the generic `finalize_report` for other profiles, without the release-readiness digest fields.

Alternative: keep a private readiness artifact for audit. Rejected because the owner wants chat-only output and the artifact has no consumer; the exact identity and findings in chat are the review record.

### Stable tokens from two independent flags

Model `findings` and `data_complete` independently. Derive the reported token as `partial` when data is incomplete, otherwise `needs_changes` when findings exist, otherwise `ready`.

Alternative: a single mutually exclusive verdict chosen by the agent. Rejected because findings and gaps can coexist; a single choice hides one of them.

### Chat report contract

Report identity and range, coverage, formatting, SemVer/type/release, content quality, work items, gaps, and the derived token. Keep the field list stable and allow flexible prose inside each field.

Alternative: a strict JSON report. Rejected because the owner wants a human-readable chat response; the stable field list gives structure without pretending the agent is deterministic.

### Remove CI and unused surfaces

Do not request or report pipelines. Remove the `ci` gate and remove `scaffold` and `scaffold-batch` from the release-review parser and tests.

Alternative: keep CI as informational. Rejected because the skill owns formatting review, not pipeline review.

### Announcement thread and merge policy

Check for the announcement discussion thread and report whether the project's all-threads-resolved merge check makes an unresolved thread block merge.

Alternative: assume the thread blocks merge. Rejected because the merge check is project configuration; the review must report the actual state or a gap.

## Risks / Trade-offs

- [Removing the readiness schema breaks existing tests and artifacts] → update schema mapping, workflow tests, integration checks, and evals together; private old artifacts are disposable.
- [Chat-only output loses a durable record] → include exact identity, bindings, and per-field evidence references in the chat response; keep the private evidence cache for the run.
- [Formal inventory increases review cost] → reuse the shared engine and per-field gaps; no second inventory implementation.
- [Project merge-check field may be unavailable] → report it as a gap rather than guessing.
- [The announcement thread may be a note] → assert the resolvable-thread command in the fake-GLab test.

## Migration Plan

1. Land `spec-release-evidence` and `spec-release-prepare` first.
2. Remove the readiness artifact, finalize path, CI gate, and unused scaffold surfaces.
3. Switch the review to the shared inventory and per-field gap report.
4. Update workflow, entrypoint, evals, integration checks, and docs together.
5. Regenerate skill archives and verify the review integration checks.

## Open Questions

None. The exact project setting field and `glab` thread syntax are implementation details covered by tests and gaps.

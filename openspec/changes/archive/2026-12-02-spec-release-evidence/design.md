# Design

## Context

See `proposal.md` for motivation. The current release inventory lives in `skills/release-prepare/scripts/release_inventory.py` and is imported dynamically by the shared portable contract. `release-review` has no inventory at all, so it cannot independently verify the release boundary. Both skills materialize the same monolithic `portable_gitlab/contract.py`, which imports the inventory only for the `release-prepare` profile.

The release archives also carry `review_semver.py` from the old code-review workflow; no release script imports it. `shared/runtime-requirements.json` lists only `glab` for both release skills, while the inventory engine calls `git` directly through `portable.git_read`.

## Goals / Non-Goals

**Goals:**

- One authored inventory engine shared by both release skills.
- A per-field gap contract that lets a consumer report partial evidence without a global block.
- Label catalog and merge-thread policy available to both skills.
- No pipeline collection for release profiles.
- Remove the dead `review_semver.py` payload and declare `git`.

**Non-Goals:**

- Splitting the 184 KB portable contract; that belongs to `renegotiate-foundation`.
- Changing `mr-prepare`, `task-*`, or reviewmatic behavior.
- Migrating the legacy `specs/capabilities/skills/release-*.md` tree.

## Decisions

### Shared canonical module, not cross-skill imports

Move the engine to `shared/references/portable_gitlab/release_inventory.py` and add manifest destinations for both release skills. Cross-skill imports are forbidden, and duplicating a 47 KB engine would drift.

Alternative: keep the engine in `release-prepare` and copy it into `release-review` at build time. Rejected because the manifest already supports shared destinations and duplication would double the maintenance surface.

### Gaps as data, not as a global partial flag

Extend the inventory/evidence payload with a `gaps` list. Each entry names a field, a reason, and the conclusions it affects. Keep the existing aggregate `complete` flag for compatibility, but consumers must derive their report from `gaps` and per-component completeness, not from a single global flag.

Alternative: keep `complete` as the only signal and fail the whole collection. Rejected because a missing work-item read should not erase complete commit and MR evidence.

### Label catalog and merge policy on project evidence

Add the paginated project label catalog and the project merge-thread setting to the release evidence collection. The catalog already exists in the evidence snapshot as `labels`; expose it as a typed intent mapping input. The merge setting requires a project read; name the exact API field during implementation and treat an unavailable setting as a gap.

Alternative: hardcode label roles or assume thread blocking. Rejected by the project's label policy and by GitLab project settings being optional.

### Release profiles skip pipelines with an explicit not-applicable component

Add an optional `applicable` flag to the evidence component shape. Release profiles set `pipelines.applicable = false`, empty items, and `complete = true` without calling the pipeline endpoint. Other profiles keep `applicable = true` and their current collection.

Alternative: make `pipelines` optional only for release profiles. Rejected because it creates profile-conditional schema validation for no additional benefit.

### Remove `review_semver.py`; initialize git requirements

Delete the canon file, its four manifest destinations, the generated copies, and `tests/test_review_semver.py`. Add `git` to both release skills in `shared/runtime-requirements.json`.

Alternative: keep the module in case a future review path needs it. Rejected because dead code has a measurable archive cost and no consumer; a future path can reintroduce it with a real caller.

## Risks / Trade-offs

- [Shared module couples the two release skills] → contract tests assert both archives carry the same module and both entrypoints produce the same inventory binding.
- [The `applicable` field changes the evidence schema] → make it optional and default to applicable so existing artifacts and non-release profiles remain valid.
- [Project merge-setting field name is unverified] → verify against the target GitLab API during implementation and record a gap if the field is unavailable.
- [Removing pipelines from release evidence could hide a needed signal] → release skills do not consume pipeline data by design; other profiles retain it.

## Migration Plan

1. Move the authored engine and update the dynamic import to the materialized module path.
2. Add manifest destinations for both release skills and regenerate.
3. Add gap, label, merge-policy, and not-applicable pipeline fields with tests.
4. Remove the dead module and its test, then regenerate.
5. Add `git` requirements and verify both environment contracts.
6. Roll back by reverting the manifest and module move; no published contract depends on the new fields.

## Open Questions

None. The exact GitLab project setting field is an implementation detail with a defined fallback (report a gap).

# Proposal

## Why

`release-prepare` owns a 47 KB inventory engine that `release-review` cannot reuse, while both skills need the same exact tag-to-head boundary, component MR conversations, work items, project label catalog, and merge-thread setting. Cross-skill runtime imports are forbidden, so the only legal reuse path is a shared canon materialized through `shared/manifest.json`. The release archives also ship an unused `review_semver.py`, and both skills declare only `glab` although the inventory engine requires `git`.

## What Changes

- Move the release inventory engine from `skills/release-prepare/scripts/release_inventory.py` into `shared/references/portable_gitlab/` and materialize it into both release skills.
- Add per-field evidence gaps: every uncollected field carries a reason and the conclusions it affects, and a gap never suppresses unrelated results.
- Add the complete project label catalog and the project merge-thread setting to release evidence, so both skills can map semantic intent to existing labels and report whether an unresolved announcement thread actually blocks merge.
- **BREAKING** (internal artifact contract): release profiles stop collecting and reporting pipelines; other profiles keep their existing pipeline collection.
- Remove the unused `review_semver.py` canon, its four materialized destinations, and its test.
- Declare `git` and `glab` for both release skills.

## Capabilities

### New Capabilities

- `release-evidence`: the shared read-only collection contract for release MRs, exact tag-to-head inventory, per-field gaps, project label catalog, and merge-thread setting.

### Modified Capabilities

None.

## Impact

`shared/references/portable_gitlab/`, `shared/manifest.json`, `shared/runtime-requirements.json`, `apps/reviewmatic/src/reviewmatic/portable/`, both release skill archives, `tests/test_release_inventory.py`, `tests/test_json_schemas.py`, `tests/test_application_workflows.py`, and the GitLab integration stand.

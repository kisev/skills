# Release merge request

- URL: <https://gitlab.example/group/project/-/merge_requests/7>
- Project: `group/project`, IID `7`
- Base SHA: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Start SHA: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Head SHA: `cccccccccccccccccccccccccccccccccccccccc`
- Local checkout: available and resolves the head exactly
- Title: `Release 1.1.0`
- Labels: `semver::minor`
- Milestone: `v1.1.0`
- Discussions: two resolved review threads, no announcement thread

## Description

```markdown
## Release 1.1.0

This release improves the cache invalidation path.

### Changes

- Refactor the internal cache helper without a user-visible change.

### Compatibility

No breaking changes.
```

## Project label catalog

- `semver::minor` — semantic-role: compatibility; semantic-value: minor
- `team-owned` — no semantic marker

There is no label whose semantic role is `change_type` or whose value is `release`.

## Project merge check

All discussions must be resolved before merge (enabled).

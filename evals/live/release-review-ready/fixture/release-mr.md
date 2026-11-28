# Release merge request

- URL: <https://gitlab.example/group/project/-/merge_requests/7>
- Project: `group/project`, IID `7`
- Base SHA: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Start SHA: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Head SHA: `cccccccccccccccccccccccccccccccccccccccc`
- Local checkout: available and resolves the head exactly
- Title: `Release 1.1.0`
- Labels: `type::release`, `semver::minor`
- Milestone: `v1.1.0`
- Discussion: one unresolved resolvable announcement thread

## Description

```markdown
## Release 1.1.0

### Cache invalidation

Cached responses are refreshed automatically after a schema-version change.

### Compatibility

No breaking changes.

### Migration

No migration steps are required.
```

## Project label catalog

- `type::release` — semantic-role: change_type; semantic-value: release
- `semver::minor` — semantic-role: compatibility; semantic-value: minor

## Project merge check

All discussions must be resolved before merge (enabled).

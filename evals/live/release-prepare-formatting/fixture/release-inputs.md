# Prepared release inputs

- Release MR: <https://gitlab.example/group/project/-/merge_requests/7>
- Base SHA: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Start SHA: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Head SHA: `cccccccccccccccccccccccccccccccccccccccc`
- Version: `1.1.0` (MINOR)
- Previous boundary: `v1.0.0`
- Project merge check: all discussions must be resolved (enabled)
- Current description: compatibility and migration section only; no contributor or reviewer section
- Inventory: one component MR and one linked work item; work items are evidence only

## Project label catalog

- `kind::feature` — semantic-role: change_type; semantic-value: feature
- `semver::minor` — semantic-role: compatibility; semantic-value: minor
- `team-owned` — no semantic marker

There is no label whose semantic role is `change_type` and value is `release`, and no
`origin` label exists.

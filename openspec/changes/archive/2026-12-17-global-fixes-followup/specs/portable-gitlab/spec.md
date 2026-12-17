# Spec Delta

## ADDED Requirements

### Requirement: Shared MR publication document omits the history footer

The shared MR publication runtime SHALL write the displayed stable
`mr-publication.md` without the machine history footer while retaining
content-addressed snapshots of earlier bodies.

#### Scenario: Regenerated MR publication

- **WHEN** the stable `mr-publication.md` is replaced by a changed body
- **THEN** the displayed document carries no history footer or paths to earlier versions and the previous body remains under the state history directory

### Requirement: Release inventory endpoint allowlist includes tracker-key search

The shared GitLab collection allowlist SHALL accept the generated instance issue search endpoint `search?scope=issues&search=<key>` used by the release inventory tracker-key lookup and SHALL continue to reject unrelated search scopes.

#### Scenario: Tracker-key search endpoint

- **WHEN** the release inventory searches issues for a bracketed tracker key
- **THEN** the endpoint is allowed; a search with another scope is rejected

# Spec Delta

## REMOVED Requirements

### Requirement: Compact default task format

**Reason**: The team's task template changed: the word-limited `Problem and why` / `Do` / `Done when` compact shape is replaced by the Context / What to do / Done criteria / Scope and constraints / Links structure with separate umbrella-epic headings.

**Migration**: No data migration. Existing drafts and runbooks keep working; newly prepared task descriptions and docs follow the new default format, and the saved `task-publication.json` regeneration path is unchanged.

## ADDED Requirements

### Requirement: Default task format

`task-prepare` SHALL carry `references/task-format.md` and write every task and
issue description in it by default: a 40-80 character action-with-result title,
`Context`, `What to do`, optional `Done criteria` and `Scope and constraints`,
and `Links`. Section names follow the request language, and the description
states the work rather than status or history.

#### Scenario: Default description

- **WHEN** a task is prepared without a length request
- **THEN** its description has the default sections, no word-limit compaction, no status/history sections, and no internal risk, assumption, or review notes

#### Scenario: Expansion on request

- **WHEN** the user asks after reviewing the runbook to expand one task
- **THEN** only that task gains the requested detail and the runbook is regenerated from the saved `task-publication.json` in the same slot

### Requirement: Umbrella epic format

Umbrella epics SHALL use `Context and problem`, `Why this and what changes`,
`Included`, `Out of scope and constraints`, and `Links` headings in the request
language, with full project paths in links.

#### Scenario: Umbrella epic

- **WHEN** the prepared item is an umbrella epic
- **THEN** its description uses the epic section set with full project paths in links

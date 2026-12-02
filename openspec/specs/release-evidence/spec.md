# release-evidence Specification

## Purpose

Provide the shared read-only evidence layer that both release skills use to inspect one release MR, its exact tag-to-head inventory, component MR conversations, work items, project labels, and merge-thread policy.

## Requirements

### Requirement: Shared release inventory engine

The system SHALL provide one read-only release inventory engine, materialized into both release skills from the shared canon, that resolves the exact tag-to-head boundary, release commits, component MRs, approvals, discussions, notes, and bounded work-item candidates with complete pagination.

#### Scenario: Both skills bind the same inventory

- **WHEN** `release-prepare` and `release-review` collect inventory for the same release MR and local checkout
- **THEN** both inventories report the same previous boundary, release head, commit range, component MRs, and work-item candidates

#### Scenario: Incomplete pagination is visible

- **WHEN** any component page, discussion, approval, note, or work-item read is truncated or fails
- **THEN** the inventory records that field as a gap instead of silently treating the collection as complete

### Requirement: Per-field evidence gaps

The evidence layer SHALL report each uncollected field as a gap with its reason and affected conclusions, and a gap SHALL NOT suppress conclusions that do not depend on that field.

#### Scenario: Local failure does not block unrelated conclusions

- **WHEN** the work-item read fails but commits and component MRs are complete
- **THEN** the consumer can still state commit and MR conclusions and reports only work-item conclusions as unverified

#### Scenario: Gap names affected output

- **WHEN** a label catalog page is unavailable
- **THEN** the gap names the label intent that cannot be resolved and does not claim a label delta

### Requirement: Project label catalog

Release evidence SHALL include the complete paginated project label catalog and SHALL preserve the semantic intent that must be mapped to existing labels without creating new labels.

#### Scenario: Unsupported label intent

- **WHEN** no catalog label maps to a requested semantic role and value
- **THEN** the evidence reports the intent as unsupported and produces no label delta

#### Scenario: Existing labels are mapped

- **WHEN** the catalog contains a label that matches the semantic intent
- **THEN** the evidence exposes that exact project label for the consumer to use

### Requirement: Merge-thread policy

Release evidence SHALL report whether the target project requires all discussion threads to be resolved before merge, and consumers SHALL state whether an unresolved announcement thread hard-blocks merge.

#### Scenario: Thread resolution is enforced

- **WHEN** the project enables the all-threads-resolved merge check
- **THEN** the evidence reports that an unresolved announcement thread blocks merge

#### Scenario: Thread resolution is not enforced

- **WHEN** the project does not enable the all-threads-resolved merge check
- **THEN** the evidence reports that the thread remains a visible review anchor without hard merge blocking

### Requirement: No pipeline collection for release profiles

Release evidence SHALL NOT request or report pipeline data; evidence for other GitLab profiles SHALL keep its existing pipeline collection.

#### Scenario: Release evidence omits pipelines

- **WHEN** `release-prepare` or `release-review` collects evidence
- **THEN** no pipeline endpoint is requested and the release evidence marks that component not applicable

#### Scenario: Other profiles keep pipelines

- **WHEN** an MR preparation or review profile outside the release pair collects evidence
- **THEN** pipeline collection and reporting remain unchanged

### Requirement: Read-only shared materialization

The release evidence engine SHALL be standard-library only, SHALL perform GET-only GitLab reads and local Git reads, and SHALL be materialized from the shared canon without importing another skill archive.

#### Scenario: Generated archives are self-contained

- **WHEN** the release skills are generated
- **THEN** each archive carries the same evidence module and imports no file from another skill archive

#### Scenario: No external mutation

- **WHEN** the evidence engine runs
- **THEN** it performs no GitLab mutation and reports `external_mutations` as false

### Requirement: Declared release dependencies

Both release skills SHALL declare `git` and `glab` as external requirements.

#### Scenario: Missing git is reported

- **WHEN** `git` is unavailable in the environment
- **THEN** the environment check reports the missing tool and its install command for both release skills

# Spec Delta

## Purpose

Prepare one formatting-only runbook for a release merge request: exact release identity, reviewed inventory, title, description, existing labels, milestone, and an announcement discussion thread, with manual commands only.

## ADDED Requirements

### Requirement: Formatting-only release runbook

`release-prepare` SHALL prepare only release MR formatting and SHALL NOT include merge, GitLab Release, post-merge refresh, work-item close or comment, or pipeline commands.

#### Scenario: Runbook stops before merge

- **WHEN** the user requests release preparation for one release MR
- **THEN** the runbook contains title, description, label, milestone, and announcement commands and no merge or release command

#### Scenario: Work items remain evidence

- **WHEN** the release inventory contains work-item candidates
- **THEN** the runbook uses them as evidence for completeness and changelog content and contains no work-item mutation command

### Requirement: Exact release identity and inventory

`release-prepare` SHALL accept one exact release MR URL and one local checkout, SHALL bind the runbook to the exact base, start, and head SHA, and SHALL use the shared release inventory for the tag-to-head boundary, component MRs, discussions, and work items.

#### Scenario: Checkout does not resolve the head

- **WHEN** the local checkout does not resolve the release MR head SHA
- **THEN** the skill refuses to prepare the runbook and reports the unmatched identity

#### Scenario: Inventory gap is local

- **WHEN** one inventory component is uncollected
- **THEN** the runbook still reports conclusions from the remaining components and names the affected field as a gap

### Requirement: Label intent mapping

The skill SHALL map the release marker, SemVer impact, and change type to existing project labels from the collected catalog and SHALL never create a label.

#### Scenario: No matching label

- **WHEN** no catalog label maps to a requested intent
- **THEN** the skill reports the intent as unsupported and emits no label delta for it

#### Scenario: Matching label exists

- **WHEN** the project catalog contains a label for the requested intent
- **THEN** the runbook uses that exact label in the update command

### Requirement: Milestone and description content

The skill SHALL select an existing milestone or a new milestone definition confirmed by the user, SHALL prepare the release description from the verified inventory, and SHALL keep compatibility and migration visible even when no action is required.

#### Scenario: Missing milestone

- **WHEN** the recommended milestone is absent from the project catalog
- **THEN** the runbook offers the confirmed new milestone definition or another existing milestone

#### Scenario: No migration action

- **WHEN** the release has no migration action
- **THEN** the description still states compatibility and no migration action

### Requirement: Conditional people sections

The skill SHALL include contributor and reviewer sections only when the current MR description or the applicable local template already contains them.

#### Scenario: Existing people sections

- **WHEN** the current release description contains contributor and reviewer sections
- **THEN** the skill fills and reviews those sections

#### Scenario: No people sections

- **WHEN** neither the current description nor the local template contains contributor or reviewer sections
- **THEN** the built-in fallback structure omits them

### Requirement: Announcement discussion thread

The skill SHALL prepare one announcement command that creates an unresolved discussion thread on the release MR, with an optional illustration attachment, and SHALL report whether the project's all-threads-resolved merge check is enabled.

#### Scenario: Thread blocks merge

- **WHEN** the project requires all threads to be resolved
- **THEN** the runbook states that the announcement thread blocks merge until a human resolves it

#### Scenario: Illustration declined

- **WHEN** the user declines the illustration
- **THEN** the announcement command contains no attachment and states that the illustration was declined

### Requirement: Per-field reporting

The skill SHALL report each uncollected field locally with its reason and affected conclusions and SHALL NOT withhold unrelated runbook sections.

#### Scenario: People list unverified

- **WHEN** contributor identity verification fails
- **THEN** the report names the unverified people conclusion while the formatting runbook remains usable

### Requirement: Prepare report fields

`release-prepare` SHALL report in chat the absolute runbook path, selected version, exact base, start, and head SHA, unsupported intents and gaps, and a statement that no command was executed.

#### Scenario: Minimal report names the runbook

- **WHEN** the runbook is finalized
- **THEN** the chat report contains the absolute runbook path, version, exact identity, gaps, and the no-execution statement

#### Scenario: Unsupported intent is visible

- **WHEN** the label catalog cannot satisfy a requested intent
- **THEN** the chat report names the unsupported intent and its consequence

### Requirement: Manual publication boundary

The skill SHALL emit manual commands only and SHALL NOT execute GitLab mutations, merge the release MR, create a release, or publish an announcement.

#### Scenario: Prepared commands are not executed

- **WHEN** the runbook is finalized
- **THEN** the report states that no command was executed

### Requirement: Prose fallback

When the `humanize` skill is unavailable, `release-prepare` SHALL apply the bundled humanize patterns to the title, description, and announcement and SHALL still complete the final AI-tell check.

#### Scenario: Humanize skill absent

- **WHEN** `humanize` is not installed
- **THEN** the skill applies the bundled patterns and reports that the final prose check used the fallback

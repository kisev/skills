# Spec Delta

## Purpose

Bring `release-prepare` in line with the journal: a runbook written for the
person who runs its commands, a version floor derived from the release
material, an announcement that is never posted twice, a declined illustration
that validates, and a freshness check that binds only runbook inputs.

## MODIFIED Requirements

### Requirement: Version decision

`release-prepare` SHALL select MAJOR, MINOR, or PATCH from observable compatibility, configuration, schema, API, default, migration, and deprecation changes, SHALL require the exact next stable SemVer bump for a stable `v*` boundary or an independently confirmed version for a full-SHA boundary, and SHALL reject a selected bump below the minimum that the release evidence requires.

#### Scenario: Stable tag boundary

- **WHEN** the previous boundary is a stable `v*` tag
- **THEN** the selected version is the exact next stable SemVer bump that matches the compatibility impact

#### Scenario: Pre-1.0 line

- **WHEN** the previous boundary is the stable tag `v0.5.3`
- **THEN** the valid versions are `0.5.4`, `0.6.0`, and `1.0.0` and `scaffold` accepts each with its matching compatibility impact

#### Scenario: Full-SHA boundary

- **WHEN** the previous boundary is a full commit SHA
- **THEN** the user supplies an independently confirmed stable version and compatibility impact

#### Scenario: Declared bump below the evidence

- **WHEN** the content declares PATCH and the release range contains a breaking marker in a merge request title or a `BREAKING CHANGE:` commit
- **THEN** `scaffold` refuses with the required bump and the list of evidence sources

#### Scenario: Invalid version boundary

- **WHEN** the boundary or version is prerelease or build metadata, or no boundary exists without a `1.0.0` major release
- **THEN** the skill refuses the version decision and reports the fail-closed reason

### Requirement: Stable runbook lifecycle

`release-prepare` SHALL publish one content-addressed stable runbook, SHALL validate its exact binding before reporting it ready, SHALL offer one `rebind` command when the binding changes, and SHALL bind freshness only to the inputs the runbook consumes, never to discussions, changed files, commits, or pipelines.

#### Scenario: Changed binding

- **WHEN** the base, start, or head SHA, the release MR title, description, draft state, labels, milestone, or state, the label catalog, the merge policy, the inventory boundary or component MR set, or the content changes after scaffold
- **THEN** finalize reports the runbook as stale and prints the one-step rebind command

#### Scenario: People section present

- **WHEN** the description has a reviewer section and a new note on a component MR changes the reviewer list
- **THEN** finalize reports the runbook as stale

#### Scenario: New comment on a component MR

- **WHEN** a discussion note, approval, commit list, changed-file list, or pipeline changes without changing any runbook input
- **THEN** finalize still reports `ok` and does not re-read discussions, changed files, commits, or pipelines of the release MR

#### Scenario: Rebind refreshes the same runbook

- **WHEN** the user runs the printed rebind command
- **THEN** fresh evidence and inventory rebuild the same stable runbook and finalize it again

### Requirement: Announcement discussion thread

The skill SHALL prepare one announcement command that creates an unresolved discussion thread on the release MR, with an optional illustration attachment, SHALL report whether the project's all-threads-resolved merge check is enabled, and SHALL NOT prepare a second thread when the collected discussions already carry this version's announcement.

#### Scenario: Thread blocks merge

- **WHEN** the project requires all threads to be resolved
- **THEN** the runbook states that the announcement thread blocks merge until a human resolves it

#### Scenario: Illustration declined

- **WHEN** the user declines the illustration
- **THEN** the announcement command contains no attachment and states that the illustration was declined

#### Scenario: Announcement already posted unchanged

- **WHEN** a non-system discussion note contains the release version and the release marker and its text equals the announcement
- **THEN** the runbook contains no announcement command and states that the announcement is already published

#### Scenario: Announcement text changed after publication

- **WHEN** the existing announcement note differs from the prepared announcement
- **THEN** the runbook names that note's ID and carries exactly one command that updates it, and no create command

## ADDED Requirements

### Requirement: Human runbook file and commands

The stable runbook SHALL be named `runbook-<project>-v<version>.md`, its path SHALL be recorded as `markdown_path` in `release-publication.json`, its headings SHALL follow the language of the release prose, every command SHALL be a plain copy-ready `glab` command without a runtime wrapper or execution-status annotation, and the file SHALL carry no history footer while snapshots stay retained.

#### Scenario: Two releases of two projects

- **WHEN** runbooks for `common-cronjob` `v3.1.0` and `common-statefulset` `v5.1.0` are finalized
- **THEN** the files are `runbook-common-cronjob-v3.1.0.md` and `runbook-common-statefulset-v5.1.0.md` and each pointer names its file

#### Scenario: Command block

- **WHEN** the runbook is rendered
- **THEN** no command contains `state_artifacts.py`, `marker-run`, or `execution-status`, and a later re-render keeps the earlier snapshot under history

#### Scenario: Russian prose

- **WHEN** the description and announcement are written in Russian
- **THEN** the runbook headings are Russian; English prose keeps English headings

### Requirement: Declined illustration validates

A content built from the emitted template with an empty `illustration_prompt` and the template's default `illustration_style` SHALL pass `scaffold`, and the stored schema SHALL accept the same value.

#### Scenario: Template default with declined illustration

- **WHEN** the author fills only the required fields of `release-content.template.json` and leaves `illustration_prompt` empty
- **THEN** `scaffold` builds the plan, the announcement command carries no attachment, and the plan validates against the canonical schema

#### Scenario: Accepted illustration still requires a preset

- **WHEN** `illustration_prompt` is non-empty and `illustration_style.preset` is empty
- **THEN** `scaffold` refuses the content

### Requirement: Version rationale is recorded

The release content SHALL carry a non-empty `semver_rationale`, and `content-template` SHALL print the minimum bump and the evidence signals it found so the version is chosen before the prose is written.

#### Scenario: Template answer

- **WHEN** `content-template` runs on an inventory whose range holds a `feat:` commit
- **THEN** the answer names `minor` as the minimum and the commit as the signal

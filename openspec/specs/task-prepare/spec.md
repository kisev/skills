# task-prepare Specification

## Purpose

Give `task-prepare` a runbook a person can review and run, and a compact
default shape for the tasks it prepares.

## Requirements

### Requirement: Human runbook with plain glab commands

`task-prepare` SHALL write one stable runbook named `runbook-<project>-<task>.md` into its workspace-scoped slot, store the exact publication input as `task-publication.json` next to it so the same or a later session can regenerate the runbook in place, print per task only the compact metadata, the task text, blockers, and commands, and emit commands only as plain `glab` commands without a runtime wrapper or execution-status annotation.

#### Scenario: Ready version 2 issue

- **WHEN** the input carries a version 2 issue with observed `milestone_title` and `assignee_usernames`
- **THEN** the runbook contains one `glab issue create` command with `--repo`, `--title`, `--description-file`, the labels, the milestone, the assignees, and `--yes`

#### Scenario: Item without a glab subcommand

- **WHEN** an item is a task, an epic, has a parent, or lacks the title or usernames
- **THEN** the runbook contains a plain `glab api --hostname <host> --method POST graphql --input <payload>` command and one note about the `errors` field

#### Scenario: Blocked task

- **WHEN** one task is blocked
- **THEN** the runbook shows only the blocking check for it and the result status is `partial`

#### Scenario: Machine parts stay out

- **WHEN** the runbook is rendered
- **THEN** it contains no JSON metadata block, no full check list, no history footer, and no `marker-run` or `execution-status` text

#### Scenario: Regeneration

- **WHEN** the saved input is edited and the generator runs again in the same slot
- **THEN** the same runbook file is replaced atomically and the previous body is kept under history

### Requirement: Compact default task format

`task-prepare` SHALL carry `references/task-format.md` and SHALL write every task and issue description in it by default: an action-with-result title of about 60–80 characters, a body of about 80–160 words with the problem and why, two to five concrete actions, and two to four independent observable done criteria; optional scope, dependency, and blocker lines; no separate verification section when the criteria already carry the evidence.

#### Scenario: Default description

- **WHEN** a task is prepared without a length request
- **THEN** its description has the default sections and no internal risk, assumption, or review notes

#### Scenario: Expansion on request

- **WHEN** the user asks after reviewing the runbook to expand one task
- **THEN** only that task gains the requested detail and the runbook is regenerated in the same slot

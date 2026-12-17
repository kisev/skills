# Spec Delta

## MODIFIED Requirements

### Requirement: Human runbook file and commands

The stable runbook SHALL be named `runbook-<project>-v<version>.md`, its path
SHALL be recorded as `markdown_path` in `release-publication.json`, its headings
SHALL follow the language of the release prose, every command SHALL be a plain
copy-ready `glab` command without a runtime wrapper or execution-status
annotation, every generated command SHALL name the GitLab host explicitly so it
runs outside the repository, and the file SHALL carry no history footer while
snapshots stay retained.

#### Scenario: Two releases of two projects

- **WHEN** runbooks for `common-cronjob` `v3.1.0` and `common-statefulset` `v5.1.0` are finalized
- **THEN** the files are `runbook-common-cronjob-v3.1.0.md` and `runbook-common-statefulset-v5.1.0.md` and each pointer names its file

#### Scenario: Command block

- **WHEN** the runbook is rendered
- **THEN** no command contains `state_artifacts.py`, `marker-run`, or `execution-status`, every `-R` value is `https://<host>/<project>`, every `glab api` call carries `--hostname`, and a later re-render keeps the earlier snapshot under history

#### Scenario: Russian prose

- **WHEN** the description and announcement are written in Russian
- **THEN** the runbook headings are Russian; English prose keeps English headings

### Requirement: Changelog register

`release-prepare` SHALL bound every description item to user-visible behavior
with the shared changelog register, including a 2–6 word heading, per-artifact
reachability, no contrast framing, and the register's done-when check before
finalizing; each item SHALL state only consumer actions, not internal
follow-ups of the releasing team.

#### Scenario: Follow-up commit folded

- **WHEN** a follow-up commit belongs to a component MR already in the release
- **THEN** its item is folded into that component MR item rather than listed separately

#### Scenario: Contrast framing rejected

- **WHEN** a drafted item uses an "X, not Y" contrast frame
- **THEN** the register check rejects it and requires a plain user-visible statement

#### Scenario: Internal follow-up is not a consumer action

- **WHEN** a release change requires bumping a default image variable or pin in the templates repository or removing a temporary workaround
- **THEN** the release note and announcement do not list it as an action for consumers and instead keep it in the runbook or a follow-up task; when no consumer action exists the action section holds only the no-action line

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

#### Scenario: Consumer-only action section

- **WHEN** the release has no action a consumer can perform in its own project
- **THEN** the announcement action section contains only the no-action line and internal team follow-ups stay out

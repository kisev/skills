# release-review Specification

## Purpose

Review one release merge request independently and report in chat whether its formatting is ready: exact release identity, included changes, title, description, labels, milestone, announcement thread, content coverage, and local evidence gaps.

## Requirements

### Requirement: Chat-only independent review

`release-review` SHALL produce its findings and outcome only in the chat response and SHALL NOT create a readiness artifact, finalize report, comment, approval, label, or status.

#### Scenario: Review completes in chat

- **WHEN** the user asks for a release MR review
- **THEN** the result appears in the chat response and no user-facing artifact is written

#### Scenario: No external mutation

- **WHEN** the review runs
- **THEN** it performs no GitLab mutation and reports `external_mutations` as false

### Requirement: Exact input and shared inventory

`release-review` SHALL accept one exact release MR URL and, for inventory, one local checkout that resolves the exact base, start, and head SHA. Without a usable checkout it SHALL report inventory-dependent fields as gaps and SHALL NOT claim a reviewed range.

#### Scenario: Checkout does not resolve the head

- **WHEN** the local checkout cannot resolve the release head SHA
- **THEN** the review reports that field as unverified instead of claiming a reviewed range

#### Scenario: No checkout provided

- **WHEN** the user provides no local checkout
- **THEN** inventory-dependent coverage is reported as gaps and the outcome token is `partial`

#### Scenario: Component coverage

- **WHEN** the inventory resolves component MRs, commits, and work items
- **THEN** the review accounts for every included component in its coverage result

### Requirement: Formatting coverage

The review SHALL verify the release MR title, description, existing labels, milestone, and announcement discussion thread.

#### Scenario: Missing announcement thread

- **WHEN** the release MR has no announcement discussion thread
- **THEN** the review reports it as a finding with the minimum fix

#### Scenario: Existing labels

- **WHEN** the project catalog contains a label for the release intent
- **THEN** the review checks that the MR uses that exact label

### Requirement: SemVer, type, and release identity

The review SHALL check that the declared version, change type, release marker, compatibility, and migration statements agree with the included inventory.

#### Scenario: Version disagrees with the inventory

- **WHEN** the declared version does not match the selected compatibility impact from the inventory
- **THEN** the review reports the mismatch as a finding

#### Scenario: Release marker missing

- **WHEN** the MR does not identify itself as a release through the project's release label or equivalent
- **THEN** the review reports the unsupported release intent

### Requirement: Work-item coverage without actions

The review SHALL judge whether included work items are covered and appear complete, and SHALL NOT propose a close, comment, or other work-item mutation.

#### Scenario: Work item appears incomplete

- **WHEN** an included work item does not appear delivered by the release content
- **THEN** the review reports the uncertainty and requires a human decision

#### Scenario: Work-item read fails

- **WHEN** work-item evidence cannot be collected
- **THEN** the review reports that field as a gap without blocking unrelated conclusions

### Requirement: Review report fields

`release-review` SHALL report in chat the exact identity and range, inventory coverage, formatting result, SemVer and type consistency, content coverage, work-item coverage, per-field gaps, and the derived outcome token.

#### Scenario: Report carries the stable fields

- **WHEN** the review completes
- **THEN** the chat response contains every stable field and the derived token

#### Scenario: Missing evidence is visible

- **WHEN** a required field cannot be collected
- **THEN** the report names that field and its affected conclusions before the token

### Requirement: Changelog content check

The review SHALL verify every description item against the shared changelog register, including user-visible behavior, a 2–6 word heading, per-artifact reachability, and no contrast framing, and SHALL report a failing item as a finding.

#### Scenario: Item is not user-visible

- **WHEN** a description item describes internal refactoring without user-visible behavior
- **THEN** the review reports a finding with the minimum fix

#### Scenario: Follow-up commit is separate

- **WHEN** a follow-up commit for an included component MR appears as its own item
- **THEN** the review reports that it must fold into the component MR item

### Requirement: Per-field gaps and stable tokens

The review SHALL report every uncollected field locally and SHALL derive one stable token: `partial` when required data is missing, otherwise `needs_changes` when findings exist, otherwise `ready`.

#### Scenario: Partial evidence outranks findings

- **WHEN** the review has both findings and an uncollected required field
- **THEN** the outcome token is `partial`

#### Scenario: Complete evidence with findings

- **WHEN** all required fields are collected and at least one finding exists
- **THEN** the outcome token is `needs_changes`

#### Scenario: Complete evidence without findings

- **WHEN** all required fields are collected and no finding exists
- **THEN** the outcome token is `ready`

### Requirement: No CI or pipeline review

`release-review` SHALL NOT collect, assess, or report pipeline data or a CI gate.

#### Scenario: Pipeline data is irrelevant

- **WHEN** the review runs for release MR formatting
- **THEN** no pipeline endpoint is requested and no CI status appears in the report

### Requirement: Read-only boundary

`release-review` SHALL use only GET-only GitLab reads and local Git reads, SHALL NOT create a worktree, and SHALL NOT modify the repository, MR, issue, release, pipeline, or any other external system.

#### Scenario: Local checkout remains untouched

- **WHEN** the review completes
- **THEN** the checkout has no created worktree and no modified file from the review

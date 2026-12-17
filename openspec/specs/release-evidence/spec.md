# release-evidence Specification

## Purpose

Provide the shared read-only evidence layer that both release skills use to inspect one release MR, its exact tag-to-head inventory, component MR conversations, work items, project labels, and merge-thread policy.

## Requirements

### Requirement: Shared release inventory engine

The system SHALL provide one read-only release inventory engine, materialized into both release skills from the shared canon, that resolves the exact tag-to-head boundary, release commits, component MRs including their commits, approvals, discussions, notes, and bounded work-item candidates from linked references and bracketed tracker keys with complete pagination.

#### Scenario: Both skills bind the same inventory

- **WHEN** `release-prepare` and `release-review` collect inventory for the same release MR and local checkout
- **THEN** both inventories report the same previous boundary, release head, commit range, component MRs, contributor candidates, and work-item candidates

#### Scenario: Incomplete pagination is visible

- **WHEN** any component page, discussion, approval, note, commit, tracker search, or work-item read is truncated or fails
- **THEN** the inventory records that field as a gap instead of silently treating the collection as complete

#### Scenario: Tracker-key issue search

- **WHEN** a release MR title, component MR title or description, or commit names an external tracker key in square brackets such as `[CCRD-875]`
- **THEN** the inventory searches GitLab issues for that key, keeps only issues whose own title or description names the key, records `tracker_key` provenance with the key, and does not expand links of tracker-only candidates

#### Scenario: Tracker-key search failure

- **WHEN** the issue search for a bracketed tracker key fails
- **THEN** the failure is a `work_item_candidates` gap and the inventory is incomplete without blocking unrelated conclusions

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

### Requirement: Release boundary stays at or above the MR base

The inventory SHALL consider only tags on commits of `base..head` for the automatic boundary, SHALL prefer a stable tag on the release MR base over the first-parent walk, SHALL use the release MR base SHA as the boundary when no stable tag exists in that range, and SHALL name the base SHA and the tag alternative when an explicit boundary is not an ancestor of the head.

#### Scenario: Tag below the base

- **WHEN** the nearest first-parent tag is below the release MR base and no tag exists inside the range
- **THEN** the boundary is the base SHA and no commit below the base enters the inventory

#### Scenario: Tag on the base reached by the second parent

- **WHEN** the release MR base is tagged and the head merge commit reaches it through its second parent
- **THEN** that tag is the boundary and no older tag is selected

#### Scenario: Explicit boundary is not an ancestor

- **WHEN** the user passes a tag that is not an ancestor of the head
- **THEN** the refusal names the release MR base SHA as the boundary to use

#### Scenario: Empty merge

- **WHEN** a merge commit in the range has the same tree as its first parent
- **THEN** its component MR is excluded from the release items and the inventory warning names the commit

### Requirement: Transient transport failures are retried

Every GitLab read SHALL retry up to three times on timeouts, connection resets, TLS failures, 5xx responses, and 429 throttling with a short backoff, and SHALL NOT retry 401, 403, or 404.

#### Scenario: Two timeouts then success

- **WHEN** the first two attempts time out and the third returns a page
- **THEN** the read succeeds and the component is complete

#### Scenario: Not found

- **WHEN** GitLab answers 404
- **THEN** the read fails after one attempt with that answer

### Requirement: People lists survive resets and identity variants

Reviewer candidates SHALL include an approval recorded in a system note when a later commit reset it, bot detection SHALL also match bot usernames, and contributor candidates SHALL include authors of non-merge component MR commits and `Co-authored-by` trailers, be deduplicated by e-mail with unique commit SHAs, and show the verified GitLab handle when the commit e-mail local part equals that user's login.

#### Scenario: Approval reset by a commit

- **WHEN** a reviewer approved a component MR and a later commit reset the approval, leaving only the system note
- **THEN** the reviewer stays in the reviewer candidates

#### Scenario: Project access token

- **WHEN** a note author is `project_25138_bot_a1b2c3` without the bot flag
- **THEN** the author is excluded from the reviewer candidates

#### Scenario: Two names, one e-mail

- **WHEN** one person commits as `Viachaslau Vegero` and as `vegero.v` from the same e-mail
- **THEN** the contributor candidates contain one entry

#### Scenario: Squash merge and applied suggestion

- **WHEN** a component MR was squash-merged so only the squash commit is in the release range, and an applied suggestion commit carries a `Co-authored-by` trailer
- **THEN** the contributor candidates include the squash author, the original non-merge commit author, and the co-author without duplicate commit SHAs, and a merge commit in the MR is skipped

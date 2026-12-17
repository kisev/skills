# Spec Delta

## MODIFIED Requirements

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

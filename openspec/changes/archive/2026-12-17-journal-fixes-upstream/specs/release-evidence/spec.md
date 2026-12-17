# Spec Delta

## Purpose

Make the shared release inventory select the boundary the release MR implies,
survive transient GitLab failures, and produce people lists that match the
work the release actually contains.

## ADDED Requirements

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

Reviewer candidates SHALL include an approval recorded in a system note when a later commit reset it, bot detection SHALL also match bot usernames, and contributor candidates SHALL be deduplicated by e-mail and show the verified GitLab handle when the commit e-mail local part equals that user's login.

#### Scenario: Approval reset by a commit

- **WHEN** a reviewer approved a component MR and a later commit reset the approval, leaving only the system note
- **THEN** the reviewer stays in the reviewer candidates

#### Scenario: Project access token

- **WHEN** a note author is `project_25138_bot_a1b2c3` without the bot flag
- **THEN** the author is excluded from the reviewer candidates

#### Scenario: Two names, one e-mail

- **WHEN** one person commits as `Viachaslau Vegero` and as `vegero.v` from the same e-mail
- **THEN** the contributor candidates contain one entry

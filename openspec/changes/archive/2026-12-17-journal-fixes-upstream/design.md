# Design

## Context

See `proposal.md`. The journal edits were made on the pre-redesign archive
(`ffbcf54`): a full-chain release runbook with merge, work-item, and milestone
actions, wrapped commands, and a whole-evidence freshness check. Local `dev`
narrowed `release-prepare` to formatting and made labels semantic intents.
This change ports the defects, not the old design.

## Goals / Non-Goals

**Goals:** human runbooks with plain commands; freshness bound to runbook
inputs; a boundary the release MR implies; a version floor from evidence;
idempotent announcement; compact tasks; the four reviewmatic gaps.

**Non-Goals:** team label sets, channel announcement form, fixed description
sections, assignee or work-item actions, milestone moves, CI reporting.

## Decisions

### Plain commands in the human file, markers leave with them

The stable runbook carries plain `glab` commands. The `marker-run` wrapper,
`execution-status`, and the history footer are dropped from the rendered
commands of `release-prepare` and `task-prepare`; the machine plan keeps its
digest, binding, and content-addressed snapshots. `manual-publication.md`
loses the marker paragraph and states the plain-command rule.
Alternative: keep the wrapper in the file and add a plain copy. Rejected: two
renderings of one command drift, and the journal shows the wrapper is what
people cannot run.

### Freshness binds a projection, the inventory refresh stays complete

`fingerprint` hashes a projection of the release MR (title, description,
draft, state, labels, milestone, assignees), the label catalog, and the merge
policy; finalize re-reads only those. `inventory_fingerprint` hashes the
boundary, the component MR projections, and the people lists when the
description has their sections. The inventory itself is still refreshed in
full: contributors and reviewers are derived from notes and approvals.
Alternative: narrow the refresh too. Rejected for the journal's own reason
(#13): fewer requests against the risk of a false `ok`.

### Boundary: base is the floor, empty merges leave the range

Tags count only inside `base..head`; a tag on the base wins; otherwise the
base SHA is the boundary and the SHA rule of the version decision applies. An
"already released" commit is detected only as an empty merge (tree equals the
first parent). The journal's per-commit test — every changed file equals the
previous release tree — also matches a revert to the released state inside the
unreleased range and would drop the revert while keeping the change it undoes.

### Pre-1.0 lines are accepted

Stable `v0.y.z` tags become valid boundaries with the same arithmetic. This
reverses the fail-closed rule of the archived `spec-release-prepare`; the
journal shows a project that the skill cannot serve at all otherwise. The
compatibility impact stays the user's decision and the rationale is required.

### Version floor uses portable signals only

Signals: BREAKING in an MR title or description (negations excluded),
conventional `feat`, `!`, and `BREAKING CHANGE:` in commits, BREAKING in added
lines of shipped files, and component MR labels that the existing label
semantics resolve to `compatibility=minor|major`. Lines under
`openspec/changes/` are reported, never a floor. No concrete label name.

### Redaction keeps camelCase secret keys

The journal's left boundary also disables redaction of `accessToken: …`.
The rule is: a key that starts with a secret word must be exactly that word
(or `word_…`); a key that ends with it is a secret key unless its value is
`true`, `false`, or `null`.

### mr-review questions move to mr-review-hardening

The no-startup-round rule rewrites the requirement that change already
modifies, so it lands there as an extension; this change carries only the
reviewmatic runtime gaps.

## Risks / Trade-offs

- \[Plain commands lose the advisory marker] → the marker never proved
  execution; the runbook already says to inspect GitLab before a retry.
- \[A projection can miss an input] → the projection is listed in the
  requirement and pinned by a test that changes each excluded field.
- \[Pre-1.0 has no compatibility promise] → rationale required; `1.0.0` stays
  the only version without a boundary.
- \[`glab issue create --description-file` may not exist in pinned glab] →
  verify on the stand; otherwise the issue falls back to the GraphQL command.

## Migration Plan

No data migration. An in-progress plan is re-prepared. Rollback is a revert.

## Resolved questions and verification decisions

- **Milestone notice:** not added. A milestone with open work items outside
  the range is not reported as a notice or command; milestone and work-item
  actions stay outside the formatting-only scope. The runbook derives the
  milestone from the release MR, component MRs, or a catalog entry named after
  the selected version and asks only when none establishes it.
- **Illustration opt-in:** no. The illustration stays optional and
  prompt-driven; an empty prompt with the template's empty preset is the
  explicit declined form and passes `scaffold` and the schema. The journal's
  removal of the illustration was team-specific; the change keeps it optional.
- **Plain commands vs marker-run:** plain `glab` commands are rendered in both
  human runbooks; `marker-run`, `execution-status`, and the history footer are
  dropped while the machine plan keeps its digest, binding, and snapshots.
- **`glab issue create --description-file`:** the pinned glab 1.134.0 `glab
  issue create --help` confirms `--description-file` reads the issue
  description from a file. The local GitLab stand containers were exited during
  implementation, so the targeted stand run could not execute; the generated
  `glab issue create`/`update`/`close` forms are covered by unit and contract
  tests, and the documented GraphQL fallback stays for items without a `glab`
  subcommand.
- **Pre-1.0 boundaries:** accepted as recorded in the decision above; the
  rationale remains required and `1.0.0` remains the only boundary-less line.

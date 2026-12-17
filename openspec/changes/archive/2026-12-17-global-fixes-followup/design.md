# Design

## Context

The global installed skills (`ffbcf54` baseline with manual edits) contain
fixes from journal entries 44-50. Local `dev` already contains the formatting
redesign and the previous upstream port; this change ports the remaining
recorded defects without restoring team-specific flows or reverting the
formatting-only `release-prepare` model.

## Goals / Non-Goals

**Goals:** align contract docs with the stable runbook and idempotent
announcement; make every generated user command explicitly host-qualified and
test it; keep contributors from component-MR commits and `Co-authored-by`;
discover tracker-key work items as evidence; state consumer-only actions in
release prose; remove the displayed MR history footer; move `task-prepare` to
the new team task template.

**Non-Goals:** work-item close/comment commands, label policy defaults,
channel-specific announcement format, new skills, or changes to unrelated
skills.

## Decisions

### Track work items stay evidence only

The global fix adds tracker-key candidates and a work-item status table. The
local formatting-only release skill has no work-item action rows, so this
change ports only the inventory search, candidate provenance, endpoint
allowlist, and gap mapping; the formatted runbook keeps its boundary.

### Task template stays language-neutral

Skill canon is English. `references/task-format.md` defines the new structure
with English default labels and the rule to use the request language; the
Russian mirror in `docs/ru/reference/task-prepare.md` names the team labels
(`Контекст`, `Что нужно сделать`, `Критерии готовности`, `Границы и
ограничения`, `Связи`). The old word limits are removed and the existing
`task-publication.json` expansion mechanics are preserved.

### MR history footer is hidden, not removed from state

`versioned_markdown(..., with_history=False)` already exists and is used by
`release-prepare`; `mr_publication.py` adopts it for the stable displayed
document. History snapshots stay under `history/mr-publication/`.

### External glab skill

The `glab` skill is not in `shared/manifest.json` or `skills/`. The portable
rule is added to `shared/references/manual-publication.md` and the
`release-prepare` workflow, with a generated-command assertion; the external
skill repository remains outside this change.

## Risks / Trade-offs

- New inventory endpoint `/merge_requests/:iid/commits` can make an MR
  incomplete when GitLab denies it; the component MR gap contract reports it
  locally. Tests cover the successful commit payload and malformed commit
  handling.
- Tracker-key search is instance-wide and noisy; results are kept only when the
  key appears in the issue title or description, and tracker-only candidates do
  not expand links.

## Migration Plan

No data migration. Existing generated runbooks/plans regenerate normally.

## Verification decisions

- Contract tests pin the new skill text, docs, and generated-command host
  shape.
- Unit tests pin squash/Co-authored-by contributors, component-MR commit
  collection, tracker-key search/noise/error mapping, and MR history footer
  absence with retained snapshots.
- Live pressure runs cover release-prepare, task-prepare, and mr-prepare
  scenarios with five default and five no-guidance repeats plus manual reading.

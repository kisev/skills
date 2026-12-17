# Proposal

## Why

Seven later entries of the skill-fixes journal (`SKILLS_FIXES.md`, 2026-12-17,
entries 44-50) record fixes applied to the globally installed skills after the
previous port (`journal-fixes-upstream`, archived). The repository was compared
with the global state and the recorded changes. Five gaps remain in
`release-prepare` and its shared inventory: stale contract documentation about
the stable runbook and announcement update, missing explicit-host rules and
regression coverage in runbook text, authors lost on squash merges and
Co-authored-by trailers, tracker-key work-item candidates missing from the
inventory, and consumer-action versus internal-follow-up rules absent from the
description and announcement guidance. `mr-prepare` still writes the history
footer into its displayed stable document, and `task-prepare` still uses the
previous compact task format instead of the team's Context / What to do /
Done criteria / Scope and constraints / Links template.

## What Changes

- `release-prepare` and shared contracts: document the
  `runbook-<project>-v<version>.md` stable name and idempotent announcement
  update, require explicit-host commands, define consumer-only actions in
  release notes and announcements, and rename the example link label to
  `Work items:`.
- Shared release inventory: fetch component MR commits, include authors of
  non-merge component-MR commits and `Co-authored-by` trailers in contributor
  candidates with deduplicated SHAs, collect GitLab issues by bracketed tracker
  key in square brackets through `search?scope=issues`, keep tracker-key items
  out of link expansion unless also directly referenced, and report tracker
  search failures as work-item gaps. The formatting-only release model stays
  unchanged: tracker-key items remain evidence without work-item action rows.
- `mr-prepare`: write the displayed `mr-publication.md` with
  `with_history=False` while retaining content-addressed snapshots, and align
  `references/output-format.md`.
- `task-prepare`: replace the compact word-limited format with the default
  team template (`Context`, `What to do`, optional `Done criteria` and
  `Scope and constraints`, `Links`; separate umbrella-epic headings; no
  status/history, deadlines, statuses or assignees) across the format
  reference, skill text, publication references, and bilingual docs; keep the
  existing human runbook and regeneration mechanics.
- Verification: contract tests for the new skill text and documentation,
  inventory unit tests for squash/Co-authored-by and tracker keys, a generated
  command host regression test, MR history-footer test, updated live scenario
  assertions, pressure runs for the changed skills, and the repository gates.

## Out of scope

- The upstream `glab` skill is an external archive
  (`gitlab.com/gitlab-org/ai/skills.git`), not published by this repository;
  its explicit-host rule is applied here to the shared manual-publication
  contract and the release skill text. No new skill is added.
- No work-item action rows, label policies, announcement channel format, or
  other team-specific features from the global skill are reintroduced.

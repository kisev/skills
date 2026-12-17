# Proposal

## Why

Thirty-nine entries of the skill-fixes journal (`SKILLS_FIXES.md`, 2026-12-14 and
2026-12-15) were applied directly to the globally installed `release-prepare`,
`task-prepare`, and `mr-review` archives, which were installed from
`12.0.1-dev.148.gffbcf5432b96` (the current `origin/dev`). Four more record
defects that were not fixed. The repository was compared file by file with
that installed copy. Twenty of the applied fixes address defects that still
exist on local `dev`; sixteen were superseded by the formatting-only
redesign of `release-prepare` (`e0553a8`) and its portable label-intent
policy, or encode one team's configuration; five are already upstream.

The defects that remain are concrete: the content template that `release-prepare`
itself emits fails its own validator when the illustration is declined; a
finalized release plan goes stale on any new comment; one transient GitLab
failure marks the whole inventory incomplete; a release on a `0.x` line cannot
be prepared; a PATCH is accepted for a range with BREAKING changes; a re-run
posts a second announcement thread; `task-prepare` hands a human a machine
plan wrapped in Python helpers; `reviewmatic collect` rewrites
`automountServiceAccountToken: true` as `automountServiceAccountToken=[REDACTED]`.

## What Changes

- Shared canon: `glab_json` retries transport failures and throttling up to
  three times and never retries 401, 403, or 404; `versioned_markdown` gains
  `with_history`; the secret redaction keeps the original separator, skips
  boolean and null values and non-secret identifiers, and still redacts
  camelCase secret keys.
- Release inventory: the boundary is searched between the release MR base and
  the head, a tag on the base wins over the first-parent walk, the base SHA is
  the boundary when no tag exists, an empty merge leaves the release with a
  warning, stable `v0.y.z` tags are valid boundaries with the usual bump
  arithmetic, the "not an ancestor" refusal names the way out, reviewers
  include approvals reset by a later commit, bots are also recognized by
  username, and contributors are deduplicated by e-mail with a GitLab handle
  whenever the commit e-mail local part equals a verified login.
- Release version floor: the helper derives the minimum bump from component
  MR text and semantic labels, conventional and BREAKING commits, and added
  diff lines, ignoring negations and OpenSpec change plans; `scaffold`
  rejects a lower bump; `semver_rationale` becomes required content.
- Release runbook for a human: stable file `runbook-<project>-v<version>.md`
  recorded in the pointer, headings in the language of the prose, plain
  copy-ready `glab` commands, no history footer, a declined illustration
  passes `scaffold`, and an already published announcement is never posted
  twice — an unchanged one is skipped and a changed one is updated in place.
- Release freshness: finalize binds only the inputs the runbook consumes and
  re-reads only those fields; discussions, changed files, commits, and
  pipelines no longer make a plan stale.
- `task-prepare`: the publication result is a human runbook named
  `runbook-<project>-<task>.md` with the saved input next to it, compact
  metadata and plain `glab` commands (`glab issue create`, `glab issue
  update`, `glab issue close`; plain `glab api` for everything else); task
  descriptions are compact by default through a new `references/task-format.md`.
- reviewmatic: `background` rejects unknown keys and an empty goal naming the
  expected fields; OCR findings are normalized to draft positions with a
  side, a position missing from the head diff becomes `unpositioned`;
  `provider_validation.unknown` no longer carries an empty string; the
  environment check validates the `ocr` binary that the run will launch.
- Every runtime change lands together with its skill text, contract tests,
  docs, and the pressure scenarios the repository rules require.

## Upstream gaps recorded by the journal and not applied globally

- "OCR returns file lines, not diff positions" (#43): planned above.
- "Background silently accepts a wrong format" (#42): the strict refusal was
  not applied; planned above together with the input shape documentation.
- `content-template` contract says Contract 6 requires `semver_assessment`
  while `scaffold` rejects the key (#1, observation): the paragraph in
  `contracts-v2.md` and the unreferenced schema definition are removed.
- Leftovers of "freshness check blocks work" (#8): a tolerance window, a
  substantial-versus-cosmetic change classification, and an incremental
  inventory rebuild are recorded but not scheduled. The narrowed fingerprint
  removes the cause observed in the journal; a window changes freshness
  semantics and has no evidence behind it yet.

## Superseded or team-specific, not planned

Not carried upstream, with the reason: CI status and task-status preflight
tables, assignee planning, work-item close, comment and milestone-move
commands (entries 3, 12, 15, 26, 29, 30, 32, 33, 35) — `release-prepare` is
formatting-only and work items never become action rows; the strict label
policy, `year::`/`quarter::`, `label_types`, type and severity rules (entries
6, 7, 16, 19 in part, 31) — labels are semantic intents mapped to the project
catalog and never concrete names; the channel announcement form and the fixed
description section set (entries 4, 9, 34 in part, 36) — team conventions that
the "preserve the current structure" and request-language rules already leave
to the project; removing the illustration (entry 14 in part) — upstream keeps
it optional; the squash check (entry 5 in part) — a merge setting.

## Capabilities

### New Capabilities

- `task-prepare`: the human runbook, its plain commands, and the compact
  default task format.

### Modified Capabilities

- `release-prepare`: human runbook, version floor, announcement idempotency,
  declined illustration, freshness binding.
- `release-evidence`: boundary selection, retries, people lists.
- `mr-review`: background input validation, redaction, draft positions,
  environment check.

## Impact

- Skill text: `skills/release-prepare/` (`SKILL.source.md`,
  `references/workflow.md`, `release-examples.md`), `skills/task-prepare/`
  (`SKILL.source.md`, new `references/task-format.md`,
  `references/workflow.md`, `gitlab-publication.md`, `publication-input.md`),
  `skills/mr-review/references/run-path.md`.
- Shared canon: `shared/references/portable_gitlab/contract.py`,
  `release_inventory.py`, `contracts-v2.md`,
  `artifact-contracts-v2.schema.json`, `shared/references/state_artifacts.py`,
  `manual-publication.md`, `work_item_runtime/publication.py`.
- reviewmatic: `apps/reviewmatic/src/reviewmatic/{background,ocr,drafts}.py`,
  the `portable/` tree only through `task generate`.
- Tests: `tests/test_application_workflows.py`,
  `test_release_authoring_surfaces.py`, `test_release_inventory.py`,
  `test_task_publication.py`, `test_state_artifacts.py`, `test_json_schemas.py`,
  `test_skill_contracts.py`, `apps/reviewmatic/tests/`, and the GitLab stand
  scripts.
- Evals: release, task, and review live scenarios and triggers.
- Docs: `docs/reference/release-prepare.md`, `docs/reference/task-prepare.md`,
  `docs/reference/mr-review.md`, `docs/reviewmatic-test-matrix.md`, the skill
  catalog, and their Russian mirrors.
- Compatibility: the stable runbook changes its file name; the release
  content gains one required key (`semver_rationale`); an in-progress plan
  authored before this change is re-prepared, as every stale plan already is.

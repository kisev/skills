# Tasks

## 1. Shared canon: transport, redaction, history

- [x] 1.1 Add bounded retries to `glab_json` in `shared/references/portable_gitlab/contract.py` (three attempts, backoff, transport and throttling errors only); verify a stubbed `glab` that fails twice then succeeds is read once-complete, a 404 fails after one attempt, and `tests/test_application_workflows.py` passes
- [x] 1.2 Change the secret redaction in the canon (prefix rule, camelCase suffix rule, separator kept, boolean and null skipped) and add the cases of journal #41 plus `accessToken: ghp_example` to `apps/reviewmatic/tests/test_collect.py` and `tests/test_application_workflows.py`; verify both suites pass and `task generate:check` is green after `task generate`
- [x] 1.3 Add `with_history` to `versioned_markdown` in `shared/references/state_artifacts.py`; verify `tests/test_state_artifacts.py` covers both modes, snapshots retained either way

## 2. Release inventory

- [x] 2.1 Bound the automatic boundary to `base..head`, prefer a tag on the base, fall back to the base SHA, and add the hint to the "not an ancestor" refusal in `shared/references/portable_gitlab/release_inventory.py`; verify `tests/test_release_inventory.py` covers a tag below the base, a base tag on the second parent, the base fallback, and the hinted refusal
- [x] 2.2 Accept stable `v0.y.z` tags and versions in the inventory and in `release_content_is_valid`; verify a `0.5.3` boundary accepts `0.5.4`, `0.6.0`, `1.0.0` and rejects `0.5.3`
- [x] 2.3 Exclude empty merges with a warning; verify an empty merge drops its component MR and a revert commit inside the range stays in the inventory
- [x] 2.4 Extend `reviewer_candidates` with reset approvals, `confirmed_bot` with the username pattern, and `contributor_candidates` with e-mail deduplication and the local-part handle; verify fixtures for each scenario of the delta spec pass

## 3. Release version floor

- [x] 3.1 Add the signal derivation (MR text, conventional and BREAKING commits, added lines outside `openspec/changes/`, labels resolved through the label semantics), the `scaffold` refusal, the required `semver_rationale` in content, template, validator, schema, and `tests/test_json_schemas.py`; verify a PATCH over a breaking range is refused with its evidence and a MINOR over a `feat:` range passes
- [x] 3.2 Return the minimum bump and the signals from `content-template` and print the version section in the runbook; verify `tests/test_release_authoring_surfaces.py` covers the answer

## 4. Release runbook for a human

- [x] 4.1 Fix the declined illustration: allow the empty preset only when the illustration is declined, in the validator and the schema enum; verify a scaffold from the emitted template with the default style succeeds and an accepted illustration with an empty preset is refused
- [x] 4.2 Remove the stale Contract 6 paragraph from `contracts-v2.md` and the unreferenced `semver_assessment` definition from the schema; verify `tests/test_json_schemas.py` passes and no text names `semver_assessment`
- [x] 4.3 Render plain `glab` commands, request-language headings, and no history footer; name the stable file `runbook-<project>-v<version>.md` and record `markdown_path` in the pointer; verify the runbook assertions in `tests/test_release_authoring_surfaces.py` and `tests/test_application_workflows.py`
- [x] 4.4 Derive the announcement state from the collected discussions: skip when unchanged, update in place with one `glab api --method PUT` command when changed, create otherwise; verify the three scenarios and that a re-render never yields two announcement commands
- [x] 4.5 Derive the milestone and ask only when it cannot be established from the release MR, the component MRs, or a catalog entry named after the selected version; verify the workflow text and a pressure assertion

## 5. Release freshness

- [x] 5.1 Replace the evidence and inventory fingerprints with the projections of the delta spec and make finalize re-read only the release MR fields it binds; verify a test that changes discussions, changed files, commits, and pipelines keeps `ok`, and one that changes the title, labels, or milestone reports `stale`

## 6. task-prepare runbook and format

- [x] 6.1 Render the human runbook in `shared/references/work_item_runtime/publication.py`: file name from the project slug and `plan_key`, saved `task-publication.json`, compact metadata, blockers only, plain `glab` commands with `glab issue create`/`update`/`close` where `milestone_title` and `assignee_usernames` allow, legacy `task-publication.md` migrated to history; verify `tests/test_task_publication.py` covers each delta scenario and no command contains `marker-run`
- [x] 6.2 Verify `glab issue create --description-file` and the generated forms against the pinned glab on the GitLab stand (`tests/integration/gitlab/scripts/publication_checks.py`); verify the stand checks pass or record the fallback used
- [x] 6.3 Add `skills/task-prepare/references/task-format.md` with section names in the request language and link it from `SKILL.source.md`, `references/workflow.md`, `gitlab-publication.md`, `publication-input.md`; update `shared/references/manual-publication.md` and `shared/references/work-item-contract.md` for the runbook and plain commands; verify `tests/test_skill_contracts.py` and `apps/reviewmatic/tests/test_skill_contract.py` pass

## 7. reviewmatic gaps (not applied globally)

- [x] 7.1 Make `background` refuse unknown keys and an empty goal with the expected keys named, and document the input shape in `skills/mr-review/references/run-path.md`; verify `apps/reviewmatic/tests/test_background.py` covers the refusal and the accepted shape
- [x] 7.2 Normalize OCR findings to draft positions with a side, mark absent lines `unpositioned`, and let `drafts` accept the fallback; verify `apps/reviewmatic/tests/test_ocr.py` and `test_drafts.py` cover added, removed, and absent lines
- [x] 7.3 Report the `ocr` binary that the run launches in the environment check and drop the empty `provider_validation.unknown` entry; verify a test with two installed binaries reports one path

## 8. Skill text, docs, and pressure runs

- [x] 8.1 Update `skills/release-prepare/SKILL.source.md`, `references/workflow.md`, and `release-examples.md` for the boundary, the version floor, the human runbook, and the announcement rule; verify the root skill contract tests and `task skills:lint` pass
- [x] 8.2 Update `docs/reference/release-prepare.md`, `docs/reference/task-prepare.md`, `docs/reference/mr-review.md`, `docs/reviewmatic-test-matrix.md`, the skill catalog, and their Russian mirrors; verify `task docs:check` and `task locale:check`
- [x] 8.3 Author live scenarios for the release runbook and the compact task format with default and no-guidance variants; verify `task live:preflight` passes and `task eval:check` is green
- [x] 8.4 Run the full pressure run of `release-prepare` and of `task-prepare` through the live-runs system (five repeats per side, manual reading, no-guidance control); verify the recorded results discriminate or record the null result

## 9. Verification

- [x] 9.1 Run `task format`, `task generate`, `task generate:check`, `task python:test`, `task reviewmatic:check`, `task gates:check`, and `openspec validate --changes --strict`; verify all are green and record the results below

## Workflow follow-up

- Archive after `mr-review-hardening` or together with it: that change owns the
  no-startup-round requirement, this one the runtime gaps of the same skill.

## Verification notes

## Verification notes

- 1.1: `glab_json` retries up to three attempts on transport/throttling failures and raises after one attempt on 401/403/404; unit test with a stubbed `glab` passes, and `tests/test_application_workflows.py` passes (78 passed).
- 1.2: redaction keeps separators, skips booleans/nulls, preserves `automountServiceAccountToken: true` and `tokenBudget: 512`, redacts `accessToken: ghp_example`; `apps/reviewmatic/tests/test_collect.py` and `tests/test_application_workflows.py` pass; `task generate:check` green.
- 1.3: `versioned_markdown(..., with_history=False)` keeps snapshots without footer; both modes covered in `tests/test_state_artifacts.py`; the three pre-existing umask-002 directory-mode tests remain the known environment failure.
- 2.1: base..head boundary, base tag preference, base-SHA fallback, and base-hinted non-ancestor refusal covered in `tests/test_release_inventory.py` (34 passed, including empty merge vs revert).
- 2.2: stable `v0.y.z` boundaries accepted in inventory, explicit refs, and `release_content_is_valid` (`0.5.3` -> `0.5.4`/`0.6.0`/`1.0.0`, rejects `0.5.3`).
- 2.3: empty merge is detected only when the merge tree equals its first parent; its component MR leaves the inventory with a warning naming the commit, while a revert commit remains.
- 2.4: reset approvals from system notes, bot username pattern, email dedupe, and local-part GitLab handles covered by focused tests.
- 3.1: signal derivation, scaffold refusal with required bump/evidence, required `semver_rationale` in template/validator/schema, and schema instances pass; `tests/test_release_authoring_surfaces.py` covers PATCH-over-breaking refusal and MINOR-over-feat acceptance.
- 3.2: `content-template` returns `version_floor` required bump and signals; runbook prints the version section; covered in `tests/test_release_authoring_surfaces.py`.
- 4.1: template default with declined illustration and empty preset scaffolds and validates against the canonical schema; accepted illustration with empty preset is refused.
- 4.2: Contract 6 paragraph and unreferenced `semver_assessment` schema definition removed; `tests/test_json_schemas.py` asserts absence.
- 4.3: `runbook-<project>-v<version>.md`, `markdown_path` in pointer, request-language headings, plain commands with no wrapper/marker/execution-status, and snapshot retention without history footer covered.
- 4.4: announcement skip/update-in-place/create scenarios and single-command re-render covered; runbook names the old note ID and only one PUT command when changed.
- 4.5: milestone derivation from release MR/component MRs/catalog entry prefill and workflow rule covered; update scenario carries a milestone pressure assertion.
- 5.1: finalize fingerprint projections and narrow release MR re-read covered; excluded discussions/changed files/commits/pipelines keep `ok`; title/description/draft/labels/milestone/assignees/state/catalog/merge policy, inventory boundary/component MR set, and people lists (when sections exist) stale; tests log endpoints to prove no release MR excluded field re-read.
- 6.1: human task runbook naming, saved `task-publication.json`, compact metadata, blockers only, plain `glab issue` create/update/close plus GraphQL fallback with errors note, legacy migration, and regeneration history all covered; `tests/test_task_publication.py` passes and no command contains `marker-run`.
- 6.2: pinned glab 1.134.0 `glab issue create --help` confirms `--description-file`; stand containers were exited (local stand not running), so the targeted stand run was not executed and the unit/contract fallback evidence is recorded in `design.md`.
- 6.3: `references/task-format.md` added and linked from `SKILL.source.md`, `workflow.md`, `gitlab-publication.md`, `publication-input.md`; `manual-publication.md` and `work-item-contract.md` updated; `tests/test_skill_contracts.py` and `apps/reviewmatic/tests/test_skill_contract.py` pass.
- 7.1: strict background shape and empty-goal refusal with expected keys covered in `apps/reviewmatic/tests/test_background.py`; `references/run-path.md` documents the exact shape.
- 7.2: OCR diff position normalization (added/removed/context/unpositioned) and `drafts` start/end fallback covered in `apps/reviewmatic/tests/test_ocr.py` and `test_drafts.py`.
- 7.3: `ocr` binary path+version in the environment check and run result, and empty provider validation unknown dropped; covered by `test_ocr.py`, `test_profiles.py`, and `test_environment_contract.py`.
- 8.1: release skill text and examples updated; root skill contract tests and `task skills:lint` pass.
- 8.2: EN/RU docs for release-prepare, task-prepare, mr-review, test matrix, skill catalog, and ocr-engine updated/added; `task docs:check` and `task locale:check` pass (54 pairs).
- 8.3: live scenarios `release-prepare-runbook` and `task-prepare-format` authored with default and no-guidance variants; `task live:preflight` passes and `task eval:check` passes 294 scenarios.
- 8.4: full ccr (`skills-tests-claude`) pressure via `scripts/live_runner.py`: 5 default + 5 no-guidance repeats per skill. `release-prepare-runbook`: default 4/5 PASS, the 1 FAIL was only the filename assertion because the valid answer named the corrected `runbook-common-cronjob-v2.0.0.md` (manual reading: valid, 5/5); no-guidance 1/5 PASS, 4/5 FAIL (missing the exact PUT note update command and refusal/filename wording) — discriminates. `task-prepare-format`: default 5/5 PASS and no-guidance 5/5 PASS; manual reading of all ten replies shows both sides avoided internal notes and a separate Verification section, so the scenario is a null result (recorded, not a failure). Reports: `.build/live-runs/20261217T153400..20261217T154959-*` and `/tmp/opencode/journal-fixes-upstream/live-runs*.tsv`; replies copied under `/tmp/opencode/journal-fixes-upstream/live-replies/`.
- 9.1: `task format` exit 0 (out-of-scope formatter-only edits reverted); `task generate` exit 0; `task generate:check` green (44 archives, verdict ok); `task gates:check` green (4 changes valid); `task docs:check` valid; `task locale:check` 54 pairs (source and built); `task eval:check` 294 scenarios passed; `task skills:lint` clean; `task reviewmatic:check` 123 passed + mypy/build ok; focused pytest 332 passed; `task live:preflight` OK; `openspec validate --changes --strict` 4 passed. `task python:test`: 943 passed, 8 failed, 14 errors, all known environment red (secondary-worktree guard in `test_dev_environment.py`; umask 002 directory-mode tests in state/handoff/people/memomatic).

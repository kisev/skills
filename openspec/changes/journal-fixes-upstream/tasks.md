# Tasks

## 1. Shared canon: transport, redaction, history

- [ ] 1.1 Add bounded retries to `glab_json` in `shared/references/portable_gitlab/contract.py` (three attempts, backoff, transport and throttling errors only); verify a stubbed `glab` that fails twice then succeeds is read once-complete, a 404 fails after one attempt, and `tests/test_application_workflows.py` passes
- [ ] 1.2 Change the secret redaction in the canon (prefix rule, camelCase suffix rule, separator kept, boolean and null skipped) and add the cases of journal #41 plus `accessToken: ghp_example` to `apps/reviewmatic/tests/test_collect.py` and `tests/test_application_workflows.py`; verify both suites pass and `task generate:check` is green after `task generate`
- [ ] 1.3 Add `with_history` to `versioned_markdown` in `shared/references/state_artifacts.py`; verify `tests/test_state_artifacts.py` covers both modes, snapshots retained either way

## 2. Release inventory

- [ ] 2.1 Bound the automatic boundary to `base..head`, prefer a tag on the base, fall back to the base SHA, and add the hint to the "not an ancestor" refusal in `shared/references/portable_gitlab/release_inventory.py`; verify `tests/test_release_inventory.py` covers a tag below the base, a base tag on the second parent, the base fallback, and the hinted refusal
- [ ] 2.2 Accept stable `v0.y.z` tags and versions in the inventory and in `release_content_is_valid`; verify a `0.5.3` boundary accepts `0.5.4`, `0.6.0`, `1.0.0` and rejects `0.5.3`
- [ ] 2.3 Exclude empty merges with a warning; verify an empty merge drops its component MR and a revert commit inside the range stays in the inventory
- [ ] 2.4 Extend `reviewer_candidates` with reset approvals, `confirmed_bot` with the username pattern, and `contributor_candidates` with e-mail deduplication and the local-part handle; verify fixtures for each scenario of the delta spec pass

## 3. Release version floor

- [ ] 3.1 Add the signal derivation (MR text, conventional and BREAKING commits, added lines outside `openspec/changes/`, labels resolved through the label semantics), the `scaffold` refusal, the required `semver_rationale` in content, template, validator, schema, and `tests/test_json_schemas.py`; verify a PATCH over a breaking range is refused with its evidence and a MINOR over a `feat:` range passes
- [ ] 3.2 Return the minimum bump and the signals from `content-template` and print the version section in the runbook; verify `tests/test_release_authoring_surfaces.py` covers the answer

## 4. Release runbook for a human

- [ ] 4.1 Fix the declined illustration: allow the empty preset only when the illustration is declined, in the validator and the schema enum; verify a scaffold from the emitted template with the default style succeeds and an accepted illustration with an empty preset is refused
- [ ] 4.2 Remove the stale Contract 6 paragraph from `contracts-v2.md` and the unreferenced `semver_assessment` definition from the schema; verify `tests/test_json_schemas.py` passes and no text names `semver_assessment`
- [ ] 4.3 Render plain `glab` commands, request-language headings, and no history footer; name the stable file `runbook-<project>-v<version>.md` and record `markdown_path` in the pointer; verify the runbook assertions in `tests/test_release_authoring_surfaces.py` and `tests/test_application_workflows.py`
- [ ] 4.4 Derive the announcement state from the collected discussions: skip when unchanged, update in place with one `glab api --method PUT` command when changed, create otherwise; verify the three scenarios and that a re-render never yields two announcement commands
- [ ] 4.5 Derive the milestone and ask only when it cannot be established from the release MR, the component MRs, or a catalog entry named after the selected version; verify the workflow text and a pressure assertion

## 5. Release freshness

- [ ] 5.1 Replace the evidence and inventory fingerprints with the projections of the delta spec and make finalize re-read only the release MR fields it binds; verify a test that changes discussions, changed files, commits, and pipelines keeps `ok`, and one that changes the title, labels, or milestone reports `stale`

## 6. task-prepare runbook and format

- [ ] 6.1 Render the human runbook in `shared/references/work_item_runtime/publication.py`: file name from the project slug and `plan_key`, saved `task-publication.json`, compact metadata, blockers only, plain `glab` commands with `glab issue create`/`update`/`close` where `milestone_title` and `assignee_usernames` allow, legacy `task-publication.md` migrated to history; verify `tests/test_task_publication.py` covers each delta scenario and no command contains `marker-run`
- [ ] 6.2 Verify `glab issue create --description-file` and the generated forms against the pinned glab on the GitLab stand (`tests/integration/gitlab/scripts/publication_checks.py`); verify the stand checks pass or record the fallback used
- [ ] 6.3 Add `skills/task-prepare/references/task-format.md` with section names in the request language and link it from `SKILL.source.md`, `references/workflow.md`, `gitlab-publication.md`, `publication-input.md`; update `shared/references/manual-publication.md` and `shared/references/work-item-contract.md` for the runbook and plain commands; verify `tests/test_skill_contracts.py` and `apps/reviewmatic/tests/test_skill_contract.py` pass

## 7. reviewmatic gaps (not applied globally)

- [ ] 7.1 Make `background` refuse unknown keys and an empty goal with the expected keys named, and document the input shape in `skills/mr-review/references/run-path.md`; verify `apps/reviewmatic/tests/test_background.py` covers the refusal and the accepted shape
- [ ] 7.2 Normalize OCR findings to draft positions with a side, mark absent lines `unpositioned`, and let `drafts` accept the fallback; verify `apps/reviewmatic/tests/test_ocr.py` and `test_drafts.py` cover added, removed, and absent lines
- [ ] 7.3 Report the `ocr` binary that the run launches in the environment check and drop the empty `provider_validation.unknown` entry; verify a test with two installed binaries reports one path

## 8. Skill text, docs, and pressure runs

- [ ] 8.1 Update `skills/release-prepare/SKILL.source.md`, `references/workflow.md`, and `release-examples.md` for the boundary, the version floor, the human runbook, and the announcement rule; verify the root skill contract tests and `task skills:lint` pass
- [ ] 8.2 Update `docs/reference/release-prepare.md`, `docs/reference/task-prepare.md`, `docs/reference/mr-review.md`, `docs/reviewmatic-test-matrix.md`, the skill catalog, and their Russian mirrors; verify `task docs:check` and `task locale:check`
- [ ] 8.3 Author live scenarios for the release runbook and the compact task format with default and no-guidance variants; verify `task live:preflight` passes and `task eval:check` is green
- [ ] 8.4 Run the full pressure run of `release-prepare` and of `task-prepare` through the live-runs system (five repeats per side, manual reading, no-guidance control); verify the recorded results discriminate or record the null result

## 9. Verification

- [ ] 9.1 Run `task format`, `task generate`, `task generate:check`, `task python:test`, `task reviewmatic:check`, `task gates:check`, and `openspec validate --changes --strict`; verify all are green and record the results below

## Workflow follow-up

- Archive after `mr-review-hardening` or together with it: that change owns the
  no-startup-round requirement, this one the runtime gaps of the same skill.

## Verification notes

- None yet; no task is done and no check is claimed.

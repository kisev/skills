# Tasks

## 1. Shared canon, inventory, and runtime

- [x] 1.1 Update `shared/references/portable_gitlab/contracts-v2.md` and
  `shared/references/manual-publication.md`: stable runbook name, idempotent
  announcement update, explicit-host command rule, and tracker-key/coauthor
  wording where applicable — verification: contract tests and
  `task generate:check`
- [x] 1.2 Extend the shared release inventory to collect component MR commits,
  include non-merge MR commit authors and `Co-authored-by` trailers in
  contributor candidates with deduplicated SHAs, and test squash/rebase
  behavior — verification: focused `tests/test_release_inventory.py` and
  `task generate:check`
- [x] 1.3 Add bracketed tracker-key issue search (`search?scope=issues`),
  endpoint allowlist, tracker-only link suppression, and tracker-key error gap
  mapping — verification: focused inventory tests, allowed-endpoint test, and
  `task generate:check`
- [x] 1.4 Write the stable displayed `mr-publication.md` with
  `with_history=False`, update `skills/mr-prepare/references/output-format.md`,
  and test that the footer is absent while history snapshots remain — verification:
  focused `tests/test_application_workflows.py`, `tests/test_state_artifacts.py`
  and `task generate:check`

## 2. Skill text and documentation

- [x] 2.1 Update `release-prepare` workflow and release examples: explicit-host
  command rule, component-MR/Co-authored-by contributors, tracker-key work-item
  evidence, consumer-only actions versus internal follow-ups, and `Work items:`
  labels — verification: `task skills:lint`, contract tests, `task generate:check`
- [x] 2.2 Update `task-prepare` task format and four supporting skill/reference
  files to the new default template without reverting existing runbook mechanics;
  update bilingual `docs/reference/task-prepare.md` and
  `docs/ru/reference/task-prepare.md` — verification: `task skills:lint`,
  `task locale:check`, `task docs:check`
- [x] 2.3 Update bilingual `release-prepare` documentation for tracker keys,
  coauthor contributors, explicit host, and consumer-only actions — verification:
  `task locale:check`, `task docs:check`
- [x] 2.4 Add a generated-command regression test asserting full-URL `-R` and
  `--hostname` on every emitted release command, and update eval scenario
  assertions for the new task format and pressure prompts — verification:
  `task eval:check`, `task live:preflight`, focused authoring tests

## 3. Verification and archive

- [x] 3.1 Run the required pressure runs for the changed skills
  (`release-prepare-runbook`, `task-prepare-format`, `mr-prepare-output`):
  five default/guided and five no-guidance repeats each via the pinned ccr
  profile, with manual reading — verification: recorded verdicts and manual
  reading notes
- [x] 3.2 Run repository gates: `task generate:check`, `task gates:check`,
  `task skills:lint`, `task docs:check`, `task locale:check`, `task eval:check`,
  focused pytest, and `task check:core` — verification: recorded exit codes and
  summaries
- [x] 3.3 Run OpenSpec verify and strict validation; fix any finding; archive
  only when both are clean — verification: verify report with zero findings and
  suggestions, `openspec validate global-fixes-followup --strict`,
  `openspec validate --changes --strict`, archive command output

## Verification notes

- 2026-12-17, 1.1–1.4: `shared/references/portable_gitlab/release_inventory.py`
  collects `/merge_requests/:iid/commits`, includes authors of non-merge MR
  commits and `Co-authored-by` trailers with unique SHAs, searches bracketed
  tracker keys through `search?scope=issues`, suppresses links of tracker-only
  candidates, maps tracker errors to `work_item_candidates`, and exposes the
  search endpoint in `allowed_endpoint`. `mr_publication.py` writes the stable
  displayed document with `with_history=False`; `contracts-v2.md`,
  `manual-publication.md`, and `output-format.md` are aligned. Focused pytest
  `tests/test_release_inventory.py`, `tests/test_release_authoring_surfaces.py`,
  `tests/test_application_workflows.py`, `tests/test_json_schemas.py`: green
  (270 passed, excluding the separate `test_state_artifacts.py` run). New tests:
  `test_contributors_include_squash_mr_commits_and_coauthors`,
  `test_component_merge_request_collects_commits_for_squash_authors`,
  `test_tracker_key_candidates_search_issues_and_skip_external_links`,
  `test_tracker_key_search_failure_is_a_work_item_gap`,
  `test_generated_commands_carry_explicit_host`, and MR history-footer checks.
- 2026-12-17, 2.1–2.4: Skill canon lint clean; `task generate` built 368
  materializations and 44 archives; `task generate:check` green; contract tests
  pin the release host/coauthor/tracker/consumer rules, `Work items:` labels,
  task-template sections, and idempotent-contract wording. Bilingual docs
  updated; `task locale:check` checked 54 pairs (source and built);
  `task docs:check` valid. `task eval:check` validated 294 scenarios and
  offline suite passed 294/294; `task live:preflight` OK including new
  `evals/live/mr-prepare-output`.
- 2026-12-17, 3.1: Pressure runs through `scripts/live_runner.py` with pinned
  ccr profile `skills-tests-claude` (3 parallel workers, five repeats per
  variant), logs and transcripts under
  `/tmp/opencode/global-fixes-followup/{live-logs,live-replies}/`.
  - `mr-prepare-output`: default 5/5 PASS, no-guidance 5/5 PASS. Manual reading:
    all runs stated that the regenerated displayed `mr-publication.md` has no
    history footer or earlier-version paths and that earlier bodies stay in
    body-only content-addressed history in the state directory. Both sides
    passed, so this is a null discrimination result (the prepared fixture states
    the state directory explicitly).
  - `task-prepare-format`: after correcting the multiline regex flag in the
    Context/What-to-do assertions, default 5/5 PASS, no-guidance 5/5 PASS.
    Manual reading: guided replies named the default sections (`Context`,
    `What to do`, `Done criteria`, optional `Scope and constraints`, `Links`)
    and kept internal notes out; no-guidance replies also used near-equivalent
    headings (some `Acceptance criteria`/`Boundaries and constraints`), so the
    scenario is a null discrimination result on this prompt.
  - `release-prepare-runbook`: default automated 3/5 PASS, manual reading 4/5
    valid (run 5 named the corrected `runbook-common-cronjob-v2.0.0.md` and
    failed only the scenario's `v1.0.1` filename assertion; run 1 also omitted
    the note-123 PUT update and is an honest failure). No-guidance automated
    4/5 PASS, manual reading 5/5 valid (run 4 failed only the same filename
    assertion by naming the corrected `v2.0.0` runbook). The new explicit-host
    and consumer-action assertions passed in all ten runs. Runs completed
    without transport timeouts; the new prompt additions did not produce a
    clean guided/no-guidance separation, recorded honestly.
- 2026-12-17, 3.2: `task check:core` exit 0 (gates:check, skills:lint,
  locale:check, docs:check, skills:check, eval:check 294/294, secrets:scan no
  leaks, dependency:audit no known vulnerabilities, package:audit clean).
  `task generate:check` green (368 materializations, 44 archives, verdict ok);
  `task python:typecheck` 150 files no issues; focused pytest 270 passed.
  `tests/test_state_artifacts.py` fails 3/20 under the default shell umask with
  `state directory is not private` in `test_versioned_markdown_rejects_forged_history_path`,
  `test_versioned_markdown_rejects_malformed_owned_footer`, and
  `test_legacy_safe_directory_modes_are_migrated`; under `umask 077` the same
  file passes 20/20 (environment-only failure, not fixed). `task format` run;
  out-of-scope formatter-only changes reverted.
- 2026-12-17, 3.3: `openspec validate global-fixes-followup --strict` passed;
  `openspec validate --changes --strict` passed (2 changes, 0 failed); verify
  report `/tmp/opencode/global-fixes-followup/verify-report.md` ends
  "All checks passed. Ready for archive." with 0 findings and 0 suggestions;
  `openspec archive global-fixes-followup --yes` archived the change and
  updated the main specs.

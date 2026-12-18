# Tasks

## 1. Offline assertion preflight validation

- [x] 1.1 Validate assertion definitions in `scripts/live_runner.py`
  (`load_scenario`/`validate_assertions`): JSON list/object shape, known type,
  required fields, non-empty strings, `flags` only `i`, regex compilation for
  `output_mentions`/`file_matches`/`file_not_matches`, safe relative paths, and
  fixture existence only for `hash_unchanged`; preserve `agents-md-mirror`
  variants and evaluation semantics — verification: focused
  `tests/test_live_runner.py` (malformed regex, unknown type, missing required
  field, runtime-created path, current scenarios) and offline
  `task live:preflight` over all current scenarios

## 2. Paired A/B descriptive statistics helper

- [x] 2.1 Add read-only standard-library `scripts/live_compare.py`: manifest
  validation with identical scenario/repeat-id sets and declared variant/report
  checks, per-scenario deltas, exact McNemar for single-seed binary outcomes,
  scenario-clustered bootstrap CI, repeated-seed averaging, A/A check, and
  descriptive underpowered/not-a-gate notes — verification: focused
  `tests/test_live_compare.py` (A/A delta 0 p=1 CI includes 0, mismatch refusal,
  repeated clustering, CLI)
- [x] 2.2 Add read-only `task live:compare` surface (not in gate registry) and
  document the manifest/output contract in bilingual live-runs docs —
  verification: `tests/test_tooling_contracts.py`, `task docs:check`,
  `task locale:check`

## 3. Bilingual methodology update

- [x] 3.1 Update `docs/how-to/portable-skills.md` and
  `docs/ru/how-to/portable-skills.md` (and the bilingual live-runs how-to) with
  M versus G evidence, quoted mechanism, explicit null-result label, offline
  negative control for changed assertions, no LLM judge, descriptive 5+5
  warning, and unchanged archive gate policy — verification:
  `tests/test_tooling_contracts.py`, `task locale:check`, `task docs:check`
- [x] 3.2 Add offline negative-control test evaluating assertions against an
  empty/bad artifact — verification: focused `tests/test_live_runner.py`

## 4. Verification and archive

- [x] 4.1 Run focused pytest (`tests/test_live_runner.py`,
  `tests/test_live_compare.py`, `tests/test_tooling_contracts.py`), offline
  `task live:preflight`, focused lint/typecheck, `task locale:check`,
  `task docs:check`, `task gates:check`, `task generate:check`, and
  `task check:core`; report known environment-only `python:test` failures
  verbatim without fixing them — verification: recorded commands and results
- [x] 4.2 Run `openspec-verify-change` and `openspec validate --changes --strict`;
  fix findings; archive only when verify has zero findings and suggestions and
  validation passes — verification: verify report, validation output, archive
  result

## Verification notes

- 2026-12-18, 1.1: `scripts/live_runner.py:326-467` adds
  `ASSERTION_REQUIRED_FIELDS`/`validate_assertions`, called from
  `load_scenario` for every variant after parsing the assertions JSON. It
  validates list/object shape, known type, required fields, non-empty strings,
  `flags` only `i`, regex compilation with evaluation flag translation, safe
  relative fixture paths, and `hash_unchanged` fixture-file existence only;
  runtime-created paths for the other file assertions remain accepted. Focused
  `tests/test_live_runner.py` passed (26 tests), including malformed regex,
  unknown type, missing required field, path escape, invalid JSON, the offline
  empty-artifact negative control, all current scenarios, and
  `agents-md-mirror` `default`/`no-symlink`. Offline `task live:preflight`
  printed `preflight: OK`.
- 2026-12-18, 2.1–2.2: `scripts/live_compare.py` (412 lines, stdlib only,
  read-only) implements manifest identity checks (identical scenario/repeat-id
  key sets, one declared variant per condition matching every report, report
  schema/scenario/variant checks), per-scenario deltas, exact two-sided McNemar
  for single-seed binary outcomes (omitted for repeated seeds), scenario-cluster
  percentile bootstrap CI, A/A check via `--aa` or identical inputs, and
  descriptive notes with the 5+5 underpowered warning. `task live:compare` was
  added to `taskfile.yml` next to the other manual live tasks and is absent from
  `gate-registry.json`. `tests/test_live_compare.py` passed (8 tests): A/A delta
  0 with p=1 and CI [0,0], repeated-seed clustering, known McNemar values,
  mismatched run sets/variants/scenarios refused, CLI JSON output and refusal.
  Bilingual live-runs docs document the manifest shape and command.
- 2026-12-18, 3.1–3.2: bilingual `docs/how-to/portable-skills.md` +
  `docs/ru/how-to/portable-skills.md` and `docs/how-to/live-runs-ccr.md` +
  `docs/ru/how-to/live-runs-ccr.md` record M (quoted mechanism) versus G
  (held-out assertion effect), explicit null-result labeling, offline negative
  control for changed assertions, no LLM judge, descriptive-only statistics,
  and unchanged archive gate policy; `tests/test_tooling_contracts.py` pins the
  methodology and read-only task surface. `tests/test_live_runner.py` adds
  `test_assertions_reject_an_empty_bad_artifact`. `task locale:check` checked 54
  pairs (source and built); `task docs:check` and markdownlint passed.
- 2026-12-18, 4.1: focused pytest (`tests/test_live_runner.py`,
  `tests/test_live_compare.py`, `tests/test_tooling_contracts.py`) 49 passed;
  ruff check/format and focused mypy clean; `task gates:check` 18 specs and 1
  change passed; `task generate:check` green (361 materializations, 43
  archives, verdict ok); `task check:core` exit 0 (gates:check, skills:lint,
  skills:build, version:check, lint, typecheck, locale:check, docs:check,
  site:build, site:test, distribution:build, skills:check, eval:check 289/289,
  secrets:scan no leaks). `task python:test` was also run: 8 failed, 967 passed,
  14 errors, 557 subtests passed. The failures are the known environment-only
  class: dev-env guard errors `RuntimeError: refuse to run the stand from a
  secondary worktree (/home/kisev/Projects/Github/kisev/skills.worktrees/dev)`
  in `tests/test_dev_environment.py`, and umask/private-directory failures
  `StateArtifactError: state directory is not private` in
  `tests/test_handoff.py`, `tests/test_memomatic_inbox.py`,
  `tests/test_people_runtime.py`, and `tests/test_state_artifacts.py`
  (8 failed / 14 errors reported verbatim in
  `/tmp/opencode/agentopt-pilots-python-test.log`); not fixed.
  `task format` was run and out-of-scope formatter-only changes were reverted;
  only change files remain modified.
- 2026-12-18, 4.2: `openspec validate agentopt-pilots --strict` and
  `openspec validate --changes --strict` pass (1 change valid); verify report
  `/tmp/opencode/agentopt-pilots/verify-report.md` ends "All checks passed.
  Ready for archive." with 0 findings, 0 warnings, 0 suggestions; archive
  command run after this note.

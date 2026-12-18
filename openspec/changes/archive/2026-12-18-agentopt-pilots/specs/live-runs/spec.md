# Spec Delta

## ADDED Requirements

### Requirement: Assertion definitions are validated offline before a model call

The live runner SHALL validate every assertion definition while loading a
scenario, before any model call: JSON shape, known type, required fields,
non-empty strings, `flags` limited to `i`, regex compilation with evaluation
flags, safe relative fixture paths, and fixture existence only for
`hash_unchanged`. It SHALL preserve variant shapes, add no assertion types,
change no evaluation semantics, and name the scenario, variant, assertion
index, type, and repair in errors.

#### Scenario: Malformed regex is refused

- **WHEN** an assertion with `output_mentions`, `file_matches`, or
  `file_not_matches` has a pattern that does not compile
- **THEN** preflight and scenario loading fail with an instructive error naming
  the scenario, variant, assertion index, and invalid regular expression

#### Scenario: Unknown type or missing required field is refused

- **WHEN** an assertion names an unknown type, lacks a required field such as
  `pattern` or `sibling`, or carries an unsupported flag
- **THEN** preflight and scenario loading fail before any model call with a
  message naming the known types or the missing field

#### Scenario: Runtime-created paths stay valid

- **WHEN** an assertion references a fixture path that does not exist yet
  because the agent creates it during the run
- **THEN** validation accepts it unless the type is `hash_unchanged`, which
  requires an existing fixture file

#### Scenario: Variant shape is preserved

- **WHEN** `agents-md-mirror` declares `default` and `no-symlink` variants with
  distinct assertion files
- **THEN** validation accepts both variants and does not require a
  `no-guidance` variant

### Requirement: Descriptive paired A/B report over recorded live runs

The repository SHALL provide read-only, standard-library-only
`scripts/live_compare.py` (`task live:compare`, not a gate) over paired live-run
manifest reports. It SHALL enforce identical scenario/repeat-id sets and
declared variants, refusing mismatches, printing descriptive JSON: per-scenario
deltas, exact McNemar for single-seed outcomes, a scenario-clustered bootstrap
interval, an A/A check, and underpowered notes. It SHALL NOT call models, edit
reports, add dependencies, or enter gates.

#### Scenario: A/A identity check

- **WHEN** the helper compares a condition with itself via `--aa` or identical
  condition inputs
- **THEN** the report has delta 0, a McNemar p-value of 1 when applicable, a
  bootstrap interval containing 0, and a passing A/A check

#### Scenario: Mismatched sets are refused

- **WHEN** the two conditions have different scenario/repeat-id key sets, or a
  report's scenario or variant does not match its key and declared variant
- **THEN** the helper exits non-zero with an instructive error and no report

#### Scenario: Repeated seeds cluster by scenario

- **WHEN** a scenario has multiple reported repeats per condition
- **THEN** the scenario averages its seeds for the delta, the bootstrap
  resamples scenario clusters, and exact McNemar is omitted with a reason

#### Scenario: Task surface stays read-only

- **WHEN** the task graph and gate registry are inspected
- **THEN** `task live:compare` runs `scripts/live_compare.py` and is absent from
  `gate-registry.json` and the blocking gates

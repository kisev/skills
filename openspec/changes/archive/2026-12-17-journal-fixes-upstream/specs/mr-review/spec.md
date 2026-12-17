# Spec Delta

## Purpose

Close the reviewmatic defects the journal recorded: text corrupted by
redaction, a background built from a malformed input, OCR findings without a
diff position, and an environment check that names another binary than the one
that runs.

## ADDED Requirements

### Requirement: Background input is strict

`reviewmatic background` SHALL refuse a document whose top-level keys are not exactly `task` and `sections`, whose `task` keys are not `goal`, `acceptance_criteria`, `constraints`, and `open_questions`, or whose `task.goal` is empty, naming the expected keys, and `references/run-path.md` SHALL document the accepted shape.

#### Scenario: Keys at the top level

- **WHEN** the document carries `goal`, `acceptance_criteria`, and `context` at the top level
- **THEN** the command fails, names the two expected top-level keys, and writes no background file

#### Scenario: Correct shape

- **WHEN** the document carries `task` and `sections` only
- **THEN** the background is written with every included section listed

### Requirement: Redaction preserves ordinary text

Redaction SHALL leave a key that merely contains a secret word as a prefix (`tokenBudget: 512`) and boolean or null values untouched, SHALL keep the original separator between key and value, and SHALL still redact a camelCase key that ends with `token`, `password`, or `secret` when its value is not a boolean or null.

#### Scenario: Kubernetes field

- **WHEN** a changed file contains `automountServiceAccountToken: true`
- **THEN** the collected text keeps the line unchanged

#### Scenario: Separator kept

- **WHEN** the text contains `password: hunter2` and `DB_PASSWORD=hunter2`
- **THEN** the results are `password: [REDACTED]` and `DB_PASSWORD=[REDACTED]`

#### Scenario: CamelCase secret key

- **WHEN** the text contains `accessToken: ghp_example`
- **THEN** the value is redacted

### Requirement: OCR findings carry diff positions

An OCR finding SHALL be normalized into the draft position fields (`old_path`, `new_path`, `old_line`, `new_line`) together with its side; a position that the head diff does not contain SHALL be marked `unpositioned` instead of carrying empty paths.

#### Scenario: Added-line finding

- **WHEN** an OCR finding names a path and a line range that exists as added lines in the head diff
- **THEN** the draft position carries `new_path`, `new_line`, and side `added`

#### Scenario: Removed-line finding

- **WHEN** the finding names a line that exists only on the removed side
- **THEN** the draft position carries `old_path`, `old_line`, and side `removed`

#### Scenario: Line absent from the diff

- **WHEN** the line does not exist in the head diff
- **THEN** the finding is marked `unpositioned` and produces a general draft note

### Requirement: The environment check validates the launched binary

The environment check SHALL report the version of the `ocr` executable that the run will launch, and an unknown provider validation SHALL be reported without an empty entry.

#### Scenario: Two installations

- **WHEN** two `ocr` binaries are installed and only one resolves on the run path
- **THEN** the check and the run report the same path and version

#### Scenario: No provider argument

- **WHEN** a run goes without `--provider`
- **THEN** `provider_validation.unknown` is an empty list

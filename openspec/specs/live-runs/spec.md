# live-runs Specification

## Purpose

The synthetic live-run system (verification speed 2): one command turns a
versioned scenario into a real-model run in an isolated fixture, with a
pinned eval profile, engine adapters, and a verdict backed by transcript
evidence.

## Requirements

### Requirement: Pinned eval profile

Live runs MUST use a profile fixed in a versioned config file — engine,
engine profile, and budgets. The model is never pinned in the repository:
it is chosen entirely inside the host-side engine profile. The runner never
discovers or guesses a provider; a missing or unresolvable profile is a
loud instructive error, never a fallback to whatever happens to resolve.

#### Scenario: Running with the pinned profile

- **WHEN** a scenario is executed
- **THEN** the engine and engine profile come from the profile file and
  are named in the report, while the model stays a concern of the
  host-side engine profile

#### Scenario: Profile missing or broken

- **WHEN** the profile file is absent or its engine does not respond
- **THEN** the run stops with an instructive error pointing at the setup
  guide instead of substituting another provider

### Requirement: The engine is ccr behind a documented setup

The initial engine is ccr (claude-code-router), an external CLI dependency.
The repository MUST document how to install ccr and configure the dedicated
test profile on the host; credentials stay on the host and never enter the
repository.

#### Scenario: New contributor setup

- **WHEN** a contributor follows the ccr how-to guide
- **THEN** the profile preflight check passes and scenarios run

### Requirement: Engine adapters

The runner MUST talk to engines through a small adapter — start, parse, and a
preflight — over one subprocess pattern. Continue and cleanup slots are added
when a host actually requires them. Adding an engine means adding an adapter
and its host-side profile name; scenarios do not change, and every profile
keeps the same keys.

#### Scenario: New engine

- **WHEN** support for another agent CLI is added
- **THEN** only a new adapter is registered and existing scenarios run unchanged

#### Scenario: Host-side profile name

- **WHEN** a profile declares its host-side engine profile
- **THEN** the adapter receives that name and the report records it, without a repository-pinned model

### Requirement: Isolation contract

Each run MUST execute in an isolated empty workdir containing only the
fixture, with the engine's real HOME available for authentication and a
positive environment allowlist (allowlisted names only) so no credential can
ride along under any name. Nothing outside the fixture workdir is modified.

#### Scenario: Writes stay in the fixture

- **WHEN** a scenario session writes files
- **THEN** every change is inside the fixture workdir

#### Scenario: Credentials cannot ride along

- **WHEN** the engine subprocess environment is built
- **THEN** it contains only allowlisted names, so an arbitrarily named token
  is absent by construction

#### Scenario: Scoped permissions

- **WHEN** the engine subprocess is launched
- **THEN** file edits are auto-accepted inside the staged workdir and every
  wider tool grant is declared by the scenario, never granted blanket by
  the adapter

### Requirement: Scenarios are versioned artifacts

A scenario MUST be a directory in the repository: a fixture repository, a
prompt, and assertions. Creating a scenario adds a directory, not code.

#### Scenario: New scenario

- **WHEN** a skill's behavior change needs a live check
- **THEN** the author adds a scenario directory and runs it by name

### Requirement: One command end to end

A single task MUST execute a scenario end to end: load the profile, stage
the fixture, run the engine, evaluate assertions, and emit a report with a
verdict and transcript evidence.

#### Scenario: Fresh checkout

- **WHEN** a contributor with the ccr profile configured runs the task for
  a scenario by name
- **THEN** it finishes with a verdict and an evidence path, with no manual
  environment plumbing

### Requirement: Integration with the three-speed model

Live runs MUST be triggered per the verification model: one run on a
material behavior change, a full scenario sweep before a release, and
mechanically reproducible failures MUST sediment as speed-1 regressions.

#### Scenario: Material change

- **WHEN** a skill's behavior changes materially
- **THEN** its scenario runs once as part of the change

#### Scenario: Failure sediments

- **WHEN** a scenario failure is mechanically reproducible
- **THEN** a speed-1 regression check captures it before the change closes

### Requirement: Budgets and reporting

Every run MUST operate under explicit budgets (timeout, cost where
measurable) and produce a verdict plus redacted transcript evidence stored
outside Git.

#### Scenario: Timeout

- **WHEN** a run exceeds its timeout budget
- **THEN** it is reported as a timeout with partial evidence, not left
  hanging

### Requirement: Selectable engine profiles

The runner MUST accept an explicit profile file with the same schema as the
default `evals/live/profile.json`; the default remains the ccr profile, and a
missing or invalid profile MUST stop with an instructive error.

#### Scenario: Selecting a host profile

- **WHEN** a caller passes a profile file for another host
- **THEN** the run uses that profile's engine, host-side profile name, and budgets

#### Scenario: Missing selected profile

- **WHEN** the selected profile file is absent or malformed
- **THEN** the run stops with the exact path and repair guidance instead of falling back to the default

### Requirement: Cross-host scenario runs

The runner MUST be able to execute the same versioned scenario through the ccr,
opencode, and codex adapters, MUST name the host and engine profile in the
report, and MUST block with the missing CLI instead of substituting another
host.

#### Scenario: Same scenario on another host

- **WHEN** the same scenario is run with an opencode or codex profile
- **THEN** the scenario, fixture, prompt, and assertions are unchanged and the report names the host

#### Scenario: Missing host CLI

- **WHEN** the selected host CLI is not installed
- **THEN** preflight reports the exact missing executable and the run does not start

#### Scenario: Cross-host evidence

- **WHEN** a cross-host run finishes
- **THEN** the report records the host, engine profile, verdict, and redacted transcript outside Git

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

# Spec Delta

## ADDED Requirements

### Requirement: Behavior-change evidence separates mechanism from effect

Pressure and acceptance evidence SHALL record `M` (mechanism applied, quoted
from the transcript) separately from `G` (held-out assertion effect with counts
and delta), label both-sides-pass outcomes an explicit null result, and check
every new or changed assertion offline against a deliberately bad artifact
before live runs. It SHALL NOT introduce an LLM judge and SHALL NOT change the
OpenSpec archive gate policy.

#### Scenario: Mechanism recorded separately from effect

- **WHEN** a pressure or acceptance report records a behavior-change outcome
- **THEN** it states whether the intended mechanism appeared in the transcript
  with a quote, and separately reports the held-out assertion counts and delta

#### Scenario: Both sides pass is a null result

- **WHEN** guided and control runs both pass the assertions
- **THEN** the evidence labels the result an explicit null result, not a
  demonstrated effect

#### Scenario: Changed assertion has an offline negative control

- **WHEN** an assertion is added or changed
- **THEN** an offline check evaluates it against a deliberately bad or empty
  artifact and confirms it fails before any live run

#### Scenario: No LLM judge and unchanged archive policy

- **WHEN** the behavior-change methodology is applied
- **THEN** no LLM judge replaces the recorded observations and OpenSpec
  archiving still requires clean strict validation and a verify report with no
  findings or suggestions

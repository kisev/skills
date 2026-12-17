# project-charter Specification

## Purpose

The canonical generalization layer of the project: mission, target users,
non-negotiable principles, and the capability map that every other spec
builds on. This is the single place that answers what the project is, who it
serves, and what it stands for, without requiring a tour of per-capability
specs.

## Requirements

### Requirement: The project maintains a charter

The repository SHALL maintain a charter that states the mission, the target
users, and the non-negotiable working principles of the project.

#### Scenario: Reading the foundation

- **WHEN** a reader opens the charter
- **THEN** they learn what the project is, who it serves, and which
  principles govern every capability, without opening any other spec

### Requirement: The charter states the mission and audience

The charter SHALL record that this is a personal-first project that grows
from the owner's real needs, is public from the start for users with the
same needs, and consciously trades simplicity for universality.

#### Scenario: Newcomer asks what this project is

- **WHEN** someone asks what the project is and who it is for
- **THEN** the charter answers in one place, including the deliberate
  simplicity-versus-universality trade-off

### Requirement: The charter tracks the capability map

The charter SHALL stay current with the project's capability map: every
published capability is reflected in it (the foundation capabilities and the
per-component capability specs under `openspec/specs/`), and every component
verdict (core, rework, deferred, deleted) is recorded there.

#### Scenario: Capability archived

- **WHEN** a change that adds or removes a capability is archived
- **THEN** the charter's capability map reflects it afterwards

#### Scenario: Reading the capability map

- **WHEN** a reader asks what capabilities this project publishes
- **THEN** the charter lists the foundation capabilities (project-charter,
  skill-model, verification-model, distribution, spec-driven-development,
  stack) and indexes the per-component capability specs under
  `openspec/specs/`

#### Scenario: Asking what is core

- **WHEN** someone asks which components form the current core set
- **THEN** the charter lists them with their status

### Requirement: The charter states the non-negotiable working principles

The charter SHALL state the owner-as-architect working model, spec-driven
development with OpenSpec, Diataxis documentation, guidance-style skill texts
with strictness in runtimes, the 80/20 cost-benefit rule, `inspired-by`
attribution, and self-sufficient uniform components with dependencies allowed
only inside declared families.

#### Scenario: Newcomer asks how decisions are made

- **WHEN** a newcomer reads the charter for the project's working rules
- **THEN** the charter states that agents are the team under the owner's
  direction, that mechanics live in runtimes while skills carry guidance, and
  that every mechanism must justify its cost

### Requirement: The charter records the capability map and component verdicts

The charter SHALL record the capability map and the current component verdicts:
the confirmed core set, named reworks, kept-with-details-deferred components,
strongly reworked components, deferred/undecided components, and deleted
components.

#### Scenario: Asking which components are core

- **WHEN** someone asks which components form the current core set
- **THEN** the charter lists the confirmed core skills: agents-md, askme,
  briefing, mr-review, commit-msg, docs-prepare, docs-review, eli5, goal,
  handoff, humanize, mattermost, mattermost-triage, mr-prepare,
  release-prepare, and release-review

#### Scenario: Asking about deferred or deleted components

- **WHEN** someone asks about a component outside the core set
- **THEN** the charter states that tdd, debugging, verification,
  code-simplify, code-explain, and ast-grep are kept with details deferred,
  that spec-manage is reworked into the OpenSpec companion family, that the
  applications are reworked under their own changes, and that
  slides-prompts-prepare is deleted

#### Scenario: Asking which skills are hubs

- **WHEN** the capability map names hubs among the skill families
- **THEN** humanize, team-people, team-retro, and mattermost are recorded as
  hubs

### Requirement: The project stays a monorepo

The project SHALL remain a single repository; splitting into separate
repositories is a deliberate future decision, not an assumed one, and is
taken only when the shape has stabilized.

#### Scenario: Cross-cutting change

- **WHEN** a change touches skills, applications, and infrastructure
  together
- **THEN** it is executed inside the one repository without
  package-boundary ceremony

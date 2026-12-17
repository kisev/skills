# Design

## Context

The renegotiation was conducted from first principles (October 2026) over
the whole project: implemented components, the TODO decision log, and the
RESEARCH corpus. It produced a treaty that this design records. The current
implementation is treated as a reference, not a gold standard: nothing is
kept merely because it exists.

Constraints that shape the approach: the owner is the primary user and the
project is public from the start; the repository is a monorepo by choice;
three agent hosts must be supported; the Agent Skills open standard already
covers skill packaging, and OpenSpec already covers spec-driven development,
so this project stops duplicating both.

## Goals / Non-Goals

**Goals:**

- Record the renegotiated treaty with its rationale in one authoritative
  place.
- Define the foundation capabilities (charter, skill model, verification,
  distribution, spec process, stack) precisely enough to guide every
  follow-up clarification.
- Fix the structural defects found during the audit: non-self-sufficient
  sources, build artifacts in trees, undeclared families, orphan relations.

**Non-Goals:**

- Exhaustive per-component specifications — produced by the clarification
  waves tracked in tasks.md and in the `clarify-*` placeholder changes.
- The agent-platform ambitions from the research corpus (orchestration,
  approvals protocol, sandboxing, multi-project UI) — they remain research
  input, not a commitment; mechanics may be absorbed into tools later.
- Splitting the repository.

## Decisions

### D1. Identity: personal-first, public from the start

The project is a set of AI/LLM instruments growing from the owner's real
needs, published immediately for users with the same needs. Universality is
consciously preferred over simplicity. Alternative (private tool, publish
later) rejected: publishing is part of the point, not a later stage.

### D2. Working principles (the charter's non-negotiables)

The owner is the architect and manager; agents are the team and personal
assistants. Mutual understanding without micro-coordination. Spec-driven
development (OpenSpec) and Diataxis documentation everywhere, including in
projects built with these tools. Skill texts are guidance, never programming
languages — strictness lives in runtimes. 80/20 over perfectionism; benefit
now; a tool must beat doing it by hand. Inspiration is credited via
`inspired-by`, which doubles as a channel for tracking upstream changes.
Components are uniform and self-sufficient; skills complement each other
without coupling; families are the only place dependencies are allowed.

### D3. Skill and command model follows the hosts

A skill is knowledge and ability the agent invokes contextually; a command
is a human entry point; commands are optional per skill. The definitions
come from the Agent Skills standard and Codex/Claude/OpenCode documentation,
not from this project. The previous rule "commands are thin stubs" is
cancelled: all three hosts expose the same primitives. `agentomatic` stops
being "the OpenCode integration" and becomes one of three host adapters.

### D4. Verification: three speeds

Fast programmatic checks on every change; one trigger-based synthetic live
run on material behavior changes; organic real-task usage with no
obligations. The per-edit pressure rule (>= 5 subagent repeats) is
cancelled. Every existing gate/preflight mechanism must justify itself
against 80/20 or shrink. Alternative (per-class bars only) deferred: bars
may emerge later from the three-speed model in practice.

### D5. Distribution: one Python installer-configurator

The Python installer-configurator (named `skillmate` in the executed
component change because the PyPI name `agentomatic` was taken) has a
host-adapter registry modeled on OpenSpec's command-generation architecture
(one content model, \~50-line adapters).
Existing strengths are kept: preview, confirmation digest, ownership
manifests, drift preservation. The external `skills` CLI and the Pages
channel stop being the primary path. Alternative (stay on the external CLI)
rejected by the owner: scattered setup tools are inconsistent and
inconvenient.

### D6. Specifications: OpenSpec only, plus a companion layer

The in-house spec system (arc42 views, REQ-\*/ADR, `spec-manage`) is
retired. OpenSpec is the only spec system here and the recommended practice
elsewhere. The gap the owner hit — OpenSpec is capability-granular and lacks
a canonical generalization — is filled by this project's reworked spec
skills: they build and maintain the overview layer (mission, principles,
capability map, cross-cutting decisions) on top of per-capability specs.

### D7. Stack: Python everywhere except open questions

Runtime logic and standalone apps are Python with declared dependencies
(`skillmate`, `reviewmatic`, `shopmatic`; `taskmatic` and `memomatic` ports
happen in their own component changes). Stdlib-only remains the rule for
scripts inside portable archives. The documentation site is the build-only
Astro exception recorded in D11.

### D8. Component verdicts

Core set (confirmed, frequently used): agents-md, askme, briefing,
code-review (simplify — heavy, complex, slow), commit-msg, docs-prepare,
docs-review, eli5, goal, handoff, humanize (hub), mattermost (weight
hygiene), mattermost-triage (weight hygiene), mr-prepare, release-prepare,
release-review. Deleted: slides-prompts-prepare. Reworked strongly:
spec-manage (into OpenSpec companions). Kept with details deferred: tdd,
debugging, verification, code-simplify, code-explain (script broken in
checkout), ast-grep (broken in checkout — needs repair decision).
Undecided components stay deferred until work on them starts.
Cross-cutting known defects to fix: `__pycache__`
in authored trees (mattermost, mattermost-triage, release-prepare, handoff),
stale `.build` copies, sprint-close's undeclared collector dependency,
jq/sha256sum missing from declared requirements.

### D9. Families become explicit

`shared/skill-relations.json` gains a family concept; the de-facto families
(work-item, team, mattermost) are declared, and dependencies are only legal
inside families. Hub status (humanize, team-people, team-retiro, mattermost)
is tracked as a fact in the charter's capability map.

### D10. OpenSpec change structure for this renegotiation

One foundation change (this one) holds the treaty and the cross-cutting
capabilities. A component — every skill and every application — gets its
own change when work on it starts; that change carries its verdict, its
dossier facts, and its open questions; decided components record their
decisions, undecided components record deferral and nothing else. Each
component change drafts the
exhaustive specification of its component when picked up. This is a
deliberate rolling wave: capture now, refine by priority, implement by
component.

## Risks / Trade-offs

- \[Three-speed verification lets regressions through between sweeps] →
  failures found by speeds 2/3 must sediment into speed 1 regressions; that
  rule is the counterweight.
- \[agentomatic rewrite in Python is a large migration] → its safety model
  (preview, digests, ownership) is re-implemented first and tested against
  the current behavior before the TS version is retired.
- \[Legacy specs/ migration loses history] → migrate content, not structure;
  still-valuable ADR/REQ text is distilled into the charter and capability
  specs; the legacy tree stays in git history.
- \[Host semantics drift (three vendors evolve fast)] → the skill-model spec
  pins to the standard and documented semantics; adapter tests per host
  catch drift in speed 1.

## Migration Plan

1. Foundation wave: charter spec, skill-model contract, verification-model
   rewrite of gates and repository rules, family declarations.
2. `agentomatic` Python rewrite with the adapter registry; retire the TS
   implementation only after behavioral parity.
3. Component waves, one change per component opened when work on it starts.
4. Legacy `specs/` migration and removal of `slides-prompts-prepare`.
   Rollback: each wave is a separately archivable change; the legacy tree is
   removed only after migration is verified.

## Open Questions

- The final form of the memory tooling (`memomatic` idea confirmed, current
  form uncertain).
- The Ozon blocker in `shopmatic` (anti-bot on datacenter IPs; residential
  retry pending).
- Whether per-class quality bars will crystallize on top of the three-speed
  model.

## Resolved Decisions (clarification wave)

### D11. Documentation site fate: keep the Astro site as a build-only surface

The documentation site (`apps/docs-site`) stays as the static public
documentation surface composed into the GitHub Pages root beside the
installer channels. It is a build-only presentation layer, not a runtime,
so it is the deliberate exception to D7's Python rule: `apps/docs-site`
keeps its Astro stack and its own lockfile. Evidence: `apps/docs-site`
builds in `check:core`, `task release:prepare` and `task dev:prepare`
compose `apps/docs-site/dist`, and `tests/test_site_contract.py` pins its
content contracts. Any future stack change or site redesign is a
docs-site component change; no rewrite is opened here.

### D12. Release and publication machinery target shape (80/20 audit)

Verdicts per mechanism, with the repo evidence:

| Mechanism | Evidence | Verdict |
| - | - | - |
| Stable tag channel (`publish.yml`, `release:prepare`, Pages root, PyPI skillmate, GitHub Release) | `publish.yml`, `check_release.py`, release contract tests | Keep: provenance and safety are the product boundary |
| Dev channel (`dev:await-ci`, `dev:prepare`, Pages `/dev`, PyPI prerelease) | `publish.yml`, `await_ci_success.py`, `dev_prepare` tests | Keep: opt-in snapshots without moving stable; no npm dev dist-tag (removed with agentomatic) |
| Pages composition of stable root plus `/dev` | `compose_pages_site.py`, `test_site_contract.py` | Keep: one deployment cannot erase the other channel |
| Prerelease/precondition gate (`release:prepare` depends on `pre-push`) | `taskfile.yml` | Keep: one full gate on the tagged commit |
| Manual duplicate preflight `release:preflight` | no workflow, skill or script caller | Remove in the audit change: it duplicates `release:prepare` minus the published pin; `release:check` and `release:prepare` cover the local and tag checks |
| Local alignment check `release:check` | `project-release` pre-tag step | Keep |
| Published artifact verification (`release:pages:verify`, `dev:pages:verify`, `verify_distribution_url.py`) | `publish.yml` | Keep: verifies deployed bytes before GitHub Release |
| `release:github`, `release:channel` | `publish.yml` | Keep: channel-aware GitHub Release creation |

The target shape is two channels (stable tag and dev snapshot), both encoded
in one Pages composition, with dev deriving its version from run number and
revision and never touching stable. `release:preflight` is removed as the
duplicate preflight; no release-time npm dev tag exists.

### D13. Materialization redesign: self-sufficient authored sources

Authored skill trees become self-sufficient: every file a skill references
(resources, shared references, runtimes, environment checker, portable
runtime packages) lives in `skills/<name>/` in the checkout. `shared/references/`
stays the single canon for reused material and `shared/manifest.json` keeps
mapping canon files to their destinations, but the destinations are committed
authored copies rather than build-only outputs. `task generate` synchronizes
the canon into the authored trees; `task generate:check`/`task skills:build`
verify byte and mode parity and fail on drift. The build no longer copies
shared files into `.build/skills`; it only copies the self-sufficient tree,
renames `SKILL.source.md` to `SKILL.md`, stamps the source URL, and injects
the related-skills section. Bytecode caches and editor/build leftovers are
rejected from `skills/` by a checked scan. Release-only artifacts such as
`references/requirements.json` stay distribution pieces; authored skill
scripts (`ast-grep/scripts/ast_grep.py`, `code-explain/scripts/walkthrough.py`
and the other portable runners) import their committed
`scripts/portable_runtime/` and run from a plain checkout without any build
step.

### D14. AGENTS.md revision plan for the new treaty

Rules this change invalidates and their replacements:

- **Per-edit pressure rule** (`Verify skill-text changes with subagent
  pressure scenarios ... at least five repeats per side`) — removed and
  replaced by the three-speed verification rule: speed 1 automatic, speed 2
  trigger-based `task live:run` on material behavior/routing changes, speed 3
  organic without obligations, full catalog sweep before a release.
- **Contract-test wiring** — keep the repo contract rule, point at
  `apps/reviewmatic/tests/test_skill_contract.py` and `openspec/specs/`
  instead of the legacy `specs/` tree.
- **Spec routing** — replace legacy `specs/` mentions with OpenSpec as the
  single spec system and `openspec/changes/` for new requirements.
- **Materialization rule** — replace "Never edit generated `.build` copies"
  wording with the new manifest rule: edit `shared/references/` and
  `shared/manifest.json`, run `task generate` to synchronize authored skill
  trees, never hand-edit synchronized destinations or `.build`.
- **Legacy spec tree rule** — remove references to `specs/` as a maintained
  tree; the legacy tree is deleted.
- **Verification mechanism rule** — add the 80/20 audit requirement: every
  mechanism must justify its cost or shrink.
- **Keep unchanged**: branch policy, release alignment and confirmation,
  signed commits, no skipped hooks, portable archive independence, schema
  validation, live-runs isolation, secret hygiene, architecture/formatting
  rules.

### D15. Legacy `specs/` migration inventory

Mapping of still-valuable legacy content to its destination; everything else
is stale history and survives only in Git history.

| Legacy content | Value | Destination |
| - | - | - |
| `architecture/01-introduction-and-goals`, `03-context-and-scope`, `04-solution-strategy` | Mission, stakeholders, deduplicated source/build strategy, safety model | `project-charter` delta (mission, principles, capability map) and `skill-model`/`distribution`/`verification-model` deltas |
| `architecture/05-building-block-view` | Component boundaries and build/distribution ownership | `project-charter` capability map; `docs/architecture.md`; `stack` delta |
| `architecture/06-runtime-view` | Workflows and runtime behavior of active capabilities | Existing per-component OpenSpec specs (`askme`, `mr-review`, `task-prepare`, `skills` capabilities) and component waves; no new legacy requirement IDs |
| `architecture/07-deployment-view` | Deployment/publication/CI and local stacks | `distribution`, `verification-model`, `stack` deltas; `docs/verification.md` |
| `architecture/08-crosscutting-concepts/*` | Interaction, evidence, errors, security, state, build/compatibility invariants | `skill-model`, `verification-model`, `stack` deltas; shared references remain implemented canon |
| `architecture/09-architecture-decisions/0004,0005,0011,0014,0018,0020,0021,0022` | Accepted architectural decisions still reflected by code | Distilled into this change's `design.md` decisions (D4, D5, D7, D11, D12), `distribution`/`verification-model` specs, and follow-up component changes where their component is reworked |
| `architecture/09-architecture-decisions/0001-0003,0006,0007,0010,0012,0013,0015-0017` | Superseded/historical or components not yet reworked | Historical record in Git; not migrated as live requirements |
| `architecture/10-quality-requirements`, `11-risks-and-technical-debt`, `12-glossary` | Non-functional expectations, risks, vocabulary | `verification-model` (quality triggers), this design's Risks, and `project-charter` capability map/glossary terms where used |
| `requirements/functional`, `interfaces`, `quality`, `constraints` | Active contracts duplicated from older component specs | Active behavior owned by existing per-component OpenSpec specs and the six foundation deltas; stale agentomatic/OpenCode/doit requirements dropped |
| `capabilities/skills/*`, `commands/*`, `plugins/*`, `agents/*`, `package-tools/*` | Component inventories and router details | Retired components dropped; active skills get exhaustive specs in their own component changes; `slides-prompts-prepare` deleted in this change |
| `capabilities/applications/{memomatic,shopmatic}` | Application intent | Deferred component waves (proposal verdicts) |

The legacy tree is removed only after this inventory, its links in docs are
repointed to OpenSpec, and `docs:check` no longer validates `specs/`.

### D16. Verification mechanisms audit (80/20)

| Mechanism | Cost evidence | Verdict |
| - | - | - |
| `skills:lint` (canon + relation contract) | seconds; source-only | Keep; now also checks families/dependency boundary |
| `version:check` | sub-second | Keep |
| `lint` (yaml/toml/markdown/shell/editorconfig/github/lefthook/json/jsts/python) | fast; pre-commit subset already runs | Keep |
| `typecheck` (tsc + mypy) | fast | Keep |
| `secrets:scan` | fast | Keep |
| `docs:check` | fast; legacy `spec_validate --path specs` was a duplicate of OpenSpec validation | Simplify: drop the `specs/` validator call with the legacy tree |
| `site:build` / `site:test` | fast; site is part of Pages | Keep |
| `dependency:audit` | fast, but only dependency inputs can change its result | Simplify: move from core to a scoped layer (`pyproject.toml`, lockfiles, npm manifests, audit script); CI still runs it on every revision |
| `distribution:build` / `distribution:check` | fast; byte reproducibility | Keep |
| `locale:check` | fast | Keep |
| `skills:check` | seconds; frontmatter/description/agentskills validators | Keep |
| `eval:check` | fast; hostless corpus contract | Keep |
| `python:test` | scoped; main contract suite | Keep |
| `package:check`, `reviewmatic:*`, `shopmatic:check`, `skillmate:check` | scoped per stack | Keep |
| `gates:check` | fast drift check + OpenSpec validation | Keep |
| Pre-push scoped hook + `task check:core` | mirrors CI; no duplicate full suite | Keep |
| `release:preflight` | no caller; duplicates `release:prepare` minus published pin | Remove |
| `release:verify` / `release:verify:published` / `release:prepare` | one full gate per tag publication | Keep |
| Live pressure rule (>= 5 repeats per wording edit) | expensive, triggered on prose | Remove; replace with trigger-based one-run speed 2 and release sweep |
| `live:run` and new `live:sweep` | opt-in, isolated, no credentials in gates | Keep / add release sweep task |
| `task acceptance` umbrella | opt-in outside every gate | Keep as optional speed-2/3 harness |
| `gates:bench` | manual measurement, not a gate | Keep |
| Missed-defect registry and contract tests | speed-1 regressions | Keep |

Applied in this change: removed the per-edit pressure rule from `AGENTS.md`
and its docs, removed the duplicate `release:preflight` task, removed the
legacy `spec_validate` call from `docs:check`, added `task live:sweep` for the
release-time catalog sweep, added the relation-family check to
`skills:lint`, and rescoped `dependency:audit` from core to dependency inputs.

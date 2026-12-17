# Tasks

## 1. Clarify cross-cutting decisions

- [x] 1.1 Resolve the docs-site fate (stack and future) — verification: the
  decision is recorded in this change's design or in a tracked follow-up
  change
- [x] 1.2 Define the release/publication machinery target shape after the
  80/20 audit (dual channels, Pages, dev tag, preflights) — verification: an
  audit table with keep/simplify/remove verdicts per mechanism is committed
- [x] 1.3 Design the materialization redesign for self-sufficient sources
  (no build-time-only references; no build artifacts in trees) —
  verification: design recorded; the affected scripts (ast-grep,
  code-explain) run from a plain checkout
- [x] 1.4 Plan the AGENTS.md revision to the new treaty — verification: a
  revision list covering every repository rule this change invalidates
  (pressure rule, contract-test wiring, spec routing)
- [x] 1.5 Inventory the legacy `specs/` tree for migration — verification:
  an inventory mapping each still-valuable piece to its destination
  (charter, capability specs, decisions)

## 2. Foundation contracts

- [x] 2.1 Keep the charter delta complete and current (mission, principles,
  capability map with component verdicts) so archiving produces the full
  main spec — verification: `openspec show project-charter --type spec`
  answers identity, principles, and verdicts in one read
- [x] 2.2 Declare skill families (work-item, team, mattermost) in
  shared/skill-relations.json and add a check that dependencies exist only
  inside families — verification: the check fails on a planted cross-family
  dependency
- [x] 2.3 Rewrite verification rules to the three-speed model: remove the
  per-edit pressure rule from AGENTS.md, rescope the gate registry, add the
  release-time catalog sweep — verification: no repository rule demands
  repeated model runs per wording edit; speed-1 suite green in CI
- [x] 2.4 Audit every existing verification mechanism against 80/20 and
  record keep/simplify/remove verdicts — verification: the audit table is
  committed and the removals/simplifications are applied
- [x] 2.5 Remove build artifacts from authored trees (mattermost,
  mattermost-triage, release-prepare, handoff) and add a check that keeps
  them out — verification: a scan over skills/ finds no bytecode caches
- [x] 2.6 Implement the materialization redesign from 1.3 so authored
  sources are self-sufficient — verification: each affected skill's script
  runs from the authored tree without a build step

## 3. Cross-component migrations

- [x] 3.1 Delete slides-prompts-prepare (sources, docs, catalog, relations)
  — verification: no references remain; speed-1 checks green
- [x] 3.2 Migrate still-valuable legacy specs/ content into OpenSpec per the
  1.5 inventory and remove the legacy tree — verification: specs/ is gone
  and its valuable content is findable in openspec/

## Workflow follow-up

- The per-component backlog: each skill and application gets a change when
  work on it starts; each delivers its component's exhaustive specification
  and executes the decisions recorded in its proposal.
- After the component waves land, run the speed-2 release sweep over the
  whole catalog before archiving this change.
- Archiving this change syncs the six foundation specs into
  openspec/specs/.


## Verification notes

- 2026-12-18, 1.1–1.5: decisions and evidence recorded in `design.md`
  (D11 docs-site fate, D12 release/publication audit table, D13 materialization
  redesign, D14 AGENTS.md revision plan, D15 legacy `specs/` migration
  inventory). `release:preflight` removed per D12; the inventory maps every
  legacy area to charter/capability/decision or Git-history retention.
- 2026-12-18, 2.1: `project-charter` delta now states identity, mission,
  audience, non-negotiable principles, capability map, core/deferred/rework/
  deleted verdicts, hubs, and monorepo rule; `openspec validate
  renegotiate-foundation --strict` passes.
- 2026-12-18, 2.2: `shared/skill-relations.json` declares families
  `work-item`, `team`, `mattermost` and hubs; `scripts/check_skill_relations.py`
  runs in `task skills:lint`; `tests/test_skill_relations.py` plants a
  cross-family `uses` and `requires` and asserts both fail.
- 2026-12-18, 2.3: per-edit pressure rule removed from `AGENTS.md` and docs
  (portable-skills, live-runs, verification); three-speed rules recorded;
  `live:sweep` added for release-time catalog sweep and wired into
  `project-release`; `dependency:audit` rescoped from core to dependency
  inputs (`gate-registry.json`, rendered `lefthook.yml`); `task check:core`
  and `task gates:check` green.
- 2026-12-18, 2.4: verification mechanism audit table with keep/simplify/
  remove verdicts and applied changes recorded in `design.md` D16; duplicate
  `release:preflight` removed, legacy `spec_validate` call removed from
  `docs:check`, relation check added to `skills:lint`.
- 2026-12-18, 2.5: removed bytecode cache from `skills/mattermost-triage/tests`;
  `scripts/check_skill_canon.py` now scans authored `skills/` for
  `__pycache__`, `.pyc`/`.pyo`, `.DS_Store`, and nested cache/build dirs;
  regression test added; scan finds no caches.
- 2026-12-18, 2.6: `shared/manifest.json` destinations are synchronized into
  authored skill trees (361 copies) by `task generate --sync-sources`
  (`build_skills.py --sync-sources`), verified byte/mode parity by
  `check_sources`; build only copies the self-sufficient tree, renames
  `SKILL.source.md`, stamps source URL, injects relations. All portable
  runners execute `--capabilities` from the authored tree with
  `python3 -I -S -B` and no build step; `ast-grep` and `code-explain` verified
  from a plain checkout and pinned by a regression test.
- 2026-12-18, 3.1: `slides-prompts-prepare` removed from `skills/`, manifest,
  relations, catalog (EN/RU), evals corpus and public surfaces, acceptance
  probes, docs-site relation overlay, team runtime, changelog, and tests; no
  source/doc/catalog/relation references remain outside historical change
  records. `task eval:check` passed 289 scenarios; built inventory is 43 skills.
- 2026-12-18, 3.2: legacy `specs/` tree removed (`tests/test_specs_structure.py`
  asserts absence and OpenSpec presence); valuable content mapped in D15 and
  documented in the foundation deltas; doc contracts/links repointed to
  OpenSpec; `docs-prepare`/`docs-review` route spec drift to OpenSpec plus the
  companion layer; `docs:check` no longer runs the legacy validator.
- 2026-12-18: `task check:core` exit 0; `task generate:check` green
  (361 materializations, 43 archives); `task gates:check` green; `task
  eval:check` green; locale check 54 pairs.

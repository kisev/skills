# Proposal

## Why

Three owner-approved pilots from the AgentOpt research fit the repository's
three-speed verification model without touching skill text, adding a skill, or
requiring live model runs:

1. `scripts/live_runner.py` currently checks that scenario and assertion files
   exist, but malformed assertion regexes, unknown assertion types, and missing
   required fields are only discovered during assertion evaluation after a
   real-model run has consumed budget. Resource2Skill's deterministic acceptance
   gates (<https://github.com/microsoft/Resource2Skill/blob/main/core/extraction/quality_gate.py>)
   and EvalOpt/Freehand's frozen pre-checks motivate validating the definition
   offline before any model call.
2. SkillOpt-Sleep's paired A/B kit
   (<https://github.com/microsoft/SkillOpt/blob/main/docs/sleep/evalkit.md>,
   <https://github.com/microsoft/SkillOpt/blob/main/skillopt_sleep/evalkit.py>)
   separates real paired effects from single-run impressions with strict
   id-set checks, exact McNemar, task-clustered bootstrap intervals, and an
   A/A smoke check. The repository has no read-only comparator over recorded
   `.build/live-runs/**/report.json` files, while its pressure evidence is
   naturally paired guided/no-guidance runs and its reports are stochastic.
3. EvalOpt separates implementation (`M`: did the evaluator apply the intended
   distinction?) from effectiveness (`G`: did held-out decisions improve?) and
   EnvOpt shows a misaligned verifier accepts a deliberately bad artifact
   (<https://arxiv.org/html/2612.02431v1>,
   <https://arxiv.org/html/2611.41901v2>). SkillLens finds an LLM pairwise
   judge picks the better skill only 46.4% of the time
   (<https://arxiv.org/abs/2605.23899>). The repository's pressure/acceptance
   methodology should record M and G, label null results explicitly, and require
   an offline negative control for changed assertions, without adding an LLM
   judge or changing the OpenSpec archive gate policy.

## What Changes

- `scripts/live_runner.py`: validate every assertion definition in
  `load_scenario`/preflight before any model call — known assertion type,
  required fields per type, regex compilation for `output_mentions`,
  `file_matches`, and `file_not_matches`, safe relative paths, and fixture
  existence only for `hash_unchanged` (runtime-created paths stay valid; the
  `agents-md-mirror` `default`/`no-symlink` variant shape is preserved).
  Evaluation semantics and assertion types do not change.
- New read-only, standard-library-only `scripts/live_compare.py` with the
  `task live:compare` surface: read a manifest of paired live-run reports,
  refuse mismatched run sets/variants/scenarios, and print descriptive JSON
  with per-scenario deltas, exact McNemar p-values for single-seed binary
  outcomes, a bootstrap interval clustered by scenario, an A/A check, and a
  note that 5+5 repeats are underpowered. It is never a gate and adds no
  dependency.
- Bilingual methodology updates in `docs/how-to/portable-skills.md`,
  `docs/ru/how-to/portable-skills.md`, `docs/how-to/live-runs-ccr.md`, and
  `docs/ru/how-to/live-runs-ccr.md`: record M (mechanism applied, quoted in
  transcript) versus G (held-out assertion effect), explicit null-result
  labels, offline negative-control checks for changed assertions, and the
  descriptive-only paired report. No LLM judge; archive policy unchanged.
- Tests for malformed assertion definitions, current scenarios, offline
  negative control, comparator statistics, refusal paths, CLI output, and
  bilingual documentation contract.

## Out of scope

- No `SKILL.source.md` changes, no new skills or assertion types, no live model
  runs, no new dependency, no LLM judge, and no change to the OpenSpec archive
  gate policy or evaluation-time assertion semantics.

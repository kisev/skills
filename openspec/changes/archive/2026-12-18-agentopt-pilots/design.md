# Design

## Context

Evidence base (research dated 2026-12-17, read-only, no live model runs):
AgentOpt series page <https://microsoft.github.io/SkillOpt/agentopt/>;
SkillOpt-Sleep paired statistics kit
<https://github.com/microsoft/SkillOpt/blob/main/docs/sleep/evalkit.md> and
<https://github.com/microsoft/SkillOpt/blob/main/skillopt_sleep/evalkit.py>
(exact McNemar, percentile bootstrap, task-cluster repeated seeds, strict
id-set checks, A/A smoke, descriptive warnings); SkillOpt paper
<https://arxiv.org/abs/2605.23904>; SkillLens paper and three-dimension rubric
<https://arxiv.org/abs/2605.23899>,
<https://github.com/microsoft/SkillLens/blob/main/data/meta_skills/quality_rubric_3dim.md>
(LLM judge 46.4% accurate; no plausibility gate); Resource2Skill deterministic
acceptance gates
<https://github.com/microsoft/Resource2Skill/blob/main/core/extraction/quality_gate.py>
(no LM judge, frozen pre-checks); EvalOpt M/G separation
<https://arxiv.org/html/2612.02431v1> and EnvOpt misaligned-verifier case
<https://arxiv.org/html/2611.41901v2>.

The repository publishes portable skills and a synthetic live-run runner
(`scripts/live_runner.py`, `task live:preflight`, `task live:run`). Scenarios
under `evals/live/<name>/` declare variants; most have `default` and
`no-guidance`, while `agents-md-mirror` intentionally has `default` and
`no-symlink` with different assertion files.

## Goals / Non-Goals

**Goals:** fail fast offline on malformed assertion definitions; provide a
read-only descriptive paired A/B report over existing reports; record the M/G,
null-result, and offline-negative-control methodology in bilingual docs.

**Non-Goals:** no skill text edits, no new assertion types, no change to
evaluation semantics, no model calls, no new dependency, no LLM judge, no gate
or archive-policy change.

## Decisions

### D1. Assertion validation lives in `load_scenario`

`validate_assertions` is called by `load_scenario`, so both `preflight` and a
direct `run_scenario` refuse a broken definition before staging or launching the
engine. It validates: list-of-objects form; known type; required fields per
type (`path`; `sibling` for `content_equals_sibling`; `pattern` for
`output_mentions`/`file_matches`/`file_not_matches`); non-empty strings where
required; `flags` only `i`; safe relative fixture paths (no absolute paths,
`..`, or backslashes); regex compilation with the same `i` flag translated as
evaluation; and fixture-file existence only for `hash_unchanged`, whose
semantics compare a pre-existing fixture path before and after the run.
`file_exists`, `is_symlink`, `is_regular_file`, `content_equals_sibling`,
`file_matches`, and `file_not_matches` may target paths created during a run
(`agents-md-mirror` creates its `AGENTS.md`/`CLAUDE.md` outputs), so they are
not existence-checked. The `agents-md-mirror` variants are not normalized. Error
messages name the scenario, variant, assertion index, type, and repair. No
assertion type or evaluation branch changes.

### D2. Comparator manifest identity and task clustering

Because pressure comparisons pair different variants (`no-guidance` against
`default`), a condition declares one variant and a map of `<scenario>/<id>`
keys to report files. The helper refuses any difference in key sets across
conditions, any report whose scenario or variant does not match its key and
declared condition variant, and malformed or missing reports. Identity therefore
covers scenario, variant, and repeat-id consistency without forcing both sides
to the same variant.

Outcome is binary (`verdict == "PASS"`). Per-scenario delta is the difference in
pass rates across paired seeds. Repeated seeds are averaged inside each
scenario; the bootstrap resamples scenario clusters (default 5000 replicates,
deterministic seed). Exact two-sided McNemar is reported when each scenario has
one paired binary outcome and omitted (with a reason) when repeated seeds are
present, matching the source kit. `--aa` compares condition A with itself;
identical inputs are also detected as A/A; the report includes an `aa_check`
(delta zero, p=1 when McNemar applies, CI includes zero). The report carries
descriptive notes including the 5+5 underpowered warning and never exits as a
quality verdict; exit status only reflects manifest validity. Standard library
only, read-only.

### D3. Task surface stays read-only

Add `task live:compare` alongside `live:preflight`, `live:run`, and `live:sweep`
because it is a manual maintainer helper with the same invocation convention;
the task wraps `scripts/live_compare.py` and is deliberately absent from
`gate-registry.json`, `task check`, and CI gating.

### D4. Methodology stays documentation and offline tests

Portable-skills and live-runs how-to docs (EN and RU) define M (mechanism
applied, quoted from the transcript), G (held-out assertion effect), explicit
null-result labeling when both sides pass, an offline negative control for
changed assertions (for example `evaluate_assertions` against an empty reply or
untouched fixture), and the descriptive-only comparator. No LLM judge is
introduced, and the OpenSpec archive rule remains: clean
`openspec validate --changes --strict` and a clean `openspec-verify-change`
report with zero findings and zero suggestions before archiving.

## Risks / Trade-offs

- Stricter preflight could reject a future valid assertion field; only the
  existing schema fields are validated, unknown extra keys stay allowed, and
  `flags` is limited to the only flag evaluation implements (`i`).
- Five repeats per side still yield wide intervals and low power; the report
  and docs state this explicitly and the helper stays non-gating.
- Offline negative controls use synthetic bad artifacts and do not replace live
  no-guidance evidence; docs keep live controls as the behavioral evidence.

## Migration Plan

No data migration. Existing scenario and `.build/live-runs` reports are read
as-is; no generated or shared skill files change, so `task generate:check`
remains a verification check without new materialization.

## Verification decisions

- Focused pytest: `tests/test_live_runner.py`, `tests/test_live_compare.py`,
  `tests/test_tooling_contracts.py`.
- Offline `task live:preflight` over all current scenarios.
- `task locale:check`, `task docs:check`, `task gates:check`,
  `task generate:check`, focused lint/typecheck, and `task check:core`;
  known environment-only `python:test` failures (dev-env worktree fixture guard
  and umask 002) are reported verbatim, not fixed.
- `openspec validate --changes --strict` and `openspec-verify-change` before
  archive; archive only when both are clean.

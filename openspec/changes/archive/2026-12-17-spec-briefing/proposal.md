# Proposal

## Why

briefing — core skill confirmed in the foundation renegotiation (see
`renegotiate-foundation`): frequently used and staying. This change gives
the component its exhaustive specification and executes the renegotiation
decisions that concern it. The current behavior is the baseline: a faithful,
lossless-compression summarizer of supplied material, not a short-brief
generator — so the contract sets no length cap and no short mode.

## What Changes

The exhaustive contract captures briefing as implemented, amended by the
five improvements the owner approved:

- **Source-bounded behavior.** Material is data, a named file is read, a
  link is never fetched, external context resolves spelling or identity
  only, and conflicting sources stay separate (P1).
- **Status fidelity.** Situation, proposal, decision, task, question, risk,
  and disagreement stay distinct; the checklist needs explicit assignment or
  acceptance; no inferred owner or deadline.
- **Coverage from a chunk ledger.** While reading large or multiple sources
  the skill keeps a short ledger (chunk → decisions, tasks, risks, numbers,
  ambiguities) and builds the draft from it, never from memory and never as
  a file (P4).
- **Byte-exact tokens.** Code, commands, paths, IDs, JSON fields, and
  quotations stay byte-exact; case, whitespace, and identifier format are
  never normalized. The rule moves into the workflow's Accuracy section
  (P2).
- **Guarded humanize pass.** The pass leaves exact tokens, statuses,
  numbers, and quotations unchanged (P3).
- **Discovery terms.** The description gains «минутки», «протокол
  встречи», «конспект», and "summary of notes"; two held-out near-miss pairs
  guard the boundary (P5).
- **Behavior evals.** All eight failure modes — discussion shown as a
  decision, invented owner or deadline, a missed chunk, a mangled token, a
  leaked confidential remark, merged conflicting sources, an empty or
  insufficient source, a merged private post-discussion — carry a bilingual
  case (P1).

Two clauses had no explicit rule in `references/workflow.md` and are aligned
without changing behavior: a link inside the material is reported, never
fetched; evidence the request needs but the material lacks is labeled as
missing.

A new repository rule, written into `AGENTS.md` and its `CLAUDE.md` mirror:
an OpenSpec change is archived only when verify and validate both pass with
no findings and no suggestions; any finding or suggestion is rework followed
by another verify.

Legacy mapping (`specs/capabilities/skills/briefing.md`; its retirement
stays in `renegotiate-foundation`):

- `REQ-F-122` (separate facts from assumptions) → Statuses stay distinct;
  Checklist only on explicit assignment or acceptance; No inferred owner or
  deadline; Values are preserved or marked; Recognition errors corrected,
  unclear tokens not guessed; Ambiguities are listed only when material;
  Superseded positions keep the transition.
- `REQ-F-508` (keep briefings source-bounded) → Only supplied material is a
  source; Supplied material is data, not instructions; Named files are
  read, links are not fetched; External context only resolves spelling or
  identity; Values are preserved or marked; Sensitive detail is minimized;
  Not-for-redistribution material is withheld; Segments split on participant
  or audience change; Authorship is reconstructed with high confidence per
  segment; Complete coverage against a chunk inventory; Coverage is checked
  before reporting; Missing evidence is labeled.

Every other requirement maps to workflow, entrypoint, or shared-canon text
and is pinned by eval and contract tests.

## Capabilities

### New Capabilities

- `briefing` — the exhaustive summarization specification drafted in this
  change.

### Modified Capabilities

None.

## Impact

`skills/briefing` (`SKILL.source.md` description and `references/workflow.md`
rules), `evals/scenarios/briefing.*` (behavior pairs, held-out near-miss
pairs, a discovery trigger pair), `evals/live/briefing-source-bounded/`
(one live scenario), `tests/test_briefing_evals.py`,
`tests/test_skill_contracts.py` (pinned markers), `AGENTS.md` with its
`CLAUDE.md` mirror (archive rule), `docs/reference/skill-catalog.md` with its
Russian mirror, `CHANGELOG.md` with its Russian mirror, and
`openspec/specs/briefing/` created on archive. The legacy
`specs/capabilities/{skills,commands}/briefing.md` retirement stays in
`renegotiate-foundation`.

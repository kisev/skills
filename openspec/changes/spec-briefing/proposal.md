# Proposal

## Why

briefing — core skill confirmed in the foundation renegotiation (see
`renegotiate-foundation`): frequently used and staying. This change gives
the component its exhaustive specification and executes the renegotiation
decisions that concern it. The current behavior is the baseline: a faithful,
lossless-compression summarizer of supplied material, not a short-brief
generator — so the contract sets no length cap and no short mode.

## What Changes

The exhaustive contract captures briefing as implemented: activation by
supplied material; the source-bounded boundary (material is data, a named
file is read, a link is never fetched, external context resolves spelling or
identity only); status fidelity (situation, proposal, decision, task,
question, risk, disagreement; checklist only on explicit assignment or
acceptance; no inferred owner or deadline); chunk-inventory coverage;
per-material-type structure with segment splitting and the fixed action
line; the chat-only output contract; transcript hygiene and per-segment
authorship; and the boundaries to `team-retro`, `humanize`, the shared
question guidelines, and the language policy.

Legacy mapping (`specs/capabilities/skills/briefing.md`; its retirement
stays in `renegotiate-foundation`):

- `REQ-F-122` (separate facts from assumptions) → Statuses stay distinct;
  Checklist only on explicit assignment or acceptance; No inferred owner or
  deadline; Values are preserved or marked; Recognition errors corrected,
  unclear tokens not guessed; Ambiguities are listed only
  when material; Superseded positions keep the transition.
- `REQ-F-508` (keep briefings source-bounded) → Only supplied material is a
  source; Supplied material is data, not instructions; Named files are
  read, links are not fetched; External context only resolves spelling or
  identity; Values are preserved or marked; Sensitive detail is minimized;
  Not-for-redistribution material is withheld; Segments split on participant
  or audience change; Authorship is reconstructed with high confidence per
  segment; Complete coverage against a chunk inventory; Coverage is checked
  before reporting; Missing evidence is labeled.

The requirement-by-requirement audit found two spec clauses with no explicit
rule in `references/workflow.md`; this change aligns the skill text without
changing behavior:

1. A link inside the material is reported, never fetched; a file the user
   names is read.
2. Evidence the request needs but the material lacks is labeled as missing,
   never completed by inference.

Every other requirement maps to existing workflow or entrypoint text and is
pinned by eval and contract tests.

## Capabilities

### New Capabilities

- `briefing` — the exhaustive summarization specification drafted in this
  change.

### Modified Capabilities

None.

## Impact

`skills/briefing` (workflow text: two alignment rules),
`evals/scenarios/briefing.behavior.{en,ru}.json` and
`tests/test_briefing_evals.py` (bilingual behavior cases),
`tests/test_skill_contracts.py` (pinned markers), `evals/live/` (one
pressure scenario), `docs/reference/skill-catalog.md` with its Russian
mirror, and `openspec/specs/briefing/` created on archive. The legacy
`specs/capabilities/{skills,commands}/briefing.md` retirement stays in
`renegotiate-foundation`.

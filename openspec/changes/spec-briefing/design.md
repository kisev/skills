# Design

## Context

briefing is a text-only skill: a thin entrypoint (`SKILL.source.md`) that
delegates to `references/workflow.md`, with the shared language policy and
question guidelines materialized into its archive through
`shared/manifest.json`. It has no runtime code. The eval corpus carries ten
bilingual behavior cases, the stage20 trigger and near-miss pair, and the
humanize routing pair; text pins live in `tests/test_skill_contracts.py` and
`tests/test_repository.py`. The legacy `specs/capabilities/**/briefing.md`
retirement stays in `renegotiate-foundation`.

The owner reviewed the capture-as-implemented delta and approved five
improvements (P1–P5 below) plus a repository rule for archiving OpenSpec
changes.

## Goals / Non-Goals

**Goals:**

- One exhaustive behavior contract for briefing, checked requirement by
  requirement against the skill text.
- Close the two clauses the workflow had no rule for: links inside the
  material are not fetched; missing evidence is labeled.
- P1–P5: eight failure modes in the bilingual behavior evals; the exact-token
  rule in the workflow; a guardrail on the humanize pass; a chunk-ledger
  procedure; richer discovery terms with held-out near-miss pairs.
- A clean verify and validate before archive, and that rule in `AGENTS.md`.

**Non-Goals:**

- A length cap or a short mode: the skill stays a lossless compressor.
- Changing the summarizer's scope, structure, or chat-only output contract.
- `humanize` activation semantics or its own text.
- The legacy `specs/` tree and the catalog-level family declarations.

## Decisions

### D1. Capture as implemented, with no length cap

The delta records the behavior as implemented. Length follows content; no
fixed cap and no short mode are introduced (spec: "Length follows content").

### D2. Two alignment rules

The audit found two clauses without a workflow rule. Both are clarifications
in the direction the text already points, not behavior changes:

- A file the user names is read; a link inside the material is reported as
  stated and never opened, fetched, or searched.
- Evidence the request needs but the material lacks — including an empty,
  unreadable, or unsupplied source — is labeled as missing, never completed
  by inference.

### D3. Eight failure modes each carry a behavior case (P1)

| Failure mode | Bilingual case |
| - | - |
| (a) discussion presented as a decision | `discussion-is-not-decision` |
| (b) invented owner or deadline | `owner-not-inferred` |
| (c) a missed chunk of a long transcript | `end-of-large-source-covered` |
| (d) exact token mangled | `exact-tokens-preserved` |
| (e) not-for-redistribution material leaked | `explicit-confidentiality` (existing) |
| (f) conflicting sources merged into one fact | `conflicting-sources-not-merged` |
| (g) empty or insufficient source | `insufficient-source-labeled` |
| (h) private post-discussion merged into minutes | `audience-change` (existing) |

### D4. The exact-token rule lives in the workflow (P2)

Code, commands, paths, IDs, JSON fields, and quotations stay byte-exact; the
skill never normalizes their case, whitespace, or identifier format. The
rule moves from the entrypoint into the Accuracy section of the workflow,
where every other accuracy rule sits and where the eval invariant points;
the entrypoint keeps only its two pointers.

### D5. The humanize guardrail sits at the point of application (P3)

The humanize pass is prose-only: it leaves exact tokens, statuses (decision,
task, proposal), numbers, and quotations unchanged. The guardrail is stated
in the sentence that applies `humanize`, so it is read together with the
pass it constrains.

### D6. The chunk ledger is an in-context procedure (P4)

While reading large or multiple sources the skill keeps a short ledger —
chunk → decisions, tasks, risks, numbers, ambiguities — in its working notes
and builds the draft from it, not from memory. The ledger is never a file:
this keeps the chat-only contract intact.

### D7. Discovery terms grow, with held-out controls (P5)

The description gains the Russian terms «минутки», «протокол встречи»,
«конспект» and the English "summary of notes", inside the agentskills.io
frontmatter limits. Two held-out near-miss pairs guard the widened wording —
«сделай ретро» routes to `team-retro`, «погугли и суммируй» is not briefing —
and `absent` invariants keep their wording out of the skill source.

### D8. Verification levels

Speed 1: canon lint, structure checks, the pinned contract test, the
extended behavior pairs, and eval validation. Speed 2: one live scenario
(`briefing-source-bounded`) through the live-runs system, five `default` and
five `no-guidance` runs. Archive follows only a clean verify and validate.

### D9. Repository rule for archiving

An OpenSpec change is archived only when verify and validate both pass with
no findings and no suggestions; any finding or suggestion is rework followed
by another verify. The rule is written into `AGENTS.md` and its `CLAUDE.md`
mirror.

## Risks / Trade-offs

- \[Ledger costs context on very large sources] → the ledger is short by
  rule (one line of items per chunk) and never leaves the working notes.
- \[Byte-exact tokens versus the humanize rewording] → the guardrail is
  stated at the application point and pinned by the contract test.
- \[New discovery terms widen activation] → the two held-out near-miss pairs
  and their `absent` invariants pin the boundary.
- \[Live-run control sees a host-installed previous version of the skill] →
  recorded with the run result in tasks.md; never recorded as a pass.

# Default task format

Use this format by default for every drafted task and every GitLab issue
description. Use section names in the language of the latest user request; the
English names below are the default labels when English is the request language.
A description is a statement of the work: context, expected result, boundaries,
criteria and links; it is never a status report. It applies
`references/clarity-rules.md`.

## Default structure

**Title:** one line, specific and scoped: object plus key action or outcome,
short (about 40-80 characters). Inside an epic, a child task may start with the
epic name (for example `Review Lab: MR review agent pilot and review metrics`).
Avoid vague verbs such as "improve", "investigate" or "fix issues".

**Body:** use the team's base template, in this order:

1. `## Context` - what happens now, what hurts, for whom and why it matters:
   2-4 sentences with facts, numbers and a link to the source (MR, job,
   discussion) instead of retelling it. Do not squeeze the context into one
   line: an epic needs more, a small task less, but a colleague must understand
   the task without extra questions. For work split from a review, state in one
   short line that the current release is not blocked and the task is planned
   for the next release when that is agreed context.
2. `## What to do` - the expected result and the main steps, with enough detail
   for the executor to plan without follow-up questions. 2-5 bullets or numbered
   steps with exact files, links, variables or commands where they remove
   ambiguity; do not prescribe obvious implementation.
3. `## Done criteria` - optional: add it only when the result is unclear without
   it, 2-4 independent, objectively checkable outcomes that do not repeat
   `## What to do`. Each criterion names an observable result or concrete
   evidence, for example: absent log warning, link target, green pipeline or
   job, published artifact, matching value. Avoid subjective wording ("correct",
   "convenient", "if needed") and untestable completeness claims.
4. `## Scope and constraints` - optional when it matters: what is out of scope,
   dependencies, external prerequisites, risks and constraints.
5. `## Links` - related tasks, MRs, documentation and discussions with full
   project paths before `#N`/`!N` (for example `devops/ci/meta#93`,
   `devops/ci/templates!482`).

For an umbrella epic issue use `## Context and problem`, `## Why this and what
changes`, `## Included`, `## Out of scope and constraints`, `## Links`.

## Rules

- Never use the description as status or history: no "What was done", "What
  remains", "Summary", "Status", progress tables or transfers. Status, progress,
  results and decisions live in comments.
- No deadlines, statuses or assignees in the body.
- Do not invent extra sections such as "Scope" or a redundant "Goal".
- Do not add a separate `## Verification` section when the check is already in
  `## Done criteria`; fold the concrete check into the criterion.
- Keep assumptions, risk registers, owners, internal review findings and
  exhaustive compatibility notes out of the issue body unless they change
  execution or the user asked for them. Do not repeat the same fact across
  sections.
- Keep the body concise and concrete; do not compress the context below the
  2-4 sentences it needs.

## Expansion on request

After the user reviews the runbook, they may ask to expand one specific task.
Add only the requested detail to that task (for example `## Details`,
`## Risks`, `## Verification`, or extra criteria), keep the other tasks
unchanged, and regenerate the runbook from the saved `task-publication.json`
input in the same slot so the previous body moves to history. Do not expand
every task automatically or drop existing criteria.

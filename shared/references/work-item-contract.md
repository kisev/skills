# Shared Work Item Contract

Contract version: `work-item/v1`.

All four workflows use one normalized work item. The canonical schema and
stdlib-only validator are materialized with the document; an installed skill
does not read `shared/`.

## Normalized Structure

Required fields are `problem`, a defined `outcome`, verifiable
`acceptance_criteria` with concrete evidence, and `scope` with `in_scope` and
`non_goals`. A work item is quality-complete only when every criterion has
evidence, every dependency is accounted for, and the declared owner and safety
boundary are explicit.
Also declare `dependencies`, `external_actions`, `assumptions`, `safety`,
`risks`, `unresolved_questions`, and `stop_conditions`.

Each dependency has an `id`, `available`, `pending`, or `blocked` status and
`depends_on`; references exist and form a DAG.

## Single Assessment

`scripts/work_item.py validate --input ITEM.json [--semantic SEMANTIC.json]`
returns JSON and a defined exit code. `machine_findings` validates form and
links; `semantic_assessment` records independent feasibility/consistency
findings. Finding order is `severity`, `code`, `path`, `message`; stable input
produces the same report and digest. Verdicts are `ready`,
`needs_clarification`, and `blocked`. An item or result must not be called
complete when required evidence is partial or a blocking dependency is
unresolved.

## Workflow Duties

- `askme` changes only contract fields and returns `normalized_item` or `blocker`.
- `task-prepare` keeps neutral output in chat unless a workspace-relative file is
  requested. Explicit intent to prepare tasks for GitLab selects a local human
  runbook `runbook-<project>-<task>.md` with plain manual `glab` commands and
  the saved `task-publication.json` input next to it, with no runtime wrapper or
  execution-status annotation. It makes no external mutation. One task is the
  default; a requested or agreed set normalizes each task separately. Task and
  issue descriptions follow the compact default format with section names in
  the request language.
- `task-review` returns evidence-backed findings without reviewing implementation.
  Release-planned work also uses the shared release-planning sidecar; missing
  planning evidence clarifies and incompatible evidence blocks.
- `task-triage` normalizes every selected GitLab issue separately, composes the
  `task-review` verdict, and owns private collection evidence and analysis state.
  It may prepare manual commands but never executes them.
- `task-prepare` consumes a current accepted triage release plan or requests
  scoped single-item triage. It does not independently implement release policy.
- `goal` does not turn an invalid item into `running` and binds completion evidence.
- One workflow owns each durable state; these workflows do not create a shared
  lifecycle behind the caller's back.

## Optional Premortem

One independent pass may return at most three failures with `probability`,
`impact`, and `proposed_wording_change`. It does not edit the item; without an
independent agent the result is `skipped` and the workflow continues.

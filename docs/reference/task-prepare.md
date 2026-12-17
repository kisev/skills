# Task preparation runbook map

[Русский](../ru/reference/task-prepare.md)

This reference maps `task-prepare`: from one task or agreed task set to a
human GitLab runbook with plain manual commands. The skill texts in
`skills/task-prepare/` own the operational doctrine; this page is the
navigation view. Every helper prints its complete contract in its answer, and
the printed answer is the only format source. Helpers stay read-only for
GitLab: they collect evidence and write local artifacts, but they never
execute a publication command; the user runs every plain command manually.

## Runbook map

One chain prepares compact task descriptions and binds them to the observed
GitLab target, labels, milestone, and assignees. One task is the default; a
requested or agreed set keeps one runbook.

| Step | Helper | Result | The agent authors |
| - | - | - | - |
| Normalize and review | `scripts/work_item.py validate --input ITEM.json --semantic SEMANTIC.json` | normalized work item and semantic verdict | compact task text in the default format |
| Prepare the input | `references/publication-input.md` | exact JSON input with checks and observed metadata | values and checks from observed evidence |
| Generate the runbook | `scripts/prepare_publication.py --input draft.json` | `runbook-<project>-<task>.md` and saved `task-publication.json` in the workspace-scoped slot | review compact metadata, task text, blockers, and commands |
| Regenerate after edits | `scripts/prepare_publication.py --input draft.json` | the same runbook replaced atomically, previous body under history | update only the requested task detail |

## Plain commands and fallback

The human runbook carries compact metadata (project, labels, milestone,
assignees, confidentiality), the task text, blockers only for blocked checks,
and plain copy-ready `glab` commands. A ready issue with observed
`milestone_title` and `assignee_usernames` uses `glab issue create` with
`--repo`, `--title`, `--description-file`, labels, milestone, assignees, and
`--yes`; existing issues use `glab issue update` or `glab issue close`.
Tasks, epics, items with a parent, and items lacking observed titles or
usernames fall back to `glab api --hostname <host> --method POST graphql --input <payload>` with one note about the `errors` field. The runbook
contains no JSON metadata block, no full check list, no history footer, and no
`marker-run` or `execution-status` text.

## Default task format

Every task and issue description follows `references/task-format.md` with
section names in the request language: a short action-with-result title of
about 40-80 characters, `Context` of 2-4 sentences with facts and a source link,
`What to do` with the expected result and main steps, optional `Done criteria`
and `Scope and constraints`, and `Links` with full project paths. Umbrella
epics use `Context and problem`, `Why this and what changes`, `Included`,
`Out of scope and constraints`, and `Links`. The description is a statement of
the work, never status or history, with no deadlines, statuses or assignees; a
separate verification section is omitted when the criteria already carry the
evidence, and internal risks, assumptions, and review notes stay in the work
item. After the user reviews the runbook, the skill expands only the requested
task and regenerates the same runbook in the same slot.

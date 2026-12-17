# Publication bundle input (version 3)

Field contract for the UTF-8 JSON input that `scripts/prepare_publication.py`
consumes; the generator and its validator mechanically reject every deviation
listed here.

```json
{
  "version": 3,
  "plan_key": "bedrock-plan",
  "locale": "en",
  "batch_agreement": "The user agreed to the parent issue with child tasks split.",
  "items": [
    {
      "key": "parent-issue",
      "title": "Bedrock umbrella",
      "description": "Task text in the format of references/task-format.md with observable done criteria.",
      "target": {
        "kind": "project",
        "id": 29128,
        "url": "https://gitlab.example.org/devops/ci/meta"
      },
      "type": "issue",
      "metadata": {
        "labels": ["team::pipelines"],
        "label_ids": [1044]
      },
      "checks": {
        "target": { "status": "blocked", "detail": "Select the destination project." },
        "templates": { "status": "blocked", "detail": "Destination is not resolved." },
        "metadata": { "status": "blocked", "detail": "Destination is not resolved." },
        "duplicates": { "status": "blocked", "detail": "Destination is not resolved." },
        "semantics": { "status": "blocked", "detail": "Verify the agreed feature scenarios." }
      },
      "existing_iid": null,
      "parent": null,
      "initial_state": "open",
      "work_item_id": null,
      "work_item_type_id": null
    }
  ],
  "links": []
}
```

- `batch_agreement`: empty for one task, otherwise quote or summarize the
  user's request for multiple tasks or agreement to this split; never infer
  approval from the repository count.
- `plan_key`: stable lowercase identifier for this publication plan, up to 64
  characters: letters, digits, and hyphens, starting with a letter. Selects the
  default local slot; never derive it from draft content.
- `key`: unique lowercase identifier, up to 64 characters: letters, digits,
  hyphens, starting with a letter. `task-publication` and `link-<number>` are
  reserved for bundle artifacts. Local bookkeeping, never a fabricated GitLab
  ID.
- `target`: `null` when unresolved, otherwise
  `{"kind":"project","id":123,"url":"https://gitlab.example.org/team/project"}`.
  A group uses `kind: "group"` and `/groups/team/subgroup` in its URL.
- `type`: version 3 accepts `issue`, `task`, and `epic`; version 2 only `issue`
  and `epic`. Issues and tasks require project targets; epics require groups.
  Group epic creation needs the instance's work item API for the epic type;
  other group work-item types stay blocked until their API is confirmed.
- `metadata`: optional `labels` (observed names without commas), `label_ids`
  (observed numeric label IDs, one per name, version 3 only), `assignee_ids`
  (numeric), `assignee_usernames` (observed usernames without commas),
  `milestone_id` (numeric), `milestone_title` (observed milestone title),
  `confidential` (boolean). The title and usernames enable the plain
  `glab issue create`/`update` forms; without them the renderer falls back to
  the plain `glab api --hostname <host> --method POST graphql --input <payload>`
  command for items with no `glab` subcommand. `milestone_id` is required for
  every ready version 2 issue and must equal the scoped release plan's
  selected observed milestone; version 3 omits it only from an accepted
  milestone status `none` decision. Epics support only labels and
  confidentiality in this renderer. Explain unsupported requested fields
  instead of silently dropping them.
- `description`: write every task and issue description in the default format
  of `references/task-format.md`, with section names in the request language:
  a short action-with-result title of about 40-80 characters, `Context` of 2-4
  sentences with facts and a source link, `What to do` with two to five
  concrete actions, optional `Done criteria` and `Scope and constraints`, and
  `Links`; umbrella epics use `Context and problem`, `Why this and what
  changes`, `Included`, `Out of scope and constraints`, and `Links`. The
  description is a statement of the work, never status or history, with no
  deadlines, statuses, or assignees. Keep internal risks, assumptions, and
  review notes out of the published text. The generator saves the exact input
  as `task-publication.json` next to the stable `runbook-<project>-<task>.md`
  so the same runbook can be regenerated in place after an edit or a requested
  expansion of one task.
- `existing_iid`: observed IID for a reused or already created object, else
  `null`; with an IID the renderer omits creation and emits only the required
  milestone assignment update, never rewriting title or description.
- `parent`: version 3 only; `null` or the key of another plan item of type
  `issue` or `task` on the same host. The renderer embeds the observed parent
  work item ID into the child creation; until the parent has one, the child
  stays deferred.
- `initial_state`: version 3 only; `open` (default) or `closed`. A closed item
  is created normally; its close command appears after its observed work item
  ID is recorded. Remove the closed initial state instead of emitting a
  redundant command when an observed item is already closed.
- `work_item_id`: `null` or the observed global ID `gid://gitlab/WorkItem/<id>`
  of an existing object; version 2 accepts it as an optional link-command
  extension; version 3 uses it for hierarchy, close, and non-issue milestone
  commands.
- `work_item_type_id`: version 3 only; `null` or the observed
  `gid://gitlab/WorkItems::Type/<id>` for the item type in the target
  namespace. A ready version 3 creation requires it.
- `checks`: exactly `target`, `templates`, `metadata`, `duplicates`,
  `semantics`; each has `status` (`verified` or `blocked`) and nonempty
  `detail` with evidence or a concrete blocker. Target evidence also verifies
  type, API support, and any existing IID. Metadata details list selected
  values and their rationale.
- `links`: dependencies as
  `{"source":"consumer","target":"prerequisite","rationale":"Why it blocks","verified":false}`.
  Both keys must be in the plan; dependencies must be acyclic. `verified` means
  the agent checked support for issue blocking links and that the relation is
  not already present. Group hierarchy and cross-host links are not silently
  converted to project issue links.

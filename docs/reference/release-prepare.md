# Release preparation runbook map

[Русский](../ru/reference/release-prepare.md)

This reference maps the formatting-only `release-prepare` runbook: from one
release MR to manual commands for the title, description, existing labels,
milestone, and announcement thread. The skill texts in
`skills/release-prepare/` own the operational doctrine; this page is the
navigation view. Every helper surface prints its complete contract — field
dictionaries, accepted values, and the next commands — in its own answer, and
the printed answer is the only format source. Helpers stay read-only for
GitLab: they collect evidence and write local artifacts, but they never
execute a publication command; the user runs every command manually.

## Runbook map

One chain binds formatting decisions to exact evidence. Merge, GitLab Release,
post-merge refresh, work-item actions, and CI reporting stay outside the skill.

**Diagram 1. The chain from the accepted release MR to the stable runbook.**

```mermaid
flowchart TD
    G0{Exactly one release MR URL} --> G1[prepare\ncollect the GET-only evidence snapshot]
    G1 --> G2[inventory\ntag or SHA through the release head\ncommits, component MRs, work-item evidence]
    G2 --> G3{Version, milestone, and label intent\ndialogue only}
    G3 --> G4[content-template\nrelease-content.template.json\nplus two prose assets]
    G4 --> G5{illustration_prompt}
    G5 -->|declined| G6[empty prompt\nthe attachment drops out]
    G5 -->|accepted| G7[English prompt grounded\nin one to three inventory changes]
    G6 --> G8[scaffold\nthe stable runbook with exact formatting commands]
    G7 --> G8
    G8 --> G9{finalize\nagainst the exact binding}
    G9 -->|stale| G10[rebind\none invocation rebuilds everything]
    G10 --> G9
    G9 -->|ready| G11[user runs the formatting commands\nand merges the MR outside this skill]
```

| Step | Command | Machine part | The agent authors |
| - | - | - | - |
| Collect evidence | `prepare_release.py prepare --url <release-mr-url>` | one accepted URL becomes an evidence snapshot | confirm the exact release MR and the checkout |
| Build the inventory | `prepare_release.py inventory --evidence <evidence> --repo-root <checkout>` | complete pagination of commits, component MRs, approvals, and work-item evidence; an explicit `--previous-ref <tag-or-sha>` boundary | verify every item; keep the exact boundary |
| Decide version and milestone | dialogue | no helper command | the SemVer rationale from observable changes; the milestone selection |
| Materialize content | `prepare_release.py content-template --bundle <evidence> --inventory <inventory>` | `release-content.template.json` with conditional people prefills and two prose asset files | fill the semantic fields; author the two prose assets |
| Scaffold the runbook | `prepare_release.py scaffold --bundle <evidence> --inventory <inventory> --content <content>` | `release-publication.json` with the exact formatting commands | review the printed runbook; hand the commands to the user |
| Finalize | `prepare_release.py finalize --plan <plan> --expected-binding <binding>` | freshness against the exact binding | report only the absolute stable runbook path |
| Rebind when stale | `prepare_release.py rebind --plan <pointer>` | fresh evidence, refreshed inventory, rebuilt plan, finalize in one invocation | review the printed changed fingerprints with the user |

## Formatting contract

The runbook contains manual commands to create the selected new milestone when
needed, update the release MR title, description, labels, and milestone, and
create one unresolved resolvable announcement discussion thread with an
optional illustration attachment. It ends there: no merge, release, post-merge,
or work-item command exists.

Work items are evidence for completeness and changelog coverage only. The
content template has no work-item rows, and no work-item decision is requested.

Labels map semantic intent to exact labels that already exist in the project
catalog. When no catalog label represents a requested intent, the runbook
reports the intent as a gap and emits no delta. Labels are never created and a
near match is never substituted.

Contributors and reviewers appear only when the current description or the
applicable local template already contains those sections. Otherwise the
template keeps both lists empty and the runbook omits the section.

The announcement command creates a resolvable thread and leaves it unresolved.
The runbook reports the project's all-threads-resolved setting: enabled means
the thread blocks merge until a human resolves it; disabled means it remains a
visible anchor without a hard block; unavailable is reported as a gap.

Each uncollected field is a local gap with its reason and affected conclusions.
A failed people, label, template, milestone, or inventory read never withholds
unrelated formatting commands.

## Prose assets, humanize, and the illustration

The description and the announcement are prose assets: the runtime
materializes `release-description.md` and `release-announcement.md`, and the
content references them through `description_file` and `announcement_file` —
never inline long prose into the JSON content. The title, the description, and
the announcement are written in the language of the latest user request. When
the `humanize` skill is available, it polishes them; otherwise the bundled
`humanize-patterns.md` catalog is applied and the final AI-tell check still
runs. The changelog register bounds every item to user-visible behavior.

The illustration is optional. When the user declines it, `illustration_prompt`
stays an empty string: the runtime records the declined note, drops the
attachment from the announcement command, and marks the runbook section
declined — an invented artwork prompt never satisfies a non-empty field. When
the user accepts, the prompt is English, 16:9, and grounded in one to three
concrete inventory changes.

## Staleness and rebind

Finalization revalidates the exact binding: changed base, start, or head SHA,
MR state, milestone, labels, inventory, approvals, or payload makes the plan
stale. A stale finalize answer prints the exact one-step rebind command;
re-walking the chain by hand is never the answer.

**Diagram 2. The staleness loop.**

```mermaid
flowchart TD
    S0{finalize reports stale} --> S1[rebind\nfresh evidence, refreshed inventory,\nplan rebuilt from the recorded content, finalize again]
    S1 --> S0
    S0 -->|the binding holds| S2[report the absolute runbook path]
```

## The publication boundary

Every helper and this skill stay read-only for GitLab. The user runs each
prepared formatting command at most once, inspects the response — the GraphQL
API answers HTTP 200 even on failure — and never treats a displayed command or
a local file as execution proof. Regenerated command blocks carry explicit
execution-status markers, and a run-unverified action stays visible until
refreshed GitLab evidence confirms its target state. The runbook never reports
a pipeline or CI status.

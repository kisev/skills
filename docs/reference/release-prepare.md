# Release preparation runbook map

[Русский](../ru/reference/release-prepare.md)

This reference maps the formatting-only `release-prepare` runbook: from one
release MR to a human runbook with plain commands for the title, description,
existing labels, milestone, and idempotent announcement thread. The skill texts in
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
| Decide version and milestone | dialogue | the derived minimum bump and evidence signals from `content-template` | the SemVer rationale from observable changes; the milestone selection derived from the release MR, component MRs, or catalog entry |
| Materialize content | `prepare_release.py content-template --bundle <evidence> --inventory <inventory>` | `release-content.template.json` with conditional people prefills, two prose asset files, the minimum bump, and its signals | fill the semantic fields; author the two prose assets and `semver_rationale` |
| Scaffold the runbook | `prepare_release.py scaffold --bundle <evidence> --inventory <inventory> --content <content>` | `runbook-<project>-v<version>.md` with plain formatting commands and `release-publication.json` recording `markdown_path` | review the printed runbook; hand the commands to the user |
| Finalize | `prepare_release.py finalize --plan <plan> --expected-binding <binding>` | freshness against the exact binding | report only the absolute stable runbook path |
| Rebind when stale | `prepare_release.py rebind --plan <pointer>` | fresh evidence, refreshed inventory, rebuilt plan, finalize in one invocation | review the printed changed fingerprints with the user |

## Formatting contract

The human runbook `runbook-<project>-v<version>.md` uses headings in the
language of the release prose, carries the version section (boundary, version,
derived minimum bump, rationale, evidence signals), and shows plain copy-ready
`glab` commands without a runtime wrapper, `marker-run`, or `execution-status`
annotation; snapshots stay under history without a history footer. Commands
create the selected new milestone when needed, update the release MR title,
description, labels, and milestone, and publish the announcement. The version
floor comes from component MR text and semantic labels, conventional and
BREAKING commits, and added lines outside `openspec/changes/`; a declared bump
below it is refused with the required bump and evidence. Boundaries are
searched only in the release MR `base..head`, a tag on the base wins, stable
`v0.y.z` tags are valid, and the base SHA is the fallback. It ends after the
announcement: no merge, release, post-merge, or work-item command exists.

Work items are evidence for completeness and changelog coverage only:
candidates come from items linked or referenced by the release MR, component
MRs, and commits, plus GitLab issues whose own text names an external tracker
key in square brackets (for example `[CCRD-875]`) from those materials; linked
items of such a tracker-key issue stay out. The content template has no
work-item rows, and no work-item decision is requested.

Labels map semantic intent to exact labels that already exist in the project
catalog. When no catalog label represents a requested intent, the runbook
reports the intent as a gap and emits no delta. Labels are never created and a
near match is never substituted.

Contributors are every author of a non-merge commit in the release range and
every author or Co-authored-by of component MR commits, so squash merges and
applied suggestions keep their authors; reviewers are people who approved or
participated in a discussion or note on a component MR, excluding bots and
system events. Both lists are deduplicated by verified GitLab identity and then
normalized email or name. Contributors and reviewers appear only when the
current description or the applicable local template already contains those
sections. Otherwise the template keeps both lists empty and the runbook omits
the section.

Every generated command is a plain copy-ready `glab` command with the host
explicit (`-R https://<host>/<project>`, `GITLAB_HOST=<host>`, or
`--hostname <host>`) so it runs from any directory. The description and the
announcement state only consumer actions — things the audience does in its own
project or configuration; internal follow-ups of the releasing team stay in the
runbook or a follow-up task, and the announcement's action section holds only
the no-action line when none apply.

The announcement is idempotent: the collected discussions are checked for this
version's release marker; an unchanged published announcement emits no command
and states it is already published, a changed one names the note ID and emits
one `glab api --method PUT .../notes/<id>` command to update it in place, and
only a missing one creates a resolvable unresolved thread. A declined
illustration omits the attachment and says so. The runbook reports the
project's all-threads-resolved setting: enabled means the thread blocks merge
until a human resolves it; disabled means it remains a visible anchor without
a hard block; unavailable is reported as a gap.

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

Finalization revalidates only the inputs the runbook consumes: changed base,
start, or head SHA, release MR title, description, draft state, labels,
milestone, assignees, or state, label catalog, merge policy, inventory boundary
or component MR set, contributor/reviewer lists when the description has those
sections, payload, or content makes the plan stale. Discussions, changed files,
commit lists, and pipelines are not re-read and do not make the plan stale. A
stale finalize answer prints the exact one-step rebind command; re-walking the
chain by hand is never the answer.

**Diagram 2. The staleness loop.**

```mermaid
flowchart TD
    S0{finalize reports stale} --> S1[rebind\nfresh evidence, refreshed inventory,\nplan rebuilt from the recorded content, finalize again]
    S1 --> S0
    S0 -->|the binding holds| S2[report the absolute runbook path]
```

## The publication boundary

Every helper and this skill stay read-only for GitLab. The user runs each
plain command at most once, inspects the response — the GraphQL API answers
HTTP 200 even on failure — and never treats a displayed command or a local
file as execution proof. After a timeout or lost response, inspect GitLab
before retrying; an unchanged announcement is never posted twice. The runbook
never reports a pipeline or CI status.

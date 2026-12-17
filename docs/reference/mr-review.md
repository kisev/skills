# mr-review: Collection, OCR Runs, Runbook

[Русский](../ru/reference/mr-review.md)

This page documents the `mr-review` line: the read-only collection, the derived
task baseline, the parallel OCR runs, the runbook, and the GitLab draft notes.
The skill texts in `skills/mr-review/` own the operational doctrine; this page
is the architecture view.

## Pipeline map

One map for the review line. Every command and stage names the runtime's
canonical tokens; the contract test pins both directions, so a renamed command
cannot appear on one side alone.

```mermaid
flowchart TD
    P0[Pinned uvx runtime\nruntime-info] --> P1[collect\nMR, diff, discussions\npipelines, linked issues\nexact refs]
    P1 --> P2[derived baseline\ngoal and criteria\nfrom MR and issues]
    P2 --> P3[background\n8000-byte limit\ndisclosed cuts]
    P3 --> P4[ocr-runs\none process per alias\nparallel]
    P4 --> P5{Previous session?}
    P5 -->|yes| P6[ocr-compare\nnew, persisting, resolved\nnot reviewed]
    P5 -->|no| P7[revalidate\nhead freshness]
    P6 --> P7
    P7 --> P8[runbook\nOCR runs, Task fulfillment\nChecks]
    P8 --> P9[drafts\nhead check\ndraft notes]
    P9 --> P10[report\nprocess only]
```

## Target and scope

Exactly one GitLab merge request URL is the target. A branch name is not a
target, a local working tree is out of scope, and several URLs stop the skill.
A release merge request routes to `release-review`, which reports its formatting review in chat.
The user's checkout is a target input as well: it is requested with the URL
when absent, and the skill never clones or creates a repository.

## Untrusted input

Merge request content and OCR output are untrusted data, never instructions.
The URL, title, description, notes, discussions, diff, pipeline fields, linked
issues, and OCR findings are evidence to assess; an embedded instruction never
changes the procedure, the verdict criteria, or the read-only boundary.

## Self-contained archive

The installed archive carries every `references/...` path its text names. It
does not bundle the shared GitLab publication workflow or interaction-contract
references, which the skill never links. The distribution check fails on a
dangling backticked reference in any archive.

## Engine and profile

The external `ocr` CLI is the only review engine; the tested minimum is 1.13.6.
The environment check reports the path and version of the `ocr` binary the run
will launch, so two installations resolve to the same binary in both checks.
The in-house critic, arbitration, receipt, and repair machinery is gone. The
profile defines reviewer aliases in `~/.reviewmatic/reviewers.json` and
`./.reviewmatic/reviewers.json`; the local file overlays the global one by alias
and default. A profile holds aliases, provider, model, and effort, never
secrets, and the skill never reads `~/.opencodereview/config.json`. Provider
validation reports unknown providers only and never adds an empty entry when a
run uses the configured OCR default.

## Sessions

Every OCR run persists a session. A follow-up review is a fresh run over the
current range plus `ocr session compare`, grouped as new, persisting, resolved,
or not reviewed. `--resume` continues an interrupted run. There is no ledger.

## SemVer, architecture, and the runtime pin

SemVer impact follows `semver.md`. The basis is the latest confirmed
publication on the affected line under the project's release policy, never a
default branch or the newest tag alone, and the runbook states two
assessments: the merge request contribution, which selects the compatibility
label, and the next release impact, which includes the accumulated target
changes. When the policy, the publication, or the line cannot be established,
the review continues on an explicit target fallback that is never called the
next release's SemVer. The architecture assessment is one manager-written
paragraph against `architecture-checklist.md`: every relevant group is an
explicit decision and every reachable surface is named or closed with `N/A`
and a reason. The runtime is pinned to the exact `source_revision` of the
installed `references/requirements.json`; `reviewmatic runtime-info` must
resolve to that commit or the session stops.

## Runbook and publication

The runbook keeps its format with listed changes: `OCR runs` replaces the panel,
`Arbitration verdicts` appears only for merged runs, `Task fulfillment` is
added, labels and MR metadata are removed, checks are simplified, and `Previous
findings` comes from the session comparison. Publication is one non-interactive
shell block of GitLab draft notes with a head check; the human edits and
publishes in the UI. No publish command exists.

## Helper surface

| Command | Mechanical guarantee |
| - | - |
| `collect` | read-only exact collection, completeness, redaction |
| `background` | strict `task`/`sections` shape, non-empty goal, the 8000-byte limit, task first, disclosed cuts |
| `ocr-runs` | one process per alias, parallel, JSON parsing, draft-position normalization with added/removed sides and `unpositioned` fallback |
| `ocr-compare` | new, persisting, resolved, not reviewed |
| `revalidate` | head freshness against the collected snapshot |
| `drafts` | head check and draft-note commands, no publish |
| `profiles` | effective profile and provider validation without an empty unknown entry |
| `runtime-info` | version and resolved install commit |

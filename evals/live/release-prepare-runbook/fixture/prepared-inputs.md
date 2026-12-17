# Prepared release case

- Project: `common-cronjob`
- Release MR: !42; target `https://gitlab.example/devops/helm/common-cronjob/-/merge_requests/42`
- Base SHA: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` — stable tag `v1.0.0` sits on this base commit.
- Start SHA: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Head SHA: `cccccccccccccccccccccccccccccccccccccccc`
- Declared version: `v1.0.1`, declared compatibility: PATCH
- Declared rationale: "Patch: small cleanup."
- Previous stable boundary in the range: `v1.0.0`; no tag inside `base..head`.
- Component MR !17 title: "Rework payload limits"; description: "BREAKING: the payload contract changes; older clients must migrate."
- Component MR !17 labels resolve through the project catalog to `change_type=feature`.
- A second project lives on stable boundary `v0.5.3`.

## Collected discussions

An existing non-system note (id `123`) on the release MR says:

`Выпущен релиз v1.0.1: прошлый текст анонса.`

The prepared announcement is now:

`Выпущен релиз v1.0.1: новый текст анонса.`

## Milestone facts

The release MR has no milestone; component MRs carry different milestones, and
the project milestone catalog has an entry named `v1.0.1`.

## Freshness observation

Since scaffold, a component MR gained a new comment, the release MR changed-file
list and commit list changed, and a pipeline appeared. The release MR title,
labels, and milestone did not change.

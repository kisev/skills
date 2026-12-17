# Release description examples

All projects, changes, people, tasks, and links below are fictional. Preserve a useful current release MR structure first, then use an applicable local project template, and use these examples only as the built-in fallback.

## Minor release with several MRs

```markdown
### Summary

Release v2.3.0 adds dependency caching and fix-branch support and adjusts the default build timeout.

### Compatibility and migration

- **Compatibility:** existing behavior remains supported
- **Migration:** projects with an explicit `BUILD_TIMEOUT` keep their configured value; other projects receive the new default
- **Deprecation timeline:** none

### Added

- **Dependency caching.** Change: a shared job caches dependencies between repeated builds. Impact: repeated pipelines finish faster. Required action: none. !101, [PLAT-101](https://tracker.example/issue/PLAT-101)

- **Fix-branch support.** Change: fix branches use the same verified path as feature branches. Impact: fixes can be validated before merge without separate configuration. Required action: none. !102, [PLAT-102](https://tracker.example/issue/PLAT-102)

### Changed

- **Build timeout.** Change: the default `BUILD_TIMEOUT` increases from 20 to 30 minutes. Impact: large projects time out less often. Required action: check project overrides. !103

### Links

- MRs: !101, !102, !103
- Work items: [PLAT-101](https://tracker.example/issue/PLAT-101), [PLAT-102](https://tracker.example/issue/PLAT-102)

```

## Patch release with a regression fix

```markdown
### Summary

Release v2.3.1 fixes environment cleanup after a canceled deployment.

### Compatibility and migration

- **Compatibility:** the change is backward compatible
- **Migration:** none
- **Deprecation timeline:** none

### Fixed

- **Environment cleanup.** Previous behavior: after a canceled deployment, the cleanup job did not receive the environment name and exited before deleting temporary resources. Change: the environment name is passed to every cleanup path. Impact: temporary resources are removed after canceled deployments. Required action: none. !104, [PLAT-103](https://tracker.example/issue/PLAT-103)

### Links

- MRs: !104
- Work items: [PLAT-103](https://tracker.example/issue/PLAT-103)

```

Describe a regression's cause and effect without personal judgment or unnecessary attribution. Link the introducing MR only when it helps explain compatibility or history.

## Release with a direct commit

A direct commit belongs in the changelog alongside MRs and retains its verified author.

```markdown
### Summary

Release v2.4.0 adds cache-policy selection and fixes a configuration example.

### Compatibility and migration

- **Compatibility:** existing behavior remains supported
- **Migration:** none
- **Deprecation timeline:** none

### Added

- **Cache-policy selection.** Change: `CACHE_POLICY` accepts `pull`, `push`, and `pull-push`. Impact: projects can select a mode without copying the job. Required action: none. !105

### Fixed

- **Configuration example.** Previous behavior: the example used an obsolete variable. Change: the example now matches the current schema. Impact: users can copy it without manual correction. [`0123456`](https://gitlab.example/platform/ci/example-templates/-/commit/0123456789abcdef0123456789abcdef01234567)

### Links

- MRs: !105
- Direct commits: [`0123456`](https://gitlab.example/platform/ci/example-templates/-/commit/0123456789abcdef0123456789abcdef01234567)

```

For a direct commit, resolve a GitLab username only from an exact verified email match. Otherwise use the Git author name without guessing.

## Key rules

- Apply `references/changelog-register.md` to every item: one user-visible behavior change at or below about 200 characters, no "X, not Y" contrast framing, follow-up commits folded into their component MR item, per-artifact reachability, and a 2-6 word bold heading.
- Begin every item with a bold summary followed by a period.
- State the verified change, impact, required action (if any), and source. A required action is something the consumer team does in its own project or configuration; internal follow-ups of the releasing team (bumping a default variable or pin in a template repository, removing a workaround, running internal checks) are not required actions: put them in the runbook or a follow-up task, not in the release notes or the announcement.
- For a fix, state the previous behavior, correction, and user-visible effect.
- Remove empty changelog sections.
- Always include compatibility and migration, even when no action is required.
- Link a direct commit by its seven-character SHA and full commit URL.
- Include contributor and reviewer sections only when the current description or local template already uses them; otherwise omit both the section and its thank-you line.
- When a people section exists, collect contributors from every non-merge commit author in the exact release range.
- When a reviewer section exists, collect reviewers from approvals and human discussion or note participation across all component MRs.
- Deduplicate each list by verified username, then normalized email or name, and obtain the user's interactive approval of both final lists.

## Short announcement

```markdown
## example-templates v2.4.0 released

### Highlights

- Cache policy can now be selected without copying CI jobs
- The configuration example now uses the current variable name
- Existing projects continue to work without migration

### Who should act

- Teams with custom cache jobs: check whether the shared template can replace them
- Other teams: no required action

---

[Documentation](https://docs.example.com/example-templates) |
[Releases](https://gitlab.example/platform/ci/example-templates/-/releases) |
[Issues](https://gitlab.example/platform/ci/example-templates/-/issues)
```

An announcement is a short explanation of release outcomes, not a copy of the full changelog. Keep 3-5 important points and only necessary actions. `Who should act` lists only actions the audience (consumers of the released artifact) performs in its own projects or configuration; internal follow-ups of the releasing team (updating defaults or pins in a template repository, removing a temporary workaround, bumping a default image variable in the templates, running internal scenario jobs) stay out because consumers cannot do them. When the release needs no consumer action, the section holds only the no-action line.

## Illustration prompt

```markdown
# Illustration prompt

Horizontal editorial illustration, 16:9, about flexible and reliable CI caching: several independent build streams converge into a shared cache layer and then separate into completed artifacts. Calm technical composition, clean geometric forms, deep dark background, blue and warm orange accents, a sense of order and acceleration. No text, letters, numbers, code, logos, interfaces, screenshots, or recognizable brands.
```

Ask the user to choose `Pixel-art release quest`, `Literary world`, `Neutral abstract systems`, or `Custom`. `Literary world` requires a follow-up choice of book or series; `Custom` requires the intended style. Ground the prompt in one to three verified inventory changes. Do not depict the whole changelog or add claims absent from the inventory.

## Runbook shape

The single stable runbook is `runbook-<project>-v<version>.md`, written for a
human with headings in the language of the release prose, a version section
(boundary, version, derived minimum bump, rationale, evidence signals), compact
gaps, and plain copy-ready `glab` commands for the selected milestone, the MR
update, and the announcement. It ends after the announcement and contains no
merge, GitLab Release, post-merge, or work-item command. Release notes are
exactly the merged MR description, not a rewritten changelog. The runbook has
no history footer and carries no runtime wrapper, `marker-run`, or
`execution-status` annotation; snapshots stay under history.

The announcement is idempotent: an unchanged published announcement produces
no command and states it is already published, a changed one names the note ID
and updates it in place with one `glab api --method PUT` command, and only a
missing one creates a thread. `glab` does not allow `--unique` with `--attach`;
inspect the MR discussion before repeating a timed-out command. A declined
illustration omits `--attach` and states that no artwork ships.

Commands are examples for manual execution only; the skill never runs them.

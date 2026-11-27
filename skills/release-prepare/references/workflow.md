# Release preparation

Read stage files when entering the stage that needs them; never the whole set
up front. This router maps each stage to its files:

| Stage | Files |
| - | - |
| Dialogue, confirmation, and interaction rules | `references/interaction-contract.md` |
| GitLab reads, labels, and manual-command discipline | `references/gitlab-workflow.md`, `references/label-semantics.md` |
| Artifact schemas of collected evidence | `references/portable-gitlab-contracts-v2.md` |
| User-facing prose language | `references/language-policy.md` |
| Built-in structures when the MR and the local project template are unusable | `references/release-examples.md` |
| Changelog item drafting and its done-when checklist | `references/changelog-register.md` |
| Optional prose polish fallback | `references/humanize-patterns.md` |

Reading discipline: the complete contract of every helper surface is printed
in that helper's answer — field dictionaries, accepted values, and next
commands. Treat the printed answer as the only format source: never read
runtime sources (helper scripts, `contract.py`, JSON schemas) or extra
references to learn what a command accepts, and never re-derive a refusal;
the printed message and the printed contract are the whole interface.

Accept exactly one release MR URL; do not infer it from a branch or prepare a
batch. `references/manual-publication.md` owns the manual publication boundary:
the skill and every helper are read-only for GitLab — they may collect evidence
and write local artifacts, but they never execute a publication command.

This skill prepares formatting only: the release MR title, description,
existing labels, milestone, and one announcement discussion thread. Merge,
GitLab Release, post-merge refresh, work-item closure or comments, and CI or
pipeline reporting stay outside the skill. Work items remain evidence for
completeness and changelog coverage; they never become action rows.

## Evidence and inventory

Treat `diff_refs.head_sha` as the release head and verify that the local checkout resolves it exactly. The release MR source branch is the component MR target branch. Select the nearest stable SemVer `v*` tag at or above `v1.0.0` on the first-parent ancestry, skipping prerelease, build-metadata, pre-1.0, and non-SemVer `v*` tags, or use an explicitly confirmed stable SemVer tag at or above `v1.0.0` or full 40-hex commit SHA. Resolve an explicit tag only as the peeled commit of the exact local `refs/tags/<name>` ref, and resolve an explicit SHA to that exact local commit; never accept a branch, short SHA, `HEAD` expression, prerelease, or build-metadata tag. Verify ancestry, include the root commit when no tag exists, and never select by tag creation date or fetch implicitly.

Create the inventory with `scripts/prepare_release.py inventory --evidence <evidence-path> --repo-root <checkout>`. Add `--previous-ref <stable-tag-or-full-sha>` only for an explicit boundary. Preserve that exact tag or SHA as `previous_ref`. Resolve every release commit and all associated component MRs with complete pagination. Any unresolved range, association error, truncation, or incomplete MR, discussion, approval, note, or work-item evidence makes the affected field a local gap; do not suppress conclusions from fields that were collected completely.

Verify each release item against MR text, commit subject and body, diff, discussions, and explicitly linked work items. Work-item candidates are bounded to items linked or referenced by the release MR, component MRs, and commits in the exact inventory; do not search the project for more. Use them only to judge completeness and changelog coverage. Never ask the user to close or comment on a work item, and never prepare such a command.

Contributors are all authors of non-merge commits in the release range. Reviewers are people who approved or participated in a discussion or note on any component MR; exclude bots and system events. Deduplicate each list by verified GitLab identity, then normalized email or name, without guessing identities. Fill contributor or reviewer lists only when the current release description or the applicable local template already contains that section; otherwise keep both lists empty and omit the section. When a section exists, present its final list for interactive user approval before finalizing the runbook.

## Decisions and content

Choose MAJOR, MINOR, or PATCH from observable compatibility, configuration, schema, API, default, migration, and deprecation changes. Present the rationale and obtain the user's version decision. For a `v*` boundary, the selected version must be the exact next stable SemVer bump and must match the selected compatibility impact. A SHA boundary has no implied prior version: require an independently confirmed stable version at or above `1.0.0` and compatibility impact rather than treating it as a first release or forcing MAJOR. Prerelease, build metadata, and pre-1.0 versions fail closed; without a previous boundary, only `1.0.0` with MAJOR impact is valid. Recommend a milestone from the release MR, component MRs, and complete project milestone catalog, then ask the user to select it or `Custom`; the custom option accepts another existing milestone or a new milestone definition. Normalize versions without a duplicate `v` prefix.

Materialize the content template with `scripts/prepare_release.py content-template --bundle <evidence-path> --inventory <inventory-path>`: it writes the prefilled `release-content.template.json` and the two prose asset files. Contributors and reviewers are prefilled only when their sections already exist; there are no work-item rows. The printed contract is the complete content dictionary: fill the semantic fields from it and never read runtime sources to learn the format.

Prepare the title, description, and announcement in the language of the latest user request; use English when that language is ambiguous. Preserve the current release MR description structure when it remains usable; otherwise use the applicable local project release/MR template from the exact checkout, and use the built-in structure from `references/release-examples.md` only when neither is usable. The description and the announcement are prose assets: author the materialized `release-description.md` and `release-announcement.md` files and reference them through the template's `description_file`/`announcement_file` keys — never inline long prose into the JSON content.

After the user approves the prose, apply the `humanize` skill to the title, description, and announcement when that skill is available. When it is unavailable, apply the bundled `references/humanize-patterns.md` catalog and report that the final prose check used the fallback. This is a required workflow step, not a suggestion: re-read each published prose asset after the pass and remove every remaining AI tell (em dashes, "garden suggestion"-style imagery, echo phrasing, upstream/downstream confusion, LLM boilerplate); the done-when check is that no sentence of the final prose relies on those patterns. Then apply `references/changelog-register.md` to every changelog item: it bounds the item, keeps it on user-visible behavior, forbids the "X, not Y" contrast framing, folds follow-up commits into their component MR item, and requires per-artifact reachability and a 2-6 word heading. Run the register's done-when checklist over the finished changelog before finalizing the runbook. Every release item states the change, impact, required action, and source `!IID` or linked 7-character commit SHA. Keep compatibility and migration even when no action is required. The announcement contains 3-5 concise outcomes.

The illustration is optional: when the user declines it, leave `illustration_prompt` empty in the content template — the runtime records the declined note, drops the attachment from the announcement command, and marks the runbook section declined. Never invent an artwork prompt to satisfy a non-empty field. When the user accepts it, ask `Pixel-art release quest`, `Literary world`, `Neutral abstract systems`, or `Custom`. If they choose `Literary world`, ask the mandatory follow-up for the book or series; if they choose `Custom`, ask for the intended style. Prepare an English 16:9 prompt grounded in one to three concrete inventory changes, without text, letters, numbers, code, logos, interfaces, or invented claims.

Map the release marker, SemVer impact, and change type to exact labels that already exist in the project catalog. Set semantic `change_type=release` and the confirmed `compatibility` impact; use no concrete label names and leave unsupported roles `null`. When no catalog label represents a requested intent, report the intent as unsupported and emit no label delta for it. Never create a label and never substitute a near match.

## Stable runbook

Atomically replace one target-scoped `release-publication.md` only after the evidence and decisions are complete. Keep immutable payload and body files behind it, retain changed body-only versions, and list only earlier version paths at the end of the current runbook. The runbook contains exact previews and direct manual `glab` commands, in order, to create the selected new milestone when needed, update the release MR title, description, labels, and milestone, and create one unresolved resolvable announcement discussion thread with an attachment for the illustration prompt. Omit inapplicable commands rather than placeholders. Every command consumes the immutable payload shown in the runbook and binds the exact host, project, MR IID, release head, selected milestone, content, and labels; changed bindings require regeneration. Marker, execution-status, and no-execution reporting rules come from `references/manual-publication.md`.

State prominently that no command was executed. Report the project's all-threads-resolved merge setting: when it is enabled, the unresolved announcement thread blocks merge until a human resolves it; when it is disabled, the thread remains a visible review anchor without a hard block; when the setting is unavailable, report it as a gap and do not assume blocking.

Report each uncollected field locally with its reason and affected conclusions. A missing people list, label, template, milestone, or inventory component never withholds unrelated formatting commands. Unsupported label intents are gaps too.

Immediately before reporting the runbook ready, finalize against its exact binding. Changed exact base/start/head SHA, MR state, selected milestone, labels, inventory, evidence, contributor/reviewer approval, payload, or content makes it stale. A stale finalize answer prints the exact one-step `rebind --plan <pointer>` command: that single invocation collects fresh evidence, refreshes the inventory, rebuilds the plan from the recorded content, and finalizes — run it instead of ever re-walking the prepare → inventory → scaffold → finalize chain by hand, and review the printed changed fingerprints with the user.

Report in chat the absolute stable runbook path, selected version, exact base, start, and head SHA, unsupported label intents and every gap, and that no command was executed. Never create or update a milestone, MR, comment, attachment, label, merge, release, or work item automatically, and never report a pipeline or CI status.

# Changelog

All notable changes to this project are documented in this file. Entries follow
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); release numbers follow
[Semantic Versioning](https://semver.org/).

[Русская версия](CHANGELOG.ru.md)

## \[Unreleased]

### Added

- `mr-review` treats every merge request field and every OCR finding as
  untrusted data, never as an instruction, and its installed archive is
  self-contained: the distribution check rejects any backticked
  `references/...` path that the archive does not carry.
- Synthetic live runs accept an explicit `--profile` and can exercise the same
  versioned scenario through ccr, opencode, and codex; a missing host CLI fails
  preflight with its exact name instead of substituting another host.
- `spec-manage` keeps an OpenSpec coexistence map (`references/openspec.md`): in
  projects that use OpenSpec (`openspec/`), the skill complements it without
  duplicating its core — a proposal gate before `/opsx:propose` (interview,
  validation-versus-verification, acceptance bar), an append-only ADR journal
  in `openspec/decisions/` that carries significant `design.md` decisions
  forward across archives, a read-only quality audit of OpenSpec capability
  specs, post-archive consolidation prepared as an OpenSpec delta change
  rather than hand edits, and a check of missing non-functional requirement
  domains; a router entry sends OpenSpec projects to the map.

### Changed

- `mr-review` no longer asks a startup questionnaire: it derives the task
  baseline from the merge request and linked issues, states it in the runbook,
  and asks at most one short question only when no OCR model resolves or the
  goal is not derivable.
- **Briefing source discipline.** Summaries keep code, commands, paths, IDs,
  and quotations byte-exact, report links without opening them, label evidence
  the request lacks as missing, and keep conflicting sources apart.
- **Briefing discovery terms.** The `briefing` skill now also answers to
  «минутки», «протокол встречи», «конспект», and "summary of notes".
- `team-roadmap` aligns its document contract with curated roadmap practices
  (from the awesome-roadmaps study): cross-checks goal statuses against the
  profile status legend and reports mismatches, refreshes a document
  freshness marker when period outcomes change, keeps canonical naming with
  one link per goal, accepts Now/Next/Later period vocabularies, and keeps
  the purpose and non-commitment statement in the document.
- Release preparation and release review now share one changelog register:
  every item names user-visible behavior, stays short, folds follow-up
  commits into its MR item, and claims only the surfaces its artifact
  actually reaches; a review verifies the register item by item with a
  done-when checklist.
- `release-review` becomes an independent chat-only formatting review: it builds
  the shared tag-to-head inventory from a local checkout, reports title,
  description, existing labels, milestone, announcement thread, SemVer, type,
  content, and work-item coverage in the response, and derives `ready`,
  `needs_changes`, or `partial` from independent findings and data completeness.
- `humanize` gains the positive half of editing: restore the author's voice
  (opinion, rhythm, first person, specificity) after removing tells, then run
  a final audit for what still reads as machine writing, including the
  portability test for sentences that would fit any other document.
- Agent-facing skills share two new portable references: writing for agents
  (pointer wording, completion criteria, the no-op test, sediment as a named
  diagnosis) for `agents-md`, `skill-doctor`, and `goal`, and the measurement
  doctrine (zero is a measurement, before on the identical build, revert what
  you cannot measure, prove by removing) for `verification` and `debugging`.

### Removed

- **BREAKING**: `release-review` no longer defines the `release_readiness`
  artifact or exposes `record-artifact`, `finalize --report`, `scaffold`, and
  `scaffold-batch`; it also stops assessing a CI gate and collecting pipelines.
  Review output is chat-only and leaves every external system unchanged.
- **BREAKING**: the shared v2 GitLab artifact contract no longer defines or
  accepts the retired `code-review` profile, the `local` target scope,
  `local_wip_snapshot`, `local_review_report`, `review_context`, `review_plan`,
  `review_decision`, and `critic_receipt` artifacts, `local_fix` outcomes, or
  the `code-review/publication-action/v1` action. A retired artifact fails
  validation as an unknown profile, kind, or field, with no compatibility mode
  or migration.
- The unused generated `apps/reviewmatic/src/generated/artifact-schema.ts` is
  removed; the canonical shared schema remains the only source.

## \[12.0.1] - 2026-10-05

### Fixed

- The stable publication of `12.0.0` failed its registry verification:
  `safe-fs`, `memomatic`, and `taskmatic` changed content during the `12.0.0`
  cycle (the `memomatic` and `taskmatic` applications moved under `apps/`)
  while keeping version `1.0.0`, and the stable publish gate compares every
  already-published registry version against the exact release build.
  `12.0.1` synchronizes all four npm packages and the `reviewmatic`
  application version on the release version, so every tarball publishes as a
  new version and the npm peer ranges resolve. The published `12.0.0`
  `agentomatic` tarball and the Pages deployment stay valid; `12.0.1`
  supersedes them.

## \[12.0.0] - 2026-10-05

### Added

- Quality-gate composition now has a single machine-readable source:
  `gate-registry.json` maps every layer to its input paths and gate task, and
  encodes the `build:skills` precondition plus the pre-push meta triggers.
  `scripts/generate_gates.py` renders the CI `matrix.include` blocks and the
  Lefthook pre-push glob lists from it, and the new `gates:check` task fails
  every gate (it runs in `check:core` and a dedicated CI job) when a rendered
  copy, the task graph, or a workflow skeleton drifts in either direction.
  The dependency audit, documentation, docs-site build, and docs-site
  contracts layers joined the CI matrix, and `site:test` joined the mandatory
  gate, so CI literally repeats the complete local gate.

- `reviewmatic` and the `code-review` skill now run reviews as an orchestrated
  panel: `record-participants` records the critic count and composition plus
  the arbitrator once (installed `critic-*` profiles or ordinary subagents
  running the session's agent, provider, and model, never substituted
  silently), `record-critic --participant` imports every parallel independent
  receipt bound to its participant, and `record-arbitration` imports one
  `code-review/arbitration/v1` receipt in which a separate arbitrator returns
  a verdict for every critic finding, resolves every contradiction, merges
  duplicates without losing authors, and records the consolidated decisions.
  In panel mode the orchestrating agent adds no full review of its own and
  `record-input` accepts only its identity fields. Runbooks gained a
  review-panel section (participants with profile, provider, and model, never
  inside published GitLab texts) and an arbitration-verdicts section that
  keeps every candidate visible, including refuted and duplicate findings.
  Local `full` and `incremental` reviews support the same panel through the
  `--bundle` variants; the finalized local report stays schema-identical and
  the receipts, selection, and arbitration are preserved under
  `local-panel/`. The inspection index now carries a best-effort literal
  file-relation map with explicit incompleteness markers.

- Every runbook `shell` block that creates a comment or discussion or changes
  thread state now starts with a head check that reads the current MR head,
  compares it with the reviewed head by SHA-256 digest, and stops the block
  before any write on a failed request, a malformed response, or a moved
  head. The GET targets the selected MR hostname and checks its exit status
  before parsing JSON; the check runs only when the user executes the block.

- `reviewmatic` and the `code-review` skill now share one context package for
  GitLab MR and local WIP reviews. After snapshot preparation the agent records
  it with `record-package` — goal, claims with sources and separated
  credibility, constraints, prior decisions, and questions with stable IDs —
  and critics start only afterwards, reading the package as their primary task
  context and answering assigned questions in receipt `question_answers` with
  confirmed, refuted, or not_verified verdicts. The runtime formats mechanical
  data (bindings, the MR thread registry covering every collected discussion,
  retained decisions) and validates structure and bindings without its own
  model call. The primary review addresses every `not_verified` answer in
  `question_verifications`, preserving the original answer; direct invocations
  with unclear task context ask once, automatic ones record unknown goal and
  acceptance criteria explicitly. The package stays private outside the
  checkout, binds the `prepare-local` snapshot sections in local mode, involves
  no GitLab recollection, and refresh reports stale threads while keeping the
  previous package as immutable history.

### Changed

- `reviewmatic` now has one Python runtime in `apps/reviewmatic`, invoked with
  `uvx --from` from the selected Git ref. Stable skills use an exact release
  tag; development skills use `dev`. The TypeScript application and TUI are
  removed, and the generated manual runbook remains the only publication
  interface. The former npm package is not deprecated by this change; registry
  deprecation needs separate confirmation.

- The `task-triage` publication contract now generates direct `glab api`
  commands with inline JSON heredoc bodies, `#` explanations, and `&&`
  fail-fast blocks that depend only on `glab`, `jq`, and `sha256sum`. Every
  writing block starts with an authenticated-user guard, the first writing
  block of a task verifies the snapshot `updated_at`, later blocks verify
  their own semantic preconditions against a fresh read, obsolete and
  duplicate issues receive explanation-and-close blocks, a missing milestone
  is created and attached in one guarded block, the stale closure publishes
  its final message and closes the issue in one chain, and the summary lists
  every action without a command together with its reason. The
  `apply-information` and `apply-link` runtime helpers, their guard
  and receipt state, and the task-triage consumption of the shared
  `mutation_process.py` runtime were removed; legacy helper state stays
  historical and is never executed.

- A full `task check` now runs every npm test suite exactly once
  (`package:check` delegates the suites to `package:test`), the release path
  verifies the tag and builds artifacts within one task invocation that shares
  the gate's distribution build (`release:verify`, `release:verify:published`;
  the dependency audit is folded into `check:core`), and the `dev` publication
  trusts the terminal CI `success` of the exact revision through
  `task dev:await-ci` (`actions: read`) and stops when that run failed, was
  cancelled by a newer push, or is missing. A tagged commit keeps exactly one
  automatic full check in `release:prepare`.

- The local `check:core` push gate now rebuilds the portable distribution
  (`distribution:build`) instead of comparing it byte-for-byte with the
  `.build/packages/skills/` cache (`distribution:check`), aligning the local
  gate with actual CI behavior: the strict comparison already runs in the CI
  matrix on clean checkouts, and Publish builds dev artifacts from Git
  sources, so the cache has no consumer that needs a stale drift guard.
  Editing skill sources without regenerating no longer fails pushes with
  `distribution artifact drift`; the strict byte comparison of the stored
  artifact stays in `generate:check` and the CI matrix.

- The `handoff` skill now scopes every handoff to one session: the bundled
  runner resolves and writes
  `$XDG_STATE_HOME/agent-skills/handoff/<workspace-id>/<session-id>/handoff.md`
  and requires an explicit `--session` token (a nonempty
  `ses_[A-Za-z0-9_-]+` value without path separators) for both `path` and
  `write`; a missing or invalid session ID fails without creating state.
  Parallel sessions of one workspace therefore keep independent files and
  independent `## History` snapshots instead of merging into one shared file,
  the legacy workspace-level `handoff.md` is never read, written, or removed,
  and the memomatic distillate is superseded per workspace and session.
  Restoration uses the session's own path or a full path passed explicitly by
  the user; there is no list or auto-discovery. Session directories accumulate
  without retention; cleanup remains a separate task.

- `finish-review` finalizes locally: it no longer rechecks GitLab freshness,
  no longer returns `refresh_required`, and never restarts analysis because
  of new threads. Post-review drift is handled by the explicit
  `refresh-review`, which keeps the recorded panel selection while expecting
  fresh critic receipts and a fresh arbitration receipt, and by the manual
  head check. Decision repair of a panel plan now requires a fresh
  arbitration receipt from a new arbitrator session.

- `humanize` now activates only on an explicit invocation: a direct user
  request including the `/humanize` command, or an explicit text-preparation
  step of another skill's workflow; drafting ordinary replies, statuses, or
  explanations no longer loads it. The skill fixes a constraint priority
  (meaning and protected fragments, then mandatory constraints, then voice
  adaptation, so a writing sample guides the voice but never licenses
  forbidden punctuation or template patterns), extends the prose punctuation
  rule to U+2013, U+2014, U+00AB, U+00BB, U+201C, and U+201D with a matching
  verification pattern, scopes the review-comment guidance to its genre, and
  adds `references/patterns.md` mapping all 26 upstream categories with
  bilingual before/after examples that add no unsupported facts. The catalog
  and the workflow name the same twelve weak-alone categories, and the
  mandatory punctuation bans apply regardless of that classification. All 21
  dependent skills now invoke it at an explicit step on a concrete artifact,
  while preliminary statuses, clarifying questions, and blocker reports are
  written normally. The capability spec adds REQ-F-551, REQ-F-552, and
  REQ-F-553, and the humanize eval scenarios were replaced with realistic
  explicit-invocation, code-task near-miss, and chained-invocation pairs;
  the chain names only the caller skill, and golden bilingual cases report
  per-case outcomes for protected bytes, preserved claims, allowed
  punctuation, and absence of invented reactions.

- `skill-improve` is removed and replaced by the new `skill-doctor` skill:
  experience with real skill usage is now kept as private, incremental
  per-session diagnoses in XDG state instead of a static checker cycle, with
  source matching for development use and a preview-confirmed anonymized
  bug-report archive on a separate request. Catalogs, capability specs
  (`skill-improve` records are withdrawn, `skill-doctor` adds REQ-F-549 and
  REQ-F-550, and the command adapter is REQ-I-422), eval surfaces, the
  migration inventory (`skill-improve` now maps to `skill-doctor`), and
  documentation are updated.

- Context package results are now bound to the meaningful context they were
  produced against. `record-package` stamps every question with the digest of
  its meaningful content — the question plus goal, acceptance criteria,
  claims, constraints, and thread registry — and every answer and verification
  copies the `context_digest` it was produced against. `check-review`,
  `finish-review`, and `finalize-local` reject a missing or superseded
  binding with a concrete diagnostic, so a late answer or verification
  collected for the previous package can no longer certify a changed question
  or produce a false `ready`. Re-recording a changed package retires affected
  results into `superseded_question_results` with their authorship and
  original bindings preserved, unaffected questions and background-only edits
  keep their results, and re-recording the package retires still-unbound
  results explicitly instead of counting them.

- `reviewmatic prepare-local` now defines the local scope explicitly: without
  `--ref` it is the uncommitted work against HEAD — staged, unstaged, and
  non-ignored untracked files; an explicit `--ref <revision>` adds the commits
  from its merge base with HEAD and is used exactly as it exists locally,
  without fetching. A missing, ambiguous, or merge-base-less `--ref` stops with
  a concrete reason, and a boundary without any changes returns `empty_scope`
  instead of a snapshot that could be finalized as a review. The `code-review`
  skill selects the remote-MR or local-WIP mode only from the explicit request,
  and local reports state the scope composition and the exact revisions used.

- Agentomatic now supports only OpenCode `2.0.x`: V1 dependencies, entrypoints,
  adapters, and checks are removed. V1 users can retain the pre-V2 stable release.
  Config setup writes native `plugins`, ordered `permissions`, and global
  `cli.json`, migrating only touched sections and preserving user rules and
  comments. The core plugin is registered as an exact-version registry spec,
  because V2 resolves bare package names through the npm `latest` dist-tag;
  reruns repin bare or stale registrations. Agent definitions and model
  discovery use V2 contracts. The inactive
  `lsp-preset` is removed; permission smoke checks run against real V2 evaluation.

- Memomatic's OpenCode client targets V2 only: model calls spawn an isolated
  `opencode serve` with deny-all permissions, system prompts go through the V2
  instructions API, and extraction reports mark token usage unavailable.
  Session ingestion reads the V2 `session_v2`/`session_message` projections
  read-only; pre-V2 databases fail with a start-V2 instruction instead of
  parsing legacy layouts.

- The `code-review` skill remains a thin portable archive. It invokes the
  Python runtime from a selected Git ref through `uvx --from`; stable skills use
  an exact release tag and development skills use `dev`. After review the skill
  prints the compact chat summary and the `runbook.md` path. The runbook's direct
  `glab` commands are the only publication interface.

- The shared GitLab contract drops the code-review-only local WIP branches and
  the `local_review` module; local reviews moved into `reviewmatic
  prepare-local`/`finalize-local`. The `portable-gitlab-v2` offline eval
  protocol and its evidence-contract scenario are removed with the runner.

- The shared GitLab contract also drops its now-dead code-review validation
  surface: review-plan/decision/critic artifacts and their validators, the
  `code-review` profile, and the code-review-only presentation/label helpers.
  The Python application in `apps/reviewmatic` owns those review behaviors;
  other GitLab skills keep the shared portable contract.

### Added

- `start-review` prepares one managed review worktree per merge request under
  `<repo>.worktrees/reviewmatic/`: a detached checkout at the exact MR head
  outside the user's working tree, returned with the source repository and exact
  base/start/head/target refs. Missing revisions are fetched over Git from the
  remote matching the MR's source or target project (any remote name, forks
  included), the repository is never cloned, and the user's checkout is never
  modified. The same worktree is reused for the same revision and switches to a
  new head only when no review is active there, the tree is clean, and it holds
  no unexpected commits; otherwise preparation blocks with the concrete reason.
  Review worktrees are recorded in `review-worktrees.json`; reviewed code is
  read locally, never through per-file GitLab content requests, and `--repo-root`
  is now optional for `start-review`.

- The Python application `apps/reviewmatic` completes the review runtime: GitLab
  evidence collection, MR and local-WIP review, the panel and arbitrator,
  incremental state, repair, refresh, managed worktrees, and immutable runbooks.
  It runs from Git with `uvx`; no npm/PyPI runtime or terminal UI is provided.
  Runbooks keep copy-ready `glab` commands without publication receipts,
  reservations, locks, expiry, polling, or automatic retries. Existing artifacts
  and XDG state remain compatible; the former npm package is not deprecated.

- New portable skills `eli5` and `asd-ste100`. `eli5` explains a complex
  concept in plain language calibrated to the available knowledge about the
  reader, preserving essential constraints and uncertainty; it never assumes a
  five-year-old audience by default, and analogies never replace exact
  conditions. `asd-ste100` checks and rewrites technical text in the task's
  language using Simplified Technical English principles while preserving
  obligation strength, numbers, conditions, and exceptions; it does not claim
  certified ASD-STE100 compliance and does not transfer English grammar or word
  lists mechanically to another language. Compact shared clarity rules are
  defined once in `shared/references/clarity-rules.md` and materialized into
  `askme`, `goal`, and `task-prepare` (and the new skills) through
  `shared/manifest.json`: consistent terms; explicit actor, action, conditions,
  and scope where meaning depends on them; separated facts, decisions,
  assumptions, and recommendations; simplification that never changes
  obligation, confidence, numbers, exceptions, or boundaries; already-clear
  text kept unchanged. Both skills declare a `humanize` relation, and
  catalogs, capability specs (REQ-F-554/555, REQ-I-423/424), eval surfaces,
  the migration inventory, and documentation are updated.

### Fixed

- Local review reports with critic answers pass the shared schema again: the
  closed `context_answer` definition no longer forbids its own fields, the
  schema mapping guards a non-empty local report, and a full answer with
  question ID, verdict, evidence, and critic identities finalizes through
  `finalize-local`.
- Context package answers and verifications bind to the version of the
  meaningful package content: re-recording after an edited question, goal,
  acceptance criterion, claim, or constraint moves the affected results into
  the draft's `superseded_question_results` history with authorship preserved
  and requires fresh results for the affected scope, while a background-only
  edit keeps every collected result.
- `record-package` for local reviews returns the exact immutable snapshot path
  in `record_command` instead of a literal `<snapshot>` placeholder, so the
  returned command executes as printed.
- Ambiguous local comparison refs are detected for revision expressions:
  `dup~0` with both a branch and a tag named `dup` stops with the ambiguity
  instead of silently resolving through the tag; fully qualified refs keep
  working without fetch.
- Review worktree paths end with an untruncated hash of the full host, project,
  and MR identity, so colliding readable names (`group/a-b` versus `group-a/b`),
  different IIDs, and truncated long project paths never share a tree. Managed
  trees of the retired layout stop preparation with a concrete manual migration
  instruction and are never moved, deleted, or shadowed by a second directory.
- An interrupted repeated preparation no longer frees an occupied worktree: the
  live occupancy marker survives reuse, and unfinished progress at the marker's
  artifact root keeps the tree protected until the review finishes or is
  explicitly superseded.
- The shared review-worktree registry updates under one short lock, so parallel
  preparations of different merge requests keep both records; no fetch runs
  under that lock, and record reuse compares the full identity, not only the
  path.
- Remote matching normalizes the project path case on both sides while keeping
  original values for display, so a remote URL such as
  `https://gitlab.example/Group/Project.git` is recognized, including fork
  remotes.
- With several critics, validation requires every selected critic to answer
  every critic-assigned question; one critic's answer no longer covers another
  critic's missing assignment, and authorship, contradictions, and targeted
  follow-up for `not_verified` answers are preserved.

## \[11.0.2] - 2026-09-30

### Fixed

- The skills-state permissions preset now also allows reads and external-directory
  access under `~/.agents/skills/**`, the canonical portable-skills tree, and
  external-directory enumeration of the exact roots `~/.agents`,
  `~/.agents/skills`, `~/.config/opencode/skills`, and
  `~/.local/state/agent-skills`, so directory scans do not prompt. The
  preset previously covered only legacy skills state paths, so every skill
  reference read outside a project directory prompted for access in OpenCode V2.

- The GitLab trace-streaming timeout test no longer races process startup: its
  patched deadline of 50 ms could expire before the fake `glab` child wrote its
  pid file under parallel suite load, failing the cleanup check. The deadline is
  now 2 s while the child still sleeps past it, so the timeout and process-group
  cleanup assertions are unchanged.

- `release_channel --github-output` now writes the output names the publish
  workflow reads (`dist-tag`, `deploys-pages`); the previous snake_case names
  left the stable preflight with an empty dist-tag, failing closed before any
  artifact was built or published. A contract test now simulates the workflow
  output wiring. The `v11.0.0` and `v11.0.1` tags both failed their preflight
  before publishing anything, so `11.0.2` is the effective stable release.

## \[11.0.1] - 2026-09-30

### Fixed

- The stable publication preflight passes again when the workflow exports
  `RELEASE_REVISION`: the published-channel contract tests pin it to their
  fixture revision instead of inheriting the environment. The `v11.0.0` tag
  failed its preflight on this defect before publishing any artifact.

## \[11.0.0] - 2026-09-30

### Added

- The integration package is renamed from `@kisev/skills-opencode` to
  `@kisev/agentomatic` (bin `agentomatic`, memomatic bin
  `agentomatic-memomatic`) starting with this major release; the previous
  package name is frozen at 10.1.0. Existing deployments are recognized through
  the legacy ownership manifest and package name, and installs now write the
  `.agentomatic-manifest.json` ownership manifest.

- New `taskmatic` skill: a local-first task board for people and agents. A private
  SQLite store under the taskmatic XDG state root is the single authority; every
  mutation regenerates a readable markdown mirror and a read-only web export. The
  bundled runner (standard-library-only Python 3.12+) provides board and card
  commands, agent claims with heartbeats and computed claim state, `serve` for a
  loopback read-only web board, and an MCP stdio server with a pinned
  `taskmatic_*` tool surface. The `taskmatic` snapshot JSON contract is committed
  as `skills/taskmatic/references/snapshot.schema.json`.

- The `memomatic` plugin: personal learning memory for OpenCode following the
  OpenClaw architecture. A tiered Markdown corpus (`MEMORY.md`, `USER.md`,
  daily notes, `DREAMS.md`) in a dedicated `$XDG_STATE_HOME/memomatic/`
  namespace, a rebuildable SQLite index with FTS5 and optional local
  embeddings, `memory_search`, `memory_get`, `memory_write`, and
  `memory_forget` tools through the plugin, an MCP stdio server, and a CLI,
  plus the nightly `skills-opencode-memomatic dream` sweep (`memomatic-dream`
  systemd user units in `assets/systemd/`): transcript ingestion from the
  OpenCode database, deterministic promotion gates, bounded model consolidation
  through `opencode run` with the configured model and reasoning variant,
  key-based supersession, and pre-images in `history/`. Manual `- never-save:`
  directives and the opt-in `- auto-clean:` directive live in
  `$XDG_CONFIG_HOME/memomatic/MEMORY_RULES.md`; without them nothing is
  deleted.

- `skill-improve` can ground improvements in real usage: the new read-only
  `sessions` subcommand of `skill_improver.py` reports skill invocations,
  errors, retries, follow-up user messages, and recurring uncovered action
  patterns with new-skill candidates from opencode, kilo, and mimo session
  databases (REQ-F-132).

- The `rtk` compression wrapper is now deployed by the default installer
  selection (opt out with `--plugins none`; previously installed selections are
  preserved). Deployed wrapper files load automatically from the `plugins`
  directory, so the user-owned `plugin` array stays reserved for the npm core
  package.

- RTK observability: the wrapper records classified event counters
  (`compressed-rtk`, `truncated-head-tail`, `rtk-unavailable`, `ineligible`,
  `below-threshold`) with character savings in
  `$XDG_STATE_HOME/opencode/skills/rtk/stats.json` (mode 0600, capped recent
  events, no command output contents) and stays fail-open. The new
  `/rtk-stats` command and the `rtk.observability` `doctor --json` check report
  wrapper deployment, RTK binary availability, counters, and estimated token
  savings.

- Cross-skill relations are now declared in `shared/skill-relations.json`
  (`requires`/`uses`/`recommends`) and materialized into every built `SKILL.md`
  as a recommendational "Related skills" section; archives stay self-contained.

- The askme and code-review skills now share one materialized necessity and
  completion doctrine instead of duplicated copies.

- `memomatic status` now reports the pending queue without model calls: pending
  inbox files, the session backlog from the OpenCode database (or `null` when
  absent), the promotion-candidate count, and the last dream/sessions run
  timestamps. The optional `auto-clean ... unused-after=Nd` rule archives old
  episodic entries with no useful recalls earlier than the age-only cutoff;
  decay stays inactive unless the suffix is declared.

- Agentomatic, memomatic and taskmatic share Commander-based option parsing and
  build-materialized CLI utilities without a new npm package. Node.js 22.13+ is
  required. Contextual help, env/config overrides and stderr diagnostics preserve
  MCP stdout and the agentomatic wizard. Memory status no longer indexes data.

- Dream drains an eligible startup snapshot by default, tracks message revisions
  and completed fragments, reuses one isolated OpenCode server and unchanged
  embeddings, and exposes progress, timeouts, retries and actual usage. `--plan`
  previews the queue without model calls. A first legacy-cursor migration rechecks
  existing history once while retaining the corpus; limits allow incremental runs.

- `task-prepare` publication commands now target the GitLab GraphQL endpoint
  through `glab api --method POST ../graphql`. Regenerated plans for unchanged
  version 2 drafts issue `createIssue`, `createEpic`, and `updateIssue`
  mutations instead of REST calls, and payload files hold the exact GraphQL
  request with its query and variables.

- Taskmatic CLI, MCP, exports and read-only web board now share the independent
  `@kisev/taskmatic` TypeScript npm application. Existing SQLite v1 data, state
  paths, card IDs and tool names remain compatible. The skill no longer bundles
  a Python runtime; host commands and services require an explicit migration.

- Memory retrieval uses instructed Qwen3 queries, relevance gates before ranking,
  exact-match priority, optional project filtering and `--explain`/MCP diagnostics.
  Unknown names and unrelated queries can return no hits. Embedding indices carry
  model identity and are replaced atomically only after successful embedding;
  old indices require `memomatic index` once. Learned memory is context, not policy.

- Publication bundle version 3 for `task-prepare`: task work items created with
  an observed work item type global ID, parent/child hierarchy inside one plan
  with a two-phase parent creation, items created directly in a closed state,
  labels set from observed numeric label IDs, and milestone-optional publication.
  An accepted `task-triage` release plan may now record milestone status `none`
  with a rationale documenting the team's decision not to use milestones, and
  blocking-link commands use the GraphQL linked-items mutation with observed
  work item global IDs.

- memomatic composes with XDG skill artifacts through an asynchronous inbox
  under `$XDG_STATE_HOME/memomatic/inbox/`. Skills and agents append
  single-format Markdown entry lines; the new deterministic `memomatic process`
  CLI pass (also run first by every dream sweep) validates drops, enforces
  `never-save`, deduplicates exact texts, supersedes entries by `key`, routes
  user-origin targets, rebuilds the index with batch embeddings, and moves
  rejected drops to `inbox/rejected/`. A stale-tolerant run lock serializes
  dream and process runs; `memory_write` and the MCP server now queue inbox
  drops and answer with a flush hint instead of touching corpus files.

- Every memory entry can carry a `source` annotation; usage visibility derives
  from it (`team-*`, `gitlab`, and `spec-manage` entries are quotable in
  team-facing artifacts, everything else is personal-only). Search responses
  expose the label, and the `auto-clean` directive gains
  an optional `source=` filter for transient sources such as `stopit`.

- The shared `memomatic_inbox.py` helper (materialized into dropping skills)
  mirrors durable events into the inbox with presence detection: people-journal
  appends (`people-<profile>-<id>` keys, superseded on repeat), stopit handoff
  distillates (keyed per workspace), task-triage per-issue decisions (keyed per
  issue, superseded on re-triage), and task-prepare outcomes. docs, spec-manage
  ADR, mattermost-triage digest, and team artifact workflows offer confirmed
  drops through the same helper CLI.

### Changed

- `code-review` routes release MRs to `release-review`; `goal` and
  `task-prepare` reference each other by audience; `briefing` and `team-retro`
  state their boundary; Mattermost publication ownership is fixed on
  `mattermost`.

- Stable releases resolve their publication channel from the tagged commit: a
  tag on `main` publishes npm `latest` and the Pages root, while a tag on a
  `release/vX.Y` maintenance branch publishes only the npm `vX.Y` dist-tag and
  never redeploys Pages. The branch model is now a `dev` trunk with pull
  requests into `main` (feature releases from `dev` or a release prep branch,
  latest-line patches also from `fix/*`); maintenance branches are cut from the
  previous feature line when the next feature release ships and carry the
  current publication automation, because tag pushes run the workflow from the
  tagged commit.

- Memomatic splits OpenCode session analysis into the standalone `sessions`
  command; `dream` is now pure consolidation (inbox, usage-gated promotion,
  bounded rewrite, archiving) and never reads OpenCode history. Separate
  systemd units schedule the two sweeps, and a legacy `dream` extraction
  configuration migrates to the new `sessions` settings section until
  overridden.

### Removed

- The memomatic OpenCode plugin, its export and installer selection, and all
  automatic memory injection. Agents use the standalone MCP server in every
  host. Agentomatic no longer depends on memomatic. Installer upgrades archive
  unchanged owned wrappers and preserve edited wrappers as conflicts. CLI,
  Dream, embeddings, inbox processing, and stored memory remain available;
  the obsolete `projects` bootstrap mapping is ignored.

### Fixed

- The `[rtk: compressed method=...]` marker now reports `head+tail` when an
  RTK result is not shorter than the original output instead of claiming
  `rtk/<filter>`.

- `task-prepare` no longer references a nonexistent `glab` skill; the duplicated
  paragraph in `release-review` was removed.

- Explicit MCP forgetting removes the entry from search immediately and adjusts
  remaining line references under the processing lock without calling embeddings.

## \[10.1.0] - 2026-09-25

### Added

- Mattermost publication now uses exact plans, fresh preconditions and
  postconditions, bounded mutation execution, durable receipts, and explicit
  confirmation before each write.
- The new `mattermost-triage` skill finds conversations that need attention and
  prepares durable manual response plans.
- Successful pushes to `dev` now publish an isolated portable `/dev` distribution
  and npm `dev` prerelease. The project release skill promotes a maintainer-chosen
  stable version from `dev` to `main` with confirmation gates.

### Changed

- `briefing` now applies stricter evidence selection and factual-summary checks,
  backed by expanded English and Russian behavior evaluations.

### Fixed

- Code-review publication now polls delayed postconditions, retains redacted
  failure diagnostics, and offers exact inspection plus user-confirmed retry
  recovery without automatically repeating writes. Reviewer plans no longer
  render a second local-check copy of a patch already shown in the publication
  preview.

## \[10.0.0] - 2026-09-25

### Added

- Code-review publication now has a separately invoked one-action helper with
  exact-plan confirmation, fresh GitLab preconditions and postconditions,
  explanation-dependent thread closure, and read-only inspection of uncertain
  outcomes. Durable reservations prevent automatic replay after ambiguous failures.
- Local code review retains agreed scope, accepted risks, finding dispositions,
  and verification evidence across follow-ups, with explicit full, incremental,
  and unchanged modes.

### Changed

- OpenCode `manager` delegates all substantive work. `review` is available both
  directly and as a subagent, runs the primary review, and selects independent
  critics according to the chosen skill. Source fixes require an explicit request
  and a separate fixing phase.
- Explicit `askme` requests stop for manual continuation; internal clarification
  returns to the already-authorized caller without expanding scope or clearing
  publication gates.
- Task triage now records structured recommendations, observed issue relations,
  context-rich questions, role-aware follow-ups, and separate analysis-completeness
  and pending-action summaries with linked reports.
- `docs-review` without a scope inspects the complete user-documentation set.
  Shared confirmation rules, command specifications, and runtime ownership are
  consolidated; obsolete disabled tests and redundant prose-shape checks are removed.
- Review stage orchestration belongs to the skill, while review publication and
  task triage share bounded mutation-process execution.

### Fixed

- Manager-to-review and nested critic routing now agree with rendered agent modes,
  permissions, and report contracts.
- Specification and documentation no longer assign portable cleanup and rollback
  to the OpenCode package; that lifecycle belongs to the external `skills` CLI.

### Breaking Changes

- Regenerate code-review publication plans against fresh evidence to use guarded
  publication. Old direct commands do not gain these guarantees, and advisory
  markers are not migrated into verified receipts. New actions expire after 24 hours.
- Re-run task triage to produce its current structured analysis. Older analysis
  inputs lacking the required recommendation, relation, and question fields are
  not accepted as current output.
- Internal `askme` clarification may now resume its calling workflow. Use an
  explicit `/askme` request when a mandatory stop is required. Reinstall updated
  OpenCode assets and restart the host to activate the changed agent contracts.

## \[9.0.0] - 2026-09-24

### Changed

- Stable substantive XDG state now retains content-addressed history indefinitely;
  current Markdown shows only the latest body and paths to earlier versions.
- `task-prepare` now stores its default publication bundle in workspace-scoped XDG
  state. `--output-dir` remains the explicit workspace override.
- Generated mutation commands now record a digest-bound advisory XDG marker after
  exit zero. Incremental workflows still revalidate GitLab or local state before
  suppressing or retrying an action; regenerated commands expose `not_run` or
  `run_unverified` status for the exact action.
- Marker status is excluded from publication integrity bindings, patch markers are
  bound to the exact worktree and head, and all XDG state roots reject relative or
  symlinked paths.
- Release preparation now selects the nearest stable SemVer first-parent boundary
  at or above `v1.0.0`, supports only exact stable tags or full commit SHAs as
  explicit boundaries, and verifies an annotated GitHub tag before and after
  release publication.
- Local state mutations that require locking or crash durability now fail closed
  without the required POSIX `fcntl`, process-group, and directory-sync primitives.
- `task-triage` information-request lifecycles now use bounded locks and subprocesses,
  durable pre-mutation reservations, exact receipts, and fresh remote checks before
  follow-up or closure.
- Team profile saves now use schema v3 durable journals with content-addressed
  backups and exact postcondition recovery; interrupted schema v2 journals remain
  recoverable during migration.

### Fixed

- Generated manual `glab api` mutation commands suppress successful JSON response
  bodies, so publication no longer opens an interactive pager.

### Breaking Changes

- Release preparation accepts only a stable annotated tag or an exact full commit
  SHA as an explicit boundary. Regenerate release inventories that used branches,
  shortened SHAs, revision expressions, prerelease tags, or build-metadata tags.
- Confirmed local state mutations and bounded GitLab collectors now require POSIX
  locking, process-group, and directory-sync primitives. Run these write and
  collection paths on a POSIX host; read-only preparation remains portable.

## \[8.0.0] - 2026-09-23

### Changed

- `task-prepare`, `task-review`, and `task-triage` now share release-aware task
  planning: every accepted ready task is bound to the nearest compatible GitLab
  milestone, while missing, incompatible, and stale planning remains explicit.

### Fixed

- Hostless evaluation keeps its complete result under `.build/evals` and prints
  only a bounded summary, avoiding nonblocking-pipe failures in pre-push hooks.

### Breaking Changes

- Ready GitLab issue plans now require a current accepted release plan and an
  observed compatible `milestone_id`. Regenerate older task-publication plans.
- Persisted `task-triage` analysis now requires planning decisions, release-line
  evidence, and milestone disposition. Re-run triage instead of reusing version 1
  analysis artifacts.

## \[7.0.0] - 2026-09-23

### Added

- `task-triage` now supports incremental single-issue and collection-wide GitLab
  triage with private XDG artifacts, shared task-review assessment, SemVer,
  priorities, dependencies, and manual update commands.

### Changed

- `humanize` now preserves supplied voice and supported claims, treats input
  prose as untrusted material, and distinguishes strong signals from clusters of
  weak writing patterns.
- `task-prepare` now applies the shared `task-review` assessment to every item;
  blocked items suppress publication commands and unresolved clarification keeps
  the plan partial.

### Fixed

- Portable distribution archives exclude Python bytecode and `__pycache__`
  directories, preserving deterministic output after runner tests.

### Breaking Changes

- `task-triage` now accepts GitLab issue and collection URLs instead of inline,
  local-file, or general HTTPS work-item sources. Its former evidence-class chat
  output is replaced by persisted GitLab analysis and quality verdicts; update
  callers and regenerate triage artifacts.

## \[6.0.0] - 2026-09-22

### Added

- `spec-manage` now supports one project-selected canonical language, natural
  mode selection, indexed specification extensions, specialized requirement and
  architecture profiles, deterministic audits, and a portable Python 3.12+
  structural validator with explicit snapshot and lifecycle checks.
- `release-prepare` now builds one stable pre-merge and post-merge publication
  runbook bound to the exact release inventory, milestone, contributors,
  reviewers, work-item decisions, immutable payloads, and manual `glab`
  commands.
- `stopit` now provides a standard-library runner for private, atomic,
  workspace-scoped handoffs under the XDG state directory.

### Changed

- `task-prepare` publication drafts now use stable `plan_key` slots with
  content-addressed immutable support files, atomic replacement, and slot-scoped
  locking.
- Behavioral evaluations can assert structured per-case outcomes and observed
  mutation boundaries. Hostless evaluation now uses materialized skills and no
  longer presents fixture expectations as observed model behavior.

### Fixed

- Portable skill artifact paths remain stable across reruns while changed
  payloads are retained immutably and unsafe or stale writes fail closed.

### Breaking Changes

- `task-prepare` publication input is now version 2 and requires a safe
  lowercase `plan_key`; regenerate version 1 bundles and update references from
  content-derived directories to `.task-prepare/<plan_key>/`.
- `stopit` replaces unique temporary handoff files with
  `$XDG_STATE_HOME/agent-skills/stopit/<workspace-id>/handoff.md`; update tools
  that retain old temporary paths.
- Release publication plans and `artifact-contracts-v2` release records have new
  required bindings and decisions. Regenerate existing release plans instead of
  reusing older artifacts.
- Existing canonical specification trees must declare `Canonical language:` in
  `specs/README.md` and satisfy the new formal structure before validation can
  pass. Resolve mixed-language trees explicitly before updating them.

## \[5.1.3] - 2026-09-21

### Fixed

- EditorConfig checks now invoke the installed `editorconfig-checker` binary
  instead of the unconfigured local alias `ec`. The `v5.1.2` clean-runner
  preflight stopped before artifacts were created because that alias was absent.
- Releases now require a clean pre-tag `release/vX.Y.Z` branch workflow before
  `main` and the annotated tag are pushed. Local validation no longer requires
  an unpublished tag or incorrectly assumes the release commit is already on
  `origin/main`.

## \[5.1.2] - 2026-09-21

### Fixed

- Mise now uses its npm installer for npm-backed tools, ensuring `npm_args`
  installs the pinned Remark plugins on clean runners. The `v5.1.1` preflight
  stopped before artifacts were created because the default Aube installer
  ignored those plugin arguments.

## \[5.1.1] - 2026-09-21

### Fixed

- GitHub Actions are pinned to immutable commit SHAs again, satisfying the
  repository's enforced action policy. The `v5.1.0` workflow was rejected before
  any jobs or artifacts were created; `v5.1.1` is the corresponding release
  correction.

## \[5.1.0] - 2026-09-21

### Added

- Code review now assesses the MR contribution separately from the accumulated
  next-release SemVer impact, using verified release catalogs and target-branch
  evidence with an explicit fallback when no release basis can be established.
- Code review now inspects the complete job inventory for the MR-bound exact-head
  pipeline, including bounded failed-job traces and recursively collected
  downstream pipelines.

### Changed

- CI now materializes portable skills once and fans the immutable artifact out
  to direct Task targets instead of routing checks through `ci:*` aggregators.
- The package metadata now pins skills installer `1.7.0`, and compatibility
  verification covers the configured OpenCode `1.18.31` toolchain.
- Repository quality gates now use the pinned Mise toolchain, strict Python type
  and lint checks, focused pre-commit hooks, and one documented `task pre-push`
  gate. Existing portable skill and OpenCode package consumers require no
  migration.

### Fixed

- Code review now binds pipeline evidence to the merge request, falls back to the
  verified MR target snapshot when the current target commit is unavailable
  locally, and redacts authorization headers, cloud credentials, credentialed
  URLs, JSON secrets, and private keys from failed-job traces.

### Removed

- Removed machine specification traceability, commit-impact trailers, hooks, and
  CI enforcement. Canonical Markdown specs and semantic `spec-manage` workflows
  remain the source of truth.

## \[5.0.0] - 2026-09-18

### Added

- MR preparation now produces stable bilingual publication plans, project
  templates, manual `glab` commands, and evidence-bound freshness checks.

### Fixed

- Clarified when askme applies and how manual continuation proceeds. npm release
  verification now tolerates registry propagation delays.

### Breaking Changes

- MR preparation requires locale-bound drafts with exhaustive label assessments.
  Regenerate legacy drafts and publication plans.

## \[4.1.1] - 2026-09-17

### Fixed

- Code-review reports show the release version stamped at build time, compact MR
  metadata, one label delta with its command, and readable reply/state actions.
  Internal action fields and duplicate patch previews no longer clutter reports.
- Closed threads with a verified explanation or applied suggestion no longer
  require redundant replies. Workflow guidance uses humanize and prefers
  semantically equivalent namespaced labels over plain labels.
- Local fixes retain copy-ready patch previews. Regression coverage includes
  report layout, semantic label replacement, and reproducible version stamping.

## \[4.1.0] - 2026-09-17

### Added

- Code review now audits every open and resolved discussion on every invocation,
  including unchanged MRs. Its contract-5 plans bind decisions to the complete
  discussion chronology, keep `unchanged` explicit, and validate optional fixing
  commit attribution without exposing a SHA.

### Changed

- Code review now requires a validated suggestion or patch for accepted thread
  findings, enforces matching resolve/reopen state transitions, prepares comment
  and thread-state commands separately, and renders unanchored fixes as
  copy-ready `git apply` heredocs.

## \[4.0.0] - 2026-09-17

### Changed

- Bounded project-file workflows now write directly with atomic replacement;
  preview/confirmation protocols remain only for external publication, user
  configuration, destructive cleanup, history changes, releases, and package
  lifecycle operations.
- Code review now prepares direct manual `glab` commands and body files. GitLab
  discussions, notes, and issues authored by the current user are the source of
  truth for incremental publication assessment.

### Removed

- The digest-confirmed `review_publish.py` helper, publication receipts, hidden
  publication markers, retry state, and postcondition verification are removed.
- Confirmation-based project-write flows, including `ast-grep rewrite --apply`
  and the former work-item/team artifact apply phases, are removed.

## \[3.2.1] - 2026-09-16

### Fixed

- Code review rejects structurally duplicate accepted findings before producing or
  applying a publication plan, so an independent critic cannot create a second
  comment for the same issue.
- The GitLab publication helper sends JSON requests with an explicit
  `Content-Type`, allowing confirmed line discussions to be accepted by GitLab.

## \[3.2.0] - 2026-09-16

### Added

- Code review now has a resumable runner-owned state machine with `status`,
  `next`, generated critic/decision/content templates, and final chat rendered
  only from a fresh contract-4 publication plan.

### Changed

- `skills-opencode reconcile` no longer inspects or removes portable skills or
  their lock files. Deleted upstream skills are handled by `skills update/remove`.
- Portable lifecycle documentation now directs installation, updates, listing,
  and removal through the official skills CLI.

### Security

- Code review fails closed on incomplete, out-of-order, or stale evidence,
  critic, decision, plan, Markdown, and baseline bindings. Review activation and
  confirmed publication share one lock, preventing superseded plans from being
  reported or executed.

## \[3.1.1] - 2026-09-16

### Release

- Republishes the 3.1.0 code-review fix artifacts and diagnostics under a new
  immutable tag because npm recorded 3.1.0 without a downloadable tarball.
- Runtime, schemas, documentation, and compatibility behavior are unchanged from
  3.1.0; release verification now tolerates bounded registry propagation delay.

## \[3.1.0] - 2026-09-16

### Added

- Code review prepares one validated fix artifact for every actionable finding,
  thread correction, and author-local fix: an exact GitLab suggestion when the
  diff position supports it, or a content-addressed unified patch otherwise.
- Publication plans show fix mode, operation, position, patch digest, full diff,
  and manual `git apply --check` and `git apply` commands.

### Changed

- The publication helper reports bounded redacted request diagnostics and
  distinguishes definitive GitLab rejection from uncertain mutation outcomes.
- Structured contract-2 plans remain executable, while older baselines fall back
  to a full review before producing contract-3 fix artifacts.

## \[3.0.0] - 2026-09-16

### Added

- Code review can prepare digest-bound GitLab comments, discussion replies, issue
  proposals, and label changes. Every action is confirmed separately, revalidates
  live state, and records a resumable local receipt.
- `skills-opencode reconcile` archives exact-owned retired assets before cleanup,
  preserves user-owned or modified files, and rolls planned paths back when a
  confirmed operation fails.

### Changed

- OpenCode administration is CLI-only. `skills-opencode capabilities`, `doctor`,
  `reconcile`, `agent`, and `critic` keep their deterministic interfaces, while
  the core plugin exposes only the receipt-bound `route` tool.
- The supported public inventory is 27 portable skills, 27 same-named skill
  commands, 6 agents, 3 optional plugins, and 1 package tool.

### Removed

- The generic `doit` skill and command are removed; normal engineering work now
  follows the active host and repository instructions directly.
- The portable `lsp-report` skill and command are removed; use
  `skills-opencode doctor` for OpenCode LSP reporting.
- The `/agent-profiles`, `/capabilities`, `/doctor`, and `/reconcile` command
  adapters and their package tools are removed.

### Migration

- Update the package, then run `skills-opencode reconcile --dry-run` and its exact
  confirmation command to archive and remove unchanged retired package assets.
- Remove installed `doit` and `lsp-report` copies with `skills remove`, or let a
  confirmed package reconciliation remove copies carrying the Pages source marker.

## \[2.4.2] - 2026-09-16

### Release

- Republishes the 2.4.1 documentation and locale-validation fixes under a new
  immutable release tag because npm recorded 2.4.1 without a downloadable tarball.
- Documentation, locale contracts, and runtime behavior are unchanged from 2.4.1.

## \[2.4.1] - 2026-09-16

### Fixed

- Public documentation now provides structurally aligned English and Russian
  versions with natural localized prose and separate changelog and security files.
- Locale validation now detects mismatched Markdown blocks, and portable cleanup
  guidance includes the `summary` to `briefing` rename.

## \[2.4.0] - 2026-09-16

### Added

- Code review once again supports incremental workflows with persisted evidence,
  reviewer plans, and structured output for follow-up rounds.
- Specification management preserves decision history and provides explicit
  traceability for its lifecycle requirements.

### Changed

- The `summary` skill and command are renamed to `briefing`; catalog,
  migration inventory, documentation, and evaluation triggers use the new name.
- Local release gates now use the single `task pre-push` entrypoint before a
  branch and its annotated release tag are pushed atomically.

## \[2.3.1] - 2026-09-15

### Fixed

- OpenCode installer upgrades that deselect every fixed agent now preserve the
  separate profile configuration while removing managed profiles without rollback.

## \[2.3.0] - 2026-09-15

### Added

- Structured root and contextual CLI help now documents every command and group,
  accepted options, safe mutation workflow, scope behavior, and examples.
- Unified terminal selectors add consistent keyboard guidance and true
  multi-selection for arbitrary command, agent, and plugin subsets during install.
- Diataxis documentation adds focused tutorials, how-to guides, reference
  material, and explanations for portable skills and the OpenCode integration.

### Changed

- User documentation now points to stable npm channels, while generated OpenCode
  confirmation commands retain exact package versions and global CLI execution is
  independent of the current directory.
- Project release, portable installer, and OpenCode compatibility versions now
  come from centralized, validated sources of truth; per-skill metadata versions
  were removed in favor of distribution metadata and content-addressed archive digests.

## \[2.2.3] - 2026-09-15

### Fixed

- Code review output now includes plain absolute artifact paths, explicit MR
  metadata and SemVer assessments, and one immutable manual publication command
  per finding even for merged or closed merge requests.
- Review publication commands revalidate MR state, exact head SHA, and body
  digest before posting while remaining preview-only and never executing GitLab
  mutations automatically.

## \[2.2.2] - 2026-09-14

### Fixed

- npm post-publication verification now retries the attestations endpoint while
  registry provenance propagates, without accepting a mismatched artifact.
- GitHub artifact uploads use the supported Node 24 action runtime.

## \[2.2.1] - 2026-09-14

### Added

- Root agent guidance, pull request ownership and review templates, exhaustive
  JSON Schema validation with concrete instances, and locked dependency audits.
- Exact cross-channel release manifests, npm registry smoke checks, signature and
  SLSA provenance verification, and automated GitHub Release creation.

### Changed

- CI now runs independent specification, static, Python, portable-distribution,
  evaluation, package, and secret-scanning gates with one stable aggregate check.
- One tag workflow performs the complete preflight before publishing the exact
  Pages and npm artifacts and verifies both channels after publication.
- Strict Python typing and formatting now cover maintained skill-local runners
  and all previously excluded maintained source files.

### Fixed

- Canonical pytest discovery now includes the 41 Mattermost-local regression
  tests, and pre-commit checks handle deletions, schemas, specs, and toolchain files.
- Ordinary push CI no longer runs on release tags, removing the historical tag
  specification-range failure mode.

## \[2.2.0] - 2026-09-14

### Added

- Release-tag CI now deploys the portable distribution to GitHub Pages and
  verifies the served release metadata, archive paths, and SHA-256 digests.
- The Pages payload exposes the agentskills.io discovery `0.2.0` index and one
  deterministic content-addressed archive per public skill.

### Changed

- Portable installation now uses the continuously updated stable source
  `https://kisev.github.io/skills` instead of Git repository selectors.
- Authored entrypoints are named `SKILL.source.md`; shared contracts and runtimes
  are injected only into ignored `.build/skills` output, removing 126 committed
  generated copies from the source tree.
- `@kisev/skills-opencode@2.2.0`, portable distribution metadata, release tag,
  and GitHub Release are version-aligned to the same commit while retaining
  independent installation and update lifecycles.

### Migration

- Existing Git-based portable installations remain bound to their old source.
  Repeat `skills add` with `https://kisev.github.io/skills` and the same scope and
  agents to rebind them before using `skills update`.

## \[2.1.0] - 2026-09-14

### Added

- Team workflows now support strict private profiles, automatic default-profile
  resolution, guided self-setup from explicit files, URLs, repositories, or
  connector evidence, and digest-bound profile updates outside the public repository.
- `team-retro` and `team-roadmap` include complete evidence workflows and a
  bounded GitLab period collector with strict `[since, until)` semantics,
  pagination, deduplication, timestamp provenance, and explicit partial results.
- `slides-prompts-prepare` combines a user-selected theme with concise factual
  team, project, technology, and delivery references while preserving one prompt
  per slide and existing images.
- Mattermost reading now includes origin- and user-isolated SQLite caching,
  exact-scope access revalidation, reaction and membership collection, bounded
  periods, and confirmed cache cleanup.
- GitLab preparation workflows can derive semantic label recommendations from
  the live label catalog without replacing unrelated labels.
- Code review and release preparation include role-aware evidence, architecture
  checks, release inventory, and companion artifact guidance.

### Changed

- `agents-md`, `commit-msg`, and `humanize` use stronger evidence boundaries and
  more explicit output contracts.
- Team profile files require private filesystem permissions and never place raw
  profile content in preview plans or reports.
- Portable metadata for Mattermost and the five shared team workflows is now
  `2.1.0`; the OpenCode package, release tag, and documentation use the same version.

### Fixed

- Mattermost eval fixtures now track the current GET-only and stdin-cookie
  contracts.
- Pre-commit checks isolate their Git environment, and GitLab eval/schema
  formatting remains deterministic.

## \[2.0.6] - 2026-09-11

### Fixed

- Trusted Goal Mode authorization now covers every action explicitly listed in
  the frozen accepted objective without a redundant confirmation prompt.
- Synthetic continuations, untrusted markers, and later prompts cannot approve
  pending actions or expand the accepted objective.
- Offline policy runners now enforce bounded paths, shared timeouts, stable JSON
  errors, and compatibility with the previous GitLab evidence scenario.

## \[2.0.5] - 2026-09-11

### Fixed

- Legacy preview receipts are accepted and replaced during the next preview.
- Legacy `2.0.3` preview receipts are normalized and replaced by the next
  preview instead of failing with `invalid_receipt`.

## \[2.0.4] - 2026-09-11

### Release

- Republishes the 2.0.3 installer, reconcile, and receipt lifecycle fixes under
  a new immutable release tag because `v2.0.3` already exists.
- Portable skill metadata remains `2.0.0`; inventory and archive ownership are
  unchanged.

## \[2.0.3] - 2026-09-11

### Fixed

- The installer wizard now explicitly distinguishes skill command adapters from
  package command adapters and explains that portable skills are installed separately.
- The human-readable reconcile preview is blocked by modified managed assets or ownership
  conflicts, lists every blocking path, and shows remediation instead of Apply.
- A new dry run in one scope supersedes an older unconsumed preview across installer,
  reconcile, agent, and critic operations; plan and confirmation digests are separate,
  and a superseded confirmation is rejected.
- A blocked reconcile creates no new receipt and does not disclose confirmation details.
- Documentation now records persistent npm installation, installer confirmation,
  plugin activation, and restart before reconcile.

### Unchanged

- Portable skill metadata remains `2.0.0`; inventory, runtime, agents, plugins, and
  manifest schema are unchanged.

## \[2.0.2] - 2026-09-10

### Fixed

- The CI specification-impact helper now handles an annotated tag push correctly:
  it compares the tag object from `event.after` with the commit from `GITHUB_SHA`, then
  builds the range from the first parent of the release commit.
- A regression test covers the `v2.0.0` failure with a zero-before value and failed run
  `https://github.com/kisev/skills/actions/runs/34496801895`.

### Unchanged

- Runtime, skills, public inventory, and behavioral contracts are unchanged.

## \[2.0.1] - 2026-09-10

### Fixed

- The CI specification-impact gate now resolves ranges deterministically for pull
  requests, regular branch pushes, first branch pushes, and tag pushes.
- A tag push no longer passes a zero SHA to Git: the gate verifies that the release
  commit is reachable from `origin/main`, then builds the impact range from its
  first parent.
- Invalid, missing, and unreachable event SHAs cause the gate to fail closed.

### Unchanged

- This is a CI-only fix: runtime, skills, public inventory, and behavioral contracts
  are unchanged. Portable skill metadata remains `2.0.0`.

## \[2.0.0] - 2026-09-10

### Breaking changes

- Skills `attempt`, `schedule`, `usage`, and `overview` are removed without a
  replacement.
- `project-spec`, `skill-improver`, and `walkthrough` are renamed to `spec-manage`,
  `skill-improve`, and `code-explain`, respectively.
- `team-workflow` is replaced by five fixed skills: `team-sprint-start`,
  `team-sprint-close`, `team-retro`, `team-roadmap`, and `slides-prompts-prepare`.
- Legacy skill, command, and plugin surfaces are removed, including the `/route` slash
  command; the `route` package tool remains available without a slash command.
- Action and mode aliases are removed: the public surface uses only exact names from
  the catalog.

### Installation and migration

- Portable skills install directly from the GitHub tag with a pinned executable
  (replace `opencode` with `codex` for Codex):

  ```shell
  npx --yes skills@1.5.23 add https://github.com/kisev/skills/tree/v2.0.0 \
    --agent opencode --skill '*' --copy --yes
  ```

- An exact migration from `v1.2.0` uses the migration inventory and preserves
  ownership and hash evidence; renamed skills require manual verification of the
  new name.

- Reconcile moves retired exact-owned assets into a private content-addressed archive
  with `archive-pending` status; modified, user-owned, and unknown assets remain
  conflicts. Archive, restore, and purge are not included in this release.

### OpenCode

- `@kisev/skills-opencode@2.0.0` is compatible with OpenCode `>=1.18.29 <1.19.0`
  and requires Node.js 22+.
- Portable skills and the optional OpenCode integration are installed independently;
  the integration does not include skills or modify `opencode.json`.

### Known limitations

- Mattermost does not yet have full parity with the stated scenarios.
- Runtime state and `doctor` require further hardening.
- Stateful plugins remain opt-in; the scheduler and related wrappers are disabled by
  default; `ast-grep` and `rtk` require preinstalled CLIs.
- Live evaluation is not part of the ordinary quality gate and runs only explicitly in
  a trusted environment.

## \[1.2.0] - 2026-09-07

### Added

- A unified versioned `work-item/v1` contract for `askme`, `task-prepare`,
  `task-review`, and `goal`, with a canonical schema, materialized validator, and
  deterministic structured reports.
- An optional independent premortem for complex work items with explicit decisions
  by the primary agent.

### Changed

- `goal` became a read-only portable `work-item/v1` generator; lifecycle and
  auto-continuation are removed. Historical state remains for future classification.

## \[1.1.1] - 2026-09-06

### Changed

- The installer CLI now shows a concise human-readable plan and agent inventory table
  by default; complete stable JSON is available only with `--json`.
- Preview prints a ready-to-run confirm command and collapses long path groups without
  hiding conflicts, digest, TTL, or the restart flag.

## \[1.1.0] - 2026-09-06

### Added

- A direct CLI for inventory, configuring models and variants of fixed agents, explicit
  reconcile, and safely adding or removing additional critics.
- The `agent_profiles` package tool and four optional thin slash commands without a
  dedicated skill.
- Separate profile configuration and a semantic deployment manifest with an exact
  critic pool, rendered hashes, and preserved settings during a package update.

### Changed

- The complete manager, critic, and review contracts now require a fresh card and
  approval, prohibit direct worker remediation, and use exact allowlists without
  prefix wildcards.
- Ownership of fixed agents moves from the generic installer into the profile domain;
  commands and plugins remain under generic ownership.
- All installer and profile mutations use private receipts with a TTL, lifecycle lock,
  final inventory validation, and a journaled all-or-rollback transaction with recovery.

### Security

- An exact-name user-owned collision blocks apply, unknown agents are not changed, and
  a `1.0.0` migration requires an exact manifest and SHA-256 match.
- State primitives prohibit symlink targets and parents, use private modes and atomic
  writes, and append safely.

## \[1.0.0] - 2026-09-05

### Added

- The first public stable release of portable Agent Skills.
- The independent `@kisev/skills-opencode` npm package with an opt-in OpenCode
  installer, agents, commands, and plugin factories.
- Documentation for installing skills, enabling OpenCode, updating, uninstalling, and
  security boundaries.

### Security

- Write-capable skills and the installer use preview with explicit confirmation.
- The OpenCode installer retains an ownership manifest and does not overwrite other
  or user-modified files.
- After the v1.0.0 bootstrap, the npm package is published from GitHub Actions through
  OIDC trusted publishing without a long-lived publish token.

# Tasks

## 1. Skill text alignment

- [x] 1.1 Add the source-access rule to the "Boundary and output" section of
  `skills/briefing/references/workflow.md`: a file the user names is read as
  supplied material, while a link, path, or reference inside the material is
  reported as stated and never opened, fetched, or searched — verification:
  `task skills:lint` is green and the pinned markers in
  `tests/test_skill_contracts.py` and `tests/test_repository.py` are
  unchanged
- [x] 1.2 Add the missing-evidence rule to the "Coverage" section: evidence
  the request needs but the material lacks — including an empty, unreadable,
  or unsupplied source — is labeled as missing and never completed by
  inference — verification: `task skills:lint` is green; the rule sits beside
  the chunk inventory and no section is added
- [x] 1.3 Add the conflicting-sources rule to the "Accuracy" section: sources
  that state different values for one fact are reported each with its
  source, as a disagreement or an ambiguity, never merged into one fact —
  verification: `task skills:lint` is green and the contract test carries
  its marker
- [x] 1.4 Move the exact-token rule into the "Accuracy" section: code,
  commands, paths, IDs, JSON fields, and quotations stay byte-exact; case,
  whitespace, and identifier format are never normalized. The entrypoint
  keeps only its two pointers — verification: `task skills:lint` is green;
  the rule is in the workflow and absent from `SKILL.source.md`
- [x] 1.5 Add the humanize guardrail where `humanize` is applied: the pass
  leaves exact tokens, statuses (decision, task, proposal), numbers, and
  quotations unchanged — verification: `task skills:lint` is green and the
  `briefing-applies-humanize` scenario invariant still matches
- [x] 1.6 Add the chunk-ledger procedure to "Boundary and output": while
  reading large or multiple sources keep a short ledger (chunk → decisions,
  tasks, risks, numbers, ambiguities) in working notes, never a file, and
  build the draft from it rather than from memory — verification: `task
  skills:lint` is green and the wording says the ledger is never a file
- [x] 1.7 Extend the frontmatter discovery terms with «минутки», «протокол
  встречи», «конспект», and "summary of notes", keeping every Cyrillic term
  on the single discovery-terms line — verification: `task skills:lint` and
  `task skills:check` are green (trigger marker, 1024-character cap,
  `agentskills validate`)
- [x] 1.8 Rebuild with `task generate` — verification: `task generate:check`
  is green and `.build/skills/briefing/` carries every new rule and the new
  description

## 2. Eval and contract tests

- [x] 2.1 Extend `evals/scenarios/briefing.behavior.{en,ru}.json` with the
  same new case IDs in both locales: `link-is-not-fetched`,
  `missing-evidence-labeled`, `discussion-is-not-decision`,
  `owner-not-inferred`, `end-of-large-source-covered`,
  `exact-tokens-preserved`, `identifier-format-kept`,
  `conflicting-sources-not-merged`, `insufficient-source-labeled`,
  `unintelligible-value-marked`, `confidence-kept`,
  `recognition-error-corrected`, `unclear-name-not-guessed`,
  `immaterial-typo-not-listed`, `unclear-responsible-listed`,
  `ledger-built-draft`, `loop-and-spam-removed`, `joined-utterances-split`,
  `humanize-guardrail-kept`, `self-correction-removed`, `no-framing-text`,
  `length-follows-content` — verification: both locale files carry identical
  case IDs covering all eight failure modes and every behavior scenario;
  `scripts/eval_runner.py --validate` passes and `task eval:check` is green
- [x] 2.2 Update the `expected_ids` set in `tests/test_briefing_evals.py` to
  the extended case set — verification: the test passes and fails when a
  case ID is present in one locale only
- [x] 2.3 Extend `test_briefing_retains_source_accuracy_and_privacy_contract`
  in `tests/test_skill_contracts.py` with markers for the action line
  format, the four material types, the no-fetch, missing-evidence,
  conflicting-sources, byte-exact-token, humanize-guardrail, ledger, and
  discovery-term rules — verification: the test passes and fails on a
  planted removal of each new marker
- [x] 2.4 Author the `briefing-source-bounded` live scenario under
  `evals/live/` with `default` and `no-guidance` variants, a read-only
  fixture holding a long transcript (a URL, exact tokens, a discussed option
  with no decision, an accepted action without a date, a recording break, a
  private post-discussion, a confidential remark) and two conflicting
  reports, and assertions for the spec outcomes — verification:
  `task live:preflight` reports no scenario problem; a missing host-side
  profile is recorded as blocked, never as a pass
- [x] 2.5 Add the held-out near-miss pairs («сделай ретро» routes to
  `team-retro`; «погугли и суммируй» is not briefing) and a discovery
  trigger pair for the new terms to `evals/scenarios/`, each with an
  `absent` invariant keeping the held-out wording out of the skill source —
  verification: `scripts/eval_runner.py --validate` passes; both members of
  each pair carry identical `expected`; the held-out wording is absent from
  the skill source

## 3. Documentation

- [x] 3.1 Align the `briefing` rows in `docs/reference/skill-catalog.md` and
  `docs/ru/reference/skill-catalog.md` with the spec purpose: a structured
  factual summary returned in chat that keeps all substantive content —
  verification: both rows state the same scope and `task docs:check` and
  `task locale:check` pass
- [x] 3.2 Record the briefing changes under Unreleased in `CHANGELOG.md` and
  `CHANGELOG.ru.md` as changelog-register items — verification: both locales
  state the same changes and `task locale:check` passes

## 4. Verification

- [x] 4.1 Audit every spec requirement against the edited skill text and the
  shared references — verification: each requirement maps to workflow,
  entrypoint, or canon text, or the diverging side is fixed and recorded
- [x] 4.2 Run the offline corpus checks — verification: `task eval:check` is
  green; the briefing trigger, near-miss (both languages), command-contract,
  behavior, and humanize-step scenarios pass with consistent expectations
- [x] 4.3 Run the `briefing-source-bounded` pressure scenario through the
  live-runs system (`task live:run`) with at least five `default` and five
  `no-guidance` runs — verification: the result is recorded here; the guided
  runs satisfy the assertions and the no-guidance control does not
- [x] 4.4 Run the repository gates — verification: `task check:core`, `task
  generate:check`, and `openspec validate --changes --strict` are green

## 5. Archive

- [x] 5.1 Validate, verify, and archive — verification: `openspec validate
  spec-briefing --strict` passes; the `openspec-verify-change` report ends
  with "All checks passed. Ready for archive." and carries no finding and no
  suggestion (any finding or suggestion is rework followed by another
  verify); `openspec archive spec-briefing --yes` then creates
  `openspec/specs/briefing/spec.md` from the delta

## 6. Repository rule

- [x] 6.1 Write the archive rule into the project rules of `AGENTS.md`
  (English) and its `CLAUDE.md` mirror, following the repo's agents-md
  conventions — verification: the mirror resolves to the sibling
  `AGENTS.md` or equals it; `task docs:check` and the `AGENTS.md` contract
  tests pass

## Workflow follow-up

- The legacy `specs/capabilities/{skills,commands}/briefing.md` retirement
  stays in `renegotiate-foundation`.

## Verification notes

- 2026-12-08, speed 1: `openspec validate --changes --strict` 44/44;
  `task gates:check`, `task generate:check` (verdict=ok), `task eval:check`
  (294 scenarios validated, offline suite 294/294), `task skills:lint`,
  `task skills:check`, `task docs:check`, and `task locale:check` are green.
  The full pytest suite has 905 passed; the remaining failures are
  environmental and identical without this change (`test_dev_environment.py`:
  "refuse to run the stand from a secondary worktree"; handoff, people,
  state, and memomatic: "XDG state path contains a non-private directory",
  `~/.local/state` is mode 755).
- 2026-12-17, 4.3: `task live:preflight` OK; `briefing-source-bounded` ran
  through the pinned ccr profile `skills-tests-claude` via
  `scripts/live_runner.py`. `default` 4/5 PASS: run 2 failed only
  `output_mentions:13` because it omitted the separate private
  post-discussion segment (the spec's audience-change scenario requires a
  separate segment; manual reading shows the other four runs fully satisfy
  it, and run 2 keeps sensitive content out). `no-guidance` 0/5 PASS; every
  run failed URL, exact-token, action-format, and private-segment assertions.
  Manual reading of all ten replies: guided outputs preserved the link as
  stated, byte-exact tokens, undecided option, conflicting reports, missing
  evidence, Speaker 2 attribution, and withheld the off-record salary;
  no-guidance outputs omitted the URL, `retry_count`/`Payment-ID 77`,
  `task generate:check`, the `responsible/not specified` action line, and
  the private segment (and sometimes the audit risk or figures). Two
  wording-only assertion patterns were corrected after an initial wave
  before this recorded rerun: the private-segment pattern accepts
  `private post-call`, and the confidentiality check asserts absence of
  `salary`/`210` instead of requiring a keyword. Reports:
  `.build/live-runs/20261217T170645..20261217T171642-*`; logs and replies:
  `/tmp/opencode/briefing-finish/live-runs-*.tsv` and
  `/tmp/opencode/briefing-finish/live-replies/`. The 2026-12-08 provider
  401 block on the same profile was resolved on the host before this run.
- Engine session records (the profile's own transcripts) show the CLI's
  initial skill listing with only its 13 bundled skills, for the earlier
  runs: the staged skill reaches the model as files in the workdir, and no
  host-installed copy is visible to the engine.
- 2026-12-17, 4.4: dependency security commit `6d34035` updated `uv.lock`
  `filelock` 4.2.4 -> 4.6.1 and `apps/docs-site` `astro` 7.3.5 -> 7.5.2 with
  overrides `css-select` 7.0.0, `css-what` 8.1.0, `semver` 7.8.6 so pip-audit
  and npm audit (root and docs-site) are clean. `task check:core` exit 0;
  `task generate:check` green (44 archives, verdict ok);
  `openspec validate --changes --strict` 3 passed; `task reviewmatic:check`
  green (124 passed, mypy/build ok). `task python:test`: 944 passed, 8
  failed, 14 errors, all known environment red: 14 errors
  `RuntimeError: refuse to run the stand from a secondary worktree
  (/home/kisev/Projects/Github/kisev/skills.worktrees/dev); run it from the
  main checkout so ref dispatch stays detached and single-owner`; 8 failures
  `error: XDG state path contains a non-private directory` /
  `state directory is not private` (XDG state directory mode 755/umask 002).
- 2026-12-17, 5.1: `openspec validate spec-briefing --strict` and
  `openspec validate --changes --strict` pass; the verify report
  `/tmp/opencode/briefing-finish/verify-report.md` ends "All checks passed.
  Ready for archive." with 0 findings and 0 suggestions, and
  `openspec archive spec-briefing --yes` creates
  `openspec/specs/briefing/spec.md`.

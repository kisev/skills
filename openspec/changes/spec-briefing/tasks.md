# Tasks

## 1. Skill text alignment

- [ ] 1.1 Add the source-access rule to the "Boundary and output" section of
  `skills/briefing/references/workflow.md`: a file the user names is read as
  supplied material, while a link, path, or reference inside the material is
  reported as stated and never opened, fetched, or searched — verification:
  `task skills:lint` is green and the pinned markers in
  `tests/test_skill_contracts.py` and `tests/test_repository.py` are
  unchanged
- [ ] 1.2 Add the missing-evidence rule to the "Coverage" section: evidence
  the request needs but the material lacks — including an empty, unreadable,
  or unsupplied source — is labeled as missing and never completed by
  inference — verification: `task skills:lint` is green; the rule sits beside
  the chunk inventory and no section is added
- [ ] 1.3 Add the conflicting-sources rule to the "Accuracy" section: sources
  that state different values for one fact are reported each with its
  source, as a disagreement or an ambiguity, never merged into one fact —
  verification: `task skills:lint` is green and the contract test carries
  its marker
- [ ] 1.4 Move the exact-token rule into the "Accuracy" section: code,
  commands, paths, IDs, JSON fields, and quotations stay byte-exact; case,
  whitespace, and identifier format are never normalized. The entrypoint
  keeps only its two pointers — verification: `task skills:lint` is green;
  the rule is in the workflow and absent from `SKILL.source.md`
- [ ] 1.5 Add the humanize guardrail where `humanize` is applied: the pass
  leaves exact tokens, statuses (decision, task, proposal), numbers, and
  quotations unchanged — verification: `task skills:lint` is green and the
  `briefing-applies-humanize` scenario invariant still matches
- [ ] 1.6 Add the chunk-ledger procedure to "Boundary and output": while
  reading large or multiple sources keep a short ledger (chunk → decisions,
  tasks, risks, numbers, ambiguities) in working notes, never a file, and
  build the draft from it rather than from memory — verification: `task
  skills:lint` is green and the wording says the ledger is never a file
- [ ] 1.7 Extend the frontmatter discovery terms with «минутки», «протокол
  встречи», «конспект», and "summary of notes", keeping every Cyrillic term
  on the single discovery-terms line — verification: `task skills:lint` and
  `task skills:check` are green (trigger marker, 1024-character cap,
  `agentskills validate`)
- [ ] 1.8 Rebuild with `task generate` — verification: `task generate:check`
  is green and `.build/skills/briefing/` carries every new rule and the new
  description

## 2. Eval and contract tests

- [ ] 2.1 Extend `evals/scenarios/briefing.behavior.{en,ru}.json` with the
  same new case IDs in both locales: `link-is-not-fetched`,
  `missing-evidence-labeled`, `discussion-is-not-decision`,
  `owner-not-inferred`, `end-of-large-source-covered`,
  `exact-tokens-preserved`, `identifier-format-kept`,
  `conflicting-sources-not-merged`, `insufficient-source-labeled`,
  `unintelligible-value-marked`, `recognition-error-corrected`,
  `unclear-name-not-guessed`, `ledger-built-draft`,
  `humanize-guardrail-kept`, `self-correction-removed`,
  `no-framing-text`, `length-follows-content` — verification: both locale
  files carry identical case IDs covering all eight failure modes;
  `scripts/eval_runner.py --validate` passes and `task eval:check` is green
- [ ] 2.2 Update the `expected_ids` set in `tests/test_briefing_evals.py` to
  the extended case set — verification: the test passes and fails when a
  case ID is present in one locale only
- [ ] 2.3 Extend `test_briefing_retains_source_accuracy_and_privacy_contract`
  in `tests/test_skill_contracts.py` with markers for the action line
  format, the four material types, the no-fetch, missing-evidence,
  conflicting-sources, byte-exact-token, humanize-guardrail, ledger, and
  discovery-term rules — verification: the test passes and fails on a
  planted removal of each new marker
- [ ] 2.4 Author the `briefing-source-bounded` live scenario under
  `evals/live/` with `default` and `no-guidance` variants, a read-only
  fixture holding a long transcript (a URL, exact tokens, a discussed option
  with no decision, an accepted action without a date, a recording break, a
  private post-discussion, a confidential remark) and two conflicting
  reports, and assertions for the spec outcomes — verification:
  `task live:preflight` reports no scenario problem; a missing host-side
  profile is recorded as blocked, never as a pass
- [ ] 2.5 Add the held-out near-miss pairs («сделай ретро» routes to
  `team-retro`; «погугли и суммируй» is not briefing) and a discovery
  trigger pair for the new terms to `evals/scenarios/`, each with an
  `absent` invariant keeping the held-out wording out of the skill source —
  verification: `scripts/eval_runner.py --validate` passes; both members of
  each pair carry identical `expected`; the held-out wording is absent from
  the skill source

## 3. Documentation

- [ ] 3.1 Align the `briefing` rows in `docs/reference/skill-catalog.md` and
  `docs/ru/reference/skill-catalog.md` with the spec purpose: a structured
  factual summary returned in chat that keeps all substantive content —
  verification: both rows state the same scope and `task docs:check` and
  `task locale:check` pass
- [ ] 3.2 Record the briefing changes and the new archive rule under
  Unreleased in `CHANGELOG.md` and `CHANGELOG.ru.md` — verification: both
  entries state the same change and `task locale:check` passes

## 4. Verification

- [ ] 4.1 Audit every spec requirement against the edited skill text and the
  shared references — verification: each requirement maps to workflow,
  entrypoint, or canon text, or the diverging side is fixed and recorded
- [ ] 4.2 Run the offline corpus checks — verification: `task eval:check` is
  green; the briefing trigger, near-miss (both languages), command-contract,
  behavior, and humanize-step scenarios pass with consistent expectations
- [ ] 4.3 Run the `briefing-source-bounded` pressure scenario through the
  live-runs system (`task live:run`) with at least five `default` and five
  `no-guidance` runs — verification: the result is recorded here; the guided
  runs satisfy the assertions and the no-guidance control does not
- [ ] 4.4 Run the repository gates — verification: `task check:core`, `task
  generate:check`, and `openspec validate --changes --strict` are green

## 5. Archive

- [ ] 5.1 Validate, verify, and archive — verification: `openspec validate
  spec-briefing --strict` passes; the `openspec-verify-change` report ends
  with "All checks passed. Ready for archive." and carries no finding and no
  suggestion (any finding or suggestion is rework followed by another
  verify); `openspec archive spec-briefing --yes` then creates
  `openspec/specs/briefing/spec.md` from the delta

## 6. Repository rule

- [ ] 6.1 Write the archive rule into the project rules of `AGENTS.md`
  (English) and its `CLAUDE.md` mirror, following the repo's agents-md
  conventions — verification: the mirror resolves to the sibling
  `AGENTS.md` or equals it; `task docs:check` and the `AGENTS.md` contract
  tests pass

## Workflow follow-up

- The legacy `specs/capabilities/{skills,commands}/briefing.md` retirement
  stays in `renegotiate-foundation`.

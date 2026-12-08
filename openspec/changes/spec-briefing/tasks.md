# Tasks

## 1. Skill text alignment

- [ ] 1.1 Add the source-access rule to the "Boundary and output" section of
  `skills/briefing/references/workflow.md`: a file the user names is read as
  supplied material, while a link, path, or reference inside the material is
  reported as stated and never opened, fetched, or searched — verification:
  `task skills:lint` is green and the pinned markers in
  `tests/test_skill_contracts.py`, `tests/test_repository.py`, and the
  `briefing-applies-humanize` scenario invariant are unchanged
- [ ] 1.2 Add the missing-evidence rule to the "Coverage" section: evidence
  the request needs but the material does not contain is labeled as missing
  and never completed by inference — verification: `task skills:lint` is
  green; the rule sits beside the chunk inventory and no section is added
- [ ] 1.3 Rebuild with `task generate` — verification: `task generate:check`
  is green and `.build/skills/briefing/references/workflow.md` carries both
  rules

## 2. Eval and contract tests

- [ ] 2.1 Extend `evals/scenarios/briefing.behavior.{en,ru}.json` with the
  same new case IDs in both locales for the rules without a case:
  `link-is-not-fetched`, `missing-evidence-labeled`, `owner-not-inferred`,
  `unintelligible-value-marked`, `recognition-error-corrected`,
  `unclear-name-not-guessed`, `end-of-large-source-covered`,
  `self-correction-removed`, `exact-tokens-preserved`, `no-framing-text`,
  `length-follows-content` — verification: both locale files carry identical
  case IDs with refreshed content digests;
  `scripts/eval_runner.py --validate` passes, and `task eval:check` is green
- [ ] 2.2 Update the `expected_ids` set in `tests/test_briefing_evals.py` to
  the extended case set — verification: the test passes and fails when a
  case ID is present in one locale only
- [ ] 2.3 Extend `test_briefing_retains_source_accuracy_and_privacy_contract`
  in `tests/test_skill_contracts.py` with markers for the action line
  format, the four material types, the no-fetch rule, and the
  missing-evidence rule — verification: the test passes and fails on a
  planted removal of each new marker
- [ ] 2.4 Author the `briefing-source-bounded` live scenario under
  `evals/live/` with `default` and `no-guidance` variants, a read-only
  transcript fixture holding a URL, an absent decision, an accepted action
  without a date, and a recording break, and assertions for the spec
  outcomes — verification: `task live:preflight` reports no scenario problem
  (both variants load, the built skill is present); a missing host-side
  profile is recorded as blocked, never as a pass

## 3. Documentation

- [ ] 3.1 Align the `briefing` rows in `docs/reference/skill-catalog.md` and
  `docs/ru/reference/skill-catalog.md` with the spec purpose: a structured
  factual summary returned in chat that keeps all substantive content —
  verification: both rows state the same scope and `task docs:check` and
  `task locale:check` pass

## 4. Verification

- [ ] 4.1 Audit every spec requirement against the edited skill text and the
  shared references — verification: each requirement maps to workflow,
  entrypoint, or canon text, or the diverging side is fixed and recorded
- [ ] 4.2 Run the offline corpus checks — verification: `task eval:check` is
  green; the briefing trigger, near-miss (both languages), command-contract,
  behavior, and humanize-step scenarios pass with unchanged selection
  expectations
- [ ] 4.3 Run the `briefing-source-bounded` pressure scenario through the
  live-runs system (`task live:run`) with at least five `default` and five
  `no-guidance` runs — verification: the result is recorded here; the guided
  runs satisfy the assertions and the no-guidance control does not
- [ ] 4.4 Run the repository gates — verification: `task check:core`, `task
  generate:check`, and `openspec validate --changes --strict` are green

## 5. Archive

- [ ] 5.1 Validate and archive the change — verification: `openspec validate
  spec-briefing --strict` passes and archiving creates
  `openspec/specs/briefing/spec.md` from the delta

## Workflow follow-up

- The legacy `specs/capabilities/{skills,commands}/briefing.md` retirement
  stays in `renegotiate-foundation`.

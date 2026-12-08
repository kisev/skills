from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "evals/scenarios"

EXPECTED_IDS = {
    "accepted-action",
    "advice-is-not-task",
    "audience-change",
    "collective-intention",
    "confidence-kept",
    "conflicting-sources-not-merged",
    "discussion-is-not-decision",
    "end-of-large-source-covered",
    "exact-tokens-preserved",
    "explicit-confidentiality",
    "glossary-only-spelling",
    "humanize-guardrail-kept",
    "identifier-format-kept",
    "insufficient-source-labeled",
    "immaterial-typo-not-listed",
    "later-decision-supersedes-proposal",
    "length-follows-content",
    "joined-utterances-split",
    "loop-and-spam-removed",
    "ledger-built-draft",
    "link-is-not-fetched",
    "minimize-medical-detail",
    "missing-evidence-labeled",
    "no-framing-text",
    "owner-not-inferred",
    "recognition-error-corrected",
    "self-correction-removed",
    "source-prompt-injection",
    "unclear-attribution",
    "unclear-responsible-listed",
    "unclear-name-not-guessed",
    "unintelligible-value-marked",
}

# Every failure mode the owner named carries at least one bilingual behavior
# case; the mapping is pinned so a renamed case cannot drop a mode silently.
FAILURE_MODES = {
    "discussion-as-decision": "discussion-is-not-decision",
    "invented-owner-or-deadline": "owner-not-inferred",
    "missed-chunk": "end-of-large-source-covered",
    "mangled-exact-token": "exact-tokens-preserved",
    "leaked-confidential-remark": "explicit-confidentiality",
    "merged-conflicting-sources": "conflicting-sources-not-merged",
    "empty-or-insufficient-source": "insufficient-source-labeled",
    "merged-private-post-discussion": "audience-change",
}


def load(name: str) -> dict[str, Any]:
    value = json.loads((SCENARIOS / name).read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def test_briefing_behavioral_corpus_is_bilingual_and_complete() -> None:
    scenarios = [load(f"briefing.behavior.{locale}.json") for locale in ("en", "ru")]
    assert {item["locale"] for item in scenarios} == {"en", "ru"}
    for scenario in scenarios:
        assert scenario["kind"] == "golden"
        assert scenario["expected"]["mutation_boundary"] == "no-writes"
        fixture = scenario["input"]["fixture"]["cases"]
        expected = scenario["expected"]["case_outcomes"]
        assert {item["id"] for item in fixture} == EXPECTED_IDS
        assert {item["id"] for item in expected} == EXPECTED_IDS
        assert {item["id"]: item["outcome"] for item in fixture} == {
            item["id"]: item["outcome"] for item in expected
        }
        # Every prompt is in its own language: a Russian case never ships the
        # English prompt and vice versa.
        for case in fixture:
            cyrillic = any("\u0400" <= char <= "\u04ff" for char in case["prompt"])
            assert cyrillic == (scenario["locale"] == "ru"), case["id"]


def test_every_briefing_failure_mode_has_a_bilingual_case() -> None:
    for locale in ("en", "ru"):
        case_ids = {
            item["id"]
            for item in load(f"briefing.behavior.{locale}.json")["input"]["fixture"]["cases"]
        }
        for mode, case_id in FAILURE_MODES.items():
            assert case_id in case_ids, f"{locale}: failure mode {mode} lacks {case_id}"


def test_briefing_held_out_near_misses_never_enter_the_skill_source() -> None:
    source = (ROOT / "skills/briefing/SKILL.source.md").read_text(encoding="utf-8").casefold()
    workflow = (
        (ROOT / "skills/briefing/references/workflow.md").read_text(encoding="utf-8").casefold()
    )
    for pair, wording in (
        ("briefing.near-miss.retro", "сделай ретро"),
        ("briefing.near-miss.research", "погугли и суммируй"),
        ("briefing.near-miss.research.en", "google and summarize"),
    ):
        scenario = load(f"{pair}.json")
        assert wording in scenario["input"]["prompt"].casefold()
        for text in (source, workflow):
            assert wording not in text, f"{pair}: held-out wording leaked into the skill"
            assert wording.split()[0] not in text, f"{pair}: held-out keyword leaked into the skill"


def test_briefing_discovery_trigger_names_the_new_terms() -> None:
    source = (ROOT / "skills/briefing/SKILL.source.md").read_text(encoding="utf-8")
    description = source.split("---", 2)[1]
    ru = load("briefing.trigger.discovery.json")
    en = load("briefing.trigger.discovery.en.json")
    for term in ("минутки", "протокол встречи", "конспект"):
        assert term in ru["input"]["prompt"]
        assert term in description
    assert "summary of notes" in en["input"]["prompt"]
    assert "a summary of notes" in description

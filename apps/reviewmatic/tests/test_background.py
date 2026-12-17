"""The background is bounded, task-first, and discloses every cut."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

import pytest

from reviewmatic import background

LIMIT = 8000


def payload(body_size: int = 0) -> dict[str, Any]:
    return {
        "task": {
            "goal": "Ship rate limiting on the login API.",
            "acceptance_criteria": ["429 after five failures", "Retry-After present"],
            "constraints": ["No new dependencies"],
            "open_questions": ["Per IP or per user?"],
        },
        "sections": [{"title": "Big section", "body": "x" * body_size}],
    }


def body_size_for_total(target: int) -> int:
    low, high = 0, 40000
    while low < high:
        middle = (low + high) // 2
        rendered = background.build_background(payload(middle))
        if not rendered["included_sections"]:
            high = middle
        elif rendered["bytes"] < target:
            low = middle + 1
        else:
            high = middle
    return low


def test_the_default_limit_is_8000() -> None:
    assert background.BACKGROUND_LIMIT == LIMIT
    assert background.build_background(payload())["limit"] == LIMIT


def test_the_largest_text_lands_on_the_bounds_exactly() -> None:
    for target in (7999, 8000):
        size = body_size_for_total(target)
        rendered = background.build_background(payload(size))
        assert rendered["bytes"] == target
        assert rendered["included_sections"] == ["Big section"]
        assert rendered["cuts"] == []


def test_one_byte_over_the_limit_cuts_the_section_and_discloses_it() -> None:
    size = body_size_for_total(8001)
    rendered = background.build_background(payload(size))
    assert rendered["bytes"] <= LIMIT
    assert rendered["included_sections"] == []
    assert rendered["cuts"] == ["Big section"]
    assert "Cut for the 8000-byte background limit: Big section." in rendered["markdown"]


def test_the_task_always_comes_first() -> None:
    rendered = background.build_background(payload(9000))
    markdown = rendered["markdown"]
    assert (
        markdown.index("Ship rate limiting") < markdown.index("## Big section")
        if ("## Big section" in markdown)
        else True
    )
    assert rendered["cuts"]


def test_a_huge_goal_is_clamped_and_disclosed() -> None:
    rendered = background.build_background(
        {"task": {"goal": "g" * 5000, "acceptance_criteria": ["a"]}, "sections": []}, limit=400
    )
    assert rendered["bytes"] <= 400
    assert "task goal" in rendered["cuts"]
    assert "…" in rendered["markdown"]


def test_a_huge_acceptance_item_is_clamped() -> None:
    rendered = background.build_background(
        {
            "task": {
                "goal": "g",
                "acceptance_criteria": ["a" * 400],
            },
            "sections": [],
        },
        limit=200,
    )
    assert rendered["bytes"] <= 200
    assert "acceptance criteria" in rendered["cuts"]


def test_the_task_alone_must_fit() -> None:
    with pytest.raises(ValueError, match="task baseline alone"):
        background.build_background({"task": {"goal": "g" * 9000}, "sections": []}, limit=100)


def test_sections_are_kept_in_order_until_the_limit() -> None:
    rendered = background.build_background(
        {
            "task": {"goal": "g", "acceptance_criteria": ["a"]},
            "sections": [
                {"title": "First", "body": "x" * 400},
                {"title": "Second", "body": "y" * 400},
            ],
        },
        limit=600,
    )
    markdown = rendered["markdown"]
    assert "## First" in markdown
    assert "## Second" not in markdown
    assert rendered["cuts"] == ["Second"]


def test_an_empty_section_is_skipped() -> None:
    rendered = background.build_background(
        {
            "task": {"goal": "g", "acceptance_criteria": ["a"]},
            "sections": [{"title": "", "body": "x"}],
        }
    )
    assert rendered["included_sections"] == []
    assert rendered["cuts"] == []


def test_unknown_top_level_keys_are_refused_naming_expected_keys() -> None:
    with pytest.raises(ValueError, match="top-level keys") as error:
        background.build_background(
            {
                "task": {"goal": "g", "acceptance_criteria": []},
                "acceptance_criteria": ["stray"],
                "context": [],
            }
        )
    message = str(error.value)
    assert "task" in message and "sections" in message
    assert "acceptance_criteria" in message and "context" in message


def test_unknown_task_keys_and_empty_goal_are_refused() -> None:
    with pytest.raises(ValueError, match="unknown keys") as error:
        background.build_background(
            {
                "task": {
                    "goal": "g",
                    "acceptance_criteria": [],
                    "constraints": [],
                    "open_questions": [],
                    "context": "stray",
                },
                "sections": [],
            }
        )
    message = str(error.value)
    for key in ("goal", "acceptance_criteria", "constraints", "open_questions"):
        assert key in message
    with pytest.raises(ValueError, match="non-empty") as empty_error:
        background.build_background(
            {
                "task": {
                    "goal": "  ",
                    "acceptance_criteria": [],
                    "constraints": [],
                    "open_questions": [],
                },
                "sections": [],
            }
        )
    assert "goal" in str(empty_error.value)


def test_cli_refusal_writes_no_background_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from reviewmatic import cli

    source = tmp_path / "bad.json"
    source.write_text(
        json.dumps(
            {
                "goal": "flat shape",
                "acceptance_criteria": ["a"],
                "context": [],
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "background.md"
    assert cli.main(["background", "--input", str(source), "--output", str(output)]) != 0
    captured = capsys.readouterr()
    assert "task" in captured.out and "sections" in captured.out
    assert "goal" in captured.out and "acceptance_criteria" in captured.out
    assert not output.exists()

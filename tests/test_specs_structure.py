from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_legacy_specs_tree_is_removed_and_openspec_is_the_single_home() -> None:
    assert not (ROOT / "specs").exists()
    assert (ROOT / "openspec" / "config.yaml").is_file()
    assert (ROOT / "openspec" / "specs").is_dir()
    assert any((ROOT / "openspec" / "specs").glob("*/spec.md"))

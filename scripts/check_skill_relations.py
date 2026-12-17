#!/usr/bin/env python3
"""Validate declared skill families and the relation dependency boundary.

Hard relations (`requires` and `uses`) may only join skills of one family, with
one explicit exception: any skill may `uses` a declared hub. Recommendations
stay unrestricted because they are install suggestions, not dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELATION_TYPES = ("requires", "uses", "recommends")
DEPENDENCY_TYPES = ("requires", "uses")


class RelationContractError(Exception):
    """The relation contract or a dependency crosses a family boundary."""


def _string_list(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise RelationContractError(f"{label} must be a list of non-empty strings")
    if len(value) != len(set(value)):
        raise RelationContractError(f"{label} must not contain duplicates")
    return list(value)


def validate_contract(payload: object, skill_names: set[str]) -> None:
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise RelationContractError("skill relations version must be 1")
    families = payload.get("families")
    hubs = _string_list(payload.get("hubs"), "relation hubs")
    if not isinstance(families, dict) or not families:
        raise RelationContractError("skill relations must declare families")
    membership: dict[str, str] = {}
    for family, members_value in families.items():
        if not isinstance(family, str) or not family:
            raise RelationContractError("family names must be non-empty strings")
        members = _string_list(members_value, f"family {family}")
        if not members:
            raise RelationContractError(f"family {family} must not be empty")
        for member in members:
            if member not in skill_names:
                raise RelationContractError(f"family {family} names an unknown skill: {member}")
            if member in membership:
                raise RelationContractError(
                    f"skill {member} belongs to two families: {membership[member]} and {family}"
                )
            membership[member] = family
    for hub in hubs:
        if hub not in skill_names:
            raise RelationContractError(f"relation hub names an unknown skill: {hub}")
    entries = payload.get("relations")
    if not isinstance(entries, list):
        raise RelationContractError("skill relations must be a list")
    for entry in entries:
        if not isinstance(entry, dict):
            raise RelationContractError("skill relation entries must be objects")
        source, target, relation_type = entry.get("from"), entry.get("to"), entry.get("type")
        if source not in skill_names or target not in skill_names:
            raise RelationContractError(f"relation names an unknown skill: {source} -> {target}")
        if relation_type not in RELATION_TYPES:
            raise RelationContractError(f"unknown skill relation type: {relation_type!r}")
        if relation_type in DEPENDENCY_TYPES:
            same_family = source in membership and membership.get(source) == membership.get(target)
            if not same_family and not (relation_type == "uses" and target in hubs):
                raise RelationContractError(
                    f"cross-family {relation_type} dependency: {source} -> {target}"
                )


def load_skill_names(root: Path) -> set[str]:
    return {
        path.parent.name for path in (root / "skills").glob("*/SKILL.source.md") if path.is_file()
    }


def validate_repository(root: Path = ROOT, relations_path: Path | None = None) -> None:
    path = relations_path or root / "shared" / "skill-relations.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    validate_contract(payload, load_skill_names(root))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--relations", type=Path)
    args = parser.parse_args(argv)
    try:
        validate_repository(args.root.resolve(), args.relations)
    except (OSError, json.JSONDecodeError, RelationContractError) as error:
        print(f"skill relation contract violation: {error}", file=sys.stderr)
        return 1
    print("skill relation families and dependencies are clean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

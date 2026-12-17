#!/usr/bin/env python3
"""Build and verify self-contained portable skills from deduplicated sources."""

from __future__ import annotations

import argparse
import fcntl
import json
import shutil
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "shared"
SOURCES = ROOT / "skills"
MANIFEST = SHARED / "manifest.json"
RELATION_TYPES = ("requires", "uses", "recommends")
DEFAULT_OUTPUT = ROOT / ".build" / "skills"
SOURCE_ENTRYPOINT = "SKILL.source.md"
STABLE_SOURCE_URL = "https://kisev.github.io/skills"


class BuildError(Exception):
    """A build input or path safety error."""


@contextmanager
def exclusive_build_lock(output: Path) -> Iterator[None]:
    """Serialize writers so parallel gate jobs never swap the tree mid-read."""
    lock_path = output.parent / f"{output.name}.build.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def safe_relative(value: object, label: str) -> Path:
    if not isinstance(value, str) or not value or "\x00" in value or "\\" in value:
        raise BuildError(f"{label} must be a non-empty POSIX relative path")
    path = Path(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise BuildError(f"unsafe {label}: {value!r}")
    return path


def manifest_entries() -> list[tuple[Path, Path]]:
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BuildError(f"cannot read manifest: {error}") from error
    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        raise BuildError("manifest version must be 1")
    files = manifest.get("files")
    if not isinstance(files, list):
        raise BuildError("manifest files must be a list")
    entries: list[tuple[Path, Path]] = []
    destinations: set[Path] = set()
    for entry in files:
        if not isinstance(entry, dict):
            raise BuildError("manifest entries must be objects")
        source = SHARED / safe_relative(entry.get("source"), "source")
        destination = safe_relative(entry.get("destination"), "destination")
        if len(destination.parts) < 2:
            raise BuildError(f"generated destination must be inside a skill: {destination}")
        skill = SOURCES / destination.parts[0]
        if skill.is_symlink() or not (skill / SOURCE_ENTRYPOINT).is_file():
            raise BuildError(f"generated destination names an unknown skill: {destination}")
        if destination in destinations:
            raise BuildError(f"duplicate destination: {destination}")
        destinations.add(destination)
        if (
            source.is_symlink()
            or any(parent.is_symlink() for parent in source.parents if parent != SHARED)
            or not source.is_file()
        ):
            raise BuildError(f"source is not a regular file: {source}")
        try:
            source.resolve().relative_to((SHARED / "references").resolve())
        except ValueError as error:
            raise BuildError("sources must be inside shared/references") from error
        entries.append((source, destination))
    return entries


def load_relations() -> dict[str, list[dict[str, str]]]:
    """Load the curated cross-skill relation graph keyed by source skill."""
    try:
        payload = json.loads((SHARED / "skill-relations.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BuildError(f"cannot read skill relations: {error}") from error
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise BuildError("skill relations version must be 1")
    entries = payload.get("relations")
    if not isinstance(entries, list):
        raise BuildError("skill relations must be a list")
    related: dict[str, list[dict[str, str]]] = {}
    seen: set[tuple[str, str, str]] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise BuildError("skill relation entries must be objects")
        source = entry.get("from")
        target = entry.get("to")
        relation_type = entry.get("type")
        reason = entry.get("reason")
        if not isinstance(source, str) or not (SOURCES / source / SOURCE_ENTRYPOINT).is_file():
            raise BuildError(f"skill relation from names an unknown skill: {source!r}")
        if not isinstance(target, str) or not (SOURCES / target / SOURCE_ENTRYPOINT).is_file():
            raise BuildError(f"skill relation to names an unknown skill: {target!r}")
        if source == target:
            raise BuildError(f"skill relation to itself: {source}")
        if not isinstance(relation_type, str) or relation_type not in RELATION_TYPES:
            raise BuildError(f"unknown skill relation type: {relation_type!r}")
        if not isinstance(reason, str) or not reason or "\n" in reason:
            raise BuildError("skill relation reason must be a non-empty single line")
        key = (source, target, relation_type)
        if key in seen:
            raise BuildError(f"duplicate skill relation: {key[0]} -> {key[1]} ({key[2]})")
        seen.add(key)
        related.setdefault(source, []).append(
            {"name": target, "type": relation_type, "reason": reason}
        )
    for edges in related.values():
        edges.sort(key=lambda edge: (RELATION_TYPES.index(edge["type"]), edge["name"]))
    return related


def render_related_section(edges: list[dict[str, str]]) -> str:
    lines = [
        "## Related skills",
        "",
        "Every archive in this collection stays usable on its own. These declared",
        "companions are recommended installs from the same source recorded in this",
        "skill's frontmatter `source` field:",
        "",
    ]
    lines.extend(f"- `{edge['name']}` ({edge['type']}) — {edge['reason']}." for edge in edges)
    return "\n".join(lines) + "\n"


def inject_relations(root: Path, related: dict[str, list[dict[str, str]]]) -> None:
    for name, edges in related.items():
        entrypoint = root / name / "SKILL.md"
        if not entrypoint.is_file():
            raise BuildError(f"cannot inject related skills section: {name}")
        text = entrypoint.read_text(encoding="utf-8")
        if "## Related skills" in text:
            raise BuildError(f"related skills section already present: {name}")
        entrypoint.write_text(
            text.rstrip("\n") + "\n\n" + render_related_section(edges), encoding="utf-8"
        )


def check_sources(entries: list[tuple[Path, Path]]) -> None:
    if SOURCES.is_symlink() or not SOURCES.is_dir():
        raise BuildError(f"skill source root is not a directory: {SOURCES}")
    for skill in SOURCES.iterdir():
        if not skill.is_dir() or skill.is_symlink():
            continue
        entrypoint = skill / SOURCE_ENTRYPOINT
        if not entrypoint.is_file() or entrypoint.is_symlink():
            raise BuildError(f"skill source has no regular {SOURCE_ENTRYPOINT}: {skill.name}")
        if (skill / "SKILL.md").exists():
            raise BuildError(f"authored skill exposes a generated SKILL.md: {skill.name}")
        for path in skill.rglob("*"):
            if path.is_symlink():
                raise BuildError(f"symbolic link in skill source: {path.relative_to(SOURCES)}")
    for source, destination in entries:
        target = SOURCES / destination
        if target.is_symlink() or not target.is_file():
            raise BuildError(
                f"self-sufficient authored source is missing synchronized copy: {destination}"
            )
        if target.read_bytes() != source.read_bytes():
            raise BuildError(f"synchronized authored copy drift: {destination}")
        if stat.S_IMODE(target.stat().st_mode) != stat.S_IMODE(source.stat().st_mode):
            raise BuildError(f"synchronized authored copy mode drift: {destination}")


def sync_sources(entries: list[tuple[Path, Path]]) -> None:
    """Write canonical shared files into their self-sufficient authored destinations."""
    if SOURCES.is_symlink() or not SOURCES.is_dir():
        raise BuildError(f"skill source root is not a directory: {SOURCES}")
    for source, destination in entries:
        target = SOURCES / destination
        if target.is_symlink():
            raise BuildError(f"symbolic link in skill source: {destination}")
        target.parent.mkdir(parents=True, exist_ok=True)
        content = source.read_bytes()
        if not target.is_file() or target.read_bytes() != content:
            target.write_bytes(content)
        target.chmod(stat.S_IMODE(source.stat().st_mode))


def copy_source(destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(
        SOURCES,
        destination,
        symlinks=True,
        ignore=shutil.ignore_patterns("__pycache__", "ru", "en"),
    )
    for skill in destination.iterdir():
        if not skill.is_dir() or skill.is_symlink():
            continue
        source_entrypoint = skill / SOURCE_ENTRYPOINT
        if not source_entrypoint.is_file() or source_entrypoint.is_symlink():
            raise BuildError(f"built skill has no regular source entrypoint: {skill.name}")
        source_entrypoint.rename(skill / "SKILL.md")


def stamp_source(root: Path, source_url: str) -> None:
    if source_url not in {STABLE_SOURCE_URL, f"{STABLE_SOURCE_URL}/dev"}:
        raise BuildError("unsupported portable skill source URL")
    marker = f'  source: "{STABLE_SOURCE_URL}"'
    replacement = f'  source: "{source_url}"'
    for skill in root.iterdir():
        if not skill.is_dir() or skill.is_symlink():
            continue
        entrypoint = skill / "SKILL.md"
        text = entrypoint.read_text(encoding="utf-8")
        if marker not in text and source_url == STABLE_SOURCE_URL:
            continue
        if text.count(marker) != 1:
            raise BuildError(f"portable source marker must occur exactly once: {skill.name}")
        entrypoint.write_text(text.replace(marker, replacement), encoding="utf-8")


def check_materialized(root: Path, entries: list[tuple[Path, Path]]) -> None:
    """Verify generated copies in one built skill tree."""
    if root.is_symlink() or not root.is_dir():
        raise BuildError(f"materialization root is not a directory: {root}")
    expected: set[Path] = set()
    canonical_bytes = {source.read_bytes() for source, _ in entries}
    generated_names = {source.name for source, _ in entries}
    for source, relative in entries:
        expected.add(relative)
        target = root / relative
        if target.is_symlink() or not target.is_file():
            raise BuildError(f"missing or symbolic generated copy: {relative}")
        if target.read_bytes() != source.read_bytes():
            raise BuildError(f"generated copy drift: {relative}")
        if stat.S_IMODE(target.stat().st_mode) != stat.S_IMODE(source.stat().st_mode):
            raise BuildError(f"generated copy mode drift: {relative}")
    for skill in root.iterdir():
        if not skill.is_dir() or skill.is_symlink():
            continue
        if not (skill / "SKILL.md").is_file() or (skill / SOURCE_ENTRYPOINT).exists():
            raise BuildError(f"invalid built skill entrypoint: {skill.name}")
        for path in skill.rglob("*"):
            if path.is_symlink():
                raise BuildError(f"symbolic link in skill source: {path.relative_to(root)}")
            if not path.is_file():
                continue
            relative = path.relative_to(root)
            if relative in expected:
                continue
            # The manifest owns only paths whose source lives in shared/references.
            # Authored unique skill files are intentionally outside this check.
            if "portable_runtime" in relative.parts:
                raise BuildError(f"undeclared generated copy: {relative}")
            if path.name in generated_names and path.read_bytes() not in canonical_bytes:
                raise BuildError(f"undeclared generated copy: {relative}")
            if path.read_bytes() in canonical_bytes and path.name != "SKILL.md":
                raise BuildError(f"undeclared generated copy: {relative}")


def drift_problems(staged: Path, output: Path) -> list[str]:
    """Return every difference between the staged build and the output tree."""
    problems: list[str] = []
    for source in staged.rglob("*"):
        if source.is_file() and not source.is_symlink() and "__pycache__" not in source.parts:
            relative = source.relative_to(staged)
            target = output / relative
            if (
                not target.is_file()
                or target.is_symlink()
                or target.read_bytes() != source.read_bytes()
                or stat.S_IMODE(target.stat().st_mode) != stat.S_IMODE(source.stat().st_mode)
            ):
                problems.append(f"build artifact drift: {relative} (refresh with task generate)")
    for target in output.rglob("*"):
        if (
            target.is_file()
            and not target.is_symlink()
            and "__pycache__" not in target.parts
            and not (staged / target.relative_to(output)).is_file()
        ):
            problems.append(
                f"unexpected build artifact: {target.relative_to(output)}"
                " (refresh with task generate)"
            )
    return problems


def build(
    output: Path, check: bool, source_url: str = STABLE_SOURCE_URL, ensure_fresh: bool = False
) -> int:
    entries = manifest_entries()
    related = load_relations()
    check_sources(entries)
    if output.is_symlink():
        raise BuildError("output must not be a symbolic link")
    stage_parent = output.parent
    if not check or ensure_fresh:
        stage_parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="skills-build-", dir=None if check and not ensure_fresh else stage_parent
    ) as temporary:
        staged = Path(temporary) / "skills"
        copy_source(staged)
        stamp_source(staged, source_url)
        inject_relations(staged, related)
        check_materialized(staged, entries)
        if check:
            if not output.is_dir():
                print(
                    f"validated {len(entries)} portable materialization(s) in an isolated staging area"
                )
                return 0
            problems = drift_problems(staged, output)
            if problems:
                raise BuildError(problems[0])
            print(f"checked {len(entries)} portable materialization(s)")
            return 0
        with exclusive_build_lock(output):
            if ensure_fresh and output.is_dir() and not drift_problems(staged, output):
                print(f"fresh {len(entries)} portable materialization(s) at {output}")
                return 0
            if output.exists():
                shutil.rmtree(output)
            shutil.move(str(staged), output)
    print(f"built {len(entries)} portable materialization(s) at {output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--ensure-fresh",
        action="store_true",
        help="rebuild only when the output tree drifted from the sources",
    )
    parser.add_argument(
        "--sync-sources",
        action="store_true",
        help="synchronize canonical shared files into the authored skill trees",
    )
    parser.add_argument("--source-url", default=STABLE_SOURCE_URL)
    args = parser.parse_args(argv)
    try:
        entries = manifest_entries()
        if args.sync_sources:
            sync_sources(entries)
            print(f"synchronized {len(entries)} authored skill materialization(s)")
            return 0
        if args.output.is_symlink():
            raise BuildError("output must not be a symbolic link")
        return build(args.output.absolute(), args.check, args.source_url, args.ensure_fresh)
    except BuildError as error:
        parser.error(str(error))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

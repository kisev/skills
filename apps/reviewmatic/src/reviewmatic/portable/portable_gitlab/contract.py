#!/usr/bin/env python3
"""Canonical, GET-only GitLab evidence and local publication-plan contract."""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import importlib
import importlib.util
import json
import os
import re
import selectors
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, NoReturn, cast
from urllib.parse import quote as urlquote
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from collections.abc import Callable

try:
    from ..state_artifacts import (
        command_without_execution_status,
        ensure_private_directory,
        markdown_body,
        render_mutation_command,
        versioned_markdown,
        xdg_state_home,
    )
except ImportError:
    _state_path = Path(__file__).with_name("state_artifacts.py")
    if not _state_path.exists():
        _state_path = Path(__file__).parents[1] / "state_artifacts.py"
    _state_spec = importlib.util.spec_from_file_location("state_artifacts", _state_path)
    if _state_spec is None or _state_spec.loader is None:
        raise ImportError("state_artifacts runtime is unavailable")
    _state_module = importlib.util.module_from_spec(_state_spec)
    _state_spec.loader.exec_module(_state_module)
    markdown_body = _state_module.markdown_body
    command_without_execution_status = _state_module.command_without_execution_status
    ensure_private_directory = _state_module.ensure_private_directory
    render_mutation_command = _state_module.render_mutation_command
    versioned_markdown = _state_module.versioned_markdown
    xdg_state_home = _state_module.xdg_state_home

MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 1_000
MAX_CI_PIPELINES = 20
MAX_CI_JOB_PAGES = 5
MAX_CI_TRACES = 50
MAX_TRACE_BYTES = 64 * 1024
MAX_TRACE_HEADER_BYTES = 64 * 1024
MAX_HTTP_SEPARATOR_BYTES = len(b"\r\n\r\n")
TRACE_TIMEOUT_SECONDS = 45
PROCESS_CLEANUP_TIMEOUT_SECONDS = 1
MAX_PIPELINE_DEPTH = 5
ARTIFACT_VERSION = 2
ARTIFACT_SCHEMA_NAME = "artifact-contracts-v2.schema.json"
URL_RE = re.compile(
    r"^https://(?P<host>[^/?#]+)/(?P<project>.+?)/-/(?P<kind>issues|merge_requests)/(?P<iid>[1-9][0-9]*)/?$"
)
SECRET_KEY_RE = re.compile(r"(?<![A-Za-z0-9_.-])([A-Za-z0-9_.-]+)(\s*[=:]\s*)([^\s,]+)")
SECRET_START_RE = re.compile(r"(?i)^(?:token|password|secret|private[_-]?token)(?:[_.-].*)?$")
SECRET_END_RE = re.compile(r"(?i)(?:token|password|secret)$")
SECRET_LITERAL_VALUES = {"true", "false", "null"}
JSON_SECRET_RE = re.compile(
    r"(?i)([\"'](?:authorization|password|secret|private[_-]?token|api[_-]?key|"
    r"access[_-]?key(?:[_-]?id)?|client[_-]?secret|aws_session_token)[\"']\s*:\s*)"
    r"([\"'])[^\r\n]*?\2"
)
AUTHORIZATION_RE = re.compile(r"(?im)(\bauthorization\s*:\s*)[^\r\n]+")
CLOUD_CREDENTIAL_RE = re.compile(
    r"(?i)\b((?:AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|AWS_SESSION_TOKEN|"
    r"GOOGLE_API_KEY|AZURE_CLIENT_ID|AZURE_CLIENT_SECRET)\s*[=:]\s*)[^\s,]+"
)
URL_CREDENTIAL_RE = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^@\s/]+@")
PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)
LABEL_ROLE_VALUES = {
    "change_type": {"release", "feature", "bug", "maintenance", "documentation", "security"},
    "workflow_state": {
        "in_progress",
        "review",
        "blocked",
        "completed",
        "declined",
        "needs_info",
        "stale",
    },
    "urgency": {"emergency", "urgent", "standard", "low"},
    "impact": {"critical", "high", "medium", "low"},
    "compatibility": {"major", "minor", "patch"},
    "origin": {"internal", "external", "inner_source"},
}
LABEL_ROLE_ALIASES = {
    "change_type": "change_type",
    "type": "change_type",
    "kind": "change_type",
    "category": "change_type",
    "workflow_state": "workflow_state",
    "status": "workflow_state",
    "state": "workflow_state",
    "workflow": "workflow_state",
    "urgency": "urgency",
    "priority": "urgency",
    "impact": "impact",
    "risk": "impact",
    "severity": "impact",
    "compatibility": "compatibility",
    "semver": "compatibility",
    "version": "compatibility",
    "origin": "origin",
    "source": "origin",
}
LABEL_VALUE_ALIASES = {
    "change_type": {
        "release": "release",
        "delivery": "release",
        "feature": "feature",
        "enhancement": "feature",
        "capability": "feature",
        "bug": "bug",
        "defect": "bug",
        "fix": "bug",
        "maintenance": "maintenance",
        "chore": "maintenance",
        "refactor": "maintenance",
        "technical": "maintenance",
        "tech_debt": "maintenance",
        "documentation": "documentation",
        "docs": "documentation",
        "security": "security",
        "vulnerability": "security",
    },
    "workflow_state": {
        "in_progress": "in_progress",
        "progress": "in_progress",
        "doing": "in_progress",
        "development": "in_progress",
        "review": "review",
        "review_ready": "review",
        "ready_for_review": "review",
        "blocked": "blocked",
        "on_hold": "blocked",
        "completed": "completed",
        "done": "completed",
        "closed": "completed",
        "declined": "declined",
        "rejected": "declined",
        "wontfix": "declined",
        "needs_info": "needs_info",
        "need_info": "needs_info",
        "waiting_for_info": "needs_info",
        "stale": "stale",
        "inactive": "stale",
    },
    "urgency": {
        "emergency": "emergency",
        "p0": "emergency",
        "blocker": "emergency",
        "critical": "emergency",
        "urgent": "urgent",
        "p1": "urgent",
        "high": "urgent",
        "standard": "standard",
        "p2": "standard",
        "normal": "standard",
        "medium": "standard",
        "low": "low",
        "p3": "low",
    },
    "impact": {
        "critical": "critical",
        "s1": "critical",
        "high": "high",
        "s2": "high",
        "medium": "medium",
        "s3": "medium",
        "low": "low",
        "s4": "low",
    },
    "compatibility": {
        "major": "major",
        "breaking": "major",
        "minor": "minor",
        "feature": "minor",
        "patch": "patch",
        "fix": "patch",
    },
    "origin": {
        "internal": "internal",
        "team": "internal",
        "external": "external",
        "customer": "external",
        "inner_source": "inner_source",
        "innersource": "inner_source",
        "community": "inner_source",
    },
}
RELEASE_PROFILES = {"release-prepare", "release-review"}
PROFILES = {
    "task-triage": {"issues"},
    "task-review": {"issues", "merge_requests"},
    "task-prepare": {"issues"},
    "mr-prepare": {"merge_requests"},
    "release-prepare": {"merge_requests"},
    "release-review": {"merge_requests"},
}
ARTIFACT_KINDS = {
    "evidence_snapshot",
    "release_inventory",
    "publication_plan",
    "analysis_report",
    "context_package",
    "finalize_report",
}


class WorkflowError(ValueError):
    """Expected contract or collection failure."""


def release_inventory_module() -> Any:
    """Load the shared release inventory from the materialized runtime."""
    try:
        from . import release_inventory as module
    except ImportError:  # direct file loading by tests
        module = importlib.import_module("release_inventory")
    return module


class ContractArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise WorkflowError(message)


def parse_semver(
    value: object,
) -> tuple[int, int, int, tuple[str, ...], tuple[str, ...]] | None:
    if not isinstance(value, str) or not value or value.strip() != value:
        return None
    if value.count("+") > 1:
        return None
    version, separator, build_value = value.partition("+")
    if separator and not build_value:
        return None
    core, separator, prerelease_value = version.partition("-")
    if separator and not prerelease_value:
        return None
    core_values = core.split(".")
    if len(core_values) != 3 or any(
        len(item) > 64 or re.fullmatch(r"0|[1-9][0-9]*", item) is None for item in core_values
    ):
        return None

    def identifiers(raw: str, *, prerelease: bool) -> tuple[str, ...] | None:
        if not raw:
            return ()
        values = tuple(raw.split("."))
        if any(re.fullmatch(r"[0-9A-Za-z-]+", item) is None for item in values):
            return None
        if prerelease and any(
            re.fullmatch(r"[0-9]+", item) is not None and len(item) > 1 and item.startswith("0")
            for item in values
        ):
            return None
        return values

    prerelease_values = identifiers(prerelease_value, prerelease=True)
    build_values = identifiers(build_value, prerelease=False)
    if prerelease_values is None or build_values is None:
        return None
    major, minor, patch = (int(item) for item in core_values)
    return major, minor, patch, prerelease_values, build_values


def _redact_secret_match(match: re.Match[str]) -> str:
    key, separator, value = match.group(1), match.group(2), match.group(3)
    if not (SECRET_START_RE.match(key) or SECRET_END_RE.search(key)):
        return match.group(0)
    if value.lower() in SECRET_LITERAL_VALUES:
        return match.group(0)
    return f"{key}{separator}[REDACTED]"


def redact(value: str) -> str:
    redacted = PRIVATE_KEY_RE.sub("[REDACTED PRIVATE KEY]", value)
    redacted = JSON_SECRET_RE.sub(r"\1\2[REDACTED]\2", redacted)
    redacted = AUTHORIZATION_RE.sub(r"\1[REDACTED]", redacted)
    redacted = CLOUD_CREDENTIAL_RE.sub(r"\1[REDACTED]", redacted)
    redacted = URL_CREDENTIAL_RE.sub(r"\1[REDACTED]@", redacted)
    return SECRET_KEY_RE.sub(_redact_secret_match, redacted)


def emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))


def error(code: str, message: str, exit_code: int = 2) -> int:
    print(redact(message), file=sys.stderr)
    emit(
        {"status": "error", "error": {"code": code, "message": redact(message), "retryable": False}}
    )
    return exit_code


def canonical(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        + b"\n"
    )


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def capabilities(profile: str) -> int:
    emit(
        {
            "schema_version": 1,
            "payload_version": "2.0.0",
            "mutation": "local-write",
            "dry_run": True,
            "state_protocol": "private-content-addressed-artifacts",
            "external_tools": {
                "glab": shutil.which("glab") is not None,
                "git": shutil.which("git") is not None,
            },
            "destructive_flags": [],
            "profile": profile,
            "external_mutations": False,
        }
    )
    return 0


def parse_target(value: str, expected: set[str]) -> dict[str, object]:
    parsed = urlsplit(value)
    match = URL_RE.fullmatch(value)
    if (
        parsed.scheme != "https"
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
        or match is None
        or match.group("kind") not in expected
    ):
        raise WorkflowError("target must be one exact HTTPS GitLab issue or merge request URL")
    project = match.group("project")
    if not project or any(part in {"", ".", ".."} for part in project.split("/")):
        raise WorkflowError("target project path is unsafe")
    return {
        "url": value,
        "hostname": match.group("host").lower(),
        "project_path": project,
        "kind": match.group("kind"),
        "iid": int(match.group("iid")),
    }


def parse_project(value: str) -> dict[str, object]:
    parsed = urlsplit(value)
    parts = [part for part in parsed.path.split("/") if part]
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
        or len(parts) < 2
        or "-" in parts
        or any(part in {".", ".."} for part in parts)
    ):
        raise WorkflowError("project must be an exact HTTPS GitLab project URL")
    return {
        "url": value.rstrip("/"),
        "hostname": parsed.hostname.lower(),
        "project_path": "/".join(parts),
        "kind": "new_issue",
        "iid": 0,
    }


def private_directory(path: Path) -> Path:
    try:
        return ensure_private_directory(path, xdg_state_home())
    except (OSError, ValueError) as error:
        raise WorkflowError("artifact directory must be a private real directory") from error


def state_directory(profile: str, target: dict[str, object]) -> Path:
    """Collection ownership is target identity, never the calling profile."""
    if profile not in PROFILES:
        raise WorkflowError("workflow profile is unsafe")
    home = xdg_state_home()
    identity = f"{target.get('hostname', 'local')}:{target.get('project_id', target.get('project_path', 'local'))}:{target.get('kind', 'local')}:{target.get('iid', 'local')}"
    return private_directory(
        home / "agent-skills" / "gitlab" / hashlib.sha256(identity.encode()).hexdigest()[:32]
    )


def artifact_root(path: Path) -> Path:
    home = xdg_state_home()
    state_base = private_directory(home / "agent-skills")
    base = private_directory(state_base / "gitlab")
    candidate = private_directory(path)
    try:
        relative = candidate.relative_to(base)
    except ValueError as exc:
        try:
            legacy = candidate.relative_to(state_base)
        except ValueError:
            raise WorkflowError(
                "artifact root is outside canonical GitLab collection state"
            ) from exc
        if (
            len(legacy.parts) == 2
            and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", legacy.parts[0])
            and re.fullmatch(r"[a-f0-9]{20}", legacy.parts[1])
        ):
            return candidate
        raise WorkflowError("artifact root is outside canonical GitLab collection state") from exc
    if len(relative.parts) != 1 or not re.fullmatch(r"[a-f0-9]{32}", relative.name):
        raise WorkflowError("artifact root is unsafe")
    return candidate


def regular_file(path: Path, label: str) -> Path:
    try:
        metadata = path.lstat()
    except OSError as exc:
        raise WorkflowError(f"{label} is unavailable") from exc
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):
        raise WorkflowError(f"{label} must be a regular non-symlink file")
    if metadata.st_size > MAX_BYTES:
        raise WorkflowError(f"{label} exceeds the size limit")
    return path.resolve()


def read_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(regular_file(path, label).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WorkflowError(f"{label} must contain a JSON object") from exc
    if not isinstance(value, dict):
        raise WorkflowError(f"{label} must contain a JSON object")
    return value


def write_json(path: Path, value: object) -> None:
    """Only mutable state pointers use this helper; artifacts use write_artifact."""
    write_bytes(path, canonical(value))


def reject_envelope_wrapper(value: object, label: str) -> None:
    """Agent inputs often arrive wrapped in the artifact envelope the agent saw in recorded state."""
    if not isinstance(value, dict):
        return
    keys = set(value)
    if (
        "payload" in keys
        and isinstance(value["payload"], dict)
        and keys <= {"payload", "schema", "kind"}
    ):
        extra = ", ".join(sorted(keys - {"payload"})) or "schema"
        raise WorkflowError(
            f"{label} must contain the artifact payload itself, not the "
            f"{{schema, payload}} envelope wrapper; pass the object stored in the payload field "
            f"(drop the envelope keys {extra})"
        )


def write_bytes(path: Path, content: bytes) -> None:
    """Atomically replace a private mutable file."""
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise WorkflowError("state path must be a regular non-symlink file")
    target = path.resolve()
    if target.parent != path.parent.resolve():
        raise WorkflowError("state path escapes its directory")
    temporary = target.with_name(f".{target.name}.{os.urandom(8).hex()}.tmp")
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        directory_fd = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        temporary.unlink(missing_ok=True)


def write_artifact(root: Path, kind: str, payload: dict[str, Any]) -> tuple[Path, str]:
    if kind not in ARTIFACT_KINDS:
        raise WorkflowError("unknown artifact kind")
    envelope = {
        "schema": f"portable-gitlab/{kind}/v2",
        "schema_version": ARTIFACT_VERSION,
        "kind": kind,
        "created_at": datetime.now(UTC).isoformat(),
        "payload": payload,
    }
    validate_v2_artifact(envelope, kind)
    # Timestamps are state metadata; the address covers the complete immutable document.
    content = canonical(envelope)
    content_digest = hashlib.sha256(content).hexdigest()
    directory = private_directory(root / "artifacts" / kind)
    path = directory / f"{content_digest}.json"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if regular_file(path, "artifact").read_bytes() != content:
            raise WorkflowError("content-addressed artifact conflict")
        return path, content_digest
    with os.fdopen(fd, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    return path, content_digest


def write_companion(path: Path, content: str) -> tuple[Path, str]:
    """Write a private immutable companion next to its content-addressed envelope."""
    data = content.encode()
    content_digest = hashlib.sha256(data).hexdigest()
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if regular_file(path, "Markdown companion").read_bytes() != data:
            raise WorkflowError("immutable Markdown companion conflict")
        return path.resolve(), content_digest
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return path.resolve(), content_digest


def artifact_payload(path: Path, kind: str) -> tuple[dict[str, Any], dict[str, Any]]:
    value = read_json(path, "artifact")
    if (
        value.get("schema") == f"portable-gitlab/{kind}/v2"
        and value.get("kind") == kind
        and value.get("schema_version") == ARTIFACT_VERSION
        and isinstance(value.get("payload"), dict)
    ):
        validate_v2_artifact(value, kind)
        return value, value["payload"]
    # v1 snapshots are readable/finalizable but never rewritten or migrated.
    if value.get("schema_version") == 1 and kind == "evidence_snapshot":
        return value, value
    raise WorkflowError("artifact schema is invalid")


def exact_keys(value: object, required: set[str], label: str) -> dict[str, Any]:
    """Accept exactly the required keys; the refusal names every offender.

    Decision 72: a key-set refusal is the environment's answer, so it prints
    the missing and unexpected keys plus the accepted set instead of leaving
    the author to dig the shape out of a schema (MR !538 evidence)."""
    if not isinstance(value, dict):
        raise WorkflowError(f"{label} must be an object")
    keys = set(value)
    if keys == required:
        return value
    missing = sorted(required - keys)
    unexpected = sorted(keys - required)
    detail = "; ".join(
        part
        for part in (
            f"missing {missing}" if missing else "",
            f"unknown {unexpected}" if unexpected else "",
        )
        if part
    )
    raise WorkflowError(
        f"{label} has unknown or missing fields: {detail}; accepted keys are exactly "
        + ", ".join(sorted(required))
    )


def nonempty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def is_digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def is_sha(value: object, *, nullable: bool = False) -> bool:
    return (nullable and value is None) or (
        isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{1,128}", value) is not None
    )


def component_is_valid(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    required = {"items", "complete", "errors", "pages", "truncated"}
    keys = set(value)
    if keys != required and keys != required | {"applicable"}:
        return False
    return (
        isinstance(value["items"], list)
        and isinstance(value["complete"], bool)
        and isinstance(value["errors"], list)
        and all(isinstance(item, str) for item in value["errors"])
        and isinstance(value["pages"], int)
        and value["pages"] >= 0
        and isinstance(value["truncated"], bool)
        and ("applicable" not in value or isinstance(value["applicable"], bool))
    )


def is_plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def key_set(value: dict[str, object]) -> set[str]:
    return set(value)


def sets_equal(left: set[object], right: set[object]) -> bool:
    return left == right


def equal_json(left: object, right: object) -> bool:
    return canonical(left) == canonical(right)


def full_match(pattern: str, value: str) -> bool:
    return re.fullmatch(pattern, value) is not None


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def findings_are_valid(value: object) -> bool:
    if not isinstance(value, list):
        return False
    legacy = {"id"}
    detailed = {
        "id",
        "severity",
        "summary",
        "risk",
        "evidence",
        "consequence",
        "relation_to_change",
        "minimum_fix",
    }
    detail_fields = detailed - {"id", "severity", "evidence"}
    return all(
        isinstance(item, dict)
        and (set(item) == legacy or set(item) == detailed)
        and nonempty_string(item.get("id"))
        and (
            set(item) == legacy
            or (
                item.get("severity") in {"critical", "high", "medium", "low"}
                and all(nonempty_string(item.get(key)) for key in detail_fields)
                and isinstance(item.get("evidence"), list)
                and bool(item["evidence"])
                and all(nonempty_string(entry) for entry in item["evidence"])
            )
        )
        for item in value
    )


def semantic_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def semantic_role(value: str) -> str | None:
    return LABEL_ROLE_ALIASES.get(semantic_token(value))


def semantic_value(role: str, value: str) -> str | None:
    return LABEL_VALUE_ALIASES.get(role, {}).get(semantic_token(value))


def label_semantics(value: object) -> tuple[str, str] | None:
    if not isinstance(value, dict) or not nonempty_string(value.get("name")):
        return None
    name = cast("str", value["name"])
    description = value.get("description")
    if isinstance(description, str):
        marker = re.search(
            r"semantic[-_ ]role\s*[:=]\s*([^;\n]+)\s*;\s*semantic[-_ ]value\s*[:=]\s*([^;\n]+)",
            description,
            re.IGNORECASE,
        )
        if marker is not None:
            role = semantic_role(marker.group(1))
            item_value = semantic_value(role, marker.group(2)) if role is not None else None
            if role is not None and item_value in LABEL_ROLE_VALUES[role]:
                return role, item_value
            return None
    parts = re.split(r"::|:|/|=", name, maxsplit=1)
    if len(parts) != 2:
        return None
    role = semantic_role(parts[0])
    item_value = semantic_value(role, parts[1]) if role is not None else None
    if role is None or item_value not in LABEL_ROLE_VALUES[role]:
        return None
    return role, item_value


def label_intent_is_valid(value: object) -> bool:
    if not isinstance(value, dict) or set(value) != set(LABEL_ROLE_VALUES):
        return False
    return all(
        item is None or (isinstance(item, str) and item in LABEL_ROLE_VALUES[role])
        for role, item in value.items()
    )


def review_labels(bundle: dict[str, Any], intent: dict[str, str | None]) -> dict[str, Any]:
    labels_component = bundle.get("labels")
    object_value = bundle.get("object")
    if not isinstance(labels_component, dict) or not isinstance(object_value, dict):
        raise WorkflowError("label evidence is unavailable")
    raw_current = object_value.get("labels")
    if not isinstance(raw_current, list) or not all(isinstance(item, str) for item in raw_current):
        raise WorkflowError("current MR labels are invalid")
    current = cast("list[str]", raw_current)
    semantics_by_name: dict[str, set[tuple[str, str]]] = {}
    for item in cast("list[object]", labels_component.get("items", [])):
        semantics = label_semantics(item)
        if semantics is None or not isinstance(item, dict) or not isinstance(item.get("name"), str):
            continue
        semantics_by_name.setdefault(item["name"], set()).add(semantics)
    resolved_by_name = {
        name: next(iter(values)) for name, values in semantics_by_name.items() if len(values) == 1
    }
    candidates: dict[tuple[str, str], list[str]] = {}
    for name, semantics in resolved_by_name.items():
        candidates.setdefault(semantics, []).append(name)
    for names in candidates.values():
        names.sort(key=str.casefold)
    add: list[str] = []
    remove: list[str] = []
    unresolved: list[str] = []
    unsupported: list[str] = []
    decisions: list[dict[str, Any]] = []
    catalog_complete = labels_component.get("complete") is True
    for role in LABEL_ROLE_VALUES:
        requested = intent[role]
        current_for_role = [
            name for name in current if resolved_by_name.get(name, (None, None))[0] == role
        ]
        if requested is None:
            decisions.append(
                {
                    "role": role,
                    "intent": None,
                    "current": current_for_role,
                    "desired_label": None,
                    "action": "keep",
                    "reason": "no semantic intent supplied",
                }
            )
            continue
        matching = candidates.get((role, requested), []) if catalog_complete else []
        if not catalog_complete or len(matching) > 1:
            reason = (
                "project label catalog is incomplete"
                if not catalog_complete
                else "multiple project labels match the same semantic intent"
            )
            unresolved.append(f"{role}={requested}: {reason}")
            decisions.append(
                {
                    "role": role,
                    "intent": requested,
                    "current": current_for_role,
                    "desired_label": None,
                    "action": "unresolved",
                    "reason": reason,
                }
            )
            continue
        if not matching:
            unsupported.append(f"{role}={requested}")
            decisions.append(
                {
                    "role": role,
                    "intent": requested,
                    "current": current_for_role,
                    "desired_label": None,
                    "action": "unsupported",
                    "reason": "semantic role and value are not represented in the project catalog",
                }
            )
            continue
        desired_label = matching[0]
        role_remove = [name for name in current_for_role if name != desired_label]
        for name in role_remove:
            if name not in remove:
                remove.append(name)
        if desired_label not in current and desired_label not in add:
            add.append(desired_label)
        decisions.append(
            {
                "role": role,
                "intent": requested,
                "current": current_for_role,
                "desired_label": desired_label,
                "action": "change" if role_remove or desired_label in add else "keep",
                "reason": "unique semantic match in the project label catalog",
            }
        )
    proposed = [name for name in current if name not in remove]
    proposed.extend(name for name in add if name not in proposed)
    return {
        "complete": catalog_complete and not unresolved,
        "intent": intent,
        "current": current,
        "proposed": proposed,
        "add": add,
        "remove": remove,
        "decisions": decisions,
        "unresolved": unresolved,
        "unsupported_intents": unsupported,
    }


def label_review_is_valid(value: object) -> bool:
    if not isinstance(value, dict) or set(value) != {
        "complete",
        "intent",
        "current",
        "proposed",
        "add",
        "remove",
        "decisions",
        "unresolved",
        "unsupported_intents",
    }:
        return False
    if (
        not isinstance(value["complete"], bool)
        or not label_intent_is_valid(value["intent"])
        or not all(
            isinstance(value[key], list) and all(isinstance(item, str) for item in value[key])
            for key in (
                "current",
                "proposed",
                "add",
                "remove",
                "unresolved",
                "unsupported_intents",
            )
        )
        or not isinstance(value["decisions"], list)
    ):
        return False
    decisions = cast("list[object]", value["decisions"])
    required = {"role", "intent", "current", "desired_label", "action", "reason"}
    if not all(
        isinstance(item, dict)
        and set(item) == required
        and isinstance(item.get("role"), str)
        and item["role"] in LABEL_ROLE_VALUES
        and (
            item.get("intent") is None
            or (
                isinstance(item.get("intent"), str)
                and item["intent"] in LABEL_ROLE_VALUES[item["role"]]
            )
        )
        and isinstance(item.get("current"), list)
        and all(isinstance(name, str) for name in item["current"])
        and (item.get("desired_label") is None or isinstance(item.get("desired_label"), str))
        and item.get("action") in {"keep", "change", "unsupported", "unresolved"}
        and nonempty_string(item.get("reason"))
        for item in decisions
    ):
        return False
    typed_decisions = cast("list[dict[str, Any]]", decisions)
    roles = [item["role"] for item in typed_decisions]
    current = cast("list[str]", value["current"])
    add = cast("list[str]", value["add"])
    remove = cast("list[str]", value["remove"])
    expected = [name for name in current if name not in remove]
    expected.extend(name for name in add if name not in expected)
    return (
        len(roles) == len(LABEL_ROLE_VALUES)
        and set(roles) == set(LABEL_ROLE_VALUES)
        and all(name in current for item in typed_decisions for name in item["current"])
        and all(name in current for name in remove)
        and all(name in value["proposed"] for name in add)
        and not set(add).intersection(remove)
        and len(add) == len(set(add))
        and len(remove) == len(set(remove))
        and (
            value["complete"] is False
            or (
                not value["unresolved"]
                and all(item["action"] != "unresolved" for item in typed_decisions)
            )
        )
        and value["proposed"] == expected
    )


def code_review_label_review_is_valid(value: object) -> bool:
    required = {
        "complete",
        "catalog_sha256",
        "catalog",
        "assessments",
        "current",
        "add",
        "remove",
        "proposed",
        "unresolved",
        "semver",
    }
    if not isinstance(value, dict) or set(value) != required:
        return False
    if (
        value.get("complete") is not True
        or not is_digest(value.get("catalog_sha256"))
        or not isinstance(value.get("catalog"), list)
        or not isinstance(value.get("assessments"), list)
        or not all(
            isinstance(value.get(key), list)
            and len(value[key]) == len(set(value[key]))
            and all(isinstance(item, str) for item in value[key])
            for key in ("current", "add", "remove", "proposed", "unresolved")
        )
        or not isinstance(value.get("semver"), dict)
        or set(value["semver"]) != {"impact", "candidates", "selected"}
        or value["semver"].get("impact")
        not in {"major", "minor", "patch", "none", "not_applicable"}
        or not isinstance(value["semver"].get("candidates"), list)
        or not all(isinstance(item, str) for item in value["semver"]["candidates"])
        or (
            value["semver"].get("selected") is not None
            and not isinstance(value["semver"].get("selected"), str)
        )
    ):
        return False
    catalog = cast("list[object]", value["catalog"])
    assessments = cast("list[object]", value["assessments"])
    if not all(
        isinstance(item, dict)
        and set(item) == {"name", "description"}
        and nonempty_string(item.get("name"))
        and (item.get("description") is None or isinstance(item.get("description"), str))
        for item in catalog
    ) or not all(
        isinstance(item, dict)
        and set(item) == {"name", "description", "status", "rationale", "current"}
        and nonempty_string(item.get("name"))
        and (item.get("description") is None or isinstance(item.get("description"), str))
        and item.get("status") in {"applicable", "inapplicable", "unresolved"}
        and nonempty_string(item.get("rationale"))
        and isinstance(item.get("current"), bool)
        for item in assessments
    ):
        return False
    catalog_names = [cast("dict[str, Any]", item)["name"] for item in catalog]
    assessment_by_name = {
        cast("dict[str, Any]", item)["name"]: cast("dict[str, Any]", item) for item in assessments
    }
    current = cast("list[str]", value["current"])
    add = cast("list[str]", value["add"])
    remove = cast("list[str]", value["remove"])
    proposed = sorted((set(current) - set(remove)) | set(add), key=str.casefold)
    return (
        value["catalog_sha256"] == digest(value["catalog"])
        and len(catalog_names) == len(set(catalog_names)) == len(assessment_by_name)
        and set(catalog_names) == set(assessment_by_name)
        and set(current).issubset(catalog_names)
        and set(add).issubset(catalog_names)
        and set(remove).issubset(current)
        and not set(add) & set(remove)
        and proposed == value["proposed"]
        and set(value["unresolved"])
        == {name for name, item in assessment_by_name.items() if item["status"] == "unresolved"}
        and all((name in current) is item["current"] for name, item in assessment_by_name.items())
    )


def companions_are_valid(value: object) -> bool:
    if not isinstance(value, list):
        return False
    names: set[str] = set()
    for item in value:
        if not isinstance(item, dict) or set(item) != {"name", "content", "sha256"}:
            return False
        name, content, content_digest = item["name"], item["content"], item["sha256"]
        if (
            not isinstance(name, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}", name) is None
            or name in names
            or not isinstance(content, str)
            or not is_digest(content_digest)
            or hashlib.sha256(content.encode()).hexdigest() != content_digest
        ):
            return False
        names.add(name)
    return True


# Decision 80/B3: an author may decline the release illustration. The declined
# form is the canonical note below - never an invented prompt (a dummy value
# would fabricate artwork direction the user never chose). The stored
# release_content schema keeps its required non-empty string, so the note is
# the honest stored representation, and every consumer below treats it as
# "no artwork": no prompt asset, no announcement attachment.
ILLUSTRATION_DECLINED_NOTE = "Illustration declined for this release: no artwork ships with it."


def illustration_is_declined(content: dict[str, Any]) -> bool:
    return str(content.get("illustration_prompt")) == ILLUSTRATION_DECLINED_NOTE


def normalize_release_content_input(value: object, base_directory: Path) -> dict[str, Any]:
    """Materialize the authoring content input into the stored release_content
    form (decision 80/B3+B5): description and announcement may arrive as prose
    asset files referenced by ``description_file``/``announcement_file``, and
    an empty ``illustration_prompt`` records the declined illustration. The
    frozen stored shape is produced here; the input file itself is never
    stored, so long prose never travels through JSON strings."""
    if not isinstance(value, dict):
        raise WorkflowError("release content input must be a JSON object")
    known = {
        "title",
        "description",
        "version",
        "announcement",
        "illustration_prompt",
        "label_intent",
        "milestone_title",
        "contributors",
        "reviewers",
        "illustration_style",
        "semver_rationale",
        "description_file",
        "announcement_file",
    }
    unknown = sorted(set(value) - known)
    if unknown:
        raise WorkflowError(
            "release content input has unknown keys "
            + ", ".join(unknown)
            + "; description and announcement are prose assets referenced by "
            "description_file/announcement_file or inline non-empty strings"
        )
    content = {
        key: value[key] for key in value if key not in {"description_file", "announcement_file"}
    }
    for prose_key, file_key in (
        ("description", "description_file"),
        ("announcement", "announcement_file"),
    ):
        if file_key in value:
            if not isinstance(value[file_key], str) or value[file_key] == "":
                raise WorkflowError(f"{file_key} must name the prose asset file for {prose_key}")
            if isinstance(content.get(prose_key), str) and content[prose_key] != "":
                raise WorkflowError(
                    f"provide either the inline {prose_key} or {file_key}, never both"
                )
            prose_path = Path(cast("str", value[file_key]))
            if not prose_path.is_absolute():
                prose_path = base_directory / prose_path
            if not prose_path.is_file():
                raise WorkflowError(
                    f"release {prose_key} prose asset {prose_path} is missing; author the "
                    "file first - scaffold never writes prose for you"
                )
            try:
                prose = regular_file(prose_path, f"release {prose_key} prose asset").read_text(
                    encoding="utf-8"
                )
            except (OSError, UnicodeDecodeError) as exc:
                raise WorkflowError(
                    f"release {prose_key} prose asset {prose_path} is unreadable; author the "
                    "file first - scaffold never writes prose for you"
                ) from exc
            if prose.strip() == "":
                raise WorkflowError(
                    f"release {prose_key} prose asset {prose_path} is empty; author the prose "
                    "before scaffolding"
                )
            content[prose_key] = prose
        if not isinstance(content.get(prose_key), str) or content[prose_key] == "":
            raise WorkflowError(
                f"{prose_key} must be non-empty prose: inline it or reference the prose asset "
                f"with {file_key}"
            )
    prompt = content.get("illustration_prompt")
    if not isinstance(prompt, str):
        raise WorkflowError(
            "illustration_prompt must be present: an empty string declines the illustration "
            "(the runtime records the declined note), and a non-empty string is the artwork "
            "prompt - never invent one when the illustration is declined"
        )
    if prompt == "":
        content["illustration_prompt"] = ILLUSTRATION_DECLINED_NOTE
    return cast("dict[str, Any]", content)


PEOPLE_SECTION_RE = re.compile(
    r"(?im)^\s*(?:#{1,6}\s*|\*\*)?\s*(?P<label>contributors?|reviewers?)\b"
)


def text_has_people_section(text: object, label: str) -> bool:
    if not isinstance(text, str):
        return False
    return any(
        match.group("label").casefold().startswith(label)
        for match in PEOPLE_SECTION_RE.finditer(text)
    )


def release_people_sections(bundle: dict[str, Any]) -> tuple[bool, bool]:
    """Whether the current description or local templates already use people sections."""
    texts: list[object] = []
    object_value = bundle.get("object")
    if isinstance(object_value, dict):
        texts.append(object_value.get("description"))
    project = bundle.get("project")
    if isinstance(project, dict):
        templates = project.get("mr_templates")
        if isinstance(templates, dict):
            texts.extend(
                item.get("body")
                for item in cast("list[object]", templates.get("items", []))
                if isinstance(item, dict)
            )
    return (
        any(text_has_people_section(text, "contributor") for text in texts),
        any(text_has_people_section(text, "reviewer") for text in texts),
    )


def derived_milestone_title(inventory: dict[str, Any]) -> str | None:
    candidates = [
        item
        for item in cast("list[object]", inventory.get("milestone_candidates") or [])
        if isinstance(item, dict) and nonempty_string(item.get("title"))
    ]
    for item in candidates:
        provenance = item.get("provenance")
        if isinstance(provenance, list) and any(
            isinstance(entry, dict) and entry.get("source") == "release_merge_request"
            for entry in provenance
        ):
            return cast("str", item["title"])
    component_titles = set()
    for item in candidates:
        provenance = item.get("provenance")
        if isinstance(provenance, list) and any(
            isinstance(entry, dict) and entry.get("source") == "component_merge_request"
            for entry in provenance
        ):
            component_titles.add(cast("str", item["title"]))
    if len(component_titles) == 1:
        return next(iter(component_titles))
    return None


def release_content_template(bundle_file: str, inventory_file: str) -> dict[str, object]:
    """Materialize the prefilled release content template with its printed
    field contract (decision 80/B2): the author edits semantics and prose
    assets only, never learns the format from runtime sources."""
    source = regular_file(Path(bundle_file), "evidence snapshot")
    _, bundle = artifact_payload(source, "evidence_snapshot")
    root = artifact_root(Path(str(bundle["artifact_root"])))
    inventory_module = release_inventory_module()
    _, release_inventory, _inventory_digest = inventory_module.validate_inventory_binding(
        inventory_file, source
    )
    authoring = private_directory(root / "authoring")
    template_path = authoring / "release-content.template.json"
    description_path = authoring / "release-description.md"
    announcement_path = authoring / "release-announcement.md"
    has_contributor_section, has_reviewer_section = release_people_sections(bundle)
    contributors = (
        [
            str(item["display"])
            for item in cast("list[dict[str, Any]]", release_inventory.get("contributors", []))
            if isinstance(item, dict) and nonempty_string(item.get("display"))
        ]
        if has_contributor_section
        else []
    )
    reviewers = (
        [
            f"@{item['username']}"
            for item in cast("list[dict[str, Any]]", release_inventory.get("reviewers", []))
            if isinstance(item, dict) and nonempty_string(item.get("username"))
        ]
        if has_reviewer_section
        else []
    )
    template = {
        "title": "",
        "description_file": description_path.name,
        "announcement_file": announcement_path.name,
        "version": "",
        "illustration_prompt": "",
        "label_intent": {
            **dict.fromkeys(LABEL_ROLE_VALUES),
            "change_type": "release",
            "compatibility": "",
        },
        "milestone_title": derived_milestone_title(release_inventory) or "",
        "contributors": contributors,
        "reviewers": reviewers,
        "illustration_style": {"preset": "", "reference": None, "custom": None},
        "semver_rationale": "",
    }
    write_json(template_path, template)
    for prose_path, role in (
        (description_path, "description"),
        (announcement_path, "announcement"),
    ):
        if not prose_path.exists():
            write_bytes(
                prose_path,
                (
                    f"<!-- Replace this whole file with the release {role} prose in the "
                    "language of the latest user request; scaffold reads it as the published "
                    f"{role}. -->\n"
                ).encode(),
            )
    milestone_titles = [
        str(item.get("title"))
        for item in cast("list[dict[str, Any]]", release_inventory.get("milestone_candidates", []))
        if isinstance(item, dict) and nonempty_string(item.get("title"))
    ]
    previous_ref = release_inventory.get("previous_ref")
    signals = semver_signals(release_inventory, bundle)
    required = required_semver(signals)
    return {
        "status": "ok",
        "summary": {
            "tldr": "Materialized the prefilled release content template and prose assets.",
            "scope": [str(cast("dict[str, Any]", bundle["target"]).get("url", "local"))],
            "risks": [],
            "checks": ["exact inventory binding", "prefilled inventory choices"],
        },
        "template_path": str(template_path),
        "prose_assets": [
            {"role": "description", "path": str(description_path)},
            {"role": "announcement", "path": str(announcement_path)},
        ],
        "inventory_choices": {
            "contributors": contributors,
            "reviewers": reviewers,
            "milestone_candidates": milestone_titles,
            "derived_milestone": derived_milestone_title(release_inventory),
            "previous_ref": previous_ref if isinstance(previous_ref, str) else None,
        },
        "version_floor": {"required": required, "signals": signals},
        "contract": {
            "reading_discipline": (
                "This response is the complete content contract: never read runtime sources, "
                "schemas, or references to learn the content format."
            ),
            "version": (
                "exact next stable SemVer bump of previous_ref "
                f"({previous_ref if isinstance(previous_ref, str) else 'none: only 1.0.0 with major'}); "
                "prerelease and build metadata fail closed; the selected bump must not be below "
                f"the derived minimum {required} and semver_rationale must explain the choice"
            ),
            "label_intent": {role: sorted(values) for role, values in LABEL_ROLE_VALUES.items()},
            "label_intent_release_rule": (
                "change_type must stay release and compatibility must be one of major, minor, "
                "patch; every other role stays null unless a label is actually applied"
            ),
            "illustration_style": (
                "preset one of pixel_art, literary, neutral_abstract, custom, or the empty "
                "string only when the illustration is declined; literary requires a non-null "
                "reference, custom requires non-null custom text, the other presets keep "
                "reference and custom null"
            ),
            "semver_rationale": (
                "required non-empty prose explaining the chosen version bump against the "
                "derived minimum and its evidence signals"
            ),
            "milestone_title": (
                "derive from the release MR milestone, else the unique component-MR milestone, "
                "else a project catalog entry named after the selected version (v<version>); "
                "ask the user only when none of those establishes it"
            ),
            "illustration_prompt": (
                "optional: leave the empty string to decline the illustration - the runtime "
                "records the declined note; never invent an artwork prompt"
            ),
            "prose": (
                "description and announcement are prose assets: author the listed .md files "
                "in the language of the latest user request; never inline long prose into the "
                "JSON, and run the humanize pass over both before scaffolding"
            ),
            "contributors_reviewers": (
                "subsets of the inventory lists, prefilled only when the current description "
                "or local template already contains the matching section; deduplicated by "
                "verified GitLab identity; keep both lists empty when no section exists"
            ),
        },
        "next_action": {
            "command": (
                f"{Path(sys.argv[0]).name} scaffold --bundle {shlex.quote(bundle_file)} "
                f"--content {shlex.quote(str(template_path))} "
                f"--inventory {shlex.quote(inventory_file)}"
            ),
            "note": ("fill the template and the two prose assets, then run the scaffold command"),
        },
        "external_mutations": False,
    }


def rebind_release_plan(plan_value: str) -> dict[str, object]:
    """One-step stale rebind (decision 80/B4): collect fresh evidence, refresh
    the inventory, and rebuild the publication plan from the recorded content
    in one invocation - the agent never re-runs the four-step chain by hand."""
    root, _plan_path, plan, _plan_digest, _source, baseline, previous_inventory = plan_context(
        plan_value
    )
    del root  # the rebuild derives its own artifact root from the fresh bundle
    if previous_inventory is None:
        raise WorkflowError(
            "the release plan rebind requires the recorded release inventory of a "
            "release-prepare plan"
        )
    content = cast("dict[str, Any]", plan["release_content"])
    target = cast("dict[str, Any]", baseline["target"])
    bundle = collect(
        target,
        "release-prepare",
        persist=True,
        locale=cast("str", baseline.get("project", {}).get("locale", "en")),
    )
    source = Path(str(bundle["preview_artifact_path"]))
    inventory_module = release_inventory_module()
    previous_ref = (
        cast("str", previous_inventory.get("previous_ref"))
        if previous_inventory.get("previous_ref_explicit")
        and isinstance(previous_inventory.get("previous_ref"), str)
        else None
    )
    inventory_result = inventory_module.prepare_inventory(
        str(source), str(previous_inventory["repo_root"]), previous_ref
    )
    _, release_inventory, inventory_digest = inventory_module.validate_inventory_binding(
        str(inventory_result["artifact_path"]), source
    )
    result = write_release_plan(
        source,
        bundle,
        release_inventory,
        inventory_digest,
        content,
        str(plan.get("plan_name") or "release-publication.md"),
    )
    before, after = fingerprint(baseline), fingerprint(bundle)
    changed = [name for name in before if before[name] != after[name]]
    finalize_result, _froot, finalize_evidence_path, finalize_bundle = finalize_plan(
        str(result["plan_pointer_path"]), str(result["binding"])
    )
    finalize_result = finalize_payload(
        finalize_result, finalize_evidence_path, finalize_bundle, "evidence_snapshot"
    )
    return {
        "status": "ok" if not changed else "rebound",
        "summary": {
            "tldr": "Rebound the publication plan to fresh evidence in one step.",
            "scope": [str(target.get("url", "local"))],
            "risks": [f"changed: {', '.join(changed)}"] if changed else [],
            "checks": ["fresh evidence", "fresh inventory", "recorded content reused verbatim"],
        },
        "changed": changed,
        "inventory": {
            "artifact_path": str(inventory_result["artifact_path"]),
            "digest": inventory_digest,
            "complete": release_inventory.get("complete") is True,
        },
        "binding": result["binding"],
        "plan_path": result["plan_path"],
        "plan_pointer_path": result["plan_pointer_path"],
        "markdown_path": result["markdown_path"],
        "finalize": finalize_result,
        "note": (
            "The recorded release content moved verbatim: nothing was re-authored. Review the "
            "printed changed fingerprints with the user, then run the printed finalize command "
            "before any publication command."
        ),
        "external_mutations": False,
    }


SEMVER_RANK = {"patch": 0, "minor": 1, "major": 2}
OPENSPEC_PLANNING_PREFIX = "openspec/changes/"


def breaking_marker(text: str) -> bool:
    """A breaking marker that ignores explicit negations."""
    for line in text.splitlines():
        if "BREAKING" not in line.upper():
            continue
        low = " ".join(line.lower().replace("**", "").replace("__", "").split())
        if re.search(r"\b(?:no|not|non)[\s-]+breaking\b", low) is not None:
            continue
        if (
            re.search(
                r"\bbreaking\b[^.;]{0,40}\b(?:not required|not needed|не требуется|не нужен)\b",
                low,
            )
            is not None
        ):
            continue
        if re.search(r"\bbreaking\b\s*:?\s*(?:нет|no|none)\b", low) is not None:
            continue
        return True
    return False


def conventional_commit_impact(text: str) -> str | None:
    subject = text.strip().splitlines()[0] if text.strip() else ""
    match = re.match(r"^(?P<type>[A-Za-z]+)(?:\([^)]*\))?(?P<bang>!)?:", subject)
    if re.search(r"BREAKING[ -]CHANGE:", text) is not None:
        return "major"
    if match is None:
        return None
    if match.group("bang"):
        return "major"
    if match.group("type").lower() == "feat":
        return "minor"
    return None


def git_text(root: str, args: list[str]) -> str | None:
    git = shutil.which("git")
    if git is None:
        return None
    try:
        completed = subprocess.run(
            [git, "-C", root, *args],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def diff_breaking_signals(inventory: dict[str, Any]) -> list[tuple[str, str]]:
    root = inventory.get("repo_root")
    previous = inventory.get("previous_sha")
    head = inventory.get("head_sha")
    if not all(isinstance(value, str) and value for value in (root, previous, head)):
        return []
    output = git_text(
        cast("str", root), ["diff", "--unified=0", "--no-color", f"{previous}..{head}"]
    )
    if not output or len(output.encode()) > MAX_BYTES:
        return []
    signals: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    path = "diff"
    for line in output.splitlines():
        if line.startswith("+++ b/"):
            path = line[6:]
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if breaking_marker(line[1:]):
            reason = (
                "breaking_plan_doc"
                if path.startswith(OPENSPEC_PLANNING_PREFIX)
                else "breaking_diff"
            )
            key = (path, reason)
            if key not in seen:
                seen.add(key)
                signals.append((path, reason))
    return signals


def resolved_label_semantics(label: str, bundle: dict[str, Any] | None) -> tuple[str, str] | None:
    if isinstance(bundle, dict):
        labels = bundle.get("labels")
        if isinstance(labels, dict):
            for item in cast("list[object]", labels.get("items", [])):
                if isinstance(item, dict) and item.get("name") == label:
                    semantics = label_semantics(item)
                    if semantics is not None:
                        return semantics
    return label_semantics({"name": label})


def semver_signals(
    inventory: dict[str, Any], bundle: dict[str, Any] | None = None
) -> list[dict[str, str]]:
    signals: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()

    def add(source: str, level: str, reason: str) -> None:
        key = (source, level, reason)
        if key in seen:
            return
        seen.add(key)
        signals.append({"source": source, "level": level, "reason": reason})

    for merge_request in cast("list[dict[str, Any]]", inventory.get("merge_requests") or []):
        iid = merge_request.get("iid")
        if not isinstance(iid, int) or isinstance(iid, bool):
            continue
        title = str(merge_request.get("title") or "")
        text = title + "\n" + str(merge_request.get("description") or "")
        if breaking_marker(text):
            add(f"!{iid}", "major", "breaking_mr")
        for label in cast("list[object]", merge_request.get("labels") or []):
            if not isinstance(label, str):
                continue
            semantics = resolved_label_semantics(label, bundle)
            if semantics is None:
                continue
            role, value = semantics
            if role == "change_type" and value == "feature":
                add(f"!{iid}", "minor", "feature_type")
            elif role == "compatibility" and value == "major":
                add(f"!{iid}", "major", "semver_major")
            elif role == "compatibility" and value == "minor":
                add(f"!{iid}", "minor", "semver_minor")

    for commit in cast("list[dict[str, Any]]", inventory.get("commits") or []):
        sha = str(commit.get("short_sha") or commit.get("sha") or "")
        if not sha:
            continue
        text = str(commit.get("subject") or "") + "\n" + str(commit.get("body") or "")
        impact = conventional_commit_impact(text)
        if re.search(r"BREAKING[ -]CHANGE:", text) is not None:
            add(sha, "major", "breaking_change")
        elif impact == "major":
            add(sha, "major", "breaking_commit")
        elif impact == "minor":
            add(sha, "minor", "feature_commit")

    for path, reason in diff_breaking_signals(inventory):
        add(path, "info" if reason == "breaking_plan_doc" else "major", reason)

    return signals


def required_semver(signals: list[dict[str, str]]) -> str:
    required = "patch"
    for entry in signals:
        level = entry.get("level")
        if isinstance(level, str) and SEMVER_RANK.get(level, -1) > SEMVER_RANK[required]:
            required = level
    return required


def release_semver_error(
    content: dict[str, Any], inventory: dict[str, Any], bundle: dict[str, Any] | None = None
) -> str | None:
    declared = cast("dict[str, Any]", content.get("label_intent") or {}).get("compatibility")
    if declared not in SEMVER_RANK:
        return None
    signals = semver_signals(inventory, bundle)
    required = required_semver(signals)
    if SEMVER_RANK[cast("str", declared)] >= SEMVER_RANK[required]:
        return None
    evidence = ", ".join(
        f"{entry['source']} ({entry['reason']})"
        for entry in signals
        if SEMVER_RANK.get(entry["level"], -1) == SEMVER_RANK[required]
    )
    return (
        f"semver: {declared} is declared, but the release contains {required} evidence: "
        f"{evidence}. Set compatibility and the release version to {required}."
    )


def release_content_shape_is_valid(value: object) -> bool:
    required = {
        "title",
        "description",
        "version",
        "announcement",
        "illustration_prompt",
        "label_intent",
        "milestone_title",
        "contributors",
        "reviewers",
        "illustration_style",
        "semver_rationale",
    }
    if not isinstance(value, dict) or set(value) != required:
        return False
    style = value.get("illustration_style")
    contributors = value.get("contributors")
    reviewers = value.get("reviewers")
    declined = illustration_is_declined(cast("dict[str, Any]", value))
    preset = style.get("preset") if isinstance(style, dict) else None
    if not isinstance(style, dict) or set(style) != {"preset", "reference", "custom"}:
        return False
    if preset == "":
        if not declined or style.get("reference") is not None or style.get("custom") is not None:
            return False
    elif preset not in {"pixel_art", "literary", "neutral_abstract", "custom"}:
        return False
    return not (
        not all(
            nonempty_string(value.get(key))
            for key in (
                "title",
                "description",
                "announcement",
                "illustration_prompt",
                "milestone_title",
                "semver_rationale",
            )
        )
        or parse_semver(value.get("version")) is None
        or not label_intent_is_valid(value.get("label_intent"))
        or not isinstance(contributors, list)
        or not all(nonempty_string(item) for item in contributors)
        or len(contributors) != len(set(contributors))
        or not isinstance(reviewers, list)
        or not all(
            isinstance(item, str) and re.fullmatch(r"@[A-Za-z0-9_.-]+", item) is not None
            for item in reviewers
        )
        or len(reviewers) != len(set(reviewers))
        or (style.get("reference") is not None and not nonempty_string(style["reference"]))
        or (style.get("custom") is not None and not nonempty_string(style["custom"]))
        or (preset == "literary") != nonempty_string(style.get("reference"))
        or (preset == "custom") != nonempty_string(style.get("custom"))
    )


def release_content_is_valid(value: object, inventory: dict[str, Any]) -> bool:
    if not release_content_shape_is_valid(value):
        return False
    content = cast("dict[str, Any]", value)
    contributors = cast("list[str]", content["contributors"])
    reviewers = cast("list[str]", content["reviewers"])
    version = parse_semver(content["version"])
    previous_ref = inventory.get("previous_ref")
    compatibility = cast("dict[str, object]", content["label_intent"]).get("compatibility")
    if version is None or version[3] or version[4]:
        return False
    if previous_ref is None:
        if version[:3] != (1, 0, 0) or compatibility != "major":
            return False
    elif isinstance(previous_ref, str) and re.fullmatch(r"[0-9a-fA-F]{40}", previous_ref):
        if compatibility not in {"major", "minor", "patch"}:
            return False
    else:
        previous = (
            parse_semver(previous_ref[1:])
            if isinstance(previous_ref, str) and previous_ref.startswith("v")
            else None
        )
        if previous is None or previous[3] or previous[4]:
            return False
        expected_versions = {
            "major": (previous[0] + 1, 0, 0),
            "minor": (previous[0], previous[1] + 1, 0),
            "patch": (previous[0], previous[1], previous[2] + 1),
        }
        if (
            not isinstance(compatibility, str)
            or expected_versions.get(compatibility) != version[:3]
        ):
            return False
    contributor_values = {
        item.get("display") for item in inventory.get("contributors", []) if isinstance(item, dict)
    }
    reviewer_values = {
        f"@{item['username']}"
        for item in inventory.get("reviewers", [])
        if isinstance(item, dict) and nonempty_string(item.get("username"))
    }
    return set(contributors).issubset(contributor_values) and set(reviewers).issubset(
        reviewer_values
    )


def release_requests_are_valid(value: object) -> bool:
    if not isinstance(value, list):
        return False
    request_ids: set[str] = set()
    for item in value:
        if (
            not isinstance(item, dict)
            or set(item) != {"id", "operation", "command", "assets"}
            or not nonempty_string(item.get("id"))
            or item["id"] in request_ids
            or not nonempty_string(item.get("operation"))
            or (item.get("command") is not None and not nonempty_string(item["command"]))
            or not isinstance(item.get("assets"), list)
        ):
            return False
        request_ids.add(item["id"])
        for asset in item["assets"]:
            if (
                not isinstance(asset, dict)
                or set(asset) != {"role", "name", "path", "sha256", "content"}
                or not nonempty_string(asset.get("role"))
                or not nonempty_string(asset.get("name"))
                or not nonempty_string(asset.get("path"))
                or not is_digest(asset.get("sha256"))
                or not isinstance(asset.get("content"), str)
                or not cast("str", asset["name"]).startswith(cast("str", asset["sha256"]))
                or hashlib.sha256(cast("str", asset["content"]).encode()).hexdigest()
                != asset["sha256"]
            ):
                return False
    return True


def artifact_schema() -> dict[str, Any]:
    """Load the only canonical schema from source or its materialized skill copy."""
    candidates = (
        Path(__file__).with_name(ARTIFACT_SCHEMA_NAME),
        Path(__file__).parents[2] / "references" / "portable-gitlab-contracts-v2.schema.json",
    )
    for path in candidates:
        if path.is_file() and not path.is_symlink():
            schema = read_json(path, "artifact schema")
            if schema.get("$id") == "https://kisev.dev/schemas/portable-gitlab-artifacts/v2":
                return schema
    raise WorkflowError("canonical artifact schema is unavailable")


def schema_valid(schema: dict[str, Any], value: object, root: dict[str, Any]) -> bool:
    """Validate the JSON Schema features used by the canonical artifact contract."""
    reference = schema.get("$ref")
    if isinstance(reference, str):
        prefix = "#/$defs/"
        if not reference.startswith(prefix):
            return False
        definition = root.get("$defs", {}).get(reference.removeprefix(prefix))
        return isinstance(definition, dict) and schema_valid(definition, value, root)
    negated = schema.get("not")
    if isinstance(negated, dict) and schema_valid(negated, value, root):
        return False
    condition = schema.get("if")
    if isinstance(condition, dict):
        branch = schema.get("then") if schema_valid(condition, value, root) else schema.get("else")
        if isinstance(branch, dict) and not schema_valid(branch, value, root):
            return False
    if "allOf" in schema and not all(
        isinstance(item, dict) and schema_valid(item, value, root) for item in schema["allOf"]
    ):
        return False
    if (
        "oneOf" in schema
        and sum(
            isinstance(item, dict) and schema_valid(item, value, root) for item in schema["oneOf"]
        )
        != 1
    ):
        return False
    if "anyOf" in schema and not any(
        isinstance(item, dict) and schema_valid(item, value, root) for item in schema["anyOf"]
    ):
        return False
    if "const" in schema and value != schema["const"]:
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    expected_type = schema.get("type")
    if expected_type == "null" and value is not None:
        return False
    if expected_type == "object" and not isinstance(value, dict):
        return False
    if expected_type == "array" and not isinstance(value, list):
        return False
    if expected_type == "string" and not isinstance(value, str):
        return False
    if expected_type == "boolean" and not isinstance(value, bool):
        return False
    if expected_type == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        return False
    if isinstance(value, str):
        pattern = schema.get("pattern")
        if isinstance(pattern, str) and re.fullmatch(pattern, value) is None:
            return False
        if isinstance(schema.get("minLength"), int) and len(value) < schema["minLength"]:
            return False
        if schema.get("format") == "date-time" and not _iso_format_is_valid(value):
            return False
    if (
        isinstance(value, int)
        and not isinstance(value, bool)
        and isinstance(schema.get("minimum"), int)
        and value < schema["minimum"]
    ):
        return False
    if isinstance(value, list):
        if isinstance(schema.get("minItems"), int) and len(value) < schema["minItems"]:
            return False
        if isinstance(schema.get("maxItems"), int) and len(value) > schema["maxItems"]:
            return False
        item_schema = schema.get("items")
        if isinstance(item_schema, dict) and not all(
            schema_valid(item_schema, item, root) for item in value
        ):
            return False
    if isinstance(value, dict):
        required = schema.get("required", [])
        if not isinstance(required, list) or not all(
            isinstance(key, str) and key in value for key in required
        ):
            return False
        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            return False
        if schema.get("additionalProperties") is False and not set(value).issubset(properties):
            return False
        if not all(
            not isinstance(properties.get(key), dict)
            or schema_valid(cast("dict[str, Any]", properties[key]), item, root)
            for key, item in value.items()
            if key in properties
        ):
            return False
    return True


def _iso_format_is_valid(value: str) -> bool:
    """Strict ISO-8601 calendar date-time check; the canonical timestamp contract."""
    match = re.fullmatch(
        r"^(\d{4})-(\d{2})-(\d{2})"
        r"(?:([^0-9])(\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?"
        r"(Z|[+-]\d{2}(?::?\d{2})?(?::\d{2}(?:\.\d+)?)?)?)?$",
        value,
    )
    if match is None:
        return False
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
    days_in_month = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if month < 1 or month > 12 or day < 1 or day > days_in_month[month - 1]:
        return False
    hour = int(match.group(5)) if match.group(5) is not None else 0
    minute = int(match.group(6)) if match.group(6) is not None else 0
    second = int(match.group(7)) if match.group(7) is not None else 0
    if hour > 23 or minute > 59 or second > 59:
        return False
    zone = match.group(9)
    if zone is not None and zone != "Z":
        offset_hours = int(zone[1:3])
        offset_minutes = int(zone[-2:]) if len(zone) >= 5 else 0
        if offset_minutes > 59 or offset_hours >= 24:
            return False
        if offset_hours == 23 and offset_minutes > 0:
            return False
    return True


_SCHEMA_ISSUE_LOCATORS: list[Callable[[dict[str, Any], Any], list[dict[str, str]]]] = []


def register_schema_issue_locator(
    locator: Callable[[dict[str, Any], Any], list[dict[str, str]]],
) -> None:
    """Let a host explain schema failures; the validator alone decides validity."""
    _SCHEMA_ISSUE_LOCATORS[:] = [locator]


def validate_v2_artifact(value: dict[str, Any], kind: str) -> None:
    """Enforce the canonical v2 schema without a runtime-only dependency."""
    schema = artifact_schema()
    if not schema_valid(schema, value, schema):
        located = (
            "\n".join(
                f" - {issue['path']}: {issue['message']}"
                for issue in _SCHEMA_ISSUE_LOCATORS[0](schema, value)[:8]
            )
            if _SCHEMA_ISSUE_LOCATORS
            else ""
        )
        raise WorkflowError(
            f"artifact does not satisfy the canonical schema:\n{located}"
            if located
            else "artifact does not satisfy the canonical schema"
        )
    envelope = exact_keys(
        value, {"schema", "schema_version", "kind", "created_at", "payload"}, "artifact"
    )
    if (
        envelope["schema"] != f"portable-gitlab/{kind}/v2"
        or envelope["schema_version"] != ARTIFACT_VERSION
        or envelope["kind"] != kind
        or not nonempty_string(envelope["created_at"])
        or not isinstance(envelope["payload"], dict)
    ):
        raise WorkflowError("artifact schema is invalid")
    if not _iso_format_is_valid(cast("str", envelope["created_at"])):
        raise WorkflowError("artifact timestamp is schema-invalid")
    payload = cast("dict[str, Any]", envelope["payload"])
    if kind in {"evidence_snapshot", "release_inventory", "publication_plan"}:
        profile = payload.get("profile")
        if not isinstance(profile, str) or profile not in PROFILES:
            raise WorkflowError("unknown workflow profile")
    if kind == "evidence_snapshot":
        exact_keys(
            payload,
            {
                "schema_version",
                "profile",
                "external_mutations",
                "target",
                "project",
                "object",
                "labels",
                "label_catalog",
                "changed_files",
                "commits",
                "pipelines",
                "discussions",
                "merge_policy",
                "gaps",
                "head_sha",
                "base_sha",
                "start_sha",
                "artifact_root",
                "prepared_at",
                "components_complete",
                "retrieval_complete",
            },
            "evidence payload",
        )
        required_components = {
            "project",
            "labels",
            "object",
            "changed_files",
            "commits",
            "pipelines",
            "discussions",
        }
        if (
            payload["schema_version"] != ARTIFACT_VERSION
            or payload["external_mutations"] is not False
            or not all(isinstance(payload[key], dict) for key in ("target", "project", "object"))
            or not all(
                component_is_valid(payload[key])
                for key in ("labels", "changed_files", "commits", "pipelines", "discussions")
            )
            or not label_catalog_is_valid(payload["label_catalog"])
            or not merge_policy_is_valid(payload["merge_policy"])
            or not gaps_are_valid(payload["gaps"])
            or not all(
                is_sha(payload[key], nullable=True) for key in ("head_sha", "base_sha", "start_sha")
            )
            or not nonempty_string(payload["profile"])
            or not nonempty_string(payload["artifact_root"])
            or not nonempty_string(payload["prepared_at"])
            or not isinstance(payload["components_complete"], dict)
            or set(payload["components_complete"]) != required_components
            or not all(isinstance(item, bool) for item in payload["components_complete"].values())
            or not isinstance(payload["retrieval_complete"], bool)
        ):
            raise WorkflowError("evidence payload is schema-invalid")
    elif kind == "release_inventory":
        required = {
            "schema_version",
            "profile",
            "external_mutations",
            "evidence_digest",
            "target",
            "repo_root",
            "project_id",
            "hostname",
            "head_sha",
            "component_target_branch",
            "previous_ref",
            "previous_ref_explicit",
            "previous_sha",
            "previous_tag",
            "revision_range",
            "commits",
            "merge_requests",
            "direct_commits",
            "contributors",
            "reviewers",
            "milestone_candidates",
            "work_item_candidates",
            "collection_completeness",
            "gaps",
            "errors",
            "warnings",
            "complete",
            "artifact_root",
            "prepared_at",
            "counts",
        }
        exact_keys(payload, required, "release inventory payload")
        counts = payload["counts"]
        if (
            payload["schema_version"] != ARTIFACT_VERSION
            or payload["profile"] != "release-prepare"
            or payload["external_mutations"] is not False
            or not is_digest(payload["evidence_digest"])
            or not isinstance(payload["target"], dict)
            or not nonempty_string(payload["repo_root"])
            or not isinstance(payload["project_id"], int)
            or isinstance(payload["project_id"], bool)
            or payload["project_id"] < 1
            or not all(
                nonempty_string(payload[key])
                for key in ("hostname", "component_target_branch", "revision_range")
            )
            or not is_sha(payload["head_sha"])
            or (
                payload["previous_ref"] is not None and not nonempty_string(payload["previous_ref"])
            )
            or not isinstance(payload["previous_ref_explicit"], bool)
            or not is_sha(payload["previous_sha"], nullable=True)
            or (
                payload["previous_tag"] is not None
                and not isinstance(payload["previous_tag"], dict)
            )
            or not all(
                isinstance(payload[key], list)
                for key in (
                    "commits",
                    "merge_requests",
                    "direct_commits",
                    "contributors",
                    "reviewers",
                    "milestone_candidates",
                    "work_item_candidates",
                    "errors",
                    "warnings",
                )
            )
            or not gaps_are_valid(payload["gaps"])
            or not isinstance(payload["collection_completeness"], dict)
            or set(payload["collection_completeness"])
            != {"component_merge_requests", "project_milestones", "work_items"}
            or not all(
                isinstance(item, bool) for item in payload["collection_completeness"].values()
            )
            or not isinstance(payload["complete"], bool)
            or not nonempty_string(payload["artifact_root"])
            or not nonempty_string(payload["prepared_at"])
            or not isinstance(counts, dict)
            or set(counts)
            != {
                "commits",
                "merge_requests",
                "direct_commits",
                "contributors",
                "reviewers",
                "milestone_candidates",
                "work_item_candidates",
                "gaps",
                "errors",
                "warnings",
            }
            or not all(
                isinstance(item, int) and not isinstance(item, bool) and item >= 0
                for item in counts.values()
            )
        ):
            raise WorkflowError("release inventory payload is schema-invalid")
    elif kind == "publication_plan":
        required = {
            "profile",
            "target",
            "evidence_digest",
            "complete",
            "markdown",
            "plan_name",
            "external_mutations",
        }
        release_fields = {
            "inventory_digest",
            "release_version",
            "companions",
            "release_content",
            "requests",
        }
        label_fields = {"label_review"}
        profile = payload.get("profile")
        actual_keys = set(payload)
        if profile == "release-prepare":
            expected_keys = required | release_fields
            keys_valid = actual_keys == expected_keys or actual_keys == (
                expected_keys | label_fields
            )
        elif profile == "mr-prepare":
            expected_keys = required
            keys_valid = (
                actual_keys == expected_keys
                or actual_keys == (expected_keys | label_fields)
                or actual_keys == (expected_keys | label_fields | {"mr_content", "requests"})
            )
        else:
            expected_keys = required
            keys_valid = actual_keys == expected_keys
        if (
            not keys_valid
            or not nonempty_string(payload.get("profile"))
            or not isinstance(payload.get("target"), dict)
            or not is_digest(payload.get("evidence_digest"))
            or not isinstance(payload.get("markdown"), str)
            or not nonempty_string(payload.get("plan_name"))
            or not isinstance(payload["complete"], bool)
            or payload["external_mutations"] is not False
            or (
                payload.get("profile") == "release-prepare"
                and (
                    not is_digest(payload.get("inventory_digest"))
                    or parse_semver(payload.get("release_version")) is None
                    or not companions_are_valid(payload.get("companions"))
                    or not release_content_shape_is_valid(payload.get("release_content"))
                    or payload.get("release_version")
                    != cast("dict[str, object]", payload.get("release_content"))["version"]
                    or not release_requests_are_valid(payload.get("requests"))
                )
            )
            or (
                "label_review" in payload
                and not (
                    code_review_label_review_is_valid(payload["label_review"])
                    if "mr_content" in payload
                    else label_review_is_valid(payload["label_review"])
                )
            )
            or (
                "mr_content" in payload
                and (
                    not isinstance(payload["mr_content"], dict)
                    or not isinstance(payload.get("requests"), list)
                    or not all(
                        isinstance(item, dict)
                        and set(item) == {"name", "content", "sha256", "field", "command"}
                        and all(isinstance(value, str) for value in item.values())
                        and item["field"] in {"title", "description", "labels"}
                        and is_digest(item["sha256"])
                        and item["name"] == f"{item['sha256']}-{item['field']}.json"
                        for item in payload["requests"]
                    )
                )
            )
        ):
            raise WorkflowError("publication plan payload is schema-invalid")
    elif kind == "analysis_report":
        required_report = {
            "schema",
            "evidence_digest",
            "run_id",
            "session_id",
            "findings",
            "external_mutations",
        }
        if set(payload) not in (
            required_report,
            required_report | {"scope_digest"},
            required_report | {"target_finding_ids"},
            required_report | {"scope_digest", "target_finding_ids"},
        ):
            raise WorkflowError("analysis_report payload has unknown or missing fields")
        if (
            payload["schema"] != "portable-gitlab/analysis-report/v2"
            or not is_digest(payload["evidence_digest"])
            or not all(nonempty_string(payload[key]) for key in ("run_id", "session_id"))
            or not findings_are_valid(payload["findings"])
            or payload["external_mutations"] is not False
            or ("scope_digest" in payload and not is_digest(payload["scope_digest"]))
            or (
                "target_finding_ids" in payload
                and (
                    not isinstance(payload["target_finding_ids"], list)
                    or not all(nonempty_string(item) for item in payload["target_finding_ids"])
                )
            )
        ):
            raise WorkflowError("analysis_report payload is schema-invalid")
    elif kind == "finalize_report":
        allowed = {
            "status",
            "changed",
            "head_sha",
            "complete",
            "evidence_digest",
            "evidence_kind",
            "evidence_fingerprint_digest",
            "publication_plan_digest",
            "external_mutations",
        }
        if (
            not isinstance(payload, dict)
            or not set(payload).issubset(allowed)
            or not {
                "status",
                "changed",
                "complete",
                "evidence_digest",
                "evidence_kind",
                "evidence_fingerprint_digest",
                "external_mutations",
            }.issubset(payload)
        ):
            raise WorkflowError("finalize report payload has unknown or missing fields")
        if (
            payload["status"] not in {"ok", "stale", "not_applicable"}
            or not isinstance(payload["changed"], list)
            or not all(isinstance(item, str) for item in payload["changed"])
            or ("head_sha" in payload and not is_sha(payload["head_sha"], nullable=True))
            or not isinstance(payload["complete"], bool)
            or not is_digest(payload["evidence_digest"])
            or payload["evidence_kind"] != "evidence_snapshot"
            or not is_digest(payload["evidence_fingerprint_digest"])
            or (
                "publication_plan_digest" in payload
                and not is_digest(payload["publication_plan_digest"])
            )
            or payload["external_mutations"] is not False
        ):
            raise WorkflowError("finalize report payload is schema-invalid")
    elif kind == "context_package":
        if (
            not isinstance(payload, dict)
            or payload.get("schema") != "portable-gitlab/context-package/v2"
            or payload.get("mode") not in {"mr", "local"}
            or payload.get("external_mutations") is not False
            or not isinstance(payload.get("binding"), dict)
            or not is_digest(payload["binding"].get("evidence_digest"))
        ):
            raise WorkflowError("context package payload is schema-invalid")
        goal = payload.get("goal")
        acceptance = payload.get("acceptance_criteria")
        if (
            not isinstance(goal, dict)
            or not isinstance(acceptance, dict)
            or (goal.get("status") == "known" and not goal.get("text"))
            or (
                acceptance.get("status") == "known"
                and (not isinstance(acceptance.get("items"), list) or not acceptance["items"])
            )
        ):
            raise WorkflowError("context package goal or acceptance is schema-invalid")
    else:
        raise WorkflowError("unknown artifact kind")


def allowed_endpoint(endpoint: str) -> bool:
    # These are the complete collection endpoints. Query values are generated, never caller input.
    if re.fullmatch(
        r"projects/[0-9]+/(?:releases|repository/tags)(?:\?[^#]+)?|projects/[0-9]+/repository/branches/[^/?#]+",
        endpoint,
    ):
        return True
    if re.fullmatch(r"search\?scope=issues&search=[^&#]+(?:&[^#]+)?", endpoint):
        return True
    return bool(
        re.fullmatch(
            r"(?:user|projects/(?:[^/?]+|[0-9]+/(?:labels|milestones|pipelines|issues)(?:\?[^#]+)?|[0-9]+/pipelines/[1-9][0-9]*/(?:jobs|bridges)(?:\?[^#]+)?|[0-9]+/jobs/[1-9][0-9]*/trace|[0-9]+/(?:issues|merge_requests)/[1-9][0-9]*(?:/(?:approvals|closes_issues|discussions|changes|commits|links|notes|pipelines))?(?:\?[^#]+)?|[0-9]+/repository/tags/[^/?#]+|[0-9]+/repository/commits/[0-9a-fA-F]{1,128}/merge_requests(?:\?[^#]+)?|[0-9]+/repository/commits/[^/?#]+|[0-9]+/repository/(?:tree|files/[^/?#]+)\?[^#]+))",
            endpoint,
        )
    )


GLAB_RETRY_ATTEMPTS = 3
GLAB_RETRY_DELAYS = (0.6, 1.2)
GLAB_RETRYABLE_RE = re.compile(
    r"(?i)(?:timed?\s*out|timeout|deadline|connection\s+(?:reset|refused|closed|aborted)|"
    r"eof|tls|ssl|certificate|temporarily\s+unavailable|try\s+again|too\s+many\s+requests|"
    r"\b429\b|\b5[0-9]{2}\b|bad\s+gateway|service\s+unavailable|gateway\s+timeout)"
)
GLAB_DEFINITIVE_RE = re.compile(r"(?i)(?:\b(?:401|403|404)\b|unauthorized|forbidden|not\s+found)")


def _glab_retryable(message: str) -> bool:
    if GLAB_DEFINITIVE_RE.search(message):
        return False
    return GLAB_RETRYABLE_RE.search(message) is not None


def glab_json(hostname: str, endpoint: str) -> object:
    if not re.fullmatch(r"[a-z0-9.-]+", hostname) or not allowed_endpoint(endpoint):
        raise WorkflowError("GitLab endpoint is outside the collection allowlist")
    glab = shutil.which("glab")
    if glab is None:
        raise WorkflowError("glab is unavailable; install and authenticate it outside this skill")
    completed: subprocess.CompletedProcess[str] | None = None
    for attempt in range(GLAB_RETRY_ATTEMPTS):
        try:
            completed = subprocess.run(
                [glab, "api", "--hostname", hostname, "--method", "GET", endpoint],
                check=False,
                capture_output=True,
                text=True,
                timeout=45,
            )
        except subprocess.TimeoutExpired as exc:
            if attempt + 1 < GLAB_RETRY_ATTEMPTS:
                time.sleep(GLAB_RETRY_DELAYS[attempt])
                continue
            raise WorkflowError("GitLab GET could not be completed") from exc
        except OSError as exc:
            if attempt + 1 < GLAB_RETRY_ATTEMPTS:
                time.sleep(GLAB_RETRY_DELAYS[attempt])
                continue
            raise WorkflowError("GitLab GET could not be completed") from exc
        if not completed.returncode:
            break
        message = completed.stderr.strip() or str(completed.returncode)
        if attempt + 1 < GLAB_RETRY_ATTEMPTS and _glab_retryable(message):
            time.sleep(GLAB_RETRY_DELAYS[attempt])
            continue
        raise WorkflowError(f"GitLab GET failed: {message}")
    if completed is None or completed.returncode:
        raise WorkflowError("GitLab GET could not be completed")
    if len(completed.stdout.encode()) > MAX_BYTES:
        raise WorkflowError("GitLab response exceeds the size limit")
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise WorkflowError("GitLab returned invalid JSON") from exc


def stop_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        with suppress(ProcessLookupError):
            process.kill()
    try:
        process.wait(timeout=PROCESS_CLEANUP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            process.kill()
        try:
            process.wait(timeout=PROCESS_CLEANUP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as exc:
            raise WorkflowError("GitLab job trace process could not be reaped") from exc


def trace_boundary(response: bytes | bytearray) -> tuple[int, int] | None:
    boundaries = [
        (position, len(separator))
        for separator in (b"\r\n\r\n", b"\n\n")
        if (position := response.find(separator)) >= 0
    ]
    if not boundaries:
        return None
    return min(boundaries, key=lambda boundary: boundary[0])


def split_glab_trace_response(response: bytes | bytearray) -> tuple[bytes, bytes] | None:
    boundary = trace_boundary(response)
    if boundary is None:
        return None
    position, length = boundary
    return bytes(response[:position]), bytes(response[position + length :])


def streamed_glab_trace(arguments: list[str]) -> tuple[bytes, bytes, bool]:
    if os.name != "posix" or not hasattr(os, "killpg"):
        raise WorkflowError("GitLab job trace streaming requires POSIX process capabilities")
    process: subprocess.Popen[bytes] | None = None
    selector: selectors.BaseSelector | None = None
    primary_error: BaseException | None = None
    stdout = bytearray()
    stderr = bytearray()
    tail_dropped = False
    deadline = time.monotonic() + TRACE_TIMEOUT_SECONDS
    try:
        process = subprocess.Popen(
            arguments,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        if process.stdout is None or process.stderr is None:
            raise WorkflowError("GitLab job trace streaming pipes are unavailable")
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ, stdout)
        selector.register(process.stderr, selectors.EVENT_READ, stderr)
        stdout_limit = MAX_TRACE_HEADER_BYTES + MAX_HTTP_SEPARATOR_BYTES + MAX_TRACE_BYTES
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise WorkflowError("GitLab job trace request timed out")
            events = selector.select(remaining)
            if not events:
                raise WorkflowError("GitLab job trace request timed out")
            for key, _ in events:
                target = cast("bytearray", key.data)
                target_limit = stdout_limit if target is stdout else MAX_TRACE_HEADER_BYTES
                available = target_limit - len(target)
                chunk = os.read(key.fd, min(64 * 1024, available + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                target.extend(chunk)
                if len(stderr) > MAX_TRACE_HEADER_BYTES:
                    raise WorkflowError("GitLab job trace response exceeds the size limit")
                boundary = trace_boundary(stdout)
                if boundary is None:
                    if len(stdout) > MAX_TRACE_HEADER_BYTES:
                        raise WorkflowError(
                            "GitLab job trace response headers exceed the size limit"
                        )
                    continue
                position, length = boundary
                if position > MAX_TRACE_HEADER_BYTES:
                    raise WorkflowError("GitLab job trace response headers exceed the size limit")
                excess = len(stdout) - position - length - MAX_TRACE_BYTES
                if excess > 0:
                    del stdout[position + length : position + length + excess]
                    tail_dropped = True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise WorkflowError("GitLab job trace request timed out")
        try:
            returncode = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired as exc:
            raise WorkflowError("GitLab job trace request timed out") from exc
        if returncode:
            raise WorkflowError(f"GitLab job trace request failed with status {returncode}")
        return bytes(stdout), bytes(stderr), tail_dropped
    except WorkflowError as exc:
        primary_error = exc
        raise
    except (OSError, ValueError, NotImplementedError) as exc:
        error = WorkflowError("GitLab job trace POSIX streaming is unavailable")
        primary_error = error
        raise error from exc
    except BaseException as exc:
        primary_error = exc
        raise
    finally:
        if selector is not None:
            with suppress(OSError, ValueError, NotImplementedError):
                selector.close()
        if process is not None:
            try:
                stop_process_group(process)
            except WorkflowError as cleanup_error:
                if primary_error is not None:
                    raise cleanup_error from primary_error
                raise


def parse_glab_trace(response: bytes, *, tail_dropped: bool = False) -> tuple[str, bool]:
    response_parts = split_glab_trace_response(response)
    if response_parts is None:
        raise WorkflowError("GitLab job trace response headers are unavailable")
    header_bytes, body = response_parts
    if len(header_bytes) > MAX_TRACE_HEADER_BYTES or len(body) > MAX_TRACE_BYTES:
        raise WorkflowError("GitLab job trace exceeds the response size limit")
    headers = header_bytes.decode("latin-1").splitlines()
    status_match = re.fullmatch(r"HTTP/\S+ ([0-9]{3})(?: .*)?", headers[0]) if headers else None
    if status_match is None:
        raise WorkflowError("GitLab job trace response status is unavailable")
    status = int(status_match.group(1))
    content_range = next(
        (
            line.split(":", 1)[1].strip()
            for line in headers[1:]
            if line.lower().startswith("content-range:")
        ),
        None,
    )
    complete = status == 200 and content_range is None and not tail_dropped
    if status in {200, 206} and content_range is not None:
        range_match = re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", content_range)
        if range_match is not None:
            start, end, total = (int(item) for item in range_match.groups())
            complete = start == 0 and end + 1 == total and len(body) == total
    elif status not in {200, 206}:
        raise WorkflowError(f"GitLab job trace request returned HTTP {status}")
    return body.decode(errors="replace"), complete


def glab_text(hostname: str, endpoint: str) -> tuple[str, bool]:
    if not re.fullmatch(r"[a-z0-9.-]+", hostname) or not allowed_endpoint(endpoint):
        raise WorkflowError("GitLab endpoint is outside the collection allowlist")
    glab = shutil.which("glab")
    if glab is None:
        raise WorkflowError("glab is unavailable; install and authenticate it outside this skill")
    stdout, _stderr, tail_dropped = streamed_glab_trace(
        [
            glab,
            "api",
            "--hostname",
            hostname,
            "--method",
            "GET",
            "--include",
            "--header",
            f"Range: bytes=-{MAX_TRACE_BYTES}",
            endpoint,
        ]
    )
    return parse_glab_trace(stdout, tail_dropped=tail_dropped)


def paginated(hostname: str, endpoint: str, *, max_pages: int = MAX_PAGES) -> dict[str, object]:
    items: list[object] = []
    seen: set[str] = set()
    page_digests: set[str] = set()
    errors: list[str] = []
    for page in range(1, max_pages + 1):
        separator = "&" if "?" in endpoint else "?"
        try:
            value = glab_json(hostname, f"{endpoint}{separator}per_page=100&page={page}")
        except WorkflowError as exc:
            errors.append(str(exc))
            break
        if not isinstance(value, list):
            errors.append("GitLab pagination response is not an array")
            break
        page_digest = digest(value)
        if page_digest in page_digests:
            errors.append("GitLab pagination repeated a page")
            break
        page_digests.add(page_digest)
        for item in value:
            key = json.dumps(item, ensure_ascii=False, sort_keys=True)
            if key not in seen:
                seen.add(key)
                items.append(item)
        # Issue-link listing is a whole-collection API, not a paged endpoint.
        # CE can return exactly 100 links while ignoring page/per_page entirely.
        if len(value) < 100 or re.fullmatch(
            r"projects/[^/]+/issues/[0-9]+/links", endpoint.split("?", maxsplit=1)[0]
        ):
            return {
                "items": items,
                "complete": True,
                "errors": [],
                "pages": page,
                "truncated": False,
            }
    if not errors:
        errors.append("pagination protective limit reached")
    return {
        "items": items,
        "complete": False,
        "errors": errors,
        "pages": max_pages if not errors else page,
        "truncated": True,
    }


def component(
    items: list[object] | None = None,
    *,
    complete: bool = True,
    errors: list[str] | None = None,
    pages: int = 0,
    truncated: bool = False,
    applicable: bool | None = None,
) -> dict[str, object]:
    value: dict[str, object] = {
        "items": items or [],
        "complete": complete,
        "errors": errors or [],
        "pages": pages,
        "truncated": truncated,
    }
    if applicable is not None:
        value["applicable"] = applicable
    return value


def select_exact_pipeline(pipelines: dict[str, object], head_sha: str) -> dict[str, Any] | None:
    items = pipelines.get("items")
    if not isinstance(items, list):
        return None
    exact = [item for item in items if isinstance(item, dict) and item.get("sha") == head_sha]
    if not exact:
        return None

    def pipeline_id(item: dict[str, Any]) -> int:
        value = item.get("id")
        return value if isinstance(value, int) else -1

    return max(cast("list[dict[str, Any]]", exact), key=pipeline_id)


def trace_excerpt(value: str, source_complete: bool = True) -> dict[str, object]:
    sanitized = redact(re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)).replace("\r", "")
    encoded = sanitized.encode()
    truncated = not source_complete or len(encoded) > MAX_TRACE_BYTES
    if truncated:
        encoded = encoded[-MAX_TRACE_BYTES:]
        sanitized = encoded.decode(errors="replace")
    return {
        "complete": not truncated,
        "truncated": truncated,
        "excerpt": sanitized,
        "sha256": hashlib.sha256(value.encode()).hexdigest(),
    }


def pipeline_job(item: dict[str, Any], project_id: int, pipeline_id: int) -> dict[str, object]:
    fields = (
        "id",
        "name",
        "stage",
        "status",
        "allow_failure",
        "web_url",
        "created_at",
        "started_at",
        "finished_at",
        "duration",
        "queued_duration",
        "failure_reason",
    )
    return {
        "project_id": project_id,
        "pipeline_id": pipeline_id,
        **{key: item.get(key) for key in fields},
    }


def collect_pipeline_jobs(
    hostname: str, project_id: int, pipeline: dict[str, Any]
) -> dict[str, object]:
    pipeline_id = pipeline.get("id")
    if not isinstance(pipeline_id, int):
        return {
            "complete": False,
            "errors": ["selected pipeline has no numeric ID"],
            "pipelines": [],
            "truncated": True,
        }
    queue: list[tuple[int, int, int, int | None]] = [(project_id, pipeline_id, 0, None)]
    seen: set[tuple[int, int]] = set()
    collected: list[dict[str, object]] = []
    errors: list[str] = []
    traces = 0
    truncated = False
    while queue:
        current_project, current_pipeline, depth, parent_pipeline = queue.pop(0)
        identity = (current_project, current_pipeline)
        if identity in seen:
            continue
        if len(seen) >= MAX_CI_PIPELINES:
            errors.append("CI pipeline traversal limit reached")
            truncated = True
            break
        seen.add(identity)
        jobs = paginated(
            hostname,
            f"projects/{current_project}/pipelines/{current_pipeline}/jobs",
            max_pages=MAX_CI_JOB_PAGES,
        )
        bridges = paginated(
            hostname,
            f"projects/{current_project}/pipelines/{current_pipeline}/bridges",
            max_pages=MAX_CI_JOB_PAGES,
        )
        pipeline_errors = [
            *cast("list[str]", jobs["errors"]),
            *cast("list[str]", bridges["errors"]),
        ]
        normalized_jobs: list[dict[str, object]] = []
        for source, is_bridge in ((jobs, False), (bridges, True)):
            for raw in cast("list[object]", source["items"]):
                if not isinstance(raw, dict) or not isinstance(raw.get("id"), int):
                    pipeline_errors.append("GitLab returned invalid CI job metadata")
                    continue
                normalized = pipeline_job(
                    cast("dict[str, Any]", raw), current_project, current_pipeline
                )
                # A bridge job has no trace endpoint: its failure is classified
                # through its downstream pipeline, which the traversal below
                # collects with its own jobs and traces, so a bridge never
                # fetches a trace and never fails the evidence.
                if is_bridge:
                    normalized_jobs.append(normalized)
                    continue
                if raw.get("status") in {"failed", "canceled"}:
                    if traces >= MAX_CI_TRACES:
                        traces += 1
                        normalized["trace"] = {
                            "complete": False,
                            "truncated": True,
                            "excerpt": "",
                            "sha256": None,
                        }
                        truncated = True
                    else:
                        traces += 1
                        try:
                            trace, trace_complete = glab_text(
                                hostname, f"projects/{current_project}/jobs/{raw['id']}/trace"
                            )
                            normalized["trace"] = trace_excerpt(trace, trace_complete)
                        except WorkflowError as exc:
                            normalized["trace"] = {
                                "complete": False,
                                "truncated": True,
                                "excerpt": "",
                                "sha256": None,
                            }
                            pipeline_errors.append(str(exc))
                normalized_jobs.append(normalized)
        for raw in cast("list[object]", bridges["items"]):
            if not isinstance(raw, dict) or not isinstance(raw.get("downstream_pipeline"), dict):
                continue
            downstream = cast("dict[str, Any]", raw["downstream_pipeline"])
            downstream_id = downstream.get("id")
            downstream_project = downstream.get("project_id", current_project)
            if not isinstance(downstream_id, int) or not isinstance(downstream_project, int):
                pipeline_errors.append("downstream pipeline identity is incomplete")
                continue
            if depth >= MAX_PIPELINE_DEPTH:
                pipeline_errors.append("downstream pipeline depth limit reached")
                truncated = True
                continue
            queue.append((downstream_project, downstream_id, depth + 1, current_pipeline))
        collected.append(
            {
                "project_id": current_project,
                "pipeline_id": current_pipeline,
                "parent_pipeline_id": parent_pipeline,
                "depth": depth,
                "jobs": normalized_jobs,
                "complete": jobs["complete"] is True
                and bridges["complete"] is True
                and not pipeline_errors,
                "errors": pipeline_errors,
            }
        )
        errors.extend(pipeline_errors)
    return {
        "complete": not errors and not truncated,
        "errors": errors,
        "pipelines": collected,
        "truncated": truncated,
    }


def label_catalog_component(labels: dict[str, object]) -> dict[str, object]:
    """Project labels with their semantic role and value, complete or not."""
    items: list[dict[str, object]] = []
    for value in cast("list[object]", labels.get("items", [])):
        if not isinstance(value, dict) or not nonempty_string(value.get("name")):
            continue
        semantics = label_semantics(value)
        description = value.get("description")
        items.append(
            {
                "name": value["name"],
                "description": description if isinstance(description, str) else None,
                "semantic_role": semantics[0] if semantics is not None else None,
                "semantic_value": semantics[1] if semantics is not None else None,
            }
        )
    return {"items": items, "complete": labels.get("complete") is True}


def label_catalog_is_valid(value: object) -> bool:
    if not isinstance(value, dict) or set(value) != {"items", "complete"}:
        return False
    if not isinstance(value["items"], list) or not isinstance(value["complete"], bool):
        return False
    for item in cast("list[object]", value["items"]):
        if (
            not isinstance(item, dict)
            or set(item) != {"name", "description", "semantic_role", "semantic_value"}
            or not nonempty_string(item.get("name"))
            or not (item.get("description") is None or isinstance(item.get("description"), str))
            or not (item.get("semantic_role") is None or isinstance(item.get("semantic_role"), str))
            or not (
                item.get("semantic_value") is None or isinstance(item.get("semantic_value"), str)
            )
        ):
            return False
    return True


def project_merge_policy(project: dict[str, object]) -> dict[str, object]:
    """The project merge setting that decides whether a thread blocks merge."""
    value = project.get("only_allow_merge_if_all_discussions_are_resolved")
    if isinstance(value, bool):
        return {"all_threads_resolved": value, "complete": True, "reason": None}
    return {
        "all_threads_resolved": None,
        "complete": False,
        "reason": "the project merge-thread setting is unavailable",
    }


def merge_policy_is_valid(value: object) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"all_threads_resolved", "complete", "reason"}
        and (
            value["all_threads_resolved"] is None or isinstance(value["all_threads_resolved"], bool)
        )
        and isinstance(value["complete"], bool)
        and (value["reason"] is None or nonempty_string(value["reason"]))
        and (value["all_threads_resolved"] is not None or value["complete"] is False)
    )


EVIDENCE_GAP_AFFECTS = {
    "labels": ["label catalog"],
    "changed_files": ["changed files"],
    "commits": ["commits"],
    "pipelines": ["pipelines"],
    "discussions": ["discussions"],
    "merge_policy": ["merge-thread policy"],
    "mr_templates": ["conditional people sections"],
}


def evidence_gaps(bundle: dict[str, object]) -> list[dict[str, object]]:
    """Per-field evidence gaps that never suppress independent conclusions."""
    components = bundle.get("components_complete")
    gaps: list[dict[str, object]] = []
    if isinstance(components, dict):
        for field, complete in cast("dict[str, bool]", components).items():
            if complete:
                continue
            gaps.append(
                {
                    "field": field,
                    "reason": f"{field} evidence collection is incomplete",
                    "affects": EVIDENCE_GAP_AFFECTS.get(field, [field]),
                }
            )
    project = bundle.get("project")
    templates = project.get("mr_templates") if isinstance(project, dict) else None
    if isinstance(templates, dict) and templates.get("complete") is not True:
        gaps.append(
            {
                "field": "mr_templates",
                "reason": "local merge request template collection is incomplete",
                "affects": EVIDENCE_GAP_AFFECTS["mr_templates"],
            }
        )
    policy = bundle.get("merge_policy")
    if isinstance(policy, dict) and policy.get("complete") is not True:
        gaps.append(
            {
                "field": "merge_policy",
                "reason": str(policy.get("reason") or "the merge-thread policy is unavailable"),
                "affects": EVIDENCE_GAP_AFFECTS["merge_policy"],
            }
        )
    return gaps


def gaps_are_valid(value: object) -> bool:
    if not isinstance(value, list):
        return False
    for item in cast("list[object]", value):
        if (
            not isinstance(item, dict)
            or set(item) != {"field", "reason", "affects"}
            or not nonempty_string(item.get("field"))
            or not nonempty_string(item.get("reason"))
            or not isinstance(item.get("affects"), list)
            or not all(nonempty_string(entry) for entry in cast("list[object]", item["affects"]))
        ):
            return False
    return True


def collect_templates(host: str, project: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {"complete": True, "items": [], "errors": [], "revision": None}
    default = project.get("merge_requests_template")
    if default is not None and (not isinstance(default, str) or len(default.encode()) > 262144):
        result["complete"] = False
        result["errors"].append(
            "project default template is invalid or exceeds the collection bound"
        )
        return result
    if isinstance(default, str) and default.strip():
        result["items"].append(
            {"id": "project-default", "body": default, "source": "project", "default": True}
        )
    try:
        branch = project.get("default_branch")
        if not isinstance(branch, str) or not branch.strip():
            raise WorkflowError("project default branch is unavailable")
        prefix = f"projects/{project['id']}/repository"
        commit = glab_json(host, f"{prefix}/commits/{urlquote(branch, safe='')}")
        if not isinstance(commit, dict) or not is_sha(commit.get("id")):
            raise WorkflowError("template revision is unavailable")
        revision = commit["id"]
        result["revision"] = revision
        path = ""
        for directory in (".gitlab", "merge_request_templates", None):
            tree = paginated(host, f"{prefix}/tree?ref={revision}&path={urlquote(path, safe='')}")
            if not tree["complete"]:
                raise WorkflowError("template directory listing is incomplete")
            entries = cast("list[object]", tree["items"])
            if not all(
                isinstance(item, dict)
                and isinstance(item.get("path"), str)
                and item.get("type") in {"tree", "blob", "commit"}
                for item in entries
            ):
                raise WorkflowError("template directory listing is invalid")
            if directory is not None:
                expected = f"{path}/{directory}".lstrip("/")
                if not any(
                    isinstance(item, dict)
                    and item.get("path") == expected
                    and item.get("type") == "tree"
                    for item in entries
                ):
                    return result
                path = expected
                continue
            files = [
                item
                for item in entries
                if isinstance(item, dict)
                and item.get("type") == "blob"
                and isinstance(item.get("path"), str)
                and item["path"].endswith(".md")
            ]
            if len(files) > 50:
                raise WorkflowError("template count exceeds the collection bound")
            size = 0
            for item in sorted(files, key=lambda value: value["path"]):
                file_path = item["path"]
                if Path(file_path).parent.as_posix() != path:
                    raise WorkflowError("template path escapes its directory")
                data = glab_json(
                    host, f"{prefix}/files/{urlquote(file_path, safe='')}?ref={revision}"
                )
                if (
                    not isinstance(data, dict)
                    or data.get("encoding") != "base64"
                    or data.get("file_path") != file_path
                ):
                    raise WorkflowError("template file response is invalid")
                body = base64.b64decode(data["content"], validate=True).decode("utf-8")
                size += len(body.encode())
                if size > 262144:
                    raise WorkflowError("template content exceeds the collection bound")
                result["items"].append(
                    {
                        "id": file_path,
                        "body": body,
                        "source": f"{project['id']}:{revision}:{file_path}",
                        "default": Path(file_path).name == "Default.md",
                    }
                )
    except (
        WorkflowError,
        KeyError,
        TypeError,
        ValueError,
        UnicodeError,
        binascii.Error,
    ) as exc:
        result["complete"] = False
        result["errors"].append(str(exc))
    return result


def collect(
    target: dict[str, object], profile: str, *, persist: bool = True, locale: str = "en"
) -> dict[str, object]:
    if profile not in PROFILES:
        raise WorkflowError("workflow profile is unsafe")
    iid_value = target.get("iid")
    if not isinstance(iid_value, int):
        raise WorkflowError("GitLab target IID is invalid")
    hostname, project_path, kind, iid = (
        str(target["hostname"]),
        str(target["project_path"]),
        str(target["kind"]),
        iid_value,
    )
    project = glab_json(hostname, f"projects/{urlquote(project_path, safe='')}")
    if not isinstance(project, dict) or not isinstance(project.get("id"), int):
        raise WorkflowError("GitLab project identity is incomplete")
    project_id = project["id"]
    identity = {**target, "project_id": project_id}
    root = state_directory(profile, identity)
    labels = paginated(hostname, f"projects/{project_id}/labels?include_ancestor_groups=true")
    if kind == "new_issue":
        bundle: dict[str, object] = {
            "schema_version": ARTIFACT_VERSION,
            "profile": profile,
            "external_mutations": False,
            "target": identity,
            "project": {
                "id": project_id,
                "path": project_path,
                "path_with_namespace": project_path,
                "hostname": hostname,
            },
            "object": {},
            "labels": labels,
            "changed_files": component(),
            "commits": component(),
            "pipelines": component(),
            "discussions": component(),
            "head_sha": None,
            "base_sha": None,
            "start_sha": None,
            "artifact_root": str(root),
            "prepared_at": datetime.now(UTC).isoformat(),
            "components_complete": {
                "project": True,
                "labels": bool(labels["complete"]),
                "object": True,
                "changed_files": True,
                "commits": True,
                "pipelines": True,
                "discussions": True,
            },
        }
    else:
        object_value = glab_json(hostname, f"projects/{project_id}/{kind}/{iid}")
        if not isinstance(object_value, dict) or object_value.get("iid") not in {None, iid}:
            raise WorkflowError("GitLab target response is incomplete")
        discussions = paginated(hostname, f"projects/{project_id}/{kind}/{iid}/discussions")
        refs: dict[str, Any] = (
            cast("dict[str, Any]", object_value["diff_refs"])
            if isinstance(object_value.get("diff_refs"), dict)
            else {}
        )
        head_sha, base_sha, start_sha = (
            refs.get("head_sha"),
            refs.get("base_sha"),
            refs.get("start_sha"),
        )
        changed, commits, pipelines = component(), component(), component()
        if kind == "merge_requests":
            try:
                changes_value = glab_json(
                    hostname, f"projects/{project_id}/merge_requests/{iid}/changes"
                )
                overflow = isinstance(changes_value, dict) and (
                    changes_value.get("overflow") is True
                    or changes_value.get("changes_count") == "1000+"
                )
                if (
                    isinstance(changes_value, dict)
                    and isinstance(changes_value.get("changes"), list)
                    and not overflow
                    and changes_value.get("diff_refs") == refs
                ):
                    changed = component(cast("list[object]", changes_value["changes"]), pages=1)
                else:
                    changed = component(
                        complete=False,
                        errors=[
                            "GitLab changed-files response is incomplete, stale, or overflowed"
                        ],
                        pages=1,
                        truncated=True,
                    )
            except WorkflowError as exc:
                changed = component(complete=False, errors=[str(exc)], truncated=True)
            if not all(
                isinstance(value, str) and value for value in (base_sha, start_sha, head_sha)
            ):
                changed = component(
                    cast("list[object]", changed["items"]),
                    complete=False,
                    errors=[
                        *cast("list[str]", changed["errors"]),
                        "exact diff refs are unavailable",
                    ],
                    pages=cast("int", changed["pages"]),
                    truncated=True,
                )
            if isinstance(head_sha, str) and head_sha:
                commits = paginated(hostname, f"projects/{project_id}/merge_requests/{iid}/commits")
                if not any(
                    isinstance(commit, dict) and commit.get("id") == head_sha
                    for commit in cast("list[object]", commits["items"])
                ):
                    commits = component(
                        cast("list[object]", commits["items"]),
                        complete=False,
                        errors=[
                            *cast("list[str]", commits["errors"]),
                            "commits do not bind exact head SHA",
                        ],
                        pages=cast("int", commits["pages"]),
                        truncated=True,
                    )
                pipelines = (
                    component(applicable=False)
                    if profile in RELEASE_PROFILES
                    else paginated(
                        hostname,
                        f"projects/{project_id}/pipelines?sha={urlquote(head_sha, safe='')}",
                    )
                )
            else:
                pipelines = (
                    component(applicable=False)
                    if profile in RELEASE_PROFILES
                    else component(
                        complete=False, errors=["exact head SHA is unavailable"], truncated=True
                    )
                )
                commits = component(
                    complete=False, errors=["exact head SHA is unavailable"], truncated=True
                )
        bundle = {
            "schema_version": ARTIFACT_VERSION,
            "profile": profile,
            "external_mutations": False,
            "target": identity,
            "project": {
                "id": project_id,
                "path": project_path,
                "path_with_namespace": project_path,
                "hostname": hostname,
            },
            "object": object_value,
            "labels": labels,
            "changed_files": changed,
            "commits": commits,
            "pipelines": pipelines,
            "discussions": discussions,
            "head_sha": head_sha,
            "base_sha": base_sha,
            "start_sha": start_sha,
            "artifact_root": str(root),
            "prepared_at": datetime.now(UTC).isoformat(),
            "components_complete": {
                "project": True,
                "labels": bool(labels["complete"]),
                "object": True,
                "changed_files": bool(changed["complete"]),
                "commits": bool(commits["complete"]),
                "pipelines": bool(pipelines["complete"]),
                "discussions": bool(discussions["complete"]),
            },
        }
    bundle["label_catalog"] = label_catalog_component(labels)
    bundle["merge_policy"] = project_merge_policy(project)
    bundle["gaps"] = evidence_gaps(bundle)
    components_complete = cast("dict[str, bool]", bundle["components_complete"])
    if profile in {"mr-prepare", "release-prepare"}:
        if profile == "mr-prepare" and locale not in {"en", "ru"}:
            raise WorkflowError("MR locale must be en or ru")
        project_update: dict[str, Any] = {"mr_templates": collect_templates(hostname, project)}
        if profile == "mr-prepare":
            project_update["locale"] = locale
        cast("dict[str, Any]", bundle["project"]).update(project_update)
    bundle["retrieval_complete"] = all(components_complete.values())
    if persist:
        artifact_path, artifact_digest = write_artifact(root, "evidence_snapshot", bundle)
        if profile not in {"mr-prepare", "release-prepare"}:
            write_json(
                root / "current.json",
                {"evidence_path": str(artifact_path), "evidence_digest": artifact_digest},
            )
        bundle["preview_artifact_path"], bundle["preview_digest"] = (
            str(artifact_path),
            artifact_digest,
        )
    return bundle


def evidence_from_root(
    root: Path, pointer_name: str = "current.json"
) -> tuple[Path, dict[str, Any]]:
    if pointer_name not in {"current.json", "review-evidence.json"}:
        raise WorkflowError("collection state pointer name is invalid")
    try:
        pointer = read_json(root / pointer_name, "collection state")
        path = pointer.get("evidence_path")
        if not isinstance(path, str):
            raise WorkflowError("collection state has no evidence snapshot")
        source = Path(path)
        if source.parent.parent.parent != root:
            raise WorkflowError("evidence snapshot escapes collection root")
        _, payload = artifact_payload(source, "evidence_snapshot")
        return source, payload
    except WorkflowError:
        if pointer_name != "current.json":
            raise
        # Legacy v1 state had one immutable bundle.json instead of a current pointer.
        source = root / "bundle.json"
        _, payload = artifact_payload(source, "evidence_snapshot")
        return source, payload


def marked_preview(label: str, value: str) -> str:
    separator = "" if value.endswith("\n") else "\n"
    return f"<!-- {label} START -->\n{value}{separator}<!-- {label} END -->"


def template_headings(body: str) -> list[str]:
    return re.findall(r"^#{1,6}\s+.+$", body, re.MULTILINE)


def pipeline_summary(bundle: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    pipelines = bundle.get("pipelines")
    head_sha = bundle.get("head_sha")
    if not isinstance(pipelines, dict) or pipelines.get("complete") is not True:
        return "unverified: collection incomplete", None
    if not isinstance(head_sha, str) or not head_sha:
        return "unverified: exact head SHA unavailable", None
    if not isinstance(pipelines.get("items"), list):
        return "unverified: pipeline data invalid", None
    pipeline = select_exact_pipeline(cast("dict[str, object]", pipelines), head_sha)
    if pipeline is None:
        return "missing", None
    raw_status = pipeline.get("status")
    if raw_status in {"success", "running", "failed", "canceled"}:
        return str(raw_status), pipeline
    if raw_status in {"created", "waiting_for_resource", "preparing", "pending"}:
        return "running", pipeline
    return f"unsupported raw state: {raw_status!s}", pipeline


def label_markdown_cell(value: object) -> str:
    if isinstance(value, list):
        value = ", ".join(str(item) for item in value) or "none"
    if value is None:
        value = "none"
    return str(value).replace("|", "\\|").replace("\n", " ")


def label_review_markdown(label_review: dict[str, Any]) -> list[str]:
    lines = [
        "",
        "## Semantic label review",
        "",
        f"- Completeness: `{'complete' if label_review['complete'] else 'unresolved'}`",
        f"- Current: {label_markdown_cell(label_review['current'])}",
        f"- Proposed: {label_markdown_cell(label_review['proposed'])}",
        f"- Add: {label_markdown_cell(label_review['add'])}",
        f"- Remove: {label_markdown_cell(label_review['remove'])}",
        "",
        "| Semantic role | Intent | Current labels | Desired label | Action | Reason |",
        "|---|---|---|---|---|---|",
    ]
    for decision in label_review["decisions"]:
        lines.append(
            "| "
            + " | ".join(
                label_markdown_cell(decision[key])
                for key in ("role", "intent", "current", "desired_label", "action", "reason")
            )
            + " |"
        )
    if label_review["unresolved"]:
        lines.extend(
            [
                "",
                "Unresolved semantic intents:",
                *[f"- {value}" for value in label_review["unresolved"]],
            ]
        )
    lines.extend(
        [
            "",
            "This is a read-only delta. No label mutation command was generated or executed.",
        ]
    )
    return lines


def publication_markdown(
    bundle: dict[str, Any],
    content: dict[str, Any],
    inventory: dict[str, Any] | None = None,
    label_review: dict[str, Any] | None = None,
) -> str:
    target = bundle.get("target", {})
    profile = bundle.get("profile")
    if profile not in {"mr-prepare", "release-prepare"}:
        return (
            "\n".join(
                [
                    "# Verified publication plan",
                    "",
                    f"- Target: {target.get('url', 'local')}",
                    f"- Base SHA: {bundle.get('base_sha') or 'not applicable'}",
                    f"- Start SHA: {bundle.get('start_sha') or 'not applicable'}",
                    f"- Head SHA: {bundle.get('head_sha') or 'not applicable'}",
                    f"- Collection completeness: {'complete' if bundle.get('retrieval_complete') else 'partial'}",
                    "- `external_mutations=false`: this plan does not perform or propose automated publish/resolve/approve/merge operations.",
                    "",
                    "## Proposed text",
                    "",
                    f"### Title\n\n{content.get('title', '') or 'No changes.'}",
                    f"\n### Description\n\n{content.get('description', '') or 'No changes.'}",
                    "",
                    "Before manual publication, run `finalize`; stale or incomplete evidence blocks ready.",
                ]
            )
            + "\n"
        )
    object_value = bundle.get("object")
    if not isinstance(object_value, dict):
        raise WorkflowError("evidence object is invalid")
    if label_review is None:
        raise WorkflowError("publication plan requires a semantic label review")
    current_title = object_value.get("title")
    current_description = object_value.get("description")
    if not isinstance(current_title, str) or (
        current_description is not None and not isinstance(current_description, str)
    ):
        raise WorkflowError("current title or description is invalid")
    current_description = current_description or ""
    proposed_title = content["title"]
    proposed_description = content["description"]
    pipeline_status, pipeline = pipeline_summary(bundle)
    pipeline_id = pipeline.get("id") if pipeline is not None else None
    release_details: list[str] = []
    release_sections: list[str] = []
    if profile == "release-prepare":
        if inventory is None:
            raise WorkflowError("release publication plan requires an inventory")
        release_details = [
            f"- Release version: `v{content['version']}`",
            f"- Previous boundary: {inventory.get('previous_ref') or 'first release'}",
            f"- Previous SHA: {inventory.get('previous_sha') or 'not applicable'}",
            f"- Release range: `{inventory.get('revision_range')}`",
            f"- Inventory completeness: {'complete' if inventory.get('complete') else 'partial'}",
        ]
        release_sections = [
            "",
            "## Announcement",
            "",
            marked_preview("ANNOUNCEMENT", content["announcement"]),
            "",
            "## Illustration prompt",
            "",
            marked_preview("ILLUSTRATION PROMPT", content["illustration_prompt"]),
        ]
    return (
        "\n".join(
            [
                "# Verified publication plan",
                "",
                f"- Target: {target.get('url', 'local')}",
                f"- Base SHA: {bundle.get('base_sha') or 'not applicable'}",
                f"- Start SHA: {bundle.get('start_sha') or 'not applicable'}",
                f"- Head SHA: {bundle.get('head_sha') or 'not applicable'}",
                f"- Collection completeness: {'complete' if bundle.get('retrieval_complete') else 'partial'}",
                f"- Pipeline status for exact head SHA: `{pipeline_status}`",
                f"- Pipeline ID: {pipeline_id if pipeline_id is not None else 'not applicable'}",
                *release_details,
                "- `external_mutations=false`: this plan does not perform or propose automated publish/resolve/approve/merge operations.",
                "",
                "## Title",
                "",
                f"- Decision: `{'change' if current_title != proposed_title else 'keep'}`",
                "",
                "### Current title",
                "",
                marked_preview("CURRENT TITLE", current_title),
                "",
                "### Proposed title",
                "",
                marked_preview("PROPOSED TITLE", proposed_title),
                "",
                "## Description",
                "",
                f"- Decision: `{'change' if current_description != proposed_description else 'keep'}`",
                "",
                "### Current description",
                "",
                marked_preview("CURRENT DESCRIPTION", current_description),
                "",
                "### Proposed description",
                "",
                marked_preview("PROPOSED DESCRIPTION", proposed_description),
                *label_review_markdown(label_review),
                *release_sections,
                "",
                "Before manual publication, run `finalize` with the stable plan pointer and binding returned by scaffold; stale or incomplete evidence blocks readiness.",
            ]
        )
        + "\n"
    )


def release_asset(root: Path, role: str, suffix: str, content: str) -> dict[str, str]:
    content_digest = hashlib.sha256(content.encode()).hexdigest()
    name = f"{content_digest}-{role}.{suffix}"
    path = root / "artifacts" / "release_requests" / name
    return {
        "role": role,
        "name": name,
        "path": str(path),
        "sha256": content_digest,
        "content": content,
    }


ANNOUNCEMENT_MARKER_RE = re.compile(r"(?i)(состоялся\s+релиз|выпущен\s+релиз|\breleased?\b)")


def normalized_announcement_text(value: str) -> str:
    return " ".join(value.split())


def announcement_matches_version(body: str, version: str) -> bool:
    pattern = r"(?<![0-9.])" + re.escape(version) + r"(?![0-9.])"
    return re.search(pattern, body) is not None


def announcement_note(bundle: dict[str, Any], version: str, announcement: str) -> dict[str, Any]:
    """Find this version's published announcement in the collected discussions."""
    discussions = bundle.get("discussions")
    items = discussions.get("items", []) if isinstance(discussions, dict) else []
    matches: list[dict[str, Any]] = []
    for discussion in cast("list[object]", items):
        if not isinstance(discussion, dict):
            continue
        notes = discussion.get("notes")
        if not isinstance(notes, list):
            continue
        for note in cast("list[object]", notes):
            if not isinstance(note, dict) or note.get("system") is True:
                continue
            body = note.get("body")
            if not isinstance(body, str) or not body:
                continue
            if not announcement_matches_version(body, version):
                continue
            if ANNOUNCEMENT_MARKER_RE.search(body) is None:
                continue
            note_identifier = note.get("id")
            if not isinstance(note_identifier, (int, str)) or isinstance(note_identifier, bool):
                continue
            matches.append(note)
    if not matches:
        return {"state": "missing", "note_id": None}

    def sort_key(note: dict[str, Any]) -> tuple[int, int | str]:
        value = note.get("id")
        return (0, value) if isinstance(value, int) else (1, str(value))

    matches.sort(key=sort_key)
    expected = normalized_announcement_text(announcement)
    for note in matches:
        if normalized_announcement_text(cast("str", note.get("body") or "")) == expected:
            return {"state": "unchanged", "note_id": note.get("id")}
    return {"state": "changed", "note_id": matches[0].get("id")}


def release_request_specs(
    root: Path,
    bundle: dict[str, Any],
    content: dict[str, Any],
    inventory: dict[str, Any],
    label_review: dict[str, Any],
    complete: bool,
) -> list[dict[str, Any]]:
    """Formatting-only plain manual commands for one release merge request."""
    target = cast("dict[str, Any]", bundle["target"])
    object_value = cast("dict[str, Any]", bundle["object"])
    repo = f"https://{target['hostname']}/{target['project_path']}"
    iid = str(target["iid"])
    hostname = cast("str", target["hostname"])
    project_id = cast("int", target["project_id"])
    description = release_asset(root, "description", "md", content["description"])
    requests: list[dict[str, Any]] = []

    def request(
        request_id: str,
        operation: str,
        command: list[str] | None,
        assets: list[dict[str, str]] | None = None,
    ) -> None:
        rendered_command = None
        if complete and command is not None:
            rendered_command = shlex.join(command)
        requests.append(
            {
                "id": request_id,
                "operation": operation,
                "command": rendered_command,
                "assets": assets or [],
            }
        )

    announcement = release_asset(root, "announcement", "md", content["announcement"])
    declined_illustration = illustration_is_declined(content)
    release_assets = [description, announcement]
    prompt: dict[str, str] | None = None
    if not declined_illustration:
        prompt = release_asset(root, "illustration-prompt", "md", content["illustration_prompt"])
        release_assets.append(prompt)
    request(
        "release-assets",
        "record immutable release assets",
        None,
        release_assets,
    )
    milestone_exists = any(
        isinstance(item, dict) and item.get("title") == content["milestone_title"]
        for item in inventory["milestone_candidates"]
    )
    if not milestone_exists:
        body = (
            json.dumps({"title": content["milestone_title"]}, ensure_ascii=False, sort_keys=True)
            + "\n"
        )
        asset = release_asset(root, "milestone", "json", body)
        request(
            "create-milestone",
            "create milestone",
            [
                "glab",
                "api",
                "--hostname",
                hostname,
                "--method",
                "POST",
                f"projects/{project_id}/milestones",
                "--silent",
                "--header",
                "Content-Type: application/json",
                "--input",
                asset["path"],
            ],
            [asset],
        )
    update = ["glab", "mr", "update", iid, "-R", repo]
    changed = False
    if object_value.get("title") != content["title"]:
        update.extend(("--title", content["title"]))
        changed = True
    if (object_value.get("description") or "") != content["description"]:
        update.extend(("--description-file", description["path"]))
        changed = True
    for label in label_review["add"]:
        update.extend(("--label", label))
        changed = True
    for label in label_review["remove"]:
        update.extend(("--unlabel", label))
        changed = True
    current_milestone = object_value.get("milestone")
    current_milestone_title = (
        current_milestone.get("title") if isinstance(current_milestone, dict) else None
    )
    if current_milestone_title != content["milestone_title"]:
        update.extend(("--milestone", content["milestone_title"]))
        changed = True
    if changed:
        update.append("--yes")
        request("update-release-mr", "update release merge request", update, [description])
    state = announcement_note(bundle, str(content["version"]), content["announcement"])
    if state["state"] == "missing":
        announcement_command = [
            "glab",
            "mr",
            "note",
            "create",
            iid,
            "-R",
            repo,
            "--resolvable=true",
            "--message",
            content["announcement"],
        ]
        if prompt is not None:
            announcement_command.extend(("--attach", prompt["path"]))
        request(
            "publish-announcement",
            "publish unresolved announcement thread"
            + ("" if prompt is not None else " without an illustration attachment"),
            announcement_command,
        )
    elif state["state"] == "changed":
        update_body = (
            json.dumps({"body": content["announcement"]}, ensure_ascii=False, sort_keys=True) + "\n"
        )
        update_asset = release_asset(root, "announcement-update", "json", update_body)
        request(
            "publish-announcement",
            f"update published announcement note {state['note_id']} in place",
            [
                "glab",
                "api",
                "--hostname",
                hostname,
                "--method",
                "PUT",
                f"projects/{project_id}/merge_requests/{iid}/notes/{state['note_id']}",
                "--silent",
                "--header",
                "Content-Type: application/json",
                "--input",
                update_asset["path"],
            ],
            [update_asset],
        )
    return requests


def write_release_request_assets(root: Path, requests: list[dict[str, Any]]) -> None:
    private_directory(root / "artifacts" / "release_requests")
    written: set[Path] = set()
    for request in requests:
        for asset in request["assets"]:
            path = Path(asset["path"])
            if path in written:
                continue
            write_companion(path, asset["content"])
            written.add(path)


def release_binding(
    evidence_digest: str,
    inventory_digest: str,
    content: dict[str, Any],
    requests: list[dict[str, Any]],
) -> str:
    bound_requests = [
        {**request, "command": command_without_execution_status(request.get("command"))}
        for request in requests
    ]
    return digest(
        {
            "evidence_digest": evidence_digest,
            "inventory_digest": inventory_digest,
            "release_content": content,
            "requests": bound_requests,
        }
    )


def merge_policy_statement(bundle: dict[str, Any]) -> str:
    policy = bundle.get("merge_policy")
    if isinstance(policy, dict) and policy.get("complete") is True:
        if policy.get("all_threads_resolved") is True:
            return "all threads must be resolved; the unresolved announcement thread blocks merge"
        return (
            "the all-threads-resolved check is disabled; the announcement thread stays "
            "visible but does not hard-block merge"
        )
    return "unavailable; report this field as a gap and do not assume blocking"


def release_plan_gaps(
    inventory: dict[str, Any], label_review: dict[str, Any]
) -> list[dict[str, object]]:
    gaps: list[dict[str, object]] = [
        cast("dict[str, object]", gap)
        for gap in cast("list[object]", inventory.get("gaps", []))
        if isinstance(gap, dict)
    ]
    for decision in cast("list[dict[str, Any]]", label_review.get("decisions", [])):
        if decision.get("action") == "unsupported":
            gaps.append(
                {
                    "field": f"label:{decision['role']}",
                    "reason": (
                        f"no existing label represents {decision['role']}={decision['intent']}"
                    ),
                    "affects": ["label intent"],
                }
            )
    return gaps


RELEASE_RUNBOOK_TEXT = {
    "en": {
        "title": "# Release {project} v{version}",
        "intro": "This runbook contains the texts and commands for manual execution. No command was executed.",
        "version": "## Version",
        "boundary": "Boundary",
        "version_value": "Version",
        "minimum": "Minimum bump from evidence",
        "rationale": "Rationale",
        "signals": "Signals",
        "no_signals": "none",
        "first_release": "first release",
        "title_section": "## Title",
        "proposed_title": "Proposed title",
        "title_matches": "The MR title already matches.",
        "title_changes": "Run the update command below to apply the title.",
        "description": "## Description",
        "description_matches": "The MR description already matches.",
        "description_changes": "Run the update command below to apply the description.",
        "announcement": "## Announcement (MR comment)",
        "announcement_already": "The announcement is already published (note `{note_id}`). Do not post it again.",
        "announcement_changed": "The announcement changed; update the published note `{note_id}` in place with the command below.",
        "announcement_create": "The announcement is not published yet; create it with the command below.",
        "announcement_declined": "The illustration was declined; the announcement command contains no attachment.",
        "announcement_attach": "The announcement command carries the illustration prompt attachment.",
        "announcement_note": "The announcement thread is unresolved and resolvable. Inspect the MR discussion before retrying a timed-out command.",
        "illustration": "## Illustration",
        "illustration_declined": "Declined: no artwork ships with this release.",
        "illustration_prompt": "Prompt",
        "illustration_style": "Style",
        "milestone": "## Milestone",
        "milestone_ready": "Milestone `{title}` exists in the project catalog.",
        "milestone_create": "Milestone `{title}` does not exist yet; create it with the command below before moving the MR.",
        "labels": "## Labels",
        "labels_add": "Add",
        "labels_remove": "Remove",
        "labels_proposed": "Proposed",
        "labels_none": "No label changes.",
        "gaps": "## Gaps",
        "gaps_none": "None.",
        "merge_check": "## Merge check",
        "merge_blocks": "All threads must be resolved; the unresolved announcement thread blocks merge until a human resolves it.",
        "merge_no_block": "The all-threads-resolved check is disabled; the announcement thread stays visible but does not hard-block merge.",
        "merge_unavailable": "The merge-thread setting is unavailable; report it as a gap and do not assume blocking.",
        "commands": "## Commands",
        "no_commands": "No commands.",
        "operation_create_milestone": "Create milestone",
        "operation_update_mr": "Update release merge request",
        "operation_publish": "Publish announcement",
        "operation_update_announcement": "Update announcement note {note_id}",
        "incomplete": "Commands are withheld because the plan is incomplete.",
    },
    "ru": {
        "title": "# Релиз {project} v{version}",
        "intro": "Этот ранбук содержит тексты и команды для ручного выполнения. Ни одна команда не выполнена.",
        "version": "## Версия",
        "boundary": "Граница",
        "version_value": "Версия",
        "minimum": "Минимальный бамп по изменениям",
        "rationale": "Обоснование",
        "signals": "Сигналы",
        "no_signals": "нет",
        "first_release": "первый релиз",
        "title_section": "## Заголовок",
        "proposed_title": "Предлагаемый заголовок",
        "title_matches": "Заголовок MR уже совпадает.",
        "title_changes": "Примените заголовок командой ниже.",
        "description": "## Описание",
        "description_matches": "Описание MR уже совпадает.",
        "description_changes": "Примените описание командой ниже.",
        "announcement": "## Анонс (комментарий в MR)",
        "announcement_already": "Анонс уже опубликован (заметка `{note_id}`). Повторять не нужно.",
        "announcement_changed": "Анонс изменился; обновите опубликованную заметку `{note_id}` на месте командой ниже.",
        "announcement_create": "Анонс ещё не опубликован; создайте его командой ниже.",
        "announcement_declined": "Иллюстрация отклонена; команда анонса без вложения.",
        "announcement_attach": "Команда анонса прикладывает файл с промптом иллюстрации.",
        "announcement_note": "Ветка анонса не закрыта и разрешима. Перед повтором команды после таймаута проверьте обсуждения MR.",
        "illustration": "## Иллюстрация",
        "illustration_declined": "Отклонена: иллюстрация в релиз не входит.",
        "illustration_prompt": "Промпт",
        "illustration_style": "Стиль",
        "milestone": "## Milestone",
        "milestone_ready": "Milestone `{title}` есть в каталоге проекта.",
        "milestone_create": "Milestone `{title}` ещё не создан; создайте его командой ниже, затем перенесите MR.",
        "labels": "## Метки",
        "labels_add": "Добавить",
        "labels_remove": "Снять",
        "labels_proposed": "Предлагается",
        "labels_none": "Изменений меток нет.",
        "gaps": "## Пробелы",
        "gaps_none": "Нет.",
        "merge_check": "## Проверка слияния",
        "merge_blocks": "Требуется закрыть все обсуждения; незакрытая ветка анонса блокирует слияние, пока человек её не закроет.",
        "merge_no_block": "Проверка всех обсуждений выключена; ветка анонса остаётся видимой, но не блокирует слияние.",
        "merge_unavailable": "Настройка обсуждений недоступна; укажите её в пробелах и не предполагайте блокировку.",
        "commands": "## Команды",
        "no_commands": "Команд нет.",
        "operation_create_milestone": "Создать milestone",
        "operation_update_mr": "Обновить релизный MR",
        "operation_publish": "Опубликовать анонс",
        "operation_update_announcement": "Обновить анонс (заметка {note_id})",
        "incomplete": "Команды скрыты, потому что план неполон.",
    },
}


def release_runbook_name(bundle: dict[str, Any], content: dict[str, Any]) -> str:
    target = cast("dict[str, Any]", bundle["target"])
    raw = str(target.get("project_path") or target.get("url") or "project").rstrip("/")
    name = raw.rsplit("/", 1)[-1] or "project"
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "project"
    return f"runbook-{slug}-v{content['version']}.md"


def release_runbook_language(content: dict[str, Any]) -> str:
    prose = f"{content.get('description') or ''}\n{content.get('announcement') or ''}"
    return "ru" if re.search(r"[А-Яа-яЁё]", prose) else "en"


def merge_check_runbook_statement(bundle: dict[str, Any], language: str) -> str:
    labels = RELEASE_RUNBOOK_TEXT[language]
    policy = bundle.get("merge_policy")
    if isinstance(policy, dict) and policy.get("complete") is True:
        if policy.get("all_threads_resolved") is True:
            return labels["merge_blocks"]
        return labels["merge_no_block"]
    return labels["merge_unavailable"]


def release_publication_markdown(
    bundle: dict[str, Any],
    inventory: dict[str, Any],
    content: dict[str, Any],
    label_review: dict[str, Any],
    requests: list[dict[str, Any]],
    complete: bool,
) -> str:
    language = release_runbook_language(content)
    labels = RELEASE_RUNBOOK_TEXT[language]
    target = cast("dict[str, Any]", bundle["target"])
    object_value = cast("dict[str, Any]", bundle["object"])
    project_name = str(target.get("project_path") or "project").rstrip("/").rsplit("/", 1)[-1]
    previous_ref = inventory.get("previous_ref")
    previous_sha = inventory.get("previous_sha")
    boundary = (
        f"{previous_ref} ({previous_sha})"
        if isinstance(previous_ref, str) and isinstance(previous_sha, str)
        else previous_ref
        if isinstance(previous_ref, str)
        else labels["first_release"]
    )
    signals = semver_signals(inventory, bundle)
    signal_text = (
        ", ".join(f"{signal['source']} ({signal['reason']})" for signal in signals)
        if signals
        else labels["no_signals"]
    )
    state = announcement_note(bundle, str(content["version"]), content["announcement"])
    lines = [
        labels["title"].format(project=project_name, version=content["version"]),
        "",
        labels["intro"],
        "",
        labels["version"],
        "",
        f"- {labels['boundary']}: `{boundary}`",
        f"- {labels['version_value']}: `v{content['version']}`",
        f"- {labels['minimum']}: `{required_semver(signals)}`",
        f"- {labels['rationale']}: {content['semver_rationale']}",
        f"- {labels['signals']}: {signal_text}",
        "",
        labels["title_section"],
        "",
        content["title"],
        "",
        labels["title_matches"]
        if object_value.get("title") == content["title"]
        else labels["title_changes"],
        "",
        labels["description"],
        "",
        content["description"].rstrip(),
        "",
        labels["description_matches"]
        if (object_value.get("description") or "") == content["description"]
        else labels["description_changes"],
        "",
        labels["announcement"],
        "",
        content["announcement"].rstrip(),
        "",
    ]
    if state["state"] == "unchanged":
        lines.append(labels["announcement_already"].format(note_id=state["note_id"]))
    elif state["state"] == "changed":
        lines.append(labels["announcement_changed"].format(note_id=state["note_id"]))
    else:
        lines.append(labels["announcement_create"])
    if illustration_is_declined(content):
        lines.append(labels["announcement_declined"])
    else:
        lines.append(labels["announcement_attach"])
    lines.extend(["", labels["announcement_note"], "", labels["illustration"], ""])
    if illustration_is_declined(content):
        lines.append(labels["illustration_declined"])
    else:
        style = content["illustration_style"]
        style_parts = [str(style["preset"])]
        if style.get("reference"):
            style_parts.append(str(style["reference"]))
        if style.get("custom"):
            style_parts.append(str(style["custom"]))
        lines.extend(
            [
                f"- {labels['illustration_style']}: {', '.join(style_parts)}",
                "",
                content["illustration_prompt"],
            ]
        )
    milestone_exists = any(
        isinstance(item, dict) and item.get("title") == content["milestone_title"]
        for item in inventory["milestone_candidates"]
    )
    lines.extend(
        [
            "",
            labels["milestone"],
            "",
            labels["milestone_ready"].format(title=content["milestone_title"])
            if milestone_exists
            else labels["milestone_create"].format(title=content["milestone_title"]),
            "",
            labels["labels"],
            "",
        ]
    )
    if label_review.get("add"):
        lines.append(f"- {labels['labels_add']}: {', '.join(label_review['add'])}")
    if label_review.get("remove"):
        lines.append(f"- {labels['labels_remove']}: {', '.join(label_review['remove'])}")
    if label_review.get("proposed"):
        lines.append(f"- {labels['labels_proposed']}: {', '.join(label_review['proposed'])}")
    if not any(label_review.get(key) for key in ("add", "remove", "proposed")):
        lines.append(labels["labels_none"])
    gaps = release_plan_gaps(inventory, label_review)
    lines.extend(["", labels["gaps"], ""])
    lines.extend([f"- `{gap['field']}`: {gap['reason']}" for gap in gaps] or [labels["gaps_none"]])
    lines.extend(
        [
            "",
            labels["merge_check"],
            "",
            merge_check_runbook_statement(bundle, language),
            "",
            labels["commands"],
            "",
        ]
    )
    if not complete:
        lines.append(labels["incomplete"])
    else:
        command_requests = [request for request in requests if request.get("command") is not None]
        if not command_requests:
            lines.append(labels["no_commands"])
        for request in command_requests:
            request_id = request.get("id")
            if request_id == "create-milestone":
                heading = labels["operation_create_milestone"]
            elif request_id == "update-release-mr":
                heading = labels["operation_update_mr"]
            elif request_id == "publish-announcement":
                if state["state"] == "changed":
                    heading = labels["operation_update_announcement"].format(
                        note_id=state["note_id"]
                    )
                else:
                    heading = labels["operation_publish"]
            else:
                heading = str(request.get("operation") or request_id or "command")
            lines.extend([f"### {heading}", "", "```sh", str(request["command"]), "```", ""])
    return "\n".join(lines).rstrip() + "\n"


def publish_stable_release(
    root: Path,
    plan_path: Path,
    plan_digest: str,
    binding: str,
    markdown: str,
    markdown_name: str = "release-publication.md",
) -> tuple[Path, Path]:
    if (
        Path(markdown_name).name != markdown_name
        or not markdown_name.endswith(".md")
        or markdown_name in {"", ".", ".."}
    ):
        raise WorkflowError("stable release runbook name is invalid")
    stable_markdown = root / markdown_name
    stable_plan = root / "release-publication.json"
    lock = root / ".release-publication.lock"
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise WorkflowError("another release publication update holds the lock") from exc
    destinations = [stable_markdown, stable_plan]
    try:
        if any(item.is_symlink() for item in destinations):
            raise WorkflowError("stable release publication paths must not be symlinks")
        previous = [item.read_bytes() if item.exists() else None for item in destinations]
        try:
            write_bytes(
                stable_markdown,
                versioned_markdown(stable_markdown, markdown.encode(), with_history=False),
            )
            write_json(
                stable_plan,
                {
                    "plan_path": str(plan_path),
                    "digest": plan_digest,
                    "binding": binding,
                    "markdown_path": str(stable_markdown),
                },
            )
        except BaseException:
            for destination, old in zip(destinations, previous, strict=True):
                if old is None:
                    destination.unlink(missing_ok=True)
                else:
                    write_bytes(destination, old)
            raise
    finally:
        lock.rmdir()
    return stable_plan, stable_markdown


def write_release_plan(
    source: Path,
    bundle: dict[str, Any],
    release_inventory: dict[str, Any],
    inventory_digest: str,
    content: dict[str, Any],
    plan_name: str,
) -> dict[str, object]:
    """Build and persist one release publication plan from validated content
    (the shared body of ``scaffold`` and ``rebind-release``)."""
    root = artifact_root(Path(str(bundle["artifact_root"])))
    release_label_intent = cast("dict[str, str | None]", content["label_intent"])
    if release_label_intent["change_type"] != "release" or release_label_intent[
        "compatibility"
    ] not in {"major", "minor", "patch"}:
        raise WorkflowError("release content requires release and compatibility label intent")
    label_review = review_labels(bundle, release_label_intent)
    semver_error = release_semver_error(content, release_inventory, bundle)
    if semver_error is not None:
        raise WorkflowError(semver_error)
    complete = (
        bundle.get("retrieval_complete") is True
        and release_inventory.get("complete") is True
        and label_review.get("complete") is True
        and cast("dict[str, Any]", bundle.get("object", {})).get("state") == "opened"
    )
    requests = release_request_specs(
        root, bundle, content, release_inventory, label_review, complete
    )
    write_release_request_assets(root, requests)
    binding = release_binding(
        hashlib.sha256(source.read_bytes()).hexdigest(),
        inventory_digest,
        content,
        requests,
    )
    markdown = release_publication_markdown(
        bundle,
        release_inventory,
        content,
        label_review,
        requests,
        complete,
    )
    companion_pairs: list[tuple[str, str]] = [
        ("description", content["description"]),
        ("announcement", content["announcement"]),
    ]
    if not illustration_is_declined(content):
        companion_pairs.append(("illustration-prompt", content["illustration_prompt"]))
    release_companions = [
        {
            "name": f"release-{role}-v{content['version']}.md",
            "content": value,
            "sha256": hashlib.sha256(value.encode()).hexdigest(),
        }
        for role, value in companion_pairs
    ]
    payload = {
        "profile": "release-prepare",
        "external_mutations": False,
        "target": bundle["target"],
        "evidence_digest": hashlib.sha256(source.read_bytes()).hexdigest(),
        "complete": complete,
        "markdown": markdown,
        "plan_name": Path(plan_name).name,
        "inventory_digest": inventory_digest,
        "release_version": content["version"],
        "companions": release_companions,
        "label_review": label_review,
        "release_content": content,
        "requests": requests,
    }
    gaps = release_plan_gaps(release_inventory, label_review)
    path, plan_digest = write_artifact(root, "publication_plan", payload)
    markdown_path, markdown_digest = write_companion(path.with_suffix(".md"), markdown)
    companion_outputs: list[dict[str, str]] = []
    for companion in release_companions:
        companion_path, companion_digest = write_companion(
            path.with_name(f"{plan_digest}-{companion['name']}"), companion["content"]
        )
        companion_outputs.append(
            {
                "name": companion["name"],
                "path": str(companion_path),
                "digest": companion_digest,
            }
        )
    stable_plan_path: Path | None = None
    stable_markdown_path: Path | None = None
    if complete:
        stable_plan_path, stable_markdown_path = publish_stable_release(
            root, path, plan_digest, binding, markdown, release_runbook_name(bundle, content)
        )
    return {
        "status": "ok" if complete else "incomplete",
        "summary": {
            "tldr": "Prepared a local Markdown plan for manual release publication.",
            "scope": [str(bundle.get("target", {}).get("url", "local"))],
            "risks": [f"{gap['field']}: {gap['reason']}" for gap in gaps]
            or ([] if complete else ["collection, inventory, or label intent incomplete"]),
            "checks": ["schema-valid evidence", "exact release inventory", "semantic binding"],
        },
        "artifact_path": str(path),
        "digest": plan_digest,
        "plan_path": str(stable_plan_path) if stable_plan_path is not None else None,
        "plan_pointer_path": str(root / "release-publication.json"),
        "binding": binding,
        "markdown_path": str(stable_markdown_path) if stable_markdown_path is not None else None,
        "immutable_markdown_path": str(markdown_path),
        "markdown_digest": markdown_digest,
        "companions": companion_outputs,
        "requests": requests,
        "gaps": gaps,
        "external_mutations": False,
    }


def scaffold(
    bundle_file: str,
    content_file: str,
    plan_name: str,
    inventory_file: str | None = None,
) -> dict[str, object]:
    source = regular_file(Path(bundle_file), "evidence snapshot")
    _, bundle = artifact_payload(source, "evidence_snapshot")
    root = artifact_root(Path(str(bundle["artifact_root"])))
    evidence_digest = hashlib.sha256(source.read_bytes()).hexdigest()
    expected_source = root / "artifacts" / "evidence_snapshot" / f"{evidence_digest}.json"
    if source != expected_source:
        raise WorkflowError("evidence snapshot is not in its content-addressed collection")
    profile = bundle.get("profile")
    if profile == "mr-prepare":
        from .mr_publication import scaffold as scaffold_mr

        return scaffold_mr(source, bundle, read_json(Path(content_file), "MR content"))
    if profile == "release-prepare":
        if inventory_file is None:
            raise WorkflowError("release publication plan requires --inventory")
        inventory_module = release_inventory_module()
        _, release_inventory, inventory_digest = inventory_module.validate_inventory_binding(
            inventory_file, source
        )
        content = normalize_release_content_input(
            read_json(Path(content_file), "release content"),
            Path(content_file).resolve().parent,
        )
        if not release_content_is_valid(content, release_inventory):
            raise WorkflowError(
                "release content is invalid or contains choices outside the exact inventory"
            )
        return write_release_plan(
            source,
            bundle,
            release_inventory,
            inventory_digest,
            content,
            plan_name,
        )
    content_value = exact_keys(
        read_json(Path(content_file), "content"), {"title", "description"}, "content"
    )
    if not nonempty_string(content_value["title"]) or not isinstance(
        content_value["description"], str
    ):
        raise WorkflowError("content requires a non-empty title and a description string")
    content = content_value
    markdown = publication_markdown(bundle, content)
    complete = bool(bundle.get("retrieval_complete"))
    generic_payload: dict[str, Any] = {
        "profile": bundle.get("profile"),
        "external_mutations": False,
        "target": bundle.get("target"),
        "evidence_digest": evidence_digest,
        "complete": complete,
        "markdown": markdown,
        "plan_name": Path(plan_name).name,
    }
    path, plan_digest = write_artifact(root, "publication_plan", generic_payload)
    markdown_path, markdown_digest = write_companion(path.with_suffix(".md"), markdown)
    return {
        "status": "ok" if complete else "incomplete",
        "summary": {
            "tldr": "Prepared a local Markdown plan for manual publication.",
            "scope": [str(bundle.get("target", {}).get("url", "local"))],
            "risks": [] if complete else ["collection, inventory, or label intent incomplete"],
            "checks": [
                "schema-valid evidence",
                "content-addressed publication plan",
            ],
        },
        "artifact_path": str(path),
        "digest": plan_digest,
        "plan_path": None,
        "binding": None,
        "markdown_path": None,
        "immutable_markdown_path": str(markdown_path),
        "markdown_digest": markdown_digest,
        "companions": [],
        "external_mutations": False,
    }


RELEASE_FRESHNESS_OBJECT_FIELDS = (
    "title",
    "description",
    "draft",
    "state",
    "labels",
    "milestone",
    "assignees",
)


def release_object_projection(value: object) -> object:
    if not isinstance(value, dict):
        return value
    return {field: value.get(field) for field in RELEASE_FRESHNESS_OBJECT_FIELDS}


def release_label_catalog_projection(bundle: dict[str, Any]) -> object:
    catalog = bundle.get("label_catalog")
    if isinstance(catalog, dict):
        return catalog
    labels = bundle.get("labels")
    if isinstance(labels, dict):
        return label_catalog_component(labels)
    return catalog


def fingerprint(bundle: dict[str, Any]) -> dict[str, object]:
    if bundle.get("profile") == "release-prepare":
        return {
            "target": bundle.get("target"),
            "head_sha": bundle.get("head_sha"),
            "base_sha": bundle.get("base_sha"),
            "start_sha": bundle.get("start_sha"),
            "object": release_object_projection(bundle.get("object")),
            "label_catalog": release_label_catalog_projection(bundle),
            "merge_policy": bundle.get("merge_policy"),
            "retrieval_complete": bundle.get("retrieval_complete"),
        }
    return {
        **({"mr_project": bundle.get("project")} if bundle.get("profile") == "mr-prepare" else {}),
        "target": bundle.get("target"),
        "head_sha": bundle.get("head_sha"),
        "base_sha": bundle.get("base_sha"),
        "start_sha": bundle.get("start_sha"),
        "object": bundle.get("object"),
        "labels": bundle.get("labels"),
        "discussions": bundle.get("discussions"),
        "changed_files": bundle.get("changed_files"),
        "commits": bundle.get("commits"),
        "pipelines": bundle.get("pipelines"),
        "retrieval_complete": bundle.get("retrieval_complete"),
    }


def collect_release_freshness(target: dict[str, object]) -> dict[str, object]:
    """Re-read only the release MR fields the stable runbook consumes."""
    iid_value = target.get("iid")
    if not isinstance(iid_value, int):
        raise WorkflowError("GitLab target IID is invalid")
    hostname = str(target["hostname"])
    project_path = str(target["project_path"])
    kind = str(target["kind"])
    iid = iid_value
    project = glab_json(hostname, f"projects/{urlquote(project_path, safe='')}")
    if not isinstance(project, dict) or not isinstance(project.get("id"), int):
        raise WorkflowError("GitLab project identity is incomplete")
    project_id = project["id"]
    identity = {**target, "project_id": project_id}
    labels = paginated(hostname, f"projects/{project_id}/labels?include_ancestor_groups=true")
    object_value = glab_json(hostname, f"projects/{project_id}/{kind}/{iid}")
    if not isinstance(object_value, dict) or object_value.get("iid") not in {None, iid}:
        raise WorkflowError("GitLab target response is incomplete")
    refs: dict[str, Any] = (
        cast("dict[str, Any]", object_value["diff_refs"])
        if isinstance(object_value.get("diff_refs"), dict)
        else {}
    )
    return {
        "schema_version": ARTIFACT_VERSION,
        "profile": "release-prepare",
        "external_mutations": False,
        "target": identity,
        "object": object_value,
        "labels": labels,
        "label_catalog": label_catalog_component(labels),
        "merge_policy": project_merge_policy(project),
        "head_sha": refs.get("head_sha"),
        "base_sha": refs.get("base_sha"),
        "start_sha": refs.get("start_sha"),
        "retrieval_complete": labels.get("complete") is True,
    }


def finalize(root_value: str, pointer_name: str = "current.json") -> dict[str, object]:
    root = artifact_root(Path(root_value))
    source, baseline = evidence_from_root(root, pointer_name)
    target = baseline.get("target")
    if not isinstance(target, dict):
        raise WorkflowError("evidence target is missing")
    if target.get("kind") == "new_issue":
        return {
            "status": "not_applicable",
            "changed": [],
            "complete": baseline.get("retrieval_complete"),
            "evidence_digest": hashlib.sha256(source.read_bytes()).hexdigest(),
        }
    current = collect(target, str(baseline.get("profile", "task-triage")), persist=False)
    before, after = fingerprint(baseline), fingerprint(current)
    changed = [name for name in before if before[name] != after[name]]
    return {
        "status": "ok" if not changed and bool(current.get("retrieval_complete")) else "stale",
        "changed": changed,
        "head_sha": current.get("head_sha"),
        "complete": current.get("retrieval_complete"),
        "evidence_digest": hashlib.sha256(source.read_bytes()).hexdigest(),
    }


def resolve_release_plan(path: Path) -> Path:
    pointer_path = regular_file(path, "release publication pointer")
    pointer = read_json(pointer_path, "release publication pointer")
    pointer_digest = pointer.get("digest")
    if not is_digest(pointer_digest) or not is_digest(pointer.get("binding")):
        raise WorkflowError("release publication pointer is invalid")
    expected = pointer_path.parent / "artifacts" / "publication_plan" / f"{pointer_digest}.json"
    if pointer.get("plan_path") != str(expected):
        raise WorkflowError("release publication pointer escapes its collection")
    return expected


def plan_context(
    plan_value: str,
) -> tuple[Path, Path, dict[str, Any], str, Path, dict[str, Any], dict[str, Any] | None]:
    candidate = Path(plan_value)
    if candidate.name == "mr-publication.json":
        from .mr_publication import resolve_plan

        candidate = resolve_plan(candidate)
    elif candidate.name == "release-publication.json":
        candidate = resolve_release_plan(candidate)
    plan_path = regular_file(candidate, "publication plan")
    _, plan = artifact_payload(plan_path, "publication_plan")
    plan_digest = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    if plan_path.parent.name != "publication_plan" or plan_path.parent.parent.name != "artifacts":
        raise WorkflowError("publication plan path is outside a collection")
    root = artifact_root(plan_path.parent.parent.parent)
    expected_plan = root / "artifacts" / "publication_plan" / f"{plan_digest}.json"
    if plan_path != expected_plan:
        raise WorkflowError("publication plan is not in its content-addressed collection")
    markdown = plan.get("markdown")
    if not isinstance(markdown, str):
        raise WorkflowError("publication plan Markdown is invalid")
    markdown_path = regular_file(plan_path.with_suffix(".md"), "Markdown companion")
    if markdown_path.read_bytes() != markdown.encode():
        raise WorkflowError("Markdown companion does not match the publication plan")
    evidence_digest = plan.get("evidence_digest")
    if not is_digest(evidence_digest):
        raise WorkflowError("publication plan evidence digest is invalid")
    source = regular_file(
        root / "artifacts" / "evidence_snapshot" / f"{evidence_digest}.json",
        "evidence snapshot",
    )
    if hashlib.sha256(source.read_bytes()).hexdigest() != evidence_digest:
        raise WorkflowError("evidence snapshot does not match the publication plan")
    _, baseline = artifact_payload(source, "evidence_snapshot")
    release_inventory: dict[str, Any] | None = None
    expected_complete = baseline.get("retrieval_complete")
    label_review = plan.get("label_review")
    if label_review is not None:
        validator = (
            code_review_label_review_is_valid if "mr_content" in plan else label_review_is_valid
        )
        if not validator(label_review):
            raise WorkflowError("publication plan label review is invalid")
        expected_complete = bool(expected_complete) and label_review.get("complete") is True
    if plan.get("profile") == "mr-prepare":
        from .mr_publication import resolve_plan, validate_plan

        if "mr_content" not in plan:
            raise WorkflowError("legacy MR plan: prepare and scaffold the MR again")
        if resolve_plan(root / "mr-publication.json") != plan_path:
            raise WorkflowError("MR plan was superseded; prepare again")
        validate_plan(root, plan, baseline)
    if plan.get("profile") == "release-prepare":
        pointer = read_json(
            regular_file(root / "release-publication.json", "release publication pointer"),
            "release publication pointer",
        )
        if pointer.get("plan_path") != str(plan_path) or pointer.get("digest") != plan_digest:
            raise WorkflowError("release plan was superseded; prepare again")
        markdown_path_value = pointer.get("markdown_path")
        if not isinstance(markdown_path_value, str) or not markdown_path_value:
            raise WorkflowError("release publication pointer markdown_path is invalid")
        stable_markdown_candidate = Path(markdown_path_value)
        if stable_markdown_candidate.parent != root:
            raise WorkflowError("release publication pointer escapes its collection")
        stable_markdown = regular_file(stable_markdown_candidate, "stable release publication")
        if markdown_body(stable_markdown) != markdown.encode():
            raise WorkflowError(
                "stable release publication does not match this plan; prepare again"
            )
        inventory_digest = plan.get("inventory_digest")
        if not is_digest(inventory_digest):
            raise WorkflowError("release publication plan inventory digest is invalid")
        inventory_module = release_inventory_module()
        inventory_path = root / "artifacts" / "release_inventory" / f"{inventory_digest}.json"
        _, release_inventory, actual_inventory_digest = inventory_module.validate_inventory_binding(
            inventory_path, source
        )
        if actual_inventory_digest != inventory_digest:
            raise WorkflowError("release inventory does not match the publication plan")
        release_content = plan.get("release_content")
        if not release_content_is_valid(release_content, release_inventory):
            raise WorkflowError("release publication content does not match the inventory")
        expected_complete = bool(expected_complete) and release_inventory.get("complete") is True
        companions = plan.get("companions")
        if not companions_are_valid(companions):
            raise WorkflowError("release publication companions are invalid")
        for companion in cast("list[dict[str, str]]", companions):
            companion_path = regular_file(
                plan_path.with_name(f"{plan_digest}-{companion['name']}"),
                "release publication companion",
            )
            if (
                companion_path.read_bytes() != companion["content"].encode()
                or hashlib.sha256(companion_path.read_bytes()).hexdigest() != companion["sha256"]
            ):
                raise WorkflowError("release publication companion does not match the plan")
        requests = plan.get("requests")
        if not release_requests_are_valid(requests):
            raise WorkflowError("release publication requests are invalid")
        typed_requests = cast("list[dict[str, Any]]", requests)
        expected_requests = release_request_specs(
            root,
            baseline,
            cast("dict[str, Any]", release_content),
            release_inventory,
            cast("dict[str, Any]", label_review),
            plan["complete"],
        )
        comparable_requests = [
            {**request, "command": command_without_execution_status(request.get("command"))}
            for request in typed_requests
        ]
        comparable_expected = [
            {**request, "command": command_without_execution_status(request.get("command"))}
            for request in expected_requests
        ]
        if comparable_requests != comparable_expected:
            raise WorkflowError("release publication requests do not match the bound evidence")
        for request in typed_requests:
            for asset in request["assets"]:
                asset_path = regular_file(Path(asset["path"]), "release request asset")
                expected_asset = root / "artifacts" / "release_requests" / asset["name"]
                if (
                    asset_path != expected_asset
                    or asset_path.read_bytes() != asset["content"].encode()
                    or hashlib.sha256(asset_path.read_bytes()).hexdigest() != asset["sha256"]
                ):
                    raise WorkflowError("release request asset does not match the plan")
        actual_binding = release_binding(
            plan["evidence_digest"],
            inventory_digest,
            cast("dict[str, Any]", release_content),
            typed_requests,
        )
        if pointer.get("binding") != actual_binding:
            raise WorkflowError("release publication pointer binding is invalid")
    if (
        plan.get("profile") != baseline.get("profile")
        or plan.get("target") != baseline.get("target")
        or plan.get("complete") != expected_complete
    ):
        raise WorkflowError("publication plan does not bind its evidence identity")
    return root, plan_path, plan, plan_digest, source, baseline, release_inventory


def finalize_plan(
    plan_value: str,
    expected_binding: str | None = None,
) -> tuple[dict[str, object], Path, Path, dict[str, Any]]:
    root, _, plan, plan_digest, source, baseline, release_inventory = plan_context(plan_value)
    if expected_binding is not None:
        if not is_digest(expected_binding):
            raise WorkflowError("expected publication plan binding is invalid")
        if plan.get("profile") == "mr-prepare":
            from .mr_publication import plan_binding

            actual_binding = plan_binding(
                plan["evidence_digest"], plan["mr_content"], plan["requests"]
            )
        elif plan.get("profile") == "release-prepare":
            actual_binding = release_binding(
                plan["evidence_digest"],
                plan["inventory_digest"],
                plan["release_content"],
                plan["requests"],
            )
        else:
            raise WorkflowError("publication plan binding is not supported")
        if actual_binding != expected_binding:
            raise WorkflowError("publication plan binding is stale; prepare again")
    target = baseline.get("target")
    if not isinstance(target, dict):
        raise WorkflowError("evidence target is missing")
    if target.get("kind") == "new_issue":
        return (
            {
                "status": "not_applicable",
                "changed": [],
                "complete": baseline.get("retrieval_complete"),
                "publication_plan_digest": plan_digest,
            },
            root,
            source,
            baseline,
        )
    if baseline.get("profile") == "release-prepare":
        current = collect_release_freshness(target)
    else:
        current = collect(
            target,
            str(baseline.get("profile", "task-triage")),
            persist=False,
            locale=baseline.get("project", {}).get("locale", "en"),
        )
    before, after = fingerprint(baseline), fingerprint(current)
    changed = [name for name in before if before[name] != after[name]]
    plan_label_review = plan.get("label_review")
    complete = bool(current.get("retrieval_complete")) and (
        plan_label_review is None or plan_label_review.get("complete") is True
    )
    if release_inventory is not None:
        inventory_module = release_inventory_module()
        current_inventory = inventory_module.refresh_inventory(release_inventory, source)
        has_contributors, has_reviewers = release_people_sections(baseline)
        if inventory_module.inventory_fingerprint(
            release_inventory,
            include_contributors=has_contributors,
            include_reviewers=has_reviewers,
        ) != inventory_module.inventory_fingerprint(
            current_inventory,
            include_contributors=has_contributors,
            include_reviewers=has_reviewers,
        ):
            changed.append("release_inventory")
        complete = complete and current_inventory.get("complete") is True
    if plan.get("profile") == "mr-prepare":
        # A concurrent successful scaffold must not let an older check report readiness.
        plan_context(plan_value)
        from .mr_publication import resolve_plan

        if resolve_plan(root / "mr-publication.json").stem != plan_digest:
            raise WorkflowError("MR plan was superseded during the freshness check")
    if plan.get("profile") == "release-prepare":
        # Recheck the stable pointer after remote collection for the same reason.
        _, _, _, current_digest, _, _, _ = plan_context(plan_value)
        if current_digest != plan_digest:
            raise WorkflowError("release plan was superseded during the freshness check")
    return (
        {
            "status": "ok" if not changed and complete else "stale",
            "changed": changed,
            "head_sha": current.get("head_sha"),
            "complete": complete,
            "publication_plan_digest": plan_digest,
        },
        root,
        source,
        baseline,
    )


def release_inventory_semantics(value: dict[str, Any]) -> dict[str, Any]:
    result = {
        key: item
        for key, item in value.items()
        if key
        not in {
            "evidence_digest",
            "artifact_root",
            "prepared_at",
            "milestone_candidates",
        }
    }
    counts = result.get("counts")
    if isinstance(counts, dict):
        result["counts"] = {
            key: item for key, item in counts.items() if key != "milestone_candidates"
        }
    return result


def git_read(root: Path, *args: str, text: bool = True) -> str | bytes:
    git = shutil.which("git")
    if git is None:
        raise WorkflowError("git is unavailable")
    completed = subprocess.run(
        [git, "-C", str(root), *args], check=False, capture_output=True, text=text
    )
    if completed.returncode:
        raise WorkflowError("local Git input can no longer be read")
    return cast("str | bytes", completed.stdout)


def finalize_payload(
    result: dict[str, object], source: Path, evidence: dict[str, Any], kind: str
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        **result,
        "external_mutations": False,
        "evidence_digest": hashlib.sha256(source.read_bytes()).hexdigest(),
        "evidence_kind": kind,
        "evidence_fingerprint_digest": digest(
            fingerprint(evidence) if kind == "evidence_snapshot" else evidence
        ),
    }
    return payload


def validate_finalize_report(
    path: Path, evidence_path: Path, evidence: dict[str, Any]
) -> tuple[dict[str, Any], str]:
    document, report = artifact_payload(path, "finalize_report")
    report_digest = hashlib.sha256(regular_file(path, "finalize report").read_bytes()).hexdigest()
    evidence_digest = hashlib.sha256(
        regular_file(evidence_path, "evidence snapshot").read_bytes()
    ).hexdigest()
    if (
        report.get("status") != "ok"
        or report.get("complete") is not True
        or report.get("evidence_kind") != "evidence_snapshot"
        or report.get("evidence_digest") != evidence_digest
        or report.get("evidence_fingerprint_digest") != digest(fingerprint(evidence))
        or document.get("kind") != "finalize_report"
    ):
        raise WorkflowError("finalize report is stale, incomplete, or does not bind exact evidence")
    return report, report_digest


def run(profile: str, expected: set[str], argv: list[str] | None = None) -> int:
    parser = ContractArgumentParser(
        description="Canonical portable GET-only GitLab workflow helper"
    )
    parser.add_argument("--capabilities", action="store_true")
    subparsers = parser.add_subparsers(dest="command", parser_class=ContractArgumentParser)
    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--url", action="append")
    prepare.add_argument("--project-url")
    if profile == "mr-prepare":
        prepare.add_argument("--locale", choices=("en", "ru"), default="en")
    if profile != "release-review":
        scaffold_parser = subparsers.add_parser("scaffold")
        scaffold_parser.add_argument("--bundle", required=True)
        scaffold_parser.add_argument("--content", required=True)
    if profile == "release-prepare":
        scaffold_parser.add_argument("--inventory", required=True)
    if profile in {"release-prepare", "release-review"}:
        inventory = subparsers.add_parser("inventory")
        inventory.add_argument("--evidence", required=True)
        inventory.add_argument("--repo-root", required=True)
        inventory.add_argument("--previous-ref")
        inventory.add_argument("--workers", type=int, default=8)
    if profile == "release-prepare":
        content_template = subparsers.add_parser("content-template")
        content_template.add_argument("--bundle", required=True)
        content_template.add_argument("--inventory", required=True)
        rebind = subparsers.add_parser("rebind")
        rebind.add_argument("--plan", required=True)
    if profile not in {"mr-prepare", "release-prepare", "release-review"}:
        batch = subparsers.add_parser("scaffold-batch")
        batch.add_argument("--bundle", required=True)
        batch.add_argument("--content", required=True)
    if profile != "release-review":
        final = subparsers.add_parser("finalize")
        if profile in {"mr-prepare", "release-prepare"}:
            final.add_argument("--plan", required=True)
            final.add_argument("--expected-binding", required=profile == "release-prepare")
        else:
            final.add_argument("--artifact-root", required=True)
    try:
        args = parser.parse_args(argv)
    except WorkflowError as exc:
        return error("invalid_input", str(exc))
    if args.capabilities:
        return capabilities(profile)
    mr_locale = getattr(args, "locale", "en")
    try:
        if profile in {"mr-prepare", "release-prepare"} and args.command in {
            "scaffold",
            "finalize",
            "content-template",
            "rebind",
        }:
            if args.command in {"scaffold", "content-template"}:
                _, input_payload = artifact_payload(Path(args.bundle), "evidence_snapshot")
            else:
                input_path = Path(args.plan)
                if input_path.name == "mr-publication.json":
                    if profile != "mr-prepare":
                        raise WorkflowError("MR publication pointers require mr-prepare")
                    from .mr_publication import resolve_plan

                    input_path = resolve_plan(input_path)
                elif input_path.name == "release-publication.json":
                    if profile != "release-prepare":
                        raise WorkflowError("release publication pointers require release-prepare")
                    input_path = resolve_release_plan(input_path)
                _, input_payload = artifact_payload(input_path, "publication_plan")
            if input_payload.get("profile") != profile:
                raise WorkflowError("artifact profile does not match the invoked skill")
        if profile == "mr-prepare":
            if args.command == "scaffold":
                mr_locale = input_payload.get("project", {}).get("locale", "en")
            elif args.command == "finalize":
                mr_locale = input_payload.get("mr_content", {}).get("locale", "en")
        if args.command == "inventory":
            inventory_module = release_inventory_module()
            inventory_result = inventory_module.prepare_inventory(
                args.evidence,
                args.repo_root,
                args.previous_ref,
                args.workers,
            )
            emit(inventory_result)
            return 0 if inventory_result["status"] == "ok" else 2
        if args.command == "content-template":
            emit(release_content_template(args.bundle, args.inventory))
            return 0
        if args.command == "rebind":
            rebind_result = rebind_release_plan(args.plan)
            emit(rebind_result)
            return 0
        if args.command == "prepare":
            if bool(args.url) == bool(args.project_url):
                raise WorkflowError("provide exact --url target or --project-url, but not both")
            if args.project_url and profile != "task-prepare":
                raise WorkflowError("project creation mode is only available for task preparation")
            if profile in {"mr-prepare", "release-prepare"} and len(args.url or []) != 1:
                raise WorkflowError(f"{profile} accepts exactly one --url target")
            targets = (
                [parse_target(value, expected) for value in args.url]
                if args.url
                else [parse_project(args.project_url)]
            )
            results = []
            for target in targets:
                try:
                    bundle = collect(target, profile, locale=getattr(args, "locale", "en"))
                    item = {
                        "target": target["url"],
                        "status": "ok",
                        "artifact_path": bundle.get("preview_artifact_path"),
                        "digest": bundle.get("preview_digest"),
                        "artifact_root": bundle["artifact_root"],
                        "head_sha": bundle["head_sha"],
                        "base_sha": bundle.get("base_sha"),
                        "start_sha": bundle.get("start_sha"),
                        "complete": bundle["retrieval_complete"],
                        "components_complete": bundle["components_complete"],
                    }
                    if profile == "mr-prepare":
                        from .mr_publication import text as mr_text

                        item["presentation"] = {
                            "fallback_sections": {
                                key: mr_text(mr_locale)[key]
                                for key in (
                                    "context",
                                    "changes",
                                    "compatibility",
                                    "verification",
                                    "references",
                                )
                            }
                        }
                        if not bundle["retrieval_complete"]:
                            item["status"] = "incomplete"
                    results.append(item)
                except WorkflowError as exc:
                    print(redact(str(exc)), file=sys.stderr)
                    results.append(
                        {"target": target["url"], "status": "error", "error": redact(str(exc))}
                    )
            status = "ok" if all(item["status"] == "ok" for item in results) else "partial"
            mr_chat: dict[str, str] = {}
            if profile == "mr-prepare" and status != "ok":
                from .mr_publication import blocked_chat

                reason = str(results[0].get("error", "evidence collection is incomplete"))
                mr_chat["chat"] = blocked_chat(mr_locale, reason)
            emit(
                {
                    **mr_chat,
                    "status": status,
                    "summary": {
                        "tldr": "Completed GET-only GitLab evidence preparation.",
                        "scope": [item["target"] for item in results],
                        "risks": ["one or more targets failed"] if status != "ok" else [],
                        "checks": [
                            "exact target identity",
                            "endpoint allowlist",
                            "pagination completeness",
                            "exact SHA",
                        ],
                    },
                    "items": results,
                    "external_mutations": False,
                }
            )
            return 0 if status == "ok" else 1
        if args.command in {"scaffold", "scaffold-batch"}:
            plan_name = (
                "release-publication.md"
                if profile == "release-prepare"
                else "publication-plan.md"
                if args.command == "scaffold"
                else "batch-publication-plan.md"
            )
            scaffold_result = scaffold(
                args.bundle,
                args.content,
                plan_name,
                getattr(args, "inventory", None),
            )
            emit(scaffold_result)
            return 2 if profile == "mr-prepare" and scaffold_result["status"] != "ok" else 0
        if args.command == "finalize":
            if profile in {"mr-prepare", "release-prepare"}:
                result, root, evidence_path, bundle = finalize_plan(
                    args.plan, getattr(args, "expected_binding", None)
                )
            else:
                pointer_name = "current.json"
                result = finalize(args.artifact_root, pointer_name)
                root = artifact_root(Path(args.artifact_root))
                evidence_path, bundle = evidence_from_root(root, pointer_name)
            result = finalize_payload(result, evidence_path, bundle, "evidence_snapshot")
            path, artifact_digest = write_artifact(root, "finalize_report", result)
            response: dict[str, Any] = {
                "status": result["status"],
                "summary": {
                    "tldr": "Rechecked evidence freshness.",
                    "scope": [],
                    "risks": result.get("changed", []),
                    "checks": [
                        "exact identity",
                        "SHA",
                        "labels",
                        "discussions",
                        "diff",
                        "pipelines",
                        "completeness",
                    ],
                },
                "artifact_path": str(path),
                "digest": artifact_digest,
                "result": result,
                "external_mutations": False,
            }
            if profile == "release-prepare" and result["status"] == "stale":
                # Decision 80/B4: the stale refusal prints the one-step rebind
                # pipeline - one command rebuilds plan and inventory from the
                # recorded content in a single invocation.
                response["rebind_command"] = shlex.join(
                    [
                        sys.executable,
                        str(Path(sys.argv[0]).resolve()),
                        "rebind",
                        "--plan",
                        str(args.plan),
                    ]
                )
                response["rebind_note"] = (
                    "The plan is stale. Run the printed rebind command: one invocation collects "
                    "fresh evidence, refreshes the inventory, rebuilds the plan from the recorded "
                    "content, and finalizes - never re-run the prepare, inventory, scaffold, "
                    "finalize chain by hand."
                )
            if profile == "mr-prepare":
                from .mr_publication import freshness_chat

                response["chat"] = freshness_chat(mr_locale, result)
            emit(response)
            return 0 if result["status"] in {"ok", "not_applicable"} else 2
        return error("invalid_command", "a supported subcommand is required")
    except WorkflowError as exc:
        code = "tool_unavailable" if "unavailable" in str(exc) else "invalid_input"
        if profile == "mr-prepare":
            from .mr_publication import blocked_chat

            emit(
                {
                    "status": "error",
                    "error": {"code": code, "message": str(exc)},
                    "chat": blocked_chat(mr_locale, str(exc)),
                    "external_mutations": False,
                }
            )
            return 3 if code == "tool_unavailable" else 2
        return error(code, str(exc), 3 if code == "tool_unavailable" else 2)

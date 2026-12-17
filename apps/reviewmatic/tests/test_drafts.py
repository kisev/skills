"""Draft-note generation is one head-checked, publish-free shell block."""

from __future__ import annotations

import json
import os
import subprocess
from typing import TYPE_CHECKING, Any

import pytest

from reviewmatic import drafts
from reviewmatic.portable.portable_gitlab import contract

if TYPE_CHECKING:
    from pathlib import Path

HEAD = "a" * 40
BASE = "b" * 40
START = "c" * 40
ENDPOINT = "projects/7/merge_requests/3/draft_notes"
HEADER = (
    f"glab api --hostname gitlab.example.com --method POST {ENDPOINT} "
    "--header 'Content-Type: application/json' --input - <<'REVIEWMATIC_DRAFT'"
)
HEAD_CHECK = (
    "current_head=$(glab api --hostname gitlab.example.com projects/7/merge_requests/3 "
    "| jq -r '.sha')"
)


def payload(**overrides: object) -> dict[str, Any]:
    data: dict[str, Any] = {
        "hostname": "gitlab.example.com",
        "project_id": 7,
        "mr_iid": 3,
        "head_sha": HEAD,
        "findings": [
            {
                "old_path": "a.py",
                "new_path": "a.py",
                "new_line": 12,
                "base_sha": BASE,
                "start_sha": START,
                "body": "A positioned finding.",
            },
            {
                "old_path": "b.py",
                "new_path": "b.py",
                "old_line": 4,
                "base_sha": BASE,
                "start_sha": START,
                "body": "A deletion finding.",
            },
        ],
        "general_notes": ["A general note with an apostrophe's escape."],
        "discussion_replies": [{"discussion_id": "disc-1", "body": "A reply."}],
    }
    data.update(overrides)
    return data


def draft_calls(shell: str) -> list[tuple[str, dict[str, Any]]]:
    """Every draft command as its complete command line and its JSON document."""
    lines = shell.splitlines()
    calls: list[tuple[str, dict[str, Any]]] = []
    index = 0
    while index < len(lines):
        if lines[index].startswith("glab api --hostname gitlab.example.com --method POST"):
            document = json.loads(lines[index + 1])
            assert isinstance(document, dict)
            assert lines[index + 2] == "REVIEWMATIC_DRAFT", "the draft heredoc must close"
            calls.append((lines[index], document))
            index += 3
        else:
            index += 1
    return calls


def test_the_block_starts_with_the_head_check() -> None:
    shell = drafts.build_drafts(payload())["shell"]
    assert shell.splitlines()[0] == "set -eu"
    assert shell.splitlines()[1] == f"reviewed_head='{HEAD}'"
    # glab api has no --jq flag; the head is read through jq instead.
    assert shell.splitlines()[2] == HEAD_CHECK
    assert "--jq" not in shell
    assert "exit 1" in shell


def test_every_draft_targets_the_gitlab_draft_notes_endpoint() -> None:
    shell = drafts.build_drafts(payload())["shell"]
    calls = draft_calls(shell)
    assert len(calls) == 4
    for command, _document in calls:
        assert command == HEADER
    assert "/drafts" not in shell


def test_every_draft_names_its_text_note_and_never_body() -> None:
    shell = drafts.build_drafts(payload())["shell"]
    documents = [document for _command, document in draft_calls(shell)]
    assert all("note" in document for document in documents)
    assert all("body" not in document for document in documents)
    assert "body=" not in shell
    # glab never form-encodes its field flags: a bracketed one would not reach
    # GitLab as the nested position it describes.
    assert "--raw-field" not in shell
    assert "--field" not in shell
    assert " -f " not in shell
    assert " -F " not in shell


def test_a_positioned_draft_sends_one_position_object_with_integer_lines() -> None:
    result = drafts.build_drafts(payload())
    documents = [document for _command, document in draft_calls(result["shell"])]
    assert result["positioned"] == 2
    assert documents[0] == {
        "note": "A positioned finding.",
        "position": {
            "position_type": "text",
            "base_sha": BASE,
            "start_sha": START,
            "head_sha": HEAD,
            "old_path": "a.py",
            "new_path": "a.py",
            "new_line": 12,
        },
    }
    assert documents[1] == {
        "note": "A deletion finding.",
        "position": {
            "position_type": "text",
            "base_sha": BASE,
            "start_sha": START,
            "head_sha": HEAD,
            "old_path": "b.py",
            "new_path": "b.py",
            "old_line": 4,
        },
    }
    for document in documents[:2]:
        position = document["position"]
        assert isinstance(position, dict)
        assert "[" not in json.dumps(document)
        lines = [line for line in (position.get("old_line"), position.get("new_line")) if line]
        assert lines and all(isinstance(line, int) for line in lines)


def test_a_general_draft_is_a_bare_note_and_a_reply_names_its_discussion() -> None:
    result = drafts.build_drafts(payload())
    documents = [document for _command, document in draft_calls(result["shell"])]
    assert result["general"] == 1
    assert result["replies"] == 1
    assert result["drafts"] == 4
    assert documents[2] == {"note": "A general note with an apostrophe's escape."}
    assert documents[3] == {"note": "A reply.", "in_reply_to_discussion_id": "disc-1"}


def test_no_publish_command_exists() -> None:
    shell = drafts.build_drafts(payload())["shell"]
    assert "--method PUT" not in shell
    assert "/notes" not in shell
    assert "/publish" not in shell
    assert "publish" not in shell.lower()


def test_a_reply_falls_back_to_a_general_draft_when_unsupported() -> None:
    shell = drafts.build_drafts(payload(draft_reply_support=False))["shell"]
    documents = [document for _command, document in draft_calls(shell)]
    assert "in_reply_to_discussion_id" not in shell
    assert len(documents) == 4
    assert documents[3] == {"note": "A reply."}


@pytest.mark.parametrize(
    "override",
    [
        {"hostname": "https://evil.example.com"},
        {"project_id": "7"},
        {"mr_iid": 0},
        {"head_sha": "not-a-sha"},
        {"findings": [{"body": ""}]},
        {"findings": [{"old_path": "a.py", "new_path": "a.py", "new_line": 1, "base_sha": "x"}]},
        {
            "findings": [
                {
                    "old_path": "a.py",
                    "new_path": "a.py",
                    "base_sha": BASE,
                    "start_sha": START,
                    "body": "No line.",
                }
            ]
        },
        {
            "findings": [
                {
                    "old_path": "a.py",
                    "new_path": "a.py",
                    "new_line": "12",
                    "base_sha": BASE,
                    "start_sha": START,
                    "body": "String line.",
                }
            ]
        },
        {
            "findings": [
                {
                    "old_path": "a.py",
                    "new_path": "a.py",
                    "old_line": 0,
                    "base_sha": BASE,
                    "start_sha": START,
                    "body": "Zero line.",
                }
            ]
        },
        {"discussion_replies": [{"discussion_id": "", "body": "A reply."}]},
    ],
)
def test_invalid_input_is_rejected(override: dict[str, object]) -> None:
    with pytest.raises(contract.WorkflowError):
        drafts.build_drafts(payload(**override))


def fake_glab(bin_dir: Path, current_head: str) -> Path:
    """A glab stand-in that records its arguments and, for --input, the body it reads."""
    log = bin_dir / "calls.log"
    script = bin_dir / "glab"
    script.write_text(
        "#!/bin/sh\n"
        f"printf 'ARGS %s\\n' \"$*\" >> '{log}'\n"
        "reads_body=no\n"
        "is_post=no\n"
        'for arg in "$@"; do\n'
        '  [ "$arg" = --input ] && reads_body=yes\n'
        '  [ "$arg" = POST ] && is_post=yes\n'
        "done\n"
        f"if [ \"$reads_body\" = yes ]; then printf 'BODY ' >> '{log}'; cat >> '{log}'; fi\n"
        'if [ "$is_post" = yes ]; then echo \'{"id":1}\'; exit 0; fi\n'
        f'echo \'{{"sha":"{current_head}"}}\'\n',
        encoding="utf-8",
    )
    script.chmod(0o755)
    return log


def run_block(shell: str, bin_dir: Path) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    return subprocess.run(
        ["sh", "-c", shell], capture_output=True, text=True, check=False, env=environment
    )


def wire_bodies(log: Path) -> list[dict[str, Any]]:
    """The JSON documents glab read from stdin, in call order."""
    lines = log.read_text(encoding="utf-8").splitlines()
    return [json.loads(line.removeprefix("BODY ")) for line in lines if line.startswith("BODY ")]


def test_a_moved_head_stops_before_creating_a_draft(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = fake_glab(bin_dir, "d" * 40)
    completed = run_block(drafts.build_drafts(payload())["shell"], bin_dir)
    assert completed.returncode == 1
    assert "head moved" in completed.stderr
    assert "POST" not in log.read_text(encoding="utf-8")


def test_the_unchanged_head_creates_every_draft(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = fake_glab(bin_dir, HEAD)
    completed = run_block(drafts.build_drafts(payload())["shell"], bin_dir)
    assert completed.returncode == 0
    calls = log.read_text(encoding="utf-8")
    assert calls.count("POST") == 4
    assert calls.count(ENDPOINT) == 4
    assert wire_bodies(log) == [
        document for _command, document in draft_calls(drafts.build_drafts(payload())["shell"])
    ]


def test_fallback_start_end_lines_and_unpositioned_findings() -> None:
    base = "d" * 40
    start = "e" * 40
    result = drafts.build_drafts(
        payload(
            findings=[
                {
                    "path": "a.py",
                    "start_line": 10,
                    "end_line": 12,
                    "side": "added",
                    "base_sha": base,
                    "start_sha": start,
                    "body": "Added-line fallback.",
                },
                {
                    "path": "a.py",
                    "start_line": 4,
                    "end_line": 4,
                    "side": "removed",
                    "base_sha": base,
                    "start_sha": start,
                    "body": "Removed-line fallback.",
                },
                {
                    "path": "a.py",
                    "start_line": 99,
                    "end_line": 99,
                    "unpositioned": True,
                    "base_sha": base,
                    "start_sha": start,
                    "body": "Absent line is a general note.",
                },
            ],
            general_notes=[],
            discussion_replies=[],
        )
    )
    documents = [document for _command, document in draft_calls(result["shell"])]
    assert result["positioned"] == 2
    assert result["general"] == 1
    assert documents[0]["position"]["new_path"] == "a.py"
    assert documents[0]["position"]["new_line"] == 12
    assert "old_line" not in documents[0]["position"]
    assert documents[1]["position"]["old_path"] == "a.py"
    assert documents[1]["position"]["old_line"] == 4
    assert "new_line" not in documents[1]["position"]
    assert "position" not in documents[2]
    assert documents[2]["note"] == "Absent line is a general note."

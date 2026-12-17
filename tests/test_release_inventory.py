from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import types
from pathlib import Path
from typing import Any, cast

import pytest

from shared.references.portable_gitlab import contract as portable_contract

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "shared/references/portable_gitlab/release_inventory.py"


class WorkflowError(Exception):
    pass


@pytest.fixture
def inventory(monkeypatch: pytest.MonkeyPatch) -> Any:
    contract = types.SimpleNamespace(
        ARTIFACT_VERSION=2,
        MAX_BYTES=1_000_000,
        WorkflowError=WorkflowError,
        redact=lambda value: str(value).replace("secret", "[REDACTED]"),
        parse_semver=portable_contract.parse_semver,
    )
    runtime = types.ModuleType("portable_runtime")
    cast("Any", runtime).contract = contract
    monkeypatch.setitem(sys.modules, "portable_runtime", runtime)
    spec = importlib.util.spec_from_file_location("test_release_inventory_module", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = cast("Any", importlib.util.module_from_spec(spec))
    spec.loader.exec_module(module)
    module.portable = contract
    return module


def test_commit_details_uses_mailmap_aware_author_format(inventory: Any, tmp_path: Path) -> None:
    calls: list[tuple[str, ...]] = []

    def git_read(_root: Path, *arguments: str) -> str:
        calls.append(arguments)
        if arguments[0] == "rev-parse":
            return "abc1234\n"
        return "mapped@example.test\0Mapped Author\0Subject\0Body\0parent\n"

    inventory.portable.git_read = git_read
    result = inventory.commit_details(tmp_path, "a" * 40)

    assert result["author"] == {"email": "mapped@example.test", "name": "Mapped Author"}
    assert calls[1] == (
        "show",
        "-s",
        "--format=%aE%x00%aN%x00%s%x00%B%x00%P",
        "a" * 40,
    )


def test_first_parent_tag_skips_ineligible_tags_and_selects_nearest_stable_semver(
    inventory: Any, tmp_path: Path
) -> None:
    head = "a" * 40
    previous = "b" * 40
    older = "c" * 40
    tags = "\n".join(
        (
            f"v2.0.0-rc.1\0\0{head}",
            f"v1.9.0+build.1\0\0{head}",
            f"v0.9.0-rc.1\0\0{head}",
            f"v01.2.3\0\0{head}",
            f"v1.4.0\0{'d' * 40}\0{'e' * 40}",
            f"v1.3.0\0\0{older}",
        )
    )
    calls: list[tuple[str, ...]] = []

    def git_read(_root: Path, *arguments: str) -> str:
        calls.append(arguments)
        return (
            tags if arguments[0] == "for-each-ref" else f"{head}\n{previous}\n{'d' * 40}\n{older}\n"
        )

    inventory.portable.git_read = git_read
    assert inventory.first_parent_tag(tmp_path, head) == "v1.4.0"
    assert calls == [
        (
            "for-each-ref",
            f"--count={inventory.MAX_RELEASE_TAGS + 1}",
            "--format=%(refname:strip=2)%00%(*objectname)%00%(objectname)",
            "refs/tags/v*",
        ),
        (
            "rev-list",
            "--first-parent",
            f"--max-count={inventory.MAX_RELEASE_COMMITS + 1}",
            head,
        ),
    ]


def test_first_parent_tag_chooses_highest_stable_version_on_nearest_commit(
    inventory: Any, tmp_path: Path
) -> None:
    head = "a" * 40
    outputs = iter(
        (
            f"v1.2.3\0\0{head}\nv2.0.0\0\0{head}\n",
            f"{head}\n",
        )
    )
    inventory.portable.git_read = lambda *_args: next(outputs)
    assert inventory.first_parent_tag(tmp_path, head) == "v2.0.0"


def test_first_parent_tag_returns_none_without_eligible_tags(
    inventory: Any, tmp_path: Path
) -> None:
    head = "a" * 40

    def git_read(_root: Path, *arguments: str) -> str:
        if arguments[0] == "for-each-ref":
            return f"v1.0.0-rc.1\0\0{head}\nv1.0.0+build\0\0{head}\n"
        return f"{head}\n"

    inventory.portable.git_read = git_read
    assert inventory.first_parent_tag(tmp_path, head) is None


def test_first_parent_tag_bounds_local_tag_list(inventory: Any, tmp_path: Path) -> None:
    line = f"v1.0.0\0\0{'a' * 40}"
    inventory.portable.MAX_BYTES = 10_000_000
    inventory.portable.git_read = lambda *_args: "\n".join(
        [line] * (inventory.MAX_RELEASE_TAGS + 1)
    )
    with pytest.raises(WorkflowError, match="tag list exceeds the protective limit"):
        inventory.first_parent_tag(tmp_path, "a" * 40)


def test_first_parent_tag_bounds_first_parent_history(inventory: Any, tmp_path: Path) -> None:
    head = "a" * 40
    outputs = iter(
        (
            f"v1.0.0\0\0{'b' * 40}\n",
            "\n".join([head] * (inventory.MAX_RELEASE_COMMITS + 1)),
        )
    )
    inventory.portable.MAX_BYTES = 10_000_000
    inventory.portable.git_read = lambda *_args: next(outputs)
    with pytest.raises(WorkflowError, match="history exceeds the protective limit"):
        inventory.first_parent_tag(tmp_path, head)


def test_explicit_previous_ref_resolves_exact_peeled_local_tag(
    inventory: Any, tmp_path: Path
) -> None:
    calls: list[tuple[str, ...]] = []

    def git_read(_root: Path, *arguments: str) -> str:
        calls.append(arguments)
        return "a" * 40

    inventory.portable.git_read = git_read
    assert inventory.explicit_previous_commit(tmp_path, "v1.2.3") == "a" * 40
    assert calls == [("rev-parse", "--verify", "refs/tags/v1.2.3^{commit}")]


def test_explicit_previous_ref_rejects_same_name_branch(inventory: Any, tmp_path: Path) -> None:
    def git_read(_root: Path, *arguments: str) -> str:
        assert arguments == ("rev-parse", "--verify", "refs/tags/v1.2.3^{commit}")
        raise WorkflowError("missing tag")

    inventory.portable.git_read = git_read
    with pytest.raises(WorkflowError, match="exact local tag"):
        inventory.explicit_previous_commit(tmp_path, "v1.2.3")


def test_explicit_previous_ref_accepts_exact_full_sha(inventory: Any, tmp_path: Path) -> None:
    reference = "A" * 40
    calls: list[tuple[str, ...]] = []

    def git_read(_root: Path, *arguments: str) -> str:
        calls.append(arguments)
        return reference.lower()

    inventory.portable.git_read = git_read
    assert inventory.explicit_previous_commit(tmp_path, reference) == reference.lower()
    assert calls == [("rev-parse", "--verify", f"{reference}^{{commit}}")]


def test_explicit_previous_ref_rejects_sha_resolving_elsewhere(
    inventory: Any, tmp_path: Path
) -> None:
    inventory.portable.git_read = lambda *_args: "b" * 40
    with pytest.raises(WorkflowError, match="exact commit SHA"):
        inventory.explicit_previous_commit(tmp_path, "a" * 40)


@pytest.mark.parametrize(
    "reference",
    [
        "main",
        "a" * 39,
        "HEAD~1",
        "refs/tags/v1.2.3",
        "v1.2.3-rc.1",
        "v1.2.3+build",
    ],
)
def test_explicit_previous_ref_rejects_unsupported_revision(
    inventory: Any, tmp_path: Path, reference: str
) -> None:
    inventory.portable.git_read = lambda *_args: pytest.fail("invalid boundary must not reach Git")
    with pytest.raises(WorkflowError, match=r"stable SemVer tag.*full 40-hex"):
        inventory.explicit_previous_commit(tmp_path, reference)


def test_semver_parser_rejects_unbounded_numeric_identifiers() -> None:
    assert portable_contract.parse_semver(f"{'9' * 65}.0.0") is None


def test_participants_apply_human_approval_comment_and_author_rules(inventory: Any) -> None:
    merge_requests = [
        {
            "iid": 7,
            "author": {"username": "author", "name": "Author"},
            "approved_by": [
                {"username": "approved", "name": "Approved"},
                {"username": "robot", "bot": True},
            ],
            "notes": [
                {"id": 1, "system": False, "author": {"username": "author"}},
                {"id": 2, "system": False, "author": {"username": "reviewer"}},
                {"id": 3, "system": True, "author": {"username": "system-user"}},
                {
                    "id": 4,
                    "system": False,
                    "author": {"username": "comment-bot", "user_type": "project_bot"},
                },
            ],
        }
    ]
    assert [item["username"] for item in inventory.reviewer_candidates(merge_requests)] == [
        "approved",
        "reviewer",
    ]

    commits = [
        {
            "sha": "a",
            "parent_count": 1,
            "author": {"name": "One", "email": "42-one@users.noreply.gitlab.com"},
        },
        {
            "sha": "b",
            "parent_count": 1,
            "author": {"name": "One Again", "email": "42-one@users.noreply.gitlab.com"},
        },
        {
            "sha": "c",
            "parent_count": 2,
            "author": {"name": "Merge Author", "email": "merge@example.test"},
        },
        {
            "sha": "d",
            "parent_count": 0,
            "author": {"name": "No Account", "email": "plain@example.test"},
        },
        {
            "sha": "e",
            "parent_count": 1,
            "author": {"name": "no account", "email": "other@example.test"},
        },
    ]
    contributors = inventory.contributor_candidates(commits, merge_requests)
    assert [(item["display"], item["commit_shas"]) for item in contributors] == [
        ("@one", ["a", "b"]),
        ("no account", ["e"]),
        ("No Account", ["d"]),
    ]


def test_component_merge_request_collects_commits_for_squash_authors(
    inventory: Any,
) -> None:
    calls: list[str] = []

    def paginated(_hostname: str, path: str) -> dict[str, object]:
        calls.append(path)
        if path.endswith("/merge_requests/10/commits"):
            return {
                "items": [
                    {
                        "id": "c1",
                        "author_name": "Kirill Sevriugin",
                        "author_email": "sevryugin.kirill3@example.test",
                        "message": "feat: change\n\nCo-authored-by: Gleb <gleb@example.test>",
                    }
                ],
                "errors": [],
                "complete": True,
            }
        return {"items": [], "errors": [], "complete": True}

    def glab_json(_hostname: str, path: str) -> dict[str, object]:
        if path.endswith("/approvals"):
            return {"approved_by": []}
        return {"iid": 10, "title": "Change", "author": {"username": "author"}}

    inventory.portable.paginated = paginated
    inventory.portable.glab_json = glab_json
    iid, details, errors, _ = inventory.collect_component_merge_request(
        "gitlab.example", 19, {"iid": 10}
    )
    assert iid == 10
    assert errors == []
    assert details["collection_complete"] is True
    assert [commit["id"] for commit in details["commits"]] == ["c1"]
    assert "projects/19/merge_requests/10/commits" in calls


def test_pre_one_stable_boundary_is_accepted(inventory: Any, tmp_path: Path) -> None:
    inventory.portable.git_read = lambda *_args: "a" * 40
    assert inventory.explicit_previous_commit(tmp_path, "v0.5.3") == "a" * 40


def test_first_parent_tag_prefers_tag_on_base_over_first_parent_walk(
    inventory: Any, tmp_path: Path
) -> None:
    head = "a" * 40
    base = "b" * 40
    older = "c" * 40
    tags = "\n".join(
        (
            f"v1.4.0\0\0{base}",
            f"v1.3.0\0\0{older}",
        )
    )
    calls: list[tuple[str, ...]] = []

    def git_read(_root: Path, *arguments: str) -> str:
        calls.append(arguments)
        if arguments[0] == "for-each-ref":
            return tags
        if arguments[0] == "rev-list" and "--first-parent" not in arguments:
            return f"{head}\n{older}\n"
        return f"{head}\n{older}\n"

    inventory.portable.git_read = git_read
    assert inventory.first_parent_tag(tmp_path, head, base) == "v1.4.0"
    assert not any("--first-parent" in call for call in calls)


def test_first_parent_tag_ignores_tags_below_base(inventory: Any, tmp_path: Path) -> None:
    head = "a" * 40
    base = "b" * 40
    older = "c" * 40
    tags = f"v1.3.0\0\0{older}\n"

    def git_read(_root: Path, *arguments: str) -> str:
        if arguments[0] == "for-each-ref":
            return tags
        if arguments[0] == "rev-list" and "--first-parent" not in arguments:
            return f"{head}\n{base}\n"
        return f"{head}\n{base}\n{older}\n"

    inventory.portable.git_read = git_read
    assert inventory.first_parent_tag(tmp_path, head, base) is None
    selected, previous_sha, explicit = inventory.select_boundary(tmp_path, head, base, None)
    assert selected == base
    assert previous_sha == base
    assert explicit is False


def test_select_boundary_hint_names_base_sha_for_non_ancestor(
    inventory: Any, tmp_path: Path
) -> None:
    head = "a" * 40
    base = "b" * 40
    other = "c" * 40

    def git_read(_root: Path, *arguments: str) -> str:
        if arguments[0] == "merge-base":
            raise WorkflowError("not ancestor")
        return other

    inventory.portable.git_read = git_read
    with pytest.raises(WorkflowError, match=f"base SHA {base}") as error:
        inventory.select_boundary(tmp_path, head, base, "v1.0.0")
    assert "stable tag on the head history" in str(error.value)


def test_reviewers_include_reset_approvals_and_exclude_bot_usernames(
    inventory: Any,
) -> None:
    merge_requests = [
        {
            "iid": 7,
            "author": {"username": "author"},
            "approved_by": [],
            "notes": [
                {
                    "id": 1,
                    "system": True,
                    "author": {"username": "reset-reviewer", "name": "Reset Reviewer"},
                    "body": "approved this merge request",
                },
                {
                    "id": 2,
                    "system": False,
                    "author": {"username": "project_25138_bot_a1b2c3"},
                    "body": "pipeline bot comment",
                },
                {
                    "id": 3,
                    "system": True,
                    "author": {"username": "other-reviewer"},
                    "body": "added 1 commit",
                },
            ],
        }
    ]
    reviewers = inventory.reviewer_candidates(merge_requests)
    assert [item["username"] for item in reviewers] == ["reset-reviewer"]
    assert reviewers[0]["evidence"] == [{"kind": "approval", "merge_request_iid": 7, "reset": True}]


def test_contributors_deduplicate_by_email_and_use_local_part_handle(
    inventory: Any,
) -> None:
    merge_requests = [
        {
            "iid": 7,
            "author": {"username": "mamedov.orhan11", "name": "Orkhan Mamedov"},
            "approved_by": [],
            "notes": [],
        }
    ]
    commits = [
        {
            "sha": "a",
            "parent_count": 1,
            "author": {"name": "Orkhan Mamedov", "email": "mamedov.orhan11@example.test"},
        },
        {
            "sha": "b",
            "parent_count": 1,
            "author": {"name": "M. Orkhan", "email": "mamedov.orhan11@example.test"},
        },
        {
            "sha": "c",
            "parent_count": 1,
            "author": {"name": "Viachaslau Vegero", "email": "vegero.v@example.test"},
        },
        {
            "sha": "d",
            "parent_count": 1,
            "author": {"name": "vegero.v", "email": "vegero.v@example.test"},
        },
    ]
    contributors = inventory.contributor_candidates(commits, merge_requests)
    assert [(item["display"], item["commit_shas"]) for item in contributors] == [
        ("@mamedov.orhan11", ["a", "b"]),
        ("Viachaslau Vegero", ["c", "d"]),
    ]
    assert contributors[0]["username_evidence"] == "gitlab_user_email"


def test_contributors_include_squash_mr_commits_and_coauthors(inventory: Any) -> None:
    merge_requests = [
        {
            "iid": 10,
            "author": {"username": "pushkin.maksim2", "name": "Max Pushkin"},
            "approved_by": [
                {"username": "korolev.gleb2", "name": "Gleb Korolev"},
            ],
            "notes": [],
            "commits": [
                {
                    "id": "c1",
                    "parent_ids": ["p1"],
                    "author_name": "Kirill Sevriugin",
                    "author_email": "sevryugin.kirill3@example.test",
                    "message": "feat: change\n\nCo-authored-by: Gleb <korolev.gleb2@example.test>",
                },
                {
                    "id": "c2",
                    "parent_ids": ["p1", "p2"],
                    "author_name": "Merge Bot",
                    "author_email": "bot@example.test",
                    "message": "merge",
                },
                {
                    "id": "squash",
                    "parent_ids": ["p1"],
                    "author_name": "Max Pushkin",
                    "author_email": "pushkin.maksim2@example.test",
                    "message": "feat: squash",
                },
            ],
        }
    ]
    commits = [
        {
            "sha": "squash",
            "parent_count": 1,
            "author": {"name": "Max Pushkin", "email": "pushkin.maksim2@example.test"},
        }
    ]
    contributors = inventory.contributor_candidates(commits, merge_requests)
    assert [(item["display"], item["commit_shas"]) for item in contributors] == [
        ("@korolev.gleb2", ["c1"]),
        ("@pushkin.maksim2", ["squash"]),
        ("Kirill Sevriugin", ["c1"]),
    ]
    all_shas = [sha for item in contributors for sha in item["commit_shas"]]
    assert all_shas.count("squash") == 1
    assert sorted(all_shas) == ["c1", "c1", "squash"]


def test_notes_are_deduplicated_by_stable_id(inventory: Any) -> None:
    first = {"id": 3, "body": "discussion copy"}
    second = {"id": 3, "body": "standalone copy"}
    notes, errors = inventory.normalize_notes([first, second, {"id": 2}], 9)
    assert errors == []
    assert notes == [{"id": 2}, first]


def test_milestones_are_deduplicated_with_sorted_provenance(inventory: Any) -> None:
    milestone = {"id": 5, "iid": 2, "title": "Release", "state": "active"}
    candidates, errors = inventory.milestone_candidates(
        {"milestone": milestone},
        [{"iid": 11, "milestone": dict(milestone)}],
        [dict(milestone), {"id": 7, "title": "Later", "state": "active"}],
    )
    assert errors == []
    assert [item["id"] for item in candidates] == [5, 7]
    assert candidates[0]["provenance"] == [
        {"source": "component_merge_request", "merge_request_iid": 11},
        {"source": "project_milestone"},
        {"source": "release_merge_request"},
    ]


def test_work_items_stay_same_project_and_expand_only_one_link_level(inventory: Any) -> None:
    calls: list[str] = []

    def paginated(_hostname: str, path: str) -> dict[str, object]:
        calls.append(path)
        if path.endswith("issues/1/links"):
            return {"items": [{"iid": 2}], "errors": [], "complete": True}
        if path.endswith("issues/3/links"):
            return {"items": [], "errors": [], "complete": True}
        raise AssertionError(f"unexpected pagination call: {path}")

    def glab_json(_hostname: str, path: str) -> dict[str, object]:
        iid = int(path.rsplit("/", 1)[1])
        return {"iid": iid, "title": f"Issue {iid}"}

    inventory.portable.paginated = paginated
    inventory.portable.glab_json = glab_json
    candidates, errors, complete = inventory.collect_work_items(
        "gitlab.example",
        19,
        "group/project",
        {"iid": 7, "title": "Release", "description": "Also closes #3", "closes_issues": []},
        [
            {
                "iid": 8,
                "title": "Closes #1 and other/project#99",
                "description": "See https://other.example/group/project/-/issues/98",
                "closes_issues": [],
            }
        ],
        [],
        2,
    )
    assert complete is True
    assert errors == []
    assert [item["iid"] for item in candidates] == [1, 2, 3]
    assert calls == ["projects/19/issues/1/links", "projects/19/issues/3/links"]
    assert candidates[1]["provenance"] == [
        {
            "source": "issue_link",
            "source_project_id": 19,
            "source_iid": 1,
            "depth": 1,
        }
    ]


def test_tracker_key_candidates_search_issues_and_skip_external_links(
    inventory: Any,
) -> None:
    calls: list[str] = []

    def paginated(_hostname: str, path: str) -> dict[str, object]:
        calls.append(path)
        if path.startswith("search?scope=issues&search=CCRD-875"):
            return {
                "items": [
                    {
                        "iid": 51,
                        "project_id": 50,
                        "title": "[CCRD-875] Multi-environments",
                        "description": "Tracks the key in its own text.",
                    },
                    {
                        "iid": 9,
                        "project_id": 19,
                        "title": "Unrelated issue",
                        "description": "Mentions the key only in a note.",
                    },
                ],
                "errors": [],
                "complete": True,
            }
        if path.endswith("issues/3/links"):
            return {"items": [], "errors": [], "complete": True}
        raise AssertionError(f"unexpected pagination call: {path}")

    def glab_json(_hostname: str, path: str) -> dict[str, object]:
        if "/projects/50/issues/51" in path or path == "projects/50/issues/51":
            return {"iid": 51, "title": "[CCRD-875] Multi-environments"}
        iid = int(path.rsplit("/", 1)[1])
        return {"iid": iid, "title": f"Issue {iid}"}

    inventory.portable.paginated = paginated
    inventory.portable.glab_json = glab_json
    candidates, errors, complete = inventory.collect_work_items(
        "gitlab.example",
        19,
        "group/project",
        {
            "iid": 7,
            "title": "[CCRD-875] Release",
            "description": "Also mentions #3",
            "closes_issues": [],
        },
        [],
        [
            {
                "sha": "a",
                "subject": "feat: [CCRD-875] change",
                "body": "",
                "parent_count": 1,
                "author": {"name": "Author", "email": "author@example.test"},
            }
        ],
        2,
    )
    assert complete is True
    assert errors == []
    assert [(item["project_id"], item["iid"]) for item in candidates] == [(19, 3), (50, 51)]
    assert calls == [
        "search?scope=issues&search=CCRD-875",
        "projects/19/issues/3/links",
    ]
    tracker = next(item for item in candidates if item["iid"] == 51)
    assert {source["source"] for source in tracker["provenance"]} == {"tracker_key"}
    assert {source["key"] for source in tracker["provenance"]} == {"CCRD-875"}


def test_tracker_key_search_failure_is_a_work_item_gap(inventory: Any) -> None:
    def paginated(_hostname: str, path: str) -> dict[str, object]:
        if path.startswith("search?"):
            return {"items": [], "errors": ["search failed"], "complete": False}
        raise AssertionError(f"unexpected pagination call: {path}")

    inventory.portable.paginated = paginated
    inventory.portable.glab_json = lambda *_args: {"iid": 1}
    candidates, errors, complete = inventory.collect_work_items(
        "gitlab.example",
        19,
        "group/project",
        {"iid": 7, "title": "[CCRD-875] Release", "description": "", "closes_issues": []},
        [],
        [],
        1,
    )
    assert candidates == []
    assert complete is False
    assert errors == [
        {
            "scope": "tracker_key_search_api",
            "key": "CCRD-875",
            "message": "search failed",
        }
    ]
    assert inventory.gap_field("tracker_key_search_api") == "work_item_candidates"
    assert portable_contract.allowed_endpoint("search?scope=issues&search=CCRD-875")
    assert not portable_contract.allowed_endpoint("search?scope=projects&search=CCRD-875")


def test_failed_required_collection_is_redacted_and_incomplete(inventory: Any) -> None:
    def paginated(_hostname: str, _path: str) -> dict[str, object]:
        return {"items": [], "errors": ["request secret failed"], "complete": False}

    inventory.portable.paginated = paginated
    inventory.portable.glab_json = lambda *_args: {"iid": 1}
    candidates, errors, complete = inventory.collect_work_items(
        "gitlab.example",
        19,
        "group/project",
        {"iid": 7, "title": "Release", "description": "", "closes_issues": []},
        [],
        [
            {
                "sha": "a",
                "subject": "Fix #1",
                "body": "",
                "parent_count": 1,
                "author": {"name": "Author", "email": "author@example.test"},
            }
        ],
        1,
    )

    assert candidates == [
        {
            "project_id": 19,
            "iid": 1,
            "details": {"iid": 1},
            "provenance": [{"source": "commit_message", "commit_sha": "a"}],
        }
    ]
    assert complete is False
    assert errors == [
        {
            "scope": "work_item_links_api",
            "project_id": 19,
            "iid": 1,
            "message": "request [REDACTED] failed",
        }
    ]


def test_work_item_gap_preserves_commit_conclusions(inventory: Any) -> None:
    gaps = inventory.inventory_gaps(
        [{"scope": "work_item_links_api", "iid": 1, "message": "request secret failed"}],
        {
            "component_merge_requests": True,
            "project_milestones": True,
            "work_items": False,
        },
        [],
    )

    assert gaps == [
        {
            "field": "work_item_candidates",
            "reason": "request [REDACTED] failed",
            "affects": ["work_item_candidates"],
        }
    ]


def test_unsupported_label_intent_is_preserved_without_a_delta() -> None:
    intent = {
        "change_type": "release",
        "workflow_state": None,
        "urgency": None,
        "impact": None,
        "compatibility": "major",
        "origin": None,
    }
    bundle = {
        "labels": {
            "items": [
                {
                    "name": "kind::release",
                    "description": "semantic-role: change_type; semantic-value: release",
                },
                {
                    "name": "semver::minor",
                    "description": "semantic-role: compatibility; semantic-value: minor",
                },
            ],
            "complete": True,
        },
        "object": {"labels": []},
    }

    review = portable_contract.review_labels(bundle, intent)

    assert review["add"] == ["kind::release"]
    assert set(review["add"]).issubset({"kind::release", "semver::minor"})
    assert review["remove"] == []
    assert review["complete"] is True
    compatibility = next(item for item in review["decisions"] if item["role"] == "compatibility")
    assert compatibility["desired_label"] is None
    assert compatibility["action"] == "unsupported"


def test_label_catalog_exposes_semantic_roles_and_values() -> None:
    catalog = portable_contract.label_catalog_component(
        {
            "items": [
                {
                    "name": "kind::release",
                    "description": "semantic-role: change_type; semantic-value: release",
                },
                {"name": "unstructured"},
            ],
            "complete": True,
        }
    )

    assert catalog == {
        "items": [
            {
                "name": "kind::release",
                "description": "semantic-role: change_type; semantic-value: release",
                "semantic_role": "change_type",
                "semantic_value": "release",
            },
            {
                "name": "unstructured",
                "description": None,
                "semantic_role": None,
                "semantic_value": None,
            },
        ],
        "complete": True,
    }


def test_merge_policy_reports_enabled_disabled_and_unavailable() -> None:
    assert portable_contract.project_merge_policy(
        {"only_allow_merge_if_all_discussions_are_resolved": True}
    ) == {"all_threads_resolved": True, "complete": True, "reason": None}
    assert portable_contract.project_merge_policy(
        {"only_allow_merge_if_all_discussions_are_resolved": False}
    ) == {"all_threads_resolved": False, "complete": True, "reason": None}
    unavailable = portable_contract.project_merge_policy({})
    assert unavailable["all_threads_resolved"] is None
    assert unavailable["complete"] is False
    assert unavailable["reason"]
    assert portable_contract.evidence_gaps(
        {
            "components_complete": {"labels": True},
            "merge_policy": unavailable,
        }
    ) == [
        {
            "field": "merge_policy",
            "reason": str(unavailable["reason"]),
            "affects": ["merge-thread policy"],
        }
    ]


def _git(repository: Path, *arguments: str) -> str:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(
        {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_AUTHOR_NAME": "Example Developer",
            "GIT_AUTHOR_EMAIL": "developer@example.invalid",
            "GIT_COMMITTER_NAME": "Example Developer",
            "GIT_COMMITTER_EMAIL": "developer@example.invalid",
        }
    )
    return subprocess.check_output(
        ["git", *arguments], cwd=repository, env=environment, text=True
    ).strip()


def test_empty_merge_leaves_inventory_but_revert_stays(inventory: Any, tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    _git(repository, "init", "-q")
    _git(repository, "config", "commit.gpgsign", "false")
    _git(repository, "config", "tag.gpgsign", "false")
    (repository / "file.txt").write_text("base\n", encoding="utf-8")
    _git(repository, "add", "file.txt")
    _git(repository, "commit", "-qm", "base")
    _git(repository, "tag", "v0.5.0")
    base = _git(repository, "rev-parse", "HEAD")
    _git(repository, "checkout", "-qb", "side")
    (repository / "side.txt").write_text("side\n", encoding="utf-8")
    _git(repository, "add", "side.txt")
    _git(repository, "commit", "-qm", "side change")
    _git(repository, "checkout", "-q", "-")
    (repository / "file.txt").write_text("base\nmain\n", encoding="utf-8")
    _git(repository, "commit", "-qam", "main change")
    _git(repository, "merge", "--no-ff", "-s", "ours", "side", "-m", "merge empty side")
    merge_sha = _git(repository, "rev-parse", "HEAD")
    (repository / "file.txt").write_text("base\n", encoding="utf-8")
    _git(repository, "commit", "-qam", "revert main change")
    revert_sha = _git(repository, "rev-parse", "HEAD")

    def git_read(root: Path, *arguments: str) -> str:
        try:
            return cast("str", portable_contract.git_read(root, *arguments))
        except portable_contract.WorkflowError as exc:
            raise WorkflowError(str(exc)) from exc

    inventory.portable.git_read = git_read
    inventory.portable.paginated = lambda *_args, **_kwargs: {
        "items": [],
        "errors": [],
        "complete": True,
        "pages": 0,
        "truncated": False,
    }
    inventory.portable.glab_json = lambda *_args: {
        "name": "v0.5.0",
        "created_at": "2026-01-01T00:00:00Z",
        "commit": {"created_at": "2026-01-01T00:00:00Z"},
    }

    component_requests: list[int] = []

    def commit_associations(
        _hostname: str, _project_id: int, _branch: str, sha: str
    ) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], bool]:
        if sha == merge_sha:
            return sha, [{"iid": 17, "state": "merged"}], [], True
        return sha, [], [], True

    def collect_component(
        _hostname: str, _project_id: int, fallback: dict[str, Any]
    ) -> tuple[int, dict[str, Any], list[dict[str, Any]], bool]:
        iid = int(fallback["iid"])
        component_requests.append(iid)
        return (
            iid,
            {
                "iid": iid,
                "author": {"username": "developer"},
                "approved_by": [],
                "notes": [],
                "discussions": [],
                "closes_issues": [],
                "collection_complete": True,
            },
            [],
            True,
        )

    inventory.commit_associations = commit_associations
    inventory.collect_component_merge_request = collect_component
    evidence = {
        "profile": "release-prepare",
        "retrieval_complete": True,
        "project": {
            "id": 19,
            "hostname": "gitlab.example",
            "path_with_namespace": "group/project",
        },
        "object": {
            "iid": 7,
            "title": "Release",
            "description": "",
            "source_branch": "dev",
            "milestone": None,
            "closes_issues": [],
        },
        "target": {"url": "https://gitlab.example/group/project/-/merge_requests/7"},
        "head_sha": revert_sha,
        "base_sha": base,
        "artifact_root": str(tmp_path / "root"),
        "gaps": [],
    }
    result = inventory.collect_inventory(evidence, "a" * 64, str(repository), None, 1)
    assert result["previous_ref"] == "v0.5.0"
    assert result["merge_requests"] == []
    assert component_requests == []
    assert any(
        warning["scope"] == "empty_merge" and warning["sha"] == merge_sha
        for warning in result["warnings"]
    )
    short_merge = _git(repository, "rev-parse", "--short=7", merge_sha)
    assert any(short_merge in warning["message"] for warning in result["warnings"])
    assert [commit["sha"] for commit in result["commits"]][-1] == revert_sha
    assert any(
        commit["sha"] == revert_sha and commit["empty_merge"] is False
        for commit in result["commits"]
    )


def test_evidence_context_accepts_both_release_profiles(inventory: Any, tmp_path: Path) -> None:
    source = tmp_path / "artifacts" / "evidence_snapshot" / "a.json"
    source.parent.mkdir(parents=True)
    source.write_text("{}\n", encoding="utf-8")
    digest = inventory.hashlib.sha256(source.read_bytes()).hexdigest()
    expected = source.with_name(f"{digest}.json")
    source.rename(expected)

    def artifact_payload(_path: Path, _kind: str) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, {"profile": profile, "artifact_root": str(tmp_path)}

    inventory.portable.regular_file = lambda path, _label: path
    inventory.portable.artifact_payload = artifact_payload
    inventory.portable.artifact_root = lambda _path: tmp_path

    for profile in ("release-prepare", "release-review"):
        assert inventory.evidence_context(expected)[1]["profile"] == profile

    profile = "mr-prepare"
    with pytest.raises(WorkflowError, match="release evidence"):
        inventory.evidence_context(expected)

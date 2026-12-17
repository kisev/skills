"""Render bounded, manual-only GitLab task plans from agent-assessed evidence."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from .contract import Parser, WorkflowError, atomic_write, digest, emit, output_path

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ..state_artifacts import versioned_markdown, xdg_state_home
else:
    try:
        from ..state_artifacts import versioned_markdown, xdg_state_home
    except ImportError:
        from .state_artifacts import versioned_markdown, xdg_state_home

CHECKS = {"target", "templates", "metadata", "duplicates", "semantics"}
GRAPHQL_ENDPOINT = "graphql"
WORK_ITEM_GID = re.compile(r"gid://gitlab/WorkItem/[1-9][0-9]*")
WORK_ITEM_TYPE_GID = re.compile(r"gid://gitlab/WorkItems::Type/[1-9][0-9]*")
TEXT = {
    "en": {
        "title": "Runbook",
        "manual": "Review the tasks below. Ask for this runbook to be updated in this or a new session. Run the commands manually one at a time; creation commands are not idempotent - check GitLab before retrying.",
        "count": "Tasks: {count}.",
        "ready": "Ready to create",
        "blocked": "Publication blocked",
        "existing": "Already exists: creation omitted",
        "existing_ref": "Existing item",
        "project": "Project",
        "labels": "Labels",
        "milestone": "Milestone",
        "assignees": "Assignees",
        "confidential": "Confidential",
        "yes": "yes",
        "note": "Note",
        "links": "Dependencies",
        "deferred": "Deferred: obtain and verify both real issue IIDs, then regenerate the runbook. Do not repeat creation commands.",
        "unsupported": "Deferred: this relationship needs a verified API supported by the target instance.",
        "deferred_gid": "Deferred: record the observed work item ID of both items, then regenerate the runbook.",
        "deferred_parent": "Deferred: create the parent item first, record its observed work item ID, then regenerate the runbook.",
        "deferred_close": "Deferred: record the observed work item ID of this item, then regenerate the runbook to close it.",
        "unresolved": "Destination is unresolved; select and verify the GitLab namespace.",
        "blocked_by": "Blockers",
        "command": "Command",
        "graphql_note": "GitLab GraphQL answers HTTP 200 with an errors field: inspect it before retrying.",
        "check_target": "Destination",
        "check_templates": "Template",
        "check_metadata": "Metadata",
        "check_duplicates": "Existing work",
        "check_semantics": "Task meaning and verification",
    },
    "ru": {
        "title": "Runbook",
        "manual": "Проверь задачи ниже. Обновить runbook можно в этой или новой сессии. Команды выполняй вручную по одной; команды создания не идемпотентны - перед повтором проверь GitLab.",
        "count": "Задач: {count}.",
        "ready": "Готово к созданию",
        "blocked": "Публикация заблокирована",
        "existing": "Задача уже существует: создание не требуется",
        "existing_ref": "Существующая задача",
        "project": "Проект",
        "labels": "Метки",
        "milestone": "Milestone",
        "assignees": "Ответственные",
        "confidential": "Конфиденциально",
        "yes": "да",
        "note": "Примечание",
        "links": "Зависимости",
        "deferred": "Отложено: получи и проверь реальные IID обеих задач, затем обнови runbook. Не повторяй команды создания.",
        "unsupported": "Отложено: для этой связи нужно проверить API, поддерживаемое целевой инсталляцией.",
        "deferred_gid": "Отложено: зафиксируй наблюдаемые work item ID обеих задач, затем обнови runbook.",
        "deferred_parent": "Отложено: сначала создай родительскую задачу, зафиксируй её наблюдаемый work item ID, затем обнови runbook.",
        "deferred_close": "Отложено: зафиксируй наблюдаемый IID или work item ID этой задачи, затем обнови runbook для закрытия.",
        "unresolved": "Проект не выбран: укажи и проверь проект или группу GitLab.",
        "blocked_by": "Что мешает",
        "command": "Команда",
        "graphql_note": "GitLab GraphQL отвечает HTTP 200 с полем errors: проверь его перед повтором.",
        "check_target": "Место публикации и API",
        "check_templates": "Шаблон",
        "check_metadata": "Метаданные",
        "check_duplicates": "Существующие задачи",
        "check_semantics": "Смысл задачи и проверка результата",
    },
}

CREATE_ISSUE = """mutation CreateIssue($input: CreateIssueInput!) {
  createIssue(input: $input) {
    issue {
      iid
      webUrl
    }
    errors
  }
}"""

CREATE_EPIC = """mutation CreateEpic($input: CreateEpicInput!) {
  createEpic(input: $input) {
    epic {
      iid
      webUrl
    }
    errors
  }
}"""

UPDATE_ISSUE = """mutation UpdateIssue($input: UpdateIssueInput!) {
  updateIssue(input: $input) {
    issue {
      iid
    }
    errors
  }
}"""

CREATE_WORK_ITEM = """mutation WorkItemCreate($input: WorkItemCreateInput!) {
  workItemCreate(input: $input) {
    workItem {
      id
      iid
      webUrl
    }
    errors
  }
}"""

UPDATE_WORK_ITEM = """mutation WorkItemUpdate($input: WorkItemUpdateInput!) {
  workItemUpdate(input: $input) {
    workItem {
      id
      state
    }
    errors
  }
}"""

ADD_LINKED_ITEMS = """mutation WorkItemAddLinkedItems($input: WorkItemAddLinkedItemsInput!) {
  workItemAddLinkedItems(input: $input) {
    workItem {
      iid
    }
    errors
  }
}"""


def fields(value: object, keys: set[str], name: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise WorkflowError(f"{name}: expected fields {', '.join(sorted(keys))}")
    return value


def text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and "\x00" not in value


def positive(value: object) -> bool:
    return type(value) is int and value > 0


def validate_target(value: object) -> None:
    if value is None:
        return
    target = fields(value, {"kind", "id", "url"}, "target")
    if target["kind"] not in ("project", "group") or not positive(target["id"]):
        raise WorkflowError("target requires an observed project/group ID")
    if not text(target["url"]):
        raise WorkflowError("target requires an exact HTTPS namespace URL")
    url = urlsplit(target["url"])
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
        or not re.fullmatch(r"[A-Za-z0-9.:-]+", url.netloc)
        or not re.fullmatch(r"/[A-Za-z0-9_.\-/]+", url.path)
        or any(part in {".", "..", "-"} for part in url.path.split("/"))
        or (target["kind"] == "group") != url.path.startswith("/groups/")
    ):
        raise WorkflowError("target must be an exact HTTPS project or /groups/ namespace URL")


def validate_metadata(metadata: object, item_type: str, version: int) -> None:
    if not isinstance(metadata, dict) or set(metadata) - {
        "labels",
        "label_ids",
        "assignee_ids",
        "assignee_usernames",
        "milestone_id",
        "milestone_title",
        "confidential",
    }:
        raise WorkflowError("unsupported metadata")
    if item_type == "epic" and set(metadata) - {"labels", "label_ids", "confidential"}:
        raise WorkflowError("epic metadata supports only labels and confidentiality")
    if "labels" in metadata and (
        not isinstance(metadata["labels"], list)
        or not all(text(label) and "," not in label for label in metadata["labels"])
    ):
        raise WorkflowError("labels must be observed names without commas")
    if "label_ids" in metadata and (
        not isinstance(metadata["label_ids"], list)
        or not all(positive(identifier) for identifier in metadata["label_ids"])
    ):
        raise WorkflowError("label_ids must be observed numeric IDs")
    if version == 2 and "label_ids" in metadata:
        raise WorkflowError("label_ids requires publication version 3")
    if version == 3:
        if ("labels" in metadata) != ("label_ids" in metadata):
            raise WorkflowError("labels and label_ids must be supplied together")
        if "labels" in metadata and len(metadata["labels"]) != len(metadata["label_ids"]):
            raise WorkflowError("labels and label_ids must describe the same labels")
    if "assignee_ids" in metadata and (
        not isinstance(metadata["assignee_ids"], list)
        or not all(positive(identifier) for identifier in metadata["assignee_ids"])
    ):
        raise WorkflowError("assignees must be observed numeric IDs")
    if "assignee_usernames" in metadata and (
        not isinstance(metadata["assignee_usernames"], list)
        or not all(
            text(username) and "," not in username for username in metadata["assignee_usernames"]
        )
    ):
        raise WorkflowError("assignee_usernames must be observed usernames without commas")
    if "milestone_id" in metadata and not positive(metadata["milestone_id"]):
        raise WorkflowError("milestone_id must be an observed numeric ID")
    if "milestone_title" in metadata and not text(metadata["milestone_title"]):
        raise WorkflowError("milestone_title must be observed milestone title text")
    if "confidential" in metadata and type(metadata["confidential"]) is not bool:
        raise WorkflowError("confidential must be boolean")


def validate(value: object) -> dict[str, Any]:
    plan = fields(
        value,
        {"version", "plan_key", "locale", "batch_agreement", "items", "links"},
        "plan",
    )
    version = plan["version"]
    if version not in (2, 3) or plan["locale"] not in TEXT:
        raise WorkflowError("unsupported publication version or locale")
    if not isinstance(plan["plan_key"], str) or not re.fullmatch(
        r"[a-z][a-z0-9-]{0,63}", plan["plan_key"]
    ):
        raise WorkflowError("plan_key must be a safe lowercase identifier")
    items = plan["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise WorkflowError("plan requires 1 to 50 items")
    if not isinstance(plan["batch_agreement"], str) or (
        len(items) > 1 and not text(plan["batch_agreement"])
    ):
        raise WorkflowError("multiple items require the user's batch agreement")
    base_fields = {
        "key",
        "title",
        "description",
        "target",
        "type",
        "metadata",
        "checks",
        "existing_iid",
    }
    item_fields = base_fields | {"work_item_id"}
    if version == 3:
        item_fields = item_fields | {"parent", "initial_state", "work_item_type_id"}
    types = {"issue", "epic"} if version == 2 else {"issue", "task", "epic"}
    ids: set[str] = set()
    parsed: list[dict[str, Any]] = []
    for raw in items:
        if not isinstance(raw, dict) or (
            set(raw) != item_fields and not (version == 2 and set(raw) == base_fields)
        ):
            raise WorkflowError(
                f"item: expected fields {', '.join(sorted(item_fields))} for version {version}"
            )
        item = raw
        key = item["key"]
        if isinstance(key, str) and (key == "task-publication" or re.fullmatch(r"link-\d+", key)):
            raise WorkflowError("item key conflicts with a reserved artifact name")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", key) or key in ids:
            raise WorkflowError("item keys must be unique safe identifiers")
        ids.add(key)
        if not text(item["title"]) or any(c in item["title"] for c in "\r\n"):
            raise WorkflowError("item title must be one nonempty line")
        if not text(item["description"]) or item["type"] not in types:
            raise WorkflowError(f"item requires a description and one of {sorted(types)} type")
        validate_target(item["target"])
        target = item["target"]
        if target is not None and (item["type"] != "epic") != (target["kind"] == "project"):
            raise WorkflowError("issues and tasks require projects; epics require groups")
        if item["existing_iid"] is not None and not positive(item["existing_iid"]):
            raise WorkflowError("existing_iid must be an observed positive IID or null")
        if item.get("work_item_id") is not None and (
            not isinstance(item["work_item_id"], str)
            or WORK_ITEM_GID.fullmatch(item["work_item_id"]) is None
        ):
            raise WorkflowError(
                "work_item_id must be an observed gid://gitlab/WorkItem/<id> or null"
            )
        if version == 3:
            if item["initial_state"] not in ("open", "closed"):
                raise WorkflowError("initial_state must be open or closed")
            if item["work_item_type_id"] is not None and (
                not isinstance(item["work_item_type_id"], str)
                or WORK_ITEM_TYPE_GID.fullmatch(item["work_item_type_id"]) is None
            ):
                raise WorkflowError(
                    "work_item_type_id must be an observed gid://gitlab/WorkItems::Type/<id> or null"
                )
        checks = fields(item["checks"], CHECKS, "checks")
        for raw_check in checks.values():
            checked = fields(raw_check, {"status", "detail"}, "check")
            if checked["status"] not in ("verified", "blocked") or not text(checked["detail"]):
                raise WorkflowError("checks require verified/blocked status and evidence detail")
        validate_metadata(item["metadata"], item["type"], version)
        if (
            version == 2
            and item["type"] == "issue"
            and item["target"] is not None
            and all(check["status"] == "verified" for check in checks.values())
            and "milestone_id" not in item["metadata"]
        ):
            raise WorkflowError("a ready version 2 issue requires an observed milestone_id")
        if (
            version == 3
            and item["target"] is not None
            and item["existing_iid"] is None
            and item["work_item_type_id"] is None
            and all(check["status"] == "verified" for check in checks.values())
        ):
            raise WorkflowError("a ready version 3 creation requires an observed work_item_type_id")
        parsed.append(item)
    parents: dict[str, str] = {}
    for item in parsed:
        parent = item.get("parent")
        if parent is None:
            continue
        if not isinstance(parent, str) or parent == item["key"] or parent not in ids:
            raise WorkflowError("parent must reference another item key in this plan")
        if item["type"] != "task":
            raise WorkflowError("parent is supported only for task items")
        parent_item = next(candidate for candidate in parsed if candidate["key"] == parent)
        if parent_item["type"] not in ("issue", "task"):
            raise WorkflowError("parent must be an issue or task item")
        if (
            item["target"] is not None
            and parent_item["target"] is not None
            and urlsplit(item["target"]["url"]).netloc
            != urlsplit(parent_item["target"]["url"]).netloc
        ):
            raise WorkflowError("parent and child must target one GitLab host")
        parents[item["key"]] = parent
    if not isinstance(plan["links"], list):
        raise WorkflowError("links must be a list")
    edges: dict[str, list[str]] = {key: [] for key in ids}
    seen: set[tuple[str, str]] = set()
    for key, parent in parents.items():
        edges[parent].append(key)
    for raw in plan["links"]:
        link = fields(raw, {"source", "target", "rationale", "verified"}, "link")
        source, target = link["source"], link["target"]
        if not isinstance(source, str) or not isinstance(target, str):
            raise WorkflowError("link references must be item keys")
        if source not in ids or target not in ids or source == target or (source, target) in seen:
            raise WorkflowError("link references must exist and be distinct and unique")
        if not text(link["rationale"]) or type(link["verified"]) is not bool:
            raise WorkflowError("link requires a rationale and verification status")
        seen.add((source, target))
        edges[source].append(target)
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(key: str) -> None:
        if key in visiting:
            raise WorkflowError("dependency cycle")
        if key in visited:
            return
        visiting.add(key)
        for target in edges[key]:
            visit(target)
        visiting.remove(key)
        visited.add(key)

    for key in ids:
        visit(key)
    return plan


def ready(item: dict[str, Any]) -> bool:
    return item["target"] is not None and all(
        check["status"] == "verified" for check in item["checks"].values()
    )


def user_gid(identifier: int) -> str:
    return f"gid://gitlab/User/{identifier}"


def milestone_gid(identifier: int) -> str:
    return f"gid://gitlab/Milestone/{identifier}"


def label_gid(identifier: int) -> str:
    return f"gid://gitlab/Label/{identifier}"


def namespace_path(target: dict[str, Any]) -> str:
    path = urlsplit(target["url"]).path
    if target["kind"] == "group":
        path = path.removeprefix("/groups")
    return str(path.lstrip("/"))


ISSUE_TYPE_GID = "gid://gitlab/WorkItems::Type/1"
RUNBOOK_FILE = re.compile(r"runbook-[a-z0-9][a-z0-9-]*\.md")


def project_slug(target: dict[str, Any]) -> str:
    path = urlsplit(target["url"]).path.rstrip("/")
    name = path.rsplit("/", 1)[-1].lower()
    return re.sub(r"[^a-z0-9]+", "-", name).strip("-") or "project"


def target_projects(plan: dict[str, Any]) -> list[tuple[str, str]]:
    projects: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in plan["items"]:
        target = item["target"]
        if target is None:
            continue
        url = target["url"].rstrip("/")
        if url in seen:
            continue
        seen.add(url)
        path = urlsplit(url).path.rstrip("/")
        label = path.removeprefix("/groups").lstrip("/")
        projects.append((project_slug(target), label))
    return projects


def runbook_layout(plan: dict[str, Any]) -> tuple[str, str, str]:
    projects = target_projects(plan)
    if not projects:
        project = "unresolved"
        display = ""
    elif len(projects) == 1:
        project, display = projects[0]
    else:
        slugs = [slug for slug, _ in projects]
        project = "-".join(slugs[:2]) + ("-etc" if len(slugs) > 2 else "")
        display = ", ".join(label for _, label in projects)
    key = plan["plan_key"]
    descriptor = key
    if project and descriptor == project:
        descriptor = ""
    elif project and descriptor.startswith(project + "-"):
        descriptor = descriptor[len(project) + 1 :]
    filename = f"runbook-{project}" + (f"-{descriptor}" if descriptor else "") + ".md"
    return filename, display, descriptor


def api_command(host: str, endpoint: str, payload: Path, *, method: str = "POST") -> str:
    argv = [
        "glab",
        "api",
        "--hostname",
        host,
        "--method",
        method,
        endpoint,
        "--header",
        "Content-Type: application/json",
        "--input",
        str(payload),
    ]
    return shlex.join(argv)


def issue_glab_create_command(
    item: dict[str, Any], target: dict[str, Any], description_path: Path
) -> str | None:
    if item["type"] != "issue" or item.get("parent") is not None:
        return None
    if item.get("work_item_type_id") not in (None, ISSUE_TYPE_GID):
        return None
    metadata = item["metadata"]
    if metadata.get("assignee_ids") and not metadata.get("assignee_usernames"):
        return None
    if metadata.get("milestone_id") and not metadata.get("milestone_title"):
        return None
    argv = [
        "glab",
        "issue",
        "create",
        "--repo",
        target["url"],
        "--title",
        item["title"],
        "--description-file",
        str(description_path),
    ]
    for label in metadata.get("labels", []):
        argv.extend(["--label", label])
    if metadata.get("milestone_title"):
        argv.extend(["--milestone", metadata["milestone_title"]])
    for username in metadata.get("assignee_usernames", []):
        argv.extend(["--assignee", username])
    if metadata.get("confidential") is True:
        argv.append("--confidential")
    argv.append("--yes")
    return shlex.join(argv)


def issue_glab_milestone_command(item: dict[str, Any], target: dict[str, Any]) -> str | None:
    metadata = item["metadata"]
    if item["type"] != "issue" or item["existing_iid"] is None:
        return None
    title = metadata.get("milestone_title")
    if "milestone_id" not in metadata or not title:
        return None
    argv = [
        "glab",
        "issue",
        "update",
        str(item["existing_iid"]),
        "--repo",
        target["url"],
        "--milestone",
        title,
    ]
    return shlex.join(argv)


def existing_url(item: dict[str, Any]) -> str:
    target = item["target"]
    base = target["url"].rstrip("/")
    if item["type"] == "issue":
        return f"{base}/-/issues/{item['existing_iid']}"
    if item["type"] == "task":
        return f"{base}/-/work_items/{item['existing_iid']}"
    return f"{base}/-/epics/{item['existing_iid']}"


def request_payload(query: str, variables: dict[str, Any]) -> bytes:
    return (
        json.dumps({"query": query, "variables": variables}, ensure_ascii=False, indent=2) + "\n"
    ).encode()


def code_block(command: str) -> str:
    fence = "`" * max(3, max((len(s) + 1 for s in re.findall(r"`+", command)), default=3))
    return f"{fence}sh\n{command}\n{fence}"


def create_issue_variables(item: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    metadata = item["metadata"]
    value: dict[str, Any] = {
        "projectPath": namespace_path(target),
        "title": item["title"],
        "description": item["description"],
    }
    if metadata.get("labels"):
        value["labels"] = metadata["labels"]
    if metadata.get("milestone_id"):
        value["milestoneId"] = milestone_gid(metadata["milestone_id"])
    if metadata.get("assignee_ids"):
        value["assigneeIds"] = [user_gid(i) for i in metadata["assignee_ids"]]
    if "confidential" in metadata:
        value["confidential"] = metadata["confidential"]
    return value


def create_epic_variables(item: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    metadata = item["metadata"]
    value: dict[str, Any] = {
        "groupPath": namespace_path(target),
        "title": item["title"],
        "description": item["description"],
    }
    if metadata.get("labels"):
        value["addLabels"] = metadata["labels"]
    if "confidential" in metadata:
        value["confidential"] = metadata["confidential"]
    return value


def create_work_item_variables(
    item: dict[str, Any], target: dict[str, Any], parent_id: str | None
) -> dict[str, Any]:
    metadata = item["metadata"]
    value: dict[str, Any] = {
        "namespacePath": namespace_path(target),
        "workItemTypeId": item["work_item_type_id"],
        "title": item["title"],
        "description": item["description"],
    }
    if metadata.get("label_ids"):
        value["labelsWidget"] = {"labelIds": [label_gid(i) for i in metadata["label_ids"]]}
    if metadata.get("assignee_ids"):
        value["assigneesWidget"] = {"assigneeIds": [user_gid(i) for i in metadata["assignee_ids"]]}
    if metadata.get("milestone_id"):
        value["milestoneWidget"] = {"milestoneId": milestone_gid(metadata["milestone_id"])}
    if "confidential" in metadata:
        value["confidential"] = metadata["confidential"]
    if parent_id is not None:
        value["hierarchyWidget"] = {"parentId": parent_id}
    return {"input": value}


def render(plan: dict[str, Any], root: Path) -> tuple[dict[str, bytes], bool]:
    labels = TEXT[plan["locale"]]
    runbook_filename, project_display, descriptor = runbook_layout(plan)
    if project_display:
        heading = f"# {labels['title']}: {project_display}"
        if descriptor:
            heading += f" - {descriptor}"
    else:
        heading = f"# {labels['title']}"
    header = [
        heading,
        "",
        labels["manual"],
        labels["count"].format(count=len(plan["items"])),
        "",
    ]
    body: list[str] = []
    files: dict[str, bytes] = {}
    binding = digest(plan)
    content_prefix = f".task-publication/{binding}"
    content_root = root / content_prefix
    complete = True
    items = {item["key"]: item for item in plan["items"]}
    version = plan["version"]
    multiple = len(plan["items"]) > 1
    uses_graphql = False
    for position, item in enumerate(items.values(), start=1):
        key = item["key"]
        is_ready = ready(item)
        complete = complete and is_ready
        target = item["target"]
        metadata = item["metadata"]
        title_line = f"{position}. {item['title']}" if multiple else item["title"]
        body.extend([f"## {title_line}", ""])
        if target is None:
            body.extend([labels["unresolved"], ""])
        else:
            info = [f"- {labels['project']}: {target['url']}"]
            if item["existing_iid"]:
                info.append(f"- {labels['existing_ref']}: {existing_url(item)}")
            if metadata.get("labels"):
                info.append(f"- {labels['labels']}: {', '.join(metadata['labels'])}")
            if metadata.get("milestone_id") or metadata.get("milestone_title"):
                milestone = metadata.get("milestone_title") or f"id {metadata.get('milestone_id')}"
                info.append(f"- {labels['milestone']}: {milestone}")
            users = metadata.get("assignee_usernames") or []
            if not users and metadata.get("assignee_ids"):
                users = [str(value) for value in metadata["assignee_ids"]]
            if users:
                info.append(f"- {labels['assignees']}: {', '.join(users)}")
            if metadata.get("confidential") is True:
                info.append(f"- {labels['confidential']}: {labels['yes']}")
            body.extend([*info, ""])
        if not is_ready:
            body.extend([f"**{labels['blocked']}**", ""])
            for name in sorted(CHECKS):
                check = item["checks"][name]
                if check["status"] == "blocked":
                    body.append(f"- {labels['check_' + name]}: {check['detail']}")
            body.append("")
        body.extend([item["description"].strip(), ""])
        files[f"{content_prefix}/{key}.md"] = item["description"].encode()
        commands: list[str] = []
        notes: list[str] = []
        if target is not None:
            host = str(urlsplit(target["url"]).netloc)
            if is_ready and item["existing_iid"] is None:
                parent = item.get("parent")
                parent_id = None
                if parent is not None and items[parent].get("work_item_id") is None:
                    complete = False
                    notes.append(labels["deferred_parent"])
                else:
                    if parent is not None:
                        parent_id = items[parent]["work_item_id"]
                    glab_create = issue_glab_create_command(
                        item, target, content_root / f"{key}.md"
                    )
                    if glab_create is not None:
                        commands.append(glab_create)
                    elif version == 2 and item["type"] == "issue":
                        payload = request_payload(
                            CREATE_ISSUE, {"input": create_issue_variables(item, target)}
                        )
                        filename = f"{key}.json"
                        files[f"{content_prefix}/{filename}"] = payload
                        commands.append(
                            api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
                        )
                        uses_graphql = True
                    elif version == 2 and item["type"] == "epic":
                        payload = request_payload(
                            CREATE_EPIC, {"input": create_epic_variables(item, target)}
                        )
                        filename = f"{key}.json"
                        files[f"{content_prefix}/{filename}"] = payload
                        commands.append(
                            api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
                        )
                        uses_graphql = True
                    else:
                        payload = request_payload(
                            CREATE_WORK_ITEM, create_work_item_variables(item, target, parent_id)
                        )
                        filename = f"{key}.json"
                        files[f"{content_prefix}/{filename}"] = payload
                        commands.append(
                            api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
                        )
                        uses_graphql = True
                    if item.get("initial_state") == "closed":
                        complete = False
                        notes.append(labels["deferred_close"])
            elif is_ready:
                if item["type"] == "issue" and "milestone_id" in metadata:
                    glab_update = issue_glab_milestone_command(item, target)
                    if glab_update is not None:
                        commands.append(glab_update)
                    else:
                        variables: dict[str, Any] = {
                            "input": {
                                "projectPath": namespace_path(target),
                                "iid": str(item["existing_iid"]),
                                "milestoneId": milestone_gid(metadata["milestone_id"]),
                            }
                        }
                        payload = request_payload(UPDATE_ISSUE, variables)
                        filename = f"{key}-milestone.json"
                        files[f"{content_prefix}/{filename}"] = payload
                        commands.append(
                            api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
                        )
                        uses_graphql = True
                elif item["type"] != "issue" and "milestone_id" in metadata:
                    if item["work_item_id"] is None:
                        complete = False
                        notes.append(labels["deferred_gid"])
                    else:
                        variables = {
                            "input": {
                                "id": item["work_item_id"],
                                "milestoneWidget": {
                                    "milestoneId": milestone_gid(metadata["milestone_id"])
                                },
                            }
                        }
                        payload = request_payload(UPDATE_WORK_ITEM, variables)
                        filename = f"{key}-milestone.json"
                        files[f"{content_prefix}/{filename}"] = payload
                        commands.append(
                            api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
                        )
                        uses_graphql = True
                if item.get("initial_state") == "closed":
                    if item["type"] == "issue" and item["existing_iid"] is not None:
                        commands.append(
                            shlex.join(
                                [
                                    "glab",
                                    "issue",
                                    "close",
                                    str(item["existing_iid"]),
                                    "--repo",
                                    target["url"],
                                ]
                            )
                        )
                    elif item["work_item_id"] is None:
                        complete = False
                        notes.append(labels["deferred_close"])
                    else:
                        variables = {"input": {"id": item["work_item_id"], "stateEvent": "CLOSE"}}
                        payload = request_payload(UPDATE_WORK_ITEM, variables)
                        filename = f"{key}-close.json"
                        files[f"{content_prefix}/{filename}"] = payload
                        commands.append(
                            api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
                        )
                        uses_graphql = True
        if commands:
            body.extend([f"### {labels['command']}", ""])
            for command in commands:
                body.extend([code_block(command), ""])
        for note in notes:
            body.extend([f"> {note}", ""])
    if plan["links"]:
        body.extend([f"## {labels['links']}", ""])
    linkable = {"issue"} if version == 2 else {"issue", "task"}
    for index, link in enumerate(plan["links"]):
        source, target_item = items[link["source"]], items[link["target"]]
        body.extend([f"- {source['title']} -> {target_item['title']}: {link['rationale']}", ""])
        supported = (
            source["type"] in linkable
            and target_item["type"] in linkable
            and ready(source)
            and ready(target_item)
            and urlsplit(source["target"]["url"]).netloc
            == urlsplit(target_item["target"]["url"]).netloc
        )
        if not supported or not link["verified"]:
            complete = False
            body.extend([labels["unsupported"], ""])
        elif not source["existing_iid"] or not target_item["existing_iid"]:
            complete = False
            body.extend([labels["deferred"], ""])
        elif source.get("work_item_id") is None or target_item.get("work_item_id") is None:
            complete = False
            body.extend([labels["deferred_gid"], ""])
        else:
            variables = {
                "input": {
                    "id": source["work_item_id"],
                    "workItemsIds": [target_item["work_item_id"]],
                    "linkType": "BLOCKED_BY",
                }
            }
            filename = f"link-{index + 1}.json"
            files[f"{content_prefix}/{filename}"] = request_payload(ADD_LINKED_ITEMS, variables)
            host = str(urlsplit(source["target"]["url"]).netloc)
            command = api_command(host, GRAPHQL_ENDPOINT, content_root / filename)
            uses_graphql = True
            body.extend([code_block(command), ""])
    header_lines = header[:]
    if uses_graphql:
        header_lines.extend([f"> {labels['graphql_note']}", ""])
    lines = header_lines + body
    files[runbook_filename] = ("\n".join(lines).rstrip() + "\n").encode()
    return files, complete


def validate_bundle_path(root: Path) -> None:
    for parent in (root, *root.parents):
        if parent.is_symlink():
            raise WorkflowError("publication directory must not use symlinks")
    if root.exists():
        if not root.is_dir():
            raise WorkflowError("publication path must be a directory")
        for path in root.iterdir():
            if path.name in {
                "task-publication.md",
                "task-publication.json",
            } or RUNBOOK_FILE.fullmatch(path.name):
                if path.is_symlink() or not path.is_file():
                    raise WorkflowError("publication artifact must be a regular file")
            elif path.name in {".task-publication", "history"}:
                if path.is_symlink() or not path.is_dir():
                    raise WorkflowError("publication content path must be a directory")
            else:
                raise WorkflowError("publication directory contains an unexpected artifact")


def split_bundle(files: dict[str, bytes]) -> tuple[str, dict[str, bytes], str, bytes]:
    markdown_names = [
        name for name in files if "/" not in name and RUNBOOK_FILE.fullmatch(name) is not None
    ]
    if len(markdown_names) != 1:
        raise WorkflowError("publication bundle requires one runbook-*.md file")
    markdown_name = markdown_names[0]
    markdown = files[markdown_name]
    support: dict[str, bytes] = {}
    content_id: str | None = None
    for name, content in files.items():
        if name == markdown_name:
            continue
        parts = Path(name).parts
        if (
            len(parts) != 3
            or parts[0] != ".task-publication"
            or not re.fullmatch(r"[0-9a-f]{64}", parts[1])
            or not re.fullmatch(r"(?:[a-z][a-z0-9-]{0,63}|link-[1-9][0-9]*)\.(?:md|json)", parts[2])
        ):
            raise WorkflowError("publication bundle contains an unsafe support path")
        if content_id is not None and content_id != parts[1]:
            raise WorkflowError("publication bundle must use one content directory")
        content_id = parts[1]
        support[parts[2]] = content
    if content_id is None or not support:
        raise WorkflowError("publication bundle requires immutable support files")
    return content_id, support, markdown_name, markdown


def validate_content(path: Path, files: dict[str, bytes]) -> None:
    if path.is_symlink() or not path.is_dir():
        raise WorkflowError("publication content path must be a regular directory")
    if {item.name for item in path.iterdir()} != set(files):
        raise WorkflowError("immutable publication content does not match its address")
    for name, content in files.items():
        artifact = path / name
        if artifact.is_symlink() or not artifact.is_file() or artifact.read_bytes() != content:
            raise WorkflowError("immutable publication content was changed")


@contextmanager
def slot_lock(root: Path) -> Iterator[None]:
    lock = root.with_name(f".{root.name}.task-publication.lock")
    if lock.is_symlink():
        raise WorkflowError("publication lock must not be a symlink")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise WorkflowError("another publication update holds this slot lock") from exc
    try:
        yield
    finally:
        lock.rmdir()


def write_bundle(
    root: Path,
    files: dict[str, bytes],
    *,
    legacy: bytes | None = None,
    plan: dict[str, Any] | None = None,
) -> None:
    content_id, support, markdown_name, markdown = split_bundle(files)
    validate_bundle_path(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    validate_bundle_path(root)
    with slot_lock(root):
        validate_bundle_path(root)
        root.mkdir(mode=0o700, exist_ok=True)
        internal = root / ".task-publication"
        if internal.is_symlink():
            raise WorkflowError("publication content path must not be a symlink")
        internal.mkdir(mode=0o700, exist_ok=True)
        if internal.is_symlink() or not internal.is_dir():
            raise WorkflowError("publication content path must be a regular directory")
        content_root = internal / content_id
        if content_root.exists() or content_root.is_symlink():
            validate_content(content_root, support)
        else:
            staged = Path(tempfile.mkdtemp(prefix=f".{content_id}.stage-", dir=internal))
            try:
                for name, content in support.items():
                    atomic_write(staged / name, content)
                validate_content(staged, support)
                try:
                    os.rename(staged, content_root)
                except FileExistsError:
                    validate_content(content_root, support)
            finally:
                shutil.rmtree(staged, ignore_errors=True)
            validate_content(content_root, support)
        runbook_path = root / markdown_name
        if runbook_path.is_symlink() or (runbook_path.exists() and not runbook_path.is_file()):
            raise WorkflowError("publication runbook must be a regular file")
        old_plan_path = root / "task-publication.md"
        legacy_source = legacy
        if old_plan_path.exists():
            if old_plan_path.is_symlink() or not old_plan_path.is_file():
                raise WorkflowError("legacy publication plan must be a regular file")
            legacy_source = old_plan_path.read_bytes()
        stable_markdown = versioned_markdown(
            runbook_path, markdown, legacy=legacy_source, with_history=False
        )
        plan_path = root / "task-publication.json"
        if plan_path.is_symlink() or (plan_path.exists() and not plan_path.is_file()):
            raise WorkflowError("publication plan metadata must be a regular file")
        plan_content = None
        if plan is not None:
            plan_content = (json.dumps(plan, ensure_ascii=False, indent=2) + "\n").encode()
        if not runbook_path.exists() or runbook_path.read_bytes() != stable_markdown:
            atomic_write(runbook_path, stable_markdown)
        if plan_content is not None and (
            not plan_path.exists() or plan_path.read_bytes() != plan_content
        ):
            atomic_write(plan_path, plan_content)
        if old_plan_path.exists() and old_plan_path.resolve() != runbook_path.resolve():
            old_plan_path.unlink()


SESSION_ENV = "AGENT_SESSION_ID"
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def session_namespace() -> str | None:
    """Resolve the optional per-session slot namespace from the environment.

    Parallel agent sessions sharing one workspace and one plan_key would
    otherwise interleave their stable plans in a single slot: each session
    then meets "someone else's plan" as the prior version. A caller that
    exports AGENT_SESSION_ID gets a private `sessions/<id>/` subtree; without
    it the layout stays byte-compatible with the shared slot. An unsafe
    value fails loudly instead of silently falling back to sharing.
    """
    value = os.environ.get(SESSION_ENV, "").strip()
    if not value:
        return None
    if not SESSION_ID.fullmatch(value):
        raise WorkflowError("AGENT_SESSION_ID must be a safe session identifier")
    return value


def workspace_root() -> Path:
    workspace = Path.cwd().resolve(strict=True)
    workspace_id = digest({"workspace": os.fsdecode(os.fsencode(workspace))})
    return xdg_state_home() / "agent-skills" / "task-prepare" / workspace_id


def default_root(plan_key: str) -> Path:
    slot = workspace_root()
    session = session_namespace()
    if session is not None:
        slot = slot / "sessions" / session
    return slot / plan_key


def run(argv: list[str] | None = None) -> int:
    cli = Parser(prog="task-publication")
    cli.add_argument("--capabilities", action="store_true")
    cli.add_argument("--input")
    cli.add_argument("--output-dir")
    try:
        args = cli.parse_args(argv)
        if args.capabilities:
            emit(
                {
                    "schema_version": 1,
                    "publication_version": 3,
                    "input_versions": [2, 3],
                    "mutation": "local",
                    "external_mutations": False,
                }
            )
            return 0
        if not args.input:
            raise WorkflowError("--input is required")
        path = Path(args.input)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
            raise WorkflowError("input must be a small regular non-symlink JSON file")
        plan = validate(json.loads(path.read_text(encoding="utf-8")))
        legacy = None
        if args.output_dir:
            root = output_path(f"{args.output_dir}/runbook-placeholder.md").parent
        else:
            root = default_root(plan["plan_key"])
            # Backward read: a namespaced session folds the older shared slot
            # (and before it the workspace-relative plan) into its history as
            # the first prior version, so existing drafts keep a read path.
            legacy_candidates: list[Path] = []
            if session_namespace() is not None:
                legacy_candidates.append(
                    workspace_root() / plan["plan_key"] / "task-publication.md"
                )
            legacy_candidates.append(
                output_path(f".task-prepare/{plan['plan_key']}/task-publication.md")
            )
            for candidate in legacy_candidates:
                if candidate.exists() and not candidate.is_symlink() and candidate.is_file():
                    legacy = candidate.read_bytes()
                    break
        files, complete = render(plan, root)
        runbook_filename = runbook_layout(plan)[0]
        write_bundle(root, files, legacy=legacy, plan=plan)
        emit(
            {
                "status": "ready" if complete else "partial",
                "output": str(root / runbook_filename),
                "runbook": str(root / runbook_filename),
                "plan": str(root / "task-publication.json"),
                "items": len(plan["items"]),
                "external_mutations": False,
            }
        )
        return 0
    except (OSError, ValueError, TypeError) as exc:
        emit({"status": "error", "error": str(exc), "external_mutations": False})
        return 2

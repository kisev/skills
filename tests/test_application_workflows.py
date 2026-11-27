from __future__ import annotations

import base64
import errno
import hashlib
import importlib.util
import io
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import nullcontext, redirect_stdout, suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import patch

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType
    from urllib.request import Request

ROOT = Path(__file__).resolve().parents[1]
BUILT_SKILLS = ROOT / ".build" / "skills"
GITLAB_RUNNERS = {
    "mr-prepare": "scripts/prepare_mr.py",
    "release-prepare": "scripts/prepare_release.py",
    "release-review": "scripts/review_release.py",
}


def load_module(path: Path, name: str) -> ModuleType:
    specification = importlib.util.spec_from_file_location(name, path)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def fixture_git_env(name: str, email: str) -> dict[str, str]:
    """Environment for fixture `git` calls: drop every inherited GIT_* variable
    (hooks and parallel jobs export ones that redirect identity and object
    lookup at another repository) and pin the fixture identity explicitly, so
    ambient configuration can never author fixture commits."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_AUTHOR_NAME": name,
            "GIT_AUTHOR_EMAIL": email,
            "GIT_COMMITTER_NAME": name,
            "GIT_COMMITTER_EMAIL": email,
        }
    )
    return env


class PortableWorkflowTests(unittest.TestCase):
    def run_runner(
        self,
        skill: str,
        *arguments: str,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                str(BUILT_SKILLS / skill / GITLAB_RUNNERS[skill]),
                *arguments,
            ],
            cwd=cwd or Path(tempfile.gettempdir()),
            env={**os.environ, "PYTHONPATH": "/invalid", **(env or {})},
            capture_output=True,
            text=True,
            check=False,
        )

    def fake_glab(self, directory: Path) -> tuple[Path, Path]:
        state = directory / "fake-glab-state"
        state.write_text("fresh", encoding="utf-8")
        executable = directory / "glab"
        executable.write_text(
            f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

endpoint = sys.argv[-1]
Path(os.environ["FAKE_GLAB_LOG"]).open("a", encoding="utf-8").write(json.dumps(sys.argv[1:]) + "\\n")
changed = Path(os.environ["FAKE_GLAB_STATE"]).read_text(encoding="utf-8") == "changed"
head_sha = os.environ.get("FAKE_HEAD_SHA", "c")
base_sha = os.environ.get("FAKE_BASE_SHA", "a")
start_sha = os.environ.get("FAKE_START_SHA", "b")
changed_path = os.environ.get("FAKE_CHANGED_PATH")
if endpoint.startswith("projects/group%2Fproject"):
    value = {{"id": 19, "path_with_namespace": "group/project", "default_branch": "main", "merge_requests_template": os.environ.get("FAKE_MR_DEFAULT_TEMPLATE"), "only_allow_merge_if_all_discussions_are_resolved": True}}
elif endpoint == "projects/19/repository/commits/main":
    value = {{"id": "a"}}
elif endpoint == "projects/19/repository/branches/main":
    value = {{"name": "main", "commit": {{"id": os.environ["FAKE_TARGET_SHA"]}}}} if "FAKE_TARGET_SHA" in os.environ else []
elif endpoint.startswith("projects/19/releases?"):
    value = json.loads(os.environ.get("FAKE_RELEASES", "[]"))
elif endpoint.startswith("projects/19/repository/tags?"):
    value = json.loads(os.environ.get("FAKE_TAGS", "[]"))
elif endpoint.startswith("projects/19/repository/tree?"):
    from urllib.parse import parse_qs, urlsplit
    path = parse_qs(urlsplit(endpoint).query).get("path", [""])[0]
    templates = json.loads(os.environ.get("FAKE_MR_TEMPLATES", "[]"))
    if os.environ.get("FAKE_MR_TEMPLATE_FAILURE"):
        sys.exit(1)
    if not templates:
        value = []
    elif path == "":
        value = [{{"type": "tree", "path": ".gitlab"}}]
    elif path == ".gitlab":
        value = [{{"type": "tree", "path": ".gitlab/merge_request_templates"}}]
    else:
        value = [{{"type": "blob", "path": ".gitlab/merge_request_templates/" + name}} for name in templates]
elif endpoint.startswith("projects/19/repository/files/"):
    import base64
    from urllib.parse import unquote
    path = unquote(endpoint.split("/files/", 1)[1].split("?", 1)[0])
    value = {{"file_path": path, "encoding": "base64", "content": base64.b64encode(b"## Context\\n\\n## Verification\\n").decode()}}
elif endpoint.startswith("projects/19/labels"):
    value = json.loads(os.environ["FAKE_LABEL_CATALOG"]) if "FAKE_LABEL_CATALOG" in os.environ else [{{"name": "ship-ready", "description": "semantic-role: change_type; semantic-value: release"}}, {{"name": "next-compatible", "description": "semantic-role: compatibility; semantic-value: minor"}}, {{"name": "semver::major", "description": "Breaking compatibility"}}, {{"name": "semver::patch", "description": "Backward-compatible fix"}}]
elif endpoint == "projects/19/merge_requests/7":
    value = {{"iid": 7, "title": os.environ.get("FAKE_MR_TITLE", "Current merge request title"), "description": os.environ.get("FAKE_MR_DESCRIPTION", "Current description"), "source_branch": "dev", "target_branch": "main", "web_url": "https://gitlab.example/group/project/-/merge_requests/7", "author": {{"username": os.environ.get("FAKE_AUTHOR_USER", "author")}}, "state": os.environ.get("FAKE_MR_STATE", "opened"), "merged_at": "2026-01-02T00:00:00Z" if os.environ.get("FAKE_MR_STATE") == "merged" else None, "merge_commit_sha": os.environ.get("FAKE_MERGE_SHA"), "squash_commit_sha": os.environ.get("FAKE_SQUASH_SHA"), "milestone": {{"id": 5, "title": os.environ["FAKE_MILESTONE_TITLE"]}} if "FAKE_MILESTONE_TITLE" in os.environ else None, "updated_at": "changed" if changed else "fresh", "labels": json.loads(os.environ.get("FAKE_MR_LABELS", "[]")), "diff_refs": {{"base_sha": base_sha, "start_sha": start_sha, "head_sha": head_sha}}}}
elif endpoint == "projects/19/merge_requests/7/changes":
    value = {{"changes": [{{"old_path": changed_path, "new_path": changed_path}}] if changed_path else [], "diff_refs": {{"base_sha": base_sha, "start_sha": start_sha, "head_sha": head_sha}}}}
elif endpoint.startswith("projects/19/merge_requests/7/commits"):
    value = [{{"id": head_sha}}]
elif "/repository/commits/" in endpoint and "/merge_requests?" in endpoint:
    sha = endpoint.split("/repository/commits/", 1)[1].split("/", 1)[0]
    value = [{{"id": 107, "iid": 17, "title": "Associated change", "description": os.environ.get("FAKE_COMPONENT_DESCRIPTION", "Component MR"), "labels": ["type::feature"], "author": {{"username": "developer"}}, "web_url": "https://gitlab.example/group/project/-/merge_requests/17", "source_branch": "feature", "target_branch": "dev", "merge_commit_sha": None, "squash_commit_sha": sha, "merged_at": "2026-01-02T00:00:00Z", "state": "merged"}}] if sha == os.environ.get("FAKE_ASSOCIATED_SHA") else []
elif endpoint == "projects/19/merge_requests/17":
    value = {{"id": 107, "iid": 17, "title": "Associated change", "description": os.environ.get("FAKE_COMPONENT_DESCRIPTION", "Component MR"), "labels": ["type::feature"], "author": {{"username": "developer"}}, "web_url": "https://gitlab.example/group/project/-/merge_requests/17", "source_branch": "feature", "target_branch": "dev", "merge_commit_sha": None, "squash_commit_sha": head_sha, "merged_at": "2026-01-02T00:00:00Z", "state": "merged", "milestone": None, "diff_refs": {{"head_sha": head_sha}}}}
elif endpoint == "projects/19/merge_requests/17/approvals":
    value = {{"approved_by": json.loads(os.environ.get("FAKE_APPROVED_BY", "[]"))}}
elif endpoint.startswith("projects/19/issues/") and endpoint.endswith("/links?per_page=100&page=1"):
    value = []
elif endpoint.startswith("projects/19/issues/"):
    iid = int(endpoint.split("/issues/", 1)[1].split("/", 1)[0])
    value = {{"project_id": 19, "iid": iid, "title": f"Work item {{iid}}", "state": "opened", "web_url": f"https://gitlab.example/group/project/-/issues/{{iid}}"}}
elif "/repository/tags/" in endpoint:
    value = {{"name": endpoint.rsplit("/", 1)[-1], "created_at": "2026-01-01T00:00:00Z", "commit": {{"created_at": "2026-01-01T00:00:00Z"}}}}
elif endpoint == "user":
    value = {{"id": 23, "username": os.environ.get("FAKE_CURRENT_USER", "reviewer")}}
elif endpoint.startswith("projects/19/merge_requests/7/discussions"):
    value = json.loads(os.environ["FAKE_DISCUSSIONS_JSON"]) if os.environ.get("FAKE_DISCUSSIONS_JSON") else ([{{"id": "discussion-42", "notes": [{{"id": 42, "system": False, "resolvable": True, "resolved": False, "author": {{"username": "other-reviewer"}}, "body": "Retry needs an idempotency key", "position": {{"head_sha": head_sha, "new_path": changed_path, "new_line": 2}}}}]}}] if os.environ.get("FAKE_DISCUSSION") else [])
elif endpoint.startswith("projects/19/merge_requests/7/notes"):
    value = json.loads(os.environ["FAKE_NOTES_JSON"]) if os.environ.get("FAKE_NOTES_JSON") else []
else:
    value = []
print(json.dumps(value))
""",
            encoding="utf-8",
        )
        executable.chmod(0o755)
        return executable, state

    def fake_publish_glab(self, directory: Path) -> tuple[Path, Path, Path]:
        state = directory / "fake-publish-state.json"
        state.write_text(
            json.dumps({"labels": [], "discussions": [], "notes": [], "issues": []}),
            encoding="utf-8",
        )
        log = directory / "fake-publish.log"
        executable = directory / "glab"
        executable.write_text(
            f"""#!{sys.executable}
import json
import os
import sys
from pathlib import Path

arguments = sys.argv[1:]
method = arguments[arguments.index("--method") + 1]
endpoint = arguments[-1]
payload = json.load(sys.stdin) if "--input" in arguments else None
state_path = Path(os.environ["FAKE_PUBLISH_STATE"])
state = json.loads(state_path.read_text(encoding="utf-8"))
Path(os.environ["FAKE_PUBLISH_LOG"]).open("a", encoding="utf-8").write(json.dumps({{"argv": arguments, "inherited": os.environ.get("FAKE_INHERITED_OPTION")}}) + "\\n")
catalog = json.loads(os.environ["FAKE_LABEL_CATALOG"])
base_sha = os.environ["FAKE_BASE_SHA"]
start_sha = os.environ["FAKE_START_SHA"]
head_sha = os.environ["FAKE_HEAD_SHA"]
if endpoint == "user":
    value = {{"id": 23, "username": "reviewer"}}
elif endpoint == "projects/group%2Fproject":
    value = {{"id": 19, "path_with_namespace": "group/project"}}
elif endpoint.startswith("projects/19/labels"):
    value = catalog
elif endpoint == "projects/19/merge_requests/7" and method == "GET":
    value = {{"iid": 7, "web_url": "https://gitlab.example/group/project/-/merge_requests/7", "state": "merged", "labels": state["labels"], "diff_refs": {{"base_sha": base_sha, "start_sha": start_sha, "head_sha": head_sha}}}}
elif endpoint == "projects/19/merge_requests/7" and method == "PUT":
    add = [item for item in payload.get("add_labels", "").split(",") if item]
    remove = {{item for item in payload.get("remove_labels", "").split(",") if item}}
    state["labels"] = sorted((set(state["labels"]) - remove) | set(add), key=str.casefold)
    state_path.write_text(json.dumps(state), encoding="utf-8")
    value = {{"iid": 7, "labels": state["labels"]}}
elif endpoint.startswith("projects/19/merge_requests/7/discussions?"):
    value = state["discussions"]
elif endpoint == "projects/19/merge_requests/7/discussions" and method == "POST":
    note = {{"id": 101, "system": False, "resolvable": False, "resolved": False, "author": {{"id": 23, "username": "reviewer"}}, "body": payload["body"], "position": payload.get("position")}}
    discussion = {{"id": "finding-101", "notes": [note]}}
    state["discussions"].append(discussion)
    state_path.write_text(json.dumps(state), encoding="utf-8")
    value = discussion
elif endpoint.startswith("projects/19/merge_requests/7/notes?"):
    value = state["notes"]
elif endpoint == "projects/19/merge_requests/7/discussions/discussion-42/notes" and method == "POST":
    note = {{"id": 100, "system": False, "resolvable": False, "resolved": False, "author": {{"id": 23, "username": "reviewer"}}, "body": payload["body"]}}
    state["discussions"][0]["notes"].append(note)
    state_path.write_text(json.dumps(state), encoding="utf-8")
    value = note
elif endpoint == "projects/19/merge_requests/7/discussions/discussion-42" and method == "PUT":
    state["discussions"][0]["notes"][0]["resolved"] = payload["resolved"]
    state_path.write_text(json.dumps(state), encoding="utf-8")
    value = state["discussions"][0]
elif endpoint == "projects/19/merge_requests/7/discussions/discussion-42" and method == "GET":
    value = state["discussions"][0]
elif endpoint.startswith("projects/19/issues?"):
    value = state["issues"]
else:
    value = []
print(json.dumps(value))
""",
            encoding="utf-8",
        )
        executable.chmod(0o755)
        return executable, state, log

    def test_gitlab_runners_support_foreign_cwd_help_and_capabilities(self) -> None:
        for skill in GITLAB_RUNNERS:
            with self.subTest(skill=skill, command="help"):
                self.assertEqual(self.run_runner(skill, "--help").returncode, 0)
            with self.subTest(skill=skill, command="capabilities"):
                result = self.run_runner(skill, "--capabilities")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["schema_version"], 1)

    def test_mutable_gitlab_state_rejects_symlink_target(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_state"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside.json"
            outside.write_text('{"safe":true}\n', encoding="utf-8")
            target = root / "state.json"
            target.symlink_to(outside)
            with self.assertRaises(module.WorkflowError):
                module.write_json(target, {"safe": False})
            self.assertEqual(outside.read_text(encoding="utf-8"), '{"safe":true}\n')

    def test_invalid_target_is_rejected_before_external_collection(self) -> None:
        for skill in GITLAB_RUNNERS:
            with self.subTest(skill=skill):
                result = self.run_runner(
                    skill, "prepare", "--url", "https://gitlab.example/group/project/-/issues"
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(json.loads(result.stdout)["error"]["code"], "invalid_input")

    def test_invalid_runner_syntax_uses_json_error_contract(self) -> None:
        for skill in GITLAB_RUNNERS:
            with self.subTest(skill=skill):
                result = self.run_runner(skill, "prepare")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "error")

    def mr_content(self, evidence: str, **overrides: Any) -> dict[str, Any]:
        bundle = json.loads(Path(evidence).read_text())["payload"]
        return {
            "locale": bundle["project"].get("locale", "en"),
            "title": "Prepare exact merge request publication plan",
            "description": "## Context\n\nPreserve public behavior.\n\n## Verification\n\nChecks were not run.",
            "change_summary": ["Clarify purpose and report unverified checks."],
            "limitations": [],
            "template": {"id": None, "rationale": "No project template is available."},
            "preservation_notes": [
                "Retained observable behavior; corrected unsupported CI success."
            ],
            "semver_impact": "none",
            "semver_rationale": "No versioned behavior changes in this fixture.",
            "label_assessments": [
                {
                    "name": item["name"],
                    "status": "unresolved",
                    "rationale": "The available evidence does not determine applicability.",
                }
                for item in bundle["labels"]["items"]
            ],
            **overrides,
        }

    def test_mr_prepare_plan_binds_evidence_and_markdown_companion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _glab, state = self.fake_glab(root)
            log = root / "glab.log"
            environment = {
                "XDG_STATE_HOME": str(root / "state"),
                "PATH": f"{root}:{os.environ['PATH']}",
                "FAKE_GLAB_STATE": str(state),
                "FAKE_GLAB_LOG": str(log),
            }
            target = "https://gitlab.example/group/project/-/merge_requests/7"
            batch = self.run_runner(
                "mr-prepare", "prepare", "--url", target, "--url", target, env=environment
            )
            self.assertEqual(batch.returncode, 2)
            self.assertFalse(log.exists())

            prepared = self.run_runner("mr-prepare", "prepare", "--url", target, env=environment)
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            evidence = json.loads(prepared.stdout)["items"][0]["artifact_path"]
            content = root / "content.json"
            content.write_text(
                json.dumps(self.mr_content(evidence)),
                encoding="utf-8",
            )
            scaffolded = self.run_runner(
                "mr-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--content",
                str(content),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            scaffold = json.loads(scaffolded.stdout)
            plan = scaffold["artifact_path"]
            markdown = Path(scaffold["markdown_path"])
            markdown_text = markdown.read_text(encoding="utf-8")
            self.assertEqual(markdown.name, "mr-publication.md")
            self.assertIn("Pipeline for the current revision: missing", markdown_text)
            self.assertNotIn("Current description", markdown_text)
            self.assertNotIn("Current merge request title", markdown_text)
            self.assertNotIn("Head SHA", markdown_text)
            self.assertIn("glab api --hostname gitlab.example --method PUT", markdown_text)
            self.assertIn("--silent", markdown_text)
            self.assertEqual(markdown.stat().st_mode & 0o777, 0o600)

            finalized = self.run_runner("mr-prepare", "finalize", "--plan", plan, env=environment)
            self.assertEqual(finalized.returncode, 0, finalized.stdout + finalized.stderr)
            self.assertEqual(
                json.loads(finalized.stdout)["result"]["publication_plan_digest"],
                scaffold["digest"],
            )

            state.write_text("changed", encoding="utf-8")
            refreshed = self.run_runner("mr-prepare", "prepare", "--url", target, env=environment)
            self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
            stale = self.run_runner("mr-prepare", "finalize", "--plan", plan, env=environment)
            self.assertEqual(stale.returncode, 2)
            self.assertEqual(json.loads(stale.stdout)["status"], "stale")

            state.write_text("fresh", encoding="utf-8")
            markdown.write_text("modified", encoding="utf-8")
            modified = self.run_runner("mr-prepare", "finalize", "--plan", plan, env=environment)
            self.assertEqual(modified.returncode, 2)
            self.assertEqual(json.loads(modified.stdout)["status"], "error")

    def test_mr_publication_payloads_labels_locale_and_supersession(self) -> None:
        for locale in ("en", "ru"):
            with (
                self.subTest(locale=locale),
                tempfile.TemporaryDirectory(prefix="mr plan '") as temporary,
            ):
                root = Path(temporary)
                _, state = self.fake_glab(root)
                log = root / "glab.log"
                catalog = [
                    {"name": "type::feature", "description": "Feature"},
                    {"name": "type::security", "description": "Security"},
                    {"name": "obsolete", "description": "No longer applicable"},
                    {"name": "team::docs", "description": "Documentation ownership"},
                ]
                environment = {
                    "XDG_STATE_HOME": str(root / "state"),
                    "PATH": f"{root}:{os.environ['PATH']}",
                    "FAKE_GLAB_STATE": str(state),
                    "FAKE_GLAB_LOG": str(log),
                    "FAKE_LABEL_CATALOG": json.dumps(catalog),
                    "FAKE_MR_LABELS": json.dumps(["type::security", "obsolete"]),
                }
                prepared = self.run_runner(
                    "mr-prepare",
                    "prepare",
                    "--url",
                    "https://gitlab.example/group/project/-/merge_requests/7",
                    "--locale",
                    locale,
                    env=environment,
                )
                self.assertEqual(prepared.returncode, 0, prepared.stdout)
                evidence = json.loads(prepared.stdout)["items"][0]["artifact_path"]
                description = (
                    "## Контекст\n\nКавычки ' и \"; $(touch NEVER)\n```sh\ncommand --flag\n```\n"
                )
                content = self.mr_content(
                    evidence,
                    description=description,
                    label_assessments=[
                        {
                            "name": item["name"],
                            "status": "unresolved"
                            if item["name"] == "type::security"
                            else "inapplicable"
                            if item["name"] == "obsolete"
                            else "applicable",
                            "rationale": "Confirmed by the collected diff.",
                        }
                        for item in catalog
                    ],
                )
                draft = root / "content.json"
                draft.write_text(json.dumps(content))
                result = self.run_runner(
                    "mr-prepare",
                    "scaffold",
                    "--bundle",
                    evidence,
                    "--content",
                    str(draft),
                    env=environment,
                )
                self.assertEqual(result.returncode, 0, result.stdout)
                output = json.loads(result.stdout)
                plan = json.loads(Path(output["artifact_path"]).read_text())["payload"]
                markdown = Path(output["markdown_path"])
                original = markdown.read_bytes()
                self.assertIn(
                    "План обновления MR" if locale == "ru" else "MR update plan", original.decode()
                )
                self.assertIn(description, original.decode())
                payloads = {}
                for request in plan["requests"]:
                    self.assertTrue(request["command"].startswith("# execution-status=not_run\n"))
                    args = shlex.split(request["command"].splitlines()[-1])
                    self.assertEqual(args[5:8], ["marker-run", "--skill", "mr-prepare"])
                    args = args[args.index("--") + 1 :]
                    self.assertEqual(
                        args[:7],
                        [
                            "glab",
                            "api",
                            "--hostname",
                            "gitlab.example",
                            "--method",
                            "PUT",
                            "projects/19/merge_requests/7",
                        ],
                    )
                    payloads[request["field"]] = json.loads(Path(args[-1]).read_text())
                self.assertEqual(payloads["description"], {"description": description})
                self.assertEqual(
                    payloads["labels"],
                    {"add_labels": "team::docs,type::feature", "remove_labels": "obsolete"},
                )
                self.assertIn("type::security", plan["label_review"]["proposed"])
                pointer = markdown.with_suffix(".json")
                finalize_args = shlex.split(
                    plan["markdown"].split("```sh\n")[-1].split("\n```", 1)[0]
                )
                final = self.run_runner("mr-prepare", *finalize_args[2:], env=environment)
                self.assertEqual(final.returncode, 0, final.stdout)
                request_path = Path(
                    shlex.split(plan["requests"][0]["command"].splitlines()[-1])[-1]
                )
                request_bytes = request_path.read_bytes()
                request_path.write_text("{}")
                modified = self.run_runner(
                    "mr-prepare", "finalize", "--plan", str(pointer), env=environment
                )
                self.assertNotEqual(modified.returncode, 0)
                request_path.write_bytes(request_bytes)
                content["locale"] = "ru" if locale == "en" else "en"
                draft.write_text(json.dumps(content))
                invalid = self.run_runner(
                    "mr-prepare",
                    "scaffold",
                    "--bundle",
                    evidence,
                    "--content",
                    str(draft),
                    env=environment,
                )
                self.assertNotEqual(invalid.returncode, 0)
                self.assertEqual(markdown.read_bytes(), original)
                content.update(
                    locale=locale,
                    title="Current merge request title",
                    description="Current description",
                )
                draft.write_text(json.dumps(content))
                replacement = self.run_runner(
                    "mr-prepare",
                    "scaffold",
                    "--bundle",
                    evidence,
                    "--content",
                    str(draft),
                    env=environment,
                )
                self.assertEqual(replacement.returncode, 0, replacement.stdout)
                new = json.loads(Path(json.loads(replacement.stdout)["artifact_path"]).read_text())[
                    "payload"
                ]
                self.assertEqual([item["field"] for item in new["requests"]], ["labels"])
                superseded = self.run_runner(
                    "mr-prepare", "finalize", "--plan", output["artifact_path"], env=environment
                )
                self.assertNotEqual(superseded.returncode, 0)
                old_tab = self.run_runner("mr-prepare", *finalize_args[2:], env=environment)
                self.assertNotEqual(old_tab.returncode, 0)
                self.assertIn("binding is stale", old_tab.stdout)
                self.assertEqual(request_path.read_bytes(), request_bytes)
                calls = [json.loads(line) for line in log.read_text().splitlines()]
                self.assertTrue(all(call[call.index("--method") + 1] == "GET" for call in calls))

    def test_mr_template_discovery_selection_and_freshness(self) -> None:
        for names, default, failure in [
            ([], None, False),
            (["Default.md"], None, False),
            (["Feature.md", "Bug.md"], "## Purpose", False),
            ([], None, True),
        ]:
            with (
                self.subTest(names=names, failure=failure),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                _, state = self.fake_glab(root)
                environment = {
                    "XDG_STATE_HOME": str(root / "state"),
                    "PATH": f"{root}:{os.environ['PATH']}",
                    "FAKE_GLAB_STATE": str(state),
                    "FAKE_GLAB_LOG": str(root / "glab.log"),
                    "FAKE_MR_TEMPLATES": json.dumps(names),
                }
                if default:
                    environment["FAKE_MR_DEFAULT_TEMPLATE"] = default
                if failure:
                    environment["FAKE_MR_TEMPLATE_FAILURE"] = "1"
                prepared = self.run_runner(
                    "mr-prepare",
                    "prepare",
                    "--url",
                    "https://gitlab.example/group/project/-/merge_requests/7",
                    env=environment,
                )
                self.assertEqual(prepared.returncode, 0, prepared.stdout)
                evidence = json.loads(prepared.stdout)["items"][0]["artifact_path"]
                bundle = json.loads(Path(evidence).read_text())["payload"]
                self.assertEqual(bundle["project"]["locale"], "en")
                templates = bundle["project"]["mr_templates"]
                self.assertEqual(templates["complete"], not failure)
                self.assertEqual(len(templates["items"]), len(names) + bool(default))
                selected = (
                    "project-default"
                    if default
                    else f".gitlab/merge_request_templates/{names[0]}"
                    if names
                    else None
                )
                content = self.mr_content(
                    evidence,
                    **({"description": "## Purpose\n\nVerified purpose."} if default else {}),
                    template={
                        "id": selected,
                        "rationale": "Use project default or sole available template.",
                    },
                    limitations=["Template retrieval failed."] if failure else [],
                )
                draft = root / "content.json"
                draft.write_text(json.dumps(content))
                result = self.run_runner(
                    "mr-prepare",
                    "scaffold",
                    "--bundle",
                    evidence,
                    "--content",
                    str(draft),
                    env=environment,
                )
                self.assertEqual(result.returncode, 0, result.stdout)
                output = json.loads(result.stdout)
                if selected:
                    missing_heading = {
                        **content,
                        "description": "A summary without the required template headings.",
                    }
                    draft.write_text(json.dumps(missing_heading))
                    invalid_heading = self.run_runner(
                        "mr-prepare",
                        "scaffold",
                        "--bundle",
                        evidence,
                        "--content",
                        str(draft),
                        env=environment,
                    )
                    self.assertNotEqual(invalid_heading.returncode, 0)
                    self.assertIn("template headings", invalid_heading.stdout)
                if failure:
                    self.assertIn(
                        "This does not mean no templates exist",
                        Path(output["markdown_path"]).read_text(),
                    )
                else:
                    final = self.run_runner(
                        "mr-prepare",
                        "finalize",
                        "--plan",
                        output["artifact_path"],
                        env={**environment, "FAKE_MR_DEFAULT_TEMPLATE": "Changed default template"},
                    )
                    self.assertNotEqual(final.returncode, 0)
                    self.assertIn("mr_project", final.stdout)
                content["template"]["id"] = "invented.md"
                draft.write_text(json.dumps(content))
                invalid = self.run_runner(
                    "mr-prepare",
                    "scaffold",
                    "--bundle",
                    evidence,
                    "--content",
                    str(draft),
                    env=environment,
                )
                self.assertNotEqual(invalid.returncode, 0)

    def test_mr_stable_publication_rolls_back_and_partial_run_is_not_success(self) -> None:
        from shared.references.portable_gitlab import contract, mr_publication

        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ):
            root = Path(temporary)
            os.environ["XDG_STATE_HOME"] = str(root / "state")
            _, state = self.fake_glab(root)
            environment = {
                "XDG_STATE_HOME": str(root / "state"),
                "PATH": f"{root}:{os.environ['PATH']}",
                "FAKE_GLAB_STATE": str(state),
                "FAKE_GLAB_LOG": str(root / "glab.log"),
            }
            prepared = self.run_runner(
                "mr-prepare",
                "prepare",
                "--url",
                "https://gitlab.example/group/project/-/merge_requests/7",
                env=environment,
            )
            evidence = json.loads(prepared.stdout)["items"][0]["artifact_path"]
            bundle = json.loads(Path(evidence).read_text())["payload"]
            content = self.mr_content(evidence)
            first = mr_publication.scaffold(Path(evidence), bundle, content)
            markdown = Path(first["markdown_path"])
            pointer = markdown.with_suffix(".json")
            previous = (markdown.read_bytes(), pointer.read_bytes())
            real_write = contract.write_bytes
            failed = False

            def fail_once(path: Path, data: bytes) -> None:
                nonlocal failed
                if path == markdown and not failed:
                    failed = True
                    raise OSError("simulated replacement failure")
                real_write(path, data)

            with patch.object(contract, "write_bytes", side_effect=fail_once):
                with self.assertRaises(contract.WorkflowError):
                    mr_publication.scaffold(
                        Path(evidence), bundle, {**content, "title": "A different proposed title"}
                    )
            self.assertEqual((markdown.read_bytes(), pointer.read_bytes()), previous)
            lock = markdown.parent / ".mr-publication.lock"
            self.assertFalse(lock.exists())
            with mr_publication.publication_lock(markdown.parent):
                with self.assertRaises(contract.WorkflowError):
                    mr_publication.scaffold(Path(evidence), bundle, content)
            partial = {**bundle, "retrieval_complete": False}
            source, _ = contract.write_artifact(markdown.parent, "evidence_snapshot", partial)
            result = mr_publication.scaffold(source, partial, content)
            self.assertEqual(result["status"], "incomplete")
            self.assertIsNone(result["markdown_path"])
            self.assertNotIn(str(markdown), result["chat"])
            self.assertEqual((markdown.read_bytes(), pointer.read_bytes()), previous)
            old_format = {
                "title": content["title"],
                "description": content["description"],
                "label_intent": {},
            }
            with self.assertRaisesRegex(contract.WorkflowError, "contract changed"):
                mr_publication.scaffold(Path(evidence), bundle, old_format)

    def test_release_prepare_inventory_artifacts_and_freshness(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "repository"
            repository.mkdir()
            git_env = fixture_git_env("Example Developer", "developer@example.invalid")
            for arguments in (
                ("init", "-q"),
                ("config", "commit.gpgsign", "false"),
                ("config", "tag.gpgsign", "false"),
                ("config", "user.email", "developer@example.invalid"),
                ("config", "user.name", "Example Developer"),
            ):
                subprocess.run(
                    ["git", *arguments],
                    cwd=repository,
                    env=git_env,
                    check=True,
                    capture_output=True,
                )
            source = repository / "release.txt"
            source.write_text("base\n", encoding="utf-8")
            subprocess.run(["git", "add", "release.txt"], cwd=repository, env=git_env, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "base"], cwd=repository, env=git_env, check=True
            )
            subprocess.run(["git", "tag", "v1.0.0"], cwd=repository, env=git_env, check=True)
            base_sha = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repository, env=git_env, text=True
            ).strip()
            source.write_text("base\ndirect\n", encoding="utf-8")
            subprocess.run(
                ["git", "commit", "-qam", "fix direct behavior"],
                cwd=repository,
                env=git_env,
                check=True,
            )
            source.write_text("base\ndirect\nassociated\n", encoding="utf-8")
            subprocess.run(
                ["git", "commit", "-qam", "add associated behavior"],
                cwd=repository,
                env=git_env,
                check=True,
            )
            head_sha = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repository, env=git_env, text=True
            ).strip()

            _glab, state = self.fake_glab(root)
            environment = {
                "XDG_STATE_HOME": str(root / "state"),
                "PATH": f"{root}:{os.environ['PATH']}",
                "FAKE_GLAB_STATE": str(state),
                "FAKE_GLAB_LOG": str(root / "glab.log"),
                "FAKE_HEAD_SHA": head_sha,
                "FAKE_ASSOCIATED_SHA": head_sha,
                "FAKE_COMPONENT_DESCRIPTION": "Closes #21, follows up #22, and documents #23.",
            }
            target = "https://gitlab.example/group/project/-/merge_requests/7"
            prepared = self.run_runner(
                "release-prepare", "prepare", "--url", target, env=environment
            )
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            evidence = json.loads(prepared.stdout)["items"][0]["artifact_path"]
            inventory_result = self.run_runner(
                "release-prepare",
                "inventory",
                "--evidence",
                evidence,
                "--repo-root",
                str(repository),
                env=environment,
            )
            self.assertEqual(inventory_result.returncode, 0, inventory_result.stderr)
            inventory = json.loads(inventory_result.stdout)
            self.assertEqual(inventory["previous_ref"], "v1.0.0")
            sha_inventory_result = self.run_runner(
                "release-prepare",
                "inventory",
                "--evidence",
                evidence,
                "--repo-root",
                str(repository),
                "--previous-ref",
                base_sha,
                env=environment,
            )
            self.assertEqual(sha_inventory_result.returncode, 0, sha_inventory_result.stderr)
            sha_inventory = json.loads(sha_inventory_result.stdout)
            self.assertEqual(sha_inventory["previous_ref"], base_sha)
            self.assertEqual(sha_inventory["previous_sha"], base_sha)
            self.assertEqual(
                inventory["counts"],
                {
                    "commits": 2,
                    "merge_requests": 1,
                    "direct_commits": 1,
                    "contributors": 1,
                    "reviewers": 0,
                    "milestone_candidates": 0,
                    "work_item_candidates": 3,
                    "gaps": 0,
                    "errors": 0,
                    "warnings": 0,
                },
            )

            content = root / "release-content.json"
            content.write_text(
                json.dumps(
                    {
                        "title": "Prepare reliable release publication artifacts",
                        "description": "### Compatibility and migration\n\n- Migration: none\n",
                        "version": "1.1.0",
                        "announcement": "Three verified release outcomes.",
                        "illustration_prompt": "Horizontal 16:9 editorial illustration without text or logos.",
                        "milestone_title": "Release 1.1.0",
                        "contributors": ["Example Developer"],
                        "reviewers": [],
                        "illustration_style": {
                            "preset": "literary",
                            "reference": "A restrained technical editorial",
                            "custom": None,
                        },
                        "work_items": [
                            {
                                "project_id": 19,
                                "iid": 21,
                                "action": "close",
                                "rationale": "Delivered in this release.",
                                "uncertain": False,
                                "comment": None,
                            },
                            {
                                "project_id": 19,
                                "iid": 22,
                                "action": "comment",
                                "rationale": "Needs a release reference.",
                                "uncertain": True,
                                "comment": "Released in v1.1.0; follow-up remains open.",
                            },
                            {
                                "project_id": 19,
                                "iid": 23,
                                "action": "no_action",
                                "rationale": "Documentation reference only.",
                                "uncertain": False,
                                "comment": None,
                            },
                        ],
                        "label_intent": {
                            "change_type": "release",
                            "workflow_state": None,
                            "urgency": None,
                            "impact": None,
                            "compatibility": "minor",
                            "origin": None,
                        },
                    }
                ),
                encoding="utf-8",
            )
            scaffolded = self.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory["artifact_path"],
                "--content",
                str(content),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            scaffold = json.loads(scaffolded.stdout)
            self.assertEqual(len(scaffold["companions"]), 3)
            self.assertTrue(all(Path(item["path"]).is_file() for item in scaffold["companions"]))
            stable_markdown = Path(scaffold["markdown_path"])
            stable_plan = Path(scaffold["plan_path"])
            self.assertEqual(stable_markdown.name, "release-publication.md")
            self.assertEqual(stable_plan.name, "release-publication.json")
            self.assertEqual(stable_markdown.parent, stable_plan.parent)
            self.assertEqual(
                json.loads(stable_plan.read_text(encoding="utf-8"))["binding"],
                scaffold["binding"],
            )
            plan = scaffold["artifact_path"]
            pointer_payload = json.loads(stable_plan.read_text(encoding="utf-8"))
            self.assertEqual(pointer_payload["plan_path"], plan)
            plan_document = json.loads(Path(plan).read_text(encoding="utf-8"))
            self.assertEqual(plan_document["schema"], "portable-gitlab/publication_plan/v2")
            plan_payload = plan_document["payload"]
            self.assertTrue(
                all(
                    request["command"] is None
                    or request["command"].startswith("# execution-status=not_run\n")
                    for request in plan_payload["requests"]
                )
            )
            self.assertEqual(plan_payload["stage"], "pre_merge")
            self.assertEqual(plan_payload["release_content"]["contributors"], ["Example Developer"])
            self.assertEqual(plan_payload["label_review"]["add"], ["ship-ready", "next-compatible"])
            markdown_value = stable_markdown.read_text(encoding="utf-8")
            self.assertIn("external_mutations=false", markdown_value)
            self.assertIn(
                "glab mr update 7 -R https://gitlab.example/group/project", markdown_value
            )
            self.assertIn(
                "glab mr note create 7 -R https://gitlab.example/group/project", markdown_value
            )
            announcement = next(
                request
                for request in scaffold["requests"]
                if request["id"] == "publish-announcement"
            )
            self.assertIn("--attach", announcement["command"])
            self.assertNotIn("--unique", announcement["command"])
            self.assertIn("not deduplicated by glab", markdown_value)
            self.assertIn(
                f"glab mr merge 7 -R https://gitlab.example/group/project --sha {head_sha}",
                markdown_value,
            )
            request_assets = [
                Path(asset["path"])
                for request in scaffold["requests"]
                for asset in request["assets"]
            ]
            self.assertTrue(request_assets)
            self.assertTrue(all(path.parent.name == "release_requests" for path in request_assets))
            self.assertTrue(
                all(
                    path.name.startswith(hashlib.sha256(path.read_bytes()).hexdigest())
                    for path in request_assets
                )
            )
            missing_binding = self.run_runner(
                "release-prepare", "finalize", "--plan", str(stable_plan), env=environment
            )
            self.assertEqual(missing_binding.returncode, 2)
            self.assertIn("--expected-binding", missing_binding.stdout)
            finalized = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env=environment,
            )
            self.assertEqual(finalized.returncode, 0, finalized.stdout + finalized.stderr)

            first_markdown = stable_markdown.read_text(encoding="utf-8")
            content_value = json.loads(content.read_text(encoding="utf-8"))
            content_value["title"] = "Prepare updated release publication artifacts"
            content.write_text(json.dumps(content_value), encoding="utf-8")
            replacement_result = self.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory["artifact_path"],
                "--content",
                str(content),
                env=environment,
            )
            self.assertEqual(replacement_result.returncode, 0, replacement_result.stderr)
            replacement = json.loads(replacement_result.stdout)
            self.assertEqual(Path(replacement["markdown_path"]), stable_markdown)
            self.assertEqual(Path(replacement["plan_path"]), stable_plan)
            self.assertNotEqual(stable_markdown.read_text(encoding="utf-8"), first_markdown)
            superseded = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                plan,
                "--expected-binding",
                scaffold["binding"],
                env=environment,
            )
            self.assertEqual(superseded.returncode, 2)
            self.assertIn("superseded", superseded.stdout)
            wrong_binding = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env=environment,
            )
            self.assertEqual(wrong_binding.returncode, 2)
            self.assertIn("binding is stale", wrong_binding.stdout)
            scaffold = replacement
            plan = replacement["artifact_path"]

            subprocess.run(["git", "tag", "v1.1.0"], cwd=repository, check=True)
            stale = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env=environment,
            )
            self.assertEqual(stale.returncode, 2, stale.stderr)
            self.assertIn("release_inventory", json.loads(stale.stdout)["result"]["changed"])
            subprocess.run(["git", "tag", "-d", "v1.1.0"], cwd=repository, check=True)

            companion = Path(scaffold["companions"][0]["path"])
            companion.write_text("modified", encoding="utf-8")
            modified = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env=environment,
            )
            self.assertEqual(modified.returncode, 2)
            self.assertEqual(json.loads(modified.stdout)["status"], "error")

            current_plan_payload = json.loads(Path(plan).read_text(encoding="utf-8"))["payload"]
            companion_value = next(
                item["content"]
                for item in current_plan_payload["companions"]
                if companion.name.endswith(item["name"])
            )
            companion.write_text(companion_value, encoding="utf-8")
            participant_stale = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env={
                    **environment,
                    "FAKE_APPROVED_BY": json.dumps(
                        [{"user": {"username": "new-reviewer", "name": "New Reviewer"}}]
                    ),
                },
            )
            self.assertEqual(participant_stale.returncode, 2)
            self.assertIn(
                "release_inventory", json.loads(participant_stale.stdout)["result"]["changed"]
            )

            merge_sha = "d" * 40
            unapplied = self.run_runner(
                "release-prepare",
                "post-merge",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env={**environment, "FAKE_MR_STATE": "merged", "FAKE_MERGE_SHA": merge_sha},
            )
            self.assertEqual(unapplied.returncode, 2)
            self.assertIn("does not match the approved", unapplied.stdout)
            merged_environment = {
                **environment,
                "FAKE_MR_STATE": "merged",
                "FAKE_MERGE_SHA": merge_sha,
                "FAKE_MR_TITLE": "Prepare updated release publication artifacts",
                "FAKE_MR_DESCRIPTION": "### Compatibility and migration\n\n- Migration: none\n",
                "FAKE_MR_LABELS": json.dumps(["ship-ready", "next-compatible"]),
                "FAKE_MILESTONE_TITLE": "Release 1.1.0",
            }
            merge_command = next(
                request["command"]
                for request in current_plan_payload["requests"]
                if request["command"] is not None and " glab mr merge " in request["command"]
            )
            executed_merge = subprocess.run(
                ["sh", "-c", merge_command],
                cwd=repository,
                env=environment,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(
                executed_merge.returncode, 0, executed_merge.stdout + executed_merge.stderr
            )
            wrong_tag = self.run_runner(
                "release-prepare",
                "post-merge",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env={
                    **merged_environment,
                    "FAKE_TAGS": json.dumps([{"name": "v1.1.0", "commit": {"id": "e" * 40}}]),
                },
            )
            self.assertEqual(wrong_tag.returncode, 2)
            self.assertIn("different commit", wrong_tag.stdout)
            post_merged = self.run_runner(
                "release-prepare",
                "post-merge",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                scaffold["binding"],
                env=merged_environment,
            )
            self.assertEqual(post_merged.returncode, 0, post_merged.stdout + post_merged.stderr)
            post_result = json.loads(post_merged.stdout)
            self.assertEqual(post_result["stage"], "post_merge")
            self.assertEqual(post_result["post_merge_sha"], merge_sha)
            post_document = json.loads(
                Path(post_result["artifact_path"]).read_text(encoding="utf-8")
            )
            self.assertEqual(post_document["payload"]["post_merge_sha"], merge_sha)
            post_markdown = Path(post_result["markdown_path"]).read_text(encoding="utf-8")
            self.assertIn(f"glab release create v1.1.0 --ref {merge_sha}", post_markdown)
            self.assertIn("--method PUT projects/19/issues/21", post_markdown)
            self.assertIn("--method POST projects/19/issues/22/notes", post_markdown)
            self.assertEqual(post_markdown.count("--silent"), 2)
            self.assertIn("Documentation reference only.", post_markdown)
            self.assertNotIn("projects/19/issues/23 --header", post_markdown)
            post_finalized = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                post_result["binding"],
                env=merged_environment,
            )
            self.assertEqual(
                post_finalized.returncode, 0, post_finalized.stdout + post_finalized.stderr
            )
            refreshed_content = root / "refreshed-release-content.json"
            refreshed_content_value = json.loads(content.read_text(encoding="utf-8"))
            refreshed_content_value["reviewers"] = ["@new-reviewer"]
            refreshed_content.write_text(json.dumps(refreshed_content_value), encoding="utf-8")
            changed_participants_environment = {
                **merged_environment,
                "FAKE_APPROVED_BY": json.dumps(
                    [{"user": {"username": "new-reviewer", "name": "New Reviewer"}}]
                ),
            }
            participant_refresh = self.run_runner(
                "release-prepare",
                "post-merge",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                post_result["binding"],
                "--content",
                str(refreshed_content),
                env=changed_participants_environment,
            )
            self.assertEqual(
                participant_refresh.returncode,
                0,
                participant_refresh.stdout + participant_refresh.stderr,
            )
            participant_result = json.loads(participant_refresh.stdout)
            participant_document = json.loads(
                Path(participant_result["artifact_path"]).read_text(encoding="utf-8")
            )
            self.assertEqual(
                participant_document["payload"]["release_content"]["reviewers"],
                ["@new-reviewer"],
            )
            participant_finalized = self.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                participant_result["binding"],
                env=changed_participants_environment,
            )
            self.assertEqual(
                participant_finalized.returncode,
                0,
                participant_finalized.stdout + participant_finalized.stderr,
            )
            refreshed_post = self.run_runner(
                "release-prepare",
                "post-merge",
                "--plan",
                str(stable_plan),
                "--expected-binding",
                participant_result["binding"],
                env=changed_participants_environment,
            )
            self.assertEqual(
                refreshed_post.returncode, 0, refreshed_post.stdout + refreshed_post.stderr
            )
            self.assertEqual(json.loads(refreshed_post.stdout)["stage"], "post_merge")

    def test_release_stable_publication_rolls_back_pointer_failure(self) -> None:
        from shared.references.portable_gitlab import contract

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stable_markdown = root / "release-publication.md"
            stable_plan = root / "release-publication.json"
            stable_markdown.write_text("previous markdown", encoding="utf-8")
            stable_plan.write_text('{"previous":true}', encoding="utf-8")
            previous = (stable_markdown.read_bytes(), stable_plan.read_bytes())

            with (
                patch.object(contract, "write_json", side_effect=OSError("simulated failure")),
                self.assertRaisesRegex(OSError, "simulated failure"),
            ):
                contract.publish_stable_release(
                    root,
                    root / "artifacts" / "publication_plan" / f"{'a' * 64}.json",
                    "a" * 64,
                    "b" * 64,
                    "replacement markdown",
                )

            self.assertEqual((stable_markdown.read_bytes(), stable_plan.read_bytes()), previous)
            self.assertFalse((root / ".release-publication.lock").exists())

    def test_publication_plan_uses_english_human_prose(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py",
            "portable_gitlab_publication_prose",
        )
        markdown = module.publication_markdown(
            {
                "target": {"url": "https://gitlab.example/group/project/-/issues/7"},
                "base_sha": None,
                "start_sha": None,
                "head_sha": None,
                "retrieval_complete": False,
            },
            {"title": "Title", "description": "Description"},
        )
        self.assertIn("# Verified publication plan", markdown)
        self.assertIn("- Collection completeness: partial", markdown)
        self.assertIn("## Proposed text", markdown)
        self.assertIn("### Title\n\nTitle", markdown)
        self.assertIn("### Description\n\nDescription", markdown)
        self.assertNotRegex(markdown, r"[А-Яа-яЁё]")

    def test_semantic_label_review_uses_catalog_meaning_not_fixed_names(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py",
            "portable_gitlab_label_semantics",
        )
        bundle = {
            "object": {
                "labels": ["team-owned", "kind/feature", "legacy release"],
            },
            "labels": {
                "items": [
                    {"name": "team-owned", "description": "Team routing"},
                    {"name": "kind/feature", "description": None},
                    {"name": "legacy release", "description": None},
                    {
                        "name": "customer-defect",
                        "description": "semantic-role: change_type; semantic-value: bug",
                    },
                    {"name": "risk/high", "description": None},
                    {
                        "name": "compatible-fix",
                        "description": "semantic-role=compatibility; semantic-value=patch",
                    },
                ],
                "complete": True,
            },
        }
        intent = {
            "change_type": "bug",
            "workflow_state": None,
            "urgency": None,
            "impact": "high",
            "compatibility": "patch",
            "origin": "external",
        }
        result = module.review_labels(bundle, intent)

        self.assertTrue(result["complete"])
        self.assertEqual(result["add"], ["customer-defect", "risk/high", "compatible-fix"])
        self.assertEqual(result["remove"], ["kind/feature"])
        self.assertEqual(
            result["proposed"],
            ["team-owned", "legacy release", "customer-defect", "risk/high", "compatible-fix"],
        )
        self.assertIn("legacy release", result["proposed"])
        origin = next(item for item in result["decisions"] if item["role"] == "origin")
        self.assertEqual(origin["action"], "unsupported")

        ambiguous = json.loads(json.dumps(bundle))
        ambiguous["labels"]["items"].append(
            {
                "name": "another-defect",
                "description": "semantic-role: change_type; semantic-value: bug",
            }
        )
        unresolved = module.review_labels(ambiguous, intent)
        self.assertFalse(unresolved["complete"])
        self.assertNotIn("customer-defect", unresolved["add"])
        self.assertNotIn("kind/feature", unresolved["remove"])

    def test_release_content_requires_exact_inventory_choices(self) -> None:
        from shared.references.portable_gitlab import contract

        inventory = {
            "previous_ref": "v1.0.0",
            "contributors": [{"display": "@author"}],
            "reviewers": [{"username": "reviewer"}],
            "work_item_candidates": [{"project_id": 19, "iid": 21}],
        }
        content = {
            "title": "Release 1.1.0",
            "description": "Release notes",
            "version": "1.1.0",
            "announcement": "Release announcement",
            "illustration_prompt": "A precise editorial illustration",
            "label_intent": {
                "change_type": "release",
                "workflow_state": None,
                "urgency": None,
                "impact": None,
                "compatibility": "minor",
                "origin": None,
            },
            "milestone_title": "Release 1.1.0",
            "contributors": ["@author"],
            "reviewers": ["@reviewer"],
            "illustration_style": {
                "preset": "literary",
                "reference": "Technical editorial",
                "custom": None,
            },
            "work_items": [
                {
                    "project_id": 19,
                    "iid": 21,
                    "action": "comment",
                    "rationale": "Keep open for verification.",
                    "uncertain": True,
                    "comment": "Released; verification remains.",
                }
            ],
        }
        self.assertTrue(contract.release_content_is_valid(content, inventory))

        mutations: tuple[Callable[[dict[str, Any]], object], ...] = (
            lambda value: value["contributors"].append("unknown"),
            lambda value: value["reviewers"].append("@unknown"),
            lambda value: value["work_items"].append(dict(value["work_items"][0])),
            lambda value: value["work_items"][0].update({"iid": 22}),
            lambda value: value["work_items"][0].update({"comment": None}),
            lambda value: value["illustration_style"].update({"reference": None}),
        )
        for mutate in mutations:
            invalid = json.loads(json.dumps(content))
            mutate(invalid)
            self.assertFalse(contract.release_content_is_valid(invalid, inventory))

        for version, compatibility in (
            ("1.0.1", "minor"),
            ("1.2.0", "minor"),
            ("2.0.0", "minor"),
            ("1.1.0-alpha.1", "minor"),
            ("1.1.0+build.1", "minor"),
        ):
            with self.subTest(version=version, compatibility=compatibility):
                invalid = json.loads(json.dumps(content))
                invalid["version"] = version
                invalid["label_intent"]["compatibility"] = compatibility
                self.assertFalse(contract.release_content_is_valid(invalid, inventory))

        first_release = json.loads(json.dumps(content))
        first_release["version"] = "1.0.0"
        first_release["label_intent"]["compatibility"] = "major"
        self.assertTrue(
            contract.release_content_is_valid(first_release, {**inventory, "previous_ref": None})
        )
        self.assertFalse(
            contract.release_content_is_valid(content, {**inventory, "previous_ref": "v0.9.0"})
        )
        sha_boundary = {**inventory, "previous_ref": "a" * 40}
        self.assertTrue(contract.release_content_is_valid(content, sha_boundary))
        sha_patch = json.loads(json.dumps(content))
        sha_patch["version"] = "3.7.9"
        sha_patch["label_intent"]["compatibility"] = "patch"
        self.assertTrue(contract.release_content_is_valid(sha_patch, sha_boundary))
        self.assertFalse(
            contract.release_content_is_valid(content, {**inventory, "previous_ref": "a" * 39})
        )

    def test_collection_identity_is_shared_and_issue_discussions_are_required(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_identity"
        )
        target = {
            "url": "https://gitlab.example/group/project/-/issues/7",
            "hostname": "gitlab.example",
            "project_path": "group/project",
            "kind": "issues",
            "iid": 7,
        }
        calls: list[str] = []

        def fake(_hostname: str, endpoint: str) -> object:
            calls.append(endpoint)
            if endpoint.startswith("projects/group%2Fproject"):
                return {"id": 19}
            if endpoint == "projects/19/issues/7":
                return {"iid": 7, "labels": [], "updated_at": "2026-01-01T00:00:00Z"}
            if endpoint.startswith("projects/19/issues/7/discussions"):
                raise module.WorkflowError("page unavailable")
            return []

        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict(os.environ, {"XDG_STATE_HOME": temporary}),
            patch.object(module, "glab_json", side_effect=fake),
        ):
            first = module.collect(target, "task-triage")
            second = module.collect(target, "task-review")
        self.assertEqual(first["artifact_root"], second["artifact_root"])
        self.assertFalse(first["retrieval_complete"])
        self.assertIn("projects/19/issues/7/discussions?per_page=100&page=1", calls)

    def test_mr_requires_exact_refs_and_head_filtered_pipelines(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_sha"
        )
        target = {
            "url": "https://gitlab.example/group/project/-/merge_requests/7",
            "hostname": "gitlab.example",
            "project_path": "group/project",
            "kind": "merge_requests",
            "iid": 7,
        }
        calls: list[str] = []

        def fake(_hostname: str, endpoint: str) -> object:
            calls.append(endpoint)
            if endpoint.startswith("projects/group%2Fproject"):
                return {"id": 19}
            if endpoint == "projects/19/merge_requests/7":
                return {
                    "iid": 7,
                    "labels": [],
                    "diff_refs": {"base_sha": "a", "start_sha": "b", "head_sha": "c"},
                }
            if endpoint == "projects/19/merge_requests/7/changes":
                return {
                    "changes": [],
                    "diff_refs": {"base_sha": "a", "start_sha": "b", "head_sha": "c"},
                }
            if endpoint.startswith("projects/19/merge_requests/7/commits"):
                return [{"id": "c"}]
            return []

        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict(os.environ, {"XDG_STATE_HOME": temporary}),
            patch.object(module, "glab_json", side_effect=fake),
        ):
            bundle = module.collect(target, "task-review")
        self.assertTrue(bundle["retrieval_complete"])
        self.assertIn("projects/19/pipelines?sha=c&per_page=100&page=1", calls)
        self.assertNotIn("projects/19/merge_requests/7/pipelines?per_page=100&page=1", calls)
        self.assertIn("projects/19/merge_requests/7/commits?per_page=100&page=1", calls)
        self.assertNotIn("applicable", bundle["pipelines"])

    def test_release_profiles_skip_pipeline_collection(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_release"
        )
        target = {
            "url": "https://gitlab.example/group/project/-/merge_requests/7",
            "hostname": "gitlab.example",
            "project_path": "group/project",
            "kind": "merge_requests",
            "iid": 7,
        }
        calls: list[str] = []

        def fake(_hostname: str, endpoint: str) -> object:
            calls.append(endpoint)
            if endpoint.startswith("projects/group%2Fproject"):
                return {
                    "id": 19,
                    "only_allow_merge_if_all_discussions_are_resolved": True,
                }
            if endpoint == "projects/19/merge_requests/7":
                return {
                    "iid": 7,
                    "labels": [],
                    "diff_refs": {"base_sha": "a", "start_sha": "b", "head_sha": "c"},
                }
            if endpoint == "projects/19/merge_requests/7/changes":
                return {
                    "changes": [],
                    "diff_refs": {"base_sha": "a", "start_sha": "b", "head_sha": "c"},
                }
            if endpoint.startswith("projects/19/merge_requests/7/commits"):
                return [{"id": "c"}]
            return []

        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict(os.environ, {"XDG_STATE_HOME": temporary}),
            patch.object(module, "glab_json", side_effect=fake),
        ):
            bundle = module.collect(target, "release-review")
        self.assertTrue(bundle["retrieval_complete"])
        self.assertNotIn("projects/19/pipelines?sha=c&per_page=100&page=1", calls)
        self.assertFalse(bundle["pipelines"]["applicable"])
        self.assertEqual(bundle["pipelines"]["items"], [])
        self.assertTrue(bundle["pipelines"]["complete"])
        self.assertEqual(
            bundle["merge_policy"],
            {"all_threads_resolved": True, "complete": True, "reason": None},
        )

    def test_collect_pipeline_jobs_redacts_traces_and_traverses_downstreams(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_jobs"
        )
        calls: list[str] = []

        def fake(_hostname: str, endpoint: str, **_kwargs: object) -> object:
            calls.append(endpoint)
            if endpoint.startswith("projects/19/pipelines/41/jobs"):
                items: list[object] = [
                    {"id": 51, "name": "policy", "stage": "verify", "status": "failed"}
                ]
            elif endpoint.startswith("projects/19/pipelines/41/bridges"):
                items = [
                    {
                        "id": 52,
                        "name": "downstream",
                        "stage": "verify",
                        "status": "success",
                        "downstream_pipeline": {"id": 42, "project_id": 23},
                    }
                ]
            elif endpoint.startswith("projects/23/pipelines/42/jobs"):
                items = [{"id": 53, "name": "lint", "stage": "test", "status": "success"}]
            else:
                items = []
            return {"items": items, "complete": True, "errors": [], "truncated": False}

        with (
            patch.object(module, "paginated", side_effect=fake),
            patch.object(
                module,
                "glab_text",
                return_value=(
                    (
                        "Approval count is insufficient\n"
                        "token=hidden-value\n"
                        "Authorization: Bearer bearer-value\n"
                        "AWS_ACCESS_KEY_ID=cloud-value\n"
                        "https://user:url-value@example.invalid/path\n"
                        "postgresql://user:database-value@example.invalid/db\n"
                        '{"password":"json-value"}\n'
                        "-----BEGIN PRIVATE KEY-----\nprivate-value\n-----END PRIVATE KEY-----\n"
                    ),
                    True,
                ),
            ),
        ):
            evidence = module.collect_pipeline_jobs("gitlab.example", 19, {"id": 41})
        self.assertTrue(evidence["complete"])
        self.assertEqual(len(evidence["pipelines"]), 2)
        trace = evidence["pipelines"][0]["jobs"][0]["trace"]
        self.assertIn("Approval count is insufficient", trace["excerpt"])
        self.assertIn("token=[REDACTED]", trace["excerpt"])
        for secret in (
            "hidden-value",
            "bearer-value",
            "cloud-value",
            "url-value",
            "database-value",
            "json-value",
            "private-value",
        ):
            self.assertNotIn(secret, trace["excerpt"])
        self.assertIn("Authorization: [REDACTED]", trace["excerpt"])
        self.assertIn("AWS_ACCESS_KEY_ID=[REDACTED]", trace["excerpt"])
        self.assertIn("https://[REDACTED]@example.invalid/path", trace["excerpt"])
        self.assertIn("postgresql://[REDACTED]@example.invalid/db", trace["excerpt"])
        self.assertIn('{"password":"[REDACTED]"}', trace["excerpt"])
        self.assertIn("[REDACTED PRIVATE KEY]", trace["excerpt"])
        self.assertIn("projects/23/pipelines/42/jobs", calls)

    def test_gitlab_trace_completeness_requires_confirmed_full_range(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_trace_range"
        )

        def response(content_range: str, body: bytes) -> bytes:
            return (
                b"HTTP/2 206 Partial Content\r\n"
                + f"Content-Range: {content_range}\r\n\r\n".encode()
                + body
            )

        self.assertEqual(module.parse_glab_trace(response("bytes 4-7/8", b"tail")), ("tail", False))
        self.assertEqual(module.parse_glab_trace(response("bytes 0-3/4", b"full")), ("full", True))
        self.assertEqual(
            module.parse_glab_trace(b"HTTP/1.1 200 OK\r\n\r\nwhole", tail_dropped=True),
            ("whole", False),
        )

        def paginated(_hostname: str, endpoint: str, **_kwargs: object) -> dict[str, object]:
            items: list[object] = (
                [{"id": 7, "name": "policy", "status": "failed"}]
                if endpoint.endswith("/jobs")
                else []
            )
            return {"items": items, "complete": True, "errors": [], "truncated": False}

        with (
            patch.object(module, "paginated", side_effect=paginated),
            patch.object(module, "glab_text", return_value=("tail", False)),
        ):
            evidence = module.collect_pipeline_jobs("gitlab.example", 19, {"id": 41})
        self.assertTrue(evidence["complete"])
        self.assertFalse(evidence["truncated"])
        trace = evidence["pipelines"][0]["jobs"][0]["trace"]
        self.assertFalse(trace["complete"])
        self.assertTrue(trace["truncated"])

    def test_collect_pipeline_jobs_marks_trace_limit_overflow_truncated_without_fatal_error(
        self,
    ) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_trace_budget"
        )
        failed: list[object] = [
            {"id": job, "name": f"job-{job}", "stage": "verify", "status": "failed"}
            for job in range(1, module.MAX_CI_TRACES + 2)
        ]

        def paginated(_hostname: str, endpoint: str, **_kwargs: object) -> dict[str, object]:
            items: list[object] = failed if endpoint.endswith("/jobs") else []
            return {"items": items, "complete": True, "errors": [], "truncated": False}

        with (
            patch.object(module, "paginated", side_effect=paginated),
            patch.object(module, "glab_text", return_value=("tail", False)),
        ):
            evidence = module.collect_pipeline_jobs("gitlab.example", 19, {"id": 41})

        pipeline = evidence["pipelines"][0]
        self.assertTrue(pipeline["complete"])
        self.assertEqual(pipeline["errors"], [])
        self.assertFalse(evidence["complete"])
        self.assertTrue(evidence["truncated"])
        self.assertEqual(
            pipeline["jobs"][0]["trace"],
            {
                "complete": False,
                "truncated": True,
                "excerpt": "tail",
                "sha256": hashlib.sha256(b"tail").hexdigest(),
            },
        )
        self.assertEqual(
            pipeline["jobs"][-1]["trace"],
            {"complete": False, "truncated": True, "excerpt": "", "sha256": None},
        )

    @unittest.skipUnless(os.name == "posix", "POSIX process streaming test")
    def test_gitlab_trace_streaming_preserves_other_separator_in_body(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_lf_headers"
        )
        response = b"HTTP/1.1 200 OK\nContent-Type: text/plain\n\nfirst\r\n\r\nsecond"

        stdout, _stderr, tail_dropped = module.streamed_glab_trace(
            [sys.executable, "-c", f"import os; os.write(1, {response!r})"]
        )

        self.assertEqual(module.parse_glab_trace(stdout), ("first\r\n\r\nsecond", True))
        self.assertFalse(tail_dropped)

    @unittest.skipUnless(os.name == "posix", "POSIX process streaming test")
    def test_gitlab_trace_streaming_accepts_exact_header_body_and_crlf_limits(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py",
            "canonical_gitlab_trace_boundary",
        )
        prefix = b"HTTP/1.1 200 OK\r\n"
        headers = prefix + b"x" * (module.MAX_TRACE_HEADER_BYTES - len(prefix))
        body = b"y" * module.MAX_TRACE_BYTES
        command = (
            "import os; "
            f"prefix={prefix!r}; "
            f"os.write(1, prefix + b'x' * ({module.MAX_TRACE_HEADER_BYTES} - len(prefix)) "
            f"+ b'\\r\\n\\r\\n' + b'y' * {module.MAX_TRACE_BYTES})"
        )

        stdout, _stderr, tail_dropped = module.streamed_glab_trace([sys.executable, "-c", command])

        self.assertEqual(module.split_glab_trace_response(stdout), (headers, body))
        self.assertFalse(tail_dropped)

    @unittest.skipUnless(os.name == "posix", "POSIX process streaming test")
    def test_gitlab_trace_streaming_keeps_the_last_bounded_tail_bytes(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_trace_tail"
        )
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            executable = directory / "glab"
            executable.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "sys.stdout.buffer.write(\n"
                "    b'HTTP/1.1 200 OK\\r\\n\\r\\nstale head\\n' + b'x' * 65540 + b'latest failure\\n'\n"
                ")\n",
                encoding="utf-8",
            )
            executable.chmod(0o755)
            with patch.object(module.shutil, "which", return_value=str(executable)):
                text, complete = module.glab_text("gitlab.example", "projects/19/jobs/7/trace")

        self.assertFalse(complete)
        self.assertEqual(len(text.encode()), module.MAX_TRACE_BYTES)
        self.assertTrue(text.endswith("latest failure\n"))
        self.assertFalse(text.startswith("stale"))

    @unittest.skipUnless(os.name == "posix", "POSIX process group test")
    def test_stop_process_group_kills_descendant_after_leader_exits(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_dead_leader"
        )
        with tempfile.TemporaryDirectory() as temporary:
            pid_path = Path(temporary) / "descendant-pid"
            command = (
                "import os, pathlib, time; "
                "pid = os.fork(); "
                f"path = pathlib.Path({str(pid_path)!r}); "
                "pid == 0 and path.write_text(str(os.getpid())); "
                "pid != 0 and [time.sleep(0.01) for _ in iter(path.exists, True)]; "
                "pid != 0 and os._exit(0); "
                "time.sleep(10)"
            )
            process = subprocess.Popen(
                [sys.executable, "-c", command],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
            try:
                process.wait(timeout=2)
                descendant_pid = int(pid_path.read_text(encoding="utf-8"))
                os.kill(descendant_pid, 0)

                started = time.monotonic()
                module.stop_process_group(process)

                self.assertLess(time.monotonic() - started, 2)
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    try:
                        os.kill(descendant_pid, 0)
                    except ProcessLookupError:
                        break
                    status_path = Path(f"/proc/{descendant_pid}/stat")
                    if status_path.exists():
                        try:
                            if status_path.read_text().split()[2] == "Z":
                                break
                        except FileNotFoundError:
                            break
                    time.sleep(0.01)
                else:
                    self.fail("descendant remained alive after process-group cleanup")
            finally:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)

    def test_stop_process_group_reports_unreapable_process_and_preserves_primary(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py",
            "canonical_gitlab_unreapable",
        )

        class UnreapableProcess:
            pid = 1234
            stdout = io.BytesIO()
            stderr = io.BytesIO()

            def __init__(self) -> None:
                self.wait_timeouts: list[float] = []

            def wait(self, timeout: float) -> int:
                self.wait_timeouts.append(timeout)
                raise subprocess.TimeoutExpired("glab", timeout)

            def kill(self) -> None:
                pass

        process = UnreapableProcess()
        with (
            patch.object(module.subprocess, "Popen", return_value=process),
            patch.object(module.selectors, "DefaultSelector", side_effect=NotImplementedError),
            patch.object(module.os, "killpg"),
        ):
            with self.assertRaisesRegex(module.WorkflowError, "could not be reaped") as raised:
                module.streamed_glab_trace(["glab"])

        self.assertEqual(
            process.wait_timeouts,
            [module.PROCESS_CLEANUP_TIMEOUT_SECONDS] * 2,
        )
        self.assertIsInstance(raised.exception.__cause__, module.WorkflowError)
        self.assertIn("streaming is unavailable", str(raised.exception.__cause__))
        self.assertIsInstance(raised.exception.__cause__.__cause__, NotImplementedError)

    @unittest.skipUnless(os.name == "posix", "POSIX process streaming test")
    def test_gitlab_trace_streaming_enforces_limit_and_cleans_up_timeout(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_streaming"
        )
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            executable = directory / "glab"
            executable.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "sys.stdout.buffer.write(b'HTTP/1.1 200 OK\\r\\n\\r\\nhead\\n' + b'x' * 65537)\n",
                encoding="utf-8",
            )
            executable.chmod(0o755)
            with patch.object(module.shutil, "which", return_value=str(executable)):
                text, complete = module.glab_text("gitlab.example", "projects/19/jobs/7/trace")
            self.assertFalse(complete)
            self.assertEqual(len(text.encode()), module.MAX_TRACE_BYTES)
            self.assertFalse(text.startswith("head"))

            pid_path = directory / "pid"
            executable.write_text(
                "#!/usr/bin/env python3\n"
                "import os, time\n"
                "from pathlib import Path\n"
                f"Path({str(pid_path)!r}).write_text(str(os.getpid()))\n"
                "time.sleep(10)\n",
                encoding="utf-8",
            )
            with (
                patch.object(module.shutil, "which", return_value=str(executable)),
                patch.object(module, "TRACE_TIMEOUT_SECONDS", 2.0),
            ):
                with self.assertRaisesRegex(module.WorkflowError, "timed out"):
                    module.glab_text("gitlab.example", "projects/19/jobs/7/trace")
            pid = int(pid_path.read_text(encoding="utf-8"))
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_gitlab_trace_streaming_reports_unsupported_capability(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_no_streaming"
        )
        with (
            patch.object(module.shutil, "which", return_value="/usr/bin/glab"),
            patch.object(module.os, "name", "nt"),
        ):
            with self.assertRaisesRegex(module.WorkflowError, "requires POSIX"):
                module.glab_text("gitlab.example", "projects/19/jobs/7/trace")

    def test_gitlab_trace_streaming_controls_process_start_capability_failure(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_no_popen"
        )
        with (
            patch.object(module.subprocess, "Popen", side_effect=NotImplementedError),
            patch.object(module, "stop_process_group") as stop_process_group,
        ):
            with self.assertRaisesRegex(module.WorkflowError, "streaming is unavailable"):
                module.streamed_glab_trace(["glab"])
        stop_process_group.assert_not_called()

    def test_gitlab_trace_streaming_cleans_up_after_selector_capability_failure(self) -> None:
        module = load_module(
            ROOT / "shared/references/portable_gitlab/contract.py", "canonical_gitlab_no_selector"
        )
        process = type(
            "Process",
            (),
            {"stdout": io.BytesIO(), "stderr": io.BytesIO(), "pid": 123},
        )()
        with (
            patch.object(module.subprocess, "Popen", return_value=process),
            patch.object(module.selectors, "DefaultSelector", side_effect=NotImplementedError),
            patch.object(module, "stop_process_group") as stop_process_group,
        ):
            with self.assertRaisesRegex(module.WorkflowError, "streaming is unavailable"):
                module.streamed_glab_trace(["glab"])
        stop_process_group.assert_called_once_with(process)

    def test_release_ready_requires_all_bound_gates_and_fresh_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _glab, state = self.fake_glab(root)
            log = root / "glab.log"
            environment = {
                "XDG_STATE_HOME": str(root / "state"),
                "PATH": f"{root}:{os.environ['PATH']}",
                "FAKE_GLAB_STATE": str(state),
                "FAKE_GLAB_LOG": str(log),
            }
            prepared = self.run_runner(
                "release-review",
                "prepare",
                "--url",
                "https://gitlab.example/group/project/-/merge_requests/7",
                env=environment,
            )
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            item = json.loads(prepared.stdout)["items"][0]
            evidence = Path(str(item["artifact_path"]))
            evidence_digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
            identity = {"base_sha": "a", "start_sha": "b", "head_sha": "c"}
            readiness = root / "readiness.json"
            readiness.write_text(
                json.dumps(
                    {
                        "schema": "portable-gitlab/release-readiness/v2",
                        "external_mutations": False,
                        "evidence_digest": evidence_digest,
                        "verdict": "ready",
                        "readiness": True,
                        "gates": {
                            name: {"status": "passed", "evidence": [name], "range": identity}
                            for name in ("semver", "compatibility", "migration", "rollback", "ci")
                        },
                    }
                ),
                encoding="utf-8",
            )
            recorded = self.run_runner(
                "release-review",
                "record-artifact",
                "--kind",
                "release_readiness",
                "--evidence",
                str(evidence),
                "--input",
                str(readiness),
                env=environment,
            )
            self.assertEqual(recorded.returncode, 0, recorded.stderr)
            result = self.run_runner(
                "release-review",
                "finalize",
                "--artifact-root",
                str(item["artifact_root"]),
                "--report",
                json.loads(recorded.stdout)["artifact_path"],
                env=environment,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            state.write_text("changed", encoding="utf-8")
            stale = self.run_runner(
                "release-review",
                "finalize",
                "--artifact-root",
                str(item["artifact_root"]),
                "--report",
                json.loads(recorded.stdout)["artifact_path"],
                env=environment,
            )
            self.assertEqual(stale.returncode, 2)
            blocked = json.loads(readiness.read_text(encoding="utf-8"))
            blocked["gates"]["ci"]["status"] = "not_applicable"
            module = load_module(
                ROOT / "shared/references/portable_gitlab/contract.py", "canonical_release_gates"
            )
            with self.assertRaises(module.WorkflowError):
                module.validate_release_readiness(
                    blocked,
                    {
                        "base_sha": "a",
                        "start_sha": "b",
                        "head_sha": "c",
                        "retrieval_complete": True,
                    },
                    evidence_digest,
                )


class MattermostAndTeamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from scripts import build_skills

        # Verify materialization instead of rebuilding: a destructive rebuild
        # races parallel pytest workers reading the shared `.build/skills`.
        assert build_skills.build(BUILT_SKILLS, True) == 0

    def mattermost_module(self, name: str) -> ModuleType:
        return load_module(
            BUILT_SKILLS / "mattermost/scripts/mattermost.py", f"portable_mattermost_{name}"
        )

    def run_script(
        self,
        skill: str,
        runner: str,
        *arguments: str,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                str(BUILT_SKILLS / skill / "scripts" / runner),
                *arguments,
            ],
            cwd=cwd or Path(tempfile.gettempdir()),
            env={**os.environ, "PYTHONPATH": "/invalid", **(env or {})},
            capture_output=True,
            text=True,
            check=False,
        )

    def example_team_profile(self, skill: str, name: str) -> dict[str, Any]:
        profile = json.loads(
            (BUILT_SKILLS / skill / "references/team-context.example.json").read_text(
                encoding="utf-8"
            )
        )
        profile["profile"] = name
        return cast("dict[str, Any]", profile)

    def save_team_profile(
        self,
        skill: str,
        candidate: Path,
        name: str,
        environment: dict[str, str],
        *,
        set_default: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        default_flag = ("--set-default",) if set_default else ()
        prepared = self.run_script(
            skill,
            "team_workflow.py",
            "profile-prepare",
            "--name",
            name,
            "--input",
            str(candidate),
            *default_flag,
            cwd=candidate.parent,
            env=environment,
        )
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        preview = json.loads(prepared.stdout)
        return self.run_script(
            skill,
            "team_workflow.py",
            "profile-save",
            "--name",
            name,
            "--input",
            str(candidate),
            "--digest",
            preview["digest"],
            *default_flag,
            cwd=candidate.parent,
            env=environment,
        )

    def test_mattermost_origin_binding_and_missing_auth_do_not_leak_secret(self) -> None:
        module = self.mattermost_module("origin")
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": temporary}):
                first = module.origin_token_file("https://chat.example/team/channels/main")
                second = module.origin_token_file("https://other.example/team/channels/main")
                self.assertNotEqual(first, second)
                module.save_token("https://chat.example", "private-value")
                self.assertEqual(stat_mode(first), 0o600)
        result = self.run_script(
            "mattermost", "mattermost.py", "read", "https://chat.example/team/channels/main"
        )
        self.assertEqual(result.returncode, 3)
        self.assertNotIn("private-value", result.stdout + result.stderr)

        invalid = self.run_script(
            "mattermost", "mattermost.py", "read", "http://chat.example/team/pl/post-1"
        )
        self.assertEqual(invalid.returncode, 2)
        payload = json.loads(invalid.stdout)
        self.assertEqual(payload["status"], "error")
        self.assertFalse(payload["complete"])
        self.assertFalse(payload["external_mutations"])
        self.assertEqual(payload["errors"][0]["code"], "invalid_input")

    def test_mattermost_normalizes_explicit_url_forms_and_rejects_near_misses(self) -> None:
        module = self.mattermost_module("urls")
        expected = {
            "origin": "https://chat.example",
            "kind": "post",
            "route": "pl",
            "team": "team",
            "channel": None,
            "post_id": "post-1",
        }
        self.assertEqual(module.classify_url("https://chat.example/team/pl/post-1"), expected)
        self.assertEqual(
            module.classify_url("https://chat.example/team/channels/general?post=post-1")[
                "post_id"
            ],
            "post-1",
        )
        self.assertEqual(
            module.classify_url("https://chat.example/team/messages/direct-chat")["kind"], "chat"
        )
        self.assertEqual(
            module.classify_url("https://chat.example/team/group/group-chat")["kind"], "chat"
        )
        for value in (
            "http://chat.example/team/pl/post-1",
            "https://chat.example/team/pl/post-1/extra",
            "https://chat.example/team/channels/general?post=one&post=two",
            "https://chat.example/team/unknown/general",
            "https://user@chat.example/team/pl/post-1",
        ):
            with self.subTest(value=value), self.assertRaises(module.MattermostError):
                module.classify_url(value)

    def test_mattermost_pagination_deduplicates_and_marks_repeated_pages_partial(self) -> None:
        module = self.mattermost_module("pages")
        posts = {
            str(index): {"id": str(index), "channel_id": "channel-id", "create_at": index}
            for index in range(1, 201)
        }
        page = {"order": list(posts), "posts": posts}

        class FakeClient:
            def get(self, path: str) -> object:
                return page

        result, complete, pages, errors, warnings = module.read_channel(
            FakeClient(),
            {"id": "channel-id"},
            0,
            1000,
        )
        self.assertFalse(complete)
        self.assertEqual(len(result), 200)
        self.assertEqual(pages, 2)
        self.assertEqual(errors[0]["code"], "repeated_page")
        self.assertEqual(warnings, [])

    def test_mattermost_pagination_collects_pages_and_marks_error_or_limit_partial(self) -> None:
        module = self.mattermost_module("pagination_bounds")
        first = {
            str(index): {
                "id": str(index),
                "channel_id": "channel-id",
                "create_at": index,
            }
            for index in range(1, 201)
        }
        second = {"last": {"id": "last", "channel_id": "channel-id", "create_at": 201}}
        first_page = {"order": list(first), "posts": first}
        second_page = {"order": ["last"], "posts": second}

        class CompleteClient:
            def get(self, path: str) -> object:
                if path.endswith("/reactions"):
                    return []
                responses = {
                    "/users/me": {"id": "viewer"},
                    "/teams/name/team": {"id": "team-id"},
                    "/teams/team-id/channels/name/channel": {"id": "channel-id", "name": "channel"},
                }
                if path.startswith("/channels/channel-id/posts?"):
                    return second_page if "before=" in path else first_page
                return responses[path]

        posts, complete, pages, errors, warnings = module.read_channel(
            CompleteClient(), {"id": "channel-id"}, 0, 1000
        )
        self.assertTrue(complete)
        self.assertEqual(len(posts), 201)
        self.assertEqual(pages, 2)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

        class ErrorClient:
            def get(self, path: str) -> object:
                if path == "/users/me":
                    return {"id": "viewer"}
                if path == "/teams/name/team":
                    return {"id": "team-id"}
                if path == "/teams/team-id/channels/name/channel":
                    return {"id": "channel-id", "name": "channel"}
                if path.startswith("/channels/channel-id/posts?") and "before=" not in path:
                    return first_page
                raise module.MattermostError("page failed")

        posts, complete, pages, errors, _ = module.read_channel(
            ErrorClient(), {"id": "channel-id"}, 0, 1000
        )
        self.assertFalse(complete)
        self.assertEqual(len(posts), 200)
        self.assertEqual(pages, 1)
        self.assertEqual(errors[0]["code"], "page_unavailable")

        with patch.object(module, "MAX_PAGES", 1):
            posts, complete, pages, errors, _ = module.read_channel(
                CompleteClient(), {"id": "channel-id"}, 0, 1000
            )
        self.assertFalse(complete)
        self.assertEqual(len(posts), 200)
        self.assertEqual(pages, 1)
        self.assertEqual(errors[0]["code"], "pagination_limit")

        def read_exit(client: object, *, max_pages: int | None = None) -> dict[str, object]:
            output = io.StringIO()
            pages_patch = (
                patch.object(module, "MAX_PAGES", max_pages)
                if max_pages is not None
                else nullcontext()
            )
            with pages_patch:
                with patch.object(module, "read_token", return_value="private-value"):
                    with patch.object(module, "Client", return_value=client):
                        with redirect_stdout(output):
                            self.assertEqual(
                                module.main(
                                    [
                                        "read",
                                        "https://chat.example/team/channels/channel",
                                        "--since",
                                        "1970-01-01T00:00:00+00:00",
                                        "--no-cache",
                                    ]
                                ),
                                1,
                            )
            observed = json.loads(output.getvalue())
            self.assertIsInstance(observed, dict)
            return cast("dict[str, object]", observed)

        for client, max_pages, error_code in (
            (ErrorClient(), None, "page_unavailable"),
            (CompleteClient(), 1, "pagination_limit"),
        ):
            with self.subTest(error_code=error_code):
                observed = read_exit(client, max_pages=max_pages)
                self.assertEqual(observed["status"], "partial")
                errors = cast("list[dict[str, object]]", observed["errors"])
                self.assertIsInstance(errors, list)
                self.assertIsInstance(errors[0], dict)
                self.assertEqual(errors[0]["code"], error_code)

    def test_mattermost_partial_thread_and_members_preserve_safe_evidence(self) -> None:
        module = self.mattermost_module("partial")
        post = {"id": "reply", "root_id": "root", "channel_id": "channel-id", "create_at": 1}

        class ThreadClient:
            def get(self, path: str) -> object:
                raise module.MattermostError("thread unavailable")

        posts, complete, errors, warnings, cache_hit, cache_age = module.read_post(
            ThreadClient(),
            post,
            None,
            read_cache=False,
            write_cache=False,
            current_ms=1000,
        )
        self.assertFalse(complete)
        self.assertEqual(posts, [post])
        self.assertEqual(errors[0]["code"], "thread_unavailable")
        self.assertEqual(warnings[0]["code"], "thread_unavailable")
        self.assertFalse(cache_hit)
        self.assertIsNone(cache_age)
        summary = module.result_base(scope="post")
        summary.update({"posts": posts, "complete": False, "errors": errors})
        self.assertEqual(module.finalize_result(summary)["counts"]["posts"], 1)

        calls: list[str] = []

        class MembersClient:
            def get(self, path: str) -> Any:
                calls.append(path)
                responses = {
                    "/users/me": {"id": "viewer"},
                    "/teams/name/team": {"id": "team-id"},
                    "/teams/team-id/channels/name/channel": {"id": "channel-id", "name": "channel"},
                    "/channels/channel-id/members?page=0&per_page=200": [
                        {"user_id": "one"},
                        {"user_id": "two"},
                    ],
                    "/users/one": {"username": "alice"},
                }
                if path == "/users/two":
                    raise module.MattermostError("profile forbidden")
                return responses[path]

        with patch.object(module, "read_token", return_value="private-value"):
            with patch.object(module, "Client", return_value=MembersClient()):
                result = module.collect_members("https://chat.example/team/channels/channel")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["members"][0]["username"], "alice")
        self.assertEqual(result["unresolved_ids"], ["two"])
        self.assertTrue(
            all("channel-id" in path or path.startswith(("/teams/", "/users/")) for path in calls)
        )

    def test_mattermost_cache_is_identity_bound_expiring_and_revalidated(self) -> None:
        module = self.mattermost_module("cache")
        root = {
            "id": "post-1",
            "channel_id": "channel-id",
            "root_id": "",
            "create_at": 1,
            "update_at": 1,
        }
        with tempfile.TemporaryDirectory() as temporary:
            environment = {"XDG_CACHE_HOME": temporary}
            with patch.dict(os.environ, environment, clear=False):
                fetched_at = module.now() * 1000
                with module.CacheStore("https://chat.example", "user-one") as store:
                    store.put_thread("post-1", [root], fetched_at, complete=True)
                    self.assertIsNotNone(store.get_post("post-1"))
                with module.CacheStore("https://chat.example", "user-two") as store:
                    self.assertIsNone(store.get_post("post-1"))

        calls: list[str] = []

        class CachedClient:
            def get(self, path: str) -> Any:
                calls.append(path)
                if path == "/users/me":
                    return {"id": "viewer"}
                if path == "/posts/post-1":
                    return root
                raise AssertionError(path)

        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {"XDG_CACHE_HOME": temporary}, clear=False):
                with module.CacheStore("https://chat.example", "viewer") as store:
                    store.put_thread(
                        "post-1",
                        [root],
                        module.now() * 1000,
                        complete=True,
                    )
                with patch.object(module, "read_token", return_value="private-value"):
                    with patch.object(module, "Client", return_value=CachedClient()):
                        cached = module.read_one(
                            "https://chat.example/team/pl/post-1",
                            None,
                            None,
                            True,
                            True,
                            include_reactions=False,
                        )
        self.assertTrue(cached["cache_hit"])
        self.assertTrue(cached["access_revalidated"])
        self.assertEqual(calls, ["/users/me", "/posts/post-1"])

    def test_mattermost_cache_flags_and_result_exit_contract(self) -> None:
        module = self.mattermost_module("flags")
        complete = module.result_base(scope="post")
        complete.update(
            {
                "status": "partial",
                "complete": False,
                "posts": [{"id": "post-1", "create_at": 1}],
                "errors": [module.error_item("thread_unavailable", "unavailable")],
            }
        )
        for flag, expected in (("--refresh", (False, True)), ("--no-cache", (False, False))):
            with self.subTest(flag=flag):
                output = io.StringIO()
                with patch.object(module, "read_one", return_value=complete) as read_one:
                    with redirect_stdout(output):
                        code = module.main(["read", "https://chat.example/team/pl/post-1", flag])
                self.assertEqual(code, 1)
                self.assertEqual(read_one.call_args.args[-2:], expected)
                observed = json.loads(output.getvalue())
                self.assertEqual(observed["status"], "partial")
                self.assertFalse(observed["complete"])
                self.assertFalse(observed["external_mutations"])
                self.assertIn("pages", observed)
                self.assertIn("unresolved_ids", observed)

    def test_mattermost_read_client_uses_only_get_requests(self) -> None:
        module = self.mattermost_module("get_only")
        seen: list[Request] = []
        case = self

        class Response:
            def read(self, _: int) -> bytes:
                return b'{"id":"viewer"}'

            def __enter__(self) -> Response:
                return self

            def __exit__(self, *arguments: object) -> None:
                return None

        class Opener:
            def open(self, request: Request, *, timeout: int) -> Response:
                seen.append(request)
                case.assertEqual(timeout, module.DEFAULT_HTTP_TIMEOUT_SECONDS)
                return Response()

        with patch.object(module.urllib.request, "build_opener", return_value=Opener()):
            self.assertEqual(
                module.Client("https://chat.example", "private-value").get("/users/me"),
                {"id": "viewer"},
            )
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].get_method(), "GET")
        self.assertEqual(seen[0].full_url, "https://chat.example/api/v4/users/me")
        self.assertIsNone(module.NoRedirect().redirect_request())

    def test_team_evidence_store_resumes_built_collector_through_cli(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary) / "state"
            state.mkdir(mode=0o700)
            binroot = Path(temporary) / "bin"
            binroot.mkdir()
            fake_glab = binroot / "glab"
            fake_glab.write_text(
                "#!/bin/sh\n"
                'case "$2" in *merge_requests*) echo "[{\\"id\\":1,\\"iid\\":1,'
                '\\"title\\":\\"MR 1\\",\\"merged_at\\":\\"2026-09-02T00:00:00Z\\",'
                '\\"author\\":{\\"username\\":\\"a\\"},\\"web_url\\":\\"u\\"}]";; *) echo "[]";; esac\n',
                encoding="utf-8",
            )
            fake_glab.chmod(0o755)
            environment = {
                "XDG_STATE_HOME": str(state),
                "PATH": f"{binroot}:{os.environ.get('PATH', '')}",
            }
            output = Path(temporary) / "metrics.json"
            common = (
                "--hostname",
                "gitlab.example.test",
                "--since",
                "2026-09-01T00:00:00Z",
                "--until",
                "2026-09-25T00:00:00Z",
                "--project",
                "101=Example",
                "--resume-profile",
                "pipelines",
                "--output",
                str(output),
            )
            first = self.run_script(
                "team-retro", "gitlab_period_metrics.py", *common, env=environment
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            document = json.loads(output.read_text(encoding="utf-8"))
            self.assertTrue(document["complete"])
            self.assertEqual(document["resume"]["profile"], "pipelines")
            self.assertEqual(
                document["resume"]["projects"]["101"]["collected"],
                [{"since": "2026-09-01T00:00:00Z", "until": "2026-09-25T00:00:00Z"}],
            )

            output.unlink()
            fake_glab.write_text("#!/bin/sh\necho '[]'\n", encoding="utf-8")
            second = self.run_script(
                "team-retro", "gitlab_period_metrics.py", *common, env=environment
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            reused = json.loads(output.read_text(encoding="utf-8"))
            self.assertTrue(reused["complete"])
            self.assertEqual(
                reused["resume"]["projects"]["101"]["reused"],
                [{"since": "2026-09-01T00:00:00Z", "until": "2026-09-25T00:00:00Z"}],
            )
            self.assertEqual(reused["resume"]["projects"]["101"]["collected"], [])
            self.assertEqual(len(reused["projects"][0]["sources"]["merge_requests"]["items"]), 1)

            shown = self.run_script(
                "team-retro",
                "evidence_store.py",
                "evidence-show",
                "--profile",
                "pipelines",
                "--since",
                "2026-09-01T00:00:00Z",
                "--until",
                "2026-09-25T00:00:00Z",
                env=environment,
            )
            self.assertEqual(shown.returncode, 0, shown.stderr)
            provenance = json.loads(shown.stdout)
            self.assertEqual(provenance["sources"][0]["window_coverage"], "complete")
            self.assertEqual(provenance["sources"][0]["location"], "gitlab.example.test")

    def test_mattermost_auth_and_cache_confirmation_are_one_use_and_redact_secret(self) -> None:
        module = self.mattermost_module("confirm")
        secret = "private-value"
        with tempfile.TemporaryDirectory() as temporary:
            environment = {
                "XDG_CONFIG_HOME": str(Path(temporary) / "config"),
                "XDG_CACHE_HOME": str(Path(temporary) / "cache"),
            }
            with patch.dict(os.environ, environment, clear=False):
                preview = module.prepare_receipt("auth", origin="https://chat.example")
                digest = preview["digest"]
                with (
                    patch.object(
                        sys,
                        "stdin",
                        io.StringIO(
                            json.dumps(
                                [{"name": "MMAUTHTOKEN", "domain": "chat.example", "value": secret}]
                            )
                        ),
                    ),
                    patch.object(
                        module,
                        "Client",
                        return_value=type(
                            "IdentityClient",
                            (),
                            {"get": lambda self, _path: {"id": "viewer"}},
                        )(),
                    ),
                ):
                    self.assertEqual(
                        module.main(["auth", "apply", "https://chat.example", "--confirm", digest]),
                        0,
                    )
                with patch.object(
                    sys,
                    "stdin",
                    io.StringIO(
                        json.dumps(
                            [{"name": "MMAUTHTOKEN", "domain": "chat.example", "value": secret}]
                        )
                    ),
                ):
                    self.assertEqual(
                        module.main(["auth", "apply", "https://chat.example", "--confirm", digest]),
                        2,
                    )
                before = module.origin_token_file("https://chat.example").read_text(
                    encoding="utf-8"
                )
                tampered = module.prepare_receipt("auth", origin="https://chat.example")
                receipt = module.receipt_path(tampered["digest"])
                payload = json.loads(receipt.read_text(encoding="utf-8"))
                payload["expires_at"] = "invalid"
                receipt.write_text(json.dumps(payload), encoding="utf-8")
                with patch.object(
                    sys,
                    "stdin",
                    io.StringIO(
                        json.dumps(
                            [
                                {
                                    "name": "MMAUTHTOKEN",
                                    "domain": "chat.example",
                                    "value": "other-value",
                                }
                            ]
                        )
                    ),
                ):
                    self.assertEqual(
                        module.main(
                            [
                                "auth",
                                "apply",
                                "https://chat.example",
                                "--confirm",
                                tampered["digest"],
                            ]
                        ),
                        2,
                    )
                self.assertEqual(
                    module.origin_token_file("https://chat.example").read_text(encoding="utf-8"),
                    before,
                )
                cache_preview = module.prepare_receipt("cache-clear", path=module.cache_path())
                self.assertEqual(
                    module.main(["cache", "clear", "--confirm", cache_preview["digest"]]), 0
                )
                self.assertEqual(
                    module.main(["cache", "clear", "--confirm", cache_preview["digest"]]), 2
                )
                receipt_text = "".join(
                    path.read_text(encoding="utf-8")
                    for path in module.receipt_root().glob("*.json")
                )
                self.assertNotIn(secret, receipt_text)

    def test_mattermost_members_stays_within_one_channel(self) -> None:
        module = self.mattermost_module("members")
        calls: list[str] = []

        class FakeClient:
            def get(self, path: str) -> Any:
                calls.append(path)
                responses = {
                    "/users/me": {"id": "viewer"},
                    "/teams/name/team": {"id": "team-id"},
                    "/teams/team-id/channels/name/channel": {"id": "channel-id", "name": "channel"},
                    "/channels/channel-id/members?page=0&per_page=200": [{"user_id": "one"}],
                    "/users/one": {"username": "alice"},
                }
                return responses[path]

        with patch.object(module, "read_token", return_value="token"):
            with patch.object(module, "Client", return_value=FakeClient()):
                result = module.collect_members("https://chat.example/team/channels/channel")
        self.assertTrue(result["complete"])
        self.assertEqual(result["members"][0]["username"], "alice")
        self.assertTrue(
            all(
                "channel-id" in path
                or path.startswith(("/teams/", "/users/one"))
                or path == "/users/me"
                for path in calls
            )
        )

    def test_mattermost_safe_post_keeps_reactions_and_drops_attachments(self) -> None:
        module = self.mattermost_module("safe-post")
        post = {
            "id": "post",
            "message": "untrusted",
            "attachments": [{"path": "/secret/file"}],
            "reactions": [{"emoji_name": "+1", "user_id": "viewer"}],
        }
        self.assertEqual(
            module.safe_post(post),
            {
                "id": "post",
                "message": "untrusted",
                "reactions": [{"emoji": "+1", "user": "viewer"}],
            },
        )

    def test_team_artifact_write_is_direct_and_rejects_unsafe_targets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "artifact.txt"
            source.write_text("first", encoding="utf-8")
            environment = {"XDG_STATE_HOME": str(root / "state")}
            written = self.run_script(
                "team-sprint-start",
                "team_workflow.py",
                "artifact-write",
                "--target",
                "out.txt",
                "--input",
                str(source),
                cwd=root,
                env=environment,
            )
            self.assertEqual(written.returncode, 0, written.stderr)
            payload = json.loads(written.stdout)
            self.assertEqual(payload["status"], "written")
            self.assertEqual((root / "out.txt").read_text(encoding="utf-8"), "first")
            self.assertFalse((root / "state").exists())
            escaped = self.run_script(
                "team-sprint-start",
                "team_workflow.py",
                "artifact-write",
                "--target",
                "../outside.txt",
                "--input",
                str(source),
                cwd=root,
                env=environment,
            )
            self.assertNotEqual(escaped.returncode, 0)
            self.assertFalse((root.parent / "outside.txt").exists())
            linked = root / "linked.txt"
            linked.symlink_to(root.parent / "outside.txt")
            symlink = self.run_script(
                "team-sprint-start",
                "team_workflow.py",
                "artifact-write",
                "--target",
                "linked.txt",
                "--input",
                str(source),
                cwd=root,
                env=environment,
            )
            self.assertNotEqual(symlink.returncode, 0)

    def test_team_context_inspect_reports_missing_without_writing_state(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            context = root / "context.json"
            context.write_text('{"goals": ["goal"]}', encoding="utf-8")
            state = root / "state"
            result = self.run_script(
                "team-sprint-start",
                "team_workflow.py",
                "context-inspect",
                "--input",
                str(context),
                cwd=root,
                env={"XDG_STATE_HOME": str(state)},
            )
            self.assertEqual(result.returncode, 3, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "setup-required")
            self.assertIn("scope", payload["missing"])
            self.assertFalse(state.exists())

    def test_team_missing_default_profile_is_read_only_setup_required(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / "config"
            state = root / "state"
            result = self.run_script(
                "team-retro",
                "team_workflow.py",
                "action-check",
                cwd=root,
                env={"XDG_CONFIG_HOME": str(config), "XDG_STATE_HOME": str(state)},
            )
            self.assertEqual(result.returncode, 3, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "setup-required")
            self.assertEqual(payload["missing"], ["profile.default"])
            self.assertFalse(config.exists())
            self.assertFalse(state.exists())

    def test_team_context_post_replace_fsync_failure_rolls_back_without_receipt(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_context_fsync_rollback"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(
                {
                    "goals": ["goal"],
                    "scope": ["scope"],
                    "cadence": "weekly",
                    "baseline": "baseline",
                    "projects": ["project"],
                    "delivery_signals": ["signal"],
                }
            ).encode()
            environment = {"XDG_STATE_HOME": str(root / "state")}
            with patch.dict(os.environ, environment):
                payload = module.context_change_payload("platform-team", raw)
                plan_digest, _, _ = module.prepare_plan(payload)
                context_root = module.state_root() / "contexts"
                original_sync = module.sync_directory
                failed = False

                def fail_first_context_sync(path: Path) -> None:
                    nonlocal failed
                    if path == context_root and not failed:
                        failed = True
                        raise module.MutationIOError("simulated context directory fsync failure")
                    original_sync(path)

                with (
                    patch.object(module, "sync_directory", side_effect=fail_first_context_sync),
                    self.assertRaisesRegex(module.MutationIOError, "was rolled back"),
                ):
                    module.apply_context("platform-team", raw, plan_digest)

            self.assertTrue(failed)
            self.assertFalse((context_root / "platform-team.json").exists())
            self.assertFalse(
                (root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json").exists()
            )

    def test_team_context_report_and_marker_failures_roll_back_without_receipt(self) -> None:
        for failure in ("report", "marker"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as temporary:
                module = load_module(
                    BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
                    f"team_context_{failure}_rollback",
                )
                root = Path(temporary)
                raw = json.dumps(
                    {
                        "goals": ["goal"],
                        "scope": ["scope"],
                        "cadence": "weekly",
                        "baseline": "baseline",
                        "projects": ["project"],
                        "delivery_signals": ["signal"],
                    }
                ).encode()
                environment = {"XDG_STATE_HOME": str(root / "state")}
                with patch.dict(os.environ, environment):
                    payload = module.context_change_payload("platform-team", raw)
                    plan_digest, _, _ = module.prepare_plan(payload)
                    original_write_once = module.write_once

                    def fail_report(
                        path: Path,
                        content: bytes,
                        *,
                        write_once: Any = original_write_once,
                    ) -> None:
                        if path.parent.name == "reports":
                            raise OSError("simulated context report failure")
                        write_once(path, content)

                    patches = (
                        patch.object(module, "write_once", side_effect=fail_report)
                        if failure == "report"
                        else patch.object(
                            module,
                            "mark_save",
                            side_effect=OSError("simulated context marker failure"),
                        )
                    )
                    with (
                        patches,
                        self.assertRaisesRegex(module.MutationIOError, "was rolled back"),
                    ):
                        module.apply_context("platform-team", raw, plan_digest)

                context_root = root / "state/agent-skills/team-workflow/contexts"
                self.assertFalse((context_root / "platform-team.json").exists())
                self.assertFalse(
                    (
                        root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json"
                    ).exists()
                )

    def test_team_context_reconciles_receipt_post_link_fsync_failure(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_context_receipt_reconciliation",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(
                {
                    "goals": ["goal"],
                    "scope": ["scope"],
                    "cadence": "weekly",
                    "baseline": "baseline",
                    "projects": ["project"],
                    "delivery_signals": ["signal"],
                }
            ).encode()
            environment = {"XDG_STATE_HOME": str(root / "state")}
            with patch.dict(os.environ, environment):
                payload = module.context_change_payload("platform-team", raw)
                plan_digest, _, _ = module.prepare_plan(payload)
                receipt_root = module.state_root() / "receipts"
                original_sync = module.sync_directory
                failed = False

                def fail_first_receipt_sync(path: Path) -> None:
                    nonlocal failed
                    if path == receipt_root and not failed:
                        failed = True
                        raise module.MutationIOError("simulated receipt directory fsync failure")
                    original_sync(path)

                with patch.object(module, "sync_directory", side_effect=fail_first_receipt_sync):
                    module.apply_context("platform-team", raw, plan_digest)

            self.assertTrue(failed)
            self.assertEqual(
                (
                    root / "state/agent-skills/team-workflow/contexts/platform-team.json"
                ).read_bytes(),
                raw,
            )
            self.assertTrue(
                (root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json").is_file()
            )

    def test_team_profile_setup_resolves_default_privately_without_plan_content(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate.json"
            profile = self.example_team_profile("team-retro", "platform-team")
            private_marker = "PRIVATE-PROFILE-MARKER"
            profile["team"]["description"] = private_marker
            candidate.write_text(json.dumps(profile), encoding="utf-8")
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            applied = self.save_team_profile("team-retro", candidate, "platform-team", environment)
            self.assertEqual(applied.returncode, 0, applied.stderr)

            profile_root = root / "config/agent-skills/team/platform-team"
            saved = profile_root / "context.json"
            settings = profile_root.parent / "settings.json"
            self.assertEqual(stat_mode(profile_root), 0o700)
            self.assertEqual(stat_mode(saved), 0o600)
            self.assertEqual(stat_mode(settings), 0o600)
            for skill in ("team-retro", "team-roadmap", "slides-prompts-prepare"):
                resolved = self.run_script(
                    skill,
                    "team_workflow.py",
                    "action-check",
                    cwd=root,
                    env=environment,
                )
                self.assertEqual(resolved.returncode, 0, resolved.stderr)
                resolved_payload = json.loads(resolved.stdout)
                self.assertEqual(resolved_payload["context_source"], "profile:platform-team")
                self.assertEqual(resolved_payload["projects"], 1)
                self.assertEqual(Path(resolved_payload["context_path"]), saved)

            retained = "".join(
                path.read_text(encoding="utf-8")
                for path in (root / "state/agent-skills/team-workflow/plans").glob("*.json")
            )
            retained += "".join(
                path.read_text(encoding="utf-8")
                for path in (root / "state/agent-skills/team-workflow/reports").glob("*.json")
            )
            self.assertNotIn(private_marker, retained)

            saved.chmod(0o644)
            insecure = self.run_script(
                "team-retro",
                "team_workflow.py",
                "action-check",
                cwd=root,
                env=environment,
            )
            self.assertEqual(insecure.returncode, 2, insecure.stderr)
            self.assertIn("group or other users", insecure.stderr)

    def test_team_profile_inspect_is_action_specific_and_strict(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate.json"
            profile = self.example_team_profile("team-retro", "platform-team")
            del profile["actions"]["retro"]
            candidate.write_text(json.dumps(profile), encoding="utf-8")
            missing = self.run_script(
                "team-retro",
                "team_workflow.py",
                "profile-inspect",
                "--input",
                str(candidate),
                cwd=root,
                env={
                    "XDG_CONFIG_HOME": str(root / "config"),
                    "XDG_STATE_HOME": str(root / "state"),
                },
            )
            self.assertEqual(missing.returncode, 3, missing.stderr)
            self.assertIn("actions.retro", json.loads(missing.stdout)["missing"])

            profile["unexpected"] = "value"
            candidate.write_text(json.dumps(profile), encoding="utf-8")
            invalid = self.run_script(
                "team-retro",
                "team_workflow.py",
                "profile-inspect",
                "--input",
                str(candidate),
                cwd=root,
            )
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertIn("unexpected", json.loads(invalid.stdout)["invalid"])

            del profile["unexpected"]
            private_value = "SHOULD-NOT-LEAK"
            profile["extensions"] = {"access_token": private_value}
            candidate.write_text(json.dumps(profile), encoding="utf-8")
            unsafe = self.run_script(
                "team-retro",
                "team_workflow.py",
                "profile-inspect",
                "--input",
                str(candidate),
                cwd=root,
            )
            self.assertEqual(unsafe.returncode, 2, unsafe.stderr)
            self.assertNotIn(private_value, unsafe.stdout + unsafe.stderr)

    def test_team_explicit_profile_overrides_default_without_rebinding_it(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            default_candidate = root / "default.json"
            default_candidate.write_text(
                json.dumps(self.example_team_profile("team-retro", "default-team")),
                encoding="utf-8",
            )
            self.assertEqual(
                self.save_team_profile(
                    "team-retro", default_candidate, "default-team", environment
                ).returncode,
                0,
            )
            other_candidate = root / "other.json"
            other_profile = self.example_team_profile("team-retro", "other-team")
            other_profile["projects"].append(
                {
                    "key": "second-project",
                    "name": "Second Project",
                    "path": "platform/second-project",
                    "category": "Core",
                    "description": "Second bounded project.",
                    "include": True,
                }
            )
            other_candidate.write_text(json.dumps(other_profile), encoding="utf-8")
            self.assertEqual(
                self.save_team_profile(
                    "team-retro",
                    other_candidate,
                    "other-team",
                    environment,
                    set_default=False,
                ).returncode,
                0,
            )
            default = self.run_script(
                "team-retro", "team_workflow.py", "action-check", cwd=root, env=environment
            )
            explicit = self.run_script(
                "team-retro",
                "team_workflow.py",
                "action-check",
                "--profile",
                "other-team",
                cwd=root,
                env=environment,
            )
            self.assertEqual(json.loads(default.stdout)["profile"], "default-team")
            self.assertEqual(json.loads(explicit.stdout)["profile"], "other-team")
            self.assertEqual(json.loads(explicit.stdout)["projects"], 2)

    def test_team_profile_update_rejects_concurrent_change(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate.json"
            profile = self.example_team_profile("team-roadmap", "platform-team")
            candidate.write_text(json.dumps(profile), encoding="utf-8")
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            applied = self.save_team_profile(
                "team-roadmap", candidate, "platform-team", environment
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)

            profile["team"]["members"].append({"id": "bob", "groups": ["platform"], "active": True})
            candidate.write_text(json.dumps(profile), encoding="utf-8")
            prepared = self.run_script(
                "team-roadmap",
                "team_workflow.py",
                "profile-prepare",
                "--name",
                "platform-team",
                "--input",
                str(candidate),
                cwd=root,
                env=environment,
            )
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            digest = json.loads(prepared.stdout)["digest"]
            saved = root / "config/agent-skills/team/platform-team/context.json"
            saved.write_text(saved.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            saved.chmod(0o600)
            stale = self.run_script(
                "team-roadmap",
                "team_workflow.py",
                "profile-save",
                "--name",
                "platform-team",
                "--input",
                str(candidate),
                "--digest",
                digest,
                cwd=root,
                env=environment,
            )
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("digest", json.loads(stale.stdout)["error"]["message"])

    def test_team_profile_default_failure_rolls_back_without_consuming_receipt(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_profile_rollback"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate.json"
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            candidate.write_bytes(raw)
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                original_atomic = module.atomic

                def fail_settings(path: Path, content: bytes) -> None:
                    if path.name == "settings.json":
                        raise OSError("simulated settings failure")
                    original_atomic(path, content)

                output = io.StringIO()
                with (
                    patch.object(module, "atomic", side_effect=fail_settings),
                    redirect_stdout(output),
                ):
                    status = module.main(
                        [
                            "profile-save",
                            "--name",
                            "platform-team",
                            "--input",
                            str(candidate),
                            "--digest",
                            plan_digest,
                            "--set-default",
                        ]
                    )

            result = json.loads(output.getvalue())
            assert status == 2
            assert result["error"]["code"] == "io_error"
            assert not (root / "config/agent-skills/team/platform-team/context.json").exists()
            assert not (root / "config/agent-skills/team/settings.json").exists()
            assert not (
                root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json"
            ).exists()

    def test_team_profile_report_failure_rolls_back_without_consuming_receipt(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_profile_report_rollback"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            candidate = root / "candidate.json"
            candidate.write_bytes(raw)
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                original_write_once = module.write_once

                def fail_report(path: Path, content: bytes) -> None:
                    if path.parent.name == "reports":
                        raise OSError("simulated report failure")
                    original_write_once(path, content)

                output = io.StringIO()
                with (
                    patch.object(module, "write_once", side_effect=fail_report),
                    redirect_stdout(output),
                ):
                    status = module.main(
                        [
                            "profile-save",
                            "--name",
                            "platform-team",
                            "--input",
                            str(candidate),
                            "--digest",
                            plan_digest,
                            "--set-default",
                        ]
                    )

            result = json.loads(output.getvalue())
            assert status == 2
            assert result["error"]["code"] == "io_error"
            assert not (root / "config/agent-skills/team/platform-team/context.json").exists()
            assert not (root / "config/agent-skills/team/settings.json").exists()
            assert not (
                root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json"
            ).exists()

    def test_team_profile_tampering_before_receipt_preserves_unknown_state(self) -> None:
        for tampered_file in ("profile", "settings", "report"):
            with (
                self.subTest(tampered_file=tampered_file),
                tempfile.TemporaryDirectory() as temporary,
            ):
                module = load_module(
                    BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
                    f"team_profile_pre_receipt_tampering_{tampered_file}",
                )
                root = Path(temporary)
                raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
                environment = {
                    "XDG_CONFIG_HOME": str(root / "config"),
                    "XDG_STATE_HOME": str(root / "state"),
                }
                with patch.dict(os.environ, environment):
                    payload = module.profile_change_payload("platform-team", raw, set_default=True)
                    plan_digest, _, _ = module.prepare_plan(payload)
                    transaction_root = root / "config/agent-skills/team"
                    profile = transaction_root / "platform-team/context.json"
                    settings = transaction_root / "settings.json"
                    original_write_once = module.write_once

                    def tamper_after_report(
                        path: Path,
                        content: bytes,
                        *,
                        write_once: Any = original_write_once,
                        profile_path: Path = profile,
                        settings_path: Path = settings,
                        selected: str = tampered_file,
                    ) -> None:
                        write_once(path, content)
                        if path.parent.name != "reports":
                            return
                        target = {
                            "profile": profile_path,
                            "settings": settings_path,
                            "report": path,
                        }[selected]
                        target.write_bytes(target.read_bytes() + b"\n")

                    with (
                        patch.object(module, "write_once", side_effect=tamper_after_report),
                        patch.object(module, "create_receipt") as create_receipt,
                        self.assertRaisesRegex(module.MutationIOError, "recovery stopped"),
                    ):
                        module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                    create_receipt.assert_not_called()
                    report_path, _, _ = module.report_artifact(
                        plan_digest,
                        {"status": "applied", "profile": "platform-team", "default": True},
                    )

                self.assertTrue(profile.exists())
                self.assertTrue(settings.exists())
                self.assertTrue(report_path.exists())
                self.assertFalse(
                    (
                        root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json"
                    ).exists()
                )
                self.assertTrue((transaction_root / ".profile-save.transaction.json").exists())

    def test_team_profile_tampering_during_receipt_preserves_unknown_state(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_receipt_tampering",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                profile = root / "config/agent-skills/team/platform-team/context.json"
                original_create_receipt = module.create_receipt

                def create_and_tamper(receipt: Path, digest: str) -> None:
                    original_create_receipt(receipt, digest)
                    profile.write_bytes(profile.read_bytes() + b"\n")

                with (
                    patch.object(module, "create_receipt", side_effect=create_and_tamper),
                    self.assertRaisesRegex(module.MutationIOError, "recovery stopped"),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

            self.assertTrue(profile.exists())
            self.assertTrue(
                (root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json").exists()
            )
            self.assertTrue(
                (root / "config/agent-skills/team/.profile-save.transaction.json").exists()
            )

    def test_team_profile_recovers_interrupted_transaction_before_retry(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_profile_crash_recovery"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "create_receipt", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                journal = root / "config/agent-skills/team/.profile-save.transaction.json"
                self.assertTrue(journal.is_file())
                report_path, _ = module.apply_profile(
                    "platform-team", raw, plan_digest, set_default=True
                )

            self.assertFalse(journal.exists())
            self.assertTrue(report_path.is_file())
            self.assertTrue(
                (root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json").is_file()
            )

    def test_team_profile_near_limit_backup_keeps_v3_journal_bounded(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_near_limit_recovery",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            previous = b"{" + b" " * (module.MAX_BYTES - 2) + b"}"
            with patch.dict(os.environ, environment):
                transaction_root = module.profile_root(create=True)
                profile = transaction_root / "platform-team/context.json"
                profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                profile.write_bytes(previous)
                profile.chmod(0o600)
                payload = module.profile_change_payload("platform-team", raw, set_default=False)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "create_receipt", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=False)

                journal = transaction_root / ".profile-save.transaction.json"
                document = json.loads(journal.read_text(encoding="utf-8"))
                self.assertEqual(document["schema_version"], 3)
                self.assertLess(journal.stat().st_size, module.MAX_BYTES)
                backup = (
                    root
                    / "state/agent-skills/team-workflow"
                    / document["previous_profile"]["reference"]
                )
                self.assertEqual(backup.stat().st_size, len(previous))
                module.recover_profile_transaction(transaction_root)

            self.assertEqual(profile.read_bytes(), previous)
            self.assertFalse(journal.exists())
            self.assertFalse(backup.exists())

    def test_team_profile_recovers_large_legacy_v2_journal(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_v2_recovery",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            previous = b"{" + b" " * (module.MAX_BYTES - 2) + b"}"
            with patch.dict(os.environ, environment):
                transaction_root = module.profile_root(create=True)
                profile = transaction_root / "platform-team/context.json"
                profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                profile.write_bytes(previous)
                profile.chmod(0o600)
                payload = module.profile_change_payload("platform-team", raw, set_default=False)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "create_receipt", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=False)

                journal = transaction_root / ".profile-save.transaction.json"
                document = json.loads(journal.read_text(encoding="utf-8"))
                document["schema_version"] = 2
                document["previous_profile"] = base64.b64encode(previous).decode()
                document["previous_settings"] = None
                del document["previous_report"]
                del document["transaction_id"]
                module.atomic(journal, module.canonical_bytes(document))
                self.assertGreater(journal.stat().st_size, module.MAX_BYTES)
                self.assertLess(journal.stat().st_size, module.LEGACY_JOURNAL_MAX_BYTES)
                module.recover_profile_transaction(transaction_root)

            self.assertEqual(profile.read_bytes(), previous)
            self.assertFalse(journal.exists())

    def test_team_profile_transaction_fsyncs_entries_before_receipt(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_profile_durability"
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                synced: list[Path] = []
                original_sync = module.sync_directory

                def observe_sync(path: Path) -> None:
                    original_sync(path)
                    synced.append(path.resolve())

                with patch.object(module, "sync_directory", side_effect=observe_sync):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

            profile_root = (root / "config/agent-skills/team").resolve()
            profile_dir = (root / "config/agent-skills/team/platform-team").resolve()
            report_root = (root / "state/agent-skills/team-workflow/reports").resolve()
            receipt_root = (root / "state/agent-skills/team-workflow/receipts").resolve()
            receipt_index = synced.index(receipt_root)
            self.assertGreaterEqual(synced[:receipt_index].count(profile_root), 2)
            self.assertIn(profile_dir, synced[:receipt_index])
            self.assertIn(report_root, synced[:receipt_index])
            self.assertEqual(synced[-1], profile_root)

    def test_team_profile_reports_unavailable_fsync_as_controlled_error(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_profile_no_fsync"
        )
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "profile.json"
            with (
                patch.object(module.os, "fsync", side_effect=NotImplementedError),
                self.assertRaisesRegex(module.MutationIOError, "POSIX file fsync"),
            ):
                module.atomic(target, b"{}")

    def test_team_runtime_imports_without_fcntl_and_read_only_command_works(self) -> None:
        runner = BUILT_SKILLS / "team-retro/scripts/team_workflow.py"
        with patch.dict(sys.modules, {"fcntl": None}):
            module = load_module(runner, "team_profile_without_fcntl")

        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(module.main(["--capabilities"]), 0)
        self.assertEqual(json.loads(output.getvalue())["mutation"], "local-write")
        with self.assertRaisesRegex(module.MutationIOError, "require POSIX fcntl"):
            module.require_profile_locking()

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate.json"
            candidate.write_text(
                json.dumps(self.example_team_profile("team-retro", "platform-team")),
                encoding="utf-8",
            )
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                prepared_output = io.StringIO()
                with redirect_stdout(prepared_output):
                    self.assertEqual(
                        module.main(
                            [
                                "profile-prepare",
                                "--name",
                                "platform-team",
                                "--input",
                                str(candidate),
                            ]
                        ),
                        0,
                    )
                plan_digest = json.loads(prepared_output.getvalue())["digest"]
                save_output = io.StringIO()
                with redirect_stdout(save_output):
                    self.assertEqual(
                        module.main(
                            [
                                "profile-save",
                                "--name",
                                "platform-team",
                                "--input",
                                str(candidate),
                                "--digest",
                                plan_digest,
                            ]
                        ),
                        2,
                    )
            self.assertEqual(json.loads(save_output.getvalue())["error"]["code"], "io_error")
            self.assertFalse((root / "config").exists())

    def test_team_profile_lock_contention_retries_until_bounded_deadline(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py", "team_profile_lock_deadline"
        )

        class ContendedLocking:
            LOCK_EX = 2
            LOCK_NB = 4

            def __init__(self) -> None:
                self.operations: list[int] = []

            def flock(self, _descriptor: int, operation: int) -> None:
                self.operations.append(operation)
                raise BlockingIOError(errno.EAGAIN, "contended")

        class Clock:
            now = 10.0

            def monotonic(self) -> float:
                return self.now

            def sleep(self, seconds: float) -> None:
                self.now += seconds

        with tempfile.TemporaryDirectory() as temporary:
            locking = ContendedLocking()
            clock = Clock()
            with (
                patch.object(module, "fcntl", locking),
                patch.object(module, "time", clock),
                patch.object(module, "LOCK_TIMEOUT_SECONDS", 0.1),
                patch.object(module, "LOCK_RETRY_SECONDS", 0.04),
                self.assertRaisesRegex(module.MutationIOError, "timed out waiting"),
            ):
                module.acquire_profile_lock(Path(temporary))

        self.assertEqual(len(locking.operations), 4)
        self.assertEqual(set(locking.operations), {locking.LOCK_EX | locking.LOCK_NB})
        self.assertAlmostEqual(clock.now, 10.1)

    def test_team_profile_lock_rejects_hardlink_before_fchmod(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_hardlinked_lock",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            lock = root / ".profile-save.lock"
            lock.write_bytes(b"")
            lock.chmod(0o600)
            os.link(lock, root / "lock-alias")
            with (
                patch.object(module.os, "fchmod") as fchmod,
                self.assertRaisesRegex(module.MutationIOError, "lock is unsafe"),
            ):
                module.acquire_profile_lock(root)
            fchmod.assert_not_called()

    def test_team_profile_backup_cleanup_preserves_shared_content(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_shared_backup",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment = {"XDG_STATE_HOME": str(root / "state")}
            with patch.dict(os.environ, environment):
                first = module.backup_reference("a" * 32, "profile", b"previous")
                second = module.backup_reference("b" * 32, "profile", b"previous")
                canonical = (
                    root
                    / "state/agent-skills/team-workflow/profile-backups"
                    / first["digest"]
                    / "content"
                )
                module.cleanup_backups(
                    {
                        "schema_version": 3,
                        "previous_profile": first,
                        "previous_settings": None,
                    }
                )
                self.assertTrue(canonical.is_file())
                self.assertTrue((module.state_root() / second["reference"]).is_file())
                module.cleanup_backups(
                    {
                        "schema_version": 3,
                        "previous_profile": second,
                        "previous_settings": None,
                    }
                )
                self.assertFalse(canonical.exists())

    def test_team_profile_recovery_requires_durable_valid_receipt(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_valid_receipt_recovery",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "durable_unlink", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                transaction_root = root / "config/agent-skills/team"
                journal = transaction_root / ".profile-save.transaction.json"
                receipt_root = root / "state/agent-skills/team-workflow/receipts"
                original_sync = module.sync_directory

                def fail_receipt_sync(path: Path) -> None:
                    if path == receipt_root:
                        raise module.MutationIOError("simulated receipt directory fsync failure")
                    original_sync(path)

                with (
                    patch.object(module, "sync_directory", side_effect=fail_receipt_sync),
                    self.assertRaisesRegex(module.MutationIOError, "receipt directory"),
                ):
                    module.recover_profile_transaction(transaction_root)

            self.assertTrue(journal.is_file())
            self.assertTrue((receipt_root / f"{plan_digest}.json").is_file())

    def test_team_profile_valid_receipt_with_prior_state_fails_closed(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_consumed_prior_state",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                transaction_root = module.profile_root(create=True)
                profile = transaction_root / "platform-team/context.json"
                settings = transaction_root / "settings.json"
                previous_profile = b'{"previous":"profile"}'
                previous_settings = b'{"previous":"settings"}'
                profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                module.atomic(profile, previous_profile)
                module.atomic(settings, previous_settings)
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "durable_unlink", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                journal = transaction_root / ".profile-save.transaction.json"
                document = json.loads(journal.read_text(encoding="utf-8"))
                report = module.state_root() / "reports" / f"{document['report_digest']}.json"
                module.atomic(profile, previous_profile)
                module.atomic(settings, previous_settings)
                module.durable_unlink(report)
                receipt = module.state_root() / "receipts" / f"{plan_digest}.json"
                backups = [
                    module.state_root() / document[field]["reference"]
                    for field in ("previous_profile", "previous_settings")
                ]

                with self.assertRaisesRegex(module.MutationIOError, "consumed plan"):
                    module.recover_profile_transaction(transaction_root)
                with self.assertRaisesRegex(module.WorkflowError, "already consumed"):
                    module.validate_plan(plan_digest, payload)

            self.assertTrue(receipt.is_file())
            self.assertTrue(journal.is_file())
            self.assertTrue(all(path.is_file() for path in backups))
            self.assertEqual(profile.read_bytes(), previous_profile)
            self.assertEqual(settings.read_bytes(), previous_settings)

    def test_team_profile_failed_receipt_fsync_requires_durable_recovery(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_failed_receipt_cleanup",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                transaction_root = root / "config/agent-skills/team"
                journal = transaction_root / ".profile-save.transaction.json"
                receipt_root = root / "state/agent-skills/team-workflow/receipts"
                receipt = receipt_root / f"{plan_digest}.json"
                original_sync = module.sync_directory

                def fail_receipt_sync(path: Path) -> None:
                    if path == receipt_root:
                        raise module.MutationIOError("simulated receipt directory fsync failure")
                    original_sync(path)

                with (
                    patch.object(module, "sync_directory", side_effect=fail_receipt_sync),
                    self.assertRaisesRegex(module.MutationIOError, "recovery stopped"),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                self.assertTrue(journal.is_file())
                self.assertTrue(receipt.exists())
                with (
                    patch.object(module, "sync_directory", side_effect=fail_receipt_sync),
                    self.assertRaisesRegex(module.MutationIOError, "receipt directory"),
                ):
                    module.recover_profile_transaction(transaction_root)
                self.assertTrue(journal.is_file())

                module.recover_profile_transaction(transaction_root)

            self.assertFalse(journal.exists())
            self.assertTrue((transaction_root / "platform-team/context.json").is_file())
            self.assertTrue((transaction_root / "settings.json").is_file())
            self.assertTrue(receipt.is_file())

    def test_team_profile_recovery_durably_removes_malformed_receipt(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_malformed_receipt_recovery",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "create_receipt", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                transaction_root = root / "config/agent-skills/team"
                receipt_root = root / "state/agent-skills/team-workflow/receipts"
                receipt = receipt_root / f"{plan_digest}.json"
                receipt.write_text("{", encoding="utf-8")
                receipt.chmod(0o600)
                synced: list[Path] = []
                original_sync = module.sync_directory

                def observe_sync(path: Path) -> None:
                    original_sync(path)
                    synced.append(path)

                with patch.object(module, "sync_directory", side_effect=observe_sync):
                    module.recover_profile_transaction(transaction_root)

            self.assertFalse(receipt.exists())
            self.assertIn(receipt_root, synced)
            self.assertFalse((transaction_root / ".profile-save.transaction.json").exists())

    def test_team_profile_recovery_rejects_receipt_with_non_exact_schema(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_non_exact_receipt_recovery",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "durable_unlink", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                transaction_root = root / "config/agent-skills/team"
                receipt = root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json"
                receipt_value = json.loads(receipt.read_text(encoding="utf-8"))
                self.assertTrue(module.valid_receipt(receipt_value, plan_digest))
                self.assertFalse(
                    module.valid_receipt({**receipt_value, "schema_version": True}, plan_digest)
                )
                self.assertFalse(
                    module.valid_receipt({**receipt_value, "consumed_at": True}, plan_digest)
                )
                receipt_value["unexpected"] = True
                receipt.write_text(json.dumps(receipt_value), encoding="utf-8")
                receipt.chmod(0o600)
                module.recover_profile_transaction(transaction_root)

            self.assertFalse(receipt.exists())
            self.assertFalse((transaction_root / "platform-team/context.json").exists())
            self.assertFalse((transaction_root / "settings.json").exists())
            self.assertFalse((transaction_root / ".profile-save.transaction.json").exists())

    def test_team_profile_recovery_preserves_newer_profile_and_journal(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_tampered_postcondition_recovery",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = json.dumps(self.example_team_profile("team-retro", "platform-team")).encode()
            environment = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            with patch.dict(os.environ, environment):
                payload = module.profile_change_payload("platform-team", raw, set_default=True)
                plan_digest, _, _ = module.prepare_plan(payload)
                with (
                    patch.object(module, "durable_unlink", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    module.apply_profile("platform-team", raw, plan_digest, set_default=True)

                transaction_root = root / "config/agent-skills/team"
                profile = transaction_root / "platform-team/context.json"
                profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                profile.write_bytes(raw + b"\n")
                profile.chmod(0o600)
                with self.assertRaisesRegex(module.MutationIOError, "neither prior nor intended"):
                    module.recover_profile_transaction(transaction_root)

            self.assertTrue((transaction_root / ".profile-save.transaction.json").is_file())
            self.assertTrue(
                (root / f"state/agent-skills/team-workflow/receipts/{plan_digest}.json").is_file()
            )
            self.assertEqual(profile.read_bytes(), raw + b"\n")

    def test_durable_unlink_can_confirm_absence_without_creating_parent(self) -> None:
        module = load_module(
            BUILT_SKILLS / "team-retro/scripts/team_workflow.py",
            "team_profile_durable_unlink_absence",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            missing_parent = root / "missing"
            module.durable_unlink(
                missing_parent / "receipt.json",
                missing_ok=True,
                sync_parent_if_missing=True,
            )
            self.assertFalse(missing_parent.exists())

            existing_parent = root / "receipts"
            existing_parent.mkdir()
            with patch.object(module, "sync_directory") as sync_directory:
                module.durable_unlink(
                    existing_parent / "receipt.json",
                    missing_ok=True,
                    sync_parent_if_missing=True,
                )
            sync_directory.assert_called_once_with(existing_parent)

    def test_all_team_skills_use_shared_runtime_and_fixed_action(self) -> None:
        actions = {
            "team-sprint-start": "planning",
            "team-sprint-close": "sprint-close",
            "team-retro": "retro",
            "team-roadmap": "roadmap",
            "slides-prompts-prepare": "slides-prompts",
        }
        source = ROOT / "shared/references/team_runtime/team_workflow.py"
        for skill, action in actions.items():
            with self.subTest(skill=skill):
                self.assertEqual(
                    (BUILT_SKILLS / skill / "scripts/team_workflow.py").read_bytes(),
                    source.read_bytes(),
                )
                result = self.run_script(skill, "team_workflow.py", "--capabilities")
                self.assertEqual(result.returncode, 0, result.stderr)
                context = {
                    "goals": ["goal"],
                    "scope": ["scope"],
                    "cadence": "weekly",
                    "baseline": "baseline",
                    "projects": ["project"],
                    "delivery_signals": ["signal"],
                }
                with tempfile.TemporaryDirectory() as temporary:
                    path = Path(temporary) / "context.json"
                    path.write_text(json.dumps(context), encoding="utf-8")
                    checked = self.run_script(
                        skill,
                        "team_workflow.py",
                        "action-check",
                        "--context-file",
                        str(path),
                        cwd=Path(temporary),
                    )
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertEqual(json.loads(checked.stdout)["action"], action)

    def test_collaboration_runners_report_invalid_syntax_as_json(self) -> None:
        for skill, runner in (
            ("mattermost", "mattermost.py"),
            ("team-sprint-start", "team_workflow.py"),
        ):
            with self.subTest(skill=skill):
                result = self.run_script(skill, runner, "unknown-command")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "error")


def stat_mode(path: Path) -> int:
    return path.stat().st_mode & 0o777


if __name__ == "__main__":
    unittest.main()

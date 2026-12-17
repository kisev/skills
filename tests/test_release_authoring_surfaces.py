"""The release authoring surfaces print their contracts (decision 80/B2-B5).

The content template materializes prefilled inventory choices with the printed
field contract; description and announcement are prose asset files; a declined
illustration never invents a prompt; a stale finalize prints the one-step
rebind command; and the runbook explains its own format with full URLs.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_application_workflows import (  # type: ignore[import-not-found]
    PortableWorkflowTests as _PortableWorkflowTests,
)
from test_application_workflows import fixture_git_env

HELPERS = _PortableWorkflowTests("run_runner")
# Keep pytest from collecting the imported shared suite a second time through
# this module's namespace.
del _PortableWorkflowTests

RELEASE_CONTENT_INLINE: dict[str, Any] = {
    "title": "Prepare reliable release publication artifacts",
    "description": "### Compatibility and migration\n\n- Migration: none\n",
    "version": "1.1.0",
    "announcement": "Three verified release outcomes.",
    "illustration_prompt": "Horizontal 16:9 editorial illustration without text or logos.",
    "milestone_title": "Release 1.1.0",
    "contributors": ["@developer"],
    "reviewers": [],
    "illustration_style": {
        "preset": "literary",
        "reference": "A restrained technical editorial",
        "custom": None,
    },
    "label_intent": {
        "change_type": "release",
        "workflow_state": None,
        "urgency": None,
        "impact": None,
        "compatibility": "minor",
        "origin": None,
    },
    "semver_rationale": "Minor: the release adds user-visible behavior.",
}


class ReleaseAuthoringSurfaceTests(unittest.TestCase):
    def _repository(
        self, root: Path, commit_message: str = "add associated behavior"
    ) -> tuple[Path, str, str]:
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
        subprocess.run(["git", "commit", "-qm", "base"], cwd=repository, env=git_env, check=True)
        subprocess.run(["git", "tag", "v1.0.0"], cwd=repository, env=git_env, check=True)
        base_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, env=git_env, text=True
        ).strip()
        source.write_text("base\ndirect\nassociated\n", encoding="utf-8")
        subprocess.run(
            ["git", "commit", "-qam", commit_message],
            cwd=repository,
            env=git_env,
            check=True,
        )
        head_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, env=git_env, text=True
        ).strip()
        return repository, base_sha, head_sha

    def _environment(self, root: Path, state: Path, head_sha: str, base_sha: str) -> dict[str, str]:
        return {
            "XDG_STATE_HOME": str(root / "state"),
            "PATH": f"{root}:{os.environ['PATH']}",
            "FAKE_GLAB_STATE": str(state),
            "FAKE_GLAB_LOG": str(root / "glab.log"),
            "FAKE_HEAD_SHA": head_sha,
            "FAKE_BASE_SHA": base_sha,
            "FAKE_ASSOCIATED_SHA": head_sha,
            "FAKE_COMPONENT_DESCRIPTION": "Closes #21, follows up #22, and documents #23.",
            "FAKE_MR_DESCRIPTION": (
                "### Compatibility and migration\n\n- Migration: none\n\n"
                "**Contributors:** @developer\n\n**Reviewers:** @reviewer\n"
            ),
        }

    def _prepared(
        self,
        root: Path,
        commit_message: str = "add associated behavior",
        env_overrides: dict[str, str] | None = None,
    ) -> tuple[dict[str, str], str, str]:
        _repository, base_sha, head_sha = self._repository(root, commit_message)
        _glab, state = HELPERS.fake_glab(root)
        environment = self._environment(root, state, head_sha, base_sha)
        if env_overrides:
            environment = {**environment, **env_overrides}
        target = "https://gitlab.example/group/project/-/merge_requests/7"
        prepared = HELPERS.run_runner(
            "release-prepare", "prepare", "--url", target, env=environment
        )
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        evidence = json.loads(prepared.stdout)["items"][0]["artifact_path"]
        inventory = HELPERS.run_runner(
            "release-prepare",
            "inventory",
            "--evidence",
            evidence,
            "--repo-root",
            str(root / "repository"),
            env=environment,
        )
        self.assertEqual(inventory.returncode, 0, inventory.stderr)
        inventory_path = json.loads(inventory.stdout)["artifact_path"]
        return environment, evidence, inventory_path

    def test_content_template_materializes_prefilled_content_and_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            result = HELPERS.run_runner(
                "release-prepare",
                "content-template",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                env=environment,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            answer = json.loads(result.stdout)
            template = json.loads(Path(answer["template_path"]).read_text(encoding="utf-8"))
            # Inventory choices are machine-prefilled; the agent edits semantics.
            self.assertEqual(template["contributors"], ["@developer"])
            self.assertEqual(template["semver_rationale"], "")
            self.assertEqual(template["illustration_style"]["preset"], "")
            self.assertIn("version_floor", answer)
            self.assertIn(answer["version_floor"]["required"], {"patch", "minor", "major"})
            self.assertNotIn("work_items", template)
            self.assertEqual(template["label_intent"]["change_type"], "release")
            self.assertEqual(template["illustration_prompt"], "")
            for asset in answer["prose_assets"]:
                self.assertTrue(Path(asset["path"]).is_file(), asset)
            contract = answer["contract"]
            self.assertIn("never read runtime sources", contract["reading_discipline"])
            self.assertIn("prefilled only when", contract["contributors_reviewers"])
            self.assertIn("decline", contract["illustration_prompt"])
            self.assertIn("humanize", contract["prose"])
            self.assertIn("scaffold", answer["next_action"]["command"])

    def test_prose_assets_and_declined_illustration_reach_the_plan(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            content_dir = root / "authoring"
            content_dir.mkdir()
            (content_dir / "release-description.md").write_text(
                "### Compatibility and migration\n\n- Migration: none\n", encoding="utf-8"
            )
            (content_dir / "release-announcement.md").write_text(
                "Three verified release outcomes.", encoding="utf-8"
            )
            content = dict(RELEASE_CONTENT_INLINE)
            del content["description"]
            del content["announcement"]
            del content["illustration_prompt"]
            content["description_file"] = "release-description.md"
            content["announcement_file"] = "release-announcement.md"
            content["illustration_prompt"] = ""
            content_path = content_dir / "release-content.json"
            content_path.write_text(json.dumps(content), encoding="utf-8")
            scaffolded = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            scaffold = json.loads(scaffolded.stdout)
            # B3: the declined illustration ships neither a prompt companion nor
            # an announcement attachment.
            self.assertEqual(len(scaffold["companions"]), 2)
            self.assertFalse(
                any("--attach" in json.dumps(request) for request in scaffold["requests"]),
                scaffold["requests"],
            )
            plan = json.loads(Path(str(scaffold["artifact_path"])).read_text(encoding="utf-8"))
            stored = plan["payload"]["release_content"]
            self.assertTrue(stored["illustration_prompt"].startswith("Illustration declined"))
            self.assertEqual(
                stored["description"], "### Compatibility and migration\n\n- Migration: none\n"
            )
            # B5: the prose travelled from the assets, never through authored JSON.
            self.assertNotIn("description_file", stored)
            markdown_path = Path(str(scaffold["markdown_path"]))
            self.assertEqual(markdown_path.name, "runbook-project-v1.1.0.md")
            pointer = json.loads(Path(str(scaffold["plan_path"])).read_text(encoding="utf-8"))
            self.assertEqual(pointer["markdown_path"], str(markdown_path))
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertIn("Declined: no artwork ships with this release.", markdown)
            self.assertIn("## Commands", markdown)
            self.assertIn("--resolvable=true", markdown)
            self.assertIn("blocks merge", markdown)
            self.assertNotIn("glab mr merge", markdown)
            self.assertNotIn("glab release create", markdown)
            self.assertNotIn("state_artifacts.py", markdown)
            self.assertNotIn("marker-run", markdown)
            self.assertNotIn("execution-status", markdown)
            self.assertNotIn("## History", markdown)
            for request in scaffold["requests"]:
                if request["command"] is not None:
                    self.assertNotIn("state_artifacts.py", request["command"])
                    self.assertNotIn("marker-run", request["command"])
                    self.assertNotIn("execution-status", request["command"])
            self.assertTrue((markdown_path.parent / "history" / markdown_path.stem).is_dir())
            # The stored plan stays finalizable: companions and requests agree.
            finalized = HELPERS.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(scaffold["plan_path"]),
                "--expected-binding",
                str(scaffold["binding"]),
                env=environment,
            )
            self.assertEqual(finalized.returncode, 0, finalized.stderr)
            self.assertEqual(json.loads(finalized.stdout)["status"], "ok")

    def test_stale_finalize_prints_the_one_step_rebind_command(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            content_path = root / "release-content.json"
            content_path.write_text(json.dumps(RELEASE_CONTENT_INLINE), encoding="utf-8")
            scaffolded = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            scaffold = json.loads(scaffolded.stdout)
            # Live drift: the release MR title changes under the plan.
            stale = HELPERS.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(scaffold["plan_path"]),
                "--expected-binding",
                str(scaffold["binding"]),
                env={**environment, "FAKE_MR_TITLE": "Changed release title"},
            )
            self.assertEqual(stale.returncode, 2, stale.stdout)
            stale_answer = json.loads(stale.stdout)
            self.assertEqual(stale_answer["status"], "stale")
            self.assertIn("rebind_command", stale_answer)
            self.assertIn("rebind", stale_answer["rebind_command"])
            self.assertIn(
                "never re-run the prepare, inventory, scaffold", stale_answer["rebind_note"]
            )
            # B4: one invocation rebinds the plan from the recorded content.
            rebound = subprocess.run(
                shlex.split(stale_answer["rebind_command"]),
                capture_output=True,
                text=True,
                env={**os.environ, **environment, "FAKE_MR_TITLE": "Changed release title"},
                check=False,
            )
            self.assertEqual(rebound.returncode, 0, rebound.stderr)
            rebind_answer = json.loads(rebound.stdout)
            self.assertEqual(rebind_answer["changed"], ["object"])
            self.assertEqual(
                rebind_answer["summary"]["checks"],
                ["fresh evidence", "fresh inventory", "recorded content reused verbatim"],
            )
            self.assertNotEqual(rebind_answer["binding"], scaffold["binding"])
            self.assertEqual(rebind_answer["finalize"]["status"], "ok")
            pointer = json.loads(
                Path(str(rebind_answer["plan_pointer_path"])).read_text(encoding="utf-8")
            )
            new_plan = json.loads(Path(str(pointer["plan_path"])).read_text(encoding="utf-8"))
            self.assertEqual(
                new_plan["payload"]["release_content"],
                RELEASE_CONTENT_INLINE,
                "the recorded content moves verbatim",
            )
            # The embedded finalize checked the freshly written plan digest.
            self.assertEqual(
                rebind_answer["finalize"]["publication_plan_digest"],
                Path(str(pointer["plan_path"])).stem,
            )

    def test_template_default_declined_illustration_scaffolds_and_schema_validates(self) -> None:
        from shared.references.portable_gitlab import contract

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            answer = HELPERS.run_runner(
                "release-prepare",
                "content-template",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                env=environment,
            )
            self.assertEqual(answer.returncode, 0, answer.stderr)
            payload = json.loads(answer.stdout)
            template_path = Path(payload["template_path"])
            template = json.loads(template_path.read_text(encoding="utf-8"))
            template.update(
                {
                    "title": "Release 1.1.0",
                    "version": "1.1.0",
                    "milestone_title": "Release 1.1.0",
                    "semver_rationale": "Minor: the release adds behavior.",
                }
            )
            template["label_intent"]["compatibility"] = "minor"
            template_path.write_text(json.dumps(template), encoding="utf-8")
            authoring = template_path.parent
            (authoring / template["description_file"]).write_text(
                "### Compatibility and migration\n\n- Migration: none\n", encoding="utf-8"
            )
            (authoring / template["announcement_file"]).write_text(
                "Выпущен релиз v1.1.0: три результата.", encoding="utf-8"
            )
            scaffolded = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(template_path),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            scaffold = json.loads(scaffolded.stdout)
            plan = json.loads(Path(str(scaffold["artifact_path"])).read_text(encoding="utf-8"))
            contract.validate_v2_artifact(plan, "publication_plan")
            self.assertFalse(
                any("--attach" in (request["command"] or "") for request in scaffold["requests"])
            )
            markdown = Path(str(scaffold["markdown_path"])).read_text(encoding="utf-8")
            self.assertIn("Отклонена: иллюстрация в релиз не входит.", markdown)
            self.assertIn("## Заголовок", markdown)

            accepted = dict(template)
            accepted["illustration_prompt"] = "A precise editorial illustration."
            accepted_path = authoring / "accepted.json"
            accepted_path.write_text(json.dumps(accepted), encoding="utf-8")
            refused = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(accepted_path),
                env=environment,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertIn("release content is invalid", refused.stderr)

    def test_version_floor_refuses_patch_over_breaking_and_accepts_minor_over_feat(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(
                root, commit_message="feat: add associated behavior"
            )
            feat_env = {**environment, "FAKE_COMPONENT_LABELS": "[]"}
            answer = HELPERS.run_runner(
                "release-prepare",
                "content-template",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                env=feat_env,
            )
            self.assertEqual(answer.returncode, 0, answer.stderr)
            payload = json.loads(answer.stdout)
            floor = payload["version_floor"]
            self.assertEqual(floor["required"], "minor")
            head_short = subprocess.check_output(
                ["git", "rev-parse", "--short=7", environment["FAKE_HEAD_SHA"]],
                cwd=root / "repository",
                text=True,
            ).strip()
            self.assertIn(
                {"source": head_short, "level": "minor", "reason": "feature_commit"},
                floor["signals"],
            )

            content_path = root / "release-content.json"
            minor_content = dict(RELEASE_CONTENT_INLINE)
            minor_content["description_file"] = "release-description.md"
            minor_content["announcement_file"] = "release-announcement.md"
            del minor_content["description"]
            del minor_content["announcement"]
            content_path.write_text(json.dumps(minor_content), encoding="utf-8")
            (root / "release-description.md").write_text("Release notes.\n", encoding="utf-8")
            (root / "release-announcement.md").write_text(
                "Выпущен релиз v1.1.0: три результата.\n", encoding="utf-8"
            )
            accepted = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=feat_env,
            )
            self.assertEqual(accepted.returncode, 0, accepted.stderr)

            patch_content = dict(minor_content)
            patch_content["version"] = "1.0.1"
            patch_content["label_intent"] = {
                **minor_content["label_intent"],
                "compatibility": "patch",
            }
            patch_content["semver_rationale"] = "Patch: fix only."

            missing_rationale = dict(minor_content)
            del missing_rationale["semver_rationale"]
            content_path.write_text(json.dumps(missing_rationale), encoding="utf-8")
            refused = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=feat_env,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertIn("release content is invalid", refused.stderr)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            breaking_env, evidence, inventory_path = self._prepared(
                root,
                env_overrides={"FAKE_COMPONENT_DESCRIPTION": "BREAKING: changes the public API"},
            )
            content_path = root / "release-content.json"
            content_path.write_text(json.dumps(patch_content), encoding="utf-8")
            (root / "release-description.md").write_text("Release notes.\n", encoding="utf-8")
            (root / "release-announcement.md").write_text(
                "Выпущен релиз v1.0.1: три результата.\n", encoding="utf-8"
            )
            refused = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=breaking_env,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertIn("major evidence", refused.stderr)
            self.assertIn("!17 (breaking_mr)", refused.stderr)

    def test_pre_one_boundary_versions_and_illustration_presets(self) -> None:
        from shared.references.portable_gitlab import contract

        base_content: dict[str, Any] = {
            **RELEASE_CONTENT_INLINE,
            "contributors": [],
            "reviewers": [],
            "illustration_prompt": contract.ILLUSTRATION_DECLINED_NOTE,
            "illustration_style": {"preset": "", "reference": None, "custom": None},
            "semver_rationale": "Minor: behavior added.",
        }
        inventory = {
            "previous_ref": "v0.5.3",
            "contributors": [],
            "reviewers": [],
        }
        for version in ("0.5.3",):
            content = {
                **base_content,
                "version": version,
                "label_intent": {**base_content["label_intent"], "compatibility": "patch"},
            }
            self.assertFalse(contract.release_content_is_valid(content, inventory))
        for version, compatibility in (
            ("0.5.4", "patch"),
            ("0.6.0", "minor"),
            ("1.0.0", "major"),
        ):
            content = {
                **base_content,
                "version": version,
                "label_intent": {**base_content["label_intent"], "compatibility": compatibility},
            }
            self.assertTrue(contract.release_content_is_valid(content, inventory), version)
        accepted_illustration = {
            **base_content,
            "illustration_prompt": "A precise editorial illustration.",
        }
        self.assertFalse(contract.release_content_shape_is_valid(accepted_illustration))

    def test_runbook_names_language_history_and_plain_commands(self) -> None:
        from shared.references.portable_gitlab import contract

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            content_path = root / "release-content.json"
            russian = dict(RELEASE_CONTENT_INLINE)
            russian["description"] = "### Совместимость\n\n- Миграция: не требуется\n"
            russian["announcement"] = "Выпущен релиз v1.1.0: три результата."
            content_path.write_text(json.dumps(russian), encoding="utf-8")
            scaffolded = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            first = json.loads(scaffolded.stdout)
            markdown_path = Path(str(first["markdown_path"]))
            self.assertEqual(markdown_path.name, "runbook-project-v1.1.0.md")
            markdown = markdown_path.read_text(encoding="utf-8")
            for heading in ("## Версия", "## Заголовок", "## Описание", "## Анонс", "## Команды"):
                self.assertIn(heading, markdown)
            self.assertNotIn("## Title", markdown)
            self.assertNotIn("## History", markdown)
            self.assertNotIn("state_artifacts.py", markdown)
            self.assertNotIn("marker-run", markdown)
            self.assertNotIn("execution-status", markdown)
            previous = markdown_path.read_bytes()

            russian["title"] = "Подготовить релиз 1.1.0"
            content_path.write_text(json.dumps(russian), encoding="utf-8")
            again = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=environment,
            )
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertNotIn("## History", markdown_path.read_text(encoding="utf-8"))
            history = markdown_path.parent / "history" / markdown_path.stem
            self.assertTrue(any(history.glob("*.md")))
            self.assertNotEqual(previous, markdown_path.read_bytes())

        self.assertEqual(
            contract.release_runbook_name(
                {"target": {"project_path": "group/common-cronjob"}}, {"version": "3.1.0"}
            ),
            "runbook-common-cronjob-v3.1.0.md",
        )
        self.assertEqual(
            contract.release_runbook_name(
                {"target": {"project_path": "group/common-statefulset"}}, {"version": "5.1.0"}
            ),
            "runbook-common-statefulset-v5.1.0.md",
        )

    def test_generated_commands_carry_explicit_host(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            content_path = root / "release-content.json"
            content = {
                **RELEASE_CONTENT_INLINE,
                "title": "Prepared release title",
                "description": "### Compatibility and migration\n\n- Migration: none\n",
            }
            content_path.write_text(json.dumps(content), encoding="utf-8")
            scaffolded = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            answer = json.loads(scaffolded.stdout)
            commands = [request["command"] for request in answer["requests"] if request["command"]]
            self.assertTrue(commands)
            for command in commands:
                arguments = shlex.split(command)
                self.assertEqual(arguments[0], "glab")
                if arguments[1] == "api":
                    self.assertIn("--hostname", arguments)
                    self.assertEqual(arguments[arguments.index("--hostname") + 1], "gitlab.example")
                if "-R" in arguments:
                    self.assertEqual(
                        arguments[arguments.index("-R") + 1],
                        "https://gitlab.example/group/project",
                    )
                if arguments[1] in {"mr", "issue"}:
                    self.assertIn("-R", arguments)

    def test_announcement_states_are_idempotent_and_never_duplicate(self) -> None:
        from shared.references.portable_gitlab import contract

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            announcement = "Выпущен релиз v1.1.0: три результата."
            content = {
                **RELEASE_CONTENT_INLINE,
                "announcement": announcement,
                "illustration_prompt": contract.ILLUSTRATION_DECLINED_NOTE,
                "illustration_style": {"preset": "", "reference": None, "custom": None},
                "semver_rationale": "Minor: behavior added.",
            }
            inventory = {
                "previous_ref": "v1.0.0",
                "previous_sha": "a" * 40,
                "head_sha": "b" * 40,
                "revision_range": "a..b",
                "milestone_candidates": [],
            }
            label_review = {
                "add": [],
                "remove": [],
                "proposed": [],
                "decisions": [],
                "complete": True,
            }
            base_bundle = {
                "target": {
                    "hostname": "gitlab.example",
                    "project_path": "group/project",
                    "project_id": 19,
                    "iid": 7,
                    "url": "https://gitlab.example/group/project/-/merge_requests/7",
                },
                "object": {"title": "Release", "description": "Notes"},
                "merge_policy": {"all_threads_resolved": True, "complete": True, "reason": None},
                "discussions": {"items": []},
            }
            state = contract.announcement_note(base_bundle, "1.1.0", announcement)
            self.assertEqual(state, {"state": "missing", "note_id": None})
            missing_requests = contract.release_request_specs(
                root, base_bundle, content, inventory, label_review, True
            )
            creation = next(
                request for request in missing_requests if request["id"] == "publish-announcement"
            )
            self.assertIn("glab mr note create", creation["command"])
            self.assertIn("--resolvable=true", creation["command"])
            self.assertIn("--message", creation["command"])
            self.assertNotIn("--attach", creation["command"])

            unchanged_bundle = {
                **base_bundle,
                "discussions": {
                    "items": [
                        {
                            "id": "thread",
                            "notes": [{"id": 123, "system": False, "body": f" {announcement}\n"}],
                        }
                    ]
                },
            }
            self.assertEqual(
                contract.announcement_note(unchanged_bundle, "1.1.0", announcement),
                {"state": "unchanged", "note_id": 123},
            )
            unchanged_requests = contract.release_request_specs(
                root, unchanged_bundle, content, inventory, label_review, True
            )
            self.assertFalse(
                any(request["id"] == "publish-announcement" for request in unchanged_requests)
            )
            unchanged_markdown = contract.release_publication_markdown(
                unchanged_bundle, inventory, content, label_review, unchanged_requests, True
            )
            self.assertIn("уже опубликован", unchanged_markdown)
            self.assertNotIn("glab mr note create", unchanged_markdown)
            self.assertNotIn("notes/123", unchanged_markdown)

            changed_bundle = {
                **base_bundle,
                "discussions": {
                    "items": [
                        {
                            "id": "thread",
                            "notes": [
                                {
                                    "id": 123,
                                    "system": False,
                                    "body": "Выпущен релиз v1.1.0: старый текст.",
                                }
                            ],
                        }
                    ]
                },
            }
            changed_requests = contract.release_request_specs(
                root, changed_bundle, content, inventory, label_review, True
            )
            publish = [
                request for request in changed_requests if request["id"] == "publish-announcement"
            ]
            self.assertEqual(len(publish), 1)
            self.assertIn("glab api --hostname gitlab.example --method PUT", publish[0]["command"])
            self.assertIn("projects/19/merge_requests/7/notes/123", publish[0]["command"])
            self.assertNotIn("note create", publish[0]["command"])
            changed_markdown = contract.release_publication_markdown(
                changed_bundle, inventory, content, label_review, changed_requests, True
            )
            self.assertIn("123", changed_markdown)
            self.assertEqual(
                changed_markdown.count("glab api --hostname gitlab.example --method PUT"), 1
            )
            rendered_again = contract.release_publication_markdown(
                changed_bundle,
                inventory,
                content,
                label_review,
                contract.release_request_specs(
                    root, changed_bundle, content, inventory, label_review, True
                ),
                True,
            )
            self.assertEqual(
                rendered_again.count("glab api --hostname gitlab.example --method PUT"), 1
            )
            self.assertNotIn("glab mr note create", changed_markdown)

    def test_milestone_derivation_and_content_template_prefill(self) -> None:
        from shared.references.portable_gitlab import contract

        self.assertEqual(
            contract.derived_milestone_title(
                {
                    "milestone_candidates": [
                        {
                            "title": "Release 1.1.0",
                            "provenance": [{"source": "release_merge_request"}],
                        },
                        {
                            "title": "Other",
                            "provenance": [
                                {"source": "component_merge_request", "merge_request_iid": 2}
                            ],
                        },
                    ]
                }
            ),
            "Release 1.1.0",
        )
        self.assertEqual(
            contract.derived_milestone_title(
                {
                    "milestone_candidates": [
                        {
                            "title": "v2.0.0",
                            "provenance": [
                                {"source": "component_merge_request", "merge_request_iid": 2}
                            ],
                        },
                        {
                            "title": "v2.0.0",
                            "provenance": [
                                {"source": "component_merge_request", "merge_request_iid": 3}
                            ],
                        },
                    ]
                }
            ),
            "v2.0.0",
        )
        self.assertIsNone(
            contract.derived_milestone_title(
                {
                    "milestone_candidates": [
                        {"title": "v1.0.0", "provenance": [{"source": "project_milestone"}]}
                    ]
                }
            )
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(
                root, env_overrides={"FAKE_MILESTONE_TITLE": "Release 1.1.0"}
            )
            result = HELPERS.run_runner(
                "release-prepare",
                "content-template",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                env=environment,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            answer = json.loads(result.stdout)
            template = json.loads(Path(answer["template_path"]).read_text(encoding="utf-8"))
            self.assertEqual(template["milestone_title"], "Release 1.1.0")
            self.assertIn("ask the user only", answer["contract"]["milestone_title"])

    def test_release_freshness_binds_only_runbook_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            content_path = root / "release-content.json"
            content_path.write_text(json.dumps(RELEASE_CONTENT_INLINE), encoding="utf-8")
            scaffolded = HELPERS.run_runner(
                "release-prepare",
                "scaffold",
                "--bundle",
                evidence,
                "--inventory",
                inventory_path,
                "--content",
                str(content_path),
                env=environment,
            )
            self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
            scaffold = json.loads(scaffolded.stdout)
            log = Path(environment["FAKE_GLAB_LOG"])
            log.write_text("", encoding="utf-8")
            ignored_changes = {
                **environment,
                "FAKE_GLAB_STATE": str(
                    Path(environment["FAKE_GLAB_STATE"]).parent / "changed-state"
                ),
                "FAKE_DISCUSSION": "1",
                "FAKE_CHANGED_PATH": "changed.txt",
                "FAKE_RELEASE_COMMITS_JSON": json.dumps([{"id": "deadbeef"}]),
            }
            Path(ignored_changes["FAKE_GLAB_STATE"]).write_text("changed", encoding="utf-8")
            ok = HELPERS.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(scaffold["plan_path"]),
                "--expected-binding",
                str(scaffold["binding"]),
                env=ignored_changes,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["result"]["changed"], [])
            endpoints = [
                json.loads(line)[-1]
                for line in log.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            for forbidden in ("/changes", "/commits", "/pipelines", "/tree?", "/files/"):
                self.assertFalse(
                    any(
                        endpoint.startswith("projects/19/merge_requests/7")
                        and forbidden in endpoint
                        for endpoint in endpoints
                    ),
                    (forbidden, endpoints),
                )
            self.assertFalse(
                any(
                    endpoint.startswith("projects/19/merge_requests/7/discussions")
                    for endpoint in endpoints
                )
            )
            self.assertIn("projects/19/merge_requests/7", endpoints)
            self.assertTrue(
                any(endpoint.startswith("projects/19/labels") for endpoint in endpoints)
            )

            for override in (
                {"FAKE_MR_TITLE": "Changed release title"},
                {"FAKE_MR_LABELS": json.dumps(["ship-ready"])},
                {"FAKE_MILESTONE_TITLE": "Other milestone"},
            ):
                stale = HELPERS.run_runner(
                    "release-prepare",
                    "finalize",
                    "--plan",
                    str(scaffold["plan_path"]),
                    "--expected-binding",
                    str(scaffold["binding"]),
                    env={**environment, **override},
                )
                self.assertEqual(stale.returncode, 2, stale.stdout)
                result = json.loads(stale.stdout)["result"]
                self.assertEqual(result["status"], "stale")
                self.assertIn("object", result["changed"])

            people_stale = HELPERS.run_runner(
                "release-prepare",
                "finalize",
                "--plan",
                str(scaffold["plan_path"]),
                "--expected-binding",
                str(scaffold["binding"]),
                env={
                    **environment,
                    "FAKE_APPROVED_BY": json.dumps(
                        [{"user": {"username": "new-reviewer", "name": "New Reviewer"}}]
                    ),
                },
            )
            self.assertEqual(people_stale.returncode, 2, people_stale.stdout)
            self.assertIn("release_inventory", json.loads(people_stale.stdout)["result"]["changed"])

    def test_content_input_refusals_name_the_field(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment, evidence, inventory_path = self._prepared(root)
            content_dir = root / "authoring"
            content_dir.mkdir()

            def scaffold_with(payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
                path = content_dir / "content.json"
                path.write_text(json.dumps(payload), encoding="utf-8")
                completed: subprocess.CompletedProcess[str] = HELPERS.run_runner(
                    "release-prepare",
                    "scaffold",
                    "--bundle",
                    evidence,
                    "--inventory",
                    inventory_path,
                    "--content",
                    str(path),
                    env=environment,
                )
                return completed

            unknown = dict(RELEASE_CONTENT_INLINE)
            unknown["summary_file"] = "extra.md"
            refused = scaffold_with(unknown)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("unknown keys", refused.stderr)
            self.assertIn("summary_file", refused.stderr)

            (content_dir / "release-description.md").write_text("Prose.\n", encoding="utf-8")
            both = dict(RELEASE_CONTENT_INLINE)
            both["description_file"] = "release-description.md"
            both["illustration_prompt"] = None
            refused = scaffold_with(both)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("never both", refused.stderr)

            missing = dict(RELEASE_CONTENT_INLINE)
            missing["illustration_prompt"] = None
            missing["description"] = None
            missing["description_file"] = "absent-description.md"
            refused = scaffold_with(missing)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("author the file first", refused.stderr)

            declined = dict(RELEASE_CONTENT_INLINE)
            declined["illustration_prompt"] = None
            refused = scaffold_with(declined)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("never invent", refused.stderr)


if __name__ == "__main__":
    unittest.main()

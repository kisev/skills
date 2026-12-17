from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pytest
from jsonschema import FormatChecker, ValidationError
from jsonschema.validators import validator_for

from scripts import eval_runner
from shared.references.portable_gitlab import contract
from shared.references.portable_gitlab.contract import WorkflowError, validate_v2_artifact
from tests.test_work_item_contract import item as work_item

if TYPE_CHECKING:
    from jsonschema.protocols import Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATHS = {
    "apps/reviewmatic/src/reviewmatic/portable/portable_gitlab/artifact-contracts-v2.schema.json",
    "evals/schemas/result-v1.schema.json",
    "evals/schemas/scenario-v1.schema.json",
    "shared/references/portable_gitlab/artifact-contracts-v2.schema.json",
    "shared/references/post-success-marker.schema.json",
    "shared/references/team_runtime/team-context.schema.json",
    "shared/references/people_runtime/people-context.schema.json",
    "shared/references/work-item-contract.schema.json",
    "skills/skill-doctor/references/diagnosis.schema.json",
    "skills/taskmatic/references/snapshot.schema.json",
    # Synchronized authored copies of shared canon schemas; byte/mode parity
    # with the canonical files is enforced by task generate:check.
    "skills/askme/references/work-item-contract.schema.json",
    "skills/goal/references/work-item-contract.schema.json",
    "skills/mr-prepare/references/portable-gitlab-contracts-v2.schema.json",
    "skills/release-prepare/references/portable-gitlab-contracts-v2.schema.json",
    "skills/release-review/references/portable-gitlab-contracts-v2.schema.json",
    "skills/task-prepare/references/work-item-contract.schema.json",
    "skills/task-review/references/work-item-contract.schema.json",
    "skills/team-1on1/references/people-context.schema.json",
    "skills/team-agreements/references/people-context.schema.json",
    "skills/team-feedback/references/people-context.schema.json",
    "skills/team-health/references/people-context.schema.json",
    "skills/team-health/references/team-context.schema.json",
    "skills/team-incident/references/people-context.schema.json",
    "skills/team-incident/references/team-context.schema.json",
    "skills/team-onboarding/references/people-context.schema.json",
    "skills/team-onboarding/references/team-context.schema.json",
    "skills/team-people/references/people-context.schema.json",
    "skills/team-people/references/team-context.schema.json",
    "skills/team-performance/references/people-context.schema.json",
    "skills/team-performance/references/team-context.schema.json",
    "skills/team-report/references/people-context.schema.json",
    "skills/team-report/references/team-context.schema.json",
    "skills/team-retro/references/people-context.schema.json",
    "skills/team-retro/references/team-context.schema.json",
    "skills/team-roadmap/references/people-context.schema.json",
    "skills/team-roadmap/references/team-context.schema.json",
    "skills/team-sprint-close/references/people-context.schema.json",
    "skills/team-sprint-close/references/team-context.schema.json",
    "skills/team-sprint-start/references/people-context.schema.json",
    "skills/team-sprint-start/references/team-context.schema.json",
}
DIGEST = "a" * 64
CREATED_AT = "2026-09-14T00:00:00Z"


def load(path: str | Path) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def validator(path: str) -> Validator:
    schema = load(path)
    validator_type = validator_for(schema)
    validator_type.check_schema(schema)
    return validator_type(schema, format_checker=FormatChecker())


@pytest.mark.parametrize(
    "path",
    [
        "shared/references/portable_gitlab/artifact-contracts-v2.schema.json",
        "apps/reviewmatic/src/reviewmatic/portable/portable_gitlab/artifact-contracts-v2.schema.json",
    ],
)
def test_advisory_review_history_schema(path: str) -> None:
    schema = load(path)["$defs"]["incremental_review"]["properties"]["history_context"]
    check = validator_for(schema)(schema)
    instance: dict[str, Any] = {
        "policy": "advisory",
        "snapshot": {"plan_digest": DIGEST},
        "findings": [{"id": "old-finding", "summary": "Historical observation"}],
        "publications": [],
        "recommended_issues": [],
        "rejected_candidates": [],
        "decisions": [{"id": "old-finding", "reason": "Observed on the previous snapshot"}],
        "warnings": ["incompatible baseline: using full analysis"],
    }
    check.validate(instance)
    with pytest.raises(ValidationError):
        check.validate({**instance, "policy": "mandatory"})


@pytest.mark.parametrize(
    ("definition", "instance"),
    [
        (
            "thread_decision",
            {
                "id": "42",
                "url": "https://gitlab.example/group/project/-/merge_requests/7#note_42",
                "state": "open",
                "assessment": "accepted",
                "severity": "medium",
                "rationale": "The retry still duplicates writes.",
                "outcome": "reply",
                "proposed_response": "Reuse the request key.",
                "routing_response": "The correction is proposed in a positioned thread.",
                "fix_mode": "suggestion",
                "patch": None,
                "fixing_commit": None,
                "last_note_id": 42,
                "last_note_body_sha256": DIGEST,
                "thread_sha256": DIGEST,
                "suggestions": [
                    {"path": "review.txt", "line": 2, "body": "```suggestion\nkeyed retry\n```"}
                ],
            },
        ),
        (
            "response",
            {
                "id": "critic-retry",
                "decision": "accept",
                "reason": "Confirmed on the exact head.",
                "severity_override": {
                    "original_severity": "high",
                    "severity": "medium",
                    "reason": "Only opt-in retry callers are affected.",
                },
            },
        ),
        (
            "finding_publication",
            {
                "finding_id": "critic-retry",
                "revision": 1,
                "type": "existing_thread",
                "thread_id": "42",
                "path": None,
                "line": None,
                "old_line": None,
                "body": "The existing discussion owns the validated fix.",
                "fix_mode": "not_required",
                "patch": None,
                "patch_path": None,
                "patch_sha256": None,
            },
        ),
        (
            "recommended_issue",
            {
                "id": "policy-doc",
                "revision": 1,
                "title": "Document the existing retry policy",
                "problem": "The policy is not discoverable.",
                "evidence": ["The guide omits the existing option."],
                "minimum_fix": "Document the option.",
                "importance": "Non-blocking operational improvement.",
                "risk": "Operators may select an unsuitable policy.",
                "reason_out_of_scope": "This MR does not alter the option.",
                "existing_task": None,
            },
        ),
        (
            "merge_base_delta",
            {
                "merge_base": "b" * 40,
                "files": 3,
                "insertions": 21,
                "deletions": 4,
                "binary_files": 0,
            },
        ),
        (
            "exact_git",
            {
                "repo_root": "/tmp/repository",
                "refs": {"base_sha": "b" * 40, "start_sha": "c" * 40, "head_sha": "d" * 40},
                "changed_paths": ["src/retry.py"],
                "diff_sha256": DIGEST,
                "complete": True,
                "errors": [],
                "delta": {
                    "merge_base": "b" * 40,
                    "files": 3,
                    "insertions": 21,
                    "deletions": 4,
                    "binary_files": 0,
                },
            },
        ),
    ],
)
def test_review_extensions_have_concrete_valid_instances(
    definition: str, instance: dict[str, Any]
) -> None:
    schema = load("shared/references/portable_gitlab/artifact-contracts-v2.schema.json")
    schema.pop("oneOf")
    schema["$ref"] = f"#/$defs/{definition}"
    validator_for(schema)(schema).validate(instance)


def envelope(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": f"portable-gitlab/{kind}/v2",
        "schema_version": 2,
        "kind": kind,
        "created_at": CREATED_AT,
        "payload": payload,
    }


def canonical_digest(value: object) -> str:
    return hashlib.sha256(
        (
            json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode()
    ).hexdigest()


def component() -> dict[str, Any]:
    return {"items": [], "complete": True, "errors": [], "pages": 1, "truncated": False}


def artifact_instances() -> list[dict[str, Any]]:
    context_binding = {
        "evidence_digest": DIGEST,
        "artifact_root": "/tmp/portable-artifacts",
        "repo_root": "/tmp/repository",
        "base_sha": "a",
        "start_sha": "b",
        "head_sha": "c",
        "target_sha": None,
        "target_ref": None,
    }
    context_package_mr = envelope(
        "context_package",
        {
            "schema": "portable-gitlab/context-package/v2",
            "mode": "mr",
            "binding": context_binding,
            "goal": {"status": "known", "text": "Bound the retry write behind an idempotency key."},
            "acceptance_criteria": {"status": "unknown", "items": []},
            "background": "Conversation summary prepared for a future transfer.",
            "claims": [
                {
                    "id": "claim-description",
                    "kind": "author_claim",
                    "statement": "The description says the retry is already safe.",
                    "sources": ["MR description section 'Behavior'"],
                },
                {
                    "id": "claim-agreed",
                    "kind": "agreed_requirement",
                    "statement": "Retries must stay idempotent.",
                    "sources": ["Discussion 42 reviewer request"],
                    "disputed_by": ["claim-description"],
                },
            ],
            "constraints": ["Do not change public callers."],
            "prior_decisions": [
                {
                    "id": "prior-thread-42",
                    "decision": "resolve: the exact head already bounds the write.",
                    "source": "https://gitlab.example/group/project/-/merge_requests/7#note_42",
                }
            ],
            "questions": [
                {
                    "id": "q-retry",
                    "subject": "Does the exact head always set the idempotency key?",
                    "source": "Discussion 42 of the collected evidence",
                    "critic": True,
                    "context_digest": DIGEST,
                }
            ],
            "thread_registry": [
                {
                    "id": "42",
                    "url": "https://gitlab.example/group/project/-/merge_requests/7#note_42",
                    "state": "open",
                    "summary": "A reviewer remarked on the retry path.",
                    "review_relevance": "The change touches this path; the remark is assessed directly.",
                }
            ],
            "supersedes": None,
            "external_mutations": False,
        },
    )
    context_package_local = envelope(
        "context_package",
        {
            "schema": "portable-gitlab/context-package/v2",
            "mode": "local",
            "binding": {
                "evidence_digest": DIGEST,
                "artifact_root": "/tmp/portable-artifacts",
                "repo_root": "/tmp/repository",
                "base_sha": "a",
                "head_sha": "c",
                "ref": None,
                "sections": {
                    "committed": DIGEST,
                    "staged": DIGEST,
                    "unstaged": DIGEST,
                    "untracked": DIGEST,
                },
            },
            "goal": {"status": "unknown"},
            "acceptance_criteria": {"status": "unknown", "items": []},
            "background": "",
            "claims": [],
            "constraints": [],
            "prior_decisions": [],
            "questions": [],
            "supersedes": None,
            "external_mutations": False,
        },
    )
    evidence = envelope(
        "evidence_snapshot",
        {
            "schema_version": 2,
            "profile": "mr-prepare",
            "external_mutations": False,
            "target": {},
            "project": {},
            "object": {},
            "labels": component(),
            "label_catalog": {"items": [], "complete": True},
            "changed_files": component(),
            "commits": component(),
            "pipelines": component(),
            "discussions": component(),
            "merge_policy": {
                "all_threads_resolved": True,
                "complete": True,
                "reason": None,
            },
            "gaps": [],
            "head_sha": "c",
            "base_sha": "a",
            "start_sha": "b",
            "artifact_root": "/tmp/portable-artifacts",
            "prepared_at": CREATED_AT,
            "components_complete": {
                "project": True,
                "labels": True,
                "object": True,
                "changed_files": True,
                "commits": True,
                "pipelines": True,
                "discussions": True,
            },
            "retrieval_complete": True,
        },
    )
    inventory = envelope(
        "release_inventory",
        {
            "schema_version": 2,
            "profile": "release-prepare",
            "external_mutations": False,
            "evidence_digest": DIGEST,
            "target": {},
            "repo_root": "/tmp/repository",
            "project_id": 1,
            "hostname": "gitlab.example",
            "head_sha": "c",
            "component_target_branch": "main",
            "previous_ref": "v1.0.0",
            "previous_ref_explicit": True,
            "previous_sha": "a",
            "previous_tag": {},
            "revision_range": "a..c",
            "commits": [],
            "merge_requests": [],
            "direct_commits": [],
            "contributors": [],
            "reviewers": [],
            "milestone_candidates": [],
            "work_item_candidates": [],
            "collection_completeness": {
                "component_merge_requests": True,
                "project_milestones": True,
                "work_items": True,
            },
            "gaps": [],
            "errors": [],
            "warnings": [],
            "complete": True,
            "artifact_root": "/tmp/portable-artifacts",
            "prepared_at": CREATED_AT,
            "counts": {
                "commits": 0,
                "merge_requests": 0,
                "direct_commits": 0,
                "contributors": 0,
                "reviewers": 0,
                "milestone_candidates": 0,
                "work_item_candidates": 0,
                "gaps": 0,
                "errors": 0,
                "warnings": 0,
            },
        },
    )
    publication = envelope(
        "publication_plan",
        {
            "profile": "mr-prepare",
            "target": {},
            "external_mutations": False,
            "evidence_digest": DIGEST,
            "complete": True,
            "markdown": "# Publication plan",
            "plan_name": "mr-publication.md",
            "mr_content": {
                "locale": "en",
                "title": "Clarify the observed behavior",
                "description": "## Context\n\nExplain verified behavior.",
                "change_summary": ["Preserve the purpose and clarify checks."],
                "limitations": [],
                "template": {"id": None, "rationale": "No templates were found."},
                "preservation_notes": ["Retained all verified facts."],
                "label_assessments": [],
                "semver_impact": "none",
                "semver_rationale": "Documentation only.",
            },
            "requests": [],
            "label_review": {
                "complete": True,
                "catalog_sha256": canonical_digest([]),
                "catalog": [],
                "assessments": [],
                "current": [],
                "add": [],
                "remove": [],
                "proposed": [],
                "unresolved": [],
                "semver": {"impact": "none", "candidates": [], "selected": None},
            },
        },
    )
    release_publication = envelope(
        "publication_plan",
        {
            "profile": "release-prepare",
            "target": {},
            "external_mutations": False,
            "evidence_digest": DIGEST,
            "complete": True,
            "markdown": "# Release example v1.1.0",
            "plan_name": "release-publication.md",
            "inventory_digest": DIGEST,
            "release_version": "1.1.0",
            "companions": [],
            "label_review": contract.review_labels(
                {"labels": {"items": [], "complete": True}, "object": {"labels": []}},
                {
                    **dict.fromkeys(contract.LABEL_ROLE_VALUES),
                    "change_type": "release",
                    "compatibility": "minor",
                },
            ),
            "release_content": {
                "title": "Release 1.1.0",
                "description": "Release notes.",
                "version": "1.1.0",
                "announcement": "Выпущен релиз v1.1.0.",
                "illustration_prompt": (
                    "Illustration declined for this release: no artwork ships with it."
                ),
                "label_intent": {
                    "change_type": "release",
                    "workflow_state": None,
                    "urgency": None,
                    "impact": None,
                    "compatibility": "minor",
                    "origin": None,
                },
                "milestone_title": "Release 1.1.0",
                "contributors": [],
                "reviewers": [],
                "illustration_style": {"preset": "", "reference": None, "custom": None},
                "semver_rationale": "Minor: the release adds user-visible behavior.",
            },
            "requests": [],
        },
    )
    finalized = envelope(
        "finalize_report",
        {
            "status": "ok",
            "changed": [],
            "complete": True,
            "evidence_digest": DIGEST,
            "evidence_kind": "evidence_snapshot",
            "evidence_fingerprint_digest": DIGEST,
            "external_mutations": False,
            "head_sha": "c",
        },
    )
    return [
        evidence,
        inventory,
        publication,
        release_publication,
        finalized,
        context_package_mr,
        context_package_local,
    ]


def test_every_committed_json_schema_uses_a_valid_meta_schema() -> None:
    listed_paths = set(
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.schema.json"],
            cwd=ROOT,
            text=True,
        ).splitlines()
    )
    paths = {path for path in listed_paths if (ROOT / path).is_file()}
    assert paths == SCHEMA_PATHS
    for path in sorted(paths):
        validator(path)


def validate_eval_contract_instances() -> None:
    scenario_validator = validator("evals/schemas/scenario-v1.schema.json")
    scenarios = sorted((ROOT / "evals/scenarios").glob("*.json"))
    assert len(scenarios) == 289
    for path in scenarios:
        scenario_validator.validate(load(path.relative_to(ROOT)))

    scenario = load("evals/scenarios/golden-goal.en.json")
    args = argparse.Namespace(offline=True)
    result = eval_runner.result_for(scenario, args, ROOT)
    validator("evals/schemas/result-v1.schema.json").validate(result)


def validate_shared_contract_instances() -> None:
    validator("shared/references/post-success-marker.schema.json").validate(
        {
            "schema": "agent-skills/post-success-marker/v1",
            "marker_id": DIGEST,
            "skill": "mr-prepare",
            "action_id": "finding:example:create",
            "binding_digest": DIGEST,
            "mutation_digest": DIGEST,
            "exit_status": 0,
            "succeeded_at": CREATED_AT,
        }
    )
    validator("shared/references/team_runtime/team-context.schema.json").validate(
        load("shared/references/team_runtime/team-context.example.json")
    )
    people_validator = validator("shared/references/people_runtime/people-context.schema.json")
    people_validator.validate(load("shared/references/people_runtime/people-context.example.json"))
    people_validator.validate(
        {
            "schema_version": 1,
            "profile": "minimal-team",
            "reports": [
                {
                    "name": "Minimal Report",
                    "one_on_one": {"frequency": "monthly", "minutes": 45},
                }
            ],
        }
    )
    validator("shared/references/work-item-contract.schema.json").validate(cast("Any", work_item()))
    artifact_validator = validator(
        "shared/references/portable_gitlab/artifact-contracts-v2.schema.json"
    )
    instances = artifact_instances()
    assert {instance["kind"] for instance in instances} == {
        "context_package",
        "evidence_snapshot",
        "finalize_report",
        "publication_plan",
        "release_inventory",
    }
    for instance in instances:
        artifact_validator.validate(instance)
        validate_v2_artifact(instance, instance["kind"])

    # The meaningful-context binding is optional in the canonical schema so
    # historical artifacts stay readable, but any present binding must be a
    # real digest.
    context_package_mr = next(
        instance
        for instance in instances
        if instance["kind"] == "context_package" and instance["payload"]["mode"] == "mr"
    )
    mr_package = dict(context_package_mr["payload"])
    bad_question = copy.deepcopy(mr_package["questions"][0])
    bad_question["context_digest"] = "not-a-digest"
    invalid_package = copy.deepcopy(context_package_mr)
    invalid_package["payload"] = {**mr_package, "questions": [bad_question]}
    with pytest.raises(ValidationError):
        artifact_validator.validate(invalid_package)

    schema_path = ROOT / "shared/references/portable_gitlab/artifact-contracts-v2.schema.json"
    schema_text = schema_path.read_text(encoding="utf-8")
    assert "semver_assessment" not in schema_text
    contracts_text = (ROOT / "shared/references/portable_gitlab/contracts-v2.md").read_text(
        encoding="utf-8"
    )
    assert "semver_assessment" not in contracts_text
    release_instance = next(
        instance
        for instance in instances
        if instance["kind"] == "publication_plan"
        and instance["payload"].get("profile") == "release-prepare"
    )
    missing_rationale = copy.deepcopy(release_instance)
    del missing_rationale["payload"]["release_content"]["semver_rationale"]
    with pytest.raises(ValidationError):
        artifact_validator.validate(missing_rationale)
    with pytest.raises(contract.WorkflowError):
        contract.validate_v2_artifact(missing_rationale, "publication_plan")


def taskmatic_snapshot_instance() -> dict[str, Any]:
    return cast("dict[str, Any]", load("skills/taskmatic/references/snapshot.example.json"))


def skill_doctor_diagnosis_instance() -> dict[str, Any]:
    return {
        "schema": "agent-skills/skill-doctor/diagnosis/v1",
        "session": {
            "id": "ses_example0001",
            "host": "opencode",
            "workspace": "/home/example/workspace",
            "title": "Investigate a failing skill",
        },
        "recorded_at": "2026-10-03T10:00:00Z",
        "coverage": {
            "complete": False,
            "notes": ["2 of 40 parts could not be parsed"],
            "parts_scanned": 40,
            "parts_skipped": 2,
            "truncated": False,
        },
        "skills": [
            {
                "name": "stopit",
                "origin": {
                    "kind": "declared",
                    "source": "https://kisev.github.io/skills",
                    "root": None,
                },
            }
        ],
        "evidence": [
            {
                "id": "ev-001",
                "kind": "skill-error",
                "excerpt": "error: failed to atomically write the handoff",
                "time": 100,
            },
            {
                "id": "ev-002",
                "kind": "user-intervention",
                "excerpt": "the same error happens again after a retry",
                "time": 200,
            },
        ],
        "observations": [
            {
                "id": "obs-001",
                "classification": "skill-defect",
                "skill": "stopit",
                "status": "suspected",
                "summary": "The runner reports a write failure and the user repeats the request.",
                "evidence": ["ev-001", "ev-002"],
                "fingerprints": ["atomic_write", "handoff_path"],
                "proposal": "Check the error path of the atomic write helper.",
                "workaround": None,
            },
            {
                "id": "obs-002",
                "classification": "environment",
                "skill": None,
                "status": "confirmed",
                "summary": "The state directory was read-only during the first attempt.",
                "evidence": ["ev-001"],
                "fingerprints": [],
                "proposal": "Document the permission requirement.",
                "workaround": "Fix the directory mode before rerunning.",
            },
        ],
        "conclusions": ["The suspected defect stays unconfirmed until reproduced."],
        "open_questions": ["Does the failure persist with a writable state root?"],
    }


def validate_skill_doctor_contract_instances() -> None:
    validator("skills/skill-doctor/references/diagnosis.schema.json").validate(
        skill_doctor_diagnosis_instance()
    )


def validate_taskmatic_contract_instances() -> None:
    taskmatic_validator = validator("skills/taskmatic/references/snapshot.schema.json")
    instance = taskmatic_snapshot_instance()
    taskmatic_validator.validate(instance)
    assert {card["title"] for card in instance["cards"]} == {
        "Review the snapshot contract",
        "Child card",
    }
    for change in (
        {"schema": "taskmatic/snapshot/v2"},
        {"generated_at": "yesterday"},
        {"cards": [{"id": "nothex"}]},
    ):
        invalid = copy.deepcopy(instance)
        invalid.update(change)
        with pytest.raises(ValidationError):
            taskmatic_validator.validate(invalid)
    bad_card = copy.deepcopy(instance)
    bad_card["cards"][0]["status"] = "archived"
    with pytest.raises(ValidationError):
        taskmatic_validator.validate(bad_card)
    bad_claim = copy.deepcopy(instance)
    bad_claim["cards"][0]["claim_remaining_seconds"] = -1
    with pytest.raises(ValidationError):
        taskmatic_validator.validate(bad_claim)


def test_every_committed_json_schema_has_a_concrete_contract() -> None:
    validate_eval_contract_instances()
    validate_shared_contract_instances()
    validate_skill_doctor_contract_instances()
    validate_taskmatic_contract_instances()

    artifacts = {instance["kind"]: instance for instance in artifact_instances()}
    artifact_validator = validator(
        "shared/references/portable_gitlab/artifact-contracts-v2.schema.json"
    )
    release_inventory = copy.deepcopy(artifacts["release_inventory"])
    release_inventory["payload"]["counts"] = {}
    with pytest.raises(ValidationError):
        artifact_validator.validate(release_inventory)
    with pytest.raises(WorkflowError):
        validate_v2_artifact(release_inventory, "release_inventory")


def test_retired_gitlab_v2_surfaces_are_rejected() -> None:
    artifacts = {instance["kind"]: instance for instance in artifact_instances()}
    assert "code-review" not in contract.PROFILES
    assert all("local" not in scopes for scopes in contract.PROFILES.values())

    for kind in (
        "local_wip_snapshot",
        "local_review_report",
        "review_context",
        "review_plan",
        "review_decision",
        "critic_receipt",
    ):
        with pytest.raises(WorkflowError):
            validate_v2_artifact(artifacts["context_package"], kind)

    evidence = copy.deepcopy(artifacts["evidence_snapshot"])
    evidence["payload"]["profile"] = "code-review"
    with pytest.raises(WorkflowError, match="profile"):
        validate_v2_artifact(evidence, "evidence_snapshot")
    publication = copy.deepcopy(artifacts["publication_plan"])
    publication["payload"] = {
        key: publication["payload"][key]
        for key in (
            "profile",
            "target",
            "evidence_digest",
            "complete",
            "markdown",
            "plan_name",
            "external_mutations",
        )
    }
    publication["payload"]["profile"] = "code-review"
    with pytest.raises(WorkflowError, match="profile"):
        validate_v2_artifact(publication, "publication_plan")
    publication["payload"]["profile"] = "mr-prepare"
    publication["payload"]["publication_action"] = {"schema": "code-review/publication-action/v1"}
    with pytest.raises(WorkflowError):
        validate_v2_artifact(publication, "publication_plan")
    with pytest.raises(WorkflowError, match="profile"):
        contract.collect({}, "code-review", persist=False)

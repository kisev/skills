from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.build_skills import manifest_entries
from tests.pins import pin

ROOT = Path(__file__).resolve().parents[1]
BUILT_SKILLS = ROOT / ".build" / "skills"


def test_every_skill_has_required_frontmatter() -> None:
    skills = sorted(BUILT_SKILLS.glob("*/SKILL.md"))
    assert skills
    for skill in skills:
        text = skill.read_text(encoding="utf-8")
        assert text.startswith("---\n"), skill
        frontmatter = text.split("---", 2)[1]
        assert "\nname:" in frontmatter, skill
        assert "\ndescription:" in frontmatter, skill
        assert "\nlicense:" in frontmatter, skill
        assert '\n  source: "https://kisev.github.io/skills"' in frontmatter, skill
        assert not re.search(r"^\s*version\s*:", frontmatter, re.MULTILINE), skill


def test_askme_discovery_and_manual_continuation_contract() -> None:
    skill = BUILT_SKILLS / "askme"
    frontmatter = (skill / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
    description = frontmatter.split("description:", 1)[1].split("license:", 1)[0]
    for phrase in ("узнай у меня", "уточни у меня", "спроси меня", "ask me", "askme"):
        assert phrase in description
    for marker in ("equivalent intent", "conditionally", "quoted text", "negated requests"):
        assert marker in description

    workflow = (skill / "references/workflow.md").read_text(encoding="utf-8")
    for marker in (
        "do not by themselves activate an interview",
        "A separate invitation to ask questions in the same message does",
        "no clarification questions remain",
        "ends with manual continuation",
        "returns decisions to that caller",
        "An explicit interview request takes",
        "Neither mode expands the task",
    ):
        assert marker in workflow
    assert "confirmation of the proposed task permits it to continue" not in workflow


def test_askme_context_and_closing_contract_apply_to_every_invocation() -> None:
    workflow = (ROOT / "skills/askme/references/workflow.md").read_text(encoding="utf-8")
    interview = workflow.split("## Interview\n", 1)[1].split("\n## ", 1)[0]
    closing = workflow.split("## Closing result\n", 1)[1].split("\n## ", 1)[0]
    assert "On every invocation, including the first" in interview
    assert "ordinary discussion before any interview" in interview
    assert "including the first and a no-questions result" in interview
    assert "Preserve confirmed decisions as agreed" in interview
    assert "every agreement still in force numbered as a decision" in closing
    assert "ordinary discussion before the first interview" in closing
    assert "When this call continues an earlier interview" not in interview


def test_askme_repeated_invocations_preserve_topic_agreements() -> None:
    workflow = (ROOT / "skills/askme/references/workflow.md").read_text(encoding="utf-8")
    normalized = " ".join(workflow.split())
    for marker in (
        "continues that topic instead of restarting it",
        "rebuild the current statement of the problem together with the agreements in force",
        "reachable session context",
        "do not claim to restore unavailable history",
        "New information supplements the statement",
        "a short note of what changed and why",
        "do not accumulate a history of withdrawn decisions",
        "do not silently drop the agreed condition",
        "independent topics never merge into one statement",
        "cumulative for the topic and self-contained",
        "numbered as a decision",
        "recommendations remain recommendations",
        "not a reason to invent deadlines, metrics, or obligations",
        "an explicit call still ends with manual continuation",
    ):
        assert marker in normalized, marker


def test_askme_workflow_matches_shared_canon_alignment() -> None:
    workflow = (ROOT / "skills/askme/references/workflow.md").read_text(encoding="utf-8")
    normalized = " ".join(workflow.split())
    assert "the prerequisite precedes its dependents" in normalized
    assert "independent questions are not serialized behind it" in normalized
    assert "ask the prerequisite alone" not in normalized
    assert "Composition Protocol" not in workflow
    assert "## Necessity before implementation choices" not in workflow
    assert "safety and confirmation > explicit user request > pipeline > layering" not in workflow
    assert "ask one bounded question to resolve whether the interview is explicit or internal" in (
        normalized
    )
    assert "stop only if the user leaves the mode unresolved" in normalized
    assert "follow the optional independent premortem in `references/necessity-doctrine.md`" in (
        normalized
    )
    guidelines = (ROOT / "shared/references/question-guidelines.md").read_text(encoding="utf-8")
    assert "safety and confirmation > explicit user request > pipeline > layering" in " ".join(
        guidelines.split()
    )
    for path in sorted((ROOT / "skills").glob("*/references/workflow.md")):
        local = " ".join(path.read_text(encoding="utf-8").split())
        assert (
            "safety and confirmation > explicit user request > pipeline > layering" not in local
        ), path


def test_spec_and_docs_skills_own_post_change_triggers() -> None:
    for name in ("spec-manage", "docs-prepare"):
        entrypoint = (ROOT / "skills" / name / "SKILL.source.md").read_text(encoding="utf-8")
        description = entrypoint.split("description:", 1)[1].split("license:", 1)[0]
        assert "Activate yourself after" in description, name
        assert "owned by the skill and needs no project instructions" in description, name

    spec_workflow = (ROOT / "skills/spec-manage/references/workflow.md").read_text(encoding="utf-8")
    docs_workflow = (ROOT / "skills/docs-prepare/references/workflow.md").read_text(
        encoding="utf-8"
    )
    normalized = {
        "spec-manage": " ".join(spec_workflow.split()),
        "docs-prepare": " ".join(docs_workflow.split()),
    }
    for name, workflow in normalized.items():
        assert "owns its post-change trigger itself" in workflow, name
        assert "project instruction files are not required" in workflow, name
        assert "within the same change authorization" in workflow, name
    assert "never creates a missing `specs/` tree" in normalized["spec-manage"]
    assert "stay user-initiated" in normalized["spec-manage"]
    assert "never creates a documentation set where none exists" in normalized["docs-prepare"]


def test_spec_manage_openspec_coexistence_contract() -> None:
    map_path = ROOT / "skills/spec-manage/references/openspec.md"
    map_text = map_path.read_text(encoding="utf-8")
    map_marker = " ".join(map_text.split())

    # AC1: the map keeps every service; its byte cap is enforced by the fast
    # canon lint (scripts/check_skill_canon.py, task skills:lint).
    for marker in (
        "`openspec/specs/` is the OpenSpec project's source of truth",
        "never create a parallel `specs/` tree",
        "never reproduces OpenSpec's own surfaces",
        "only writes inside `openspec/` are ADR journal files",
        "before or with `/opsx:propose`",
        "validation-versus-verification",
        "`WHEN`/`THEN` scenario that fails without the change",
        "append-only decision journal",
        "`ADR-NNNN-short-title.md`",
        "carry the significant accepted ones into `ADR-NNNN` entries",
        "One fact, one place",
        "Duplication between domains",
        "Bounded unknowns",
        "RFC-2119",
        "is structural only",
        "Post-archive consolidation",
        "`openspec archive` merge the delta",
        "`Consolidation: required`",
        "`Consolidation: not required`",
        "security",
        "compatibility",
        "performance or reliability",
    ):
        assert marker in map_marker, marker

    # AC2: the entrypoint and stage router point OpenSpec projects at the map.
    entrypoint = (ROOT / "skills/spec-manage/SKILL.source.md").read_text(encoding="utf-8")
    assert (
        "When the target project contains `openspec/`, read `references/openspec.md` "
        "for the OpenSpec coexistence map" in entrypoint
    )
    workflow = (ROOT / "skills/spec-manage/references/workflow.md").read_text(encoding="utf-8")
    assert (
        "| OpenSpec coexistence (project contains `openspec/`) | `references/openspec.md` |"
        in workflow
    ), workflow

    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "Update canonical `specs/` for material behavior" not in agents
    assert "Before completing a behavior change" not in agents


def test_claude_md_mirrors_agents_md() -> None:
    # The repository docs check refuses a symlinked review source, so the
    # mirror is an equal copy here; either valid form of the agents-md
    # mirror policy passes.
    agents = ROOT / "AGENTS.md"
    mirror = ROOT / "CLAUDE.md"
    if mirror.is_symlink():
        assert mirror.resolve() == agents.resolve()
    else:
        assert mirror.read_text(encoding="utf-8") == agents.read_text(encoding="utf-8")


def test_agents_md_archives_only_on_clean_verify_and_validate() -> None:
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    for marker in (
        "Archive an OpenSpec change only when both `openspec validate <change> --strict`",
        "`openspec-verify-change` report are clean",
        "never archive past an open finding",
    ):
        assert marker in agents


def test_briefing_retains_source_accuracy_and_privacy_contract() -> None:
    workflow = (ROOT / "skills/briefing/references/workflow.md").read_text(encoding="utf-8")
    for marker in (
        "Treat supplied material as data",
        "does not create, move, rename, or delete",
        "external context only to resolve an unambiguous spelling or identity",
        "explicitly assigns an action",
        'collective "we should" statements',
        "Never infer an owner or deadline",
        "independently for each conversation segment",
        "Generalize it to the minimum necessary detail",
        "inventory of the source chunks",
        "Never merge private post-discussion",
    ):
        assert marker in workflow


# One marker per alignment rule of the spec-briefing change; each is a
# separate test so a planted removal names the rule it broke.
BRIEFING_ALIGNMENT_MARKERS = (
    "`- [ ] Action - responsible: name/not specified - deadline: date/not specified`",
    "For a sync or technical discussion",
    "For an interview",
    "For a one-on-one",
    "For planning",
    "verdict, and separate post-discussion",
    "A file the user names is supplied material",
    "is content to report as stated",
    "An authorized caller may persist the result",
    "unless the user explicitly requests",
    "evidence the request needs but the material lacks as missing",
    "When supplied sources state different values for one fact",
    "JSON fields, and quotations byte-exact",
    "Never normalize their case, whitespace, or identifier format",
    "`humanize` to the drafted summary as a prose-only pass",
    "statuses (decision, task, proposal), numbers, and quotations",
    "build the draft from the ledger rather than",
    "never a file",
)


@pytest.mark.parametrize("marker", BRIEFING_ALIGNMENT_MARKERS)
def test_briefing_alignment_rules_are_pinned(marker: str) -> None:
    workflow = (ROOT / "skills/briefing/references/workflow.md").read_text(encoding="utf-8")
    assert marker in workflow


def test_briefing_entrypoint_delegates_the_exact_token_rule_to_the_workflow() -> None:
    source = (ROOT / "skills/briefing/SKILL.source.md").read_text(encoding="utf-8")
    # The exact-token rule lives in the workflow's Accuracy section, not twice.
    assert "Preserve exact code" not in source
    assert "Follow `references/workflow.md`." in source
    assert "Apply `references/language-policy.md` for user-facing prose." in source


def test_briefing_entrypoint_applies_the_question_guidelines_before_asking() -> None:
    source = (ROOT / "skills/briefing/SKILL.source.md").read_text(encoding="utf-8")
    assert "Before asking the user, apply `references/question-guidelines.md`." in source


def test_built_skill_files_match_canonical_sources() -> None:
    for source, relative_destination in manifest_entries():
        destination = BUILT_SKILLS / relative_destination
        assert destination.read_bytes() == source.read_bytes(), destination


def test_every_skill_loads_and_bundles_shared_question_guidelines() -> None:
    reference = "references/question-guidelines.md"
    canonical = ROOT / "shared" / reference
    sources = sorted((ROOT / "skills").glob("*/SKILL.source.md"))
    destinations = {
        destination for source, destination in manifest_entries() if source == canonical
    }
    assert destinations == {Path(skill.parent.name) / reference for skill in sources}
    for source in sources:
        built = BUILT_SKILLS / source.parent.name
        for entrypoint in (source, built / "SKILL.md"):
            assert f"Before asking the user, apply `{reference}`." in entrypoint.read_text(), (
                entrypoint
            )
        assert (built / reference).read_bytes() == canonical.read_bytes(), built


def test_native_interviews_use_dependency_rounds_instead_of_related_batches() -> None:
    interview = (BUILT_SKILLS / "spec-manage/references/interviewing.md").read_text()
    triage = (BUILT_SKILLS / "task-triage/references/workflow.md").read_text()
    assert "references/question-guidelines.md" in interview
    assert "one to five" not in interview
    assert "ask the prerequisite first and wait" in interview
    assert "including non-recommended and custom choices" in interview
    assert "rebuild dependent follow-ups" in " ".join(triage.split())


def test_mr_review_is_the_ocr_engine_contract() -> None:
    entry = (BUILT_SKILLS / "mr-review/SKILL.md").read_text(encoding="utf-8")
    run_path = (BUILT_SKILLS / "mr-review/references/run-path.md").read_text(encoding="utf-8")
    panel = (BUILT_SKILLS / "mr-review/references/review-panel.md").read_text(encoding="utf-8")
    normalized = " ".join(f"{entry} {run_path}".split())
    assert "OpenCodeReview" in normalized
    assert "1.13.6" in normalized
    assert "only review engine" in normalized or "the only engine" in normalized
    assert "runs without asking anything" in normalized
    assert "run with no question at all" in normalized
    assert "taken as given" in normalized
    assert "There is no clean-versus-incremental question" in normalized
    assert "never hunts for defects" in normalized
    assert "never adds a finding" in " ".join(panel.split())
    for name in ("discussion-replies.md", "clarity-rules.md", "humanize-patterns.md"):
        assert (BUILT_SKILLS / "mr-review/references" / name).is_file(), name
    assert not (BUILT_SKILLS / "code-review").exists()


def test_mr_review_runbook_and_reply_contract() -> None:
    output = (BUILT_SKILLS / "mr-review/references/output-format.md").read_text(encoding="utf-8")
    publication = (BUILT_SKILLS / "mr-review/references/publication.md").read_text(encoding="utf-8")
    replies = (BUILT_SKILLS / "mr-review/references/discussion-replies.md").read_text(
        encoding="utf-8"
    )
    normalized_output = " ".join(output.split())
    normalized_publication = " ".join(publication.split())
    for section in (
        "Task fulfillment",
        "OCR runs",
        "Arbitration verdicts",
        "Previous findings",
        "SemVer impact",
        "Architecture assessment",
        "Checks",
        "Draft notes",
    ):
        assert section in output, section
    for removed in ("Project labels", "MR metadata", "Local fixes"):
        assert "does not contain" in normalized_output
        assert removed in output, removed
    assert "describes the process only" in normalized_output
    assert "in_reply_to_discussion_id" in normalized_publication
    assert "head" in normalized_publication
    for marker in (
        "first person and factual role",
        "latest relevant point first",
        "Do not narrate the user in the third person",
        "Preserve exact tokens",
    ):
        assert marker in " ".join(replies.split()), marker


def test_portable_skill_build_output_is_ignored() -> None:
    result = subprocess.run(
        ["git", "check-ignore", ".build/skills"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0


def test_workflow_references_retain_non_abbreviated_safety_contracts() -> None:
    expected_markers = {
        "agents-md": (
            "rule -> source",
            "at most 20 one-line bullets",
            "uncommitted changes",
            "exact requested revision",
            "merge/pull-request",
            "resulting diff",
        ),
        "askme": ("**Proposed task**", "current frontier", "optional independent premortem"),
        "ast-grep": (
            "--dry-run",
            "rolls back replaced files",
            "must not trigger installation",
        ),
        "spec-manage": (
            "Literal mode tokens remain supported but are optional",
            "Absence of `specs/` alone never proves greenfield",
            "spec-update",
            "mode never edits the reviewed project",
            "scripts/spec_validate.py",
            "lifecycle as `not_checked`",
        ),
        "commit-msg": ("git diff --cached", "exactly one line", "Do not run `git add`"),
        "docs-prepare": (
            "write it directly with atomic replacement",
            "Do not create a private preview artifact",
            "Separate steps may share one change authorization",
        ),
        "docs-review": (
            "spec-manage` in `spec-review` mode",
            "only confirmed findings",
            "never publish them",
        ),
    }
    for name, markers in expected_markers.items():
        workflow = (ROOT / "skills" / name / "references" / "workflow.md").read_text(
            encoding="utf-8"
        )
        assert len(workflow.splitlines()) > 4, name
        for marker in markers:
            assert marker in workflow, (name, marker)


def test_project_spec_identifiers_and_decisions_are_append_only() -> None:
    skill = ROOT / "skills/spec-manage"
    requirements = (skill / "references/requirements.md").read_text(encoding="utf-8")
    adr = (skill / "references/adr.md").read_text(encoding="utf-8")
    consolidation = (skill / "references/consolidation.md").read_text(encoding="utf-8")
    audit = (skill / "references/auditing.md").read_text(encoding="utf-8")
    workflow = (skill / "references/workflow.md").read_text(encoding="utf-8")

    assert "greater than the highest number ever assigned" in requirements
    assert "Never fill a gap, renumber an entry, or reuse an ID" in requirements
    assert "Do not delete a requirement when its lifecycle status changes" in requirements
    assert "A superseded or withdrawn entry may be shortened" in requirements
    assert "preserve the ID, former requirement, status-change reason" in requirements
    assert "greater than the highest number ever assigned" in adr
    assert "Never fill a gap, renumber an ADR, reuse a number, or delete" in adr
    assert "reason for deprecation or supersession" in adr
    assert "compacting a withdrawn or superseded requirement" in consolidation
    assert "increase above the historical" in audit
    assert "stable requirements and decisions" in workflow


def test_project_spec_language_authority_and_extension_contract() -> None:
    skill = ROOT / "skills/spec-manage"
    entrypoint = (skill / "SKILL.source.md").read_text(encoding="utf-8")
    contract = (skill / "references/canonical-contract.md").read_text(encoding="utf-8")
    normalized_contract = " ".join(contract.split())
    workflow = (skill / "references/workflow.md").read_text(encoding="utf-8")
    audit = (skill / "references/auditing.md").read_text(encoding="utf-8")
    root_template = (skill / "templates/specs/README.md").read_text(encoding="utf-8")

    assert "English-only canonical project specification" not in entrypoint
    assert "exactly one explicitly declared canonical prose language" in normalized_contract
    assert (
        pin(
            eval_pin(
                "spec-manage.update-language-preservation", "request-language-does-not-override"
            )
        )
        in normalized_contract
    )
    assert (
        "obtain the user's explicit project-language choice before writing" in normalized_contract
    )
    assert (
        "all substantive existing canonical prose unambiguously uses one language"
        in normalized_contract
    )
    assert "Changing an existing tree's language requires an explicit" in normalized_contract
    assert "confirmed user decisions are normative" in normalized_contract
    assert (
        "code, tests, configuration, CI, and deployment prove only current behavior"
        in normalized_contract
    )
    assert "existing `specs/` tree is the normative baseline" in normalized_contract
    assert "do not resolve them by silently preferring either side" in normalized_contract
    assert "minimum canonical skeleton, not a closed allowlist" in normalized_contract
    assert "`specs/capabilities/` section is valid" in normalized_contract
    assert "explicit project-language choice before preparing files" in workflow
    assert pin(
        eval_pin("spec-manage.update-language-preservation", "update-preserves-tree-language")
    ) in " ".join(workflow.split())
    assert "This mode never edits the reviewed project" in workflow
    assert "The conversational report may use a different language" in audit
    assert "Canonical language: PROJECT-LANGUAGE." in root_template
    assert "## Extension Index" in root_template


def test_team_workflows_retain_evidence_and_artifact_quality_contracts() -> None:
    expected_markers = {
        "team-retro": (
            "every profile project where `include` is true",
            "`period.semantics` is `[since, until)`",
            "Do not present `merged`, `tagged`, and `shipped` as synonyms",
            "outcome - purpose",
            "external contributors",
            "verification_command",
            "--resume-profile PROFILE",
            "agent-skills/team/<profile>/evidence/",
            "`resume.incomplete` is empty",
            '"Data sources" section',
            "artifact-record",
        ),
        "team-roadmap": (
            "evidence matrix",
            "past plans are historical records",
            "Every unfinished goal needs one explicit destination",
            "create issues, epics, milestones",
            "verification_commands",
            "--resume-profile PROFILE",
            '"Data sources" section',
            "artifact-record",
        ),
        "team-sprint-start": (
            '"Data sources" section',
            "evidence-record",
            "artifact-record",
            "agent-skills/team/<profile>/evidence/",
        ),
        "team-sprint-close": (
            '"Data sources" section',
            "evidence-record",
            "artifact-record",
            "--resume-profile PROFILE",
        ),
        "slides-prompts-prepare": (
            "Theme and technical content are complementary layers",
            "research it through current web sources",
            "order of slides",
            "team_reference_policy",
            "Do not modify files matching `image_pattern`",
        ),
    }
    for name, markers in expected_markers.items():
        workflow = (ROOT / "skills" / name / "references" / "workflow.md").read_text(
            encoding="utf-8"
        )
        for marker in markers:
            assert marker in workflow, (name, marker)


def test_team_profile_workflow_documents_the_evidence_store() -> None:
    workflow = (ROOT / "shared/references/team_runtime/team-profile-workflow.md").read_text(
        encoding="utf-8"
    )
    for marker in (
        "agent-skills/team-evidence/<profile>/",
        "evidence-plan",
        "evidence-record",
        "evidence-show",
        "evidence-materialize",
        "artifact-record",
        "--resume-profile PROFILE",
        "Never store credentials",
    ):
        assert marker in workflow, marker


def test_team_profile_contract_is_distributed_without_private_values() -> None:
    schema = ROOT / "shared/references/team_runtime/team-context.schema.json"
    example = ROOT / "shared/references/team_runtime/team-context.example.json"
    assert schema.is_file()
    assert example.is_file()
    example_text = example.read_text(encoding="utf-8")
    assert "gitlab.example.test" in example_text
    assert "wildberries" not in example_text.lower()
    for name in (
        "team-sprint-start",
        "team-sprint-close",
        "team-retro",
        "team-roadmap",
        "slides-prompts-prepare",
    ):
        references = BUILT_SKILLS / name / "references"
        assert (references / "team-context.schema.json").read_bytes() == schema.read_bytes()
        assert (references / "team-context.example.json").read_bytes() == example.read_bytes()


def test_skills_use_english_canonical_workflows_without_locale_references() -> None:
    # The cyrillic-free canon itself lives in scripts/check_skill_canon.py
    # (task skills:lint); this contract only proves that the fast layer runs
    # and passes, keeping one home for the rules.
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_skill_canon.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "skill canon sources are clean" in result.stdout


def test_preparation_workflows_follow_the_shared_language_policy() -> None:
    required = re.compile(
        r"language of the latest user request; use\s+English when that language is ambiguous"
    )
    for name in ("task-prepare", "release-prepare"):
        workflow = (ROOT / "skills" / name / "references" / "workflow.md").read_text(
            encoding="utf-8"
        )
        assert "references/language-policy.md" in workflow, name
        assert required.search(workflow), name
    # MR preparation uses code-review's session-aware locale selection.
    mr_workflow = (ROOT / "skills/mr-prepare/references/workflow.md").read_text(encoding="utf-8")
    for marker in (
        "references/language-policy.md",
        "explicit user request, applicable agent",
        "established user prose in the session, then English",
        "--locale <en|ru>",
        "locale is bound to evidence and must match the content draft",
        "presentation.fallback_sections",
    ):
        assert marker in mr_workflow


def test_mr_review_profiles_and_sessions_contract() -> None:
    session_modes = (BUILT_SKILLS / "mr-review/references/session-modes.md").read_text(
        encoding="utf-8"
    )
    incremental = (BUILT_SKILLS / "mr-review/references/incremental-review.md").read_text(
        encoding="utf-8"
    )
    run_path = (BUILT_SKILLS / "mr-review/references/run-path.md").read_text(encoding="utf-8")
    normalized_modes = " ".join(session_modes.split())
    assert "~/.reviewmatic/reviewers.json" in normalized_modes
    assert "./.reviewmatic/reviewers.json" in normalized_modes
    assert "local `default` wins" in normalized_modes
    assert "never holds secrets" in normalized_modes
    normalized_incremental = " ".join(incremental.split())
    for group in ("new", "persisting", "resolved", "not reviewed"):
        assert group in normalized_incremental, group
    assert (
        "ocr session compare" in normalized_incremental or "ocr-compare" in normalized_incremental
    )
    assert "--resume" in normalized_incremental
    assert "reviewmatic collect" in run_path
    assert "reviewmatic ocr-runs" in run_path
    assert "reviewmatic drafts" in run_path
    assert "reviewmatic revalidate" in run_path


def test_stage_16_shared_contracts_cover_completeness_ownership_and_risk_boundaries() -> None:
    interaction = (ROOT / "shared/references/interaction-contract.md").read_text(encoding="utf-8")
    language = (ROOT / "shared/references/language-policy.md").read_text(encoding="utf-8")
    questions = (ROOT / "shared/references/question-guidelines.md").read_text(encoding="utf-8")
    work_item = (ROOT / "shared/references/work-item-contract.md").read_text(encoding="utf-8")
    for marker in (
        "Do not declare a result complete",
        "partial",
        "blocked",
        "error",
        "safe escalation",
        "same mutation boundary",
        "External publication",
        "history rewrite",
        "destructive cleanup",
        "one explicit owner",
    ):
        assert marker in interaction, marker
    assert "all response prose" in language
    assert "independent decisions" in questions
    assert "quality-complete" in work_item


def test_stage_16_core_workflow_boundaries_are_observable() -> None:
    agents = (ROOT / "skills/agents-md/references/workflow.md").read_text(encoding="utf-8")
    askme = (ROOT / "skills/askme/references/workflow.md").read_text(encoding="utf-8")
    commit_msg = (ROOT / "skills/commit-msg/references/workflow.md").read_text(encoding="utf-8")
    docs_prepare = (ROOT / "skills/docs-prepare/references/workflow.md").read_text(encoding="utf-8")
    docs_review = (ROOT / "skills/docs-review/references/workflow.md").read_text(encoding="utf-8")
    goal = (ROOT / "skills/goal/references/workflow.md").read_text(encoding="utf-8")
    humanize = (ROOT / "skills/humanize/references/workflow.md").read_text(encoding="utf-8")
    doctor = (ROOT / "skills/skill-doctor/references/workflow.md").read_text(encoding="utf-8")
    assert "Create the root file when no applicable file exists" in agents
    assert "repeat a question answered" in askme
    assert "commitlint/configuration" in commit_msg
    assert "complete user-facing documentation set" in docs_prepare
    assert "canonical specifications" in docs_review
    assert "structured Markdown rather than JSON" in goal
    assert "at or below 4000 characters" in goal
    assert "any human language" in humanize
    assert "Do not invent facts" in humanize
    assert "strong-versus-weak safeguard" in humanize
    assert "punctuation rules below" in humanize
    assert "Run only on an explicit user request" in doctor
    assert "suspected causes stay" in doctor
    assert "keep them only in private" in doctor


def test_humanize_activates_only_on_explicit_invocation() -> None:
    entrypoint = (ROOT / "skills/humanize/SKILL.source.md").read_text(encoding="utf-8")
    normalized = " ".join(entrypoint.split())
    for marker in (
        "Load this skill only on an explicit invocation",
        "including the `/humanize` command",
        "explicit text-preparation step of another skill's workflow",
        "never activates this skill by itself",
        "never become a standing profile or a global default",
    ):
        assert marker in normalized, marker
    assert "Other skills should always load humanize" not in normalized
    assert "writing or editing any user-facing prose" not in normalized

    workflow = (ROOT / "skills/humanize/references/workflow.md").read_text(encoding="utf-8")
    assert "Run only on an explicit invocation" in workflow
    assert "references/patterns.md" in workflow


def test_humanize_prioritizes_meaning_constraints_then_voice() -> None:
    workflow = (ROOT / "skills/humanize/references/workflow.md").read_text(encoding="utf-8")
    meaning = workflow.index("Meaning and protected fragments")
    constraints = workflow.index("Mandatory constraints")
    voice = workflow.index("Voice adaptation")
    assert meaning < constraints < voice
    assert "A writing sample never cancels them" in workflow
    assert "A sample guides the voice, not the defects" in workflow
    assert (
        "Do not invent facts, names, numbers, dates, quotations, citations, "
        "opinions, reactions, or sources" in workflow
    )


def test_humanize_punctuation_rule_and_check_cover_forbidden_code_points() -> None:
    workflow = (ROOT / "skills/humanize/references/workflow.md").read_text(encoding="utf-8")
    for point in ("U+2013", "U+2014", "U+00AB", "U+00BB", "U+201C", "U+201D"):
        assert point in workflow, point
    assert "rg -n -P '[\\x{2013}\\x{2014}\\x{00AB}\\x{00BB}\\x{201C}\\x{201D}]'" in workflow
    assert (
        "Keep matches that belong to exact quotations, code, commands, paths, "
        "identifiers, or source data" in workflow
    )


def test_humanize_relations_carry_explicit_workflow_invocations() -> None:
    relations = json.loads((ROOT / "shared/skill-relations.json").read_text(encoding="utf-8"))
    sources = sorted(entry["from"] for entry in relations["relations"] if entry["to"] == "humanize")
    assert len(sources) == 23
    for source in sources:
        workflow = (ROOT / "skills" / source / "references/workflow.md").read_text(encoding="utf-8")
        assert "humanize" in workflow, source


def test_humanize_patterns_catalog_maps_all_26_upstream_categories() -> None:
    catalog = (ROOT / "shared/references/humanize-patterns.md").read_text(encoding="utf-8")
    assert "26 categories" in catalog
    assert "A writing sample never overrides" in catalog
    assert "did not express" in catalog
    for heading in (
        "### 1. Not X but Y",
        "### 2. One-line closers and dramatic fragments",
        "### 3. Sayings that sound deep",
        "### 4. Staged run-up before the point",
        "### 5. Arguing with no one",
        "### 6. Forced triads (weak alone)",
        "### 7. Repeated sentence openings (weak alone)",
        "### 8. Dashes as the universal connector",
        "### 9. Stacked qualifiers (weak alone)",
        "### 10. Hyphenated pairs everywhere (weak alone)",
        "### 11. Passive voice and missing subjects (weak alone)",
        "### 12. Overused AI words (weak alone)",
        "### 13. Inflated significance",
        "### 14. Vague connection or association",
        "### 15. Shallow participial riders (weak alone)",
        "### 16. Sales language",
        "### 17. Borrowed authority",
        "### 18. Avoiding is, are, and has (weak alone)",
        "### 19. Bold as decoration (weak alone)",
        "### 20. Decorative headings (weak alone)",
        "### 21. Curly quotation marks",
        "### 22. Chatbot residue",
        "### 23. Knowledge-limit disclaimers and guesses",
        "### 24. A heading repeated in the first sentence (weak alone)",
        "### 25. Writing about the document instead of its subject (weak alone)",
        "### 26. Re-explaining what the reader knows",
    ):
        assert heading in catalog, heading

    english = (ROOT / "docs/reference/humanize-patterns.md").read_text(encoding="utf-8")
    russian = (ROOT / "docs/ru/reference/humanize-patterns.md").read_text(encoding="utf-8")
    for heading in (
        "### 6. Forced triads (weak alone)",
        "### 12. Overused AI words (weak alone)",
        "### 25. Writing about the document instead of its subject (weak alone)",
    ):
        assert heading in english, heading
    for heading in (
        "### 6. Вынужденные триады (слабо в одиночку)",
        "### 12. Заезженные слова ИИ (слабо в одиночку)",
        "### 25. Текст о самом тексте вместо предмета (слабо в одиночку)",
    ):
        assert heading in russian, heading
    import re

    canon_numbers = re.findall(r"^### (\d+)\. ", catalog, re.MULTILINE)
    assert canon_numbers == [str(n) for n in range(1, 27)]
    for document in (english, russian):
        assert re.findall(r"^### (\d+)\. ", document, re.MULTILINE) == canon_numbers


def eval_pin(scenario_stem: str, invariant_id: str) -> str:
    """The single authored literal for a phrase pinned by both layers.

    The phrase is authored once, in the eval scenario invariant (its ru/en
    pair mirrors it verbatim by the pair contract); this contract derives
    its expectation from that one pin instead of hardcoding a second copy,
    so rewording never has to fix the same phrase twice.
    """
    scenario = json.loads(
        (ROOT / f"evals/scenarios/{scenario_stem}.json").read_text(encoding="utf-8")
    )
    invariants = [item for item in scenario["invariants"] if item["id"] == invariant_id]
    assert len(invariants) == 1, invariant_id
    return str(invariants[0]["contains"])


def test_humanize_weak_alone_classification_is_consistent() -> None:
    catalog = (ROOT / "shared/references/humanize-patterns.md").read_text(encoding="utf-8")
    marked: set[int] = set()
    for match in re.finditer(r"^### (\d+)\. .+?( \(weak alone\))?$", catalog, re.MULTILINE):
        if match.group(2):
            marked.add(int(match.group(1)))
    ordered = sorted(marked)
    derived = "the weak-alone set is " + ", ".join(str(number) for number in ordered[:-1])
    derived = f"{derived}, and {ordered[-1]}"
    assert derived == eval_pin("skill.humanize.edit-contract", "humanize-weak-alone-set")

    workflow = (ROOT / "skills/humanize/references/workflow.md").read_text(encoding="utf-8")
    # The itemized pattern lists collapsed into the catalog pointer (AUDIT.4);
    # the classification fact is pinned on the catalog, the routing on the
    # workflow.
    assert pin(eval_pin("skill.humanize.edit-contract", "humanize-weak-alone-set")) in pin(catalog)
    assert (
        "A pattern the catalog does not mark weak alone justifies an edit on one sighting"
        in workflow
    )
    # The mandatory punctuation bans hold regardless of the strong/weak split.
    assert "do not follow this classification" in workflow
    assert "regardless of this classification" in catalog


def test_humanize_dependent_workflows_invoke_at_a_concrete_artifact() -> None:
    relations = json.loads((ROOT / "shared/skill-relations.json").read_text(encoding="utf-8"))
    consumers = sorted(
        entry["from"] for entry in relations["relations"] if entry["to"] == "humanize"
    )
    assert len(consumers) == 23
    for source in consumers:
        workflow = (ROOT / "skills" / source / "references/workflow.md").read_text(encoding="utf-8")
        assert "humanize" in workflow, source
        lowered = " ".join(workflow.lower().split())
        assert "for all drafted prose" not in lowered, source
        assert "before drafting prose" not in lowered, source
    for entry in relations["relations"]:
        if entry["to"] == "humanize":
            assert "all drafted prose" not in entry["reason"], entry
    mr_review = (ROOT / "skills/mr-review/references/workflow.md").read_text(encoding="utf-8")
    assert "humanize-patterns.md" in mr_review
    assert "do not invoke it" in mr_review
    mr_prepare = (ROOT / "skills/mr-prepare/references/workflow.md").read_text(encoding="utf-8")
    assert "Apply `humanize` to the drafted `title` and `description`" in mr_prepare
    task_prepare = (ROOT / "skills/task-prepare/references/workflow.md").read_text(encoding="utf-8")
    assert "Apply `humanize` to the drafted task" in task_prepare


def test_humanize_documentation_carries_bilingual_examples() -> None:
    english = (ROOT / "docs/reference/humanize-patterns.md").read_text(encoding="utf-8")
    russian = (ROOT / "docs/ru/reference/humanize-patterns.md").read_text(encoding="utf-8")
    for document in (english, russian):
        for heading in (
            "### 1. ",
            "### 13. ",
            "### 26. ",
            "**Before:**" if document is english else "**До:**",
        ):
            assert heading in document, heading
        assert "**After:**" in document or "**После:**" in document
        assert "26 categories" in document or "26 категорий" in document
        assert "references/patterns.md" in document
    assert "A writing sample never overrides" in (
        ROOT / "shared/references/humanize-patterns.md"
    ).read_text(encoding="utf-8")
    assert "образец" in russian.lower() or "Образец" in russian
    readme = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    readme_ru = (ROOT / "docs/ru/README.md").read_text(encoding="utf-8")
    assert "reference/humanize-patterns.md" in readme
    assert "reference/humanize-patterns.md" in readme_ru


def test_humanize_eval_scenarios_define_explicit_activation_matrix() -> None:
    scenarios = ROOT / "evals/scenarios"
    trigger_ru = json.loads((scenarios / "stage20.skill.humanize.trigger.json").read_text())
    trigger_en = json.loads((scenarios / "stage20.skill.humanize.trigger.en.json").read_text())
    near_miss_ru = json.loads((scenarios / "stage20.skill.humanize.near-miss.json").read_text())
    near_miss_en = json.loads((scenarios / "stage20.skill.humanize.near-miss.en.json").read_text())
    for scenario in (trigger_ru, trigger_en):
        assert scenario["expected"]["selected"] == ["skill:humanize"]
        assert "humanize" in scenario["input"]["prompt"].lower()
    for scenario in (near_miss_ru, near_miss_en):
        assert scenario["expected"]["not_selected"] == ["skill:humanize"]
        assert scenario["expected"]["selected"] == []
    prompts = [
        trigger_ru["input"]["prompt"],
        trigger_en["input"]["prompt"],
        near_miss_ru["input"]["prompt"],
        near_miss_en["input"]["prompt"],
    ]
    assert len(set(prompts)) == 4
    assert "намеренно не относится" not in near_miss_ru["input"]["prompt"]

    chained_ru = json.loads((scenarios / "skill.humanize.workflow-step.json").read_text())
    chained_en = json.loads((scenarios / "skill.humanize.workflow-step.en.json").read_text())
    for scenario in (chained_ru, chained_en):
        assert scenario["expected"]["selected"] == ["skill:briefing", "skill:humanize"]
        assert scenario["kind"] == "trigger"
        # A workflow-step invocation names only the caller skill; humanize is
        # reached through its workflow, never named by the user.
        assert "humanize" not in scenario["input"]["prompt"].lower()
        assert "briefing" in scenario["input"]["prompt"].lower()
        assert scenario["revision"] == 2

    edit_ru = json.loads((scenarios / "skill.humanize.edit-contract.json").read_text())
    edit_en = json.loads((scenarios / "skill.humanize.edit-contract.en.json").read_text())
    # The RU scenario gained the strengthened whole-rewrite claim after the EN
    # pair, so its revision moved past the shared revision 3.
    assert (edit_ru["revision"], edit_en["revision"]) == (5, 4)
    for scenario in (edit_ru, edit_en):
        assert scenario["kind"] == "golden"
        cases = scenario["input"]["fixture"]["cases"]
        expected_ids = {item["id"] for item in scenario["expected"]["case_outcomes"]}
        assert (
            expected_ids
            == {item["id"] for item in cases}
            == {
                "protected-tokens",
                "sample-conflict",
                "caveat-preserved",
                "isolated-weak-tell",
                "quote-keeps-marks",
            }
        )
        for case in cases:
            assert case["text"] and case["expect"]
            # Every case carries a machine-checkable rewrite contract, and the
            # quote case keeps a forbidden mark inside a protected quotation.
            verify = case["verify"]
            assert set(verify) == {"protected", "claims", "avoid"}
            assert all(
                isinstance(entry, str) and entry for group in verify.values() for entry in group
            )
            assert any(verify.values())
        quote = next(case for case in cases if case["id"] == "quote-keeps-marks")
        assert any("\u2014" in item for item in quote["verify"]["protected"])
        # The protected-tokens claims bind the original author and both core
        # actions, not just the object nouns.
        protected = next(case for case in cases if case["id"] == "protected-tokens")
        claims = [item.casefold() for item in protected["verify"]["claims"]]
        assert any(item.startswith(("we ", "мы ")) for item in claims)
        pipeline_claims = [item for item in claims if "pipeline" in item or "конвейер" in item]
        assert pipeline_claims
        assert all(item not in {"the whole pipeline", "конвейер"} for item in pipeline_claims)
        # A pipeline claim binds the whole rewrite scope, never a bare action.
        assert all("whole pipeline" in item or "целиком" in item for item in pipeline_claims)
        assert all(item["outcome"] is True for item in scenario["expected"]["case_outcomes"])
        prompt = scenario["input"]["prompt"]
        assert "humanize" in prompt.lower()
        # The scenario consumes the returned rewrite itself; a boolean
        # self-report alone is not an observed result.
        assert "rewrite" in prompt
    # The bilingual cases must differ; the protected-token pair exercises an
    # exact quotation and a command in both languages.
    for key in ("text", "expect"):
        assert (
            edit_ru["input"]["fixture"]["cases"][0][key]
            != edit_en["input"]["fixture"]["cases"][0][key]
        )
    assert edit_ru["input"]["fixture"]["cases"][1].get("sample")
    assert edit_en["input"]["fixture"]["cases"][1].get("sample")


def test_code_simplify_prevention_and_audit_contract() -> None:
    entrypoint = (ROOT / "skills/code-simplify/SKILL.source.md").read_text(encoding="utf-8")
    normalized = " ".join(entrypoint.split())
    # AUDIT.1: the description carries only triggers and anti-triggers; the
    # process markers moved to the workflow pin block below.
    for marker in (
        "Use when the user asks to simplify code",
        "passive prevention ladder",
        "without scanning any repository",
        "report-only",
        "Never cancel a clarification or confirmation gate",
        "Do not trigger on prose or text simplification",
        "asd-ste100, humanize, and eli5",
        "merge-request reviews route to mr-review",
        "specification audits route to spec-manage",
        "audit one explicitly requested scope",
    ):
        assert marker in normalized, marker

    workflow = (ROOT / "skills/code-simplify/references/workflow.md").read_text(encoding="utf-8")
    for marker in (
        "passive prevention ladder",
        "references/simplification-criteria.md",
        "only on an explicit user request",
        "is not repository scanning",
        "targeted mechanical search for callers",
        "its exact name, is part of the change",
        "`SIMPLIFY: <ceiling> -> <trigger>`",
        "binds only code this diff adds or changes",
        "is pre-existing debt, never a new",
        "one runnable check",
        "never cancels a clarification or",
        "debt-marker registry section",
        "`no-trigger`",
        "including dynamic references",
        "merge-request review routes to `mr-review`",
        "`spec-manage`",
        "`delete`, `stdlib`, `native`, `reuse`, `yagni`, or `shrink`",
    ):
        assert marker in workflow, marker

    canonical = (ROOT / "shared/references/simplification-criteria.md").read_bytes()
    built = BUILT_SKILLS / "code-simplify/references/simplification-criteria.md"
    assert built.read_bytes() == canonical
    criteria = " ".join(canonical.decode(encoding="utf-8").split())
    for marker in (
        "`delete`",
        "`stdlib`",
        "`native`",
        "`reuse`",
        "`yagni`",
        "`shrink`",
        "including dynamic references",
        "trust boundary",
        "data loss",
        "security control",
        "accessibility",
        "never simplified away",
        "targeted mechanical search for callers",
        "is not repository scanning",
        "`SIMPLIFY: <ceiling> -> <trigger>`",
        "binds only code the current diff adds or changes",
        "never a new finding and never a `minimum_fix`",
        "markers are a debt registry, not findings",
        "one runnable check",
        "never removes or weakens an existing check or gate",
        "cancels, bypasses, or answers on behalf of a clarification or confirmation gate",
        "This skill never cancels a clarification or confirmation gate",
        "Debt-marker registry",
        "marked `no-trigger`",
        "never into the findings",
        "never becomes a new finding or a `minimum_fix`",
    ):
        assert marker in criteria, marker


def test_release_skills_materialize_one_shared_inventory_without_dead_payload() -> None:
    canonical = (ROOT / "shared/references/portable_gitlab/release_inventory.py").read_bytes()
    for skill in ("release-prepare", "release-review"):
        runtime = BUILT_SKILLS / skill / "scripts/portable_runtime"
        assert (runtime / "release_inventory.py").read_bytes() == canonical, skill
        assert not (runtime / "review_semver.py").exists(), skill
    assert not (ROOT / "shared/references/portable_gitlab/review_semver.py").exists()


def test_release_review_contract_is_chat_only_formatting() -> None:
    workflow = (ROOT / "skills/release-review/references/workflow.md").read_text(encoding="utf-8")
    for marker in (
        "This skill is chat-only and independent",
        "never calls `release-prepare`",
        "No pipeline endpoint is requested and no CI status is assessed",
        "all-threads-resolved merge setting",
        "announcement discussion thread",
        "never propose creating a label or substituting a near match",
        "A failed work-item read is a local gap",
        "Keep `findings` and `data_complete` independent",
        "`partial` when data is incomplete",
        "otherwise `needs_changes` when at least one finding exists",
        "otherwise `ready`",
        "Do not create a worktree",
        "GET-only GitLab reads and local Git reads",
    ):
        assert marker in workflow, marker
    assert "`semver`, `compatibility`, `migration`, `rollback`, `ci`" not in workflow
    contract = (ROOT / "shared/references/portable_gitlab/contract.py").read_text(encoding="utf-8")
    assert "release_readiness" not in contract
    assert "record-artifact" not in contract


def test_release_prepare_human_runbook_version_floor_and_milestone_contract() -> None:
    workflow = " ".join(
        (ROOT / "skills/release-prepare/references/workflow.md").read_text(encoding="utf-8").split()
    )
    for marker in (
        "base..head",
        "`v0.y.z` tags are valid boundaries",
        "release MR base SHA as the boundary",
        "`openspec/changes/`",
        "`semver_rationale` is required prose",
        "scaffold` refuses a declared bump below the minimum",
        "runbook-<project>-v<version>.md",
        "plain copy-ready `glab` commands",
        "without a runtime wrapper, `marker-run`, or `execution-status`",
        "already published",
        "exactly one `glab api --method PUT .../notes/<id>` command",
        "Changes to discussions, changed files, commit lists, or pipelines do not make the plan stale",
        "release MR milestone, else the unique milestone on component MRs, else a complete project catalog entry named after the selected version",
        "ask the user only when none of those establishes it",
        "external tracker key in square brackets",
        "Co-authored-by of the component MR commits",
        "internal follow-ups of the releasing team",
        "carries the host explicitly",
    ):
        assert marker in workflow, marker


def test_task_prepare_compact_format_and_plain_runbook_contract() -> None:
    skill = (ROOT / "skills/task-prepare/SKILL.source.md").read_text(encoding="utf-8")
    assert "references/task-format.md" in skill
    task_format = (ROOT / "skills/task-prepare/references/task-format.md").read_text(
        encoding="utf-8"
    )
    for marker in (
        "about 40-80 characters",
        "2-4 sentences with facts",
        "2-5 bullets or numbered",
        "2-4 independent, objectively checkable outcomes",
        "Do not add a separate `## Verification`",
        "Never use the description as status or history",
        "No deadlines, statuses or assignees",
        "## Context and problem",
        "Keep assumptions, risk registers",
        "section names in the language of the latest user request",
        "task-publication.json",
        "expand one specific task",
    ):
        assert marker in task_format, marker
    assert "about 80–160 words" not in task_format
    assert "Compact task format" not in task_format
    workflow = " ".join(
        (ROOT / "skills/task-prepare/references/workflow.md").read_text(encoding="utf-8").split()
    )
    for marker in (
        "runbook-<project>-<task>.md",
        "task-publication.json",
        "references/task-format.md",
        "Context",
        "What to do",
        "Done criteria",
        "Scope and constraints",
    ):
        assert marker in workflow, marker
    assert "compact default format" not in workflow
    publication = " ".join(
        (ROOT / "skills/task-prepare/references/gitlab-publication.md")
        .read_text(encoding="utf-8")
        .split()
    )
    for marker in (
        "runbook-<project>-<task>.md",
        "task-publication.json",
        "glab issue create",
        "glab issue update",
        "glab issue close",
        "glab api --hostname <host> --method POST graphql --input <payload>",
        "no JSON metadata block, no full check list, no history footer",
        "legacy `task-publication.md` moves to history",
    ):
        assert marker in publication, marker
    input_doc = (ROOT / "skills/task-prepare/references/publication-input.md").read_text(
        encoding="utf-8"
    )
    for marker in ("assignee_usernames", "milestone_title", "references/task-format.md"):
        assert marker in input_doc, marker
    manual = " ".join(
        (ROOT / "shared/references/manual-publication.md").read_text(encoding="utf-8").split()
    )
    assert "no runtime wrapper, no `marker-run`, and no `execution-status` annotation" in manual
    assert "plain copy-ready `glab`" in manual
    assert "Advisory markers" not in manual
    assert "self-sufficient outside the repository" in manual
    assert "-R https://<host>/<group>/<repo>" in manual
    assert "--hostname <host>" in manual


def test_release_prepare_contract_is_formatting_only() -> None:
    workflow = (ROOT / "skills/release-prepare/references/workflow.md").read_text(encoding="utf-8")
    for marker in (
        "This skill prepares formatting only",
        "Work items remain evidence",
        "Never create a label and never substitute a near match",
        "unresolved resolvable announcement discussion thread",
        "all-threads-resolved merge setting",
        "humanize-patterns.md",
        "final prose check used the fallback",
        "Report each uncollected field locally",
        "no command was executed",
        "unsupported label intents and every gap",
    ):
        assert marker in workflow, marker
    examples = " ".join(
        (ROOT / "skills/release-prepare/references/release-examples.md")
        .read_text(encoding="utf-8")
        .split()
    )
    assert "**Contributors:**" not in examples
    assert "**Reviewers:**" not in examples
    for marker in (
        "announcement is idempotent",
        "no merge, GitLab Release, post-merge, or work-item command",
        "internal follow-ups of the releasing team",
        "consumers of the released artifact",
        "Work items:",
        "Required action:",
    ):
        assert marker in examples, marker
    output = " ".join(
        (ROOT / "skills/mr-prepare/references/output-format.md").read_text(encoding="utf-8").split()
    )
    assert "displayed runbook carries no history footer" in output
    assert "ends with only paths to earlier versions" not in output
    contracts_doc = " ".join(
        (ROOT / "shared/references/portable_gitlab/contracts-v2.md")
        .read_text(encoding="utf-8")
        .split()
    )
    for marker in (
        "runbook-<project>-v<version>.md",
        "announcement thread is idempotent",
        "glab api --method PUT .../notes/<id>",
        "carries the host explicitly",
    ):
        assert marker in contracts_doc, marker
    for forbidden in (
        "After merge, the read-only helper",
        "approved work-item commands",
        "the exact release command",
        "announcement comment",
        "show `close`, `comment`, or `no action`",
        "and merge.",
    ):
        assert forbidden not in examples, forbidden
    built = (BUILT_SKILLS / "release-prepare/references/humanize-patterns.md").read_bytes()
    assert built == (ROOT / "shared/references/humanize-patterns.md").read_bytes()
    relations = json.loads((ROOT / "shared/skill-relations.json").read_text(encoding="utf-8"))
    relation = next(
        entry
        for entry in relations["relations"]
        if entry["from"] == "release-prepare" and entry["to"] == "humanize"
    )
    assert relation["type"] == "recommends"

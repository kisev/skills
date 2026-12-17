---
name: release-prepare
description: >-
  Prepare one formatting-only human GitLab release runbook from an exact
  tag-to-head inventory: reviewed title, description, existing labels,
  milestone, a version floor from release evidence, and an idempotent
  unresolved announcement discussion thread, with plain exactly bound manual
  glab commands. Use when the user asks to prepare a stable release merge
  request.
  Russian discovery terms: подготовить релиз.
license: MIT
metadata:
  author: "Kirill Sevriugin"
  source: "https://kisev.github.io/skills"
  inspired-by: "openchamber/openchamber@d1fc27c86f258436e2ac748204e8db9bc9c2878f (MIT © Bohdan Triapitsyn)"
---

# release-prepare

Before any other work in the first session, run `python3 scripts/check_environment.py` from the skill directory and show its output: it prints one OK/FAIL line per external tool from `references/requirements.json` (git and glab) with the copy-ready install command for every failure. It installs nothing and makes no network call; never install a tool automatically, print the command for the user.

Before asking the user, apply `references/question-guidelines.md`.

Follow `references/workflow.md`. Apply `references/language-policy.md` for user-facing prose. Preserve exact code, commands, paths, IDs, JSON fields, and quotations.

Apply `references/manual-publication.md` for manual publication rules.

Apply `references/release-examples.md` as the linking reference directs.

Apply `references/changelog-register.md` as the linking reference directs.

Apply `references/label-semantics.md` as the linking reference directs.

Apply `references/gitlab-workflow.md` for the GitLab workflow.

Apply `references/portable-gitlab-contracts-v2.md` for the portable GitLab
contracts.

Apply `references/interaction-contract.md` for evidence and mutation rules.

Apply the `humanize` skill when it is available; otherwise apply the bundled
`references/humanize-patterns.md` and complete the same final AI-tell check.

The one-page map of the formatting-only release runbook — evidence, inventory,
decisions, scaffold, finalize, and rebind — is the repository page
`docs/reference/release-prepare.md`.

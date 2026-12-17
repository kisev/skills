# Manual GitLab publication

This contract governs every prepared GitLab publication in the task, MR, and
release skills: the agent prepares, the user executes. It defines the
command-execution boundary those skills apply.

## Read-only preparation

Preparation is read-only for GitLab: the skill and every helper collect
evidence and write local artifacts, but they never execute a publication
command. Never run the generated publication commands, and never create,
update, approve, merge, push, or mutate anything on the target automatically.

## User-executed commands

The agent stops after preparing the plan. The user manually runs each command
at most once and inspects its response before treating the change as executed.
GitLab's GraphQL API answers HTTP 200 even when the request fails: inspect the
`errors` field of every response, plus the new URL, IID, or work item global
ID where the command creates one. After a timeout or lost response, inspect
GitLab before retrying to avoid duplicates. A local file or a previously
displayed command is not publication proof.

## Plain commands

Human runbooks (`runbook-<project>-v<version>.md` for releases and
`runbook-<project>-<task>.md` for tasks) carry plain copy-ready `glab`
commands only: no runtime wrapper, no `marker-run`, and no `execution-status`
annotation. Every command handed to the user is self-sufficient outside the
repository: name the host explicitly with `-R https://<host>/<group>/<repo>` (or
`GITLAB_HOST=<host>`), and pass `--hostname <host>` to `glab api`; a bare
`-R <group>/<repo>` can target another host and fail outside the project. The
machine plan keeps its digest, binding, and content-addressed snapshots. A
command that exited zero is not proof that GitLab reached the expected state:
inspect GitLab and the response before any retry or dependent step, and never
post an announcement thread a second time when the existing state already
satisfies it.

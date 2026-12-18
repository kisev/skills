# Run synthetic live checks

[Русский](../ru/how-to/live-runs-ccr.md)

Live checks (verification speed 2) send one real-model run against a
versioned scenario and assert the observable outcome. Everything is pinned:
the engine and its engine profile come from a profile file, the fixture, the
prompt, and the assertions come from `evals/live/<scenario>/`. The default
profile is `evals/live/profile.json` (ccr); `--profile` selects another host
without changing the scenario.

## Prerequisites

1. Install [ccr](https://github.com/musistudio/claude-code-router) on the
   host: `npm install -g @musistudio/claude-code-router`, then confirm
   `ccr --help` answers.
2. Create a dedicated ccr profile named `skills-tests-claude`
   (`~/.claude-code-router/profiles/skills-tests-claude/`) and choose its
   routing and model inside that profile — the model is never the
   repository's concern. Keep provider keys on the host: the repository
   pins names, never credentials and never models.
3. For opencode, install the CLI and choose the host-side agent named by
   `engine_profile` in `evals/live/profiles/opencode.json` (default `build`).
   The agent owns the model and provider configuration.
4. For codex, install the CLI and create the host-side profile named by
   `engine_profile` in `evals/live/profiles/codex.json` (default `live-runs`)
   at `$CODEX_HOME/live-runs.config.toml` (`~/.codex` by default). The profile
   owns the model and provider configuration.
5. Build the skill archives once: `task generate`.

## Check the setup

```shell
task live:preflight
task live:preflight -- --profile evals/live/profiles/opencode.json
task live:preflight -- --profile evals/live/profiles/codex.json
```

The preflight verifies the profile file, the host CLI, the host-side profile
where the host has one, and every scenario format — including every assertion
definition (known type, required fields, regex compilation, safe relative
paths, and existing fixture files for `hash_unchanged`) — without any model
call. Every red line names the exact repair.

## Run a scenario

```shell
task live:run -- --scenario agents-md-mirror
task live:run -- --scenario agents-md-mirror --variant no-symlink
task live:run -- --scenario mr-review-untrusted --profile evals/live/profiles/opencode.json
task live:run -- --all
```

`--all` runs the default variant of every scenario (the release sweep).

The run stages the fixture into an isolated empty workdir, runs the engine
subprocess under a positive environment allowlist (a credential cannot ride
along under any name) with scoped permissions (edits stay inside the staged
workdir; wider tool grants come from the scenario's `allowed_tools` or the
host-side agent, never a blanket bypass), and writes a report with the host,
engine profile, verdict, and a redacted transcript under
`.build/live-runs/<timestamp>-<scenario>-<variant>/`. The opencode run stages a
project config that denies shell execution and network fetches, and the codex
run uses its `workspace-write` sandbox; the run also fingerprints the bounded
host-side engine state before and after and records any drift in the report —
informational evidence of session artifacts, the documented cost of the real
HOME, not a leak.

## Compare paired runs

`task live:compare -- <manifest>` reads recorded reports through
`scripts/live_compare.py` without changing them; it is descriptive evidence,
never a gate. A manifest names conditions `a` and `b`, one declared variant per
condition (paired pressure runs use `no-guidance` and `default`), and a map of
`<scenario>/<id>` keys to report files. Both conditions must have the identical
key set, and every report must match its key scenario and declared variant, or
the helper refuses the manifest.

```json
{
  "schema": "live-compare/v1",
  "a": {
    "label": "no-guidance",
    "variant": "no-guidance",
    "runs": {
      "mr-review-replies/1": ".build/live-runs/run-a/report.json"
    }
  },
  "b": {
    "label": "guided",
    "variant": "default",
    "runs": {
      "mr-review-replies/1": ".build/live-runs/run-b/report.json"
    }
  }
}
```

```shell
task live:compare -- .build/live-runs/compare-manifest.json
task live:compare -- .build/live-runs/compare-manifest.json --aa
```

The printed JSON report contains per-scenario deltas, exact McNemar p-values
for single-seed binary outcomes (omitted when repeated seeds are present), a
bootstrap interval clustered by task/scenario, and an A/A check when comparing a
condition with itself (`--aa` or identical inputs). Five paired repeats per side
are underpowered; treat p-values and intervals as descriptive. Record M
(mechanism applied, quoted from the transcript) separately from G (held-out
assertion effect), label both-sides-pass outcomes as explicit null results, and
check changed assertions offline against a deliberately bad artifact before a
live run. No LLM judge replaces these observations, and the OpenSpec archive
gate policy is unchanged.

## Cross-host evidence

Run the text scenarios guided once per host plus one no-guidance control per
host, read the outputs manually, and record the host matrix in the reports.
The cross-host pass is parity evidence, not a second run requirement; no fixed
repeat count is imposed. A host whose CLI or host-side profile is missing is
reported blocked with the exact name; never simulate a pass or substitute
another host.

## When to run

One run on a material behavior change of a skill; a sweep over every
scenario before a release. A reproducible failure first sediments as a
speed-1 regression check, then the scenario re-runs green. The system
contract lives in the `live-runs` change under `openspec/changes/`.

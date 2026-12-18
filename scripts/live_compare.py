#!/usr/bin/env python3
"""Descriptive paired A/B statistics over recorded synthetic live-run reports.

The helper is read-only: it reads a manifest of paired `.build/live-runs`
`report.json` files and prints a JSON report. It never calls a model, never
changes reports, and never gates a release. Five paired repeats per side are
underpowered; p-values and intervals are descriptive only.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MANIFEST_SCHEMA = "live-compare/v1"
REPORT_SCHEMA = "live-run/v1"
DEFAULT_REPLICATES = 5000
DEFAULT_SEED = 20261218
DEFAULT_LEVEL = 0.95

NOTES = (
    "Descriptive only; never a quality gate.",
    (
        "Five paired repeats per side are underpowered for typical skill effects; "
        "exact McNemar p-values and bootstrap intervals are descriptive, not decision rules."
    ),
    (
        "Repeated seeds are averaged inside each task/scenario cluster and the bootstrap "
        "resamples task/scenario clusters, not individual runs."
    ),
    (
        "Exact McNemar is applicable only when each task/scenario has one paired binary outcome; "
        "it is omitted when repeated seeds are present."
    ),
    "Exit status reports manifest validity, never whether a difference is significant.",
)


class LiveCompareError(Exception):
    """Instructive refusal for an invalid manifest or mismatched run set."""


@dataclass(frozen=True)
class Condition:
    label: str
    variant: str
    runs: dict[str, Path]


def _non_empty_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LiveCompareError(f"{label} must be a non-empty string")
    return value


def _parse_run_key(key: str, condition: str) -> tuple[str, str]:
    if "/" not in key:
        raise LiveCompareError(
            f"condition '{condition}': run key {key!r} must be '<scenario>/<id>'"
        )
    scenario, run_id = key.rsplit("/", 1)
    if not scenario.strip() or not run_id.strip():
        raise LiveCompareError(
            f"condition '{condition}': run key {key!r} must be '<scenario>/<id>'"
        )
    return scenario, run_id


def _parse_condition(raw: Any, name: str, base: Path) -> Condition:
    if not isinstance(raw, dict):
        raise LiveCompareError(f"condition '{name}' must be a JSON object")
    label = raw.get("label", name)
    label = _non_empty_string(label, f"condition '{name}' label")
    variant = _non_empty_string(raw.get("variant"), f"condition '{name}' variant")
    runs_raw = raw.get("runs")
    if not isinstance(runs_raw, dict) or not runs_raw:
        raise LiveCompareError(f"condition '{name}' runs must be a non-empty JSON object")
    runs: dict[str, Path] = {}
    for key, value in runs_raw.items():
        if not isinstance(key, str):
            raise LiveCompareError(f"condition '{name}' run keys must be strings")
        _parse_run_key(key, name)
        raw_path = _non_empty_string(value, f"condition '{name}' run '{key}' path")
        path = Path(raw_path)
        if not path.is_absolute():
            path = base / path
        if path.is_dir():
            path = path / "report.json"
        runs[key] = path.resolve()
    return Condition(label=label, variant=variant, runs=runs)


def _load_report(condition: Condition, key: str, expected_variant: str) -> dict[str, Any]:
    path = condition.runs[key]
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': cannot read report {path}: {error}"
        ) from error
    except json.JSONDecodeError as error:
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': report is not valid JSON ({path}): {error}"
        ) from error
    if not isinstance(report, dict):
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': report must be a JSON object ({path})"
        )
    if report.get("schema") != REPORT_SCHEMA:
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': report schema must be "
            f"'{REPORT_SCHEMA}' ({path})"
        )
    scenario, _run_id = _parse_run_key(key, condition.label)
    if report.get("scenario") != scenario:
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': report scenario "
            f"{report.get('scenario')!r} does not match key scenario '{scenario}' ({path})"
        )
    if report.get("variant") != expected_variant:
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': report variant "
            f"{report.get('variant')!r} does not match declared variant "
            f"'{expected_variant}' ({path})"
        )
    if not isinstance(report.get("verdict"), str):
        raise LiveCompareError(
            f"condition '{condition.label}' run '{key}': report verdict must be a string ({path})"
        )
    return report


def _outcome(report: dict[str, Any]) -> int:
    return 1 if report["verdict"] == "PASS" else 0


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def exact_mcnemar(discordant_b: int, discordant_c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant pair counts."""
    total = discordant_b + discordant_c
    if total == 0:
        return 1.0
    tail = 0
    for k in range(min(discordant_b, discordant_c) + 1):
        tail += math.comb(total, k)
    value = 2.0 * float(tail) / float(2**total)
    return value if value < 1.0 else 1.0


def _percentile(sorted_values: list[float], quantile: float) -> float:
    position = (len(sorted_values) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    weight = position - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def bootstrap_cluster_ci(
    cluster_deltas: list[float],
    *,
    level: float = DEFAULT_LEVEL,
    replicates: int = DEFAULT_REPLICATES,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Percentile bootstrap interval resampling task/scenario clusters."""
    if not cluster_deltas:
        raise LiveCompareError("bootstrap needs at least one task/scenario cluster")
    if replicates <= 0:
        raise LiveCompareError("bootstrap replicates must be positive")
    if not 0.0 < level < 1.0:
        raise LiveCompareError("bootstrap confidence level must be between 0 and 1")
    # Deterministic descriptive resampling, never used for security or credentials.
    rng = random.Random(seed)  # noqa: S311
    count = len(cluster_deltas)
    means: list[float] = []
    for _ in range(replicates):
        total = 0.0
        for _ in range(count):
            total += cluster_deltas[rng.randrange(count)]
        means.append(total / count)
    means.sort()
    alpha = (1.0 - level) / 2.0
    return {
        "level": level,
        "low": round(_percentile(means, alpha), 6),
        "high": round(_percentile(means, 1.0 - alpha), 6),
        "replicates": replicates,
        "seed": seed,
        "cluster_unit": "scenario",
    }


def _mcnemar_result(pairs: list[tuple[int, int]], *, repeated_seeds: bool) -> dict[str, Any]:
    if repeated_seeds:
        return {
            "applicable": False,
            "discordant_a_only": None,
            "discordant_b_only": None,
            "p_value": None,
            "reason": (
                "repeated seeds per task/scenario: exact McNemar is omitted; "
                "use the task/scenario-clustered bootstrap interval"
            ),
        }
    discordant_a_only = sum(1 for a, b in pairs if a == 1 and b == 0)
    discordant_b_only = sum(1 for a, b in pairs if a == 0 and b == 1)
    return {
        "applicable": True,
        "discordant_a_only": discordant_a_only,
        "discordant_b_only": discordant_b_only,
        "p_value": round(exact_mcnemar(discordant_b_only, discordant_a_only), 6),
    }


def compare_manifest(
    manifest_path: Path,
    *,
    aa: bool = False,
    replicates: int = DEFAULT_REPLICATES,
    seed: int = DEFAULT_SEED,
    level: float = DEFAULT_LEVEL,
) -> dict[str, Any]:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except OSError as error:
        raise LiveCompareError(f"cannot read manifest {manifest_path}: {error}") from error
    except json.JSONDecodeError as error:
        raise LiveCompareError(f"manifest {manifest_path} is not valid JSON: {error}") from error
    if not isinstance(manifest, dict):
        raise LiveCompareError(f"manifest {manifest_path} must be a JSON object")
    if manifest.get("schema") != MANIFEST_SCHEMA:
        raise LiveCompareError(f"manifest {manifest_path}: expected schema '{MANIFEST_SCHEMA}'")
    if "a" not in manifest:
        raise LiveCompareError(f"manifest {manifest_path}: condition 'a' is missing")
    base = manifest_path.parent
    condition_a = _parse_condition(manifest["a"], "a", base)
    if aa:
        condition_b = condition_a
        aa_requested = True
    else:
        if "b" not in manifest:
            raise LiveCompareError(f"manifest {manifest_path}: condition 'b' is missing")
        condition_b = _parse_condition(manifest["b"], "b", base)
        aa_requested = False

    keys_a = set(condition_a.runs)
    keys_b = set(condition_b.runs)
    if keys_a != keys_b:
        only_a = sorted(keys_a - keys_b)
        only_b = sorted(keys_b - keys_a)
        raise LiveCompareError(
            "paired run sets differ: "
            f"only in '{condition_a.label}': {only_a or 'none'}; "
            f"only in '{condition_b.label}': {only_b or 'none'}"
        )

    reports_a: dict[str, dict[str, Any]] = {}
    reports_b: dict[str, dict[str, Any]] = {}
    for key in sorted(keys_a):
        reports_a[key] = _load_report(condition_a, key, condition_a.variant)
        reports_b[key] = _load_report(condition_b, key, condition_b.variant)

    identical_inputs = (
        condition_a.variant == condition_b.variant and condition_a.runs == condition_b.runs
    )
    aa_identity = aa_requested or identical_inputs

    grouped: dict[str, list[tuple[str, int, int, str, str]]] = {}
    for key in sorted(keys_a):
        scenario, run_id = _parse_run_key(key, condition_a.label)
        report_a = reports_a[key]
        report_b = reports_b[key]
        grouped.setdefault(scenario, []).append(
            (
                run_id,
                _outcome(report_a),
                _outcome(report_b),
                str(report_a["verdict"]),
                str(report_b["verdict"]),
            )
        )

    scenarios: dict[str, dict[str, Any]] = {}
    cluster_deltas: list[float] = []
    all_pairs: list[tuple[int, int]] = []
    repeated_seeds = False
    total_pairs = 0
    for scenario in sorted(grouped):
        entries = sorted(grouped[scenario], key=lambda item: item[0])
        pairs = [(entry[1], entry[2]) for entry in entries]
        a_rate = _mean([float(a) for a, _b in pairs])
        b_rate = _mean([float(b) for _a, b in pairs])
        delta = b_rate - a_rate
        scenario_repeated = len(entries) > 1
        repeated_seeds = repeated_seeds or scenario_repeated
        total_pairs += len(entries)
        all_pairs.extend(pairs)
        cluster_deltas.append(delta)
        scenarios[scenario] = {
            "pairs": len(entries),
            "seed_ids": [entry[0] for entry in entries],
            "a_pass_rate": round(a_rate, 6),
            "b_pass_rate": round(b_rate, 6),
            "delta": round(delta, 6),
            "outcomes": [
                {
                    "id": entry[0],
                    "a_verdict": entry[3],
                    "b_verdict": entry[4],
                    "a_outcome": entry[1],
                    "b_outcome": entry[2],
                }
                for entry in entries
            ],
            "mcnemar": _mcnemar_result(pairs, repeated_seeds=scenario_repeated),
        }

    overall_a = _mean([float(a) for a, _b in all_pairs])
    overall_b = _mean([float(b) for _a, b in all_pairs])
    task_mean_a = _mean([float(scenario["a_pass_rate"]) for scenario in scenarios.values()])
    task_mean_b = _mean([float(scenario["b_pass_rate"]) for scenario in scenarios.values()])
    overall_delta = _mean(cluster_deltas)
    ci = bootstrap_cluster_ci(cluster_deltas, level=level, replicates=replicates, seed=seed)
    overall_mcnemar = _mcnemar_result(all_pairs, repeated_seeds=repeated_seeds)
    aa_check: dict[str, Any] | None = None
    if aa_identity:
        p_value = overall_mcnemar["p_value"]
        ci_includes_zero = ci["low"] <= 0.0 <= ci["high"]
        aa_check = {
            "delta_zero": round(overall_delta, 6) == 0.0,
            "p_value_one": (p_value == 1.0) if p_value is not None else None,
            "ci_includes_zero": ci_includes_zero,
            "passed": (
                round(overall_delta, 6) == 0.0
                and ci_includes_zero
                and (p_value is None or p_value == 1.0)
            ),
        }
    return {
        "schema": MANIFEST_SCHEMA,
        "descriptive": True,
        "notes": list(NOTES),
        "conditions": {
            "a": {"label": condition_a.label, "variant": condition_a.variant},
            "b": {"label": condition_b.label, "variant": condition_b.variant},
        },
        "aa": aa_identity,
        "aa_check": aa_check,
        "method": {
            "outcome": "verdict == PASS",
            "bootstrap": {
                "level": level,
                "replicates": replicates,
                "seed": seed,
                "cluster_unit": "scenario",
            },
        },
        "overall": {
            "scenarios": len(scenarios),
            "pairs": total_pairs,
            "run_pass_rate_a": round(overall_a, 6),
            "run_pass_rate_b": round(overall_b, 6),
            "a_pass_rate": round(task_mean_a, 6),
            "b_pass_rate": round(task_mean_b, 6),
            "delta": round(overall_delta, 6),
            "bootstrap_ci": ci,
            "mcnemar": overall_mcnemar,
        },
        "scenarios": scenarios,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="paired live-run manifest JSON")
    parser.add_argument(
        "--aa",
        action="store_true",
        help="compare condition A against itself (identity smoke check)",
    )
    parser.add_argument("--replicates", type=int, default=DEFAULT_REPLICATES)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--level", type=float, default=DEFAULT_LEVEL)
    args = parser.parse_args(argv)
    try:
        report = compare_manifest(
            args.manifest,
            aa=args.aa,
            replicates=args.replicates,
            seed=args.seed,
            level=args.level,
        )
    except LiveCompareError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

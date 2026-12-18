"""Offline contract of the descriptive paired live-run comparison helper."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from pathlib import Path

from scripts import live_compare


def _write_report(
    base: Path,
    condition: str,
    scenario: str,
    variant: str,
    verdicts: list[str],
) -> dict[str, str]:
    runs: dict[str, str] = {}
    for index, verdict in enumerate(verdicts, start=1):
        run_id = str(index)
        directory = base / condition / scenario / run_id
        directory.mkdir(parents=True)
        path = directory / "report.json"
        path.write_text(
            json.dumps(
                {
                    "schema": "live-run/v1",
                    "scenario": scenario,
                    "variant": variant,
                    "verdict": verdict,
                }
            ),
            encoding="utf-8",
        )
        runs[f"{scenario}/{run_id}"] = path.relative_to(base).as_posix()
    return runs


def _manifest(
    base: Path,
    *,
    a_variant: str = "no-guidance",
    b_variant: str = "default",
    a_runs: dict[str, str],
    b_runs: dict[str, str],
) -> Path:
    path = base / "manifest.json"
    path.write_text(
        json.dumps(
            {
                "schema": "live-compare/v1",
                "a": {"label": "no-guidance", "variant": a_variant, "runs": a_runs},
                "b": {"label": "guided", "variant": b_variant, "runs": b_runs},
            }
        ),
        encoding="utf-8",
    )
    return path


def _single_seed_manifest(
    base: Path,
    scenario_verdicts: dict[str, tuple[str, str]],
) -> Path:
    a_runs: dict[str, str] = {}
    b_runs: dict[str, str] = {}
    for scenario, (a_verdict, b_verdict) in scenario_verdicts.items():
        a_runs.update(_write_report(base, "a", scenario, "no-guidance", [a_verdict]))
        b_runs.update(_write_report(base, "b", scenario, "default", [b_verdict]))
    return _manifest(base, a_runs=a_runs, b_runs=b_runs)


def test_aa_identity_reports_zero_delta_p_one_and_zero_interval(tmp_path: Path) -> None:
    runs: dict[str, str] = {}
    runs.update(_write_report(tmp_path, "a", "alpha", "no-guidance", ["PASS"]))
    runs.update(_write_report(tmp_path, "a", "beta", "no-guidance", ["FAIL"]))
    manifest = _manifest(
        tmp_path,
        a_variant="no-guidance",
        b_variant="no-guidance",
        a_runs=runs,
        b_runs=runs,
    )
    report = live_compare.compare_manifest(manifest, replicates=500)
    assert report["aa"] is True
    assert report["aa_check"] == {
        "delta_zero": True,
        "p_value_one": True,
        "ci_includes_zero": True,
        "passed": True,
    }
    overall = report["overall"]
    assert overall["delta"] == 0.0
    assert overall["bootstrap_ci"]["low"] == 0.0
    assert overall["bootstrap_ci"]["high"] == 0.0
    assert overall["mcnemar"]["applicable"] is True
    assert overall["mcnemar"]["p_value"] == 1.0
    for scenario in report["scenarios"].values():
        assert scenario["delta"] == 0.0
        assert scenario["mcnemar"]["p_value"] == 1.0


def test_aa_flag_smoke_check_supports_repeated_seeds(tmp_path: Path) -> None:
    a_runs: dict[str, str] = {}
    for scenario, verdicts in {
        "alpha": ["PASS", "PASS", "FAIL", "PASS", "PASS"],
        "beta": ["FAIL", "FAIL", "FAIL", "FAIL", "FAIL"],
    }.items():
        a_runs.update(_write_report(tmp_path, "a", scenario, "default", verdicts))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema": "live-compare/v1",
                "a": {"label": "condition", "variant": "default", "runs": a_runs},
            }
        ),
        encoding="utf-8",
    )
    report = live_compare.compare_manifest(manifest, aa=True, replicates=500)
    assert report["aa"] is True
    assert report["aa_check"]["delta_zero"] is True
    assert report["aa_check"]["ci_includes_zero"] is True
    assert report["aa_check"]["p_value_one"] is None
    assert report["aa_check"]["passed"] is True
    assert report["overall"]["mcnemar"]["applicable"] is False
    assert report["overall"]["mcnemar"]["p_value"] is None


def test_paired_binary_delta_mcnemar_and_bootstrap(tmp_path: Path) -> None:
    manifest = _single_seed_manifest(
        tmp_path,
        {
            "alpha": ("FAIL", "PASS"),
            "beta": ("FAIL", "PASS"),
            "gamma": ("PASS", "PASS"),
        },
    )
    report = live_compare.compare_manifest(manifest, replicates=500)
    overall = report["overall"]
    assert overall["pairs"] == 3
    assert overall["a_pass_rate"] == pytest.approx(1 / 3, abs=1e-6)
    assert overall["b_pass_rate"] == 1.0
    assert overall["delta"] == pytest.approx(2 / 3, abs=1e-6)
    assert overall["mcnemar"]["discordant_b_only"] == 2
    assert overall["mcnemar"]["discordant_a_only"] == 0
    assert overall["mcnemar"]["p_value"] == 0.5
    assert 0.0 <= overall["bootstrap_ci"]["low"] <= overall["delta"]
    assert overall["delta"] <= overall["bootstrap_ci"]["high"] <= 1.0
    assert report["aa_check"] is None
    assert report["scenarios"]["alpha"]["delta"] == 1.0
    assert report["scenarios"]["gamma"]["delta"] == 0.0


def test_repeated_seeds_cluster_bootstrap_by_scenario(tmp_path: Path) -> None:
    a_runs: dict[str, str] = {}
    b_runs: dict[str, str] = {}
    a_runs.update(_write_report(tmp_path, "a", "alpha", "no-guidance", ["FAIL"] * 5))
    b_runs.update(
        _write_report(tmp_path, "b", "alpha", "default", ["PASS", "PASS", "PASS", "PASS", "FAIL"])
    )
    a_runs.update(_write_report(tmp_path, "a", "beta", "no-guidance", ["PASS"] * 5))
    b_runs.update(_write_report(tmp_path, "b", "beta", "default", ["PASS"] * 5))
    manifest = _manifest(tmp_path, a_runs=a_runs, b_runs=b_runs)
    report = live_compare.compare_manifest(manifest, replicates=2000)
    overall = report["overall"]
    assert overall["scenarios"] == 2
    assert overall["pairs"] == 10
    assert overall["delta"] == pytest.approx(0.4, abs=1e-6)
    assert overall["mcnemar"]["applicable"] is False
    assert overall["bootstrap_ci"]["cluster_unit"] == "scenario"
    assert overall["bootstrap_ci"]["low"] == 0.0
    assert overall["bootstrap_ci"]["high"] == 0.8
    assert report["scenarios"]["alpha"]["delta"] == pytest.approx(0.8, abs=1e-6)
    assert report["scenarios"]["alpha"]["mcnemar"]["applicable"] is False
    assert report["scenarios"]["beta"]["delta"] == 0.0


def test_exact_mcnemar_values() -> None:
    assert live_compare.exact_mcnemar(0, 0) == 1.0
    assert live_compare.exact_mcnemar(1, 0) == 1.0
    assert live_compare.exact_mcnemar(5, 0) == 0.0625
    assert live_compare.exact_mcnemar(2, 0) == 0.5
    assert live_compare.exact_mcnemar(1, 1) == 1.0


def test_mismatched_run_sets_are_refused(tmp_path: Path) -> None:
    a_runs = _write_report(tmp_path, "a", "alpha", "no-guidance", ["PASS"])
    b_runs = _write_report(tmp_path, "b", "alpha", "default", ["PASS"])
    b_runs.update(_write_report(tmp_path, "b", "beta", "default", ["PASS"]))
    manifest = _manifest(tmp_path, a_runs=a_runs, b_runs=b_runs)
    with pytest.raises(live_compare.LiveCompareError, match="paired run sets differ"):
        live_compare.compare_manifest(manifest)


def test_mismatched_variant_or_scenario_is_refused(tmp_path: Path) -> None:
    a_runs = _write_report(tmp_path, "a", "alpha", "default", ["PASS"])
    b_runs = _write_report(tmp_path, "b", "alpha", "default", ["PASS"])
    manifest = _manifest(
        tmp_path, a_variant="default", b_variant="default", a_runs=a_runs, b_runs=b_runs
    )
    report = live_compare.compare_manifest(manifest, replicates=50)
    assert report["aa"] is False
    wrong_variant = _manifest(tmp_path, a_runs=a_runs, b_runs=b_runs)
    with pytest.raises(live_compare.LiveCompareError, match="does not match declared variant"):
        live_compare.compare_manifest(wrong_variant)
    directory = tmp_path / "c" / "alpha" / "1"
    directory.mkdir(parents=True)
    report_path = directory / "report.json"
    report_path.write_text(
        json.dumps(
            {
                "schema": "live-run/v1",
                "scenario": "beta",
                "variant": "default",
                "verdict": "PASS",
            }
        ),
        encoding="utf-8",
    )
    wrong_scenario = _manifest(
        tmp_path,
        a_variant="default",
        b_variant="default",
        a_runs=a_runs,
        b_runs={"alpha/1": report_path.relative_to(tmp_path).as_posix()},
    )
    with pytest.raises(live_compare.LiveCompareError, match="does not match key scenario"):
        live_compare.compare_manifest(wrong_scenario)


def test_cli_prints_json_and_refuses_bad_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _single_seed_manifest(tmp_path, {"alpha": ("FAIL", "PASS")})
    assert live_compare.main([str(manifest), "--replicates", "100"]) == 0
    payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "live-compare/v1"
    assert payload["descriptive"] is True
    assert any("underpowered" in note for note in payload["notes"])
    assert payload["overall"]["delta"] == 1.0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "wrong"}), encoding="utf-8")
    assert live_compare.main([str(bad)]) == 2
    assert "FAIL" in capsys.readouterr().err

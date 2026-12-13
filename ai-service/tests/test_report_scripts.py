"""Tests for the scripts that build the ML-29 results file, table and charts."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))

import collect_results  # noqa: E402

VALIDATION_F1 = 0.75
FIELD_REPORT = {
    "photos": 10,
    "crop_given": {"accuracy": 0.9, "macro_f1": 0.8},
    "crop_unknown": {"accuracy": 0.7},
    "confidence": {"calibration_error": 0.05},
    "crop_check": {"wrong_crop_detection_rate": 0.99},
    "per_crop_crop_given": {"apple": {"accuracy": 0.9}},
}


def write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")


def test_collect_skips_a_model_without_a_field_test(tmp_path: Path) -> None:
    item = collect_results.CANDIDATES[-1]

    assert collect_results.collect(item, tmp_path, tmp_path) is None


def test_collect_reads_scores_and_validation(tmp_path: Path) -> None:
    item = collect_results.candidate("demo", "Model", 224, "weights", ("Mac", "round2/demo"))
    folder = tmp_path / "round2" / "demo"
    write_json(folder / "field" / "metrics.json", FIELD_REPORT)
    write_json(folder / "metrics.json", {"best": {"field_crop_given": {"macro_f1": VALIDATION_F1}}})

    result = collect_results.collect(item, tmp_path, tmp_path)

    assert result["round"] == "2"
    assert result["validation_macro_f1"] == VALIDATION_F1
    assert result["field"]["per_crop_accuracy"] == {"apple": 0.9}
    assert result["lab"] is None and result["speed"] is None


def test_winner_is_chosen_on_validation_not_on_test() -> None:
    charts = pytest.importorskip("report_charts", reason="needs matplotlib")
    better_on_test = {"validation_macro_f1": 0.80, "field": {"accuracy": 0.95}}
    better_on_validation = {"validation_macro_f1": 0.85, "field": {"accuracy": 0.90}}

    assert charts.chosen([better_on_test, better_on_validation]) is better_on_validation


def test_table_is_written_between_the_markers(tmp_path: Path) -> None:
    charts = pytest.importorskip("report_charts", reason="needs matplotlib")
    report = tmp_path / "report.md"
    report.write_text(f"before\n{charts.TABLE_START}\nold\n{charts.TABLE_END}\nafter\n")

    charts.fill_table(report, "new")

    expected = f"before\n{charts.TABLE_START}\nnew\n{charts.TABLE_END}\nafter\n"
    assert report.read_text() == expected

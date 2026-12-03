import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "calibrate_field.py"
spec = importlib.util.spec_from_file_location("calibrate_field", SCRIPT)
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)

CLASS_CROPS = ["apple"] * 4 + ["corn"] * 4 + ["grape"] * 4
CROPS = ["apple", "corn", "grape"]


def sampled_labels(logits: np.ndarray, rng: np.random.Generator, temperature: float) -> np.ndarray:
    probabilities = cal.softmax_rows(logits / temperature)
    return np.array([rng.choice(len(row), p=row) for row in probabilities])


def test_a_model_that_is_too_sure_gets_a_temperature_above_one():
    rng = np.random.default_rng(0)
    logits = rng.normal(0, 4, size=(2000, 12))
    allowed = np.ones((2000, 12), dtype=bool)
    truth = sampled_labels(logits, rng, temperature=3.0)
    assert cal.fit_temperature(logits, allowed, truth) == pytest.approx(3.0, rel=0.15)


def test_a_calibrated_model_keeps_a_temperature_near_one():
    rng = np.random.default_rng(1)
    logits = rng.normal(0, 2, size=(3000, 12))
    allowed = np.ones((3000, 12), dtype=bool)
    truth = sampled_labels(logits, rng, temperature=1.0)
    assert cal.fit_temperature(logits, allowed, truth) == pytest.approx(1.0, rel=0.15)


def test_masked_probabilities_ignore_classes_of_other_crops():
    logits = np.array([[0.0, 0.0, 9.0, 9.0]])
    allowed = np.array([[True, True, False, False]])
    assert cal.masked_probabilities(logits, allowed, 1.0).round(3).tolist() == [
        [0.5, 0.5, 0.0, 0.0]
    ]


def test_calibration_error_is_zero_when_confidence_matches_accuracy():
    confidence = np.full(1000, 0.7)
    correct = np.array([1.0] * 700 + [0.0] * 300)
    assert cal.expected_calibration_error(confidence, correct) == pytest.approx(0.0, abs=1e-9)
    assert cal.expected_calibration_error(np.full(1000, 0.95), correct) == pytest.approx(0.25)


def test_crop_threshold_separates_right_and_wrong_crops():
    rng = np.random.default_rng(2)
    right = rng.uniform(0.6, 1.0, 500)
    wrong = rng.uniform(0.0, 0.3, 500)
    choice = cal.best_crop_threshold(right, wrong)
    assert 0.3 <= choice["threshold"] <= 0.6
    assert choice["detected"] == 1.0
    assert choice["false_alarms"] == 0.0


def test_crop_threshold_for_overlapping_masses_trades_detections_for_false_alarms():
    right = np.array([0.1, 0.2, 0.9, 0.95])
    wrong = np.array([0.05, 0.15, 0.3, 0.92])
    choice = cal.best_crop_threshold(right, wrong)
    assert choice["detected"] > choice["false_alarms"]


def test_confidence_threshold_is_the_lowest_that_reaches_the_target():
    confidence = np.concatenate([np.full(50, 0.4), np.full(50, 0.9)])
    correct = np.concatenate([np.zeros(50), np.ones(50)])
    table = cal.confidence_table(confidence, correct)
    threshold = cal.pick_confidence_threshold(table, 0.95)
    assert 0.4 < threshold <= 0.9
    assert cal.pick_confidence_threshold(table, 1.01) is None


def test_confidence_threshold_needs_enough_answered_photos():
    table = [
        {"threshold": 0.5, "coverage": 0.05, "accuracy": 0.99},
        {"threshold": 0.7, "coverage": 0.5, "accuracy": 0.85},
    ]
    assert cal.pick_confidence_threshold(table, 0.8) == 0.7


def test_calibrate_uses_one_fold_only_for_reporting():
    rng = np.random.default_rng(3)
    count = 300
    class_ids = rng.integers(0, 12, size=count)
    manifest = pd.DataFrame(
        {
            "class_id": class_ids,
            "crop": [CLASS_CROPS[class_id] for class_id in class_ids],
            "fold": np.arange(count) % 5,
        }
    )
    logits = rng.normal(0, 1, size=(count, 12))
    logits[np.arange(count), class_ids] += 4.0
    result = cal.calibrate(
        logits,
        manifest,
        CLASS_CROPS,
        CROPS,
        fit_folds=[0, 1, 3, 4],
        report_folds=[2],
        target_accuracy=0.8,
    )
    assert result["held_out_photos"] == 60
    assert result["fit_photos"] == 240
    assert result["temperature"] > 0
    assert 0.05 <= result["crop_match_threshold"] < 1.0
    assert result["held_out_after"]["nll"] <= result["held_out_before"]["nll"] + 0.05


def test_the_calibrated_metadata_keeps_other_fields_and_skips_a_missing_threshold():
    metadata = {"input_size": 224, "temperature": 1.0}
    result = {"temperature": 2.5, "crop_match_threshold": 0.1, "confidence_threshold": None}
    updated = cal.calibrated_metadata(metadata, result)
    assert updated == {"input_size": 224, "temperature": 2.5, "crop_match_threshold": 0.1}
    with_threshold = cal.calibrated_metadata(metadata, {**result, "confidence_threshold": 0.4})
    assert with_threshold["confidence_threshold"] == 0.4


def test_fold_lists_are_read_from_text():
    assert cal.parse_folds("0,2") == [0, 2]
    assert cal.parse_folds("1") == [1]

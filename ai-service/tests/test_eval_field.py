import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

from app.config import Settings
from app.inference.classifier import Classifier, load_labels
from tests.fakes import APPLE_SCAB, FakeSession, logits_favouring

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "eval_field.py"
spec = importlib.util.spec_from_file_location("eval_field", SCRIPT)
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

LABELS = load_labels(ev.MODEL_DIR / "labels.csv")
NAME_OF = {label.class_id: label.label for label in LABELS}
METADATA = {
    "input_size": 224,
    "mean": [0.485, 0.456, 0.406],
    "std": [0.229, 0.224, 0.225],
    "temperature": 1.0,
}
TOMATO_EARLY_BLIGHT_ID = next(
    label.class_id for label in LABELS if label.label == "tomato_early_blight"
)


@pytest.fixture
def classifier() -> Classifier:
    session = FakeSession(logits_favouring(APPLE_SCAB))
    return Classifier(session, LABELS, METADATA, Settings())


@pytest.fixture
def manifest(tmp_path: Path) -> pd.DataFrame:
    for name in ("apple.png", "tomato.png"):
        Image.new("RGB", (16, 12), "green").save(tmp_path / name)
    return pd.DataFrame(
        [
            {"path": "apple.png", "source": "a", "crop": "apple", "class_id": APPLE_SCAB},
            {
                "path": "tomato.png",
                "source": "b",
                "crop": "tomato",
                "class_id": TOMATO_EARLY_BLIGHT_ID,
            },
        ]
    )


def test_every_photo_is_classified_three_ways(classifier, manifest, tmp_path):
    results = ev.classify_photos(classifier, METADATA, manifest, LABELS, tmp_path)
    apple, tomato = results.iloc[0], results.iloc[1]
    assert apple["given_label"] == NAME_OF[APPLE_SCAB]
    assert apple["unknown_label"] == NAME_OF[APPLE_SCAB]
    assert tomato["given_label"].startswith("tomato_")
    assert tomato["unknown_crop"] == "apple"
    assert apple["wrong_crop"] == "cherry"
    assert apple["wrong_crop_check"] == "mismatch"
    assert tomato["wrong_crop"] == "apple"
    assert tomato["wrong_crop_check"] == "ok"
    assert apple["given_crop_check"] == "ok"
    assert tomato["given_crop_check"] == "mismatch"


def test_metrics_count_the_wrong_answer(classifier, manifest, tmp_path):
    results = ev.classify_photos(classifier, METADATA, manifest, LABELS, tmp_path)
    metrics = ev.build_metrics(results, "v-test", "field_test_manifest.csv")
    assert metrics["photos"] == 2
    assert metrics["crop_given"]["accuracy"] == 0.5
    assert metrics["crop_unknown"]["crop_accuracy"] == 0.5
    assert metrics["crop_check"]["false_alarm_rate"] == 0.5
    assert set(metrics["per_crop_crop_given"]) == {"apple", "tomato"}
    assert metrics["per_crop_crop_given"]["apple"]["support"] == 1
    assert metrics["per_crop_crop_given"]["apple"]["crop_check_mismatch_rate"] == 0.0
    assert metrics["per_crop_crop_given"]["tomato"]["crop_check_mismatch_rate"] == 1.0
    json.dumps(metrics)


def test_outputs_are_written(classifier, manifest, tmp_path):
    results = ev.classify_photos(classifier, METADATA, manifest, LABELS, tmp_path)
    metrics = ev.build_metrics(results, "v-test", "field_test_manifest.csv")
    out = tmp_path / "out"
    ev.write_outputs(results, metrics, out)
    assert json.loads((out / "metrics.json").read_text())["model"] == "v-test"
    report = (out / "per_crop_report.md").read_text()
    assert "# Field evaluation: v-test" in report
    assert "## Per crop" in report
    assert len(pd.read_csv(out / "predictions.csv")) == 2


def test_wrong_crop_is_never_the_true_crop_and_wraps_around():
    crops = ["apple", "corn", "tomato"]
    assert ev.wrong_crop_for("apple", crops) == "corn"
    assert ev.wrong_crop_for("tomato", crops) == "apple"
    assert all(ev.wrong_crop_for(crop, crops) != crop for crop in crops)


def test_only_crops_with_two_or_more_classes_are_diagnosable():
    crops = ev.diagnosable_crops(LABELS)
    assert "tomato" in crops
    assert "blueberry" not in crops


def test_macro_f1_counts_only_classes_with_photos():
    truth = pd.Series(["a", "a", "b"])
    perfect = ev.headline(truth, pd.Series(["a", "a", "b"]))
    assert perfect["accuracy"] == 1.0
    assert perfect["macro_f1"] == 1.0
    never_predicted_c = ev.headline(truth, pd.Series(["a", "a", "c"]))
    assert never_predicted_c["accuracy"] < 1.0


def test_top_confusions_lists_the_most_frequent_error_first():
    truth = pd.Series(["a", "a", "a", "b", "b"])
    predicted = pd.Series(["b", "b", "a", "a", "b"])
    first = ev.top_confusions(truth, predicted)[0]
    assert first == {"true": "a", "predicted": "b", "photos": 2}


def test_confidence_report_handles_photos_that_are_all_confident():
    results = pd.DataFrame(
        {
            "true_label": ["a", "b"],
            "given_label": ["a", "a"],
            "given_status": ["confident", "confident"],
            "given_probability": [0.9, 0.9],
        }
    )
    report = ev.confidence_report(results)
    assert report["confident_share"] == 1.0
    assert report["calibration_error"] == pytest.approx(0.4)
    assert report["accuracy_when_confident"] == 0.5
    assert report["accuracy_when_unsure"] is None


def test_weakest_classes_are_sorted_by_f1():
    results = pd.DataFrame(
        {
            "true_label": ["a", "a", "b", "b"],
            "given_label": ["a", "a", "a", "b"],
        }
    )
    table = ev.per_class_f1(results, "given_label")
    assert table["class"].tolist()[0] == "b"


def test_calibration_error_is_zero_when_confidence_matches_accuracy():
    confidence = pd.Series([0.7] * 1000).to_numpy()
    correct = pd.Series([1.0] * 700 + [0.0] * 300).to_numpy()
    assert ev.expected_calibration_error(confidence, correct) == pytest.approx(0.0, abs=1e-9)
    overconfident = pd.Series([0.95] * 1000).to_numpy()
    assert ev.expected_calibration_error(overconfident, correct) == pytest.approx(0.25)


def test_unified_outputs_write_lab_vs_field_report(classifier, manifest, tmp_path):
    results = ev.classify_photos(classifier, METADATA, manifest, LABELS, tmp_path)
    lab_metrics = ev.build_metrics(results, "v-test", "splits_all_38c.csv (split=test)")
    field_metrics = ev.build_metrics(results, "v-test", "field_benchmark_manifest.csv")
    unified = ev.build_unified_metrics(lab_metrics, field_metrics, "v-test")
    out = tmp_path / "unified"
    ev.write_unified_outputs(results, results, unified, out)
    saved = json.loads((out / "metrics.json").read_text())
    assert saved["model"] == "v-test"
    assert "lab" in saved and "field" in saved
    report = (out / "lab_vs_field_report.md").read_text()
    assert "# Lab vs. Field evaluation: v-test" in report
    assert "## Summary: Lab vs. Field" in report
    assert "## Per-crop comparison (crop given)" in report
    assert "## Lab (PlantVillage)" in report
    assert "## Field (New benchmark)" in report
    assert "Crop-check mismatch" in report
    assert len(pd.read_csv(out / "predictions_lab.csv")) == 2
    assert len(pd.read_csv(out / "predictions_field.csv")) == 2


def test_load_lab_manifest_filters_split_and_single_class_crops(tmp_path):
    csv_path = tmp_path / "splits.csv"
    pd.DataFrame(
        [
            {"path": "a.jpg", "crop": "Apple", "class_id": 0, "split": "test"},
            {"path": "b.jpg", "crop": "Apple", "class_id": 0, "split": "train"},
            {"path": "c.jpg", "crop": "Blueberry", "class_id": 4, "split": "test"},
        ]
    ).to_csv(csv_path, index=False)
    loaded = ev.load_lab_manifest(csv_path, LABELS)
    assert len(loaded) == 1
    assert loaded.iloc[0]["crop"] == "apple"
    assert loaded.iloc[0]["source"] == "plantvillage"


def test_wrong_crop_for_handles_unknown_crop():
    assert ev.wrong_crop_for("blueberry", ["apple", "corn"]) == "apple"

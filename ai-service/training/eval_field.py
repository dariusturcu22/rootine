"""Evaluate an ONNX model on Lab (PlantVillage) and Field test photos.

The photos run through the same code as POST /v1/predict: the production preprocessing
(app.api.predict.build_tensor) and the production Classifier (crop mask, temperature,
confidence threshold, crop check). So the offline numbers match what the service returns.

Every photo is classified three times:
  crop_given    the true crop is passed, like a parcel with a known crop (the normal case)
  crop_unknown  no crop is passed, all 38 classes compete
  wrong_crop    another crop is passed, to see whether crop_check says "mismatch"

Run from the ai-service folder, after preparing the field benchmark and downloading the model:
    python training/eval_field.py --label v0.3.1
    python training/eval_field.py --label v0.3.1 --field-only

Outputs go to models/plant-v1/outputs_benchmark_<label>/: metrics.json,
lab_vs_field_report.md, predictions_lab.csv and predictions_field.csv.
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE_DIR))
from app.api.predict import build_tensor  # noqa: E402
from app.config import Settings  # noqa: E402
from app.inference.classifier import (  # noqa: E402
    Classifier,
    Label,
    create_inference_session,
    load_labels,
    load_metadata,
)

DATASETS = AI_SERVICE_DIR / "training" / "datasets"
MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
TEST_MANIFEST = DATASETS / "field_benchmark_manifest.csv"
LAB_MANIFEST = DATASETS / "splits_all_38c.csv"
LAB_IMAGES_ROOT = DATASETS / "images"
MIN_CLASSES_FOR_DIAGNOSIS = 2
CONFUSIONS_PER_CROP = 3
WORST_CLASS_COUNT = 8
PERCENT = 100.0
DECIMALS = 4
BIN_COUNT = 15
LAB_TEST_SPLIT = "test"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("eval_field")


def load_production_classifier(
    model_file: Path, metadata_file: Path
) -> tuple[Classifier, dict[str, Any], list[Label]]:
    """The same objects the service builds at startup."""
    labels = load_labels(MODEL_DIR / "labels.csv")
    metadata = load_metadata(metadata_file)
    classifier = Classifier(create_inference_session(model_file), labels, metadata, Settings())
    return classifier, metadata, labels


def wrong_crop_for(crop: str, crops: list[str]) -> str:
    """Another crop, always the next one in the sorted list, so runs are repeatable."""
    if crop not in crops:
        return crops[0]
    return crops[(crops.index(crop) + 1) % len(crops)]


def diagnosable_crops(labels: list[Label]) -> list[str]:
    classes_per_crop = pd.Series([label.crop for label in labels]).value_counts()
    return sorted(classes_per_crop[classes_per_crop >= MIN_CLASSES_FOR_DIAGNOSIS].index)


def filter_source(manifest: pd.DataFrame, source: str | None) -> pd.DataFrame:
    """Keep only the photos of one source (None keeps all). Used for leave-one-source-out."""
    if source is None:
        return manifest
    kept = manifest[manifest["source"] == source].reset_index(drop=True)
    if kept.empty:
        raise SystemExit(f"no photos of source {source!r} in the manifest")
    return kept


def load_lab_manifest(
    manifest_path: Path, labels: list[Label], split: str = LAB_TEST_SPLIT
) -> pd.DataFrame:
    """Load PlantVillage split with canonical crop names, filtered to diagnosable crops."""
    manifest = pd.read_csv(manifest_path)
    if "split" in manifest.columns:
        manifest = manifest[manifest["split"] == split].copy()
    crop_of = {label.class_id: label.crop for label in labels}
    manifest["crop"] = manifest["class_id"].map(crop_of)
    allowed_crops = set(diagnosable_crops(labels))
    manifest = manifest[manifest["crop"].isin(allowed_crops)].copy()
    if "source" not in manifest.columns:
        manifest["source"] = "plantvillage"
    return manifest.reset_index(drop=True)


def classify_photos(
    classifier: Classifier,
    metadata: dict[str, Any],
    manifest: pd.DataFrame,
    labels: list[Label],
    images_root: Path = DATASETS,
) -> pd.DataFrame:
    """One row per photo with the answers of the three runs."""
    crops = diagnosable_crops(labels)
    name_of = {label.class_id: label.label for label in labels}
    rows = []
    for photo in manifest.itertuples():
        tensor = build_tensor((images_root / photo.path).read_bytes(), metadata)
        given = classifier.predict(tensor, photo.crop)
        unknown = classifier.predict(tensor, None)
        wrong_crop = wrong_crop_for(photo.crop, crops)
        wrong = classifier.predict(tensor, wrong_crop)
        rows.append(
            {
                "path": photo.path,
                "source": photo.source,
                "crop": photo.crop,
                "true_label": name_of[photo.class_id],
                "given_label": given.top_predictions[0].label,
                "given_probability": given.top_predictions[0].probability,
                "given_status": given.status,
                "given_crop_check": given.crop_check,
                "unknown_label": unknown.top_predictions[0].label,
                "unknown_crop": unknown.crop,
                "unknown_probability": unknown.top_predictions[0].probability,
                "unknown_status": unknown.status,
                "wrong_crop": wrong_crop,
                "wrong_crop_check": wrong.crop_check,
            }
        )
    return pd.DataFrame(rows)


def headline(truth: pd.Series, predicted: pd.Series) -> dict[str, float | int]:
    """Accuracy and macro F1. Macro F1 counts only classes that have test photos."""
    present = sorted(set(truth))
    return {
        "photos": len(truth),
        "accuracy": round(float(accuracy_score(truth, predicted)), DECIMALS),
        "macro_f1": round(
            float(f1_score(truth, predicted, labels=present, average="macro", zero_division=0)),
            DECIMALS,
        ),
    }


def top_confusions(truth: pd.Series, predicted: pd.Series) -> list[dict[str, Any]]:
    wrong = pd.DataFrame({"true": truth, "predicted": predicted})
    wrong = wrong[wrong["true"] != wrong["predicted"]]
    counts = wrong.value_counts().head(CONFUSIONS_PER_CROP)
    return [
        {"true": true, "predicted": predicted_label, "photos": int(photos)}
        for (true, predicted_label), photos in counts.items()
    ]


def per_group(results: pd.DataFrame, column: str, label_column: str) -> dict[str, Any]:
    """Headline numbers, crop_check mismatch rate and top confusions per group."""
    report = {}
    for value, group in results.groupby(column):
        entry = headline(group["true_label"], group[label_column])
        entry["support"] = entry["photos"]
        entry["crop_check_mismatch_rate"] = round(
            float((group["given_crop_check"] == "mismatch").mean()), DECIMALS
        )
        entry["wrong_crop_mismatch_rate"] = round(
            float((group["wrong_crop_check"] == "mismatch").mean()), DECIMALS
        )
        entry["top_confusions"] = top_confusions(group["true_label"], group[label_column])
        report[str(value)] = entry
    return report


def per_class_f1(results: pd.DataFrame, label_column: str) -> pd.DataFrame:
    present = sorted(set(results["true_label"]))
    scores = f1_score(
        results["true_label"], results[label_column], labels=present, average=None, zero_division=0
    )
    support = results["true_label"].value_counts()
    table = pd.DataFrame({"class": present, "f1": scores})
    table["photos"] = table["class"].map(support)
    return table.sort_values(["f1", "photos"]).reset_index(drop=True)


def expected_calibration_error(confidence: np.ndarray, correct: np.ndarray) -> float:
    """Weighted gap between how sure the model says it is and how often it is right."""
    edges = np.linspace(0.0, 1.0, BIN_COUNT + 1)
    bins = np.clip(np.digitize(confidence, edges[1:-1]), 0, BIN_COUNT - 1)
    error = 0.0
    for bin_index in range(BIN_COUNT):
        in_bin = bins == bin_index
        if in_bin.any():
            gap = abs(confidence[in_bin].mean() - correct[in_bin].mean())
            error += in_bin.mean() * gap
    return float(error)


def rate(mask: pd.Series) -> float | None:
    """Share of True values, or None when there are no photos at all."""
    return round(float(mask.mean()), DECIMALS) if len(mask) else None


def confidence_report(results: pd.DataFrame) -> dict[str, Any]:
    """How often the service says "confident", and how often it is right when it does."""
    correct = results["true_label"] == results["given_label"]
    confident = results["given_status"] == "confident"
    return {
        "calibration_error": round(
            expected_calibration_error(results["given_probability"].to_numpy(), correct.to_numpy()),
            DECIMALS,
        ),
        "confident_share": rate(confident),
        "accuracy_when_confident": rate(correct[confident]),
        "accuracy_when_unsure": rate(correct[~confident]),
    }


def build_metrics(results: pd.DataFrame, label: str, manifest_name: str) -> dict[str, Any]:
    crop_accuracy = float((results["unknown_crop"] == results["crop"]).mean())
    return {
        "model": label,
        "manifest": manifest_name,
        "photos": len(results),
        "crop_given": headline(results["true_label"], results["given_label"]),
        "crop_unknown": {
            **headline(results["true_label"], results["unknown_label"]),
            "crop_accuracy": round(crop_accuracy, DECIMALS),
        },
        "crop_check": {
            "false_alarm_rate": round(
                float((results["given_crop_check"] == "mismatch").mean()), DECIMALS
            ),
            "wrong_crop_detection_rate": round(
                float((results["wrong_crop_check"] == "mismatch").mean()), DECIMALS
            ),
        },
        "confidence": confidence_report(results),
        "per_crop_crop_given": per_group(results, "crop", "given_label"),
        "per_crop_crop_unknown": per_group(results, "crop", "unknown_label"),
        "per_source_crop_given": per_group(results, "source", "given_label"),
        "worst_classes_crop_given": per_class_f1(results, "given_label")
        .head(WORST_CLASS_COUNT)
        .round(DECIMALS)
        .to_dict(orient="records"),
    }


def build_unified_metrics(
    lab_metrics: dict[str, Any], field_metrics: dict[str, Any], label: str
) -> dict[str, Any]:
    """Combine Lab (PlantVillage) and Field metrics under one benchmark JSON."""
    return {
        "model": label,
        "lab": lab_metrics,
        "field": field_metrics,
    }


def percent(value: float) -> str:
    return f"{PERCENT * value:.1f} %"


def percent_or_dash(value: float | None) -> str:
    return "-" if value is None else percent(value)


def crop_table(given: dict[str, Any], unknown: dict[str, Any]) -> list[str]:
    lines = [
        "| Crop | Support | Accuracy (given) | Macro F1 (given) | "
        "Crop-check mismatch | Accuracy (unknown) |",
        "|---|---|---|---|---|---|",
    ]
    for crop, entry in given.items():
        support = entry.get("support", entry["photos"])
        mismatch = entry.get("crop_check_mismatch_rate")
        lines.append(
            f"| {crop} | {support} | {percent(entry['accuracy'])} | "
            f"{percent(entry['macro_f1'])} | {percent_or_dash(mismatch)} | "
            f"{percent(unknown[crop]['accuracy'])} |"
        )
    return lines


def confusion_lines(given: dict[str, Any]) -> list[str]:
    lines = []
    for crop, entry in given.items():
        pairs = ", ".join(
            f"{pair['true']} read as {pair['predicted']} ({pair['photos']})"
            for pair in entry["top_confusions"]
        )
        lines.append(f"- **{crop}:** {pairs or 'no errors'}")
    return lines


def render_domain_section(
    heading: str, metrics: dict[str, Any], *, include_sources: bool = True
) -> list[str]:
    given, unknown = metrics["crop_given"], metrics["crop_unknown"]
    check, confidence = metrics["crop_check"], metrics["confidence"]
    lines = [
        f"## {heading}",
        "",
        f"{metrics['photos']} photos from `{metrics['manifest']}`, classified like POST "
        "/v1/predict (production preprocessing and classifier).",
        "",
        "### Overall",
        "",
        "| Mode | Accuracy | Macro F1 |",
        "|---|---|---|",
        f"| Crop given | {percent(given['accuracy'])} | {percent(given['macro_f1'])} |",
        f"| Crop unknown (38 classes compete) | {percent(unknown['accuracy'])} | "
        f"{percent(unknown['macro_f1'])} |",
        "",
        f"With no crop given, the right crop was found in {percent(unknown['crop_accuracy'])}.",
        "",
        "### Crop check and confidence",
        "",
        f"- Right crop passed, `crop_check` said mismatch: {percent(check['false_alarm_rate'])} "
        "(false alarms).",
        f"- Wrong crop passed, `crop_check` said mismatch: "
        f"{percent(check['wrong_crop_detection_rate'])} (detected).",
        f"- Calibration error (crop given): {percent(confidence['calibration_error'])}. Lower is "
        "better; 0 means the stated confidence matches how often the model is right.",
        f"- Status `confident` for {percent(confidence['confident_share'])} of the photos. "
        f"Accuracy when confident: {percent_or_dash(confidence['accuracy_when_confident'])}.",
        "",
        "### Per crop",
        "",
        *crop_table(metrics["per_crop_crop_given"], metrics["per_crop_crop_unknown"]),
        "",
        "Most frequent errors per crop (crop given):",
        "",
        *confusion_lines(metrics["per_crop_crop_given"]),
        "",
    ]
    if include_sources:
        lines.extend(
            [
                "### Per source (crop given)",
                "",
                "| Source | Support | Accuracy | Macro F1 |",
                "|---|---|---|---|",
                *[
                    f"| {source} | {entry['photos']} | {percent(entry['accuracy'])} | "
                    f"{percent(entry['macro_f1'])} |"
                    for source, entry in metrics["per_source_crop_given"].items()
                ],
                "",
            ]
        )
    lines.extend(
        [
            "### Weakest classes (crop given)",
            "",
            "| Class | Support | F1 |",
            "|---|---|---|",
            *[
                f"| {row['class']} | {row['photos']} | {percent(row['f1'])} |"
                for row in metrics["worst_classes_crop_given"]
            ],
            "",
        ]
    )
    return lines


def render_report(metrics: dict[str, Any]) -> str:
    body = render_domain_section("Overall", metrics, include_sources=True)
    return "\n".join([f"# Field evaluation: {metrics['model']}", "", *body[2:]])


def lab_vs_field_gap_table(lab: dict[str, Any], field: dict[str, Any]) -> list[str]:
    lab_crops = lab["per_crop_crop_given"]
    field_crops = field["per_crop_crop_given"]
    crops = sorted(set(lab_crops) | set(field_crops))
    lines = [
        "| Crop | Lab Support | Lab Acc | Lab F1 | Field Support | Field Acc | Field F1 | "
        "Acc Gap (Field - Lab) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for crop in crops:
        lab_entry = lab_crops.get(crop)
        field_entry = field_crops.get(crop)
        lab_acc = percent(lab_entry["accuracy"]) if lab_entry else "-"
        lab_f1 = percent(lab_entry["macro_f1"]) if lab_entry else "-"
        lab_sup = str(lab_entry["photos"]) if lab_entry else "0"
        field_acc = percent(field_entry["accuracy"]) if field_entry else "-"
        field_f1 = percent(field_entry["macro_f1"]) if field_entry else "-"
        field_sup = str(field_entry["photos"]) if field_entry else "0"
        if lab_entry and field_entry:
            gap = f"{PERCENT * (field_entry['accuracy'] - lab_entry['accuracy']):+.1f} pp"
        else:
            gap = "-"
        lines.append(
            f"| {crop} | {lab_sup} | {lab_acc} | {lab_f1} | "
            f"{field_sup} | {field_acc} | {field_f1} | {gap} |"
        )
    return lines


def render_lab_vs_field_report(unified: dict[str, Any]) -> str:
    lab = unified["lab"]
    field = unified["field"]
    lines = [
        f"# Lab vs. Field evaluation: {unified['model']}",
        "",
        "Unified benchmark comparing **Lab (PlantVillage test split)** against "
        "**Field (new unseen field sources)** through the production `POST /v1/predict` pipeline.",
        "",
        "## Summary: Lab vs. Field",
        "",
        "| Metric | Lab (PlantVillage) | Field (New set) |",
        "|---|---|---|",
        f"| Support (photos) | {lab['photos']} | {field['photos']} |",
        f"| Accuracy (crop given) | {percent(lab['crop_given']['accuracy'])} | "
        f"{percent(field['crop_given']['accuracy'])} |",
        f"| Macro F1 (crop given) | {percent(lab['crop_given']['macro_f1'])} | "
        f"{percent(field['crop_given']['macro_f1'])} |",
        f"| Accuracy (crop unknown) | {percent(lab['crop_unknown']['accuracy'])} | "
        f"{percent(field['crop_unknown']['accuracy'])} |",
        f"| Macro F1 (crop unknown) | {percent(lab['crop_unknown']['macro_f1'])} | "
        f"{percent(field['crop_unknown']['macro_f1'])} |",
        f"| Crop accuracy (unknown) | {percent(lab['crop_unknown']['crop_accuracy'])} | "
        f"{percent(field['crop_unknown']['crop_accuracy'])} |",
        f"| Crop-check mismatch rate (false alarm) | "
        f"{percent(lab['crop_check']['false_alarm_rate'])} | "
        f"{percent(field['crop_check']['false_alarm_rate'])} |",
        f"| Wrong-crop detection rate | "
        f"{percent(lab['crop_check']['wrong_crop_detection_rate'])} | "
        f"{percent(field['crop_check']['wrong_crop_detection_rate'])} |",
        f"| Calibration error (ECE) | {percent(lab['confidence']['calibration_error'])} | "
        f"{percent(field['confidence']['calibration_error'])} |",
        "",
        "## Per-crop comparison (crop given)",
        "",
        *lab_vs_field_gap_table(lab, field),
        "",
        *render_domain_section("Lab (PlantVillage)", lab, include_sources=False),
        *render_domain_section("Field (New benchmark)", field, include_sources=True),
    ]
    return "\n".join(lines)


def write_outputs(results: pd.DataFrame, metrics: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    (output_dir / "per_crop_report.md").write_text(render_report(metrics), encoding="utf-8")
    results.to_csv(output_dir / "predictions.csv", index=False)


def write_unified_outputs(
    lab_results: pd.DataFrame,
    field_results: pd.DataFrame,
    unified_metrics: dict[str, Any],
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "metrics.json").write_text(
        json.dumps(unified_metrics, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "lab_vs_field_report.md").write_text(
        render_lab_vs_field_report(unified_metrics), encoding="utf-8"
    )
    lab_results.to_csv(output_dir / "predictions_lab.csv", index=False)
    field_results.to_csv(output_dir / "predictions_field.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--label", required=True, help="model name for the outputs, e.g. v0.3.1")
    parser.add_argument("--model-file", type=Path, default=MODEL_DIR / "model.onnx")
    parser.add_argument("--metadata", type=Path, default=MODEL_DIR / "metadata.json")
    parser.add_argument("--manifest", type=Path, default=TEST_MANIFEST)
    parser.add_argument("--lab-manifest", type=Path, default=LAB_MANIFEST)
    parser.add_argument("--lab-root", type=Path, default=LAB_IMAGES_ROOT)
    parser.add_argument("--field-root", type=Path, default=DATASETS)
    parser.add_argument("--field-only", action="store_true", help="skip Lab evaluation")
    parser.add_argument("--source", default=None, help="only field photos of this source")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()

    classifier, metadata, labels = load_production_classifier(args.model_file, args.metadata)
    field_manifest = filter_source(pd.read_csv(args.manifest), args.source)
    log.info("evaluating %s on %d field photos", args.label, len(field_manifest))
    field_results = classify_photos(classifier, metadata, field_manifest, labels, args.field_root)
    field_metrics = build_metrics(field_results, args.label, args.manifest.name)
    suffix = f"_{args.source}" if args.source else ""

    if args.field_only:
        output_dir = args.output_dir or MODEL_DIR / f"outputs_field_{args.label}{suffix}"
        write_outputs(field_results, field_metrics, output_dir)
        log.info("wrote %s\n\n%s", output_dir, render_report(field_metrics))
        return

    lab_manifest = load_lab_manifest(args.lab_manifest, labels)
    log.info("evaluating %s on %d lab photos", args.label, len(lab_manifest))
    lab_results = classify_photos(classifier, metadata, lab_manifest, labels, args.lab_root)
    lab_metrics = build_metrics(
        lab_results, args.label, f"{args.lab_manifest.name} (split={LAB_TEST_SPLIT})"
    )
    unified = build_unified_metrics(lab_metrics, field_metrics, args.label)
    output_dir = args.output_dir or MODEL_DIR / f"outputs_benchmark_{args.label}{suffix}"
    write_unified_outputs(lab_results, field_results, unified, output_dir)
    log.info("wrote %s\n\n%s", output_dir, render_lab_vs_field_report(unified))


if __name__ == "__main__":
    main()

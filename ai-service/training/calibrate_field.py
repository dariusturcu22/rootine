"""Choose temperature and thresholds for a model from field_train photos (ML-22).

Three numbers decide how the service speaks to a farmer, and a lab-trained model gets all of them
wrong in the field (see eval_field.py): too sure of itself, and too quick to say "this is not
your crop". This script fits them on field_train, never on field_test:

  temperature           makes the probabilities honest (lower NLL, lower calibration error)
  crop_match_threshold  the share of probability the right crop needs to be called a match
  confidence_threshold  below this the answer is "unsure"

The fit uses --fit-folds and the report uses --report-folds, two different groups of
cross-validation folds, so the report is not measured on the photos the numbers were fitted on.
A model that was fine-tuned on field photos must be calibrated on photos it did not train on:
after finetune.py --val-fold 0, use --fit-folds 0.

It also writes metadata_calibrated.json. Evaluate it on field_test with
    python training/eval_field.py --label <name> --metadata <that file> --model-file ...
to see the calibration error and the crop check on photos that were never used.

Run from the ai-service folder:
    python training/calibrate_field.py --label v0.3.0 --model-file path/to/model.onnx
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_SERVICE_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_field import (  # noqa: E402
    diagnosable_crops,
    expected_calibration_error,
    wrong_crop_for,
)

from app.api.predict import build_tensor  # noqa: E402
from app.inference.classifier import (  # noqa: E402
    create_inference_session,
    load_labels,
    load_metadata,
)

DATASETS = AI_SERVICE_DIR / "training" / "datasets"
MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
FIELD_TRAIN_MANIFEST = DATASETS / "field_train_manifest.csv"
LOG_TEMPERATURE_RANGE = (-2.0, 3.0)
THRESHOLD_GRID = np.round(np.arange(0.05, 1.0, 0.01), 2)
MIN_COVERAGE = 0.2
MASKED_OUT = -1e9
DECIMALS = 4

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("calibrate_field")


def softmax_rows(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=1, keepdims=True)
    exponentials = np.exp(shifted)
    return exponentials / exponentials.sum(axis=1, keepdims=True)


def crop_mask(row_crops: list[str], class_crops: list[str]) -> np.ndarray:
    """True where the class belongs to the photo's crop. Shape (photos, classes)."""
    return np.asarray(row_crops)[:, None] == np.asarray(class_crops)[None, :]


def masked_probabilities(logits: np.ndarray, allowed: np.ndarray, temperature: float) -> np.ndarray:
    """Probabilities among the classes of the crop, like POST /v1/predict with a crop."""
    return softmax_rows(np.where(allowed, logits / temperature, MASKED_OUT))


def negative_log_likelihood(
    logits: np.ndarray, allowed: np.ndarray, truth: np.ndarray, temperature: float
) -> float:
    probabilities = masked_probabilities(logits, allowed, temperature)
    chosen = probabilities[np.arange(len(truth)), truth]
    return float(-np.log(np.clip(chosen, 1e-12, 1.0)).mean())


def fit_temperature(logits: np.ndarray, allowed: np.ndarray, truth: np.ndarray) -> float:
    """The temperature with the lowest NLL on these photos."""
    result = minimize_scalar(
        lambda log_temperature: negative_log_likelihood(
            logits, allowed, truth, float(np.exp(log_temperature))
        ),
        bounds=LOG_TEMPERATURE_RANGE,
        method="bounded",
    )
    return float(np.exp(result.x))


def crop_masses(logits: np.ndarray, allowed: np.ndarray, temperature: float) -> np.ndarray:
    """Share of the probability (over all 38 classes) that sits in the given crop."""
    return (softmax_rows(logits / temperature) * allowed).sum(axis=1)


def best_crop_threshold(right_masses: np.ndarray, wrong_masses: np.ndarray) -> dict[str, float]:
    """The threshold that detects most wrong crops for the fewest false alarms (Youden's J).

    A photo is called "mismatch" when its crop mass is below the threshold.
    """
    best = {"threshold": 0.5, "detected": 0.0, "false_alarms": 1.0, "score": -1.0}
    for threshold in THRESHOLD_GRID:
        detected = float((wrong_masses < threshold).mean())
        false_alarms = float((right_masses < threshold).mean())
        if detected - false_alarms > best["score"]:
            best = {
                "threshold": float(threshold),
                "detected": detected,
                "false_alarms": false_alarms,
                "score": detected - false_alarms,
            }
    return best


def confidence_table(confidence: np.ndarray, correct: np.ndarray) -> list[dict[str, float]]:
    """For each threshold: the share of photos answered "confident" and how often they are right."""
    rows = []
    for threshold in THRESHOLD_GRID:
        answered = confidence >= threshold
        if answered.any():
            rows.append(
                {
                    "threshold": float(threshold),
                    "coverage": float(answered.mean()),
                    "accuracy": float(correct[answered].mean()),
                }
            )
    return rows


def pick_confidence_threshold(
    table: list[dict[str, float]], target_accuracy: float
) -> float | None:
    """The lowest threshold that reaches the target accuracy and still answers enough photos."""
    for row in table:
        if row["accuracy"] >= target_accuracy and row["coverage"] >= MIN_COVERAGE:
            return row["threshold"]
    return None


def photo_logits(manifest: pd.DataFrame, model_file: Path, metadata: dict[str, Any]) -> np.ndarray:
    session = create_inference_session(model_file)
    input_name = session.get_inputs()[0].name
    logits = []
    for path in manifest["path"]:
        tensor = build_tensor((DATASETS / path).read_bytes(), metadata)
        logits.append(np.asarray(session.run(None, {input_name: tensor})[0][0], dtype=np.float64))
    return np.stack(logits)


def summarize(
    logits: np.ndarray,
    manifest: pd.DataFrame,
    class_crops: list[str],
    crops: list[str],
    temperature: float,
) -> dict[str, float]:
    """Numbers on one set of photos at one temperature."""
    allowed = crop_mask(manifest["crop"].tolist(), class_crops)
    probabilities = masked_probabilities(logits, allowed, temperature)
    truth = manifest["class_id"].to_numpy()
    correct = (probabilities.argmax(axis=1) == truth).astype(float)
    wrong = [wrong_crop_for(crop, crops) for crop in manifest["crop"]]
    return {
        "accuracy": round(float(correct.mean()), DECIMALS),
        "nll": round(negative_log_likelihood(logits, allowed, truth, temperature), DECIMALS),
        "ece": round(expected_calibration_error(probabilities.max(axis=1), correct), DECIMALS),
        "mean_confidence": round(float(probabilities.max(axis=1).mean()), DECIMALS),
        "right_crop_mass": round(float(crop_masses(logits, allowed, temperature).mean()), DECIMALS),
        "wrong_crop_mass": round(
            float(crop_masses(logits, crop_mask(wrong, class_crops), temperature).mean()),
            DECIMALS,
        ),
    }


def calibrate(
    logits: np.ndarray,
    manifest: pd.DataFrame,
    class_crops: list[str],
    crops: list[str],
    fit_folds: list[int],
    report_folds: list[int],
    target_accuracy: float,
) -> dict[str, Any]:
    """Fit on the photos of fit_folds, report on the photos of report_folds.

    Fit on folds the model did not train on. For a model fine-tuned with --val-fold 0,
    that is fold 0 only. For a model that never saw field photos, any folds will do.
    """
    fit = manifest["fold"].isin(fit_folds).to_numpy()
    held = manifest["fold"].isin(report_folds).to_numpy()
    fit_manifest, held_manifest = manifest[fit], manifest[held]
    fit_logits, held_logits = logits[fit], logits[held]
    allowed = crop_mask(fit_manifest["crop"].tolist(), class_crops)
    temperature = fit_temperature(fit_logits, allowed, fit_manifest["class_id"].to_numpy())
    wrong = [wrong_crop_for(crop, crops) for crop in fit_manifest["crop"]]
    crop_choice = best_crop_threshold(
        crop_masses(fit_logits, allowed, temperature),
        crop_masses(fit_logits, crop_mask(wrong, class_crops), temperature),
    )
    probabilities = masked_probabilities(fit_logits, allowed, temperature)
    correct = (probabilities.argmax(axis=1) == fit_manifest["class_id"].to_numpy()).astype(float)
    table = confidence_table(probabilities.max(axis=1), correct)
    return {
        "temperature": round(temperature, DECIMALS),
        "crop_match_threshold": crop_choice["threshold"],
        "confidence_threshold": pick_confidence_threshold(table, target_accuracy),
        "fit_photos": len(fit_manifest),
        "held_out_photos": len(held_manifest),
        "crop_check_on_fit_photos": {
            "wrong_crops_detected": round(crop_choice["detected"], DECIMALS),
            "false_alarms": round(crop_choice["false_alarms"], DECIMALS),
        },
        "held_out_before": summarize(held_logits, held_manifest, class_crops, crops, 1.0),
        "held_out_after": summarize(held_logits, held_manifest, class_crops, crops, temperature),
    }


def calibrated_metadata(metadata: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """A copy of metadata.json with the fitted numbers, ready for eval_field.py --metadata."""
    updated = {
        **metadata,
        "temperature": result["temperature"],
        "crop_match_threshold": result["crop_match_threshold"],
    }
    if result["confidence_threshold"] is not None:
        updated["confidence_threshold"] = result["confidence_threshold"]
    return updated


def parse_folds(text: str) -> list[int]:
    return [int(part) for part in text.split(",")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--label", required=True)
    parser.add_argument("--model-file", type=Path, default=MODEL_DIR / "model.onnx")
    parser.add_argument("--metadata", type=Path, default=MODEL_DIR / "metadata.json")
    parser.add_argument("--manifest", type=Path, default=FIELD_TRAIN_MANIFEST)
    parser.add_argument("--fit-folds", type=parse_folds, default=[1, 2, 3, 4])
    parser.add_argument("--report-folds", type=parse_folds, default=[0])
    parser.add_argument("--target-accuracy", type=float, default=0.8)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()

    labels = sorted(load_labels(MODEL_DIR / "labels.csv"), key=lambda label: label.class_id)
    class_crops = [label.crop for label in labels]
    manifest = pd.read_csv(args.manifest)
    metadata = load_metadata(args.metadata)
    logits = photo_logits(manifest, args.model_file, metadata)
    result = calibrate(
        logits,
        manifest,
        class_crops,
        diagnosable_crops(labels),
        args.fit_folds,
        args.report_folds,
        args.target_accuracy,
    )
    result["model"] = args.label
    output_dir = args.output_dir or MODEL_DIR / f"outputs_calibration_{args.label}"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "calibration.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8")
    (output_dir / "metadata_calibrated.json").write_text(
        json.dumps(calibrated_metadata(metadata, result), indent=2) + "\n", "utf-8"
    )
    log.info("%s", json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

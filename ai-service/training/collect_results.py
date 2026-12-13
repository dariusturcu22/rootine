"""Gather the ML-29 runs into one results file that the report and its charts are built from.

The run folders are not in Git (they hold models and checkpoints); the results file is.

Run from the ai-service folder:
    python training/collect_results.py
"""

import argparse
import json
import logging
from dataclasses import dataclass
from pathlib import Path

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
RUNS = AI_SERVICE_DIR / "training" / "datasets" / "runs"
MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
REPORTS = MODEL_DIR / "outputs_ml29"
# The current model was trained before these runs; its training report is already in Git.
CURRENT_KEY = "v0.3.1-224"
CURRENT_TRAINING = MODEL_DIR / "outputs_38c_finetuned" / "metrics.json"

IMAGENET_1K = "ImageNet-1k"
IMAGENET_21K = "ImageNet-21k"
IMAGENET_22K = "ImageNet-22k"
PLANT_CLEF = "PlantCLEF 2024 (DINOv2)"


@dataclass(frozen=True)
class Candidate:
    key: str
    model: str
    size: int
    weights: str
    round: str
    machine: str
    folder: str


def candidate(key: str, model: str, size: int, weights: str, place: tuple[str, str]) -> Candidate:
    machine, folder = place
    round_name = "current" if key == CURRENT_KEY else ("1" if folder.startswith("ml29") else "2")
    return Candidate(key, model, size, weights, round_name, machine, folder)


SMALL = "MobileNetV3-Large"
EFFICIENT = "EfficientNetV2-S"
CONVNEXT_TINY = "ConvNeXt-Tiny"
CANDIDATES = (
    candidate(CURRENT_KEY, SMALL, 224, IMAGENET_1K, ("Mac", "ml29/v0.3.1")),
    candidate("mobilenet-288-r1", SMALL, 288, IMAGENET_1K, ("Mac", "ml29/mobilenet_v3_large-288")),
    candidate("effv2s-224-r1", EFFICIENT, 224, IMAGENET_1K, ("Mac", "ml29/efficientnet_v2_s-224")),
    candidate("effv2s-288-r1", EFFICIENT, 288, IMAGENET_1K, ("Mac", "ml29/efficientnet_v2_s-288")),
    candidate(
        "convnext-224-r1", CONVNEXT_TINY, 224, IMAGENET_1K, ("Mac", "ml29/convnext_tiny-224")
    ),
    candidate(
        "convnext-288-r1", CONVNEXT_TINY, 288, IMAGENET_1K, ("Mac", "ml29/convnext_tiny-288")
    ),
    candidate("mobilenet-384", SMALL, 384, IMAGENET_21K, ("Mac", "round2/mobilenet-384")),
    candidate("effv2s-288", EFFICIENT, 288, IMAGENET_21K, ("Mac", "round2/effv2s-288")),
    candidate("effv2s-384", EFFICIENT, 384, IMAGENET_21K, ("Mac", "round2/effv2s-384")),
    candidate("effv2s-1k-384", EFFICIENT, 384, IMAGENET_1K, ("Mac", "round2/effv2s-1k-384")),
    candidate(
        "effv2m-384", "EfficientNetV2-M", 384, IMAGENET_21K, ("Kaggle", "kaggle/card0/effv2m-384")
    ),
    candidate(
        "convnext-384", CONVNEXT_TINY, 384, IMAGENET_22K, ("Kaggle", "kaggle/card0/convnext-384")
    ),
    candidate(
        "convnext-small-384",
        "ConvNeXt-Small",
        384,
        IMAGENET_22K,
        ("Colab", "colab/results/card0/convnext-small-384"),
    ),
    candidate(
        "plant-dino-392",
        "DINOv2 ViT-B",
        392,
        PLANT_CLEF,
        ("Kaggle", "kaggle/card1/plant-dino-392"),
    ),
)

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("collect_results")


def read_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def scores(folder: Path, name: str) -> dict | None:
    """Field or lab test scores of one run, or None when that test never finished."""
    report = read_json(folder / name / "metrics.json")
    if report is None:
        return None
    result = {
        "photos": report["photos"],
        "accuracy": report["crop_given"]["accuracy"],
        "macro_f1": report["crop_given"]["macro_f1"],
        "crop_unknown_accuracy": report["crop_unknown"]["accuracy"],
        "calibration_error": report["confidence"]["calibration_error"],
        "wrong_crop_detected": report["crop_check"]["wrong_crop_detection_rate"],
    }
    per_crop = report["per_crop_crop_given"]
    result["per_crop_accuracy"] = {crop: values["accuracy"] for crop, values in per_crop.items()}
    return result


def speed(reports: Path, key: str) -> dict | None:
    """Size, time and memory, measured on the Mac with one CPU thread and with the default."""
    one = read_json(reports / "benchmarks" / "one-thread" / f"{key}.json")
    every = read_json(reports / "benchmarks" / f"{key}.json")
    if one is None or every is None:
        return None
    return {
        "model_mb": one["model_mb"],
        "one_thread_ms": one["with_preprocessing"]["p50_ms"],
        "all_threads_ms": every["with_preprocessing"]["p50_ms"],
        "peak_memory_mb": one["peak_memory_mb"],
    }


def collect(item: Candidate, runs: Path, reports: Path) -> dict | None:
    folder = runs / item.folder
    field = scores(folder, "field")
    if field is None:
        return None
    report = CURRENT_TRAINING if item.key == CURRENT_KEY else folder / "metrics.json"
    training = read_json(report) or {}
    best = training.get("best") or {}
    validation = best.get("field_crop_given", {}).get("macro_f1")
    return {
        "key": item.key,
        "model": item.model,
        "size": item.size,
        "weights": item.weights,
        "round": item.round,
        "machine": item.machine,
        "validation_macro_f1": validation,
        "best_epoch": training.get("best_epoch"),
        "field": field,
        "lab": scores(folder, "lab"),
        "speed": speed(reports, item.key),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=Path, default=RUNS)
    parser.add_argument("--reports", type=Path, default=REPORTS)
    args = parser.parse_args()
    results = []
    for item in CANDIDATES:
        result = collect(item, args.runs, args.reports)
        if result is None:
            log.info("no field test for %s yet", item.key)
            continue
        results.append(result)
    path = args.reports / "results.json"
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    log.info("%d models in %s", len(results), path)


if __name__ == "__main__":
    main()

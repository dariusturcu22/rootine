"""Train, fine-tune, test and time every candidate backbone, then write one comparison (ML-29).

Every candidate goes through the same steps: base training on PlantVillage, fine-tuning on the
field photos (validated on fold 0 of field_train), calibration, test on field_test and on a
sample of the PlantVillage test split, and a one-thread CPU benchmark. MobileNetV3-Large at a
larger size starts from the released v0.3.0 weights, so it needs no new base training.

A step whose result file exists is skipped, so after a stop the same command continues.

Run from the ai-service folder, after fetch_images.py and with the field photos in place:
    python training/compare_backbones.py --smoke    # a few minutes, checks every step
    python training/compare_backbones.py            # the real run, many hours
"""

import argparse
import json
import logging
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

TRAINING_DIR = Path(__file__).resolve().parent
AI_SERVICE_DIR = TRAINING_DIR.parent
DATASETS = TRAINING_DIR / "datasets"
MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
START_WEIGHTS = DATASETS / "weights" / "v0.3.0" / "best.pt"
RELEASED = "v0.3.1"
RELEASED_TRAINING = MODEL_DIR / "outputs_38c_finetuned" / "metrics.json"
BASE_SIZE = 224
BASE_EPOCHS = 5
BACKBONE_LR = "3e-4"
LAB_SAMPLE = 2000
SMOKE_LAB_SAMPLE = 100
SEED = 42
PERCENT = 100.0

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("compare_backbones")


@dataclass(frozen=True)
class Variant:
    architecture: str
    size: int
    base_training: bool = True

    @property
    def name(self) -> str:
        return f"{self.architecture}-{self.size}"


VARIANTS = (
    Variant("mobilenet_v3_large", 288, base_training=False),
    Variant("efficientnet_v2_s", 224),
    Variant("efficientnet_v2_s", 288),
    Variant("convnext_tiny", 224),
    Variant("convnext_tiny", 288),
)


def base_arguments(variant: Variant, folder: Path, smoke: bool) -> list[str]:
    arguments = ["--arch", variant.architecture, "--img-size", str(BASE_SIZE), "--field-aug"]
    arguments += ["--expected-classes", "38", "--num-workers", "2", "--output-dir", str(folder)]
    if smoke:
        return [*arguments, "--epochs", "1", "--freeze-epochs", "0", "--max-per-class", "6"]
    return [*arguments, "--epochs", str(BASE_EPOCHS), "--freeze-epochs", "1"]


def finetune_arguments(variant: Variant, weights: Path, folder: Path, smoke: bool) -> list[str]:
    arguments = ["--init-weights", str(weights), "--val-fold", "0", "--name", variant.name]
    arguments += ["--img-size", str(variant.size), "--backbone-lr", BACKBONE_LR]
    arguments += ["--num-workers", "2", "--output-dir", str(folder)]
    if smoke:
        arguments += ["--epochs", "1", "--samples-per-epoch", "320", "--lab-val-samples", "200"]
    return arguments


def lab_manifest(
    splits: pd.DataFrame, crop_of: dict[int, str], crops: list[str], sample: int
) -> pd.DataFrame:
    """A sample of the PlantVillage test split, in the columns eval_field.py reads.

    The crop comes from labels.csv: PlantVillage spells some crops in its own way.
    """
    splits = splits.assign(crop=splits["class_id"].map(crop_of))
    test = splits[(splits["split"] == "test") & splits["crop"].isin(crops)]
    test = test.sample(min(sample, len(test)), random_state=SEED)
    return pd.DataFrame(
        {
            "path": "images/" + test["path"],
            "source": "plantvillage",
            "crop": test["crop"],
            "class_id": test["class_id"],
        }
    )


def run(script: str, arguments: list[str], result: Path) -> None:
    """Run one training script, unless its result is already there."""
    if result.is_file():
        log.info("skip %s, %s exists", script, result.name)
        return
    log.info("== %s %s", script, " ".join(arguments))
    command = [sys.executable, str(TRAINING_DIR / script), *arguments]
    subprocess.run(command, check=True, cwd=AI_SERVICE_DIR)


def write_metadata(variant: Variant, folder: Path) -> Path:
    metadata = json.loads((MODEL_DIR / "metadata.json").read_text(encoding="utf-8"))
    metadata.update(architecture=variant.architecture, input_size=variant.size, temperature=1.0)
    path = folder / "metadata.json"
    path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return path


def measure(name: str, model: Path, metadata: Path, folder: Path, manifest: Path) -> None:
    """Test on field and lab photos and time the model."""
    shared = ["--model-file", str(model), "--metadata", str(metadata), "--label", name]
    field, lab = folder / "field", folder / "lab"
    run("eval_field.py", [*shared, "--output-dir", str(field)], field / "metrics.json")
    on_lab = [*shared, "--manifest", str(manifest), "--output-dir", str(lab)]
    run("eval_field.py", on_lab, lab / "metrics.json")
    size = json.loads(metadata.read_text(encoding="utf-8"))["input_size"]
    timing = ["--model-file", str(model), "--input-size", str(size), "--threads", "1"]
    result = folder / "benchmark.json"
    run("benchmark.py", [*timing, "--output", str(result)], result)


def run_variant(variant: Variant, results: Path, manifest: Path, smoke: bool) -> None:
    weights = START_WEIGHTS
    if variant.base_training:
        base = results / f"{variant.architecture}-base"
        run("train.py", base_arguments(variant, base, smoke), base / "onnx_check.json")
        weights = base / "best.pt"
    folder = results / variant.name
    run("finetune.py", finetune_arguments(variant, weights, folder, smoke), folder / "metrics.json")
    model = folder / "model.onnx"
    calibration = folder / "calibration"
    arguments = ["--label", variant.name, "--model-file", str(model)]
    arguments += ["--metadata", str(write_metadata(variant, folder))]
    calibrated = calibration / "metadata_calibrated.json"
    run("calibrate_field.py", [*arguments, "--output-dir", str(calibration)], calibrated)
    measure(variant.name, model, calibrated, folder, manifest)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def table_row(name: str, validation: float | None, folder: Path) -> str:
    field = read_json(folder / "field" / "metrics.json")
    lab = read_json(folder / "lab" / "metrics.json")
    timing = read_json(folder / "benchmark.json")
    chosen_on = "-" if validation is None else f"{validation * PERCENT:.1f} %"
    cells = [
        name,
        chosen_on,
        f"{field['crop_given']['accuracy'] * PERCENT:.1f} %",
        f"{field['crop_given']['macro_f1'] * PERCENT:.1f} %",
        f"{lab['crop_given']['macro_f1'] * PERCENT:.1f} %",
        f"{field['crop_check']['wrong_crop_detection_rate'] * PERCENT:.1f} %",
        f"{timing['model_mb']:.0f} MB",
        f"{timing['with_preprocessing']['p50_ms']:.0f} ms",
        f"{timing['peak_memory_mb']:.0f} MB",
    ]
    return "| " + " | ".join(cells) + " |"


def crop_table(folders: dict[str, Path]) -> list[str]:
    """Accuracy per crop, lab / field, one column per model."""
    reports = {
        name: [read_json(folder / kind / "metrics.json") for kind in ("lab", "field")]
        for name, folder in folders.items()
    }
    lines = ["| Crop | " + " | ".join(folders) + " |", "|---" * (len(folders) + 1) + "|"]
    crops = sorted({crop for lab, _ in reports.values() for crop in lab["per_crop_crop_given"]})
    for crop in crops:
        cells = []
        for pair in reports.values():
            values = [report["per_crop_crop_given"].get(crop) for report in pair]
            cells.append(" / ".join(f"{v['accuracy'] * PERCENT:.0f}" if v else "-" for v in values))
        lines.append(f"| {crop} | " + " | ".join(cells) + " |")
    return lines


def summary(results: Path) -> str:
    """One page with every model that has all its results."""
    folders = {RELEASED: results / RELEASED}
    folders.update({variant.name: results / variant.name for variant in VARIANTS})
    done = {name: path for name, path in folders.items() if (path / "benchmark.json").is_file()}
    lines = [
        "# Backbone comparison (ML-29)",
        "",
        "Field numbers are on field_test, crop given. Models are chosen on the validation column.",
        "Time is one photo of 3024x4032 with preprocessing, one CPU thread, on the training Mac.",
        f"{RELEASED} had 12 base epochs, the new backbones {BASE_EPOCHS}.",
        "",
        "| Model | Validation field F1 | Field accuracy | Field macro F1 | Lab macro F1 "
        "| Wrong crop detected | Size | Time | Memory |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, folder in done.items():
        metrics = RELEASED_TRAINING if name == RELEASED else folder / "metrics.json"
        validation = None
        if metrics.is_file():
            validation = read_json(metrics)["best"]["field_crop_given"]["macro_f1"]
        lines.append(table_row(name, validation, folder))
    lines += ["", "## Accuracy per crop (lab / field, percent)", "", *crop_table(done)]
    return "\n".join(lines) + "\n"


def prepare_lab_manifest(results: Path, smoke: bool) -> Path:
    splits = pd.read_csv(DATASETS / "splits_all_38c.csv")
    crops = json.loads((MODEL_DIR / "crops.json").read_text(encoding="utf-8"))["crops"]
    enabled = [name for name, crop in crops.items() if crop["enabled"]]
    labels = pd.read_csv(MODEL_DIR / "labels.csv")
    crop_of = dict(zip(labels["class_id"], labels["crop"], strict=True))
    sample = SMOKE_LAB_SAMPLE if smoke else LAB_SAMPLE
    path = results / "lab_test_sample.csv"
    lab_manifest(splits, crop_of, enabled, sample).to_csv(path, index=False)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=Path, default=DATASETS / "runs" / "ml29")
    parser.add_argument("--report", type=Path, default=MODEL_DIR / "outputs_ml29")
    parser.add_argument("--only", nargs="*", default=None, help="variant names")
    parser.add_argument("--smoke", action="store_true", help="tiny runs that only check the steps")
    args = parser.parse_args()
    if args.smoke:
        args.results = args.results.with_name(args.results.name + "_smoke")
        args.report = args.results
    args.results.mkdir(parents=True, exist_ok=True)

    manifest = prepare_lab_manifest(args.results, args.smoke)
    released = args.results / RELEASED
    released.mkdir(exist_ok=True)
    measure(RELEASED, MODEL_DIR / "model.onnx", MODEL_DIR / "metadata.json", released, manifest)
    failed = []
    for variant in VARIANTS:
        if args.only is not None and variant.name not in args.only:
            continue
        try:
            run_variant(variant, args.results, manifest, args.smoke)
        except subprocess.CalledProcessError:
            log.exception("%s failed, going on with the next one", variant.name)
            failed.append(variant.name)
        args.report.mkdir(parents=True, exist_ok=True)
        (args.report / "comparison.md").write_text(summary(args.results), encoding="utf-8")
    if failed:
        raise SystemExit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()

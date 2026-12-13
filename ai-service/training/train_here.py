"""Run one machine's share of the second backbone comparison (ML-29).

Every candidate gets the same plan: 6 base epochs on PlantVillage at 224, then up to 16
fine-tuning epochs on the field photos at its own size (patience 4), calibration and the tests
on field and lab photos. --max-hours splits the time left between the jobs left, and training
stops between epochs. A finished step is skipped, so the same command continues after a stop.

Run from the ai-service folder:
    python training/train_here.py --jobs effv2s-384 convnext-384 --max-hours 9
"""

import argparse
import logging
import subprocess
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import torch
from compare_backbones import (
    AI_SERVICE_DIR,
    BACKBONE_LR,
    DATASETS,
    MODEL_DIR,
    Variant,
    prepare_lab_manifest,
    run,
    write_metadata,
)

BASE_SIZE = 224
BASE_EPOCHS = "6"
FINETUNE_EPOCHS = "16"
PATIENCE = "4"


@dataclass(frozen=True)
class Job:
    variant: Variant
    base_lr: str = "1e-3"
    backbone_lr: str = BACKBONE_LR
    freeze_epochs: str = "1"


def timm_job(name: str, size: int, **recipe: str) -> Job:
    return Job(Variant(f"timm:{name}", size), **recipe)


# ConvNeXt and the plant DINOv2 get smaller learning rates, as their weights are easy to break.
GENTLE = {"base_lr": "3e-4", "backbone_lr": "1e-4"}
PLANT_DINO = "hf_hub:PlantNet/vit_base_patch14_reg4_dinov2_lvd142m.pc24_all"
JOBS = {
    "mobilenet-384": timm_job("mobilenetv3_large_100.miil_in21k_ft_in1k", 384),
    "effv2s-288": timm_job("tf_efficientnetv2_s.in21k_ft_in1k", 288),
    "effv2s-384": timm_job("tf_efficientnetv2_s.in21k_ft_in1k", 384),
    "effv2m-384": timm_job("tf_efficientnetv2_m.in21k_ft_in1k", 384),
    "effv2s-1k-384": Job(Variant("efficientnet_v2_s", 384)),
    "convnext-384": timm_job("convnext_tiny.fb_in22k_ft_in1k", 384, **GENTLE),
    "convnext-small-384": timm_job("convnext_small.fb_in22k_ft_in1k", 384, **GENTLE),
    "plant-dino-392": timm_job(
        PLANT_DINO, 392, base_lr="1e-3", backbone_lr="2e-5", freeze_epochs=BASE_EPOCHS
    ),
}
BASE_SHARE = 0.4
MINUTES_FOR_TESTS = 10
FEWEST_MINUTES = 30
MAC_LARGE_PHOTO = 288  # from this size on, batches of 32 make a 16 GB Mac swap
LARGE_PHOTO = 384
SMALL_CARD_GB = 7
BIG_CARD_GB = 20
logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("train_here")


def batch_size(size: int) -> str:
    """Smaller batches on cards with little memory and for large photos."""
    if not torch.cuda.is_available():
        return "16" if size >= MAC_LARGE_PHOTO else "32"
    gigabytes = torch.cuda.get_device_properties(0).total_memory / 1024**3
    if gigabytes < SMALL_CARD_GB:
        return "8"
    return "16" if size >= LARGE_PHOTO and gigabytes < BIG_CARD_GB else "32"


def base_training(name: str, job: Job, results: Path, minutes: float) -> Path:
    variant = job.variant
    folder = results / f"{name}-base"
    arguments = ["--arch", variant.architecture, "--img-size", str(BASE_SIZE), "--field-aug"]
    arguments += ["--expected-classes", "38", "--num-workers", "2", "--output-dir", str(folder)]
    arguments += ["--epochs", BASE_EPOCHS, "--freeze-epochs", job.freeze_epochs]
    arguments += ["--batch-size", batch_size(BASE_SIZE), "--lr", job.base_lr]
    arguments += ["--max-minutes", f"{minutes:.0f}"]
    run("train.py", arguments, folder / "onnx_check.json")
    return folder / "best.pt"


def finetuning(name: str, job: Job, weights: Path, results: Path, minutes: float) -> Path:
    variant = job.variant
    folder = results / name
    arguments = ["--init-weights", str(weights), "--val-fold", "0", "--name", name]
    arguments += ["--img-size", str(variant.size), "--backbone-lr", job.backbone_lr]
    arguments += ["--max-minutes", f"{minutes:.0f}"]
    arguments += ["--num-workers", "2", "--output-dir", str(folder)]
    arguments += ["--epochs", FINETUNE_EPOCHS, "--patience", PATIENCE]
    arguments += ["--batch-size", batch_size(variant.size)]
    run("finetune.py", arguments, folder / "metrics.json")
    return folder


def testing(job: str, variant: Variant, folder: Path, manifest: Path) -> None:
    model = str(folder / "model.onnx")
    shared = ["--label", job, "--model-file", model]
    calibration = folder / "calibration"
    arguments = [*shared, "--metadata", str(write_metadata(variant, folder))]
    calibrated = calibration / "metadata_calibrated.json"
    run("calibrate_field.py", [*arguments, "--output-dir", str(calibration)], calibrated)
    on_field = [*shared, "--metadata", str(calibrated), "--output-dir", str(folder / "field")]
    run("eval_field.py", on_field, folder / "field" / "metrics.json")
    on_lab = [*shared, "--metadata", str(calibrated), "--output-dir", str(folder / "lab")]
    run("eval_field.py", [*on_lab, "--manifest", str(manifest)], folder / "lab" / "metrics.json")


def pack(results: Path) -> Path:
    """Everything needed to compare and ship a model, without the large checkpoints."""
    archive_path = results / "results.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in results.rglob("*"):
            if path.suffix in (".json", ".csv", ".md", ".onnx", ".data"):
                archive.write(path, path.relative_to(results))
    return archive_path


def run_job(name: str, results: Path, manifest: Path, minutes: float) -> None:
    job = JOBS[name]
    started = time.monotonic()
    weights = base_training(name, job, results, minutes * BASE_SHARE)
    left = minutes - (time.monotonic() - started) / 60 - MINUTES_FOR_TESTS
    folder = finetuning(name, job, weights, results, max(left, 1))
    testing(name, job.variant, folder, manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--jobs", nargs="+", required=True, choices=list(JOBS))
    parser.add_argument("--results", type=Path, default=DATASETS / "runs" / "round2")
    parser.add_argument("--max-hours", type=float, default=9.0)
    args = parser.parse_args()
    deadline = time.monotonic() + args.max_hours * 3600
    args.results.mkdir(parents=True, exist_ok=True)
    if not (MODEL_DIR / "metadata.json").is_file():
        raise SystemExit(f"run this from the unpacked package, {AI_SERVICE_DIR} has no model files")
    subprocess.run([sys.executable, "training/fetch_images.py"], check=True, cwd=AI_SERVICE_DIR)
    manifest = prepare_lab_manifest(args.results, smoke=False)
    failed = []
    for position, name in enumerate(args.jobs):
        minutes = (deadline - time.monotonic()) / 60 / (len(args.jobs) - position)
        if minutes < FEWEST_MINUTES:
            log.info("no time left for %s", name)
            continue
        log.info("== %s, about %.0f minutes", name, minutes)
        try:
            run_job(name, args.results, manifest, minutes)
        except subprocess.CalledProcessError:
            log.exception("%s failed, going on with the next one", name)
            failed.append(name)
        log.info("results packed in %s", pack(args.results))
    if failed:
        raise SystemExit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()

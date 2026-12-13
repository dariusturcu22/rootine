"""Fine-tune a trained model on real field photos mixed with lab photos (ML-25).

The start is a checkpoint made by train.py (best.pt, for example from the v0.3.0 release).
Every batch is drawn at random so that about --field-fraction of its photos are field photos
and the rest are lab photos. The lab photos keep the model from forgetting the 38 classes
(11 of them have no field photo). Field photos are zoomed at random, because in the field the
leaf is often a small part of the photo.

Choosing the best epoch uses only field_train: one cross-validation fold (--val-fold), or a whole
source the model never trains on (--holdout-source gvlid). field_test is never touched here;
measure it afterwards with eval_field.py.

Run from the ai-service folder (on Colab, after fetch_images.py and prepare_plantvillage.py):
    python training/finetune.py --init-weights best.pt --val-fold 0 --name v0.3.1-fold0
    python training/finetune.py --init-weights best.pt --holdout-source gvlid --name loso-gvlid
"""

import argparse
import json
import logging
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

AI_SERVICE_DIR = Path(__file__).resolve().parents[1]
TRAINING_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_SERVICE_DIR))
sys.path.insert(0, str(TRAINING_DIR))
from augmentations import FieldAugmentor, augment_image_bytes  # noqa: E402
from finetune_data import (  # noqa: E402
    CLASS_COUNT,
    FIELD,
    LAB,
    augment_field_photo,
    class_weights,
    combine_training_rows,
    headline,
    is_better,
    masked_predictions,
    out_of_time,
    split_field_rows,
)
from model_setup import (  # noqa: E402
    DEFAULT_ARCHITECTURE,
    DEVICES,
    build_model,
    pick_device,
)
from train import (  # noqa: E402
    IMG_SIZE,
    MEAN,
    STD,
    _sample_seed,
    export_onnx,
    run_epoch,
    sha256,
)

from app.inference.preprocess import image_to_tensor, preprocess_image  # noqa: E402

DATASETS = TRAINING_DIR / "datasets"
MODEL_DIR = AI_SERVICE_DIR / "models" / "plant-v1"
FLIP_PROBABILITY = 0.5
LAB_BACKGROUND_PROBABILITY = 0.4
ONNX_CHECK_PHOTOS = 8
SECONDS_PER_MINUTE = 60

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("finetune")


class MixedDataset(Dataset):
    """Lab and field photos in one table. Training photos are augmented, validation ones not."""

    def __init__(
        self, table: pd.DataFrame, roots: dict[str, Path], train: bool, args: argparse.Namespace
    ) -> None:
        self.paths = table["path"].tolist()
        self.kinds = table["kind"].tolist()
        self.targets = table["target"].tolist()
        self.roots = roots
        self.train = train
        self.min_zoom_scale = args.min_zoom_scale
        self.seed = args.seed
        self.img_size = args.img_size
        self.epoch = 0
        self.lab_augmentor = FieldAugmentor(bg_prob=LAB_BACKGROUND_PROBABILITY, seed=args.seed)
        self.field_augmentor = FieldAugmentor(bg_prob=0.0, transform_prob=args.field_aug_prob)

    def set_epoch(self, epoch: int) -> None:
        self.epoch = epoch

    def __len__(self) -> int:
        return len(self.paths)

    def _augmented(self, index: int, raw: bytes) -> Image.Image:
        sample_seed = _sample_seed(self.seed, self.epoch, index)
        if self.kinds[index] == LAB:
            image = augment_image_bytes(raw, self.lab_augmentor, seed=sample_seed)
        else:
            image = augment_field_photo(raw, self.field_augmentor, sample_seed, self.min_zoom_scale)
        return image

    def __getitem__(self, index: int) -> tuple[torch.Tensor, int]:
        raw = (self.roots[self.kinds[index]] / self.paths[index]).read_bytes()
        if self.train:
            tensor = image_to_tensor(self._augmented(index, raw), self.img_size, MEAN, STD)[0]
        else:
            tensor = preprocess_image(raw, self.img_size, MEAN, STD)[0]
        flip_draw = random.Random(_sample_seed(self.seed, self.epoch, index)).random()
        if self.train and flip_draw < FLIP_PROBABILITY:
            tensor = tensor[:, :, ::-1].copy()
        return torch.from_numpy(tensor), self.targets[index]


@dataclass
class Data:
    table: pd.DataFrame
    train_dataset: MixedDataset
    train_loader: DataLoader
    field_loader: DataLoader
    lab_loader: DataLoader
    healthy_loader: DataLoader
    field_crops: list[str]
    class_crops: list[str]


def validation_loader(
    rows: pd.DataFrame,
    kind: str,
    roots: dict[str, Path],
    args: argparse.Namespace,
    field_style: bool = False,
) -> DataLoader:
    """Photos as they are, or (field_style) with the same random outdoor look as in training."""
    table = pd.DataFrame(
        {"path": rows["path"], "kind": kind, "target": rows["class_id"], "weight": 1.0}
    )
    return DataLoader(
        MixedDataset(table, roots, field_style, args),
        batch_size=args.batch_size,
        num_workers=args.num_workers,
    )


def build_data(args: argparse.Namespace) -> Data:
    # Imported here so data loader workers never load ONNX Runtime, which crashed on macOS.
    from app.inference.classifier import load_labels

    labels = sorted(load_labels(MODEL_DIR / "labels.csv"), key=lambda label: label.class_id)
    field_train, field_val = split_field_rows(
        pd.read_csv(args.field_manifest), args.val_fold, args.holdout_source
    )
    lab = pd.read_csv(args.lab_splits)
    lab_val_all = lab[lab["split"] == "val"]
    lab_val = lab_val_all.sample(
        min(args.lab_val_samples, len(lab_val_all)), random_state=args.seed
    )
    healthy_ids = [label.class_id for label in labels if label.disease == "healthy"]
    lab_healthy = lab_val_all[lab_val_all["class_id"].isin(healthy_ids)].sample(
        min(args.lab_val_samples, int(lab_val_all["class_id"].isin(healthy_ids).sum())),
        random_state=args.seed,
    )
    table = combine_training_rows(lab[lab["split"] == "train"], field_train, args.field_fraction)
    roots = {LAB: args.lab_root, FIELD: args.field_root}
    train_dataset = MixedDataset(table, roots, True, args)
    sampler = WeightedRandomSampler(
        table["weight"].to_numpy(),
        args.samples_per_epoch,
        replacement=True,
        generator=torch.Generator().manual_seed(args.seed),
    )
    return Data(
        table=table,
        train_dataset=train_dataset,
        train_loader=DataLoader(
            train_dataset,
            sampler=sampler,
            batch_size=args.batch_size,
            num_workers=args.num_workers,
        ),
        field_loader=validation_loader(field_val, FIELD, roots, args),
        lab_loader=validation_loader(lab_val, LAB, roots, args),
        healthy_loader=validation_loader(lab_healthy, LAB, roots, args, field_style=True),
        field_crops=field_val["crop"].tolist(),
        class_crops=[label.crop for label in labels],
    )


def collect_logits(
    model: nn.Module, loader: DataLoader, device: torch.device
) -> tuple[np.ndarray, np.ndarray]:
    model.eval()
    logits, targets = [], []
    with torch.no_grad():
        for batch, labels in loader:
            logits.append(model(batch.to(device)).cpu().numpy())
            targets.append(labels.numpy())
    return np.concatenate(logits), np.concatenate(targets)


def evaluate_both(
    model: nn.Module, data: Data, device: torch.device
) -> dict[str, dict[str, float]]:
    """Field validation with the crop given (like the service) and lab validation without."""
    field_logits, field_truth = collect_logits(model, data.field_loader, device)
    lab_logits, lab_truth = collect_logits(model, data.lab_loader, device)
    healthy_logits, healthy_truth = collect_logits(model, data.healthy_loader, device)
    masked = masked_predictions(field_logits, data.field_crops, data.class_crops)
    return {
        "field_crop_given": headline(field_truth, masked),
        "field_crop_unknown": headline(field_truth, field_logits.argmax(axis=1)),
        "lab": headline(lab_truth, lab_logits.argmax(axis=1)),
        "healthy_in_field_style": headline(healthy_truth, healthy_logits.argmax(axis=1)),
    }


def load_checkpoint(path: Path, device: torch.device) -> tuple[nn.Module, dict]:
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    if len(checkpoint["classes"]) != CLASS_COUNT:
        raise SystemExit(f"{path} has {len(checkpoint['classes'])} classes, expected {CLASS_COUNT}")
    architecture = checkpoint.get("arch", DEFAULT_ARCHITECTURE)
    model = build_model(CLASS_COUNT, architecture, pretrained=False).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    return model, checkpoint


def build_optimizer(model: nn.Module, backbone_lr: float, head_lr: float) -> torch.optim.Optimizer:
    head_ids = {id(parameter) for parameter in model.classifier.parameters()}
    body = [parameter for parameter in model.parameters() if id(parameter) not in head_ids]
    head = list(model.classifier.parameters())
    return torch.optim.AdamW([{"params": body, "lr": backbone_lr}, {"params": head, "lr": head_lr}])


def train_loop(
    model: nn.Module,
    data: Data,
    args: argparse.Namespace,
    device: torch.device,
    out: Path,
    classes: list[str],
) -> tuple[list[dict], dict | None, int]:
    """Train, keep the best epoch as best.pt, stop early when it stops improving."""
    weights = torch.tensor(class_weights(data.table), dtype=torch.float32, device=device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = build_optimizer(model, args.backbone_lr, args.head_lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    start = evaluate_both(model, data, device)
    log.info(json.dumps({"epoch": 0, **start}))
    lab_floor = start["lab"]["macro_f1"] - args.max_lab_drop
    healthy_floor = start["healthy_in_field_style"]["accuracy"] - args.max_lab_drop
    history, best, best_epoch = [{"epoch": 0, **start}], None, 0
    started = time.monotonic()
    for epoch in range(1, args.epochs + 1):
        epoch_started = time.monotonic()
        data.train_dataset.set_epoch(epoch)
        loss, _, _ = run_epoch(model, data.train_loader, criterion, optimizer, device)
        scheduler.step()
        scores = evaluate_both(model, data, device)
        history.append({"epoch": epoch, "train_loss": round(loss, 4), **scores})
        log.info(json.dumps(history[-1]))
        if is_better(scores, best, lab_floor, healthy_floor):
            best, best_epoch = scores, epoch
            checkpoint = {
                "state_dict": model.state_dict(),
                "classes": classes,
                "arch": args.arch,
                "img_size": args.img_size,
            }
            torch.save(checkpoint, out / "best.pt")
        elif best is not None and epoch - best_epoch >= args.patience:
            log.info("Early stopping at epoch %d (best epoch %d)", epoch, best_epoch)
            break
        now = time.monotonic()
        limit = None if args.max_minutes is None else args.max_minutes * SECONDS_PER_MINUTE
        if out_of_time(now - started, now - epoch_started, limit):
            log.info("Time limit reached after epoch %d", epoch)
            break
    return history, best, best_epoch


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--init-weights", type=Path, required=True, help="best.pt of train.py")
    parser.add_argument("--name", required=True, help="run name, used for the output folder")
    parser.add_argument("--lab-splits", type=Path, default=DATASETS / "splits_all_38c.csv")
    parser.add_argument("--lab-root", type=Path, default=DATASETS / "images")
    parser.add_argument(
        "--field-manifest", type=Path, default=DATASETS / "field_train_manifest.csv"
    )
    parser.add_argument("--field-root", type=Path, default=DATASETS)
    parser.add_argument(
        "--img-size", type=int, default=None, help="default: the size of --init-weights"
    )
    parser.add_argument("--val-fold", type=int, default=None)
    parser.add_argument("--holdout-source", default=None)
    parser.add_argument("--field-fraction", type=float, default=0.3)
    parser.add_argument("--samples-per-epoch", type=int, default=8000)
    parser.add_argument("--lab-val-samples", type=int, default=2000)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--patience", type=int, default=3)
    parser.add_argument("--max-minutes", type=float, default=None, help="stop training in time")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--backbone-lr", type=float, default=1e-4)
    parser.add_argument("--head-lr", type=float, default=1e-3)
    parser.add_argument("--min-zoom-scale", type=float, default=0.35)
    parser.add_argument("--field-aug-prob", type=float, default=0.4)
    parser.add_argument("--max-lab-drop", type=float, default=0.05)
    parser.add_argument("--num-workers", type=int, default=2)
    parser.add_argument("--device", default="auto", choices=DEVICES)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = pick_device(args.device)
    out = args.output_dir or MODEL_DIR / f"outputs_finetune_{args.name}"
    out.mkdir(parents=True, exist_ok=True)

    model, checkpoint = load_checkpoint(args.init_weights, device)
    args.arch = checkpoint.get("arch", DEFAULT_ARCHITECTURE)
    args.img_size = args.img_size or checkpoint.get("img_size", IMG_SIZE)
    data = build_data(args)
    history, best, best_epoch = train_loop(model, data, args, device, out, checkpoint["classes"])
    (out / "history.json").write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")
    if best is None:
        raise SystemExit("No epoch kept the lab score above the floor; lower --backbone-lr.")
    saved = torch.load(out / "best.pt", map_location=device, weights_only=True)
    model.load_state_dict(saved["state_dict"])
    sample_batch, _ = next(iter(data.field_loader))
    max_diff = export_onnx(model, str(out / "model.onnx"), sample_batch[:ONNX_CHECK_PHOTOS])
    summary = {
        "name": args.name,
        "init_weights": args.init_weights.name,
        "validation": args.holdout_source or f"fold {args.val_fold}",
        "start": history[0],
        "best_epoch": best_epoch,
        "best": best,
        "classes": checkpoint["classes"],
        "onnx_sha256": sha256(out / "model.onnx"),
        "onnx_max_diff_vs_pytorch": max_diff,
        "arguments": {key: str(value) for key, value in vars(args).items()},
    }
    (out / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    log.info("Done. Best epoch %d. Outputs in %s", best_epoch, out)


if __name__ == "__main__":
    main()

"""Data helpers for finetune.py: which photos to train on, how often, and how to zoom them.

No torch in here on purpose, so these functions are tested in CI.
"""

import io
import random
from typing import Protocol

import numpy as np
import pandas as pd
from PIL import Image, ImageOps
from sklearn.metrics import accuracy_score, f1_score

LAB = "lab"
FIELD = "field"
CLASS_COUNT = 38
ZOOM_MIN_ASPECT = 0.75
ZOOM_MAX_ASPECT = 1.25
ZOOM_MAX_SIDE_PIXELS = 448
MASKED_OUT = -1e9
DECIMALS = 4


class PhotoAugmentor(Protocol):
    def __call__(self, image: Image.Image, seed: int | None = None) -> Image.Image: ...


def split_field_rows(
    manifest: pd.DataFrame, val_fold: int | None, holdout_source: str | None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split field_train into (rows to train on, rows to choose the best epoch on).

    holdout_source: every photo of that source is validation. This measures how well the
    model works on a source it has never seen. Otherwise val_fold picks one cross-validation
    fold. field_test is never used here.
    """
    if holdout_source is not None:
        is_validation = manifest["source"] == holdout_source
    elif val_fold is not None:
        is_validation = manifest["fold"] == val_fold
    else:
        raise ValueError("pass val_fold or holdout_source")
    if not is_validation.any():
        raise ValueError("the validation part of field_train is empty")
    if is_validation.all():
        raise ValueError("nothing is left to train on")
    return manifest[~is_validation].reset_index(drop=True), manifest[is_validation].reset_index(
        drop=True
    )


def combine_training_rows(
    lab: pd.DataFrame, field: pd.DataFrame, field_fraction: float
) -> pd.DataFrame:
    """One table with a sampling weight per photo.

    With these weights a random draw gives a field photo with probability field_fraction,
    whatever the sizes of the two sets are.
    """
    if not 0.0 < field_fraction < 1.0:
        raise ValueError("field_fraction must be between 0 and 1")
    if field.empty or lab.empty:
        raise ValueError("both the lab rows and the field rows are needed")
    lab_rows = pd.DataFrame(
        {
            "path": lab["path"],
            "kind": LAB,
            "target": lab["class_id"],
            "weight": (1.0 - field_fraction) / len(lab),
        }
    )
    field_rows = pd.DataFrame(
        {
            "path": field["path"],
            "kind": FIELD,
            "target": field["class_id"],
            "weight": field_fraction / len(field),
        }
    )
    return pd.concat([lab_rows, field_rows], ignore_index=True)


def class_weights(table: pd.DataFrame) -> np.ndarray:
    """Inverse frequency of the classes as they are sampled, scaled to mean 1."""
    sampled = np.bincount(table["target"], weights=table["weight"], minlength=CLASS_COUNT)
    if (sampled == 0).any():
        missing = np.where(sampled == 0)[0].tolist()
        raise ValueError(f"classes that are never sampled: {missing}")
    weights = sampled.sum() / (CLASS_COUNT * sampled)
    return weights / weights.mean()


def masked_predictions(
    logits: np.ndarray, row_crops: list[str], class_crops: list[str]
) -> np.ndarray:
    """Best class among the classes of each photo's crop, like the service with a crop."""
    class_crop_array = np.asarray(class_crops)
    allowed = np.asarray(row_crops)[:, None] == class_crop_array[None, :]
    return np.where(allowed, logits, MASKED_OUT).argmax(axis=1)


def headline(truth: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """Accuracy and macro F1 over the classes that have photos."""
    present = sorted(set(truth.tolist()))
    return {
        "accuracy": round(float(accuracy_score(truth, predicted)), DECIMALS),
        "macro_f1": round(
            float(f1_score(truth, predicted, labels=present, average="macro", zero_division=0)),
            DECIMALS,
        ),
    }


def out_of_time(elapsed: float, last_epoch: float, limit: float | None) -> bool:
    """True when one more epoch as long as the last one would pass the time limit."""
    return limit is not None and elapsed + last_epoch > limit


def zoom_box(
    width: int, height: int, rng: random.Random, min_scale: float
) -> tuple[int, int, int, int]:
    """A random crop box with a share of min_scale to 1 of the photo's area."""
    area = width * height * rng.uniform(min_scale, 1.0)
    aspect = rng.uniform(ZOOM_MIN_ASPECT, ZOOM_MAX_ASPECT)
    box_width = min(width, max(1, round((area * aspect) ** 0.5)))
    box_height = min(height, max(1, round((area / aspect) ** 0.5)))
    left = rng.randint(0, width - box_width)
    top = rng.randint(0, height - box_height)
    return left, top, left + box_width, top + box_height


def augment_field_photo(
    raw: bytes, augmentor: PhotoAugmentor, seed: int, min_scale: float
) -> Image.Image:
    """Zoom into a random part of a real field photo, then add mild light and blur changes.

    Real field photos already have a real background, so no new background is pasted.
    """
    with Image.open(io.BytesIO(raw)) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    crop = image.crop(zoom_box(*image.size, random.Random(seed), min_scale))
    crop.thumbnail((ZOOM_MAX_SIDE_PIXELS, ZOOM_MAX_SIDE_PIXELS))
    return augmentor(crop, seed=seed)


def is_better(candidate: dict, best: dict | None, lab_floor: float, healthy_floor: float) -> bool:
    """Better field F1 wins, but only if the lab F1 and the healthy recall did not collapse.

    Some crops have no healthy field photos, so fine-tuning could teach the model that an
    outdoor photo of that crop is always diseased. The healthy check catches that.
    """
    if candidate["lab"]["macro_f1"] < lab_floor:
        return False
    if candidate["healthy_in_field_style"]["accuracy"] < healthy_floor:
        return False
    if best is None:
        return True
    return candidate["field_crop_given"]["macro_f1"] > best["field_crop_given"]["macro_f1"]

"""Build the field-photo manifests: field_train (about 70 %) and field_test (about 30 %).

The PlantVillage photos are taken in a studio, so a model can score 99 % on them and still fail
in a field. This script turns real field photos (PlantDoc, GVLiD and a potato field dataset, all
CC BY 4.0) into two disjoint manifests, so a model can be fine-tuned on field_train and measured
on field_test.

What it does, in order:
  1. Maps every source folder to a class_id of labels.csv (training/field_class_map.csv).
     Crops with a single class are left out, because the service does not diagnose them.
     At most MAX_IMAGES_PER_CLASS photos per source and class are used (seeded sample).
  2. Removes unreadable files, photos that are not real field photos (stock photos on a white
     background, grayscale drawings, tiny images) and exact duplicates (same SHA-256).
  3. Removes photos that are near-copies of a PlantVillage photo (dhash), so the field test
     cannot be solved by memorising studio photos.
  4. Puts near-identical field photos into one group and splits whole groups, class by class, so
     the same photo never sits in both splits. Photos taken one after the other (numbered or
     time-stamped files of GVLiD and the potato set) are grouped in blocks of SEQUENCE_BLOCK
     files, because neighbours are often the same leaf or plant from another angle.
  5. Gives every field_train photo a cross-validation fold, so thresholds can be tuned without
     touching field_test.

Run from the ai-service folder, after prepare_plantvillage.py:
    python training/prepare_field_testset.py
Get the photos first: python training/fetch_plantdoc.py and python training/fetch_field_sources.py.
Images stay out of Git; the manifests are committed. Manifest paths are relative to
training/datasets.
"""

import argparse
import hashlib
import io
import itertools
import logging
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "training" / "datasets"
LABELS = ROOT / "models" / "plant-v1" / "labels.csv"
CLASS_MAP = ROOT / "training" / "field_class_map.csv"
PLANTVILLAGE_SPLITS = DATASETS / "splits_all_38c.csv"
PLANTVILLAGE_HASH_CACHE = DATASETS / "plantvillage_dhash.npy"
TRAIN_MANIFEST = DATASETS / "field_train_manifest.csv"
TEST_MANIFEST = DATASETS / "field_test_manifest.csv"
EXCLUDED_MANIFEST = DATASETS / "field_excluded_manifest.csv"
CLEANING = DATASETS / "field_cleaning.csv"
DISTRIBUTION_REPORT = DATASETS / "field_class_distribution.txt"

PLANTVILLAGE_REPO = "mohanty/PlantVillage"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_IMAGES_PER_CLASS = 300
SEQUENCE_BLOCK = 8


@dataclass(frozen=True)
class Source:
    """A field photo collection. roots hold one folder per class, relative to DATASETS."""

    name: str
    license: str
    url: str
    roots: tuple[str, ...]
    numbered_files: bool


SOURCES = {
    "plantdoc": Source(
        "PlantDoc",
        "CC BY 4.0",
        "https://github.com/pratikkayal/PlantDoc-Dataset",
        ("plantdoc_raw/train", "plantdoc_raw/test"),
        numbered_files=False,
    ),
    "gvlid": Source(
        "GVLiD",
        "CC BY 4.0",
        "https://data.mendeley.com/datasets/wkymf8bhcg",
        ("extra_raw/gvlid/DATASET",),
        numbered_files=True,
    ),
    "potato_field": Source(
        "Potato Leaf Disease Dataset in Uncontrolled Environment",
        "CC BY 4.0",
        "https://data.mendeley.com/datasets/ptz377bwb8",
        ("extra_raw/potato/Potato Leaf Disease Dataset in Uncontrolled Environment",),
        numbered_files=True,
    ),
    "maize_sa": Source(
        "Diseases of maize in the field (University of Pretoria)",
        "CC BY 4.0",
        "https://researchdata.up.ac.za/articles/dataset/Diseases_of_maize_in_the_field/20237613",
        ("extra_raw/maize_sa",),
        numbered_files=True,
    ),
    "plantseg": Source(
        "PlantSeg",
        "CC BY-NC 4.0",
        "https://zenodo.org/records/17719108",
        ("extra_raw/plantseg",),
        numbered_files=False,
    ),
    "plant_pathology": Source(
        "Plant Pathology 2021 (apple leaves)",
        "Kaggle competition terms",
        "https://huggingface.co/datasets/timm/plant-pathology-2021",
        ("extra_raw/plant_pathology",),
        numbered_files=False,
    ),
    "cherry_kg": Source(
        "CherryLeaf-KG",
        "CC BY 4.0",
        "https://data.mendeley.com/datasets/wp3b6pz9gc",
        ("extra_raw/cherry_kg",),
        numbered_files=True,
    ),
    "tomato_pk": Source(
        "Tomato Leaf Disease Classification Dataset in Pakistan (raw part)",
        "CC BY 4.0",
        "https://data.mendeley.com/datasets/3mbnb82mxd",
        ("extra_raw/tomato_pk",),
        numbered_files=False,
    ),
    "plantdoc_curated": Source(
        "PlantDoc (healthy photos picked by hand)",
        "CC BY 4.0",
        "https://github.com/pratikkayal/PlantDoc-Dataset",
        ("extra_raw/plantdoc_curated",),
        numbered_files=False,
    ),
}

SEED = 42
TEST_FRACTION = 0.30
FOLD_COUNT = 5
HASH_BITS = 64
GROUP_MAX_DISTANCE = 3
PLANTVILLAGE_MAX_DISTANCE = 6
CONFLICT_MAX_DISTANCE = 4
MIN_GROUPS_TO_SPLIT = 2
MIN_CLASSES_FOR_DIAGNOSIS = 2
HISTOGRAM_MARGIN = 6
THIN_TEST_IMAGES = 10
PROGRESS_STEP = 5000
QUALITY_THUMBNAIL_PIXELS = 160
FEATURE_COLUMNS = ["sha256", "dhash", "white_share", "saturation", "shortest_side"]
WHITE_LEVEL = 235
MAX_WHITE_SHARE = 0.4
MIN_SATURATION = 0.10
MIN_SIDE_PIXELS = 150

TRAIN = "field_train"
TEST = "field_test"
SPLIT_SALT = 0
FOLD_SALT = 1

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("prepare_field_testset")


def load_class_map(labels_path: Path = LABELS, map_path: Path = CLASS_MAP) -> pd.DataFrame:
    """Read the source folder -> labels.csv mapping and check it against labels.csv."""
    labels = pd.read_csv(labels_path)
    class_map = pd.read_csv(map_path, keep_default_na=False)
    unknown = set(class_map["class_id"]) - set(labels["class_id"])
    if unknown:
        raise ValueError(f"class_id not in labels.csv: {sorted(unknown)}")
    unknown_sources = set(class_map["source"]) - set(SOURCES)
    if unknown_sources:
        raise ValueError(f"source not defined in SOURCES: {sorted(unknown_sources)}")
    if class_map.duplicated(["source", "source_class"]).any():
        raise ValueError("a source class is listed twice in the class map")
    if not set(class_map["include"]) <= {"yes", "no"}:
        raise ValueError("the include column must be yes or no")
    merged = class_map.merge(labels[["class_id", "crop", "disease"]], on="class_id")
    classes_per_crop = labels.groupby("crop")["class_id"].count()
    merged["crop_supported"] = merged["crop"].map(classes_per_crop) >= MIN_CLASSES_FOR_DIAGNOSIS
    wrongly_included = merged[(merged["include"] == "yes") & ~merged["crop_supported"]]
    if not wrongly_included.empty:
        raise ValueError(f"single-class crops cannot be included: {list(wrongly_included['crop'])}")
    return merged[merged["include"] == "yes"].reset_index(drop=True)


def natural_key(name: str) -> list[object]:
    """Sort key that puts img2 before img10."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def sample_files(files: list[Path], seed: int, salt: int) -> list[Path]:
    """At most MAX_IMAGES_PER_CLASS files, chosen with a seeded random generator."""
    if len(files) <= MAX_IMAGES_PER_CLASS:
        return files
    rng = np.random.default_rng([seed, salt])
    chosen = sorted(rng.choice(len(files), size=MAX_IMAGES_PER_CLASS, replace=False))
    return [files[index] for index in chosen]


def class_rows(class_row: pd.Series, source: Source, folder: Path, seed: int) -> list[dict]:
    """Rows for one class folder. Numbered sources get a key shared by neighbouring files."""
    files = sorted(
        (file for file in folder.iterdir() if file.suffix.lower() in IMAGE_EXTENSIONS),
        key=lambda file: natural_key(file.name),
    )
    position = {file: index for index, file in enumerate(files)}
    salt = int(class_row["class_id"]) * len(SOURCES) + list(SOURCES).index(class_row["source"])
    rows = []
    for file in sample_files(files, seed, salt):
        block = position[file] // SEQUENCE_BLOCK
        rows.append(
            {
                "path": file.relative_to(DATASETS).as_posix(),
                "source": class_row["source"],
                "source_dataset": source.name,
                "license": source.license,
                "source_url": source.url,
                "source_class": class_row["source_class"],
                "class_id": class_row["class_id"],
                "crop": class_row["crop"],
                "disease": class_row["disease"],
                "original_split": folder.parent.name if len(source.roots) > 1 else "",
                "sequence_key": (
                    f"{class_row['source']}:{class_row['source_class']}:{block}"
                    if source.numbered_files
                    else None
                ),
            }
        )
    return rows


def list_source_images(class_map: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    """List the photos of every mapped class folder. Path is relative to DATASETS."""
    rows: list[dict] = []
    for _, class_row in class_map.iterrows():
        source = SOURCES[class_row["source"]]
        for root in source.roots:
            folder = DATASETS / root / class_row["source_class"]
            if folder.is_dir():
                rows.extend(class_rows(class_row, source, folder, seed))
    return pd.DataFrame(rows)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dhash_value(image: Image.Image) -> int:
    """64-bit dhash of the grey image, the same function as prepare_plantvillage.py."""
    import imagehash

    return int(str(imagehash.dhash(image.convert("L"))), 16)


def image_quality(image: Image.Image) -> tuple[float, float]:
    """(share of near-white pixels, mean colour saturation) of a small copy of the photo."""
    small = image.convert("RGB")
    small.thumbnail((QUALITY_THUMBNAIL_PIXELS, QUALITY_THUMBNAIL_PIXELS))
    pixels = np.asarray(small, dtype=np.float32)
    white_share = float((pixels > WHITE_LEVEL).all(axis=2).mean())
    highest, lowest = pixels.max(axis=2), pixels.min(axis=2)
    saturation = float(((highest - lowest) / np.maximum(highest, 1.0)).mean())
    return white_share, saturation


def read_field_features(path: Path) -> dict[str, Any] | None:
    """sha256, dhash and quality numbers of an image file, or None if it cannot be read."""
    try:
        with Image.open(path) as image:
            white_share, saturation = image_quality(image)
            return {
                "sha256": file_sha256(path),
                "dhash": dhash_value(image),
                "white_share": white_share,
                "saturation": saturation,
                "shortest_side": min(image.size),
            }
    except (OSError, Image.DecompressionBombError):
        return None


def quality_reason(features: pd.DataFrame) -> pd.Series:
    """Why a photo is not a real field photo: stock photo on white, drawing, or tiny.

    The rules look only at pixels, never at what a model predicts, so the exam is not
    tuned to the model. PlantDoc has stock photos of apples and peaches, isolated clip-art
    leaves and slides, mostly in its "healthy leaf" folders.
    """
    reason = pd.Series("", index=features.index)
    reason[features["shortest_side"] < MIN_SIDE_PIXELS] = "too_small"
    reason[features["saturation"] < MIN_SATURATION] = "grayscale"
    reason[features["white_share"] > MAX_WHITE_SHARE] = "white_background"
    return reason


def add_features(images: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Add features, then drop unreadable, low-quality and duplicate photos with a reason."""
    features = [read_field_features(DATASETS / path) for path in images["path"]]
    unreadable = pd.Series([feature is None for feature in features], index=images.index)
    readable = pd.DataFrame(
        [feature for feature in features if feature is not None], columns=FEATURE_COLUMNS
    )
    kept = pd.concat([images[~unreadable].reset_index(drop=True), readable], axis=1)
    kept["dhash"] = kept["dhash"].astype(np.uint64)
    reason = quality_reason(kept)
    poor = reason != ""
    duplicate = kept["sha256"].duplicated(keep="first") & ~poor
    excluded = pd.concat(
        [
            images[unreadable].assign(reason="unreadable"),
            kept[poor].assign(reason=reason[poor]),
            kept[duplicate].assign(reason="duplicate_sha256"),
        ]
    )
    good = kept[~poor & ~duplicate].drop(columns=["white_share", "saturation", "shortest_side"])
    return good.reset_index(drop=True), excluded


def band_key(value: int, band: int, band_count: int) -> int:
    """Bits of one of band_count equal slices of the hash (the last slice takes the rest)."""
    width = HASH_BITS // band_count
    low = band * width
    high = HASH_BITS if band == band_count - 1 else low + width
    return (value >> low) & ((1 << (high - low)) - 1)


def find_root(parent: list[int], index: int) -> int:
    while parent[index] != index:
        parent[index] = parent[parent[index]]
        index = parent[index]
    return index


def group_near_duplicates(
    hashes: list[int],
    max_distance: int,
    keys: list[str | None] | None = None,
    extra_keys: list[str | None] | None = None,
) -> list[int]:
    """Group hashes that are within max_distance bits of each other (also through a chain).

    Two hashes that differ in at most max_distance bits are identical in at least one of
    max_distance + 1 slices, so comparing only inside slice buckets finds every pair.
    Photos with the same text key are also put in one group (None or NaN means no key); extra_keys
    is a second set of such keys.
    """
    parent = list(range(len(hashes)))
    band_count = max_distance + 1
    for band in range(band_count):
        buckets: dict[int, list[int]] = {}
        for index, value in enumerate(hashes):
            buckets.setdefault(band_key(value, band, band_count), []).append(index)
        for members in buckets.values():
            for first, second in itertools.combinations(members, 2):
                if (hashes[first] ^ hashes[second]).bit_count() <= max_distance:
                    parent[find_root(parent, second)] = find_root(parent, first)
    for key_list in (keys, extra_keys):
        first_with_key: dict[str, int] = {}
        for index, key in enumerate(key_list or []):
            if isinstance(key, str):
                other = first_with_key.setdefault(key, index)
                parent[find_root(parent, index)] = find_root(parent, other)
    return [find_root(parent, index) for index in range(len(hashes))]


def remove_conflicting_labels(
    images: pd.DataFrame, max_distance: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Drop every photo that has a near copy filed under another class: its label is unknowable."""
    hashes = [int(value) for value in images["dhash"]]
    group = pd.Series(group_near_duplicates(hashes, max_distance), index=images.index)
    classes_per_group = images["class_id"].groupby(group).transform("nunique")
    conflicting = classes_per_group > 1
    return images[~conflicting].reset_index(drop=True), images[conflicting].assign(
        reason="conflicting_label"
    )


def nearest_distances(candidates: np.ndarray, references: np.ndarray) -> np.ndarray:
    """For every candidate hash: the number of differing bits to the closest reference hash."""
    nearest = np.zeros(len(candidates), dtype=np.int64)
    for index, candidate in enumerate(candidates):
        nearest[index] = np.bitwise_count(np.bitwise_xor(references, candidate)).min()
    return nearest


def plantvillage_hashes(zip_path: Path, splits_csv: Path, cache_path: Path) -> np.ndarray:
    """dhash of every PlantVillage photo listed in splits_all_38c.csv (cached on disk)."""
    paths = pd.read_csv(splits_csv, usecols=["path"])["path"].tolist()
    if cache_path.exists():
        cached = np.load(cache_path)
        if len(cached) == len(paths):
            return cached
    hashes = np.zeros(len(paths), dtype=np.uint64)
    with zipfile.ZipFile(zip_path) as archive:
        for index, path in enumerate(paths):
            with Image.open(io.BytesIO(archive.read(path))) as image:
                hashes[index] = dhash_value(image)
            if index % PROGRESS_STEP == 0:
                log.info("PlantVillage dhash %d / %d", index, len(paths))
    np.save(cache_path, hashes)
    return hashes


def majority_class(class_ids: pd.Series) -> int:
    counts = class_ids.value_counts()
    return int(counts[counts == counts.max()].index.min())


def split_one_class(shuffled: pd.DataFrame) -> dict[int, str]:
    """Walk the shuffled groups and make them test until about TEST_FRACTION of the images.

    The first group is always test and the last group is always train, so a class with two or
    more groups ends up in both splits. A class with one group stays in field_train.
    """
    if len(shuffled) < MIN_GROUPS_TO_SPLIT:
        return {int(group_id): TRAIN for group_id in shuffled["group_id"]}
    target = TEST_FRACTION * shuffled["size"].sum()
    split_of: dict[int, str] = {}
    test_images = 0
    for position, group in enumerate(shuffled.itertuples()):
        is_last = position == len(shuffled) - 1
        is_test = not is_last and (position == 0 or test_images < target)
        split_of[int(group.group_id)] = TEST if is_test else TRAIN
        test_images += group.size if is_test else 0
    return split_of


def assign_split(groups: pd.DataFrame, seed: int = SEED) -> dict[int, str]:
    """Choose the field_test groups class by class. groups: group_id, class_id, size."""
    split_of: dict[int, str] = {}
    for class_id, class_groups in groups.groupby("class_id"):
        rng = np.random.default_rng([seed, int(class_id), SPLIT_SALT])
        split_of.update(split_one_class(class_groups.iloc[rng.permutation(len(class_groups))]))
    return split_of


def assign_folds(groups: pd.DataFrame, seed: int = SEED) -> dict[int, int]:
    """Spread the groups of each class over FOLD_COUNT folds (round robin after a shuffle)."""
    fold_of: dict[int, int] = {}
    for class_id, class_groups in groups.groupby("class_id"):
        order = np.random.default_rng([seed, int(class_id), FOLD_SALT]).permutation(
            len(class_groups)
        )
        for position, group_id in enumerate(class_groups["group_id"].to_numpy()[order]):
            fold_of[int(group_id)] = position % FOLD_COUNT
    return fold_of


def build_manifests(images: pd.DataFrame, seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Group near-identical photos, split the groups and return (field_train, field_test)."""
    images = images.copy()
    hashes = [int(value) for value in images["dhash"]]
    keys = images["sequence_key"].tolist() if "sequence_key" in images.columns else None
    scenes = images["scene_key"].tolist() if "scene_key" in images.columns else None
    images["group_id"] = group_near_duplicates(hashes, GROUP_MAX_DISTANCE, keys, scenes)
    groups = (
        images.groupby("group_id")
        .agg(class_id=("class_id", majority_class), size=("path", "count"))
        .reset_index()
    )
    split_of = assign_split(groups, seed)
    images["split"] = images["group_id"].map(split_of)
    train_groups = groups[groups["group_id"].map(split_of) == TRAIN]
    fold_of = assign_folds(train_groups, seed)
    images["fold"] = images["group_id"].map(fold_of).astype("Int64")
    images = images.drop(columns=["dhash", "sequence_key", "scene_key"], errors="ignore")
    images = images.sort_values("path").reset_index(drop=True)
    return images[images["split"] == TRAIN], images[images["split"] == TEST].drop(columns="fold")


def distribution_report(train: pd.DataFrame, test: pd.DataFrame, labels: pd.DataFrame) -> str:
    """Counts per crop and per class, and the classes that have no or few field test photos."""
    both = pd.concat([train, test])
    per_crop = pd.crosstab(both["crop"], both["split"]).reindex(columns=[TRAIN, TEST], fill_value=0)
    per_class = pd.crosstab(both["class_id"], both["split"]).reindex(
        index=labels["class_id"], columns=[TRAIN, TEST], fill_value=0
    )
    per_source = pd.crosstab(both["crop"], both["source"])
    per_class.insert(0, "name", (labels["crop"] + "/" + labels["disease"]).to_numpy())
    missing = per_class[(per_class[TRAIN] + per_class[TEST]) == 0]["name"].tolist()
    thin = per_class[(per_class[TEST] > 0) & (per_class[TEST] < THIN_TEST_IMAGES)]["name"].tolist()
    return "\n".join(
        [
            f"images: {len(both)} (field_train {len(train)}, field_test {len(test)})",
            "",
            "per crop:",
            per_crop.to_string(),
            "",
            "photos per crop and source:",
            per_source.to_string(),
            "",
            "per class:",
            per_class.to_string(),
            "",
            f"classes without any field photo ({len(missing)}): {', '.join(missing)}",
            f"classes with fewer than {THIN_TEST_IMAGES} test photos: {', '.join(thin)}",
        ]
    )


def locate_plantvillage_zip(zip_path: Path | None) -> Path:
    if zip_path is not None:
        return zip_path
    from huggingface_hub import hf_hub_download

    return Path(hf_hub_download(PLANTVILLAGE_REPO, "data.zip", repo_type="dataset"))


def apply_cleaning(
    images: pd.DataFrame, cleaning: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Drop the photos clean_field_data.py rejected and tag the rest with their scene cluster.

    Photos of one scene (look-alikes below the duplicate threshold) share a scene_key, so they
    always land in the same split.
    """
    verdict = cleaning.set_index("path")
    if not set(images["path"]) <= set(verdict.index):
        raise SystemExit("some photos are missing in field_cleaning.csv: run clean_field_data.py")
    reason = images["path"].map(verdict["reason"]).fillna("")
    cluster = images["path"].map(verdict["cluster"])
    kept = images[reason == ""].reset_index(drop=True)
    kept["scene_key"] = "scene:" + cluster[reason == ""].astype(int).astype(str).to_numpy()
    return kept, images[reason != ""].assign(reason=reason[reason != ""])


def remove_plantvillage_copies(
    images: pd.DataFrame, reference: np.ndarray, max_distance: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Drop field photos that are within max_distance bits of a PlantVillage photo."""
    nearest = nearest_distances(images["dhash"].to_numpy(dtype=np.uint64), reference)
    log.info(
        "closest PlantVillage photo, bits apart (0..%d): %s",
        PLANTVILLAGE_MAX_DISTANCE + HISTOGRAM_MARGIN,
        np.bincount(
            np.minimum(nearest, PLANTVILLAGE_MAX_DISTANCE + HISTOGRAM_MARGIN),
            minlength=PLANTVILLAGE_MAX_DISTANCE + HISTOGRAM_MARGIN + 1,
        ).tolist(),
    )
    is_copy = nearest <= max_distance
    return images[~is_copy].reset_index(drop=True), images[is_copy].assign(
        reason="plantvillage_overlap"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--plantvillage-zip", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    class_map = load_class_map()
    listed = list_source_images(class_map, args.seed)
    log.info("photos in mapped folders: %s", listed["source"].value_counts().to_dict())
    images, excluded = add_features(listed)
    reference = plantvillage_hashes(
        locate_plantvillage_zip(args.plantvillage_zip), PLANTVILLAGE_SPLITS, PLANTVILLAGE_HASH_CACHE
    )
    images, copies = remove_plantvillage_copies(images, reference, PLANTVILLAGE_MAX_DISTANCE)
    images, conflicts = remove_conflicting_labels(images, CONFLICT_MAX_DISTANCE)
    images, cleaned = apply_cleaning(images, pd.read_csv(CLEANING, keep_default_na=False))
    excluded = pd.concat([excluded, copies, conflicts, cleaned])
    log.info("excluded: %s", excluded["reason"].value_counts().to_dict())

    train, test = build_manifests(images, args.seed)
    train.to_csv(TRAIN_MANIFEST, index=False)
    test.to_csv(TEST_MANIFEST, index=False)
    excluded[["path", "source", "source_class", "reason"]].sort_values("path").to_csv(
        EXCLUDED_MANIFEST, index=False
    )
    report = distribution_report(train, test, pd.read_csv(LABELS))
    DISTRIBUTION_REPORT.write_text(report + "\n", encoding="utf-8")
    log.info("\n%s", report)


if __name__ == "__main__":
    main()

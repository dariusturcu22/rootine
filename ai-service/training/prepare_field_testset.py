"""Build the field-photo manifests: field_train (about 70 %) and field_test (about 30 %).

The PlantVillage photos are taken in a studio, so a model can score 99 % on them and still fail
in a field. This script turns real field photos (PlantDoc, CC BY 4.0) into two disjoint
manifests, so a model can be fine-tuned on field_train and measured on field_test.

What it does, in order:
  1. Maps every PlantDoc folder to a class_id of labels.csv (training/field_class_map.csv).
     Crops with a single class are left out, because the service does not diagnose them.
  2. Removes unreadable files and exact duplicates (same SHA-256).
  3. Removes photos that are near-copies of a PlantVillage photo (dhash), so the field test
     cannot be solved by memorising studio photos.
  4. Puts near-identical field photos into one group and splits whole groups, class by class, so
     the same photo never sits in both splits.
  5. Gives every field_train photo a cross-validation fold, so thresholds can be tuned without
     touching field_test.

Run from the ai-service folder, after prepare_plantvillage.py:
    python training/prepare_field_testset.py
The PlantDoc photos must be in training/datasets/plantdoc_raw (python training/fetch_plantdoc.py).
Images stay out of Git; the manifests are committed. Manifest paths are relative to
training/datasets.
"""

import argparse
import hashlib
import io
import itertools
import logging
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "training" / "datasets"
LABELS = ROOT / "models" / "plant-v1" / "labels.csv"
CLASS_MAP = ROOT / "training" / "field_class_map.csv"
PLANTDOC_DIR = DATASETS / "plantdoc_raw"
PLANTVILLAGE_SPLITS = DATASETS / "splits_all_38c.csv"
PLANTVILLAGE_HASH_CACHE = DATASETS / "plantvillage_dhash.npy"
TRAIN_MANIFEST = DATASETS / "field_train_manifest.csv"
TEST_MANIFEST = DATASETS / "field_test_manifest.csv"
EXCLUDED_MANIFEST = DATASETS / "field_excluded_manifest.csv"
DISTRIBUTION_REPORT = DATASETS / "field_class_distribution.txt"

PLANTVILLAGE_REPO = "mohanty/PlantVillage"
SOURCE_DATASET = "PlantDoc"
SOURCE_LICENSE = "CC BY 4.0"
SOURCE_URL = "https://github.com/pratikkayal/PlantDoc-Dataset"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
PLANTDOC_SPLITS = ("train", "test")

SEED = 42
TEST_FRACTION = 0.30
FOLD_COUNT = 5
HASH_BITS = 64
GROUP_MAX_DISTANCE = 3
PLANTVILLAGE_MAX_DISTANCE = 6
MIN_GROUPS_TO_SPLIT = 2
MIN_CLASSES_FOR_DIAGNOSIS = 2
HISTOGRAM_MARGIN = 6
THIN_TEST_IMAGES = 10
PROGRESS_STEP = 5000

TRAIN = "field_train"
TEST = "field_test"
SPLIT_SALT = 0
FOLD_SALT = 1

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("prepare_field_testset")


def load_class_map(labels_path: Path = LABELS, map_path: Path = CLASS_MAP) -> pd.DataFrame:
    """Read the PlantDoc -> labels.csv mapping and check it against labels.csv."""
    labels = pd.read_csv(labels_path)
    class_map = pd.read_csv(map_path, keep_default_na=False)
    unknown = set(class_map["class_id"]) - set(labels["class_id"])
    if unknown:
        raise ValueError(f"class_id not in labels.csv: {sorted(unknown)}")
    if class_map["plantdoc_class"].duplicated().any():
        raise ValueError("a PlantDoc class is listed twice in the class map")
    if not set(class_map["include"]) <= {"yes", "no"}:
        raise ValueError("the include column must be yes or no")
    merged = class_map.merge(labels[["class_id", "crop", "disease"]], on="class_id")
    classes_per_crop = labels.groupby("crop")["class_id"].count()
    merged["crop_supported"] = merged["crop"].map(classes_per_crop) >= MIN_CLASSES_FOR_DIAGNOSIS
    wrongly_included = merged[(merged["include"] == "yes") & ~merged["crop_supported"]]
    if not wrongly_included.empty:
        raise ValueError(f"single-class crops cannot be included: {list(wrongly_included['crop'])}")
    return merged[merged["include"] == "yes"].reset_index(drop=True)


def list_plantdoc_images(plantdoc_dir: Path, class_map: pd.DataFrame) -> pd.DataFrame:
    """List the image files of every mapped PlantDoc folder. Path is relative to DATASETS."""
    rows = []
    for original_split in PLANTDOC_SPLITS:
        for class_row in class_map.itertuples():
            folder = plantdoc_dir / original_split / class_row.plantdoc_class
            if not folder.is_dir():
                continue
            for file in sorted(folder.iterdir()):
                if file.suffix.lower() in IMAGE_EXTENSIONS:
                    rows.append(
                        {
                            "path": file.relative_to(DATASETS).as_posix(),
                            "plantdoc_class": class_row.plantdoc_class,
                            "class_id": class_row.class_id,
                            "crop": class_row.crop,
                            "disease": class_row.disease,
                            "original_split": original_split,
                        }
                    )
    return pd.DataFrame(rows)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dhash_value(image: Image.Image) -> int:
    """64-bit dhash of the grey image, the same function as prepare_plantvillage.py."""
    import imagehash

    return int(str(imagehash.dhash(image.convert("L"))), 16)


def read_field_features(path: Path) -> tuple[str, int] | None:
    """Return (sha256, dhash) of an image file, or None if the file cannot be read."""
    try:
        with Image.open(path) as image:
            return file_sha256(path), dhash_value(image)
    except (OSError, Image.DecompressionBombError):
        return None


def add_features(images: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Add sha256 and dhash. Return (kept images, excluded images with a reason)."""
    features = [read_field_features(DATASETS / path) for path in images["path"]]
    unreadable = pd.Series([feature is None for feature in features], index=images.index)
    kept = images[~unreadable].copy()
    readable = [feature for feature in features if feature is not None]
    kept["sha256"] = [sha for sha, _ in readable]
    kept["dhash"] = np.array([value for _, value in readable], dtype=np.uint64)
    duplicate = kept["sha256"].duplicated(keep="first")
    excluded = pd.concat(
        [
            images[unreadable].assign(reason="unreadable"),
            kept[duplicate].assign(reason="duplicate_sha256"),
        ]
    )
    return kept[~duplicate].reset_index(drop=True), excluded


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


def group_near_duplicates(hashes: list[int], max_distance: int) -> list[int]:
    """Group hashes that are within max_distance bits of each other (also through a chain).

    Two hashes that differ in at most max_distance bits are identical in at least one of
    max_distance + 1 slices, so comparing only inside slice buckets finds every pair.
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
    return [find_root(parent, index) for index in range(len(hashes))]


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
    images["group_id"] = group_near_duplicates(hashes, GROUP_MAX_DISTANCE)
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
    images["source_dataset"] = SOURCE_DATASET
    images["license"] = SOURCE_LICENSE
    images["source_url"] = SOURCE_URL
    images = images.drop(columns=["dhash"]).sort_values("path").reset_index(drop=True)
    return images[images["split"] == TRAIN], images[images["split"] == TEST].drop(columns="fold")


def distribution_report(train: pd.DataFrame, test: pd.DataFrame, labels: pd.DataFrame) -> str:
    """Counts per crop and per class, and the classes that have no or few field test photos."""
    both = pd.concat([train, test])
    per_crop = pd.crosstab(both["crop"], both["split"]).reindex(columns=[TRAIN, TEST], fill_value=0)
    per_class = pd.crosstab(both["class_id"], both["split"]).reindex(
        index=labels["class_id"], columns=[TRAIN, TEST], fill_value=0
    )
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
    parser.add_argument("--plantdoc-dir", type=Path, default=PLANTDOC_DIR)
    parser.add_argument("--plantvillage-zip", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    class_map = load_class_map()
    listed = list_plantdoc_images(args.plantdoc_dir, class_map)
    log.info("PlantDoc photos in mapped folders: %d", len(listed))
    images, excluded = add_features(listed)
    reference = plantvillage_hashes(
        locate_plantvillage_zip(args.plantvillage_zip), PLANTVILLAGE_SPLITS, PLANTVILLAGE_HASH_CACHE
    )
    images, copies = remove_plantvillage_copies(images, reference, PLANTVILLAGE_MAX_DISTANCE)
    excluded = pd.concat([excluded, copies])
    log.info("excluded: %s", excluded["reason"].value_counts().to_dict())

    train, test = build_manifests(images, args.seed)
    train.to_csv(TRAIN_MANIFEST, index=False)
    test.to_csv(TEST_MANIFEST, index=False)
    excluded[["path", "plantdoc_class", "reason"]].sort_values("path").to_csv(
        EXCLUDED_MANIFEST, index=False
    )
    report = distribution_report(train, test, pd.read_csv(LABELS))
    DISTRIBUTION_REPORT.write_text(report + "\n", encoding="utf-8")
    log.info("\n%s", report)


if __name__ == "__main__":
    main()

"""Build a new, leak-free field benchmark manifest from sources unused in fine-tuning.

Sources (none used in PlantVillage training or field_train_manifest.csv):
  - plantcity           PlantCity test split (Mendeley w8kh2xkspx, CC BY-NC 4.0)
  - mendeley_tomato     Tomato Leaf Disease Dataset (Mendeley zfv4jj7855, CC BY 4.0)
  - potato_bari         Potato Leaf Disease Dataset at BARI (Mendeley d5b3fzpw3g, CC BY 4.0)
  - strawberry_mendeley Strawberry Disease Dataset (Mendeley 4gnywgrdcb, CC BY 4.0)
  - inaturalist         iNaturalist Research-Grade observations (CC0 / CC-BY / CC-BY-NC)

Leakage & deduplication checks:
  1. Removes unreadable, tiny, grayscale, or white-background images.
  2. Excludes exact SHA-256 matches against field_train_manifest.csv and within the benchmark.
  3. Excludes perceptual near-duplicates (imagehash.dhash, Hamming <= 6) against all
     PlantVillage splits (splits_all_38c.csv), caching hashes to plantvillage_dhash.npy.
  4. Deduplicates near-identical images within the benchmark (imagehash.dhash, Hamming <= 4).

Run from the ai-service folder:
    python training/prepare_field_benchmark.py --fetch-inat
"""

import argparse
import hashlib
import io
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import httpx
import imagehash
import numpy as np
import pandas as pd
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "training" / "datasets"
BENCHMARK_RAW = DATASETS / "benchmark_raw"
LABELS_CSV = ROOT / "models" / "plant-v1" / "labels.csv"
PLANTVILLAGE_SPLITS = DATASETS / "splits_all_38c.csv"
PLANTVILLAGE_IMAGES = DATASETS / "images"
PLANTVILLAGE_HASH_CACHE = DATASETS / "plantvillage_dhash.npy"
FIELD_TRAIN_MANIFEST = DATASETS / "field_train_manifest.csv"
BENCHMARK_MANIFEST = DATASETS / "field_benchmark_manifest.csv"
BENCHMARK_REPORT = DATASETS / "field_benchmark_distribution.txt"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
UUID_PREFIX_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-", re.I)

SEED = 42
MAX_PER_SOURCE_CLASS = 60
MIN_IMAGE_SIDE = 64
MAX_SIDE_PX = 640
JPEG_QUALITY = 90
GRAYSCALE_CHANNEL_SPAN = 15
GRAYSCALE_SAT_THRESHOLD = 0.03
WHITE_BG_SHARE = 0.85
WHITE_BG_LUMA = 240
PV_MAX_DHASH_DIST = 6
BENCHMARK_MAX_DHASH_DIST = 4
HASH_BITS = 64
INAT_TIMEOUT_SECONDS = 30
INAT_PER_PAGE = 50
INAT_MAX_PHOTOS_PER_CLASS = 50
ROTATE_ANGLES = (90, 180, 270)
HASH_WORKERS = 8

INAT_LICENSE_MAP = {
    "cc0": "CC0 1.0",
    "cc-by": "CC BY 4.0",
    "cc-by-nc": "CC BY-NC 4.0",
}

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("prepare_field_benchmark")
logging.getLogger("httpx").setLevel(logging.WARNING)


@dataclass(frozen=True)
class BenchmarkSource:
    """Metadata and folder-to-class mapping for a benchmark dataset source."""

    source: str
    source_dataset: str
    license: str
    source_url: str
    root_dir: str
    class_folders: dict[str, int]
    skip_prefixes: tuple[str, ...] = ()
    skip_plantvillage_names: bool = False


SOURCES: tuple[BenchmarkSource, ...] = (
    BenchmarkSource(
        source="plantcity",
        source_dataset="PlantCity (test split)",
        license="CC BY-NC 4.0",
        source_url="https://data.mendeley.com/datasets/w8kh2xkspx",
        root_dir="benchmark_raw/plantcity_test/test",
        class_folders={
            "Apple Normal": 3,
            "Cherry Normal leaf": 6,
            "Corn gray leaf spot": 7,
            "Corn Normal leaf": 10,
            "Grape Normal_leaf": 14,
            "tomato_bacterial_spot": 28,
            "tomato_early_blight": 29,
            "tomato_late_blight": 30,
            "tomato_leaf_mold": 31,
            "tomato_septoria_leaf": 32,
            "tomato spider mites": 33,
            "tomato_leaf_curl": 35,
            "tomato_healthy_leaf": 37,
        },
    ),
    BenchmarkSource(
        source="mendeley_tomato",
        source_dataset="Tomato Leaf Disease Dataset (Mendeley zfv4jj7855)",
        license="CC BY 4.0",
        source_url="https://data.mendeley.com/datasets/zfv4jj7855",
        root_dir="benchmark_raw/mendeley_tomato_rare/TomatoDataset",
        class_folders={
            "Tomato___Bacterial_spot": 28,
            "Tomato___Early_blight": 29,
            "Tomato___Late_blight": 30,
            "Tomato___Leaf_Mold": 31,
            "Tomato___Spider_mites Two-spotted_spider_mite": 33,
            "Tomato___Target_Spot": 34,
            "Tomato___Tomato_Yellow_Leaf_Curl_Virus": 35,
            "Tomato___healthy": 37,
        },
        skip_plantvillage_names=True,
    ),
    BenchmarkSource(
        source="potato_bari",
        source_dataset="Potato Leaf Disease Dataset (BARI)",
        license="CC BY 4.0",
        source_url="https://data.mendeley.com/datasets/d5b3fzpw3g",
        root_dir="benchmark_raw/potato_bari/Potato Leaf Disease Dataset",
        class_folders={
            "Fungal Late Blight": 21,
            "Healthy": 22,
        },
        skip_prefixes=("aug_",),
    ),
    BenchmarkSource(
        source="strawberry_mendeley",
        source_dataset="Crop disease Strawberry disease (Mendeley 4gnywgrdcb)",
        license="CC BY 4.0",
        source_url="https://data.mendeley.com/datasets/4gnywgrdcb",
        root_dir="benchmark_raw/strawberry_mendeley/草莓病虫害数据集/初始数据集",
        class_folders={
            "正常植株": 27,
        },
    ),
    BenchmarkSource(
        source="pepper_mendeley",
        source_dataset="Pepper Bell Leaf Disease Dataset (Mendeley w9drvtxg9g)",
        license="CC BY 4.0",
        source_url="https://data.mendeley.com/datasets/w9drvtxg9g",
        root_dir="benchmark_raw/pepper_mendeley",
        class_folders={
            "healthy": 19,
        },
    ),
    BenchmarkSource(
        source="corn_hf",
        source_dataset="Corn or Maize Leaf Disease Dataset (HuggingFace Spitblaze)",
        license="CC BY 4.0",
        source_url="https://huggingface.co/datasets/Spitblaze/Corn_or_Maize_Leaf_Disease_Dataset",
        root_dir="benchmark_raw/corn_hf",
        class_folders={
            "Common_Rust": 8,
            "Blight": 9,
        },
    ),
    BenchmarkSource(
        source="tomato_sylhet",
        source_dataset="Tomato Leaf Diseases Detect (Sylhet / Roboflow Public Domain)",
        license="CC0 1.0",
        source_url="https://github.com/RKIzmailov/tomato-leaf-diseases-detection",
        root_dir="benchmark_raw",
        class_folders={
            "tomato_target_spot_sylhet": 34,
        },
    ),
    BenchmarkSource(
        source="bugwood",
        source_dataset="Bugwood / IPMImages",
        license="CC BY 3.0 US",
        source_url="https://www.ipmimages.org",
        root_dir="benchmark_raw/bugwood",
        class_folders={
            "peach_bacterial_spot": 16,
            "pepper_bacterial_spot": 18,
            "potato_early_blight": 20,
            "tomato_target_spot": 34,
        },
    ),
)

INAT_QUERIES: tuple[dict[str, str | int], ...] = (
    {"folder": "apple_scab", "class_id": 0, "taxon_name": "Venturia inaequalis"},
    {
        "folder": "apple_cedar_apple_rust",
        "class_id": 2,
        "taxon_name": "Gymnosporangium juniperi-virginianae",
        "month": "7,8,9",
    },
    {"folder": "cherry_powdery_mildew", "class_id": 5, "taxon_name": "Podosphaera clandestina"},
    {"folder": "corn_common_rust", "class_id": 8, "taxon_name": "Puccinia sorghi"},
    {"folder": "corn_northern_leaf_blight", "class_id": 9, "taxon_name": "Exserohilum turcicum"},
    {"folder": "grape_black_rot", "class_id": 11, "taxon_name": "Phyllosticta ampelicida"},
    {"folder": "peach_healthy", "class_id": 17, "taxon_name": "Prunus persica"},
    {"folder": "potato_early_blight", "class_id": 20, "taxon_name": "Alternaria solani"},
    {"folder": "potato_late_blight", "class_id": 21, "taxon_name": "Phytophthora infestans"},
    {"folder": "potato_healthy", "class_id": 22, "taxon_name": "Solanum tuberosum"},
    {"folder": "strawberry_leaf_scorch", "class_id": 26, "taxon_name": "Diplocarpon earlianum"},
)


def shrunk_jpeg(raw_bytes: bytes) -> bytes:
    """Decode, orient, resize to MAX_SIDE_PX, and re-encode as RGB JPEG."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
        return buf.getvalue()


def fetch_inaturalist(output_root: Path) -> None:
    """Download research-grade CC-licensed field photos from iNaturalist."""
    output_root.mkdir(parents=True, exist_ok=True)
    meta_path = output_root / "metadata.json"
    records: dict[str, dict[str, str]] = (
        json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    )
    for query in INAT_QUERIES:
        folder = str(query["folder"])
        target_dir = output_root / folder
        target_dir.mkdir(parents=True, exist_ok=True)
        existing = list(target_dir.glob("*.jpg"))
        if len(existing) >= INAT_MAX_PHOTOS_PER_CLASS:
            log.info("inaturalist %s: already %d photos", folder, len(existing))
            continue
        params: dict[str, str | int] = {
            "taxon_name": str(query["taxon_name"]),
            "quality_grade": "research",
            "photos": "true",
            "license": "cc0,cc-by,cc-by-nc",
            "per_page": INAT_PER_PAGE,
        }
        if "month" in query:
            params["month"] = str(query["month"])
        reply = httpx.get(
            "https://api.inaturalist.org/v1/observations",
            params=params,
            timeout=INAT_TIMEOUT_SECONDS,
        )
        reply.raise_for_status()
        observations = reply.json().get("results", [])
        saved = len(existing)
        for obs in observations:
            if saved >= INAT_MAX_PHOTOS_PER_CLASS:
                break
            photos = obs.get("photos") or []
            if not photos:
                continue
            photo = photos[0]
            license_code = str(photo.get("license_code") or "").lower()
            if license_code not in INAT_LICENSE_MAP:
                continue
            url = str(photo.get("url") or "").replace("square", "medium")
            if not url:
                continue
            filename = f"inat_{obs['id']}.jpg"
            dest = target_dir / filename
            if not dest.exists():
                img_reply = httpx.get(url, follow_redirects=True, timeout=INAT_TIMEOUT_SECONDS)
                img_reply.raise_for_status()
                dest.write_bytes(shrunk_jpeg(img_reply.content))
            rel_key = f"{folder}/{filename}"
            records[rel_key] = {
                "license": INAT_LICENSE_MAP[license_code],
                "source_url": f"https://www.inaturalist.org/observations/{obs['id']}",
            }
            saved += 1
        log.info("inaturalist %s: %d photos", folder, saved)
    meta_path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def dhash_uint64(image_path: Path) -> int | None:
    """Compute 64-bit perceptual dhash using imagehash.dhash, or None if invalid."""
    try:
        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            digest = imagehash.dhash(img, hash_size=8)
        return int(str(digest), 16)
    except OSError:
        return None


def image_quality_reason(image_path: Path) -> str | None:
    """Return a rejection reason if unreadable, tiny, grayscale, or white-background."""
    try:
        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            width, height = img.size
            if min(width, height) < MIN_IMAGE_SIDE:
                return "too_small"
            arr = np.asarray(img, dtype=np.uint8)
    except OSError:
        return "unreadable"
    channel_span = arr.max(axis=2).astype(np.int16) - arr.min(axis=2).astype(np.int16)
    if float((channel_span > GRAYSCALE_CHANNEL_SPAN).mean()) < GRAYSCALE_SAT_THRESHOLD:
        return "grayscale"
    luma = arr.mean(axis=2)
    if float((luma >= WHITE_BG_LUMA).mean()) >= WHITE_BG_SHARE:
        return "white_background"
    return None


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_plantvillage_hashes() -> np.ndarray:
    """Compute or load cached uint64 dhashes for all PlantVillage images."""
    if PLANTVILLAGE_HASH_CACHE.exists():
        cached = np.load(PLANTVILLAGE_HASH_CACHE)
        log.info("loaded %d cached PlantVillage dhashes", len(cached))
        return cached
    splits = pd.read_csv(PLANTVILLAGE_SPLITS)
    paths = [PLANTVILLAGE_IMAGES / rel for rel in splits["path"]]
    log.info("computing imagehash.dhash for %d PlantVillage photos...", len(paths))
    with ThreadPoolExecutor(max_workers=HASH_WORKERS) as pool:
        hashes = [h for h in pool.map(dhash_uint64, paths) if h is not None]
    arr = np.array(hashes, dtype=np.uint64)
    np.save(PLANTVILLAGE_HASH_CACHE, arr)
    log.info("cached %d PlantVillage dhashes to %s", len(arr), PLANTVILLAGE_HASH_CACHE)
    return arr


HASH_BYTES = 8
BYTE_VALUES = 256
POPCOUNT_LUT = np.array([bin(i).count("1") for i in range(BYTE_VALUES)], dtype=np.uint8)


def min_hamming_distance(target: int, reference: np.ndarray) -> int:
    """Minimum bitwise Hamming distance between target uint64 and reference array."""
    if len(reference) == 0:
        return HASH_BITS
    xor = np.bitwise_xor(reference, np.uint64(target))
    popcount = POPCOUNT_LUT[xor.view(np.uint8)].reshape(-1, HASH_BYTES).sum(axis=1)
    return int(popcount.min())


def _collect_inat_candidates(
    label_lookup: dict[int, dict[str, str]],
) -> list[dict[str, object]]:
    inat_root = BENCHMARK_RAW / "inaturalist"
    inat_meta_path = inat_root / "metadata.json"
    if not inat_meta_path.exists():
        return []
    inat_meta = json.loads(inat_meta_path.read_text(encoding="utf-8"))
    candidates: list[dict[str, object]] = []
    for query in INAT_QUERIES:
        folder = str(query["folder"])
        class_id = int(query["class_id"])
        folder_path = inat_root / folder
        if not folder_path.exists():
            continue
        meta = label_lookup[class_id]
        for file in sorted(folder_path.glob("*.jpg")):
            info = inat_meta.get(f"{folder}/{file.name}", {})
            candidates.append(
                {
                    "path": file.relative_to(DATASETS).as_posix(),
                    "source": "inaturalist",
                    "source_dataset": "iNaturalist Research Grade",
                    "license": info.get("license", "CC BY-NC 4.0"),
                    "source_url": info.get("source_url", "https://www.inaturalist.org"),
                    "source_class": folder,
                    "class_id": class_id,
                    "crop": meta["crop"],
                    "disease": meta["disease"],
                }
            )
    return candidates


def collect_candidates(labels_df: pd.DataFrame) -> list[dict[str, object]]:
    """Collect candidate image records from all configured benchmark sources."""
    label_lookup = labels_df.set_index("class_id")[["crop", "disease"]].to_dict("index")
    rng = np.random.default_rng(SEED)
    candidates: list[dict[str, object]] = []

    for src in SOURCES:
        root = DATASETS / src.root_dir
        if not root.exists():
            log.warning("missing source root: %s", root)
            continue
        for folder, class_id in src.class_folders.items():
            folder_path = root / folder
            if not folder_path.exists():
                continue
            files = sorted(
                f
                for f in folder_path.iterdir()
                if f.is_file()
                and f.suffix.lower() in IMAGE_EXTENSIONS
                and not any(f.name.startswith(pref) for pref in src.skip_prefixes)
                and not (
                    src.skip_plantvillage_names
                    and (UUID_PREFIX_RE.match(f.name) or "___" in f.name)
                )
            )
            if len(files) > MAX_PER_SOURCE_CLASS:
                idx = sorted(rng.choice(len(files), size=MAX_PER_SOURCE_CLASS, replace=False))
                files = [files[i] for i in idx]
            meta = label_lookup[class_id]
            for file in files:
                candidates.append(
                    {
                        "path": file.relative_to(DATASETS).as_posix(),
                        "source": src.source,
                        "source_dataset": src.source_dataset,
                        "license": src.license,
                        "source_url": src.source_url,
                        "source_class": folder,
                        "class_id": class_id,
                        "crop": meta["crop"],
                        "disease": meta["disease"],
                    }
                )

    candidates.extend(_collect_inat_candidates(label_lookup))
    return candidates


def _inspect_candidate(
    item: dict[str, object],
) -> tuple[dict[str, object], str | None, str, tuple[int, ...] | None]:
    """Read image once, returning (item, quality_reason, sha256, oriented_dhashes)."""
    full_path = DATASETS / str(item["path"])
    raw = full_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            if min(img.size) < MIN_IMAGE_SIDE:
                return item, "too_small", sha, None
            img.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX), Image.Resampling.BILINEAR)
            arr = np.asarray(img, dtype=np.uint8)
            channel_span = arr.max(axis=2).astype(np.int16) - arr.min(axis=2).astype(np.int16)
            if float((channel_span > GRAYSCALE_CHANNEL_SPAN).mean()) < GRAYSCALE_SAT_THRESHOLD:
                return item, "grayscale", sha, None
            luma = arr.mean(axis=2)
            if float((luma >= WHITE_BG_LUMA).mean()) >= WHITE_BG_SHARE:
                return item, "white_background", sha, None
            variants = (
                img,
                ImageOps.mirror(img),
                ImageOps.flip(img),
                *(img.rotate(angle, expand=True) for angle in ROTATE_ANGLES),
            )
            digests = tuple(
                int(str(imagehash.dhash(v, hash_size=HASH_BYTES)), 16) for v in variants
            )
            return item, None, sha, digests
    except OSError:
        return item, "unreadable", sha, None


def deduplicate_and_filter(
    candidates: list[dict[str, object]], pv_hashes: np.ndarray, train_sha256: set[str]
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Filter quality issues, check PlantVillage/train leaks (with flips/rotations), and dedup."""
    kept: list[dict[str, object]] = []
    seen_sha256: set[str] = set(train_sha256)
    kept_hashes: list[int] = []
    stats: dict[str, int] = {
        "candidates": len(candidates),
        "quality_rejected": 0,
        "sha256_duplicate_or_leak": 0,
        "plantvillage_dhash_leak": 0,
        "internal_dhash_duplicate": 0,
        "kept": 0,
    }

    with ThreadPoolExecutor(max_workers=HASH_WORKERS) as pool:
        inspected = list(pool.map(_inspect_candidate, candidates))

    for item, reason, sha, digests in inspected:
        if reason is not None or digests is None:
            stats["quality_rejected"] += 1
            continue
        if sha in seen_sha256:
            stats["sha256_duplicate_or_leak"] += 1
            continue
        if any(min_hamming_distance(d, pv_hashes) <= PV_MAX_DHASH_DIST for d in digests):
            stats["plantvillage_dhash_leak"] += 1
            continue
        primary_digest = digests[0]
        if kept_hashes:
            kept_arr = np.array(kept_hashes, dtype=np.uint64)
            if any(min_hamming_distance(d, kept_arr) <= BENCHMARK_MAX_DHASH_DIST for d in digests):
                stats["internal_dhash_duplicate"] += 1
                continue
        seen_sha256.add(sha)
        kept_hashes.append(primary_digest)
        item["sha256"] = sha
        item["dhash"] = f"{primary_digest:016x}"
        item["split"] = "field_benchmark"
        kept.append(item)

    stats["kept"] = len(kept)
    return pd.DataFrame(kept), stats


def write_distribution_report(df: pd.DataFrame, stats: dict[str, int]) -> None:
    """Write a human-readable summary of sources, licenses, and class counts."""
    lines = [
        "Field benchmark dataset distribution",
        "==================================",
        f"Total kept: {stats['kept']} (from {stats['candidates']} candidates)",
        f"Quality rejected: {stats['quality_rejected']}",
        f"SHA-256 duplicates / train leaks: {stats['sha256_duplicate_or_leak']}",
        f"PlantVillage dhash leaks (<= {PV_MAX_DHASH_DIST}): {stats['plantvillage_dhash_leak']}",
        f"Internal dhash duplicates (<= {BENCHMARK_MAX_DHASH_DIST}): "
        f"{stats['internal_dhash_duplicate']}",
        "",
        "By source and license:",
    ]
    for (source, lic), group in df.groupby(["source", "license"]):
        lines.append(f"  {source:22s} ({lic:12s}): {len(group)}")
    lines.extend(["", "By crop:"])
    for crop, group in df.groupby("crop"):
        lines.append(f"  {crop:14s}: {len(group)}")
    lines.extend(["", "By class_id:"])
    for (cid, crop, disease), group in df.groupby(["class_id", "crop", "disease"]):
        lines.append(f"  {cid:2d} {crop:12s} {disease:42s}: {len(group)}")
    BENCHMARK_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fetch-inat", action="store_true", help="fetch iNaturalist photos")
    args = parser.parse_args()

    if args.fetch_inat:
        fetch_inaturalist(BENCHMARK_RAW / "inaturalist")

    labels_df = pd.read_csv(LABELS_CSV)
    train_sha = set(pd.read_csv(FIELD_TRAIN_MANIFEST)["sha256"].astype(str))
    pv_hashes = load_plantvillage_hashes()
    candidates = collect_candidates(labels_df)
    log.info("collected %d candidate photos", len(candidates))
    df, stats = deduplicate_and_filter(candidates, pv_hashes, train_sha)
    df.to_csv(BENCHMARK_MANIFEST, index=False)
    write_distribution_report(df, stats)
    log.info("wrote %s (%d photos): %s", BENCHMARK_MANIFEST, len(df), stats)


if __name__ == "__main__":
    main()

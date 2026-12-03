"""Download three more field photo sets into training/datasets/extra_raw.

Run from the ai-service folder, before prepare_field_testset.py:
    python training/fetch_more_sources.py

  plant_pathology  Apple leaves from an orchard (Plant Pathology 2021, Cornell), healthy, scab and
                   rust. Only photos with exactly one label are kept. The HF mirror is split into
                   parquet files of about 480 MB; PARQUET_FILES of them are enough.
                   https://huggingface.co/datasets/timm/plant-pathology-2021
  cherry_kg        CherryLeaf-KG: healthy cherry leaves from three farms in Kyrgyzstan (CC BY 4.0).
                   https://data.mendeley.com/datasets/wp3b6pz9gc
  tomato_pk        Raw part of "Tomato Leaf Disease Classification Dataset in Pakistan" (CC BY 4.0).
                   The augmented part is skipped: it repeats the raw photos in train and test.
                   https://data.mendeley.com/datasets/3mbnb82mxd
  plantdoc_curated Healthy pepper and tomato photos picked by eye from PlantDoc and listed in
                   plantdoc_curated.csv (run fetch_plantdoc.py first).
"""

import logging
import shutil
import zipfile
from pathlib import Path, PurePosixPath

import httpx
import pandas as pd
from fetch_maize_sa import shrunk_jpeg

EXTRA_DIR = Path(__file__).resolve().parent / "datasets" / "extra_raw"
CURATED_LIST = Path(__file__).resolve().parent / "plantdoc_curated.csv"
TIMEOUT_SECONDS = 3000
MAX_PER_CLASS = 300
SEED = 42

PLANT_PATHOLOGY_URL = (
    "https://huggingface.co/datasets/timm/plant-pathology-2021/resolve/main/data/"
    "train-{index:05d}-of-00030.parquet"
)
PARQUET_FILES = 4
PLANT_PATHOLOGY_CLASSES = {"healthy": "healthy", "scab": "scab", "rust": "rust"}
CHERRY_URL = (
    "https://data.mendeley.com/public-files/datasets/wp3b6pz9gc/files/"
    "6130dbe3-750c-41d8-b15e-c2730f9e8d93/file_downloaded"
)
CHERRY_HEALTHY_FOLDER = "Soglom - Healthy (Uniform green, disease-free leaf)"
TOMATO_URL = (
    "https://data.mendeley.com/public-files/datasets/3mbnb82mxd/files/"
    "4844fda3-b66b-4b2a-bd83-775c0da974ea/file_downloaded"
)
TOMATO_RAW_MARKER = "Dataset (raw)"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fetch_more_sources")
logging.getLogger("httpx").setLevel(logging.WARNING)


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", url, follow_redirects=True, timeout=TIMEOUT_SECONDS) as reply:
        reply.raise_for_status()
        with target.open("wb") as file:
            for chunk in reply.iter_bytes():
                file.write(chunk)


def save_photo(data: bytes, target: Path) -> None:
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(shrunk_jpeg(data))


def fetch_plant_pathology() -> None:
    destination = EXTRA_DIR / "plant_pathology"
    kept: dict[str, int] = {}
    for index in range(PARQUET_FILES):
        parquet = EXTRA_DIR / f"plant_pathology_{index}.parquet"
        download(PLANT_PATHOLOGY_URL.format(index=index), parquet)
        table = pd.read_parquet(parquet)
        for _, row in table.iterrows():
            names = list(row["label_names"])
            if len(names) != 1 or names[0] not in PLANT_PATHOLOGY_CLASSES:
                continue
            folder = PLANT_PATHOLOGY_CLASSES[names[0]]
            if kept.get(folder, 0) >= MAX_PER_CLASS:
                continue
            image_id = Path(str(row["image_id"])).stem
            save_photo(row["image"]["bytes"], destination / folder / f"{image_id}.jpg")
            kept[folder] = kept.get(folder, 0) + 1
        parquet.unlink()
        log.info("plant_pathology after file %d: %s", index, kept)


def fetch_cherry() -> None:
    archive_file = EXTRA_DIR / "cherry_kg.zip"
    download(CHERRY_URL, archive_file)
    with zipfile.ZipFile(archive_file) as archive:
        for info in archive.infolist():
            parts = PurePosixPath(info.filename).parts
            if info.is_dir() or CHERRY_HEALTHY_FOLDER not in parts:
                continue
            name = PurePosixPath(info.filename).with_suffix(".jpg").name
            save_photo(archive.read(info), EXTRA_DIR / "cherry_kg" / "healthy" / name)
    archive_file.unlink()
    log.info("cherry_kg: %d healthy photos", len(list((EXTRA_DIR / "cherry_kg").rglob("*.jpg"))))


def fetch_tomato() -> None:
    archive_file = EXTRA_DIR / "tomato_pk.zip"
    download(TOMATO_URL, archive_file)
    with zipfile.ZipFile(archive_file) as archive:
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir() or TOMATO_RAW_MARKER not in info.filename:
                continue
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            save_photo(
                archive.read(info), EXTRA_DIR / "tomato_pk" / path.parent.name / f"{path.stem}.jpg"
            )
    archive_file.unlink()
    for folder in sorted((EXTRA_DIR / "tomato_pk").iterdir()):
        log.info("tomato_pk %s: %d photos", folder.name, len(list(folder.iterdir())))


def copy_curated() -> None:
    for _, row in pd.read_csv(CURATED_LIST).iterrows():
        source = EXTRA_DIR.parent / row["plantdoc_path"]
        target = EXTRA_DIR / "plantdoc_curated" / row["folder"] / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def main() -> None:
    copy_curated()
    fetch_cherry()
    fetch_tomato()
    fetch_plant_pathology()


if __name__ == "__main__":
    main()

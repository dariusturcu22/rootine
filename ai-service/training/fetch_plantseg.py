"""Download the photos of PlantSeg (CC BY-NC 4.0) that match our classes into extra_raw/plantseg.

PlantSeg: 7,774 disease photos from the web, checked by plant pathologists (Wei et al., 2024).
https://zenodo.org/records/17719108

The archive is 1 GB. This script downloads it once, keeps only the photos of the diseases in
DISEASES (at most MAX_PER_CLASS per disease, shrunk like the other sources) and deletes the
archive. The segmentation masks are not needed. PlantSeg has no healthy photos.

Run from the ai-service folder, before prepare_field_testset.py:
    python training/fetch_plantseg.py
"""

import io
import logging
import zipfile
from pathlib import Path, PurePosixPath

import httpx
import pandas as pd
from fetch_maize_sa import shrunk_jpeg

ARCHIVE_URL = "https://zenodo.org/api/records/17719108/files/plantseg.zip/content"
METADATA_PATH = "plantseg/Metadata.csv"
IMAGE_FOLDER = "plantseg/images"
OUTPUT_DIR = Path(__file__).resolve().parent / "datasets" / "extra_raw" / "plantseg"
DISEASES = [
    "apple black rot",
    "apple rust",
    "apple scab",
    "bell pepper bacterial spot",
    "cherry powdery mildew",
    "corn gray leaf spot",
    "corn northern leaf blight",
    "corn rust",
    "grape black rot",
    "potato early blight",
    "potato late blight",
    "strawberry leaf scorch",
    "tomato bacterial leaf spot",
    "tomato early blight",
    "tomato late blight",
    "tomato leaf mold",
    "tomato mosaic virus",
    "tomato septoria leaf spot",
    "tomato yellow leaf curl virus",
]
MAX_PER_CLASS = 300
SEED = 42
TIMEOUT_SECONDS = 3000

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fetch_plantseg")
logging.getLogger("httpx").setLevel(logging.WARNING)


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", url, follow_redirects=True, timeout=TIMEOUT_SECONDS) as reply:
        reply.raise_for_status()
        with target.open("wb") as file:
            for chunk in reply.iter_bytes():
                file.write(chunk)


def main() -> None:
    archive_file = OUTPUT_DIR.parent / "plantseg.zip"
    if not archive_file.exists():
        log.info("downloading PlantSeg (1 GB)")
        download(ARCHIVE_URL, archive_file)
    archive = zipfile.ZipFile(archive_file)
    metadata = pd.read_csv(io.BytesIO(archive.read(METADATA_PATH)))
    wanted = metadata[metadata["Disease"].isin(DISEASES)]
    picked = pd.concat(
        group.sample(min(MAX_PER_CLASS, len(group)), random_state=SEED)
        for _, group in wanted.groupby("Disease")
    )
    log.info("photos to download: %s", picked["Disease"].value_counts().to_dict())
    members = {
        PurePosixPath(info.filename).name: info
        for info in archive.infolist()
        if info.filename.startswith(IMAGE_FOLDER) and not info.is_dir()
    }
    missing = 0
    for count, (_, row) in enumerate(picked.iterrows(), start=1):
        target = OUTPUT_DIR / row["Disease"] / Path(row["Name"]).with_suffix(".jpg").name
        info = members.get(row["Name"])
        if info is None:
            missing += 1
            continue
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(shrunk_jpeg(archive.read(info)))
        if count % 100 == 0:
            log.info("%d / %d", count, len(picked))
    archive.close()
    archive_file.unlink()
    log.info("done, %d photos not found in the archive, saved under %s", missing, OUTPUT_DIR)


if __name__ == "__main__":
    main()

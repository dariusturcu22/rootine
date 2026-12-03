"""Download maize photos of "Diseases of maize in the field" (CC BY 4.0) to extra_raw/maize_sa.

University of Pretoria, 2,355 expert-labelled field photos from South Africa.
https://researchdata.up.ac.za/articles/dataset/Diseases_of_maize_in_the_field/20237613

The whole archive is 10.7 GB. This script reads the zip index over HTTP and downloads only the
photos that carry exactly one of our four labels (gray leaf spot, northern leaf blight, common
rust, no foliar symptoms) and no "other" or "unknown" label, at most MAX_PER_CLASS per class.
Photos are shrunk to MAX_SIDE_PIXELS (training resizes them to 224 anyway).

Run from the ai-service folder, before prepare_field_testset.py:
    python training/fetch_maize_sa.py
"""

import io
import logging
import zipfile
from pathlib import Path, PurePosixPath

import httpx
import pandas as pd
from PIL import Image, ImageOps

ARTICLE_URL = "https://api.figshare.com/v2/articles/20237613"
ARCHIVE_NAME = "leaf_images.zip"
LABEL_FILE_NAME = "Database.csv"
OUTPUT_DIR = Path(__file__).resolve().parent / "datasets" / "extra_raw" / "maize_sa"
CLASS_FOLDERS = {
    "GLS": "Grey leaf spot",
    "NCLB": "Northern corn leaf blight",
    "CR": "Common rust",
    "NoFoliarSymptoms": "Healthy",
}
FORBIDDEN_LABELS = ["PLS", "SR", "Other", "UnidentifiedDisease"]
MAX_PER_CLASS = 300
MAX_SIDE_PIXELS = 1280
JPEG_QUALITY = 90
SEED = 42
TIMEOUT_SECONDS = 120
RANGE_START_BYTES = "bytes=0-0"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fetch_maize_sa")


class RangeReader(io.RawIOBase):
    """A read-only file over HTTP range requests, so zipfile can open a remote archive.

    The download link redirects to a signed address that expires within seconds, so every
    request starts again from the original link.
    """

    def __init__(self, url: str) -> None:
        self.client = httpx.Client(follow_redirects=True, timeout=TIMEOUT_SECONDS)
        first = self.client.get(url, headers={"Range": RANGE_START_BYTES})
        first.raise_for_status()
        self.url = url
        self.size = int(first.headers["content-range"].split("/")[1])
        self.position = 0

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        self.position = base + offset
        return self.position

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = self.size - self.position
        last = min(self.position + size, self.size) - 1
        if size == 0 or last < self.position:
            return b""
        reply = self.client.get(self.url, headers={"Range": f"bytes={self.position}-{last}"})
        reply.raise_for_status()
        self.position += len(reply.content)
        return reply.content

    def readinto(self, buffer: bytearray) -> int:
        data = self.read(len(buffer))
        buffer[: len(data)] = data
        return len(data)


def figshare_files() -> dict[str, str]:
    reply = httpx.get(ARTICLE_URL, follow_redirects=True, timeout=TIMEOUT_SECONDS)
    reply.raise_for_status()
    return {file["name"]: file["download_url"] for file in reply.json()["files"]}


def pick_photos(labels: pd.DataFrame) -> pd.DataFrame:
    """One row per photo with a single wanted label, at most MAX_PER_CLASS per class."""
    wanted = list(CLASS_FOLDERS)
    single = (labels[wanted].sum(axis=1) == 1) & (labels[FORBIDDEN_LABELS].sum(axis=1) == 0)
    rows = []
    for label, folder in CLASS_FOLDERS.items():
        chosen = labels[single & (labels[label] == 1)]
        chosen = chosen.sample(min(MAX_PER_CLASS, len(chosen)), random_state=SEED)
        rows.append(chosen.assign(folder=folder))
    return pd.concat(rows)


def shrunk_jpeg(data: bytes) -> bytes:
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    image.thumbnail((MAX_SIDE_PIXELS, MAX_SIDE_PIXELS), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=JPEG_QUALITY)
    return buffer.getvalue()


def main() -> None:
    files = figshare_files()
    labels = pd.read_csv(io.StringIO(httpx.get(files[LABEL_FILE_NAME], follow_redirects=True).text))
    picked = pick_photos(labels)
    log.info("photos to download: %s", picked["folder"].value_counts().to_dict())
    archive = zipfile.ZipFile(RangeReader(files[ARCHIVE_NAME]))
    members = {PurePosixPath(info.filename).name: info for info in archive.infolist()}
    missing = 0
    for count, (_, row) in enumerate(picked.iterrows(), start=1):
        target = OUTPUT_DIR / row["folder"] / Path(row["filePath"]).with_suffix(".jpg").name
        if target.exists():
            continue
        info = members.get(PurePosixPath(row["filePath"]).name)
        if info is None:
            missing += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(shrunk_jpeg(archive.read(info)))
        if count % 50 == 0:
            log.info("%d / %d", count, len(picked))
    log.info("done, %d photos not found in the archive, saved under %s", missing, OUTPUT_DIR)


if __name__ == "__main__":
    main()

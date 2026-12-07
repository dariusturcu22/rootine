"""Download two more field photo sets (both CC BY 4.0) into training/datasets/extra_raw.

Run from the ai-service folder, before prepare_field_testset.py:
    python training/fetch_field_sources.py

  gvlid         GVLiD, grape leaves from vineyards (902 MB .rar, needs bsdtar: tar.exe on
                Windows 10 and later, `apt install libarchive-tools` on Linux)
                https://data.mendeley.com/datasets/wkymf8bhcg
  potato_field  Potato Leaf Disease Dataset in Uncontrolled Environment (754 MB .zip)
                https://data.mendeley.com/datasets/ptz377bwb8
"""

import hashlib
import logging
import shutil
import subprocess
import zipfile
from pathlib import Path

import httpx

EXTRA_DIR = Path(__file__).resolve().parent / "datasets" / "extra_raw"
GVLID_URL = (
    "https://data.mendeley.com/public-files/datasets/wkymf8bhcg/files/"
    "7aa4663b-c462-4283-b280-2f3df0be9472/file_downloaded"
)
GVLID_SHA256 = "3c867ee21e799fc6a695917a1281e3e7190ed49ac7c74f8fcb98308091eaa76f"
POTATO_URL = "https://data.mendeley.com/public-api/zip/ptz377bwb8/download/1"
POTATO_FILE_COUNT = 3076
DOWNLOAD_TIMEOUT_SECONDS = 3000
HASH_CHUNK_BYTES = 1 << 20

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fetch_field_sources")


def download(url: str, target: Path) -> None:
    with httpx.stream("GET", url, follow_redirects=True, timeout=DOWNLOAD_TIMEOUT_SECONDS) as reply:
        reply.raise_for_status()
        with target.open("wb") as file:
            for chunk in reply.iter_bytes():
                file.write(chunk)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_gvlid() -> None:
    destination = EXTRA_DIR / "gvlid"
    if (destination / "DATASET").is_dir():
        log.info("gvlid already extracted")
        return
    archive = EXTRA_DIR / "GVLiD.rar"
    download(GVLID_URL, archive)
    if file_sha256(archive) != GVLID_SHA256:
        raise SystemExit("GVLiD.rar has the wrong SHA-256; delete it and try again")
    extractor = shutil.which("bsdtar") or shutil.which("tar")
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run([extractor, "-xf", str(archive), "-C", str(destination)], check=True)
    archive.unlink()
    log.info("gvlid extracted to %s", destination)


def fetch_potato() -> None:
    destination = EXTRA_DIR / "potato"
    if destination.is_dir() and any(destination.iterdir()):
        log.info("potato_field already extracted")
        return
    archive = EXTRA_DIR / "potato.zip"
    download(POTATO_URL, archive)
    with zipfile.ZipFile(archive) as bundle:
        if len(bundle.namelist()) != POTATO_FILE_COUNT:
            raise SystemExit(f"expected {POTATO_FILE_COUNT} files in the potato archive")
        bundle.extractall(destination)
    archive.unlink()
    log.info("potato_field extracted to %s", destination)


def main() -> None:
    EXTRA_DIR.mkdir(parents=True, exist_ok=True)
    fetch_gvlid()
    fetch_potato()


if __name__ == "__main__":
    main()

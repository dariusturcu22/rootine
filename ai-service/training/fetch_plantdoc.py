"""Download the PlantDoc photos (CC BY 4.0) into training/datasets/plantdoc_raw.

Run from the ai-service folder, before prepare_field_testset.py:
    python training/fetch_plantdoc.py

About 0.9 GB. Some PlantDoc file names contain characters that Windows does not allow
(for example "IMG_1629.JPG?1507122477.jpg"). They are replaced by "_" on every system, and very
long names are shortened (Windows cannot open paths over 260 characters), so the manifest paths
are the same for everyone.
"""

import hashlib
import logging
import re
import zipfile
from pathlib import Path

import httpx

ARCHIVE_URL = "https://github.com/pratikkayal/PlantDoc-Dataset/archive/refs/heads/master.zip"
DESTINATION = Path(__file__).resolve().parent / "datasets" / "plantdoc_raw"
WINDOWS_FORBIDDEN = re.compile(r'[?:*"<>|]')
DOWNLOAD_TIMEOUT_SECONDS = 600
MAX_NAME_LENGTH = 100
KEPT_STEM_LENGTH = 80
DIGEST_LENGTH = 8

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fetch_plantdoc")


def short_name(name: str) -> str:
    """Names over MAX_NAME_LENGTH keep their start and get a digest of the full name."""
    if len(name) <= MAX_NAME_LENGTH:
        return name
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:DIGEST_LENGTH]
    return f"{Path(name).stem[:KEPT_STEM_LENGTH]}-{digest}{Path(name).suffix}"


def safe_member_path(member_name: str) -> Path | None:
    """Drop the archive's top folder and replace characters Windows forbids. None for folders."""
    parts = member_name.split("/")[1:]
    if not parts or not parts[-1]:
        return None
    return Path(*(short_name(WINDOWS_FORBIDDEN.sub("_", part)) for part in parts))


def extract(archive_path: Path, destination: Path) -> int:
    written = 0
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.namelist():
            relative = safe_member_path(member)
            if relative is None:
                continue
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
            written += 1
    return written


def download(url: str, archive_path: Path) -> None:
    with httpx.stream("GET", url, follow_redirects=True, timeout=DOWNLOAD_TIMEOUT_SECONDS) as reply:
        reply.raise_for_status()
        with archive_path.open("wb") as file:
            for chunk in reply.iter_bytes():
                file.write(chunk)


def main() -> None:
    if (DESTINATION / "train").is_dir():
        log.info("%s already exists, nothing to do", DESTINATION)
        return
    DESTINATION.mkdir(parents=True, exist_ok=True)
    archive_path = DESTINATION.parent / "plantdoc_master.zip"
    log.info("Downloading %s", ARCHIVE_URL)
    download(ARCHIVE_URL, archive_path)
    log.info("Extracted %d files to %s", extract(archive_path, DESTINATION), DESTINATION)
    archive_path.unlink()


if __name__ == "__main__":
    main()

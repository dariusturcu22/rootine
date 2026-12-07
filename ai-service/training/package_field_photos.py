"""Pack the field photos named in the manifests into one zip, to upload to Colab.

Run from the ai-service folder, after prepare_field_testset.py:
    python training/package_field_photos.py --max-side 1280

On Colab, after cloning the repository and uploading field_photos.zip:
    !unzip -q field_photos.zip -d ai-service/training/datasets

The paths inside the zip are the manifest paths, so finetune.py and eval_field.py find the photos
without changes. Photos stay out of Git; the zip is ignored by Git too.
"""

import argparse
import io
import logging
import zipfile
from pathlib import Path

import pandas as pd
from PIL import Image, ImageOps

DATASETS = Path(__file__).resolve().parent / "datasets"
MANIFESTS = ("field_train_manifest.csv", "field_test_manifest.csv")
BYTES_PER_MEGABYTE = 1024 * 1024
JPEG_QUALITY = 92

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("package_field_photos")


def photo_paths(manifests: list[Path]) -> list[str]:
    """Every photo path in the manifests, once, in a stable order."""
    paths: set[str] = set()
    for manifest in manifests:
        paths.update(pd.read_csv(manifest)["path"])
    return sorted(paths)


def shrunk_bytes(path: Path, max_side: int) -> bytes:
    """The photo with its longest side at most max_side, in its own format, upright."""
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        image_format = "PNG" if path.suffix.lower() == ".png" else "JPEG"
    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format=image_format, quality=JPEG_QUALITY)
    return buffer.getvalue()


def build_zip(paths: list[str], root: Path, output: Path, max_side: int | None = None) -> int:
    """Store the photos in output (JPEGs are already compressed). Returns how many.

    With max_side the photos are shrunk first. Training resizes them to 224 pixels anyway, so
    this only makes the upload smaller. Evaluate on the full-size photos for final numbers.
    """
    missing = [path for path in paths if not (root / path).is_file()]
    if missing:
        raise SystemExit(f"{len(missing)} photos are missing, for example {missing[:3]}")
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for path in paths:
            if max_side is None:
                archive.write(root / path, arcname=path)
            else:
                archive.writestr(path, shrunk_bytes(root / path, max_side))
    return len(paths)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--output", type=Path, default=DATASETS / "field_photos.zip")
    parser.add_argument("--max-side", type=int, default=None, help="shrink photos, e.g. 1280")
    args = parser.parse_args()
    paths = photo_paths([DATASETS / name for name in MANIFESTS])
    count = build_zip(paths, DATASETS, args.output, args.max_side)
    size = args.output.stat().st_size / BYTES_PER_MEGABYTE
    log.info("%d photos, %.0f MB: %s", count, size, args.output)


if __name__ == "__main__":
    main()

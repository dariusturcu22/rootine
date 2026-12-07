import importlib.util
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "package_field_photos.py"
spec = importlib.util.spec_from_file_location("package_field_photos", SCRIPT)
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def write_manifest(path: Path, photos: list[str]) -> Path:
    pd.DataFrame({"path": photos}).to_csv(path, index=False)
    return path


def test_paths_from_several_manifests_are_unique_and_sorted(tmp_path):
    first = write_manifest(tmp_path / "a.csv", ["b/2.jpg", "a/1.jpg"])
    second = write_manifest(tmp_path / "b.csv", ["a/1.jpg", "c/3.jpg"])
    assert pack.photo_paths([first, second]) == ["a/1.jpg", "b/2.jpg", "c/3.jpg"]


def test_zip_keeps_the_manifest_paths(tmp_path):
    (tmp_path / "plantdoc_raw").mkdir()
    (tmp_path / "plantdoc_raw" / "x.jpg").write_bytes(b"photo")
    output = tmp_path / "photos.zip"
    assert pack.build_zip(["plantdoc_raw/x.jpg"], tmp_path, output) == 1
    with zipfile.ZipFile(output) as archive:
        assert archive.namelist() == ["plantdoc_raw/x.jpg"]
        assert archive.read("plantdoc_raw/x.jpg") == b"photo"


def test_missing_photos_stop_the_packing(tmp_path):
    with pytest.raises(SystemExit, match="missing"):
        pack.build_zip(["nowhere/y.jpg"], tmp_path, tmp_path / "photos.zip")


def test_big_photos_are_shrunk_and_small_ones_are_kept(tmp_path):
    Image.new("RGB", (2000, 1000), "green").save(tmp_path / "big.jpg")
    Image.new("RGB", (300, 200), "green").save(tmp_path / "small.png")
    output = tmp_path / "photos.zip"
    pack.build_zip(["big.jpg", "small.png"], tmp_path, output, max_side=500)
    with zipfile.ZipFile(output) as archive:
        big = Image.open(archive.open("big.jpg"))
        small = Image.open(archive.open("small.png"))
        assert big.size == (500, 250)
        assert small.size == (300, 200)
        assert small.format == "PNG"

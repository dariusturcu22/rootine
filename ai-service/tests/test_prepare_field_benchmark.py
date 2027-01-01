import importlib.util
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "prepare_field_benchmark.py"
spec = importlib.util.spec_from_file_location("prepare_field_benchmark", SCRIPT)
pb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pb)

IMG_SIZE = (128, 128)
TINY_SIZE = (32, 32)
BOX_A = (10, 10, 90, 90)
BOX_B = (50, 20, 120, 110)


def _save_patterned(path: Path, bg: str, fg: str, box: tuple[int, int, int, int]) -> None:
    img = Image.new("RGB", IMG_SIZE, bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle(box, fill=fg)
    img.save(path)


def test_deduplicate_and_filter_catches_leaks_and_duplicates(tmp_path, monkeypatch):
    monkeypatch.setattr(pb, "DATASETS", tmp_path)

    clean_a = tmp_path / "clean_a.jpg"
    clean_b = tmp_path / "clean_b.jpg"
    near_dup_a = tmp_path / "near_dup_a.jpg"
    pv_leak = tmp_path / "pv_leak.jpg"
    train_leak = tmp_path / "train_leak.jpg"
    tiny = tmp_path / "tiny.jpg"

    _save_patterned(clean_a, "forestgreen", "saddlebrown", BOX_A)
    _save_patterned(clean_b, "darkgreen", "goldenrod", BOX_B)
    _save_patterned(near_dup_a, "forestgreen", "saddlebrown", BOX_A)
    _save_patterned(pv_leak, "olive", "crimson", (5, 5, 100, 100))
    _save_patterned(train_leak, "navy", "lime", (20, 30, 80, 110))
    Image.new("RGB", TINY_SIZE, "green").save(tiny)

    pv_hash = pb.dhash_uint64(pv_leak)
    assert pv_hash is not None
    pv_hashes = np.array([pv_hash], dtype=np.uint64)
    train_sha = {pb.file_sha256(train_leak)}

    candidates = [
        {
            "path": p.name,
            "source": "test_src",
            "source_dataset": "Test",
            "license": "CC BY 4.0",
            "source_url": "https://example.com",
            "source_class": "cls",
            "class_id": 0,
            "crop": "apple",
            "disease": "apple_scab",
        }
        for p in (clean_a, clean_b, near_dup_a, pv_leak, train_leak, tiny)
    ]
    # Give near_dup_a a slightly different byte representation so it tests dhash, not sha256
    Image.open(near_dup_a).save(near_dup_a, quality=75)

    df, stats = pb.deduplicate_and_filter(candidates, pv_hashes, train_sha)
    assert stats["kept"] == len([clean_a, clean_b])
    assert stats["quality_rejected"] == 1
    assert stats["sha256_duplicate_or_leak"] == 1
    assert stats["plantvillage_dhash_leak"] == 1
    assert stats["internal_dhash_duplicate"] == 1
    assert set(df["path"]) == {"clean_a.jpg", "clean_b.jpg"}
    assert set(["source", "license", "sha256", "dhash", "split"]).issubset(df.columns)

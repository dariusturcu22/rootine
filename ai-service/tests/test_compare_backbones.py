import importlib.util
from pathlib import Path

import pandas as pd

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "compare_backbones.py"
SPEC = importlib.util.spec_from_file_location("compare_backbones", SCRIPT)
compare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compare)


def test_lab_manifest_keeps_only_test_photos_of_enabled_crops():
    splits = pd.DataFrame(
        {
            "path": ["a.jpg", "b.jpg", "c.jpg"],
            "crop": ["Corn_(maize)", "Corn_(maize)", "Soybean"],
            "class_id": [10, 10, 24],
            "split": ["test", "train", "test"],
        }
    )

    manifest = compare.lab_manifest(splits, {10: "corn", 24: "soybean"}, ["corn"], sample=10)

    assert manifest["path"].tolist() == ["images/a.jpg"]
    assert manifest["crop"].tolist() == ["corn"]


def test_fine_tuning_uses_the_size_of_the_variant():
    variant = compare.Variant("convnext_tiny", 288)

    arguments = compare.finetune_arguments(variant, Path("best.pt"), Path("out"), smoke=False)

    assert arguments[arguments.index("--img-size") + 1] == "288"
    assert arguments[arguments.index("--name") + 1] == "convnext_tiny-288"
    assert "--samples-per-epoch" not in arguments

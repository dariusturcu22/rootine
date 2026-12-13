import sys
import zipfile
from pathlib import Path

import pytest

torch = pytest.importorskip("torch", reason="training packages are not installed")

from training import model_setup  # noqa: E402

sys.path.insert(0, str(Path(model_setup.__file__).parent))

import train_here  # noqa: E402


@pytest.mark.parametrize(("size", "expected"), [(224, "32"), (288, "16"), (384, "16")])
def test_batches_get_smaller_for_large_photos_without_an_nvidia_card(monkeypatch, size, expected):
    monkeypatch.setattr(train_here.torch.cuda, "is_available", lambda: False)

    assert train_here.batch_size(size) == expected


def test_base_training_gets_its_recipe_and_time_limit(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(train_here, "run", lambda *arguments: calls.append(arguments))
    job = train_here.JOBS["convnext-384"]

    train_here.base_training("convnext-384", job, tmp_path, minutes=42.4)

    script, arguments, _ = calls[0]
    assert script == "train.py"
    assert arguments[arguments.index("--lr") + 1] == job.base_lr
    assert arguments[arguments.index("--max-minutes") + 1] == "42"


def test_pack_keeps_models_and_results_but_not_checkpoints(tmp_path):
    (tmp_path / "effv2s").mkdir()
    for name in ("model.onnx", "metrics.json", "best.pt"):
        (tmp_path / "effv2s" / name).write_text("x")

    with zipfile.ZipFile(train_here.pack(tmp_path)) as archive:
        names = sorted(archive.namelist())

    assert names == ["effv2s/metrics.json", "effv2s/model.onnx"]


def test_timm_backbones_have_the_layout_the_training_uses():
    pytest.importorskip("timm")

    model = model_setup.build_model(38, "timm:mobilenetv3_small_050", pretrained=False).eval()

    with torch.no_grad():
        scores = model(torch.zeros(1, 3, 224, 224))
    assert scores.shape == (1, 38)
    assert list(model.features.parameters())
    assert list(model.classifier.parameters())

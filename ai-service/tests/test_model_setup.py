import pytest

torch = pytest.importorskip("torch", reason="training packages are not installed")

from training.model_setup import ARCHITECTURES, build_model  # noqa: E402


@pytest.mark.parametrize("architecture", ARCHITECTURES)
def test_every_architecture_gives_one_score_per_class(architecture):
    model = build_model(38, architecture, pretrained=False).eval()

    with torch.no_grad():
        scores = model(torch.zeros(1, 3, 224, 224))

    assert scores.shape == (1, 38)


def test_unknown_architecture_is_refused():
    with pytest.raises(ValueError, match="unknown architecture"):
        build_model(38, "resnet_from_nowhere", pretrained=False)

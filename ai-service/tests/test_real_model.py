import pytest

from app.config import Settings
from app.inference.classifier import (
    Classifier,
    create_inference_session,
    load_labels,
    load_metadata,
)
from app.inference.preprocess import preprocess_image
from tests.conftest import MODEL_DIR

MODEL_PATH = MODEL_DIR / "model.onnx"
TOP_PREDICTION_COUNT = 3


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="model.onnx is not downloaded")
@pytest.mark.parametrize("crop", ["tomato", "apple", "corn", "grape"])
def test_real_model_loads_and_returns_three_predictions_of_the_crop(png_bytes, crop):
    metadata = load_metadata(MODEL_DIR / "metadata.json")
    labels = load_labels(MODEL_DIR / "labels.csv")
    classifier = Classifier(create_inference_session(MODEL_PATH), labels, metadata, Settings())
    tensor = preprocess_image(png_bytes, metadata["input_size"], metadata["mean"], metadata["std"])

    result = classifier.predict(tensor, crop)

    assert len(result.top_predictions) == TOP_PREDICTION_COUNT
    assert result.status in {"confident", "unsure"}
    assert all(prediction.label.startswith(f"{crop}_") for prediction in result.top_predictions)

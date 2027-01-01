import re

from app.inference.classifier import load_crops, load_labels
from app.inference.recommendations import load_recommendations, recommendations_for
from tests.conftest import MODEL_DIR

HTTP_OK = 200
MIN_STEPS = 2
MAX_STEPS = 3
DOSAGE_PATTERN = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ml|mg|g|kg|l|oz|lb|tbsp|tsp|ppm)\b|\b(?:ml|g|kg|oz)/(?:l|ha|gal)\b",
    re.IGNORECASE,
)


def post_image(client, content, crop=None):
    data = {"crop": crop} if crop else None
    return client.post(
        "/v1/predict", files={"image": ("leaf.png", content, "image/png")}, data=data
    )


def test_recommendations_cover_every_enabled_class_with_verified_steps():
    labels = load_labels(MODEL_DIR / "labels.csv")
    crops = load_crops(MODEL_DIR / "crops.json")
    catalog = load_recommendations(MODEL_DIR / "recommendations.json")

    enabled_labels = {
        label.label
        for label in labels
        if crops[label.crop].enabled and crops[label.crop].diagnosis_supported
    }
    assert set(catalog) == enabled_labels

    for label, entry in catalog.items():
        assert MIN_STEPS <= len(entry.steps) <= MAX_STEPS, f"{label} step count out of range"
        assert entry.source.strip(), f"{label} missing source"
        for step in entry.steps:
            assert step.strip(), f"{label} has empty step"
            assert not DOSAGE_PATTERN.search(step), f"{label} contains chemical dosage: {step}"


def test_get_recommendations_endpoint_returns_active_map(client):
    response = client.get("/v1/recommendations")
    assert response.status_code == HTTP_OK

    body = response.json()
    assert "tomato_late_blight" in body
    assert "tomato_spider_mites two-spotted_spider_mite" in body
    assert "blueberry_healthy" not in body
    assert MIN_STEPS <= len(body["tomato_late_blight"]) <= MAX_STEPS


def test_predict_mock_includes_recommendations_for_supported_crop(client, png_bytes):
    body = post_image(client, png_bytes, crop="tomato").json()

    assert body["status"] == "confident"
    assert body["crop_check"] == "ok"
    assert MIN_STEPS <= len(body["recommendations"]) <= MAX_STEPS


def test_predict_empty_recommendations_on_unsupported_or_invalid(client, png_bytes):
    unsupported = post_image(client, png_bytes, crop="banana").json()
    assert unsupported["recommendations"] == []

    invalid = post_image(client, b"not-an-image").json()
    assert invalid["recommendations"] == []


def test_predict_classifier_returns_recommendations_only_when_confident_and_matching(
    classifier_client, png_bytes
):
    matching = post_image(classifier_client, png_bytes, crop="tomato").json()
    assert matching["status"] == "confident"
    assert matching["crop_check"] == "ok"
    assert MIN_STEPS <= len(matching["recommendations"]) <= MAX_STEPS

    mismatch = post_image(classifier_client, png_bytes, crop="apple").json()
    assert mismatch["crop_check"] == "mismatch"
    assert mismatch["recommendations"] == []


def test_recommendations_for_unknown_or_missing_label_returns_empty():
    catalog = load_recommendations(MODEL_DIR / "recommendations.json")
    assert recommendations_for(catalog, None) == []
    assert recommendations_for(catalog, "banana_unknown") == []

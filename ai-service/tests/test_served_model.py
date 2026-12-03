"""The committed metadata.json: which model is served and how its calibration behaves."""

import json

import numpy as np

from app.config import Settings
from app.inference.classifier import Classifier, load_labels, load_metadata
from app.main import MODEL_RELEASE_TAG
from tests.conftest import MODEL_DIR
from tests.fakes import TOMATO_EARLY_BLIGHT, FakeSession, logits_favouring

METADATA = load_metadata(MODEL_DIR / "metadata.json")
CALIBRATION = MODEL_DIR / "outputs_calibration_v0.3.1" / "metadata_calibrated.json"
WEAK_LOGIT = 3.0
CLEAR_LOGIT = 20.0


def classify(logits: list[float], crop: str):
    labels = load_labels(MODEL_DIR / "labels.csv")
    classifier = Classifier(FakeSession(logits), labels, METADATA, Settings())
    size = METADATA["input_size"]
    return classifier.predict(np.zeros((1, 3, size, size), dtype=np.float32), crop)


def test_served_metadata_is_the_calibrated_release():
    calibrated = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    assert METADATA["release_tag"] == MODEL_RELEASE_TAG == calibrated["release_tag"]
    for key in ("sha256", "temperature", "crop_match_threshold", "confidence_threshold"):
        assert METADATA[key] == calibrated[key]


def test_photo_of_another_crop_is_a_mismatch():
    assert classify(logits_favouring(TOMATO_EARLY_BLIGHT), "potato").crop_check == "mismatch"
    assert classify(logits_favouring(TOMATO_EARLY_BLIGHT), "tomato").crop_check == "ok"


def test_weak_evidence_is_unsure_and_clear_evidence_is_confident():
    weak = logits_favouring(TOMATO_EARLY_BLIGHT)
    weak[TOMATO_EARLY_BLIGHT] = WEAK_LOGIT
    clear = list(weak)
    clear[TOMATO_EARLY_BLIGHT] = CLEAR_LOGIT
    assert classify(weak, "tomato").status == "unsure"
    assert classify(clear, "tomato").status == "confident"

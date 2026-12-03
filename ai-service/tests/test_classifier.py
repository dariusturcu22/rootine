import numpy as np
import pytest

from app.config import Settings
from app.inference.classifier import (
    Classifier,
    load_crops,
    load_labels,
    load_metadata,
    softmax,
)
from tests.conftest import MODEL_DIR
from tests.fakes import (
    APPLE_SCAB,
    BLUEBERRY_HEALTHY,
    CLASS_COUNT,
    CORN_COMMON_RUST,
    GRAPE_BLACK_ROT,
    POTATO_EARLY_BLIGHT,
    POTATO_LATE_BLIGHT,
    TOMATO_EARLY_BLIGHT,
    FakeSession,
    logits_favouring,
    uncalibrated,
)

LABELS = load_labels(MODEL_DIR / "labels.csv")
CROPS = load_crops(MODEL_DIR / "crops.json")
METADATA = uncalibrated(load_metadata(MODEL_DIR / "metadata.json"))
INPUT_SIZE = METADATA["input_size"]
TOP_PREDICTION_COUNT = 3
POTATO_CLASS_COUNT = 3
DEMO1_CLASS_COUNT = 13
LOW_CONFIDENCE_THRESHOLD = 0.2
ENABLED_CROPS = sorted(name for name, config in CROPS.items() if config.enabled)


def build_classifier(logits: list[float], metadata: dict | None = None) -> Classifier:
    return Classifier(FakeSession(logits), LABELS, metadata or METADATA, Settings())


def blank_tensor() -> np.ndarray:
    return np.zeros((1, 3, INPUT_SIZE, INPUT_SIZE), dtype=np.float32)


def test_softmax_probabilities_sum_to_one():
    probabilities = softmax(np.asarray([1000.0, 999.0, -5.0]))

    assert probabilities.sum() == pytest.approx(1.0)
    assert np.all(np.isfinite(probabilities))


def test_classifier_reads_input_name_from_session():
    session = FakeSession(logits_favouring(TOMATO_EARLY_BLIGHT))
    classifier = Classifier(session, LABELS, METADATA, Settings())

    classifier.predict(blank_tensor(), "tomato")

    assert set(session.received_input_names) == {FakeSession.input_name}


def test_tomato_mask_keeps_only_tomato_classes_in_descending_order():
    classifier = build_classifier(logits_favouring(TOMATO_EARLY_BLIGHT))

    result = classifier.predict(blank_tensor(), "tomato")

    probabilities = [prediction.probability for prediction in result.top_predictions]
    assert len(result.top_predictions) == TOP_PREDICTION_COUNT
    assert all(prediction.label.startswith("tomato_") for prediction in result.top_predictions)
    assert result.top_predictions[0].label == "tomato_early_blight"
    assert probabilities == sorted(probabilities, reverse=True)
    assert result.status == "confident"
    assert result.crop_check == "ok"


def test_potato_mask_renormalizes_over_potato_classes():
    classifier = build_classifier(logits_favouring(POTATO_LATE_BLIGHT))

    result = classifier.predict(blank_tensor(), "potato")

    total_probability = sum(prediction.probability for prediction in result.top_predictions)
    assert len(result.top_predictions) == POTATO_CLASS_COUNT
    assert total_probability == pytest.approx(1.0)
    assert result.top_predictions[0].label == "potato_late_blight"
    assert result.crop_check == "ok"


def test_tomato_photo_sent_as_potato_is_a_mismatch_and_unsure():
    classifier = build_classifier(logits_favouring(TOMATO_EARLY_BLIGHT))

    result = classifier.predict(blank_tensor(), "potato")

    assert result.crop == "potato"
    assert result.crop_check == "mismatch"
    assert result.status == "unsure"
    assert all(prediction.label.startswith("potato_") for prediction in result.top_predictions)


def test_flat_logits_are_unsure_below_the_default_threshold():
    classifier = build_classifier([0.0] * CLASS_COUNT)

    result = classifier.predict(blank_tensor(), "tomato")

    assert result.status == "unsure"


def test_confidence_threshold_from_metadata_overrides_the_default():
    metadata = {**METADATA, "confidence_threshold": LOW_CONFIDENCE_THRESHOLD}
    classifier = build_classifier([0.0] * CLASS_COUNT, metadata)

    result = classifier.predict(blank_tensor(), "potato")

    assert result.status == "confident"


def test_crop_match_threshold_from_metadata_overrides_the_default():
    # flat logits: each of the 38 classes has 1/38 of the probability, tomato has 10 classes
    flat = [0.0] * CLASS_COUNT
    default_result = build_classifier(flat).predict(blank_tensor(), "tomato")
    relaxed = {**METADATA, "crop_match_threshold": 0.2}
    relaxed_result = build_classifier(flat, relaxed).predict(blank_tensor(), "tomato")

    assert default_result.crop_check == "mismatch"
    assert relaxed_result.crop_check == "ok"


def test_without_crop_uses_the_crop_of_the_best_class():
    classifier = build_classifier(logits_favouring(POTATO_EARLY_BLIGHT))

    result = classifier.predict(blank_tensor(), None)

    assert result.crop == "potato"
    assert result.crop_check == "ok"
    assert result.top_predictions[0].label == "potato_early_blight"
    assert len(result.top_predictions) == TOP_PREDICTION_COUNT


def test_model_with_wrong_number_of_classes_is_refused():
    with pytest.raises(RuntimeError, match="classes"):
        build_classifier([0.0] * (CLASS_COUNT - 1))


def test_old_demo1_model_with_13_outputs_is_refused():
    with pytest.raises(RuntimeError, match=f"{CLASS_COUNT} classes"):
        build_classifier([0.0] * DEMO1_CLASS_COUNT)


def test_model_output_index_is_the_class_id_whatever_the_csv_row_order():
    shuffled_labels = list(reversed(LABELS))
    session = FakeSession(logits_favouring(GRAPE_BLACK_ROT))
    classifier = Classifier(session, shuffled_labels, METADATA, Settings())

    result = classifier.predict(blank_tensor(), None)

    assert result.top_predictions[0].label == "grape_black_rot"


def test_labels_with_a_gap_in_class_ids_are_refused():
    labels_with_gap = [label for label in LABELS if label.class_id != APPLE_SCAB]

    with pytest.raises(RuntimeError, match="class_id"):
        Classifier(FakeSession([0.0] * CLASS_COUNT), labels_with_gap, METADATA, Settings())


@pytest.mark.parametrize(
    ("crop", "class_index", "expected_label"),
    [
        ("apple", APPLE_SCAB, "apple_apple_scab"),
        ("corn", CORN_COMMON_RUST, "corn_common_rust"),
        ("grape", GRAPE_BLACK_ROT, "grape_black_rot"),
    ],
)
def test_new_crops_are_masked_to_their_own_classes(crop, class_index, expected_label):
    classifier = build_classifier(logits_favouring(class_index))

    result = classifier.predict(blank_tensor(), crop)

    assert result.status == "confident"
    assert result.crop_check == "ok"
    assert result.top_predictions[0].label == expected_label
    assert all(prediction.label.startswith(f"{crop}_") for prediction in result.top_predictions)


@pytest.mark.parametrize("crop", ENABLED_CROPS)
def test_every_enabled_crop_has_several_classes_and_passes_the_crop_check(crop):
    crop_class_ids = [label.class_id for label in LABELS if label.crop == crop]
    classifier = build_classifier(logits_favouring(crop_class_ids[0]))

    result = classifier.predict(blank_tensor(), crop)

    assert len(crop_class_ids) > 1
    assert result.crop_check == "ok"
    assert len(result.top_predictions) == min(TOP_PREDICTION_COUNT, len(crop_class_ids))


def test_apple_photo_sent_as_grape_is_a_mismatch():
    classifier = build_classifier(logits_favouring(APPLE_SCAB))

    result = classifier.predict(blank_tensor(), "grape")

    assert result.crop_check == "mismatch"
    assert all(prediction.label.startswith("grape_") for prediction in result.top_predictions)


def test_without_crop_a_single_class_crop_can_win():
    classifier = build_classifier(logits_favouring(BLUEBERRY_HEALTHY))

    result = classifier.predict(blank_tensor(), None)

    assert result.crop == "blueberry"
    assert result.top_predictions[0].label == "blueberry_healthy"

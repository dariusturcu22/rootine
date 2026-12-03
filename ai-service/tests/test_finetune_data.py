import importlib.util
import io
import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "finetune_data.py"
spec = importlib.util.spec_from_file_location("finetune_data", SCRIPT)
fd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fd)


def field_manifest() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "path": [f"f{number}.jpg" for number in range(20)],
            "class_id": [number % 3 for number in range(20)],
            "source": ["a"] * 10 + ["b"] * 10,
            "fold": [number % 5 for number in range(20)],
        }
    )


def lab_rows(count: int = 40) -> pd.DataFrame:
    return pd.DataFrame(
        {"path": [f"l{number}.jpg" for number in range(count)], "class_id": np.arange(count) % 38}
    )


def test_a_fold_is_held_out_and_the_rest_is_trained_on():
    train, val = fd.split_field_rows(field_manifest(), val_fold=2, holdout_source=None)
    assert set(val["fold"]) == {2}
    assert 2 not in set(train["fold"])
    assert len(train) + len(val) == 20
    assert set(train["path"]).isdisjoint(val["path"])


def test_a_whole_source_can_be_held_out():
    train, val = fd.split_field_rows(field_manifest(), val_fold=0, holdout_source="b")
    assert set(val["source"]) == {"b"}
    assert set(train["source"]) == {"a"}


def test_split_needs_a_choice_and_non_empty_parts():
    with pytest.raises(ValueError, match="val_fold or holdout_source"):
        fd.split_field_rows(field_manifest(), None, None)
    with pytest.raises(ValueError, match="empty"):
        fd.split_field_rows(field_manifest(), 9, None)
    with pytest.raises(ValueError, match="nothing is left"):
        fd.split_field_rows(field_manifest().assign(source="a"), None, "a")


def test_sampling_weights_give_the_requested_field_share():
    table = fd.combine_training_rows(lab_rows(100), field_manifest(), 0.3)
    field_share = table.loc[table["kind"] == fd.FIELD, "weight"].sum() / table["weight"].sum()
    assert field_share == pytest.approx(0.3)
    assert (table["kind"] == fd.LAB).sum() == 100


def test_field_fraction_and_empty_sets_are_rejected():
    with pytest.raises(ValueError, match="between 0 and 1"):
        fd.combine_training_rows(lab_rows(), field_manifest(), 1.0)
    with pytest.raises(ValueError, match="both"):
        fd.combine_training_rows(lab_rows(), field_manifest().head(0), 0.3)


def test_class_weights_favour_rare_classes_and_average_one():
    table = fd.combine_training_rows(lab_rows(76), field_manifest(), 0.3)
    weights = fd.class_weights(table)
    assert len(weights) == fd.CLASS_COUNT
    assert weights.mean() == pytest.approx(1.0)
    field_heavy = table.assign(weight=np.where(table["target"] == 0, 1.0, 0.001))
    assert fd.class_weights(field_heavy)[0] < fd.class_weights(field_heavy)[1]


def test_a_class_that_is_never_sampled_is_an_error():
    table = fd.combine_training_rows(lab_rows(10), field_manifest(), 0.3)
    with pytest.raises(ValueError, match="never sampled"):
        fd.class_weights(table)


def test_masked_predictions_stay_inside_the_crop():
    class_crops = ["apple", "apple", "corn", "corn"]
    logits = np.array([[0.0, 0.0, 5.0, 1.0], [9.0, 1.0, 0.0, 0.0]])
    assert fd.masked_predictions(logits, ["apple", "corn"], class_crops).tolist() == [0, 2]


def test_headline_counts_only_classes_with_photos():
    truth = np.array([0, 0, 1])
    assert fd.headline(truth, np.array([0, 0, 1])) == {"accuracy": 1.0, "macro_f1": 1.0}
    assert fd.headline(truth, np.array([0, 0, 2]))["accuracy"] == pytest.approx(0.6667, abs=1e-4)


def test_zoom_box_stays_inside_the_photo_and_covers_the_requested_area():
    rng = random.Random(0)
    for _ in range(200):
        left, top, right, bottom = fd.zoom_box(400, 300, rng, 0.35)
        assert 0 <= left < right <= 400
        assert 0 <= top < bottom <= 300
        covered = (right - left) * (bottom - top) / (400 * 300)
        assert 0.2 <= covered <= 1.0


def test_zoom_box_is_repeatable_for_a_seed():
    assert fd.zoom_box(400, 300, random.Random(5), 0.35) == fd.zoom_box(
        400, 300, random.Random(5), 0.35
    )


def test_augmented_field_photo_is_small_enough_and_repeatable():
    buffer = io.BytesIO()
    Image.new("RGB", (2000, 1500), (30, 140, 40)).save(buffer, format="JPEG")

    def identity(image: Image.Image, seed: int | None = None) -> Image.Image:
        return image

    first = fd.augment_field_photo(buffer.getvalue(), identity, seed=3, min_scale=0.35)
    second = fd.augment_field_photo(buffer.getvalue(), identity, seed=3, min_scale=0.35)
    assert max(first.size) <= fd.ZOOM_MAX_SIDE_PIXELS
    assert first.size == second.size
    assert first.mode == "RGB"


def scores(field_f1: float, lab_f1: float = 0.99, healthy: float = 0.99) -> dict:
    return {
        "field_crop_given": {"macro_f1": field_f1},
        "lab": {"macro_f1": lab_f1},
        "healthy_in_field_style": {"accuracy": healthy},
    }


def test_a_better_field_score_wins_when_nothing_was_forgotten():
    assert fd.is_better(scores(0.7), None, 0.9, 0.9)
    assert fd.is_better(scores(0.7), scores(0.6), 0.9, 0.9)
    assert not fd.is_better(scores(0.5), scores(0.6), 0.9, 0.9)


def test_an_epoch_that_forgets_the_lab_photos_is_rejected():
    assert not fd.is_better(scores(0.9, lab_f1=0.5), None, 0.9, 0.9)


def test_an_epoch_that_stops_calling_healthy_leaves_healthy_is_rejected():
    assert not fd.is_better(scores(0.9, healthy=0.5), scores(0.6), 0.9, 0.9)


def test_out_of_time_leaves_room_for_the_next_epoch():
    assert not fd.out_of_time(100.0, 50.0, None)
    assert not fd.out_of_time(100.0, 50.0, 150.0)
    assert fd.out_of_time(101.0, 50.0, 150.0)

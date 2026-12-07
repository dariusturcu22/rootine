import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "clean_field_data.py"
spec = importlib.util.spec_from_file_location("clean_field_data", SCRIPT)
clean = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clean)


def unit(*values: float) -> np.ndarray:
    vector = np.array(values, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def test_alike_photos_share_a_cluster_also_through_a_chain():
    embeddings = np.stack([unit(1, 0, 0), unit(1, 0.05, 0), unit(1, 0.1, 0), unit(0, 1, 0)])
    clusters = clean.similarity_clusters(embeddings, threshold=0.99)
    assert clusters[0] == clusters[1] == clusters[2]
    assert clusters[3] != clusters[0]


def test_the_biggest_photo_of_a_cluster_stays():
    table = pd.DataFrame(
        {"class_id": [1, 1, 1], "pixels": [100, 900, 400], "sharpness": [50.0, 50.0, 50.0]}
    )
    reasons = clean.plan_duplicates(table, np.array([0, 0, 0]))
    assert reasons.tolist() == ["near_duplicate", "", "near_duplicate"]


def test_a_cluster_with_two_classes_is_dropped_completely():
    table = pd.DataFrame(
        {"class_id": [1, 2, 3], "pixels": [100, 900, 400], "sharpness": [50.0] * 3}
    )
    reasons = clean.plan_duplicates(table, np.array([0, 0, 1]))
    assert reasons.tolist() == ["conflicting_label", "conflicting_label", ""]


def test_fruit_and_text_slides_are_not_leaves():
    prompts = [
        "leaf",
        "a photo of fruit",
        "a slide or poster with text",
        "a drawing or illustration",
        "a collage of several pictures",
    ]
    probabilities = np.array(
        [[0.9, 0.05, 0.02, 0.02, 0.01], [0.1, 0.8, 0.05, 0.03, 0.02], [0.2, 0.1, 0.6, 0.05, 0.05]]
    )
    assert clean.non_leaf_reason(probabilities, prompts).tolist() == [
        "",
        "not_a_leaf",
        "not_a_leaf",
    ]


def test_out_of_fold_probabilities_cover_every_photo_and_sum_to_one():
    rng = np.random.default_rng(0)
    labels = np.repeat([0, 1, 2], 40)
    centres = np.eye(3)[labels] * 3
    embeddings = (centres + rng.normal(0, 0.5, (120, 3))).astype(np.float32)
    probabilities = clean.out_of_fold_probabilities(embeddings, labels, np.arange(120))
    assert probabilities.shape == (120, 3)
    assert probabilities.sum(axis=1) == pytest.approx(1.0, abs=1e-5)
    assert (probabilities.argmax(axis=1) == labels).mean() > 0.9


def test_confidently_wrong_labels_are_flagged():
    pytest.importorskip("cleanlab")
    rng = np.random.default_rng(1)
    truth = np.repeat([0, 1], 100)
    probabilities = np.where(truth[:, None] == np.array([0, 1]), 0.9, 0.1)
    probabilities = probabilities + rng.normal(0, 0.01, (200, 2))
    probabilities /= probabilities.sum(axis=1, keepdims=True)
    labels = truth.copy()
    flipped = np.arange(0, 20)
    labels[flipped] = 1
    reasons = clean.label_issue_reason(probabilities, labels)
    assert (reasons.iloc[flipped] == "wrong_label").mean() > 0.3
    assert (reasons == "wrong_label").sum() < 40


def test_the_review_can_overrule_the_detector_both_ways():
    verdict = pd.DataFrame(
        {
            "path": ["a.jpg", "b.jpg", "c.jpg", "d.jpg"],
            "reason": ["wrong_label", "wrong_label", "", "near_duplicate"],
        }
    )
    review = pd.DataFrame(
        {"path": ["a.jpg", "c.jpg", "d.jpg"], "decision": ["keep", "drop", "drop"]}
    )
    reasons = clean.apply_review(verdict, review)["reason"].tolist()
    assert reasons == ["", "wrong_label", "reviewed_out", "near_duplicate"]


def test_the_second_pass_removes_copies_and_groups_the_kept_photos():
    verdict = pd.DataFrame({"path": ["a", "b", "c"], "reason": ["", "", ""], "cluster": pd.NA})
    table = pd.DataFrame(
        {"class_id": [1, 1, 1], "pixels": [900, 100, 400], "sharpness": [50.0] * 3}
    )
    dino = np.stack([unit(1, 0, 0), unit(1, 0.05, 0), unit(0, 1, 0)])
    vectors = {"dino": dino, "clip": np.stack([unit(1, 0, 0), unit(0, 0, 1), unit(0, 1, 0)])}
    result = clean.remove_copies(verdict, table, vectors)
    assert result["reason"].tolist() == ["", "near_duplicate", ""]
    assert result["cluster"].notna().tolist() == [True, False, True]
    assert result["cluster"].iloc[0] != result["cluster"].iloc[2]


def test_a_second_embedding_can_join_photos_the_first_one_keeps_apart():
    first = np.stack([unit(1, 0), unit(0, 1)])
    second = np.stack([unit(1, 0), unit(1, 0)])
    assert len(set(clean.similarity_clusters(first, 0.99))) == 2
    assert len(set(clean.similarity_clusters(first, 0.99, (second, 0.99)))) == 1

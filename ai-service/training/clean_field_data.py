"""Clean the field photos before they are split: duplicates, non-leaf photos, wrong labels.

Standard data-centric checks, done with CLIP and DINOv2 embeddings (embed_field_photos.py),
models that are independent of the one we want to measure:

  1. near-duplicates: photos whose embeddings are almost the same are one scene. Keep the best
     photo of each cluster. A cluster with two different classes is a label conflict: drop all.
  2. not a leaf: fruit, drawings, collages and slides with text.
  3. blurry photos.
  4. wrong labels (confident learning, Northcutt et al. 2021): out-of-fold class probabilities
     from a cross-validated classifier on the embeddings; photos whose label the classifier
     confidently rejects are flagged.
  5. source mix-ups: a (source, class) folder that other sources' photos of the same class do
     not resemble is reported (the folder is probably mapped to the wrong class).
  6. copies: a second duplicate pass with DINOv2 also finds mirrored, resized and cropped ones.

Run from the ai-service folder, after embed_field_photos.py (once plain, once with --dino):
    python training/clean_field_data.py
Output: training/datasets/field_cleaning.csv (path, reason, cluster) and
field_source_consistency.csv. The detector only flags: field_review.csv holds the keep or drop
decisions of a visual review of the flagged photos and of the web-sourced ones.
prepare_field_testset.py drops every photo listed with a reason and uses the cluster to keep
look-alike photos in one split.
"""

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageFilter, ImageOps
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

TRAINING_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TRAINING_DIR))
from prepare_field_testset import DATASETS, list_source_images, load_class_map  # noqa: E402

EMBEDDINGS = DATASETS / "field_embeddings.npz"
DINO_EMBEDDINGS = DATASETS / "field_embeddings_dino.npz"
CLEANING = DATASETS / "field_cleaning.csv"
REVIEW = TRAINING_DIR / "field_review.csv"
DUPLICATE_SIMILARITY = 0.99
CV_GROUP_SIMILARITY = 0.98
SAME_SCENE_SIMILARITY = 0.985
COPY_SIMILARITY_DINO = 0.96
SAME_SCENE_SIMILARITY_DINO = 0.95
NON_LEAF_PROMPTS = [
    "a photo of fruit",
    "a drawing or illustration",
    "a collage of several pictures",
    "a slide or poster with text",
]
NON_LEAF_PROBABILITY = 0.6
SHARPNESS_SIDE_PIXELS = 512
MIN_SHARPNESS = 45.0
CV_FOLDS = 5
CV_SEED = 0
MAX_GIVEN_PROBABILITY = 0.2
MIN_OTHER_PROBABILITY = 0.6
LOGISTIC_C = 0.1
LOGISTIC_MAX_ITER = 200
LOGISTIC_TOLERANCE = 1e-3
MIN_CLASS_PHOTOS_FOR_CV = 10
MIN_CLASSES_TO_COMPARE = 2

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("clean_field_data")


def classifier() -> Pipeline:
    """Standardised features make the logistic regression converge in seconds."""
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(C=LOGISTIC_C, max_iter=LOGISTIC_MAX_ITER, tol=LOGISTIC_TOLERANCE),
    )


def similarity_clusters(
    embeddings: np.ndarray, threshold: float, other: tuple[np.ndarray, float] | None = None
) -> np.ndarray:
    """Cluster id per photo: photos at least `threshold` alike (cosine), also through a chain.

    other is a second (embeddings, threshold) pair: being alike in either one is enough.
    """
    similar = embeddings @ embeddings.T >= threshold
    if other is not None:
        similar |= other[0] @ other[0].T >= other[1]
    parent = np.arange(len(embeddings))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for first, second in zip(*np.nonzero(np.triu(similar, k=1)), strict=True):
        parent[root(int(second))] = root(int(first))
    return np.array([root(index) for index in range(len(embeddings))])


def plan_duplicates(table: pd.DataFrame, clusters: np.ndarray) -> pd.Series:
    """Reason per photo ("" keeps it): one photo per cluster stays, label conflicts all go.

    The photo that stays is the biggest one (most pixels, then the sharpest).
    """
    reasons = pd.Series("", index=table.index)
    frame = table.assign(cluster=clusters)
    for _, members in frame.groupby("cluster"):
        if len(members) == 1:
            continue
        if members["class_id"].nunique() > 1:
            reasons[members.index] = "conflicting_label"
            continue
        best = members.sort_values(["pixels", "sharpness"], ascending=False).index[0]
        reasons[members.index.drop(best)] = "near_duplicate"
    return reasons


def non_leaf_reason(scene_probabilities: np.ndarray, prompts: list[str]) -> pd.Series:
    """ "not_a_leaf" for photos CLIP says show fruit, a drawing, a collage or a text slide."""
    columns = [prompts.index(prompt) for prompt in NON_LEAF_PROMPTS]
    share = scene_probabilities[:, columns].sum(axis=1)
    return pd.Series(np.where(share >= NON_LEAF_PROBABILITY, "not_a_leaf", ""))


def photo_stats(paths: list[str]) -> pd.DataFrame:
    """Pixel count and sharpness (variance of the Laplacian, so low means blurry) per photo."""
    rows = []
    for path in paths:
        image = ImageOps.exif_transpose(Image.open(DATASETS / path)).convert("L")
        pixels = image.width * image.height
        image.thumbnail((SHARPNESS_SIDE_PIXELS, SHARPNESS_SIDE_PIXELS))
        laplacian = np.asarray(
            image.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], 1, 128)),
            dtype=np.float32,
        )
        rows.append({"pixels": pixels, "sharpness": float(laplacian.var())})
    return pd.DataFrame(rows)


def out_of_fold_probabilities(
    embeddings: np.ndarray, labels: np.ndarray, groups: np.ndarray
) -> np.ndarray:
    """Class probabilities for every photo from a model that did not train on its scene."""
    classes = np.unique(labels)
    probabilities = np.zeros((len(labels), len(classes)), dtype=np.float32)
    folds = StratifiedGroupKFold(n_splits=CV_FOLDS, shuffle=True, random_state=CV_SEED)
    for train, test in folds.split(embeddings, labels, groups):
        model = classifier()
        model.fit(embeddings[train], labels[train])
        probabilities[np.ix_(test, np.searchsorted(classes, model.classes_))] = model.predict_proba(
            embeddings[test]
        )
    return probabilities


def label_issue_reason(probabilities: np.ndarray, labels: np.ndarray) -> pd.Series:
    """ "wrong_label" when confident learning (cleanlab) flags the photo and the model is sure.

    The classifier on the embeddings is only about 80 % accurate, so a flag alone would also
    remove correct but hard photos. A photo goes only if the model gives its label little
    chance and another class a lot.
    """
    from cleanlab.filter import find_label_issues

    classes = np.unique(labels)
    given_index = np.searchsorted(classes, labels)
    flagged = np.zeros(len(labels), dtype=bool)
    flagged[find_label_issues(given_index, probabilities, filter_by="prune_by_noise_rate")] = True
    given = probabilities[np.arange(len(labels)), given_index]
    sure = (given <= MAX_GIVEN_PROBABILITY) & (probabilities.max(axis=1) >= MIN_OTHER_PROBABILITY)
    return pd.Series(np.where(flagged & sure, "wrong_label", ""))


def source_consistency(embeddings: np.ndarray, table: pd.DataFrame) -> pd.DataFrame:
    """For each (source, class) folder: how often a model trained on the OTHER sources of the
    same crop predicts its class. A low value means the folder is mapped to the wrong class."""
    rows = []
    for crop, crop_rows in table.groupby("crop"):
        for source in crop_rows["source"].unique():
            train = crop_rows[crop_rows["source"] != source]
            test = crop_rows[crop_rows["source"] == source]
            if (
                train["class_id"].nunique() < MIN_CLASSES_TO_COMPARE
                or len(test) < MIN_CLASS_PHOTOS_FOR_CV
            ):
                continue
            model = classifier()
            model.fit(embeddings[train.index], train["class_id"])
            predicted = model.predict(embeddings[test.index])
            for (class_id, source_class), group in test.assign(predicted=predicted).groupby(
                ["class_id", "source_class"]
            ):
                if class_id not in set(train["class_id"]):
                    continue
                rows.append(
                    {
                        "crop": crop,
                        "source": source,
                        "source_class": source_class,
                        "class_id": class_id,
                        "photos": len(group),
                        "other_sources_agree": float((group["predicted"] == class_id).mean()),
                    }
                )
    return pd.DataFrame(rows)


def apply_review(verdict: pd.DataFrame, review: pd.DataFrame) -> pd.DataFrame:
    """A review decision beats the detector: "keep" clears a wrong_label flag, "drop" removes
    the photo. Photos that were not reviewed keep the detector's verdict."""
    verdict = verdict.copy()
    decision = verdict["path"].map(review.set_index("path")["decision"])
    verdict.loc[(decision == "keep") & (verdict["reason"] == "wrong_label"), "reason"] = ""
    verdict.loc[(decision == "drop") & verdict["reason"].isin(["", "wrong_label"]), "reason"] = (
        "reviewed_out"
    )
    return verdict


def remove_copies(
    verdict: pd.DataFrame, table: pd.DataFrame, vectors: dict[str, np.ndarray]
) -> pd.DataFrame:
    """Second duplicate pass on the survivors, with DINOv2: it also finds mirrored, resized and
    re-cropped copies. Then every kept photo gets a scene cluster (used for the split)."""
    verdict = verdict.copy()
    alive = (verdict["reason"] == "").to_numpy()
    copies = similarity_clusters(vectors["dino"][alive], COPY_SIMILARITY_DINO)
    verdict.loc[alive, "reason"] = plan_duplicates(
        table[alive].reset_index(drop=True), copies
    ).to_numpy()
    alive = (verdict["reason"] == "").to_numpy()
    verdict["cluster"] = pd.NA
    verdict.loc[alive, "cluster"] = similarity_clusters(
        vectors["clip"][alive],
        SAME_SCENE_SIMILARITY,
        (vectors["dino"][alive], SAME_SCENE_SIMILARITY_DINO),
    )
    return verdict


def load_candidates() -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """One row per embedded photo (with its class, source, size and sharpness) and the vectors."""
    clip, dino = np.load(EMBEDDINGS), np.load(DINO_EMBEDDINGS)
    if not np.array_equal(clip["paths"], dino["paths"]):
        raise SystemExit("the CLIP and DINO files hold different photos: embed again")
    listed = list_source_images(load_class_map()).set_index("path").loc[clip["paths"]]
    table = listed.reset_index()
    table = pd.concat([table, photo_stats(table["path"].tolist())], axis=1)
    vectors = {
        "clip": clip["embeddings"],
        "dino": dino["embeddings"],
        "scenes": clip["scene_probabilities"],
        "prompts": clip["prompts"],
    }
    return table, vectors


def judge(table: pd.DataFrame, vectors: dict[str, np.ndarray]) -> pd.DataFrame:
    """The verdict per photo: reason ("" keeps it) and the scene cluster of the kept ones."""
    verdict = pd.DataFrame({"path": table["path"], "reason": "", "cluster": pd.NA})
    leaf = non_leaf_reason(vectors["scenes"], list(vectors["prompts"]))
    verdict.loc[leaf == "not_a_leaf", "reason"] = "not_a_leaf"
    verdict.loc[(verdict["reason"] == "") & (table["sharpness"] < MIN_SHARPNESS), "reason"] = (
        "blurry"
    )
    alive = (verdict["reason"] == "").to_numpy()
    clusters = similarity_clusters(vectors["clip"][alive], DUPLICATE_SIMILARITY)
    duplicates = plan_duplicates(table[alive].reset_index(drop=True), clusters)
    verdict.loc[alive, "reason"] = duplicates.to_numpy()
    alive = (verdict["reason"] == "").to_numpy()
    survivors = table[alive].reset_index(drop=True)
    scenes = similarity_clusters(vectors["clip"][alive], CV_GROUP_SIMILARITY)
    labels = survivors["class_id"].to_numpy()
    probabilities = out_of_fold_probabilities(vectors["dino"][alive], labels, scenes)
    issues = label_issue_reason(probabilities, labels)
    verdict.loc[alive, "reason"] = issues.to_numpy()
    verdict.loc[alive, "cluster"] = scenes
    return verdict


def main() -> None:
    table, vectors = load_candidates()
    verdict = apply_review(judge(table, vectors), pd.read_csv(REVIEW))
    verdict = remove_copies(verdict, table, vectors)
    verdict["cluster"] = verdict["cluster"].astype("Int64")
    verdict.sort_values("path").to_csv(CLEANING, index=False)
    kept = verdict["reason"] == ""
    survivors = table[kept.to_numpy()].reset_index(drop=True)
    source_consistency(vectors["dino"][kept.to_numpy()], survivors).to_csv(
        DATASETS / "field_source_consistency.csv", index=False
    )
    log.info("dropped: %s", verdict[~kept]["reason"].value_counts().to_dict())
    log.info("kept: %d", int(kept.sum()))
    log.info("largest scene clusters: %s", verdict[kept]["cluster"].value_counts().head(5).tolist())


if __name__ == "__main__":
    main()

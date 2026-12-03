import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

TRAINING_DIR = Path(__file__).resolve().parents[1] / "training"
spec = importlib.util.spec_from_file_location(
    "prepare_field_testset", TRAINING_DIR / "prepare_field_testset.py"
)
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)

LABELS = Path(__file__).resolve().parents[1] / "models" / "plant-v1" / "labels.csv"
HASH_MASK = (1 << prep.HASH_BITS) - 1


def flip_bits(value: int, positions: list[int]) -> int:
    for position in positions:
        value ^= 1 << position
    return value & HASH_MASK


def make_images(per_class: dict[int, int], seed: int = 1) -> pd.DataFrame:
    """Field photos with random hashes: far apart, so every photo is its own group."""
    rng = np.random.default_rng(seed)
    rows = []
    for class_id, count in per_class.items():
        for number in range(count):
            rows.append(
                {
                    "path": f"c{class_id}/{number}.jpg",
                    "sha256": f"{class_id}-{number}",
                    "class_id": class_id,
                    "crop": "tomato",
                    "disease": "x",
                    "source": "plantdoc",
                    "source_class": "x",
                    "source_dataset": "t",
                    "license": "CC BY 4.0",
                    "source_url": "https://example.org",
                    "original_split": "train",
                    "dhash": int(rng.integers(0, 2**63)) << 1 | int(rng.integers(0, 2)),
                }
            )
    return pd.DataFrame(rows)


def test_class_map_matches_labels_and_skips_single_class_crops():
    class_map = prep.load_class_map()
    labels = pd.read_csv(LABELS)
    crops_with_one_class = set(labels.groupby("crop").filter(lambda g: len(g) == 1)["crop"])
    assert not set(class_map["crop"]) & crops_with_one_class
    assert set(class_map["class_id"]) <= set(labels["class_id"])
    assert not class_map.duplicated(["source", "source_class"]).any()
    assert set(class_map["source"]) <= set(prep.SOURCES)


def test_class_map_rejects_unknown_class_id(tmp_path):
    bad = tmp_path / "map.csv"
    bad.write_text("plantdoc_class,class_id,include,note\nApple leaf,99,yes,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not in labels.csv"):
        prep.load_class_map(LABELS, bad)


def test_class_map_rejects_included_single_class_crop(tmp_path):
    bad = tmp_path / "map.csv"
    bad.write_text(
        "source,source_class,class_id,include,note\nplantdoc,Blueberry leaf,4,yes,\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="single-class"):
        prep.load_class_map(LABELS, bad)


def test_class_map_rejects_unknown_source(tmp_path):
    bad = tmp_path / "map.csv"
    bad.write_text("source,source_class,class_id,include,note\nnowhere,Apple leaf,3,yes,\n")
    with pytest.raises(ValueError, match="not defined in SOURCES"):
        prep.load_class_map(LABELS, bad)


def test_near_duplicates_are_grouped_through_a_chain():
    base = 0x0123456789ABCDEF
    close = flip_bits(base, [0, 17])  # 2 bits apart
    chained = flip_bits(close, [40, 41])  # 2 bits from close, 4 from base
    far = flip_bits(base, list(range(0, 30)))
    groups = prep.group_near_duplicates([base, close, chained, far], max_distance=3)
    assert groups[0] == groups[1] == groups[2]
    assert groups[3] != groups[0]


def test_hashes_four_bits_apart_are_not_grouped_at_distance_three():
    base = 0x0123456789ABCDEF
    other = flip_bits(base, [1, 20, 33, 60])
    groups = prep.group_near_duplicates([base, other], max_distance=3)
    assert groups[0] != groups[1]


def test_nearest_distances_finds_the_closest_reference():
    reference = np.array([0, 0xFF], dtype=np.uint64)
    candidates = np.array([0b1, 0xFF, 0xFFFF], dtype=np.uint64)
    assert prep.nearest_distances(candidates, reference).tolist() == [1, 0, 8]


def test_split_is_disjoint_and_close_to_the_test_fraction():
    train, test = prep.build_manifests(make_images({1: 100, 2: 60}))
    assert set(train["group_id"]).isdisjoint(test["group_id"])
    assert set(train["sha256"]).isdisjoint(test["sha256"])
    assert len(train) + len(test) == 160
    assert abs(len(test) / 160 - prep.TEST_FRACTION) < 0.05


def test_split_is_stratified_and_deterministic():
    images = make_images({1: 100, 2: 60})
    train_a, test_a = prep.build_manifests(images)
    train_b, test_b = prep.build_manifests(images)
    assert test_a["path"].tolist() == test_b["path"].tolist()
    assert train_a["path"].tolist() == train_b["path"].tolist()
    for class_id in (1, 2):
        assert (test_a["class_id"] == class_id).any()
        assert (train_a["class_id"] == class_id).any()


def test_another_seed_gives_another_split():
    images = make_images({1: 100})
    _, test_a = prep.build_manifests(images, seed=1)
    _, test_b = prep.build_manifests(images, seed=2)
    assert test_a["path"].tolist() != test_b["path"].tolist()


def test_near_duplicate_photos_stay_in_the_same_split():
    images = make_images({1: 40})
    images.loc[1, "dhash"] = flip_bits(int(images.loc[0, "dhash"]), [3])
    images.loc[2, "dhash"] = flip_bits(int(images.loc[0, "dhash"]), [9, 30])
    train, test = prep.build_manifests(images)
    both = pd.concat([train, test])
    assert both[both["path"].isin(images["path"][:3])]["split"].nunique() == 1


def test_class_with_one_group_stays_in_train_and_two_groups_use_both_splits():
    train, test = prep.build_manifests(make_images({1: 1, 2: 2}))
    assert test["class_id"].tolist() == [2]
    assert sorted(train["class_id"].tolist()) == [1, 2]


def test_only_train_photos_have_a_fold_and_every_fold_is_used():
    train, test = prep.build_manifests(make_images({1: 100}))
    assert "fold" not in test.columns
    assert train["fold"].notna().all()
    assert set(train["fold"]) == set(range(prep.FOLD_COUNT))


def test_groups_do_not_span_folds():
    images = make_images({1: 60})
    images.loc[1, "dhash"] = flip_bits(int(images.loc[0, "dhash"]), [5])
    train, _ = prep.build_manifests(images)
    assert train.groupby("group_id")["fold"].nunique().max() == 1


def test_distribution_report_lists_classes_without_field_photos():
    labels = pd.read_csv(LABELS)
    train, test = prep.build_manifests(
        make_images({1: 20}).assign(crop="apple", disease="black_rot")
    )
    report = prep.distribution_report(train, test, labels)
    assert "classes without any field photo" in report
    assert "tomato/healthy" in report


MANIFESTS = [prep.TRAIN_MANIFEST, prep.TEST_MANIFEST]


@pytest.mark.skipif(
    not all(path.exists() for path in MANIFESTS), reason="field manifests not generated"
)
class TestCommittedManifests:
    def load(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        return pd.read_csv(prep.TRAIN_MANIFEST), pd.read_csv(prep.TEST_MANIFEST)

    def test_no_photo_is_in_both_manifests(self):
        train, test = self.load()
        assert set(train["sha256"]).isdisjoint(test["sha256"])
        assert set(train["path"]).isdisjoint(test["path"])
        assert set(train["group_id"]).isdisjoint(test["group_id"])

    def test_class_ids_exist_and_crops_are_diagnosed(self):
        labels = pd.read_csv(LABELS)
        classes_per_crop = labels.groupby("crop")["class_id"].count()
        for manifest in self.load():
            assert set(manifest["class_id"]) <= set(labels["class_id"])
            assert (manifest["crop"].map(classes_per_crop) > 1).all()

    def test_every_photo_names_its_source_and_license(self):
        for manifest in self.load():
            assert manifest[["source_dataset", "license", "source_url"]].notna().all().all()

    def test_folds_only_in_train(self):
        train, test = self.load()
        assert set(train["fold"]) == set(range(prep.FOLD_COUNT))
        assert "fold" not in test.columns

    def test_split_names_match_the_file(self):
        train, test = self.load()
        assert set(train["split"]) == {prep.TRAIN}
        assert set(test["split"]) == {prep.TEST}


FETCH_SCRIPT = TRAINING_DIR / "fetch_plantdoc.py"
fetch_spec = importlib.util.spec_from_file_location("fetch_plantdoc", FETCH_SCRIPT)
fetch = importlib.util.module_from_spec(fetch_spec)
fetch_spec.loader.exec_module(fetch)


def test_safe_member_path_replaces_windows_forbidden_characters():
    name = "PlantDoc-Dataset-master/test/Bell_pepper leaf/IMG_1629.JPG?1507122477.jpg"
    assert fetch.safe_member_path(name) == Path("test/Bell_pepper leaf/IMG_1629.JPG_1507122477.jpg")


def test_safe_member_path_skips_folders_and_the_top_folder():
    assert fetch.safe_member_path("PlantDoc-Dataset-master/") is None
    assert fetch.safe_member_path("PlantDoc-Dataset-master/train/") is None
    assert fetch.safe_member_path("PlantDoc-Dataset-master/README.md") == Path("README.md")


def test_natural_key_sorts_numbers_like_a_person():
    names = ["esca10.jpg", "esca2.jpg", "esca1.jpg", "esca100.jpg"]
    assert sorted(names, key=prep.natural_key) == [
        "esca1.jpg",
        "esca2.jpg",
        "esca10.jpg",
        "esca100.jpg",
    ]


def test_sample_files_caps_the_count_and_is_repeatable():
    files = [Path(f"{number}.jpg") for number in range(prep.MAX_IMAGES_PER_CLASS + 50)]
    first = prep.sample_files(files, seed=1, salt=3)
    assert len(first) == prep.MAX_IMAGES_PER_CLASS
    assert first == prep.sample_files(files, seed=1, salt=3)
    assert first != prep.sample_files(files, seed=2, salt=3)
    assert prep.sample_files(files[:5], seed=1, salt=3) == files[:5]


def test_photos_with_the_same_key_share_a_group_even_when_hashes_differ():
    hashes = [
        0x0123456789ABCDEF,
        flip_bits(0x0123456789ABCDEF, list(range(30))),
        0xFEDCBA9876543210,
    ]
    groups = prep.group_near_duplicates(hashes, 3, keys=["a", "a", None])
    assert groups[0] == groups[1]
    assert groups[2] != groups[0]


def test_neighbouring_numbered_photos_stay_in_the_same_split():
    images = make_images({1: 80})
    images["sequence_key"] = [f"s:c:{number // prep.SEQUENCE_BLOCK}" for number in range(80)]
    train, test = prep.build_manifests(images)
    both = pd.concat([train, test])
    both["block"] = both["path"].str.extract(r"/(\d+)\.jpg")[0].astype(int) // prep.SEQUENCE_BLOCK
    assert both.groupby("block")["split"].nunique().max() == 1


def test_listing_gives_numbered_sources_a_block_key_and_applies_the_cap(tmp_path, monkeypatch):
    folder = tmp_path / "numbered" / "healthy"
    folder.mkdir(parents=True)
    count = prep.MAX_IMAGES_PER_CLASS + 20
    for number in range(count):
        (folder / f"leaf{number}.jpg").write_bytes(b"x")
    source = prep.Source(
        "N", "CC BY 4.0", "https://example.org", ("numbered",), numbered_files=True
    )
    monkeypatch.setattr(prep, "DATASETS", tmp_path)
    monkeypatch.setattr(prep, "SOURCES", {"numbered": source})
    class_map = pd.DataFrame(
        [
            {
                "source": "numbered",
                "source_class": "healthy",
                "class_id": 22,
                "crop": "potato",
                "disease": "healthy",
            }
        ]
    )
    listed = prep.list_source_images(class_map)
    assert len(listed) == prep.MAX_IMAGES_PER_CLASS
    assert listed["sequence_key"].notna().all()
    first_block = listed[listed["path"].str.endswith("leaf0.jpg")]
    if not first_block.empty:
        assert first_block["sequence_key"].iloc[0] == "numbered:healthy:0"
    assert (listed["license"] == "CC BY 4.0").all()


def test_missing_keys_do_not_group_photos():
    hashes = [0x0123456789ABCDEF, 0xFEDCBA9876543210, 0x1111111111111111]
    groups = prep.group_near_duplicates(hashes, 3, keys=[None, float("nan"), np.nan])
    assert len(set(groups)) == 3


def write_image(path: Path, size: tuple[int, int], color: tuple[int, int, int]) -> None:
    Image.new("RGB", size, color).save(path)


def test_quality_filter_drops_stock_photos_drawings_and_tiny_images(tmp_path, monkeypatch):
    names = {
        "leaf.png": ((300, 300), (40, 120, 40)),
        "stock.png": ((300, 300), (255, 255, 255)),
        "drawing.png": ((300, 300), (128, 128, 128)),
        "tiny.png": ((100, 100), (40, 120, 40)),
    }
    for name, (size, color) in names.items():
        write_image(tmp_path / name, size, color)
    monkeypatch.setattr(prep, "DATASETS", tmp_path)
    monkeypatch.setattr(prep, "dhash_value", lambda image: 0)
    images = pd.DataFrame({"path": list(names), "class_id": 1, "crop": "x", "source": "s"})
    kept, excluded = prep.add_features(images)
    assert kept["path"].tolist() == ["leaf.png"]
    reasons = dict(zip(excluded["path"], excluded["reason"], strict=True))
    assert reasons == {
        "stock.png": "white_background",
        "drawing.png": "grayscale",
        "tiny.png": "too_small",
    }


def test_quality_filter_keeps_a_photo_with_a_little_white():
    features = pd.DataFrame(
        {"white_share": [0.1, 0.39, 0.41], "saturation": [0.5] * 3, "shortest_side": [500] * 3}
    )
    assert prep.quality_reason(features).tolist() == ["", "", "white_background"]


def test_unreadable_files_are_reported(tmp_path, monkeypatch):
    (tmp_path / "broken.jpg").write_bytes(b"not an image")
    monkeypatch.setattr(prep, "DATASETS", tmp_path)
    monkeypatch.setattr(prep, "dhash_value", lambda image: 0)
    images = pd.DataFrame({"path": ["broken.jpg"], "class_id": 1, "crop": "x", "source": "s"})
    kept, excluded = prep.add_features(images)
    assert kept.empty
    assert excluded["reason"].tolist() == ["unreadable"]


def test_a_photo_filed_under_two_classes_is_dropped_with_its_copy():
    base = 0x0123456789ABCDEF
    images = pd.DataFrame(
        {
            "path": ["a.jpg", "b.jpg", "c.jpg", "d.jpg"],
            "class_id": [1, 2, 3, 3],
            "dhash": np.array(
                [base, flip_bits(base, [5]), flip_bits(base, range(0, 30)), 7], dtype=np.uint64
            ),
        }
    )
    kept, conflicts = prep.remove_conflicting_labels(images, max_distance=4)
    assert kept["path"].tolist() == ["c.jpg", "d.jpg"]
    assert conflicts["path"].tolist() == ["a.jpg", "b.jpg"]
    assert set(conflicts["reason"]) == {"conflicting_label"}


def test_copies_under_the_same_class_are_kept():
    base = 0x0123456789ABCDEF
    images = pd.DataFrame(
        {
            "path": ["a.jpg", "b.jpg"],
            "class_id": [4, 4],
            "dhash": np.array([base, flip_bits(base, [5])], dtype=np.uint64),
        }
    )
    kept, conflicts = prep.remove_conflicting_labels(images, max_distance=4)
    assert len(kept) == 2
    assert conflicts.empty


def test_cleaning_drops_rejected_photos_and_tags_scenes():
    images = pd.DataFrame({"path": ["a.jpg", "b.jpg", "c.jpg"], "class_id": [1, 1, 2]})
    cleaning = pd.DataFrame(
        {
            "path": ["a.jpg", "b.jpg", "c.jpg"],
            "reason": ["", "near_duplicate", ""],
            "cluster": [7, 7, 9],
        }
    )
    kept, dropped = prep.apply_cleaning(images, cleaning)
    assert kept["path"].tolist() == ["a.jpg", "c.jpg"]
    assert kept["scene_key"].tolist() == ["scene:7", "scene:9"]
    assert dropped["reason"].tolist() == ["near_duplicate"]


def test_cleaning_refuses_photos_it_never_saw():
    images = pd.DataFrame({"path": ["new.jpg"], "class_id": [1]})
    cleaning = pd.DataFrame({"path": ["old.jpg"], "reason": [""], "cluster": [1]})
    with pytest.raises(SystemExit):
        prep.apply_cleaning(images, cleaning)


def test_a_second_set_of_keys_also_joins_photos_into_one_group():
    base = 0x0123456789ABCDEF
    far = flip_bits(base, list(range(0, 30)))
    groups = prep.group_near_duplicates(
        [base, far], max_distance=3, keys=[None, None], extra_keys=["scene:1", "scene:1"]
    )
    assert groups[0] == groups[1]


def test_very_long_member_names_are_shortened_and_stay_distinct():
    long_a = "repo-master/train/Leaf/" + "a" * 200 + "-one.jpg"
    long_b = "repo-master/train/Leaf/" + "a" * 200 + "-two.jpg"
    first, second = fetch.safe_member_path(long_a), fetch.safe_member_path(long_b)
    assert len(first.name) <= fetch.MAX_NAME_LENGTH
    assert first.suffix == ".jpg"
    assert first != second

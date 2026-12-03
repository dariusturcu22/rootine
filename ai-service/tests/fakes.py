from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.inference.classifier import load_labels

LABELS_PATH = Path(__file__).resolve().parent.parent / "models" / "plant-v1" / "labels.csv"
CLASS_ID_BY_LABEL = {label.label: label.class_id for label in load_labels(LABELS_PATH)}
CLASS_COUNT = len(CLASS_ID_BY_LABEL)
APPLE_SCAB = CLASS_ID_BY_LABEL["apple_apple_scab"]
CORN_COMMON_RUST = CLASS_ID_BY_LABEL["corn_common_rust"]
GRAPE_BLACK_ROT = CLASS_ID_BY_LABEL["grape_black_rot"]
BLUEBERRY_HEALTHY = CLASS_ID_BY_LABEL["blueberry_healthy"]
POTATO_EARLY_BLIGHT = CLASS_ID_BY_LABEL["potato_early_blight"]
POTATO_LATE_BLIGHT = CLASS_ID_BY_LABEL["potato_late_blight"]
TOMATO_EARLY_BLIGHT = CLASS_ID_BY_LABEL["tomato_early_blight"]
STRONG_LOGIT = 8.0
CALIBRATION_KEYS = ("crop_match_threshold", "confidence_threshold")


def uncalibrated(metadata: dict) -> dict:
    """Metadata without the calibration of the served model, for tests of the classifier logic."""
    plain = {key: value for key, value in metadata.items() if key not in CALIBRATION_KEYS}
    return {**plain, "temperature": 1.0}


@dataclass(frozen=True)
class FakeModelInput:
    name: str


class FakeSession:
    input_name = "pixels"

    def __init__(self, logits: list[float]) -> None:
        self.logits = np.asarray([logits], dtype=np.float32)
        self.received_input_names: list[str] = []
        self.run_count = 0

    def get_inputs(self) -> list[FakeModelInput]:
        return [FakeModelInput(name=self.input_name)]

    def run(
        self, output_names: list[str] | None, input_feed: dict[str, np.ndarray]
    ) -> list[np.ndarray]:
        self.received_input_names.extend(input_feed)
        self.run_count += 1
        return [self.logits]


def logits_favouring(class_index: int, class_count: int = CLASS_COUNT) -> list[float]:
    logits = [0.0] * class_count
    logits[class_index] = STRONG_LOGIT
    return logits
